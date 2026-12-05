# Never Use Web Tests to Bypass Module Rules

## Learning Objectives

After this lesson, you will be able to:

1. Explain accurately why **passing HTTP tests do not prove valid module architecture**.
2. Reproduce a case where `@WebMvcTest` + `@MockitoBean` returns HTTP 200 while `ApplicationModules.verify()` fails due to accessing `inventory.internal`.
3. Fix the dependency source from **another module's internal implementation** to **the module's public API**, without modifying tests to mask the violation.
4. Identify the three rule layers to verify: **no internal access**, **depend only on allowed modules**, and **no dependency cycles**.
5. Use `@ApplicationModuleTest(verifyAutomatically = true)` properly, understand the risks of setting `false`, and avoid confusing bootstrap scope with verification policy.
6. Separate the **independent architecture gate** from web slice tests and module web integration tests so CI does not miss rules.
7. Distinguish what `verify()` enforces from intra-module **web → application layer** rules added by the team via ArchUnit.
8. Run a deliberate mutation exercise: web tests stay green while the architecture gate turns red, and after refactoring both turn green.

This lesson belongs to the **Web module testing** chapter in the **SPRING_MODULITH_VERIFICATION_TESTING** track covering architectural boundary verification with `ApplicationModules`, `@ApplicationModuleTest`, events, databases, and integration tests, combined with CI quality gates to prevent invalid dependencies and regressions. The focus of this lesson is **never substituting evidence from HTTP tests to legitimize invalid cross-module dependencies**. Basics of `MockMvc`, `@MockitoBean`, validation, and security are used only as needed without expanding into another HTTP intro lesson.

> **Example environment:** Java 17+, Spring Boot 3.4–3.5, Spring Modulith 1.3–1.4, Spring MVC, JUnit 5, Mockito, and ArchUnit. The `@WebMvcTest`/`@AutoConfigureMockMvc` examples use Spring Boot 3.x packages; `@MockitoBean` belongs to Spring Framework 6.2. For Boot 4 and Modulith 2.x, check Javadoc for your actual version.

## 1. Core Question: Does a Valid Endpoint Make Dependencies Valid?

Suppose an endpoint accepts:

```http
GET /orders/preview/BK-42
```

and returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"BK-42","available":true}
```

Two completely different implementations can produce the **exact same response**:

```mermaid
flowchart TB
    R["GET /orders/preview/BK-42"] --> B["orders.web.OrderPreviewController"]
    B --> X["Bad design: calls inventory.internal.StockService"]
    B --> A["Good design: calls orders.OrderPreview"]
    A --> S["orders.internal.DefaultOrderPreview"]
    S --> I["inventory.InventoryAvailability - public API"]
    X --> O["200 OK"]
    I --> O
```

In the bad branch, the controller directly imports a service from **`inventory`'s internal implementation**. In the good branch, the controller invokes an `orders` use case; the use case calls **`inventory`'s public API**.

Therefore:

- `status().isOk()` assertions verify **HTTP behavior**.
- JSON assertions verify **response content**.
- `ApplicationModules.verify()` verifies **dependency constraints between application modules**.
- Team-defined ArchUnit rules can verify **web/application layering inside the same module**.

**An identical HTTP response does not make two dependency graphs equivalent.** That is the guiding principle throughout this lesson.

## 2. What Web Tests Can—and Cannot—Prove

| Test Kind | Typical Scope | Catches HTTP Bugs? | Automatically Enforces Module Rules? |
| --- | --- | --- | --- |
| `MockMvcBuilders.standaloneSetup(...)` | Manually assembled controller and MVC components | Yes | **No** |
| `@WebMvcTest` | MVC slice, services usually mocked | Yes | **Does not automatically run `ApplicationModules.verify()`** |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Broader Spring application context | Yes | **Does not imply architecture verification** |
| `@ApplicationModuleTest` + `@AutoConfigureMockMvc` | Spring context of the selected module | Yes | **Has automatic module verification by default in Modulith 1.4** |
| Standalone JUnit calling `ApplicationModules.verify()` | Application's module model | Sends no HTTP | **Yes, for rules Modulith supports** |
| Team-written ArchUnit rules | Classes/packages imported from bytecode | Sends no HTTP | Yes, **for defined supplemental policies** |

**Do not conflate these checks.** `@WebMvcTest` intentionally initializes only an MVC slice; many production dependencies sit outside its context, so running fast and stably is its intended strength—not a Spring Boot bug. However, if a team runs only web slice tests and claims module boundaries are valid, that is a **gap in test strategy**.

Conversely, Spring Modulith's `@ApplicationModuleTest` is **not** a renamed `@WebMvcTest`: it bootstraps by application module boundaries, and in Spring Modulith 1.4, `verifyAutomatically` defaults to `true`. This attribute is part of module verification, not a `MockMvc` matcher.

## 3. Deliberately Bad Scenario: Controller Imports Another Module's `internal`

To isolate the problem, use two modules `orders` and `inventory` with a single **read-only** endpoint, needing no database, transactions, or events.

```text
src/main/java/com/acme/store/
├── StoreApplication.java
├── inventory/
│   ├── InventoryAvailability.java        <- inventory module API
│   └── internal/
│       └── StockService.java            <- NOT a public module API
└── orders/
    ├── OrderPreview.java                <- response/use-case model
    ├── OrderPreviewUseCase.java          <- application API
    ├── internal/
    │   └── DefaultOrderPreviewUseCase.java
    └── web/
        └── OrderPreviewController.java
