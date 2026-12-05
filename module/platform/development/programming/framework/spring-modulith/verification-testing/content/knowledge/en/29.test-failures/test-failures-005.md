# Named Interface Package Mismatch Errors

## Learning Objectives

In the **Test failure** chapter of the **Spring Modulith Verification & Testing** module, module structural errors do not stem solely from circular dependencies or accessing an internal repository. A subtler bug arises when a team **has declared `@NamedInterface`**, yet places the annotation in a **different package** from the one containing the API imported by the consuming module. Java can still compile, some module tests still start, yet `ApplicationModules.verify()` checks whether the dependency genuinely passes through an exposed API.

After this lesson, you will be able to:

- Explain the difference between an **application module**, a **Java package**, a **named interface**, and a **Spring bean name**.
- Identify why `@NamedInterface("availability")` in `inventory.spi` does not automatically expose `inventory.api.StockAvailability`.
- Read an architecture error involving a named interface to pinpoint the **source module, target module, referenced type, and currently exposed package**.
- Place `package-info.java` and declare `package` accurately for the API package, while configuring `allowedDependencies = "inventory :: availability"` consistently.
- Write `ApplicationModules.of(…).verify()` and `@ApplicationModuleTest` + `PublishedEvents` tests to safeguard **architecture** and **behavior**, respectively.
- Distinguish named interface errors from `NoSuchBeanDefinitionException` caused by narrow bootstrap, classpath errors, and Spring component scanning errors.
- Avoid "fixing" errors by making `internal` public, enabling app-wide scanning, or loosening `allowedDependencies` arbitrarily.
- Put architectural gates into CI alongside event, database, and integration tests to prevent regressions.

## 1. Four Concepts Easy to Confuse

Suppose a Java 17+, Spring Boot, and Spring Modulith application has three direct subpackages beneath `com.example.shop`:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   └── ...
├── inventory
│   ├── api
│   │   └── StockAvailability.java
│   ├── spi
│   │   └── package-info.java
│   └── internal
│       └── StockAvailabilityAdapter.java
└── billing
    └── ...
```

Under common default detection, `orders`, `inventory`, and `billing` are three **application modules**. The packages `inventory.api`, `inventory.spi`, and `inventory.internal` are **subpackages of the same inventory module**; they do not automatically become three independent modules.

| Concept | Example | Function |
| --- | --- | --- |
| **Application module** | `inventory` | Ownership boundary for a business capability; Spring Modulith analyzes dependencies between modules |
| **Java package** | `com.example.shop.inventory.api` | Namespace containing classes and `package-info.java` |
| **Named interface** | `availability` | Logical name of an intentionally exposed part of a module's API |
| **Bean name** | `stockAvailabilityAdapter` | Identifier of a Spring bean in the ApplicationContext |

**A named interface is not a Java interface**, despite sharing the word "interface". It is an **API group of an application module** that other modules are permitted to depend on under architectural rules.

Most importantly: `@NamedInterface("availability")` placed on a package **does not automatically search for classes named `Availability`** and **does not automatically search for classes in package `api`**. The annotation attaches to the package declared by `package-info.java`; the name `availability` is the logical label for that API.

### 1.1. Being Java `public` Is Not Enough

An interface like:

```java
package com.example.shop.inventory.api;

public interface StockAvailability {
    boolean isAvailable(String sku);
}
```

can be imported from `orders` because it is `public` by Java rules. However, if `inventory.api` has not been recognized by Spring Modulith as part of `inventory`'s public API, a dependency from `orders` can still **violate module boundaries**.

In particular, a `public` class in `inventory.internal` can still be an implementation detail and should not be used directly by other modules.

## 2. Error Scenario: Annotation in spi, Interface in api

The team wants the `orders` module to use `inventory`'s public port `StockAvailability`, permitting dependencies only on the API group called `availability`.

However, the files were created like this:

```text
src/main/java/com/example/shop/inventory/
├── api/
│   └── StockAvailability.java              ← Type imported by orders
├── spi/
│   └── package-info.java                   ← Annotation sits here
└── internal/
    └── StockAvailabilityAdapter.java
```

**Misplaced** content:

```java
// File: inventory/spi/package-info.java
@org.springframework.modulith.NamedInterface("availability")
package com.example.shop.inventory.spi;
```

While the actual interface lives at:

```java
// File: inventory/api/StockAvailability.java
package com.example.shop.inventory.api;

public interface StockAvailability {

