# Architectural Tests for Dependencies and Packages

> **Chapter:** Test types  
> **Training Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Focus:** Building automated architectural tests using `ApplicationModules.verify()` to detect invalid dependencies, dependency cycles, and access to packages outside an application module's API; adding package rules with ArchUnit and integrating them into a CI quality gate.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Read a package structure to identify **application modules**, public APIs, and internal implementation under Spring Modulith's default model.
2. Write a JUnit **architectural test** calling `ApplicationModules.of(...).verify()`, without booting the full Spring Boot application context.
3. Identify three common violations: cyclic dependencies, references to another module's `internal` package, and dependencies outside the allowed list.
4. Declare dependency contracts with `@ApplicationModule(allowedDependencies = ...)` and selectively expose a package with `@NamedInterface`.
5. Distinguish **Java `public`** visibility from **module API** boundaries verified by Spring Modulith.
6. Use custom ArchUnit rules to check layer or package relationships *inside* a module when required by additional architectural constraints.
7. Design negative tests and CI quality gates to block changes that break architecture while pairing with `@ApplicationModuleTest` and integration tests to catch behavioral regressions.

**Expected outcome:** A developer who accidentally adds an import from `orders` to an internal JPA entity of `inventory`, or introduces a dependency cycle between two modules, receives an architectural test failure directly on the pull request before the code is integrated.

## 2. What Do Architectural Tests Verify?

A Spring Boot application can function correctly while its modules grow increasingly entangled: a controller in one module injects another module's repository, a service imports an internal DTO from another package, or two modules reference each other's implementations. These flaws may stay hidden during unit tests and might not immediately break an E2E flow. Over time, however, they make development, refactoring, isolated testing, and future service extraction much harder.

An **architectural test** checks program structure as an executable contract:

- Which modules are recognized as functional units?
- Which module depends on which?
- Do those dependencies form any cycles?
- Does a calling module access only the target module's **public API**?
- When the architecture restricts allowed dependencies, does the source code adhere to that whitelist?
- Do layers within the same module follow the intended direction (e.g., HTTP adapters do not directly access persistence adapters)?

Illustrative healthy model diagram:

~~~mermaid
flowchart LR
    O["orders<br/>application module"] --> S["inventory::spi<br/>named interface"]
    N["notifications<br/>application module"] --> OA["orders API<br/>OrderPlaced"]
    S --> I["inventory.internal<br/>implementation"]
    subgraph B["inventory module"]
        S
        I
    end
~~~

In this model, `orders` uses a **port** of `inventory` via a named interface, while `notifications` only consumes an event published on the `orders` API. Source-code dependencies have clear directionality.

**Key point:** Architectural tests verify **structure**. They do not verify that beans inject cleanly, transactions commit properly, repositories query accurately, or event listeners succeed. Those questions belong to `@ApplicationModuleTest` and corresponding integration tests.

## 3. How Spring Modulith Detects Modules and Packages

Suppose the application has root package `com.example.shop` with startup class:

**`src/main/java/com/example/shop/ShopApplication.java`**

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

With the **default module detection strategy**, direct subpackages underneath the main application package can become application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/                           # application module "orders"
│   ├── package-info.java
│   ├── PlaceOrder.java                # default API
│   ├── OrderPlaced.java              # default API
│   └── internal/
│       ├── OrderApplicationService.java
│       └── persistence/
│           └── OrderRepository.java
├── inventory/                        # application module "inventory"
│   ├── package-info.java
│   ├── spi/
│   │   ├── package-info.java          # named interface
│   │   └── StockReservation.java
│   └── internal/
│       ├── InventoryReservationService.java
│       └── persistence/
│           └── InventoryJpaEntity.java
└── notifications/                    # application module "notifications"
    ├── OrderNotification.java        # default API
    └── internal/
        └── OrderPlacedListener.java
~~~