```

```java
// src/main/java/com/acme/store/StoreApplication.java
package com.acme.store;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {

    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
```

Inventory API:

```java
// src/main/java/com/acme/store/inventory/InventoryAvailability.java
package com.acme.store.inventory;

public interface InventoryAvailability {
    boolean available(String sku);
}
```

Inventory implementation:

```java
// src/main/java/com/acme/store/inventory/internal/StockService.java
package com.acme.store.inventory.internal;

import com.acme.store.inventory.InventoryAvailability;
import org.springframework.stereotype.Service;

@Service
public class StockService implements InventoryAvailability {

    @Override
    public boolean available(String sku) {
        return "BK-42".equals(sku);
    }
}
```

**Why is the implementation `public`?** To prove the Java compiler is not an architecture verifier. `StockService` is public at the Java language level, so other packages **can import it**. Still, it resides in `inventory.internal`; when `inventory` is discovered under default closed-module rules, this class **does not belong to `inventory`'s public API**.

Data type backing the endpoint:

```java
// src/main/java/com/acme/store/orders/OrderPreview.java
package com.acme.store.orders;

public record OrderPreview(String sku, boolean available) {
}
```

### *Intentionally Bad* Controller Version

```java
// BAD VERSION: use only when practicing architectural violations.
// src/main/java/com/acme/store/orders/web/OrderPreviewController.java
package com.acme.store.orders.web;

import com.acme.store.inventory.internal.StockService;
import com.acme.store.orders.OrderPreview;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders/preview")
public class OrderPreviewController {

    private final StockService stock;

    public OrderPreviewController(StockService stock) {
        this.stock = stock;
    }

    @GetMapping("/{sku}")
    public OrderPreview preview(@PathVariable String sku) {
        return new OrderPreview(sku, stock.available(sku));
    }
}
```

What is wrong?

1. `orders.web` controller references **`inventory.internal.StockService`**.
2. Java still compiles because `StockService` is `public`.
3. When running the full application, Spring can inject the real `StockService` and the endpoint returns 200.
4. Yet `orders` has **pierced `inventory`'s API boundary**. Spring Modulith must be allowed to report a violation regardless of what HTTP returns.

Note this is a **temporary replacement version** of the same controller. Do not create two parallel `OrderPreviewController` beans sharing the same route in the fix step later.

## 4. Making Web Tests Pass Even Though the Source Is Broken

With Spring Boot 3.4+ and Spring MVC, an MVC slice can mock the exact internal implementation type the controller depends on:

```java
// src/test/java/com/acme/store/orders/web/
// OrderPreviewControllerWebTests.java
package com.acme.store.orders.web;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import com.acme.store.inventory.internal.StockService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderPreviewController.class)
class OrderPreviewControllerWebTests {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    StockService stock;