    boolean isAvailable(String sku);
}
```

And `orders` imports:

```java
import com.example.shop.inventory.api.StockAvailability;
```

The `@NamedInterface("availability")` above declares a **named interface for package `inventory.spi`**, not for `inventory.api`. Therefore, creating a named interface with the right name **is not enough** if it does not contain the API types intended to be exposed.

### 2.1. Wrong vs. Right Diagram

```mermaid
flowchart TB
    subgraph WRONG["Wrong: named interface mismatches package"]
        O1["orders.OrderPlacementService"] --> A1["inventory.api.StockAvailability"]
        N1["@NamedInterface availability on inventory.spi"] -. "does not expose StockAvailability" .-> A1
    end
    subgraph RIGHT["Right: named interface attached to package holding API"]
        O2["orders.OrderPlacementService"] --> A2["inventory.api.StockAvailability"]
        N2["@NamedInterface availability on inventory.api"] --> A2
        I2["inventory.internal.StockAvailabilityAdapter"] -. "implements" .-> A2
    end
```

The diagram emphasizes the **alignment between the annotated package and the type's package**. The `orders → inventory` dependency can become valid after fixing, provided no other rule is violated, such as cycles or `allowedDependencies`.

## 3. Where Does the Error Surface and How Do You Read It?

An architecture test can be written as:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void applicationModuleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the `@SpringBootApplication` class at the root package of the sample application. This test **does not need `@SpringBootTest`**: it validates the module model without instantiating every Spring bean.

When the model detects that `orders` depends on `inventory.api.StockAvailability` while that package is not properly exposed, the test can fail with a message about a **module dependency on an unexposed type**. A concise log **illustrating the meaning**, not a verbatim quote across every Spring Modulith version:

```text
Module dependency verification failed.

Module: orders
  depends on com.example.shop.inventory.api.StockAvailability
  from com.example.shop.orders.OrderPlacementService

The referenced type is not exposed by module inventory.

Configured named interface: inventory :: availability
Annotated package: com.example.shop.inventory.spi
Referenced package: com.example.shop.inventory.api
```

**Warning about the illustrative log:** The "Annotated package" and "Referenced package" lines above are details **synthesized from source by an investigator**, with no guarantee Spring Modulith always prints every line in that exact format. Message formatting and check timing can vary across versions.

When reading a real error, fill in a table for yourself:

| Question | Example to record |
| --- | --- |
| What is the source module? | `orders` |
| What is the source type creating the dependency? | `orders.OrderPlacementService` |
| What is the target type? | `inventory.api.StockAvailability` |
| Which module owns the target type? | `inventory` |
| Expected named interface? | `inventory :: availability` |
| Which package is `@NamedInterface` declaring? | `inventory.spi` — **wrong** |
| Which package contains the type to expose? | `inventory.api` |

### 3.1. When Is the Issue a Wrong Name Instead of a Wrong Package?

There is also the case where `package-info.java` is placed in the **right** `inventory.api` package, yet the annotation is:

```java
@org.springframework.modulith.NamedInterface("stock")
package com.example.shop.inventory.api;
```

Meanwhile the `orders` module declares `allowedDependencies = "inventory :: availability"`. Here **the package contains the right type**, but **the named interface name in the dependency rule does not match** the name actually declared.

Two error types to distinguish:

1. **Wrong package:** `@NamedInterface("availability")` placed on `inventory.spi`, while the type sits in `inventory.api`.
2. **Wrong name:** annotation on `inventory.api` yet named `stock`, while `allowedDependencies` references `availability`.

A test can encounter **both** if someone both restructures packages and renames an API without updating the rule.

## 4. Proper Fix: Put package-info.java in the Same Package Holding the API

Suppose the team decides inventory's public API must be `inventory.api.StockAvailability` with the named interface `availability`. The right structure:

```text
src/main/java/com/example/shop/inventory/
├── api/
│   ├── package-info.java
│   └── StockAvailability.java
└── internal/
    ├── StockReader.java
    └── StockAvailabilityAdapter.java
```

**Correct** file contents:

```java
// File: src/main/java/com/example/shop/inventory/api/package-info.java
@org.springframework.modulith.NamedInterface("availability")
package com.example.shop.inventory.api;
```

`StockAvailability.java` stays in the **same package**:

```java
// File: src/main/java/com/example/shop/inventory/api/StockAvailability.java
package com.example.shop.inventory.api;

public interface StockAvailability {