This is an illustrative layout; Spring Modulith also supports custom module detection strategies. If a project uses a custom strategy, confirm the actual module model before concluding which packages belong to which module.

### Default API vs. Internals

| Class location | Example | Meaning for other modules |
| --- | --- | --- |
| Module root package | `orders.OrderPlaced` | Part of `orders`'s default API |
| Unexposed subpackage | `orders.internal.OrderApplicationService` | Internal implementation; other modules must not access directly |
| Repository nested under `internal` | `inventory.internal.persistence.InventoryJpaEntity` | Not cross-module API |
| Subpackage annotated with `@NamedInterface` | `inventory.spi.StockReservation` | Exposed as a named API, usable per allowed contract |

**`public` in Java does not mean "public API" in Spring Modulith.** A `public InventoryJpaEntity` class can still live in an internal package, and the Java compiler will permit another module to import it. Spring Modulith checks architectural boundaries at the application module model level, catching invalid dependencies even when the code compiles.

Inside the **same** application module, components may access other implementations of that module under normal Java visibility rules. If you also want to enforce internal layering rules—such as preventing controllers from using repositories directly—you need a separate ArchUnit rule (Section 10).

## 4. Minimal Architectural Test with ApplicationModules.verify()

**`src/test/java/com/example/shop/ModuleArchitectureTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void application_modules_follow_architecture_rules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
~~~

`ApplicationModules.of(ShopApplication.class)` builds the application module model from the application's root package and related configuration. `verify()` enforces Spring Modulith's architectural rules, including checking for **dependency cycles**, **access outside module APIs**, and **declared dependency restrictions**.

This test:

- Runs with plain JUnit without booting a Spring Boot context or connecting to a database.
- Needs neither `@SpringBootTest` nor `@ApplicationModuleTest`; all information needed for architecture verification is analyzed from classes and packages.
- Can run alongside unit tests in the CI `test` job.
- Fails when the dependency model breaks rules and outputs details pointing to the dependency source.

An illustrative dependency setup with Gradle Kotlin DSL, **in a project already managing compatible Spring Boot/Spring Modulith versions**:

~~~kotlin
dependencies {
    implementation("org.springframework.modulith:spring-modulith-starter-core")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}

tasks.test {
    useJUnitPlatform()
}
~~~

The library containing `ApplicationModules` may already be pulled in through the Modulith dependencies used by the project; declare only what the codebase needs and avoid duplicates. For Maven, use dependencies managed via Maven BOM and `./mvnw test`. The snippet above illustrates test configuration rather than a complete build script.

> **Important precondition:** The package/module model must be detected accurately for `verify()` to be meaningful. If parts of the codebase live outside the root package or use special module configurations, inspect the analysis scope and add appropriate rules.

## 5. Verifying Dependencies Between Modules

A **dependency between two application modules** forms when code in one module references a type or component from another module. For example, `orders`'s service uses an interface from `inventory`.

~~~java
// src/main/java/com/example/shop/orders/internal/OrderApplicationService.java
package com.example.shop.orders.internal;

import com.example.shop.inventory.spi.StockReservation;
import org.springframework.stereotype.Service;

@Service
class OrderApplicationService {

    private final StockReservation reservation;

    OrderApplicationService(StockReservation reservation) {
        this.reservation = reservation;
    }

    boolean placeOrder(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
        return reservation.reserve(sku, quantity);
    }
}
~~~

Structurally, this code creates an edge **`orders → inventory`** because `orders` requires the `StockReservation` interface belonging to `inventory`. This can be a valid relationship if the interface is exposed and the dependency is allowed.

### Expected Dependency Matrix

| Source module | Target module | Desired contract | Expected architecture outcome |
| --- | --- | --- | --- |
| `orders` | `inventory` | Use `inventory::spi` only | Valid when declared and targeting the named interface |
| `notifications` | `orders` | Use public events/API only | Valid when not violating other restrictions |
| `orders` | `notifications.internal` | No contract for internal access | Violation |
| `inventory` | `orders` | No reverse dependency needed for this ordering flow | Risk of creating a cycle with `orders → inventory` |
| `orders` | `inventory.internal.persistence` | Forbidden access to JPA implementation | Violation |

Understand that Spring Modulith analyzes **static dependencies in source code/classes**. It cannot infer dynamic invocation contracts expressed purely via strings, external configuration, or reflection. When an application communicates over HTTP, brokers, or mechanisms without direct Java code references, appropriate contract/integration tests are still required.

## 6. Three Scenarios That Fail an Architectural Test

### 6.1. Accessing Another Module's Internal Package

A developer wants to "shortcut" calling through `inventory`'s API and uses the JPA entity directly:

~~~java
// INVALID: inside orders, importing an internal
// implementation class of the inventory module.
import com.example.shop.inventory.internal.persistence.InventoryJpaEntity;
~~~

Even if `InventoryJpaEntity` is declared Java `public`, this import still crosses module boundaries. When `ModuleArchitectureTest` runs, `verify()` detects a reference to a type outside `inventory`'s exposed API.

**Fix:** `inventory` exposes an API or named interface suited to the use case, such as `StockReservation`. `orders` receives only that interface via constructor injection and never manipulates `inventory`'s entities or repositories directly.

Do not "fix" this by exposing the entire `internal.persistence` package as API. Exposing internal implementations tightly couples modules to storage details.

### 6.2. Module Dependency Cycles

Suppose `orders` uses `inventory.StockReservation`, and a developer then adds code in `inventory` referencing an application service in `orders`:

~~~mermaid
flowchart LR
    O["orders"] -->|StockReservation| I["inventory"]
    I -->|references orders API| O
~~~

This creates the cycle **`orders → inventory → orders`**. Even if each import points only to a public API and compiles cleanly, the two modules no longer have a clean one-way dependency. Spring Modulith's architecture check flags dependency cycles as violations.

Possible remedies:

1. Move orchestration to a module aligned with the business responsibility.
2. Place a genuinely shared contract in an architecturally permitted location, if design review confirms the dependency is necessary.
3. Use one-way events so interested modules react on their own, preventing producers from importing consumer implementations.
4. Separate responsibilities before adding new interfaces; **superficially relocating an interface** may only mask a design flaw.

Events do not eliminate all dependencies: consumers still depend on event types in the producer's API. Evaluate **reference direction in code** rather than looking only at runtime message flow.

### 6.3. Depending on a Module Outside the Allowed List

A module may reference a valid API package and still be disallowed from depending on that module by architectural policy.

For example, `orders` is permitted to depend only on `inventory::spi`. Later, a developer imports `com.example.shop.pricing.PricePolicy` from another `pricing` module. `PricePolicy` may be a valid API of `pricing`, yet **`orders → pricing` violates the whitelist** if the architecture does not declare that relationship.

Distinguish two questions:

- **API visibility:** Does the target type belong to an exposed interface of the target module?
- **Allowed dependency:** Is the source module permitted to depend on that target module/interface?

A dependency can pass the first check while failing the second.

## 7. Enforcing Relationships with @ApplicationModule(allowedDependencies)

Without an explicit allowed-dependencies list, architectural verification still adds value through baseline rules on module APIs and dependency cycles. To make architectural policy **more explicit and binding**, declare a dependency whitelist in the module's `package-info.java`.

For example, `orders` is allowed to use only the `spi` named interface of `inventory`:

**`src/main/java/com/example/shop/orders/package-info.java`**

~~~java
@ApplicationModule(allowedDependencies = "inventory::spi")
package com.example.shop.orders;

import org.springframework.modulith.ApplicationModule;
~~~

Notes:

- `allowedDependencies` holds **module/interface names in the Modulith model**, not Java class names.
- The pattern `inventory::spi` references a **named interface** named `spi` on the `inventory` module.
- Adding a dependency on a module outside the whitelist causes `verify()` to report a violation.
- Update the whitelist only when the architecture intentionally changes and has been reviewed; never add module names just to make tests pass.
- Restricting via a whitelist does not exempt a module from API visibility or cycle-prevention rules.

**Common mistake:** Declaring `allowedDependencies = "inventory::spi"` is not enough if `inventory.spi` has not been exposed via `@NamedInterface`. Both ends of the contract must match.

In real projects, additional API packages or allowed dependencies may differ from this example. Base the list on your agreed architecture rather than copying a single-dependency template blindly.

## 8. Selectively Exposing Packages with @NamedInterface

An application module may need to provide a set of interfaces to other modules without placing every type in the root package. `@NamedInterface` explicitly exposes **a named API package**.

**`src/main/java/com/example/shop/inventory/spi/package-info.java`**

~~~java
@NamedInterface("spi")
package com.example.shop.inventory.spi;

import org.springframework.modulith.NamedInterface;
~~~

**`src/main/java/com/example/shop/inventory/spi/StockReservation.java`**

~~~java
package com.example.shop.inventory.spi;

public interface StockReservation {
    boolean reserve(String sku, int quantity);
}
~~~

The implementation class can live inside `inventory.internal`:

**`src/main/java/com/example/shop/inventory/internal/InventoryReservationService.java`**

~~~java
package com.example.shop.inventory.internal;

import org.springframework.stereotype.Service;
import com.example.shop.inventory.spi.StockReservation;

@Service
class InventoryReservationService implements StockReservation {

    @Override
    public boolean reserve(String sku, int quantity) {
        // Illustrative contract; real implementation must handle
        // stock and transactions per application business rules.
        return quantity > 0;
    }
}
~~~

Now `orders.internal.OrderApplicationService` can depend on `inventory.spi.StockReservation` under the whitelist in Section 7. Spring can still wire the implementation bean in `inventory` at runtime, while the architectural test inspects only the **referenced type relationship**.

### Named Interfaces vs. Default API

| Design | Usage | Effect |
| --- | --- | --- |
| Type in module root | `inventory.SomePublicType` | Part of the module's default API |
| Subpackage with `@NamedInterface("spi")` | `inventory.spi.StockReservation` | Exposed as named interface `inventory::spi` |
| Unexposed subpackage | `inventory.internal.InventoryReservationService` | Internal; inaccessible to other modules |
| Source module with whitelist | `orders: inventory::spi` | Explicitly specifies permitted dependency path per contract |

Do not use named interfaces to turn an entire implementation into API. They should describe **stable contracts**—ports, interfaces, DTOs, or events—that other modules have a legitimate reason to know.

## 9. Event Testing and Package Dependencies

Another example is the `notifications` module consuming `OrderPlaced` from the `orders` module.

**`src/main/java/com/example/shop/orders/OrderPlaced.java`**

~~~java
package com.example.shop.orders;

public record OrderPlaced(long orderId) {}
~~~

**`src/main/java/com/example/shop/notifications/internal/OrderPlacedListener.java`**

~~~java
package com.example.shop.notifications.internal;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderPlaced;

@Component
class OrderPlacedListener {

    @EventListener
    void on(OrderPlaced event) {
        // React to the event per notifications business rules.
    }
}
~~~

`notifications`'s code imports `orders.OrderPlaced`, creating a **`notifications → orders`** dependency. Producer `orders` does not import `notifications`'s listener. This reduces coupling between the two modules when communicating via events.

However, importing the right API proves only that **the structural dependency is valid**. It does **not** prove:

- The listener is instantiated by Spring at runtime.
- The event is published with the right payload.
- The listener executes after commit in the intended phase.
- Asynchronous failures, retries, and the publication registry work properly.
- The consumer module's database is updated.

Those scenarios require `@ApplicationModuleTest`, cross-module integration tests, `PublishedEvents`, `Scenario`, or E2E tests with appropriate infrastructure. `ApplicationModules.verify()` is a **complementary** architectural quality gate, not a substitute for event testing.

## 10. When Do You Need Custom ArchUnit Rules?

`ApplicationModules.verify()` focuses on **relationships between application modules** and module-model rules. Some internal conventions are not necessarily default Modulith rules, for example:

- HTTP controllers in `internal.web` must not directly depend on JPA repositories/entities in `internal.persistence`.
- Domain code must not depend on Spring MVC.
- Classes in `internal.application` must not access HTTP request/response DTOs.
- Components named `*Controller` must reside in the web package per project convention.

Such rules can be expressed with **ArchUnit**; add them only when they reflect architectural decisions with real practical value.

### 10.1. Example Rule: Web Adapters Must Not Bypass Directly to Persistence Adapters

**`src/test/java/com/example/shop/AdapterPackageArchitectureTest.java`**

~~~java
package com.example.shop;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

@AnalyzeClasses(packages = "com.example.shop")
class AdapterPackageArchitectureTest {

    @ArchTest
    static final ArchRule web_must_not_depend_on_persistence =
            noClasses()
                    .that()
                    .resideInAPackage("..internal.web..")
                    .should()
                    .dependOnClassesThat()
                    .resideInAPackage("..internal.persistence..");
}
~~~

This rule inspects classes located in packages matching `..internal.web..`, and checks that they have no static dependencies on classes in packages matching `..internal.persistence..`.

**Points to understand:**

1. A controller within the same module can reference a repository without `ApplicationModules.verify()` **objecting**, because that is not a cross-module dependency.
2. The supplementary ArchUnit rule specifically blocks this direct dependency according to the team's layering policy.
3. Package patterns must match actual package naming. If the project uses `adapter.inbound`/`adapter.outbound`, update the patterns accordingly.
4. The rule inspects bytecode-level class relationships and does not replace validation or repository logic tests.

To use `@AnalyzeClasses` and `@ArchTest` with JUnit 5, ensure a compatible `com.tngtech.archunit:archunit-junit5` dependency is present. Its version may be managed by a BOM or specified explicitly in your project build.

### 10.2. Avoid Redundant or Overly Broad Rules

Do not encode every convention into ArchUnit indiscriminately. A rule like "no class may depend on `..internal..`" would forbid **classes inside the same module** from collaborating with their own implementation, producing false positives.

A good rule has:

- **Clear goal:** blocks a specific relationship that degrades the architecture.
- **Appropriate scope:** targets the right packages/modules and dependency direction.
- **Actionable message:** developers know which API or port to use instead.
- **Intentional failing example:** add a violating dependency temporarily to ensure the rule does not pass accidentally.

When the goal is protecting boundaries between application modules, **prefer `ApplicationModules.verify()`**; add direct ArchUnit rules only for constraints the Modulith model does not express.

## 11. Creating a "Red Test" to Prove the Quality Gate Catches Violations

An architectural test is only meaningful if the rule is configured properly and detects real violations. Practice exercises can confirm this with a deliberate temporary change, followed by a revert:

| Variant | Deliberate change | Expectation |
| --- | --- | --- |
| No violation | `orders` injects `inventory.spi.StockReservation` with whitelist `inventory::spi` | `verify()` passes |
| Internal package | `orders` imports a `public` class under `inventory.internal.persistence` | `verify()` fails |
| Whitelist violation | `orders` imports `pricing.PricePolicy` API while only `inventory::spi` is allowed | `verify()` fails |
| Dependency cycle | `inventory` adds an import to `orders` API when `orders` already depends on `inventory` | `verify()` fails |
| Internal layer violation | `orders.internal.web.OrderController` imports `orders.internal.persistence.OrderRepository` | ArchUnit rule in Section 10 fails |
| No architectural error, wrong business logic | `StockReservation.reserve(...)` returns the wrong result | Requires unit/module/integration tests to catch |

Experiment workflow:

1. Run `ModuleArchitectureTest` and the ArchUnit rule on the valid version: both pass.
2. Introduce **only one** violation on a practice branch.
3. Re-run the exact test: it must fail and report the dependency source.
4. Read the failure output to identify the two modules or packages involved.
5. Replace the disallowed import with the proper API/port and re-run the test.
6. Revert intentional test-breakage edits before committing.

Do not leave invalid imports or ignored failing tests around purely for demonstration. In CI, "must-fail" experiments belong in controlled exercises, never permanently in production source.

### No Need to Boot Spring to Catch Module Violations

If `OrderApplicationService` imports `InventoryJpaEntity` from another module, the architectural error already exists in the dependency graph. Running `@SpringBootTest` to catch it is unnecessary overhead. Architectural tests are faster because they inspect class and package structure directly.

## 12. Reading Failure Output and Fixing the Root Cause

Exact error messages depend on the Spring Modulith/ArchUnit version and active rules. When a test turns red, follow this diagnostic workflow:

1. **Identify the source module:** which class introduced the dependency?
2. **Identify the target:** which module/package owns the referenced type?
3. **Identify the rule:** API visibility, whitelist, dependency cycle, or custom package rule?
4. **Examine the business need:** does the caller genuinely need to know the other module's implementation?
5. **Fix the relationship:** use a module API, named interface, event, or relocate orchestration to the right module.
6. **Re-run architecture tests and related behavioral tests.**

For example, if `orders.internal.OrderApplicationService` imports `inventory.internal.persistence.InventoryJpaEntity`:

- The flaw lies in the **internal access contract**, not the Java compiler.
- Renaming `InventoryJpaEntity` to `PublicInventoryJpaEntity` does not help while the class remains in an internal package.
- Moving the entity up to the root package just to pass the test is a major API boundary change requiring architectural review, not a quick patch.
- Usually the right solution is exposing `inventory.spi.StockReservation` and keeping inventory-access logic inside `inventory`'s implementation.

When a dependency cycle is reported, inspect **both dependency directions**, not just one highlighted class. Fixing a single import can break the cycle while leaving an unwanted dependency behind.

## 13. Limits of Static Package/Dependency Verification

Architectural tests must not be oversold. `ApplicationModules.verify()` is valuable, yet it does not prove every deployment constraint:

| What you want to know | Is `verify()` enough? | Complementary test type |
| --- | --- | --- |
| Modules form no cycles and use valid APIs | Yes, within the detected model and configured rules | Can be strengthened with dependency whitelists |
| An `internal` class is statically referenced by another module | Yes, if inside the verified model scope | No HTTP test needed to catch the import |
| Services/repositories are injected properly by Spring | No | `@ApplicationModuleTest` |
| MVC routes and JSON contracts are accurate | No | `@WebMvcTest` or E2E |
| JPA queries return accurate data | No | `@DataJpaTest`/integration |
| Events are actually published with the right payload | No | `PublishedEvents`/module test |
| After-commit listeners succeed | No | Integration test with transactions/events |
| Reflection and dynamic config create hidden dependencies | Not guaranteed | Integration tests and config review |
| External services/HTTP/brokers are compatible | No | Appropriate contract/E2E tests |

If a repository organizes modules using a **non-default strategy**, misdetecting modules can cause tests to miss dependencies. Do not rely solely on `verify()` returning green; check once that all expected packages/modules are actually modeled.

### Watch Out for "shared" or "common" Packages

If `com.example.shop.common` is a direct subpackage of the application root, it **may be detected as a module** under the default strategy. Dumping every DTO, utility, and interface into `common` encourages many modules to depend on it centrally, making contracts hard to govern. Proactively decide which module owns each API, what is truly a shared library, and what warrants its own module.

### Watch Out for Compile-Time Limits

References through annotations, generic types, inherited types, or constructor parameters all create inspectable static dependencies. Conversely, relationships expressed only via strings, SQL scripts, reflection, or endpoint URLs may not show up as corresponding static references. Integration and contract tests remain necessary to protect those connections.

## 14. Combining with @ApplicationModuleTest and Behavioral Testing

In a Spring Modulith project, three groups of questions travel together:

~~~mermaid
flowchart TB
    Arch["Architecture test<br/>ApplicationModules.verify()"] --> Rule["Valid dependencies and API boundaries"]
    Mod["Module test<br/>@ApplicationModuleTest"] --> Wiring["Valid bean wiring and module logic"]
    Int["Integration/E2E test"] --> Flow["Valid transactions, events, and cross-module flows"]
    Rule --> Gate["CI quality gate"]
    Wiring --> Gate
    Flow --> Gate
~~~

For example, when `orders` calls `inventory.spi.StockReservation`:

- `ApplicationModules.verify()` proves `orders` depends on an allowed named interface, imports no internal packages, and creates no cycles.
- A unit test of `OrderApplicationService` uses a fake `StockReservation` to verify out-of-stock handling.
- `@ApplicationModuleTest` verifies module Spring beans wire properly under the selected bootstrap mode, with real dependencies or intentional replacements.
- Integration tests verify transactions and calling the real `inventory` port when behavior crosses modules.
- When `OrderPlaced` events are involved, module/event tests verify publishing and listeners, separating after-commit phases or asynchronous delivery as needed.

A passing architectural test **does not grant permission to skip** other tests; it answers a question that cannot be inferred from business test outcomes.

## 15. Adding Architectural Tests to a CI Quality Gate

Because architectural tests typically require no database or HTTP server, they fit well running **on every pull request**. A pipeline might execute:

1. Build/compile source and test code.
2. Run unit tests and architecture verification.
3. Run slice tests and `@ApplicationModuleTest`.
4. Run integration/E2E tests requiring databases or event infrastructure, potentially in a separate job if costly.
5. Allow merge only when all mandatory jobs pass.

If the project uses Gradle, an example command to run JUnit tests is:

~~~bash
./gradlew test
~~~

On Windows, the corresponding wrapper command may be `gradlew.bat test`. If you split architecture tests into a dedicated suite/job, configure `include`/tags properly so `ModuleArchitectureTest` is **never accidentally skipped**. When a build fails due to a package violation, treat it as a hard failure just like a unit test failure.

### Criteria for a Good Quality Gate

| Criterion | How to evaluate |
| --- | --- |
| Catches boundary violations | Importing `inventory.internal` from `orders` turns the test red |
| Catches dependency cycles | Adding reverse edge `inventory → orders` turns the test red |
| Enforces whitelists | Importing a module outside `allowedDependencies` turns the test red |
| Internal package rules | Controller calling repository directly turns the ArchUnit rule red if configured |
| Easy to run | Static checks require no database or broker infrastructure |
| Easy to fix | CI logs name the source class, target class, and violated rule |
| Never skipped | Tests actually run on pull requests and block merge |

Do not "fix" gate failures by deleting tests, disabling rules, or adding every module to the whitelist. If the architecture must change for new business needs, update the module contract intentionally, review the impact, and keep tests protecting the new design.

## 16. Common Errors and Misconceptions

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `verify()` passes despite tightly coupled code | Dependencies sit inside the **same module**, or module structure was not detected as expected | Check root package/module detection; add internal ArchUnit rules if needed |
| Import is Java `public` yet architecture test fails | Java `public` is not Modulith API | Use module root API or named interface |
| `allowedDependencies` rejects import of `inventory.spi` | Named interface `spi` not declared or misspelled | Check `package-info.java` and `inventory::spi` name |
| Another module uses a valid DTO yet still fails | Source module is not allowed to depend on target module per whitelist | Review and update whitelist only if architecture allows |
| Test fails with dependency cycle | Two modules reference each other in opposite directions | Align orchestration, ports, or events in one direction |
| Test passes yet startup lacks a bean | Structural verification does not boot Spring | Write `@ApplicationModuleTest` or an integration test |
| Test passes yet listener does not run | `verify()` does not check runtime event delivery | Test Spring context, listeners, and transactions in integration tests |
| ArchUnit rule flags valid classes in the same module | Package pattern is too broad | Scope packages and dependency direction per contract |
| Test is not executed by CI | Misconfigured JUnit discovery, include/exclude filters, or module build | Check test task and enforce architecture gate job |

Actual error messages vary by library version and package layout. Before changing code, confirm that active rules match the project's module model.

## 17. Hands-On Exercises

### Exercise 1 — Building a Valid Model

Create the `orders` and `inventory` structure from Section 3. Expose `inventory.spi.StockReservation` using `@NamedInterface("spi")`, then declare:

~~~java
@ApplicationModule(allowedDependencies = "inventory::spi")
package com.example.shop.orders;

import org.springframework.modulith.ApplicationModule;
~~~

Write `ModuleArchitectureTest` calling `ApplicationModules.of(ShopApplication.class).verify()` and confirm the test passes.

### Exercise 2 — Detecting Invalid Package Access

Create a `public` class in `inventory.internal.persistence`, then have `orders`'s service import that class. Re-run the test and record:

- Source/target module.
- Whether the target package is exposed.
- Why you should not fix it by exposing the JPA entity in the API.

Restore valid code using `StockReservation` or a properly designed API.

### Exercise 3 — Detecting a Dependency Cycle

With `orders → inventory` already in place, add an import from `inventory`'s implementation to an API type in `orders` to create a reverse edge. Re-run `verify()`, identify the cycle, and propose how to remove the unnecessary dependency direction. Consider the exercise complete only when the test passes again without removing rules.

### Exercise 4 — Checking Whitelists

Add a `pricing` module containing a `PricePolicy` interface in its root package. Have `orders` reference it while keeping `allowedDependencies = "inventory::spi"`. Confirm the test turns red and explain **why using a valid API can still violate a whitelist**.

### Exercise 5 — Supplementary Package Rules with ArchUnit

Create an `OrderController` in `orders.internal.web` and an `OrderRepository` in `orders.internal.persistence`. Write the ArchUnit rule from Section 10. Have the controller import the repository and confirm the rule fails, then refactor the controller to call the module's application API/port.

### Self-Assessment Questions

1. The Java compiler already enforces `public/private`. Why is Spring Modulith still needed to check module APIs?
2. Does `ApplicationModules.verify()` guarantee `@Service` beans are injected and transactions work?
3. What is the difference between `orders → inventory.spi` and `orders → inventory.internal.persistence`?
4. When is a named interface better than placing every type in the module root?
5. Why keep `verify()` in CI even when multi-module integration tests and E2E tests pass?
6. If `verify()` passes yet a controller accesses **its own** module's repository directly, what kind of test/rule catches that internal layering violation?

## 18. Key Takeaways

**Architectural tests for dependencies and packages** turn Spring Modulith design decisions into automated JUnit checks. `ApplicationModules.of(ShopApplication.class).verify()` catches dependency cycles, access outside module APIs, and violations of declared dependency whitelists. `@ApplicationModule(allowedDependencies = ...)` states allowed dependency directions explicitly, while `@NamedInterface` exposes shared API packages while keeping implementations internal.

Do not equate Java `public` with an application module's public API. When you need to enforce layering rules **inside** a module, supplement with custom ArchUnit rules. Combine architectural tests with unit tests, `@ApplicationModuleTest`, event testing, database testing, and integration/E2E tests in a **CI quality gate** to prevent both invalid dependencies and behavioral regressions.