    @Test
    void returnsAvailabilityPreview() throws Exception {
        given(stock.available("BK-42")).willReturn(true);

        mvc.perform(get("/orders/preview/BK-42"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.sku").value("BK-42"))
                .andExpect(jsonPath("$.available").value(true));
    }
}
```

**Expected outcome:** the HTTP test **passes**. It only verifies that the controller:

- Can accept a mock dependency named `StockService`.
- Binds the `GET /orders/preview/{sku}` mapping.
- Converts the mock's return value into JSON as expected.

It **does not run** Spring Modulith architecture verification. Mockito has no idea that the mocked type sits inside `inventory.internal`, which `orders` should not access.

```mermaid
flowchart TD
    T["@WebMvcTest + @MockitoBean StockService"] --> C["OrderPreviewController"]
    C --> J["Mock returns true"]
    J --> OK["HTTP 200 - Web test PASS"]
    C -.-> V["ApplicationModules.verify()"]
    V --> FAIL["Rule violation: orders -> inventory.internal"]
```

This is precisely the **false confidence** to avoid: the web test is completely accurate within its own scope, yet the conclusion "the architecture is valid" is unsupported.

## 5. Architecture Gate Catching Violations Missed by Web Tests

Add an **independent** JUnit test:

```java
// src/test/java/com/acme/store/ModuleArchitectureTests.java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesMustRespectPublishedApis() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

**With the broken controller in section 3**, `verify()` must report a violation because `orders` accesses an internal type of `inventory`. Expected results when running both groups:

| Test | Expected Outcome | Why |
| --- | --- | --- |
| `OrderPreviewControllerWebTests` | **PASS** | Mock supplies valid data, HTTP response matches |
| `ModuleArchitectureTests` | **FAIL** | Dependency `orders.web → inventory.internal.StockService` is forbidden |

The architecture test does not start a web server, need `MockMvc`, configure mocks, or depend on a database. It analyzes **the module model and Java references recognized by Modulith**.

**Do not change this to**:

```java
// CONTRAINDICATED: defeats the quality gate
// @Disabled
// void modulesMustRespectPublishedApis() { ... }
```

or delete the architecture test simply because web tests pass. If the rule reflects a valid constraint, **the broken dependency in source code must be fixed**, not the verifier.

### What If a Rule Does Not Fit the Real Design?

There are cases where **deliberately changing the model or rule configuration** is appropriate, such as:

- Extracting `inventory`'s real API cleanly and publishing it in the base package.
- Publishing a **named interface** holding API types in a subpackage.
- Declaring an **open module** only when the team accepts the trade-off during architectural migration.
- Adjusting `allowedDependencies` following a reviewed decision.

Never treat Java `public`, HTTP 200, or `@MockitoBean` as valid reasons to automatically bypass module rules.

## 6. Proper Refactoring: Controller Calls Only `orders`'s Use Case

To fix it, keep the URL and JSON contract unchanged; change **dependency direction**.

Application API in `orders`:

```java
// src/main/java/com/acme/store/orders/OrderPreviewUseCase.java
package com.acme.store.orders;

public interface OrderPreviewUseCase {
    OrderPreview preview(String sku);
}
```

Implementation inside the same `orders` module:

```java
// src/main/java/com/acme/store/orders/internal/
// DefaultOrderPreviewUseCase.java
package com.acme.store.orders.internal;

import com.acme.store.inventory.InventoryAvailability;
import com.acme.store.orders.OrderPreview;
import com.acme.store.orders.OrderPreviewUseCase;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderPreviewUseCase implements OrderPreviewUseCase {

    private final InventoryAvailability inventory;

    DefaultOrderPreviewUseCase(
            InventoryAvailability inventory) {
        this.inventory = inventory;
    }

    @Override
    public OrderPreview preview(String sku) {
        return new OrderPreview(
                sku, inventory.available(sku));
    }
}
```

**Fixed controller** — completely replaces the version from section 3:

```java
// src/main/java/com/acme/store/orders/web/
// OrderPreviewController.java
package com.acme.store.orders.web;

import com.acme.store.orders.OrderPreview;
import com.acme.store.orders.OrderPreviewUseCase;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders/preview")
public class OrderPreviewController {

    private final OrderPreviewUseCase useCase;

    public OrderPreviewController(OrderPreviewUseCase useCase) {
        this.useCase = useCase;
    }

    @GetMapping("/{sku}")
    public OrderPreview preview(@PathVariable String sku) {
        return useCase.preview(sku);
    }
}
```

New dependency graph:

```mermaid
flowchart LR
    W["orders.web.OrderPreviewController"] --> P["orders.OrderPreviewUseCase"]
    S["orders.internal.DefaultOrderPreviewUseCase"] -.-> P
    S --> I["inventory.InventoryAvailability"]
    X["inventory.internal.StockService"] -.-> I
```

**Read the diagram carefully:**

- The controller's dependency is **`orders.OrderPreviewUseCase`**, not `orders.internal`.
- `DefaultOrderPreviewUseCase` **implements** that interface.
- `orders`'s service references only **`inventory.InventoryAvailability`**, residing in the published base package.
- `inventory.internal.StockService` implements `InventoryAvailability`; callers do not need to know this class.

This is a change in **production code**, not merely adjusting a Mockito stub. The endpoint can return the exact same JSON as before, yet the dependency graph now honors module rules.

## 7. Fixing the Web Slice Test: Mocking at the Right Dependency Level

After refactoring, the `@WebMvcTest` test must also update the mocked dependency:

```java
// src/test/java/com/acme/store/orders/web/
// OrderPreviewControllerWebTests.java - FIXED VERSION
package com.acme.store.orders.web;

import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import com.acme.store.orders.OrderPreview;
import com.acme.store.orders.OrderPreviewUseCase;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderPreviewController.class)
class OrderPreviewControllerWebTests {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    OrderPreviewUseCase useCase;

    @Test
    void controllerDelegatesToOrdersApi() throws Exception {
        given(useCase.preview("BK-42"))
                .willReturn(new OrderPreview("BK-42", true));

        mvc.perform(get("/orders/preview/BK-42"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.sku").value("BK-42"))
                .andExpect(jsonPath("$.available").value(true));

        then(useCase).should().preview("BK-42");
    }
}
```

From here, the web slice test verifies **MVC → `orders`'s public application API**. It no longer knows about `inventory.StockService` or `InventoryAvailability`, since those details sit behind the controller's application boundary.

**Still keep the architecture test.** Another developer could introduce an invalid dependency inside `DefaultOrderPreviewUseCase`, which `@WebMvcTest` neither instantiates nor inspects. Updating the controller mock alone does not guarantee future production code obeys module rules.

## 8. Module Web Tests Do Not Replace the Independent Architecture Gate

To verify `orders`'s controller and application service genuinely collaborate, add `@ApplicationModuleTest`:

```java
// src/test/java/com/acme/store/orders/
// OrdersModuleWebTests.java
package com.acme.store.orders;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import com.acme.store.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@ApplicationModuleTest
@AutoConfigureMockMvc
class OrdersModuleWebTests {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    InventoryAvailability inventory;

    @Test
    void moduleUsesInventoryPublishedApi() throws Exception {
        given(inventory.available("BK-42")).willReturn(true);

        mvc.perform(get("/orders/preview/BK-42"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.available").value(true));
    }
}
```

In this test:

1. `@ApplicationModuleTest` (default `STANDALONE`) loads **`orders`** beans into the Spring context.
2. `OrderPreviewController` and `DefaultOrderPreviewUseCase` run **for real**.
3. `InventoryAvailability` is provided via `@MockitoBean` at the **external module's API**.
4. `inventory.internal.StockService` does not need to appear in the context.
5. `verifyAutomatically` defaults to `true` in Spring Modulith 1.4; hence module boundaries are verified automatically when initializing the module test.

When 200 succeeds and `verify()` passes as well, we have **two independent proofs**: correct endpoint behavior and valid static dependencies.

### Why Keep a Separate `ModuleArchitectureTests` Class?

A pipeline might run **only web slice tests**, split module integration tests into another profile, or accidentally omit the right test class. A dedicated architecture test:

- Runs fast because no Spring web context is built.
- Has a single responsibility: **protecting the dependency graph**.
- Does not depend on whether someone ran `OrdersModuleWebTests`.
- Fits cleanly as the earliest CI quality gate and standalone PR check.

**Do not claim** `@ApplicationModuleTest` does not verify by default; that is false under Spring Modulith 1.4 APIs. The reason for keeping a separate test is **clarity, independence, and resilience against pipeline omissions**, not a total lack of architectural checks in module tests.

## 9. Three Module Rule Categories That HTTP Tests Do Not Enforce

The `inventory.internal` access example above is **one** of three violation classes checked by `ApplicationModules.verify()`:

| Rule | Violation Scenario | Why Can Web Tests Still Pass? |
| --- | --- | --- |
| **No access to another module's internals** | `orders → inventory.internal.StockService` | Controller/service is mocked or Spring has enough beans to run |
| **`allowedDependencies`** | `orders` permits only `inventory`, yet code calls `payments.PaymentGateway` | Mocking payment makes the HTTP flow return 200 |
| **No module dependency cycles** | `orders → inventory`, while simultaneously `inventory → orders` | Individual endpoints can still run independently |

These rules apply to **Java types and the module model**, regardless of whether any URL is invoked in a test.

### 9.1. Internal Access

Wrong:

```java
import com.acme.store.inventory.internal.StockService;
```

Right if `inventory` publishes the interface in its base package:

```java
import com.acme.store.inventory.InventoryAvailability;
```

A `public` Java class in `inventory.internal` is still treated as an **internal module type** under default rules. Exceptions such as **open application modules** must be deliberate architectural choices, not arbitrary patches.

### 9.2. `allowedDependencies`

In `orders/package-info.java`:

```java
// src/main/java/com/acme/store/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory")
package com.acme.store.orders;
```

With this configuration, `orders` may reference **`inventory`'s default API**, yet cannot automatically reference other modules:

```java
// Illustrates an INVALID additional dependency under the policy above.
import com.acme.store.payments.PaymentGateway;
```

Even when `PaymentGateway` sits in `payments`'s **public base package**, the `orders → payments` dependency can still be rejected by `verify()` because it is absent from `allowedDependencies`.

**Distinction to keep clear:** "accessible type" and "permitted module dependency" are **two separate conditions**, and both must hold.

### 9.3. Module Dependency Cycle

Initially we have:

```text
orders.internal.DefaultOrderPreviewUseCase
           |
           v
inventory.InventoryAvailability
```

Then a developer adds a reverse reference:

```text
inventory.internal.SomeStockService
           |
           v
orders.OrderPreview
```

Once the model sees both references, the graph becomes:

```mermaid
flowchart LR
    O["orders"] --> I["inventory"]
    I --> O
```

This is a **module dependency cycle** even though both referenced types may live in the other module's public API. Neither HTTP errors nor bean-creation failures necessarily appear when exercising a single endpoint.

**The fix** must come from business responsibilities—e.g., extracting a shared contract to an intentional independent module, replacing a direct call with an event following valid dependency direction, or redesigning the API. Never solve it by **simply mocking a bean in web tests**.

## 10. Named Interfaces Are Not Shortcuts Around Module Rules

When a valid API lives in subpackage `inventory.stock`, Spring Modulith allows publishing it via a **named interface**:

```java
// src/main/java/com/acme/store/inventory/stock/package-info.java
@org.springframework.modulith.NamedInterface("stock")
package com.acme.store.inventory.stock;
```

Then, in an **alternative structural option**, move `InventoryAvailability` into `inventory.stock` and let `orders` depend on:

```java
// src/main/java/com/acme/store/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory :: stock")
package com.acme.store.orders;
```

**Do not paste this verbatim alongside sections 3–8 without moving the interface and updating imports.** This is an **alternative API design** example.

This declaration allows `orders` to use only the published `stock` named interface; it **does not** grant access to `inventory.internal`.

Rules to remember:

- Base package public types form the **default API**.
- Named interfaces publish **an intentional set of types in a subpackage**.
- `allowedDependencies = "inventory :: stock"` restricts dependencies to that named interface in the example.
- `inventory :: *` and `inventory :: **` carry broader scope semantics; **do not use wildcards to silence errors without reviewing API exposure**.

The goal of review is deciding **whether a dependency makes domain sense**, then modeling the API and rules accurately—not hunting for an annotation to quiet `verify()`.

## 11. `verifyAutomatically = false`: Understanding Impact and Risks

In Spring Modulith 1.4, `@ApplicationModuleTest` exposes:

```java
@ApplicationModuleTest(
        verifyAutomatically = true)
```

The default is **`true`**; write it explicitly if the team wants to emphasize the contract.

The following setup is an **anti-pattern for quality gates**:

```java
// ILLUSTRATION NOT TO APPLY JUST TO TURN WEB TESTS GREEN
@ApplicationModuleTest(
        verifyAutomatically = false)
@AutoConfigureMockMvc
class OrdersIgnoringRulesTests {
    // Test can continue checking HTTP while skipping automatic
    // module structure verification during this bootstrap.
}
```

With `false`, the test **stops automatically running** that annotation's structural verification. This does not remove rules from `ApplicationModules`; if CI runs a separate `ApplicationModules.of(...).verify()` test, that gate still fails.

**Do not misattribute:** Switching `mode` from `STANDALONE` to `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` is **not equivalent** to `verifyAutomatically = false`. `mode` only selects **which modules get bootstrapped**; `verifyAutomatically` decides **whether automatic verification runs when the module test initializes**.

| Configuration | What It Changes | Fixes Bad Internal Import? |
| --- | --- | --- |
| `mode = STANDALONE` | Bootstraps only target module | **No** |
| `mode = DIRECT_DEPENDENCIES` | Bootstraps target module and direct dependencies | **No** |
| `mode = ALL_DEPENDENCIES` | Bootstraps entire dependency tree | **No** |
| `extraIncludes = "inventory"` | Explicitly adds `inventory` to context | **No** |
| `@MockitoBean InventoryAvailability` | Supplies mock bean at API boundary in test | **No** |
| `verifyAutomatically = false` | Disables automatic verification **for that module test** | Only **hides** errors if no other gate exists; fixes no code |
| Refactor to `InventoryAvailability` | Changes production dependency to use valid API | **Yes** |

Occasionally disabling verification in one test helps **diagnose a migrating system**, yet that must be a **documented, time-boxed exception with a separate architecture test still active in the pipeline**. It is never the default way to fix a web test.

## 12. Mocks and `@Import` Do Not Legitimize Dependencies

Another misconception is: "If `@MockitoBean` lets the context start, the dependency must be valid."

False, because the Spring test context resolves **runtime bean wiring**, whereas Modulith rules inspect **source/bytecode reference directions**.

```java
// Inside BAD VERSION controller @WebMvcTest:
@MockitoBean
StockService stock;
```

This mock lets the controller receive a dependency that already violates module boundaries. It does not turn `StockService` from `inventory.internal` into a public API.

Similarly:

```java
// Illustrates pulling an out-of-scope bean into context:
@Import(StockService.class)
```

Importing into a test context can make a bean appear, yet **does not change package ownership** or Spring Modulith access policies.

**Proper steps when `STANDALONE` lacks a cross-module dependency:**

1. Check which module owns the injected type using `ApplicationModules`.
2. Verify that type sits in a published API, not `internal`.
3. Update production code to reference the API interface if wrong.
4. Only **then** use `@MockitoBean` at the external module's **public API port** for isolated tests.
5. Keep a broader integration test if testing the real implementation, and keep `verify()` in CI.

Tests requiring many mocks may reflect high inter-module coupling; continuously adding mocks **does not substitute** for architectural reassessment.

## 13. `verify()` Does Not Check Every Intra-Module Rule

Avoid over-interpreting in the opposite direction: passing `ApplicationModules.verify()` **does not mean** every intra-module layer is clean.

Example:

```text
orders.web.OrderPreviewController
            |
            v
orders.internal.SomeOrderRepository
```

Both classes **belong to the `orders` module**. A direct call to an internal repository inside the same module may **not violate** default **cross-module** rules, even if the team requires every controller to go through `OrderPreviewUseCase`.

If that is your team's policy, add ArchUnit:

```java
// src/test/java/com/acme/store/orders/
// OrdersWebLayerRulesTests.java
package com.acme.store.orders;

import static com.tngtech.archunit.lang.syntax
        .ArchRuleDefinition.noClasses;

import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import org.junit.jupiter.api.Test;

class OrdersWebLayerRulesTests {

    @Test
    void webMustNotDependOnInternalImplementation() {
        var classes = new ClassFileImporter()
                .withImportOption(
                        ImportOption.Predefined.DO_NOT_INCLUDE_TESTS)
                .importPackages("com.acme.store");

        noClasses()
                .that().resideInAPackage(
                        "com.acme.store.orders.web..")
                .should().dependOnClassesThat()
                .resideInAPackage(
                        "com.acme.store.orders.internal..")
                .check(classes);
    }
}
```

This ArchUnit rule **complements** rather than replaces `ApplicationModules.verify()`. It checks team-defined boundaries **inside a module**, while Modulith handles module boundaries recognized by the framework.

The test dependency requires `com.tngtech.archunit:archunit-junit5` or a matching version-managed ArchUnit artifact. Do not apply the test blindly across every subpackage if the team uses nested application modules with custom boundaries; align the policy with your actual module model.

### One Limit to Remember

Static checks may not fully detect dependencies formed via reflection, service locators, dynamic bean names, `Class.forName(...)`, or runtime-only behaviors. Likewise, classes in an **open module** or published API follow different rules from default closed modules.

Therefore:

- **Do not dismiss** architecture verification merely because it has limits.
- **Do not exaggerate** that architecture verification checks every runtime behavior.
- Use HTTP/module/integration tests for behavior; use Modulith/ArchUnit for structure; use reviews for deliberate architectural exceptions.

## 14. Designing a Two-Dimensional Anti-Regression Test Suite

An effective strategy can be framed as a matrix:

| | Architecture Gate **PASS** | Architecture Gate **FAIL** |
| --- | --- | --- |
| HTTP Test **PASS** | Satisfies both checked contracts | **Invalid dependency masked by HTTP test** — must fix source |
| HTTP Test **FAIL** | Module graph valid yet web behavior broken | Both behavior and architecture have defects |

**Do not choose only one:** the target is the **top-left** cell. If only `@WebMvcTest` runs, both states in the "HTTP PASS" row look identical, inviting false confidence.

Separate the test suites:

```text
src/test/java/com/acme/store/
├── ModuleArchitectureTests.java        <- runs verify()
└── orders/
    ├── OrdersWebLayerRulesTests.java    <- team's intra-module policy
    ├── OrdersModuleWebTests.java        <- @ApplicationModuleTest + MockMvc
    └── web/
        └── OrderPreviewControllerWebTests.java  <- @WebMvcTest
```

Each group has one purpose:

- **Architecture:** published module boundaries, acyclicity, `allowedDependencies`.
- **Web slice:** routes/statuses/responses and delegation to application use cases.
- **Module web integration:** real module controller and service, external module API mocked at boundary.
- **Custom layer policy:** controllers do not access intra-module implementations if team rules forbid it.

For applications with databases/events, add integration tests with real resources to check commits, rollbacks, and event publication/handling. However, we do not repeat all JPA/transaction examples here: those tests **do not fix or replace module rules**.

## 15. A CI Quality Gate Must Never "Run Only Web Tests"

Gradle example (Groovy DSL), with JUnit Platform configured:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()
}
```

In CI, run **all required test tasks** instead of filtering to a single controller:

```bash
./gradlew test
```

For local investigation, you can run the architecture test alone:

```bash
./gradlew test --tests 'com.acme.store.ModuleArchitectureTests'
```

and the web test alone:

```bash
./gradlew test --tests 'com.acme.store.orders.web.OrderPreviewControllerWebTests'
```

**Never use a web-only test filter as the sole PR quality gate.** Running `--tests '*WebTests'` can skip `ModuleArchitectureTests` and `OrdersWebLayerRulesTests`.

If the team separates `integrationTest` from `test`, the pipeline must run both groups as configured. If you want a fast standalone architecture gate, create a dedicated task/suite **and include it in required checks**—do not write the test class and leave it unexecuted.

### Fail-Fast Does Not Mean Skipping Failures

If the architecture gate fails, the pipeline must **fail**, even if all HTTP tests pass. In some CI pipelines, groups can run in parallel:

```text
PR
├── Architecture test              -> Required
├── Web slice + module tests       -> Required
└── Database/event integration     -> Required for relevant changes
```

This illustrates a workflow, not YAML syntax for a specific CI provider. The rule is **independent required checks** with no shortcut relying solely on HTTP status.

### Avoid Altering Verification Just to Unblock a Branch

A pull request should never:

- Set `verifyAutomatically = false` as a permanent solution.
- Delete architecture tests for "slowing down builds."
- Annotate architecture tests with `@Disabled`.
- Exclude a module from the detection strategy just to hide it from the graph.
- Add unreviewed wildcard `allowedDependencies`.
- Flip a module to `OPEN` just so `internal` imports keep compiling/running.

During a migration phase, create a **tracked debt item** documenting the exception, owner, and remaining checks; never turn skipping into an indefinite default.

## 16. Mutation Exercise: Green HTTP, Red Architecture

This is the core exercise and can be done on a practice branch **without altering real data**.

### Setup

1. Create `StoreApplication` and the `orders` and `inventory` modules per section 3.
2. Keep `StockService` in `inventory.internal` and `InventoryAvailability` in the `inventory` base package.
3. Create the **bad controller version** from section 3 so it injects `StockService` directly.
4. Create `OrderPreviewControllerWebTests` from section 4, mocking `StockService`.
5. Create `ModuleArchitectureTests` calling `verify()`.

**Expected:**

| Experiment Step | Web Test | Architecture Test | Conclusion to Draw |
| --- | --- | --- | --- |
| A. Controller uses `inventory`'s internal `StockService` | PASS | **FAIL** | HTTP works, module boundary broken |
| B. Only add `@MockitoBean` for internal service | PASS | **FAIL** | Mocks do not fix production dependencies |
| C. Only switch bootstrap to `ALL_DEPENDENCIES` | May PASS | **FAIL** | Expanding scope does not fix rules |
| D. Disable `verifyAutomatically` on module test | HTTP may PASS | Standalone `verify()` **FAIL** | Disabling one gate does not fix architecture |
| E. Refactor to `OrderPreviewUseCase` + `InventoryAvailability` | PASS | PASS | Both behavior and boundaries are valid |

### Advanced Challenge — Two Violations That Still Produce HTTP 200

**Mutation 1: `allowedDependencies` restriction.** Add `@ApplicationModule(allowedDependencies = "inventory")` to package `orders`, then intentionally add a production reference to a `payments` module API. Web tests can still be mocked to return 200, yet the architecture gate must report the disallowed dependency.

**Mutation 2: dependency cycle.** Keep `orders → inventory`, then add `inventory → orders` via a public type. Both modules may still work across individual endpoints; `verify()` must detect the cycle.

**Mutation 3: intra-module layering violation.** Once module rules pass, change the controller to call `orders.internal` directly. Here `verify()` **may still pass**, yet `OrdersWebLayerRulesTests` must turn red if the team enforces web → application API rules.

**Expected outcome:** Know how to pick **the right gate** for each defect class, resisting the reflex to edit tests just to force them green temporarily.

## 17. Diagnosis: When Is a Failure HTTP vs. Module Rule?

| Symptom | Accurate Diagnosis | Resolution |
| --- | --- | --- |
| `@WebMvcTest` passes, `verify()` fails | Architectural violation ignored by web slice | Read dependency violation and fix import/owner |
| `@WebMvcTest` fails to start due to missing service | MVC slice lacks mock/use-case collaborator | Mock the **right-level application API**, not internals preserving coupling |
| `@ApplicationModuleTest` fails during bootstrap before assertions | Could be automatic verification or missing cross-module bean | Inspect **root cause**, separating violations from DI failures |
| `NoSuchBeanDefinitionException` for external module public API | `STANDALONE` excludes external module implementation | `@MockitoBean` the API or integrate deliberately |
| HTTP 200 with mocked internal yet `verify()` fails | Mocked the wrong dependency type | Refactor source to public interface first |
| `verify()` reports dependency cycle | Reverse reference exists between modules | Redesign dependency direction, don't just mock |
| `allowedDependencies` blocks a new module | Allowed list is tighter than new design | Review module decision; grant access only when valid |
| `verify()` passes yet intra-module web → repository | Default rules don't enforce intra-module layering | Add ArchUnit per team policy |
| `@ApplicationModuleTest` passes yet CI runs only `@WebMvcTest` | Module verification omitted from quality gate | Include architecture required check |
| Setting `verifyAutomatically = false` makes tests pass | One verification layer was disabled | Restore `true`, keep independent test, fix source |
| Refactored to named interface yet error persists | Package/annotation/imports or `allowedDependencies` mismatch | Check owner and `module :: interface` syntax |
| Test on `OPEN` module does not report internal access | Model intentionally exposes internals | Evaluate policy; don't assume closed-module rules apply unchanged |

### 6-Step Investigation Workflow

1. **Check the failing test name first:** is it `MockMvc`, Spring context startup, or `ModuleArchitectureTests`?
2. **Find the root cause:** a `BeanCreationException`/missing bean differs from an **`ApplicationModules.verify()` violation**.
3. **Read the dependency edge:** which module owns the source class, which module/package holds the target type, and is it in a public API or named interface?
4. **Check policy:** closed/open modules, `allowedDependencies`, dependency cycles, and custom ArchUnit rules.
5. **Fix production code or the model intentionally:** never prioritize editing mocks/skipping annotations to mask errors.
6. **Rerun both groups:** web behavior and architecture. When use cases involve persistence/events, run required integration tests as well.

## 18. Self-Check Questions

1. Why can a controller importing `inventory.internal.StockService` still return HTTP 200 and pass `@WebMvcTest`?
2. How does Java `public` differ from Spring Modulith's public API?
3. What does `@MockitoBean StockService` solve in the test context, and what does it fail to solve in architecture?
4. Which three primary module rule categories does `ApplicationModules.verify()` protect?
5. Does `@ApplicationModuleTest` in Spring Modulith 1.4 verify automatically by default?
6. Which distinct aspects do `verifyAutomatically = false` and `mode = ALL_DEPENDENCIES` affect?
7. Why keep a separate architecture test even when `@ApplicationModuleTest` verifies automatically?
8. If `orders` is allowed to depend on `inventory`, is it automatically allowed to import `inventory.internal`?
9. Why is `orders → inventory` together with `inventory → orders` flagged as a cycle even when both referenced types are `public`?
10. Named interfaces publish APIs in subpackages; do they grant access to all of `internal`?
11. When `verify()` passes yet a controller uses an intra-module repository, which additional rule layer do you need?
12. Which critical checks can a CI pipeline running only `*WebTests` miss?

## Summary

**Never use web tests to bypass module rules** means never treating HTTP 200, valid JSON, or passing Mockito stubs as proof that Java dependencies are valid. `@WebMvcTest` tests its intended slice well, yet does not verify Spring Modulith boundaries; a controller calling `inventory.internal.StockService` can still pass MVC slice tests. Fix **production dependencies** to point to public APIs like `inventory.InventoryAvailability`, use `OrderPreviewUseCase` as the controller's port, keep `ApplicationModules.of(...).verify()` as an **independent architecture gate**, and leave `@ApplicationModuleTest`'s automatic verification enabled by default. When team policy requires intra-module web → application layering, enforce it with ArchUnit. In CI, consider a change green only when **both HTTP behavior and module architecture are protected**, alongside database/event/integration tests matching system scope.

### References

- [Spring Modulith 1.4 — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/1.4/verification.html)
- [Spring Modulith 1.4 — ApplicationModuleTest API (`verifyAutomatically`)](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — Fundamentals, Named Interfaces, and Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/1.4/fundamentals.html)
- [Spring Boot 3.5 — `@WebMvcTest` API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/web/servlet/WebMvcTest.html)
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
- [ArchUnit — User Guide, Package Dependency Checks](https://www.archunit.org/userguide/html/000_Index.html#_package_dependency_checks)