    boolean isAvailable(String sku);
}
```

**Three values must match consistently:**

1. Source path: `inventory/api/package-info.java`.
2. Package statement: `package com.example.shop.inventory.api;`.
3. Package of the exposed type: `package com.example.shop.inventory.api;`.

The `@NamedInterface("availability")` annotation gives that API package the **logical name** `availability`; it does not rename the Java package to `inventory.availability`.

### 4.1. Watch Out for Filenames and Source Set Locations

`package-info.java` is a special Java file holding package-level metadata. Common mistakes:

- Placing the file in `inventory/spi` while writing a comment "API is inventory.api".
- Placing the file in `src/test/java` while production types are analyzed from `src/main/java`, causing tests/model builders not to observe the metadata as intended.
- Copying the file into `inventory/api` while leaving `package com.example.shop.inventory.spi;` unchanged.
- Changing `StockAvailability`'s package from `inventory.api` to `inventory.publicapi` without moving the metadata accordingly.
- Misspelling annotation names or imports, causing compile errors before even reaching verification.

Do not rely only on the directory location shown in your IDE. **The compiled `package` statement and metadata** are what Spring Modulith reads when constructing the model. Projects with non-standard source layouts must ensure the file is included in the proper compilation sources.

### 4.2. Do Not Put @NamedInterface on Implementation Details as a “Quick Fix”

If `orders` only needs to ask whether stock is available, expose `StockAvailability` and keep `StockReader`/repositories in `inventory.internal`. Do not move a JPA repository into `inventory.api` just because `verify()` is red.

The goal is **separating contracts from implementations**:

```text
orders
  └── imports inventory.api.StockAvailability   [public contract]

inventory.internal.StockAvailabilityAdapter
  ├── implements inventory.api.StockAvailability
  └── calls inventory.internal.StockReader      [internal]
```

## 5. allowedDependencies Must Reference the Exact Named Interface Name

Spring Modulith allows restricting a source module's dependencies via `@ApplicationModule(allowedDependencies = …)`.

File `src/main/java/com/example/shop/orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory :: availability")
package com.example.shop.orders;
```

Here:

- `inventory` is the **target application module name**, not a bean name.
- `availability` is the **declared named interface name** via `@NamedInterface("availability")`.
- `::` is the syntax identifying an API group of a module in the rule.

### 5.1. Three Similar Strings That Are Not Interchangeable

| String | Meaning | Valid identifier to reference this named interface? |
| --- | --- | --- |
| `inventory.api` | Java package name holding the interface | No |
| `availability` | Logical name of the named interface within the module | Incomplete without target module |
| `inventory :: availability` | Module name + named interface reference | **Yes** |

Do not write `allowedDependencies = "inventory.api"` expecting the framework to interpret it as a named interface name. That is a Java package, whereas the named interface identifier in the rule must match the module name and API group name.

### 5.2. Fix the Allowlist or Fix the Package?

Determine the contract first:

| Situation | Preferred fix |
| --- | --- |
| Actual API sits in `inventory.api`, yet annotation sits in `inventory.spi` | Move/update `package-info.java` to annotate `inventory.api` |
| Right package, annotation named `stock`, yet allowlist uses `availability` | Align the name per the design decision |
| Consumer tries to import `inventory.internal.StockReader` | Switch dependency to the public port; do not expose `internal` arbitrarily |
| `orders` is truly forbidden from depending on `inventory` | Change interaction direction/orchestration; do not loosen rules unreasonably |
| Multiple named interfaces exist and consumer may only use one group | Keep allowlist narrow to the exact needed group |

If the team intentionally renames `availability` to `stock`, update the annotation and referencing rules **in the same change**. Do not edit the name in `allowedDependencies` just to pass tests if doing so opens up a different API from what was intended.

## 6. Complete Example: Two Modules orders and inventory

For hands-on practice, assume a Spring Boot application with root package `com.example.shop`; Spring Modulith detects `orders` and `inventory` as two application modules. Here the inventory API is organized under the **named interface** `availability`.

### 6.1. Recommended Structure

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── package-info.java               # allowedDependencies
│   ├── OrderPlaced.java
│   └── OrderPlacementService.java
└── inventory/
    ├── api/
    │   ├── package-info.java           # @NamedInterface("availability")
    │   └── StockAvailability.java
    └── internal/
        └── StockAvailabilityAdapter.java

src/test/java/com/example/shop/
├── ArchitectureVerificationTests.java
└── orders/
    └── OrderPlacementModuleTests.java
```

Assume `ShopApplication`:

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

Illustrative Maven test dependency (Spring Modulith version managed by a Spring Boot–compatible BOM):

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

### 6.2. Public Port and Implementation of inventory

File `src/main/java/com/example/shop/inventory/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("availability")
package com.example.shop.inventory.api;
```

File `src/main/java/com/example/shop/inventory/api/StockAvailability.java`:

```java
package com.example.shop.inventory.api;

public interface StockAvailability {

    boolean isAvailable(String sku);
}
```

File `src/main/java/com/example/shop/inventory/internal/StockAvailabilityAdapter.java`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.api.StockAvailability;
import org.springframework.stereotype.Service;

@Service
class StockAvailabilityAdapter implements StockAvailability {

    @Override
    public boolean isAvailable(String sku) {
        // Example: valid SKU items are currently available.
        return sku != null && !sku.isBlank();
    }
}
```

The adapter belongs to the `inventory` module; merely implementing the interface inside the same module creates no cross-module violation. In production, the implementation might read a JPA repository or call an external warehouse; those details should never be imported directly by `orders`.

### 6.3. Module orders Restricted to inventory :: availability

File `src/main/java/com/example/shop/orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory :: availability")
package com.example.shop.orders;
```

File `src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        String sku) {
}
```

File `src/main/java/com/example/shop/orders/OrderPlacementService.java`:

```java
package com.example.shop.orders;

import com.example.shop.inventory.api.StockAvailability;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final StockAvailability stockAvailability;
    private final ApplicationEventPublisher publisher;

    public OrderPlacementService(
            StockAvailability stockAvailability,
            ApplicationEventPublisher publisher) {
        this.stockAvailability = stockAvailability;
        this.publisher = publisher;
    }

    public void place(UUID orderId, String sku) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(sku, "sku");

        if (sku.isBlank()) {
            throw new IllegalArgumentException("Blank SKU");
        }

        if (!stockAvailability.isAvailable(sku)) {
            throw new IllegalStateException("Out of stock");
        }

        publisher.publishEvent(new OrderPlaced(orderId, sku));
    }
}
```

**Single dependency direction between the two modules:** `orders.OrderPlacementService → inventory.api.StockAvailability`. It goes through the API group marked as a named interface on the right package, matching the allowlist assuming no conflicting configuration.

### 6.4. Architecture Test Protecting the Boundary

File `src/test/java/com/example/shop/ArchitectureVerificationTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void verifiesNamedInterfaceBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test ensures `orders` only uses dependencies permitted by the module model. If someone intentionally moves `@NamedInterface("availability")` to `inventory.spi` while leaving the type in `inventory.api`, the architecture gate should help detect the unexposed dependency, subject to the project's rules and module API detection settings.

**Limitation:** `verify()` is not a test verifying which SKU `StockAvailabilityAdapter` returns `true` for; nor does it spin up a database to check real inventory.

## 7. Module Tests: Valid Public API Does Not Guarantee Available Beans

Even after fixing the named interface, an `@ApplicationModuleTest` for `orders` may still hit `NoSuchBeanDefinitionException` if there is no `StockAvailability` bean in the module test context.

This is not proof that `@NamedInterface` is wrong. The reason may be that `@ApplicationModuleTest` in `STANDALONE` mode **does not bootstrap implementations from the inventory module**. Choose one of two objectives:

- **Test `orders`'s contract:** provide a test double for the public `inventory.api.StockAvailability` interface.
- **Test `orders`–`inventory` integration:** bootstrap dependent modules per design using `DIRECT_DEPENDENCIES` and configure required infrastructure.

### 7.1. Testing with @TestConfiguration and PublishedEvents

File `src/test/java/com/example/shop/orders/OrderPlacementModuleTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.shop.inventory.api.StockAvailability;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrderPlacementModuleTests.FakeInventory.class)
class OrderPlacementModuleTests {

    @Autowired
    OrderPlacementService orders;

    @TestConfiguration(proxyBeanMethods = false)
    static class FakeInventory {

        @Bean
        StockAvailability stockAvailability() {
            return sku -> sku.startsWith("AVAILABLE-");
        }
    }

    @Test
    void publishesOneEventForAvailableSku(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        String sku = "AVAILABLE-01";

        orders.place(orderId, sku);

        var placed = events.ofType(OrderPlaced.class)
                .matching(event -> orderId.equals(event.orderId()));

        assertThat(placed)
                .hasSize(1)
                .allSatisfy(event ->
                        assertThat(event.sku()).isEqualTo(sku));
    }

    @Test
    void doesNotPublishForUnavailableSku(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();

        assertThatThrownBy(() ->
                orders.place(orderId, "MISSING-01"))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("Out of stock");

        assertThat(events.ofType(OrderPlaced.class)
                .matching(event -> orderId.equals(event.orderId())))
                .isEmpty();
    }
}
```

The test does not need to instantiate a real inventory bean; it verifies the `orders` module's contract against a public port supplied from the test. Since the example uses no shared datastore, fixtures require no database cleanup.

**However, this test alone does not prove `@NamedInterface` is placed properly.** Java code can compile and test stubs can let the context run even when the API package is not exposed properly in the module model. Therefore **the architecture test in section 6.4 is mandatory** if your goal is preventing named interface errors.

### 7.2. Integration Tests When Real Implementations Are Needed

If you want to use `inventory`'s real `StockAvailabilityAdapter`:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(
        mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersInventoryIntegrationTests {
    // Inject OrderPlacementService and verify behavior with real inventory.
}
```

This is an **annotation pattern**, not a complete test class. Whether `inventory` is bootstrapped depends on the dependency graph and module detection; if the real adapter needs JPA, a datasource, or migrations, the integration test must provide that infrastructure. `DIRECT_DEPENDENCIES` verifies multi-module wiring and does not replace `ApplicationModules.verify()`.

## 8. How to Identify Error Types from Symptoms

Several symptoms look similar yet differ fundamentally:

| Symptom | Likely cause | Where to inspect |
| --- | --- | --- |
| `verify()` flags invalid dependency `orders → inventory.api.StockAvailability` | `inventory.api` is not exposed properly as a named interface | `inventory/api/package-info.java`, source package, module model |
| `verify()` does not recognize `inventory :: availability` as expected | Named interface name or module ID mismatch | `@NamedInterface("...")`, `allowedDependencies`, module naming |
| `verify()` reports `orders → inventory.internal.StockReader` | Consumer imports an implementation detail, not a misplaced API file | Imports from orders, inventory public port |
| `verify()` reports a cycle | Bidirectional module dependency, including via event types | Entire dependency graph |
| `Failed to load ApplicationContext` + `NoSuchBeanDefinitionException` | Implementation bean absent from test context or wrong profile/scan | Bootstrap mode, `@TestConfiguration`, bean registration |
| `BeanDefinitionOverrideException` | Two definitions share the same bean name | `@Bean`/`@Component`, test config |
| `ClassNotFoundException` | Class missing at runtime | Build/classpath |
| `PublishedEvents` lacks `OrderPlaced` | Context runs, yet service fails to publish or business branch rejects | Service, fixtures, matching predicate |
| `Scenario` timeout | Async/post-commit listener incomplete, wrong condition or scope | Transaction, listener, executor, correlation |

**Summary of the classification rule:** The architecture verifier asks **is this dependency allowed?**; the Spring Context asks **is there a matching bean to inject?**; event assertions ask **did business logic produce the expected event?**

### 8.1. Case Where @NamedInterface Has the Right Name Yet Still Fails

For example:

```text
inventory/api/package-info.java:
  @NamedInterface("availability")
  package com.example.shop.inventory.api;

orders/package-info.java:
  @ApplicationModule(allowedDependencies="inventory :: availability")

orders/OrderPlacementService.java:
  import com.example.shop.inventory.internal.StockReader;
```

The named interface is right and the allowlist is right, yet the code **still depends on an internal type**. This is a separate dependency and is checked independently. Fix the import to `inventory.api.StockAvailability`; do not touch the already-valid `@NamedInterface`.

### 8.2. Case Where Package Was Changed Without Updating Imports

If you move `StockAvailability` from `inventory.spi` to `inventory.api` to match the contract, every import and configuration using that type must be updated:

```java
// Old: import no longer valid after refactoring
import com.example.shop.inventory.spi.StockAvailability;

// New: interface moved to api
import com.example.shop.inventory.api.StockAvailability;
```

The source will need recompilation. A `cannot find symbol` error after moving a class is a **Java compilation error**, not an `ApplicationModules.verify()` error; fix compilation first, then run the architecture gate.

## 9. Reading package-info.java Correctly

A valid `package-info.java` file for a named interface looks like:

```java
@org.springframework.modulith.NamedInterface("availability")
package com.example.shop.inventory.api;
```

When reading the file, check:

1. **Annotation type:** `org.springframework.modulith.NamedInterface`, not another similarly named annotation.
2. **Declared name:** `availability` accurately, including casing and whitespace if the project has conventions.
3. **Package statement:** must be `com.example.shop.inventory.api` matching the API to expose.
4. **File location:** compiled from the right source set, typically `src/main/java/com/example/shop/inventory/api/package-info.java`.
5. **API type:** `StockAvailability` also belongs to `com.example.shop.inventory.api`.
6. **Module root:** does the parent package `com.example.shop.inventory` match the `inventory` application module?
7. **Consumer restriction:** `allowedDependencies = "inventory :: availability"` uses the exact module and interface names.

If you only edit comments inside the file while forgetting the `package` statement, Spring Modulith will not recognize the interface in the intended package. **Folder names are review clues; the compiled package name is the technical fact to verify.**

### 9.1. Are Subdirectories Automatically Exposed?

Do not assume marking `inventory.api` automatically exposes every deeply nested subpackage such as `inventory.api.internal` as intended by design. The exact scope of a named interface depends on how it is declared and the package/type rules of your Spring Modulith version.

Safe practice in the example: put the public interfaces to expose **directly in the annotated `inventory.api` package**; keep implementations in `inventory.internal`. If you add more API groups, declare them explicitly and verify with an architecture test rather than assuming all subpackages become public automatically.

### 9.2. Should @NamedInterface Be Placed on Individual Types?

Some patterns/versions allow placing annotations at different points depending on supported Spring Modulith APIs. In this lesson we choose **package-level annotation via `package-info.java`**, because it makes the exposed interface group explicit via the package owning the types.

When a project requires selectively exposing individual types, check the supported API and declaration style in your exact Spring Modulith version before making changes. Do not move annotations around arbitrarily assuming semantics remain identical.

## 10. Checklist for Handling Named Interface Errors

A repeatable workflow for every pull request:

### Step 1 — Gather Architecture Violation Evidence

Identify the JUnit test containing `ApplicationModules.of(ShopApplication.class).verify()` and read the corresponding violation list. Do not start by changing bean configurations.

### Step 2 — Pinpoint the Source → Target Module Edge

For example:

```text
source module: orders
source type: orders.OrderPlacementService
target module: inventory
target type: inventory.api.StockAvailability
expected API: inventory :: availability
```

### Step 3 — Compare Three Locations

Cross-check:

```text
inventory/api/StockAvailability.java
  package com.example.shop.inventory.api;

inventory/api/package-info.java
  @NamedInterface("availability")
  package com.example.shop.inventory.api;

orders/package-info.java
  @ApplicationModule(allowedDependencies="inventory :: availability")
  package com.example.shop.orders;
```

If any one of them differs, fix it according to the API contract chosen by the team.

### Step 4 — Ensure Consumer Imports Only Exposed Types

Look for dependencies on `inventory.internal`, repositories, or implementation DTOs. If found, refactor through a public port rather than exposing the whole internal package.

### Step 5 — Check Cycles and Remaining Rules

A valid named interface does not guarantee the module graph is acyclic. If `inventory` imports back from `orders`, the verifier can still report a cycle. Handle each violation rather than tweaking just one annotation line.

### Step 6 — Re-run the Architecture Test

When execution is permitted in the project environment, illustrative command for Maven Wrapper:

```bash
./mvnw -Dtest=ArchitectureVerificationTests test
```

Or with Gradle Wrapper:

```bash
./gradlew test --tests "com.example.shop.ArchitectureVerificationTests" --stacktrace
```

These are **reference commands**; this lesson does not claim they were run. If violations remain, read the updated output and keep fixing real module dependencies.

### Step 7 — Re-run Module Behavior Tests

After fixing packages/imports, run `OrderPlacementModuleTests` to verify `PublishedEvents` and rejection behavior for unavailable SKUs. If the test context hits a missing bean, add a stub or appropriate bootstrap mode instead of loosening named interface exposure.

### Step 8 — Run Integration Tests When Implementations Change

If refactoring touches inventory implementations, repositories, or transactions, run the corresponding integration tests. A passing architecture test does not prove DB schemas or post-commit event listeners work.

## 11. Anti-Patterns to Avoid

| Anti-pattern | Why it is wrong | Fix |
| --- | --- | --- |
| Editing only the annotation name without checking package | Named interface has the right name yet lacks the type | Cross-check `package-info.java` and API's package |
| Renaming the Java package to match the named interface name | Logical name and Java package do not have to be identical | Keep sensible API structure, use `inventory :: availability` |
| Using `allowedDependencies = "inventory.api"` | Confuses Java package with module/named interface syntax | Use module name and named interface name |
| Exposing all of `inventory.internal` | Loses encapsulation; consumers couple to implementations | Expose a small public port |
| Opening app-wide component scan | Does not fix architectural dependencies, widens test scope | Fix package/annotation/allowlist |
| Using `@MockBean` to "pass verify" | Runtime mock beans do not delete invalid imports from source | Refactor structural dependencies |
| Loosening allowlist for every module | Defeats the purpose of constraining coupling | Permit only approved dependencies |
| Moving annotation into `src/test/java` | Production metadata may not be analyzed as expected | Keep API metadata in the main source set |
| Running only `@ApplicationModuleTest` | Behavior tests can pass even when exposure is invalid | Run `ApplicationModules.verify()` separately |
| Running only architecture tests | Does not verify wiring/DB/event handling works | Combine with module and integration tests |
| Ignoring Java compile errors after moving types | Never reaches the architecture verification step | Fix imports/classpath first |

## 12. Impact on Databases, Events, and Listeners

Named interfaces control **API dependencies**, not transactions or when an event is processed.

### 12.1. Database Repositories

If `inventory.internal.StockRepository` is a JPA repository, adding `@NamedInterface` to `inventory.api` does not automatically expose the repository to `orders`. The orders module should call public `StockAvailability`; inventory's implementation owns database queries. For integration tests, valid datasource, migrations, and transactions are required.

If a `STANDALONE` module test uses a test stub, it **does not prove** SQL/ORM works. Separate repository or module integration tests are needed.

### 12.2. Public Event Contracts

When `orders` publishes `OrderPlaced`, another module can listen via `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener` depending on design. Importing another module's event type is still a **Java code-level dependency**; Spring Modulith can still check dependency direction and cycles.

If the event contract resides in a named interface of the producer module, consumers must follow the exposed API and dependency rules. Do not assume using events automatically avoids all architectural violations.

### 12.3. Async/AFTER_COMMIT

A passing architecture gate does not prove an async listener finished or committed to its database. `PublishedEvents` can record the source event while downstream side effects have not completed. When the contract includes post-commit listeners, use `Scenario` or repository assertions after the transaction genuinely commits.

Separate the three checks:

1. **Valid dependencies:** `ApplicationModules.verify()`.
2. **Publisher emits right event:** `@ApplicationModuleTest` + `PublishedEvents`.
3. **Consumer completes:** listener/integration test, `Scenario`, repository assertions when needed.

## 13. CI Quality Gates to Block Package Regressions

In **Spring Modulith Verification & Testing**, module architecture is a contract that must be re-verified on every source change. A team might accidentally move `StockAvailability` to another package or rename `@NamedInterface` without updating consumers.

| Gate | Objective | Cases that should fail |
| --- | --- | --- |
| **Compile** | Valid package names, classpath, and imports | Source moves break old imports |
| **Architecture** | `ApplicationModules.of(…).verify()` | Named interface package mismatch, internal imports, cycles, wrong allowlists |
| **Module tests** | `@ApplicationModuleTest` | Missing bean/test fixture or broken event logic |
| **Event assertions** | `PublishedEvents` | Missing/duplicate events, wrong payload |
| **Listener integration** | `Scenario`, transaction assertions | Listener fails to complete or rolls back |
| **Database integration** | Repositories/migrations | Invalid schema or unpersisted side effects |

### 13.1. Place the Architecture Gate Near the Start of the Pipeline

A pure architecture test like `ApplicationModules.verify()` is typically lighter to run than an integration test involving a database, broker, and multiple modules. Thus it can run fast alongside unit tests early in the pipeline, before heavy integration tests begin.

When the architecture gate fails, record:

- Source and target modules, plus the Java type causing the dependency.
- Where `package-info.java` declared `@NamedInterface`.
- The `allowedDependencies` value of the source module, if any.
- The package location of the referenced API type.
- Any other dependency edges/cycles reported by the verifier.

Do not "fix" failures by removing `verify()` from CI: that removes the guardrail catching package regressions after every refactor.

### 13.2. Checklist for Pull Requests Changing Public APIs

Before merging:

1. Does the API package have `@NamedInterface` metadata with the right name and right package?
2. Do consumers import the properly exposed type?
3. Does the `allowedDependencies` list still reflect the architectural decision?
4. Did any new module or package move alter ownership?
5. Has the architecture test run with zero violations?
6. Have module tests for affected publishers/consumers run?
7. If DB adapters or listeners changed, have the corresponding integration tests run?

Separate **actually executed** checks from remaining steps; never claim the suite is green merely because source files were edited.

## 14. Practice Exercises

Taking the `orders` and `inventory` structure from section 6, proceed in order:

1. **Create the package mismatch error:** move `@NamedInterface("availability")` to `inventory/spi/package-info.java`, keeping `StockAvailability` in `inventory.api`. Predict that the architecture test will report an unexposed dependency.
2. **Read the violation:** record source module `orders`, target module `inventory`, type `StockAvailability`, and the package the annotation currently belongs to.
3. **Fix the package:** move `package-info.java` into `inventory/api` and use `package com.example.shop.inventory.api;`. Do not move the adapter/repository out of `internal`.
4. **Name mismatch error:** keep the right package yet change the annotation to `@NamedInterface("stock")`, while `orders` still uses `allowedDependencies = "inventory :: availability"`. Explain the difference between a name error and a package error.
5. **Fix the name:** align the named interface name and dependency rule per an explicit decision, then re-run the architecture test.
6. **Confusing Java package with named interface:** try using `inventory.api` in the allowlist and explain why that is not the expected named interface identifier.
7. **Internal leak:** change the import in `OrderPlacementService` to a class in `inventory.internal`. Explain why a correct API annotation still does not legitimize that import.
8. **Module behavior:** use `@ApplicationModuleTest` with a `StockAvailability` stub; verify one `OrderPlaced` for an in-stock SKU and zero events for an out-of-stock SKU.
9. **Narrow bootstrap:** remove the stub in a `STANDALONE` test to observe `NoSuchBeanDefinitionException`; distinguish a Spring bean error from an architecture violation.
10. **Real integration:** use `DIRECT_DEPENDENCIES` when a real adapter is needed, and prepare DB/migrations if the implementation moves to JPA.
11. **CI:** write a public API package review checklist and require `ApplicationModules.verify()` to run whenever `package-info.java` or `allowedDependencies` changes.

**Completion criteria:** the learner distinguishes *interface name* from *Java package*, pinpoints the exact location to fix, avoids exposing implementations, understands why a module test with a stub can pass while verify fails, and knows how to organize complementary quality gates.

## 15. Self-Check Questions

**Question 1.** `@NamedInterface("availability")` is in `inventory.spi.package-info.java`, while `StockAvailability` is in `inventory.api`. Has the annotation exposed that interface?

**Answer:** Not in the sample layout. A package-level annotation attaches to `inventory.spi` and does not automatically expose types in `inventory.api`. Metadata must be placed on the package owning the API or the API grouping must be redesigned intentionally.

**Question 2.** Must `availability` be a Java package name?

**Answer:** No. It is a logical label of the named interface; the Java package can remain `com.example.shop.inventory.api`. Rule strings combine module name and label, e.g., `inventory :: availability`.

**Question 3.** If the named interface is on the right package yet `allowedDependencies` specifies `inventory :: stock`, what error can occur?

**Answer:** The dependency rule references a different name from the declared named interface. Align the names per the contract; do not fix it by exposing additional internal types.

**Question 4.** `@ApplicationModuleTest` with a `StockAvailability` test stub passes. Does that prove `@NamedInterface` is right?

**Answer:** No. Module tests check Spring wiring and behavior within the bootstrap scope; test stubs can work even if source dependencies are not validly exposed. `ApplicationModules.verify()` is required.

**Question 5.** Why shouldn't you turn `inventory.internal.StockRepository` into a public API just to make the verifier pass?

**Answer:** A repository is a persistence detail owned by inventory. Exposing it couples consumers deeply to the implementation; a small public port keeps the architecture evolvable.

**Question 6.** Does `ApplicationModules.verify()` passing prove an async listener persisted data after commit?

**Answer:** No. The verifier checks module architecture; async processing, transactions, and database persistence must be verified separately using `Scenario`, repository assertions, or integration tests.

**Question 7.** After moving `StockAvailability` between packages, the build reports `cannot find symbol`. Is that a named interface error or something else first?

**Answer:** It is a compile error caused by outdated imports or classpath. Fix Java compilation first, then run architecture verification to check dependency rules.

**Question 8.** If a cycle `orders → inventory → orders` exists, will fixing `@NamedInterface` guarantee `verify()` passes?

**Answer:** No. Named interfaces only govern API exposure, whereas cycles are an independent rule. You must address dependency direction or extract orchestration.

## Conclusion

**Named interface package mismatch errors** are **application module API boundary** issues: an annotation may carry the right name yet sit on a package that does not hold the type the consumer is using. Cross-check the **public type's package**, **compiled `package-info.java`**, **`@NamedInterface` name**, and **`allowedDependencies`** before refactoring. In Spring Modulith, `ApplicationModules.verify()` catches dependency issues that the Java compiler and `@ApplicationModuleTest` do not necessarily catch; `PublishedEvents`, `Scenario`, and repository tests safeguard behavior once the architecture is valid. Putting all of them in CI prevents broken package moves, API exposure mistakes, or bad dependency rules from reaching the main branch.

## References

- [Spring Modulith Reference — Application Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html#fundamentals.application-modules.explicitly-named-interfaces)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Javadoc — NamedInterface](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Spring Modulith Javadoc — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith Javadoc — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Framework Reference — Annotation-based container configuration](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config.html)
