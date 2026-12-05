# Tags for Architectural, Module, and Integration Tests in JUnit Jupiter and Spring Modulith

## 1. Why Is Tagging Tests a CI Architecture Decision?

A **Spring Modulith** application can contain thousands of tests. Some only analyze source code to ensure modules do not have illegal dependencies; some must start a single application module with Spring TestContext; others require **real implementations of other modules** or infrastructure such as databases and message brokers. If every test always runs identically, CI can become too slow. If you only run a fast subset and omit architectural checks, the project might merge an invalid dependency even while business tests stay green.

JUnit Jupiter provides `@Tag` to **mark** test classes or methods. JUnit Platform, Gradle, Maven Surefire/Failsafe, and IDEs can use tags to **filter which tests are discovered and executed**.

A basic three-tier example:

- `architecture`: verifies architectural boundaries via `ApplicationModules.verify()`; typically **requires no Spring context startup**.
- `module`: tests the behavior of a single application module, usually with `@ApplicationModuleTest` and mocks/fakes on out-of-module APIs.
- `integration`: tests collaboration across **real implementations** of multiple modules or infrastructure such as JPA, brokers, and the full application.

**Important warning:** These are **tag naming conventions chosen by the development team**, not three special annotations provided by Spring Modulith itself. `@Tag("architecture")` does **not** automatically invoke `ApplicationModules.verify()`; `@Tag("module")` does **not** automatically start `@ApplicationModuleTest`; `@Tag("integration")` does **not** automatically spin up Testcontainers, datasources, or brokers. Only real annotations/configurations and real assertions produce test evidence.

This lesson belongs to the **JUnit integration** chapter in the **SPRING_MODULITH_VERIFICATION_TESTING** module. The overarching goal is to build skills in verifying boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, testing events, databases, and integrations, and introducing **quality gates** into CI to prevent invalid dependencies and regressions.

### Learning Outcomes

After this lesson, you will be able to:

- Design a **tag taxonomy** separating test type, target module/feature, and infrastructure requirements.
- Use `@Tag` at class/method level, apply multiple tags, and understand inheritance effects.
- Write **tag expressions** with `!`, `&`, `|`, parentheses, and `any()`/`none()`.
- Classify an `ApplicationModules.verify()` architecture test, an `@ApplicationModuleTest` module test, and an integration test with real dependencies.
- Configure tag filtering for **Gradle Kotlin DSL** and **Maven Surefire/Failsafe**, avoiding missed tests due to naming conventions and filters.
- Organize a CI pipeline with a mandatory architecture gate, fast module tests, and selective integration tests without equating tags with coverage.

## 2. Design Tags Along **Three Dimensions**, Not as an Automatic Hierarchy

A consistent convention should answer three questions:

1. **Kind of evidence:** Does the test check architectural rules, single-module behavior, or real integration?
2. **Target module/feature:** Is the test proving contracts for `order`, `inventory`, `payment`, or `notification`?
3. **Infrastructure/cost:** Does the test need a database, broker, network, or is it known to be slow?

| Dimension | Suggested Tag | Exact Meaning |
| --- | --- | --- |
| Kind of evidence | `architecture` | Runs **structural verification assertions** (Modulith, ArchUnit, or equivalent rules) |
| Kind of evidence | `module` | Focuses on **behavior/constraints of one application module** |
| Kind of evidence | `integration` | Uses **real dependencies** or integration infrastructure; may also be a module test |
| Module/feature | `order`, `inventory`, `notification` | **Primary** module/feature under verification, not necessarily every module bootstrapped |
| Scope | `application` | Whole-application test or application-level wiring |
| Infra/scenario | `db`, `event`, `broker`, `web` | Aspects genuinely covered by assertions |
| Cost | `slow` | Measured high cost or team-agreed slow classification |

Tags **do not imply automatic hierarchy**. Adding `@Tag("integration")` does not implicitly add `module`; adding `@Tag("event")` does not mean a real broker is used. Every tag needs a team definition that can be checked during code review.

### Example of One Test Carrying Multiple Tags

```java
@Tag("module")
@Tag("integration")
@Tag("order")
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrderInventoryIT {
    // Real @Test methods will use OrderService and InventoryService.
}
```

The block above only illustrates the **annotation set**, not a standalone runnable test case. The tag combination means: "This is an integration test for flows belonging to the `order` module, and it is also a module-oriented test." There is no contradiction: **one test can belong to multiple filter sets**.

| Tag Expression | Matches Test Above? | Why? |
| --- | --- | --- |
| `module` | Yes | Test has the `module` tag |
| `integration` | Yes | Test has the `integration` tag |
| `module & integration` | Yes | Test satisfies both tags simultaneously |
| `module & !integration` | No | Test is also tagged `integration` |
| `architecture` | No | Test does not check dedicated architectural rules |
| `order & integration` | Yes | Test belongs to feature `order` and `integration` |

**Practical recommendation:** Use short, stable, lowercase names without spaces. Avoid creating variants like `integration-test`, `integrationTest`, `Integration` for the same purpose unless an explicit rule dictates it.

## 3. JUnit Jupiter API: What Does `@Tag` Do and Not Do?

`@Tag` lives in `org.junit.jupiter.api.Tag` and can be placed on a **class** or **method**. It is a *repeatable* annotation, so a class/method can carry multiple tags:

```java
package com.example.shop.testing;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("module")
@Tag("order")
class TaggingExamples {

    @Test
    void checksInputValidation() {
        // Real assertions are added in the module test lesson.
    }

    @Test
    @Tag("event")
    void checksEventPublication() {
        // When running with Spring Modulith, add PublishedEvents assertions.
    }
}
```

These methods are **syntax examples without assertions**, not a suite ready for CI. Key points:

- `checksInputValidation()` inherits `module` and `order` from the class level.
- `checksEventPublication()` adds `event` at the method level; method tags **append to**, rather than replace, class tags.
- A JUnit `@Nested` class can group scenarios inside a tagged outer class. The enclosing container's tags contribute to the effective tag set of tests inside; distinguish that from Java superclass inheritance.
- Class-level `@Tag` is inherited; do not assume a tag on one test method propagates to another method.

**Do not confuse** `@Tag` with `@DisplayName` or `@Disabled`:

| Annotation | Function |
| --- | --- |
| `@Tag("architecture")` | Categorizes tests for **filtering** on JUnit Platform |
| `@DisplayName("Modules contain no cycles")` | Sets human-readable display name in IDEs/reports |
| `@Disabled("...")` | Disables tests via JUnit mechanics; not categorization |
| `@ApplicationModuleTest` | Bootstraps Spring context scoped to application modules |
| `@SpringBootTest` | Bootstraps Spring Boot test context per selected configuration |
| `@Test` | Marks a method containing verification logic for JUnit to invoke |

Tag filters normally affect **test discovery/selection**. A test filtered out of an execution plan does not necessarily show up in reports as a "skipped" test like `@Disabled` does. Therefore, **never use `skipped == 0`** to conclude that a pipeline ran every test category.

## 4. Valid Tag Syntax and Tag Expressions

JUnit Platform validates the syntax of **tag names**. After trimming, a name must be non-empty and must not contain whitespace, ISO control characters, or reserved characters `,` `(` `)` `&` `|` `!`.

| Tag | Valid? | Remarks |
| --- | --- | --- |
| `architecture` | Yes | Short, clear name |
| `module` | Yes | Selects module test group |
| `integration` | Yes | Selects integration group |
| `module-order` | Yes | Hyphens are allowed; creates no automatic link to `module` |
| `db-postgres` | Yes | Infrastructure-descriptive tag |
| `integration test` | **No** | Contains whitespace |
| `module&integration` | **No** | `&` is for **tag expressions**, not tag names |
| `order,inventory` | **No** | Comma is a reserved character |
| `!slow` | **No** | Negation belongs in **expressions**, not tag names |

Tag expressions are **Boolean expressions** used in filter configuration, not placed inside `@Tag`:

```text
architecture
module & !integration
integration & order
architecture | (module & !integration)
(module | integration) & !slow
any()
none()
```

JUnit Platform operator precedence from highest to lowest:

1. `!` — negation.
2. `&` — intersection (AND).
3. `|` — union (OR).

Parentheses express grouping clearly. Because `&` binds tighter than `|`, `architecture | module & !integration` equals `architecture | (module & !integration)`; **write explicit parentheses** in CI so code reviewers do not have to guess.

### Two Special Expressions

- `any()`: selects tests that have **at least one tag**.
- `none()`: selects tests that have **no tags at all**.

These are **filter expressions**, not valid values for `@Tag("any()")`. Using `none()` to select untagged unit tests can help audit legacy untagged tests; however, never assume every untagged test is automatically a unit test.

### Practical Filter Expressions

| Goal | Expression | What Will Not Run |
| --- | --- | --- |
| Architecture gate | `architecture` | Tests lacking the `architecture` tag |
| Light module tests without heavy integration | `module & !integration` | Module integration tests, architecture tests not tagged `module` |
| Module integration | `module & integration` | Standalone module tests |
| All integration tests | `integration` | Unit, architecture, and module tests not tagged `integration` |
| Only `order` integration | `integration & order` | Integration tests for other features |
| Fast PR gate with architecture + light modules | `architecture | (module & !integration)` | Full integration tests and untagged unit tests |
| Categorized tests, excluding slow | `any() & !slow` | Untagged tests and slow tests |
| Find uncategorized tests | `none()` | All tests carrying at least one tag |

**Pitfall:** If CI runs only `module & !integration`, architecture tests are **not automatically selected**. Nothing in JUnit considers `architecture` to be a subtype of `module`.

## 5. Preparing the Three-Group Sample Application

This walkthrough uses **Java 17+, Spring Boot 3.5, Spring Framework 6.2, Spring Modulith 1.4, and JUnit Jupiter 5** with compatible BOMs. If using Spring Boot 4 or Spring Modulith 2.x, adjust dependencies/imports for your version; the principles of categorizing with JUnit tags remain the same.

```text
src/
├── main/java/com/example/shop/
│   ├── ShopApplication.java
│   ├── inventory/
│   │   ├── InventoryAvailability.java
│   │   └── InventoryService.java
│   └── order/
│       ├── OrderPlaced.java
│       └── OrderService.java
└── test/java/com/example/shop/
    ├── ShopArchitectureTests.java
    ├── FullApplicationIT.java
    └── order/
        ├── OrderModuleTests.java
        └── OrderInventoryIT.java
```

Under default module detection, `inventory` and `order` are two application modules. `order` depends on the **public API** of `inventory` and never imports implementations from another module's `internal` package.

### Maven Dependencies

In a Maven project already declaring compatible Spring Boot parent/plugins and Spring Modulith BOM, the core dependencies are:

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

This is a dependency excerpt, **not a complete `pom.xml`**. `spring-boot-starter-test` supplies JUnit Jupiter, AssertJ, Mockito, and Spring Test; the Modulith test starter supplies `@ApplicationModuleTest` and `PublishedEvents`. With Spring Framework 6.2+, `@MockitoBean` is imported from `org.springframework.test.context.bean.override.mockito`. Core illustrative tests need neither a database nor an HTTP server.

### Root Application Class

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

### Public API of the `inventory` Module

File `src/main/java/com/example/shop/inventory/InventoryAvailability.java`:

```java
package com.example.shop.inventory;

public interface InventoryAvailability {
    boolean available(String sku, int quantity);
}
```

Real implementation in the same module:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryService implements InventoryAvailability {

    @Override
    public boolean available(String sku, int quantity) {
        return "SKU-READY".equals(sku) && quantity <= 3;
    }
}
```

### Event of the `order` Module

File `src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

### Use Case of the `order` Module

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import com.example.shop.inventory.InventoryAvailability;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InventoryAvailability inventory;
    private final ApplicationEventPublisher events;

    public OrderService(InventoryAvailability inventory,
                        ApplicationEventPublisher events) {
        this.inventory = inventory;
        this.events = events;
    }

    public UUID place(String sku, int quantity) {
        if (sku == null || sku.isBlank()
                || quantity <= 0 || quantity > 3) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }

        if (!inventory.available(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        UUID orderId = UUID.randomUUID();
        events.publishEvent(new OrderPlaced(orderId, sku, quantity));
        return orderId;
    }
}
```

The logic is simple yet sufficient to distinguish three kinds of evidence: the `order → inventory` source boundary, `order` behavior with mocked stock responses, and real integration with `InventoryService`. Next sections attach tags to the actual **verification tests**, rather than tagging just for group labels.

## 6. Architectural Test: Attaching `architecture` to a Real Verification

File `src/test/java/com/example/shop/ShopArchitectureTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
@DisplayName("Architectural boundaries between application modules")
class ShopArchitectureTests {

    @Test
    @DisplayName("Modules obey Spring Modulith dependency rules")
    void applicationModulesRespectDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class).verify()` verifies the module model at the source/bytecode level, **without starting a Spring `ApplicationContext`** for this test case. Per Spring Modulith, core structural rules include:

1. **No dependency cycles at the application module level**.
2. **No illegal dependencies on internal APIs** of other modules; `Open Application Module` variants follow their own rules.
3. **Respecting `allowedDependencies`** when a module explicitly declares dependency restrictions.

An important limitation: `verify()` enforces rules that Spring Modulith can infer or that were configured; it **does not automatically know** custom architectural rules like "controllers must never call repositories directly." For custom rules, add ArchUnit or equivalent tests with real assertions, and tag them `architecture` so CI selects them.

### An Explicit Allowed-Dependencies Rule

If `order` should only depend on the `inventory` module at the application level, you can add `src/main/java/com/example/shop/order/package-info.java` in a real project:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

This is an **optional architectural configuration** illustrated in documentation, not a required file for this sample project. If a dependency to another module is added, `verify()` now has a declared constraint to check against. Do not name tests as if the project already declared `allowedDependencies` when none is present.

### Why Should the Architecture Gate Be a Separate Test?

`@ApplicationModuleTest` currently includes automatic structural verification (e.g., `verifyAutomatically` depending on version), yet CI may run module tests **selectively** using tags. If module tests are filtered out, architectural verification must not accidentally disappear along with them.

A dedicated `@Tag("architecture")` test:

- Starts faster than tests that boot a Spring context.
- Gives clear architectural names and failure messages in CI reports.
- Fits cleanly into a **mandatory stage**, regardless of how many integration tests are selected.
- Does not depend on other tests running first to load an `ApplicationContext`.

**Warning:** Putting `@Tag("architecture")` on an empty `@Test` method **does not create a quality gate**. The actual `verify()` call or other structural assertions are what catch violations.

## 7. Module Test: `@Tag("module")` Paired with `@ApplicationModuleTest`

File `src/test/java/com/example/shop/order/OrderModuleTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import java.util.UUID;
import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("module")
@Tag("order")
@DisplayName("Order — behavior within module boundaries")
@ApplicationModuleTest
class OrderModuleTests {

    @Autowired OrderService orders;

    @MockitoBean InventoryAvailability inventory;

    @Test
    @Tag("event")
    @DisplayName("In stock → publishes OrderPlaced with matching orderId")
    void publishesOrderPlaced_whenInventoryApproves(
            PublishedEvents publishedEvents) {

        given(inventory.available("SKU-A", 2)).willReturn(true);

        UUID id = orders.place("SKU-A", 2);

        assertThat(publishedEvents.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id))
                .hasSize(1);

        then(inventory).should().available("SKU-A", 2);
    }

    @Test
    @Tag("validation")
    @Tag("event")
    @DisplayName("Blank SKU → rejects without calling inventory or publishing event")
    void rejectsBlankSku_withoutEventOrInventoryCall(
            PublishedEvents publishedEvents) {

        assertThatThrownBy(() -> orders.place(" ", 1))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("INVALID_ORDER");

        then(inventory).shouldHaveNoInteractions();
        assertThat(publishedEvents.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

Meaning of this class:

1. `@ApplicationModuleTest` **really bootstraps** the `order` application module via Spring Modulith, defaulting to `BootstrapMode.STANDALONE`.
2. `@MockitoBean InventoryAvailability` supplies a mock on the `inventory` module's public API, avoiding instantiation of the real `InventoryService`.
3. `@Tag("module")` is for **selecting the test group** on JUnit Platform and does not change how bootstrapping works.
4. `@Tag("order")` identifies the target feature/module; `@Tag("event")` on methods highlights that assertions verify events.
5. `PublishedEvents` only confirms **the event was published** in this test case; it does not prove a consumer module processed it.
6. Both tests use the real `OrderService`, yet **do not verify the `InventoryService` implementation**. Thus, do not attach `integration` merely because a Spring context exists if your team convention reserves that tag for real dependencies/infrastructure.

In JUnit, both methods carry `module` and `order` from the class tags. The event-publishing method adds `event`; the validation method adds `validation` and `event`. Hence `module & event` selects both event-related test cases, whereas `module & validation` selects only the validation test case.

**Naming limitation:** `@Tag("order")` describes **the module owning the contract under test**. It does not imply every dependency is loaded. In a `STANDALONE` module test, `inventory` is present only through a mocked API, not its real implementation.

## 8. Cross-Module Integration Test: Applying **Both** `module` and `integration`

When verifying that `order` works with the real `InventoryService` implementation, the test must change its **bootstrap mode**, not just add tags.

File `src/test/java/com/example/shop/order/OrderInventoryIT.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.modulith.test.PublishedEvents;

@Tag("module")
@Tag("integration")
@Tag("order")
@DisplayName("Order ↔ Inventory — real dependency integration")
@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderInventoryIT {

    @Autowired OrderService orders;
    @Autowired InventoryAvailability inventory;

    @Test
    @Tag("event")
    @DisplayName("Real inventory approves SKU → OrderPlaced is published")
    void placesOrder_usingRealInventoryService(PublishedEvents events) {

        assertThat(inventory.available("SKU-READY", 2)).isTrue();

        UUID id = orders.place("SKU-READY", 2);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id))
                .hasSize(1);
    }

    @Test
    @DisplayName("Real inventory rejects SKU → OrderService rejects order")
    void rejectsOrder_usingRealInventoryService() {
        assertThatThrownBy(() -> orders.place("SKU-OUT", 1))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("OUT_OF_STOCK");
    }
}
```

The second test invokes real `OrderService.place(...)` and verifies the exception when `InventoryService` returns `false` for `SKU-OUT`. Thus both **test name and assertions** describe the same integration contract, rather than testing the inventory API in isolation.

Here:

- `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` determines **module scope**.
- `@Tag("integration")` determines the **CI filter group**.
- `@Tag("module")` expresses that the test still targets **one primary module**, running alongside real dependencies.
- The `*IT.java` filename supports **Maven Failsafe** discovering integration tests by convention alongside tags.

Applying both tags is completely fine. Still, if CI uses `includeTags("module")` without excluding `integration`, this test **will still run in the fast module job**, which may not be what the team intends. Filter explicitly with `module & !integration` when the goal is lightweight module tests.

### Why Not Use Only `@Tag("integration")`?

The `integration` tag describes **kind of evidence or infrastructure**. The `module` tag describes **boundary focus**. A cross-module integration test can need both dimensions. That lets you run `integration & order` for `order` integration tests only, or `module & integration` to verify inter-module collaborations.

### Do Not Add `db` Without a Database

`InventoryService` in this example uses fixed in-memory logic and **does not access a real DB**. So tagging it `integration` is justified (the cross-module dependency is a real bean), while adding `db` would be misleading. To test a DB, you need a datasource, schema, repository, and persistence assertions.

## 9. Full-Application Integration Test: `integration` Without `module`

File `src/test/java/com/example/shop/FullApplicationIT.java`:

```java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import com.example.shop.inventory.InventoryAvailability;
import com.example.shop.order.OrderService;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@Tag("integration")
@Tag("application")
@DisplayName("Full application — startup and real bean wiring")
@SpringBootTest(
    classes = ShopApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class FullApplicationIT {

    @Autowired OrderService orders;
    @Autowired InventoryAvailability inventory;

    @Test
    void startsAndPlacesOrderWithRealInventory() {
        assertThat(inventory.available("SKU-READY", 2)).isTrue();

        UUID id = orders.place("SKU-READY", 2);

        assertThat(id).isNotNull();
    }
}
```

This is a **full Spring Boot application test** in our minimal sample app; it does not apply `@ApplicationModuleTest`'s module slicing. The `integration` tag fits because it uses real beans from both modules. The `application` tag distinguishes it from the module integration test `OrderInventoryIT`.

**Do not overclaim:** `FullApplicationIT` above checks context startup and one call path between two beans; it does **not** prove HTTP, databases, message brokers, or real transactions were tested. "Full application" refers to **bootstrap scope**, not end-to-end production infrastructure.

### Comparing the Main Test Categories

| Test | Effective Tags | Bootstrap / Assertion | Relative Speed |
| --- | --- | --- | --- |
| `ShopArchitectureTests` | `architecture` | `ApplicationModules.verify()`, no context needed | Typically fast |
| `OrderModuleTests` | `module, order`; methods add `event/validation` | `STANDALONE`, mocked `inventory`, real service | Typically lighter than full app |
| `OrderInventoryIT` | `module, integration, order`; one method adds `event` | `DIRECT_DEPENDENCIES`, real `inventory` | Depends on bean/infra count |
| `FullApplicationIT` | `integration, application` | Full `@SpringBootTest`, real beans app-wide | Can be heavier than module tests |

The last column indicates a **general trend**, not a guaranteed measurement. A module test with Testcontainers or heavy auto-configuration can be slower than a minimal full-application smoke test. Use real CI timings when deciding whether to add `slow`.

## 10. Tags for Database, Event, and Web Integration

The three tags `architecture`, `module`, and `integration` form the **primary classification axis**, yet many tests benefit from extra labels describing **the infrastructure or contract observed**.

### 10.1. Database Integration

A test genuinely verifying a JPA repository with PostgreSQL Testcontainers might carry:

```java
@Tag("module")
@Tag("integration")
@Tag("db")
@ApplicationModuleTest
class OrderRepositoryIT {

    @Autowired OrderRepository repository;

    @Test
    @Transactional
    void storesAndReadsOrderInTestTransaction() {
        // Requires real OrderRepository/entity, datasource, and schema;
        // generate unique ID, save, flush, find, and write concrete assertions.
    }
}
```

This is a **classification template**, not a standalone compilable file with Section 5's app: the base example lacks `OrderRepository`, entities, JDBC/JPA starters, a database, or a transaction manager. Before using the `db` tag, add **real persistence assertions**, not just a mocked `repository.save(...)`.

`@Transactional` in Spring Test normally rolls back the **test-managed transaction** after the test case; it **does not create a DB** and does not roll back data committed in another transaction/thread. Therefore, "having the `db` tag" is not proof that the suite keeps data clean.

### 10.2. Event Flow: Publishing an Event vs. Consumer Handling

In Section 7, `PublishedEvents` verifies the **source event** `OrderPlaced`. If you want to verify that the `notification` consumer finished processing the event, you need a real listener, a transaction manager, and an observation point. A skeleton using Spring Modulith `Scenario`:

```java
@Tag("module")
@Tag("integration")
@Tag("event")
@ApplicationModuleTest(extraIncludes = "notification")
class OrderNotificationIT {

    @Test
    void publishesCompletionAfterOrderPlacedIsHandled(
            Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPlaced(orderId, "SKU-A", 1))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forEventOfType(NotificationHandled.class)
                .matching(event -> event.orderId().equals(orderId))
                .toArriveAndVerify(event ->
                        assertThat(event.orderId()).isEqualTo(orderId));
    }
}
```

**This is skeleton code illustrating API and tags**, not runnable directly in the sample app: it requires defining the `notification` module, `NotificationHandled` event, listener for `OrderPlaced`, transaction manager, imports, and appropriate infrastructure dependencies. If `OrderService` still requires `InventoryAvailability` during context initialization, mock/fake it or choose a suitable bootstrap mode.

Note that `Scenario.publish(...)` here **publishes the event directly**, bypassing `OrderService.place(...)`. Thus this test does not assert that `order` validation ran. The goal is testing the **consumer event flow** with a matching correlation ID; the tags `integration, event` reflect that accurately.

### 10.3. Web Integration

A REST adapter test can use `@ApplicationModuleTest` with Spring MVC `MockMvc`, tagged `@Tag("module")`, `@Tag("web")`. When the test requires a real network port, datasource, or HTTP authentication, add `integration` per team convention.

**Not every web test has to be `integration`.** A `@WebMvcTest` with mocked services testing the adapter layer is not equivalent to an end-to-end test with a real server and database. Classify by **fidelity of infrastructure/assertions**, not merely the presence of Spring Test.

### 10.4. Infrastructure Tags Do Not Start Infrastructure

| Additional Tag | Prerequisites Before Claiming Coverage |
| --- | --- |
| `db` | Real datasource/schema/repository and data assertions |
| `broker` | Test broker or equivalent environment verifying transport/serialization as needed |
| `event` | Source event assertions or resulting event/state assertions with proper correlation |
| `web` | Controller/HTTP contract verified via client or MockMvc |
| `slow` | Measured cost or agreed budget, never a dumping ground to skip failing tests |

If a test covers multiple branches (e.g., verifying both outbound events and DB persistence), apply multiple tags only when **assertions genuinely cover** each dimension.

## 11. Method-Level `@Tag`, `@Nested`, and Composed Annotations

### 11.1. One Class with Multiple Scenario Groups

JUnit Jupiter's `@Nested` can split contexts within an `@ApplicationModuleTest` class:

```java
@Tag("module")
@Tag("order")
@ApplicationModuleTest
class NestedOrderModuleTests {

    @Nested
    @DisplayName("Validation")
    class InvalidRequests {

        @Test
        @Tag("validation")
        void rejectsInvalidQuantity() {
            // Set up own fixture and real assertions.
        }
    }

    @Nested
    @DisplayName("Event publication")
    class SuccessfulOrders {

        @Test
        @Tag("event")
        void publishesOrderPlaced() {
            // Verify event with matching ID inside this test.
        }
    }
}
```

The block above is only a **tag-hierarchy template**, not a complete business test. The outer class carries `module, order`; inner methods receive `validation` or `event` depending on the scenario. **Do not** add `integration` onto a nested group trying to "switch" the outer `@ApplicationModuleTest`'s `BootstrapMode`: tags do not affect bootstrapping, and the groups may share the same Spring context.

When one group needs `DIRECT_DEPENDENCIES`/a real database and another needs `STANDALONE` + mocks, separating into **two top-level test classes** as in Sections 7–8 is far clearer.

### 11.2. Using Composed Annotations for a Stable Taxonomy

JUnit Jupiter supports *meta-annotations*. When the `architecture` tag appears in many places, you can create a reusable annotation:

```java
package com.example.shop.testing;

import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.junit.jupiter.api.Tag;

@Target({ElementType.TYPE, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
@Inherited
@Tag("architecture")
public @interface ArchitectureCheck {
}
```

Another test uses it:

```java
@ArchitectureCheck
class CatalogArchitectureTests {

    @Test
    void allApplicationModulesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

These are **two illustrative Java files**; the second class needs imports for `ArchitectureCheck`, `Test`, `ApplicationModules`, and `ShopApplication` in the appropriate packages. Composed annotations standardize tag names, yet **the test method itself** must still implement real assertions. Creating `@ArchitectureCheck` does not automatically invoke `verify()`.

**Limitation:** In this lesson we compose only **tags**, rather than trying to merge `@Tag` with `@SpringBootTest`/`@ApplicationModuleTest` and their dynamic bootstrap attributes. For context-bootstrapping annotations, meta-annotations and aliasing must be designed carefully for your Spring Test version; the simple, transparent style is placing `@Tag` next to the real test annotation.

## 12. Gradle Kotlin DSL Configuration: Three Tasks with Three Clear Goals

Gradle supports JUnit Platform via `Test.useJUnitPlatform`. A project using the `java`/Spring Boot plugin can split tasks:

- `test`: untagged unit tests and light module tests; **excludes** `architecture` and `integration` to avoid duplicate runs.
- `architectureTest`: only `architecture`; a **mandatory quality gate**.
- `integrationTest`: only `integration`, without re-running architecture tests; may require DB/broker infrastructure.

Example placed in `build.gradle.kts` of a Gradle Java project already configured with appropriate dependencies/JUnit Platform:

```kotlin
import org.gradle.api.tasks.testing.Test

val architectureTest by tasks.registering(Test::class) {
    description = "Verify Spring Modulith module boundaries"
    group = "verification"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    useJUnitPlatform {
        includeTags("architecture")
    }
}

tasks.named<Test>("test") {
    useJUnitPlatform {
        excludeTags("architecture", "integration")
    }
    mustRunAfter(architectureTest)
}

val integrationTest by tasks.registering(Test::class) {
    description = "Run tagged integration tests"
    group = "verification"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    useJUnitPlatform {
        includeTags("integration")
        excludeTags("architecture")
    }
    mustRunAfter(tasks.named("test"))
}

tasks.named("check") {
    dependsOn(architectureTest, integrationTest)
}
```

**Applicability conditions:** The project must use the Java/JVM plugin so `sourceSets["test"]` and `check` exist, with the JUnit Platform launcher/engine and test dependencies present. This is an **integration configuration snippet**, not a complete `build.gradle.kts`. If a project already has an `integrationTest` task or custom JVM test suite, adapt it so you do not declare duplicate task names.

### Executing from Gradle

```bash
# Run only the architecture gate
./gradlew architectureTest

# Unit + light module tests; skip architecture and integration
./gradlew test

# Tagged integration tests (including module & integration)
./gradlew integrationTest

# Full verification via Java plugin's Gradle check
./gradlew check
```

In this setup, `architectureTest` and `integrationTest` share the **test source set**, avoiding duplicate Java source folders. `check` already depends on `test` via the Java plugin and adds the other two tasks via `dependsOn`.

`mustRunAfter` only specifies **execution order when both tasks are scheduled**; it does **not create a mandatory dependency**. Quality gates are included in `check` because of `dependsOn`. If CI only runs `./gradlew test`, it will **not run** `architectureTest` or `integrationTest` in this example.

### Direct Tag-Expression Filtering Approach

For a task intended to select architecture tests alongside light module tests:

```kotlin
useJUnitPlatform {
    includeTags("architecture | (module & !integration)")
}
```

This is an **alternative configuration** for an appropriate test task; **do not merge it simultaneously** into the `test` task above or it will alter the intended test set. It selects that exact expression, yet **does not select untagged unit tests**. If your goal is also running untagged unit tests, do not use an include-only expression without accounting for `none()`.

For example:

```kotlin
useJUnitPlatform {
    includeTags("architecture | (module & !integration) | none()")
}
```

The snippet above can select untagged tests beyond what you assume are unit tests; therefore, establish a **classification policy** and audit test counts before applying it in CI.

### A Gradle Task Limitation

Tests filtered by tags are only **tests that Gradle/JUnit Platform discovered in that task's source set/classpath**. If a test sits in another source set or lacks the right JUnit engine, `includeTags("integration")` will not find tests outside `testClassesDirs`. Inspect task classpaths and reports, especially when adopting dedicated test suites.

## 13. Maven Surefire and Failsafe: Both Tags **and** Class Names Matter

With Maven, distinguish:

- **Maven Surefire Plugin** normally runs tests in the `test` phase, such as `ShopArchitectureTests` and `OrderModuleTests`.
- **Maven Failsafe Plugin** targets integration tests, running in the `integration-test` and `verify` phases, such as `OrderInventoryIT` and `FullApplicationIT`.

Both plugins can filter JUnit 5 tests using `groups` (include) and `excludedGroups` (exclude). However, **test-class discovery by filename** happens before or alongside tag filtering: a class that the plugin never discovers cannot be "rescued" by `@Tag("integration")` alone.

### 13.1. Example Configuration

In `<build><plugins>` of `pom.xml`, with Maven Surefire/Failsafe 3.6.1:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.6.1</version>
            <configuration>
                <!-- Unit tests, architecture tests, light module tests -->
                <excludedGroups>integration</excludedGroups>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>3.6.1</version>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
            <configuration>
                <!-- Only integration-tagged tests -->
                <groups>integration</groups>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is a **plugin configuration snippet to integrate into an existing POM**, not a replacement for Section 5's BOM/dependencies. Failsafe binds `integration-test` and `verify` goals to verify integration results afterward; if your application needs external infrastructure setup/teardown, use the `pre-integration-test` and `post-integration-test` lifecycle phases.

### 13.2. Default Class-Naming Rules

| Plugin | Some Default Patterns | Example Classes Selected |
| --- | --- | --- |
| **Surefire** | `Test*.java`, `*Test.java`, `*Tests.java`, `*TestCase.java` | `ShopArchitectureTests`, `OrderModuleTests` |
| **Failsafe** | `IT*.java`, `*IT.java`, `*ITCase.java` | `OrderInventoryIT`, `FullApplicationIT` |

The patterns above are **defaults** and can be customized via each plugin's `includes`/`excludes`. Top-level JUnit test classes like `OrderModuleTests` and `FullApplicationIT` are named intentionally to fit this plugin split.

**Common trap:**

```java
@Tag("integration")
class OrderDatabaseTests {
    @Test
    void testsRealDatabase() {
        // Assumes real DB assertions exist.
    }
}
```

In the sample POM:

1. Surefire discovers `OrderDatabaseTests`, then **excludes** it because of the `integration` tag.
2. Failsafe **does not discover** `OrderDatabaseTests` under its default `*IT` pattern.
3. Result: the test **may not run at all** even though it carries the right tag.

Rename it to `OrderDatabaseIT` or configure Failsafe `includes`; at the same time ensure it has a real datasource and DB assertions. **Class name and tag are two separate filter conditions** — check both.

### 13.3. Corresponding Maven Commands

```bash
# Surefire runs unit/architecture/module (excluding integration)
./mvnw test

# Surefire selects only tests tagged architecture
./mvnw -Dgroups=architecture test

# Maven lifecycle runs both Surefire and Failsafe
./mvnw verify
```

`-Dgroups=architecture` is Surefire's user property to select a JUnit tag group for one run. With the sample POM above, the architecture test is named `*Tests` and lacks the `integration` tag, so Surefire picks it up. `./mvnw verify` executes the full Maven lifecycle up through `verify`, including both the `test` phase and the Failsafe integration phase.

**If you set up a dedicated architecture job and then run full `verify`**, the architecture test may run again. That is a pipeline trade-off: fail fast early to block architecturally broken PRs, vs. optimizing out duplicate runs via dedicated test selection/jobs. Never omit the architecture gate from the final build just to avoid duplication.

### 13.4. Tag Expressions in XML Must Escape `&`

To have Surefire run only **non-integration module tests**, you can configure:

```xml
<groups>module &amp; !integration</groups>
```

`&amp;` is how XML encodes the `&` character; JUnit Platform ultimately receives the expression `module & !integration`. Never paste a raw `&` into XML values if it makes the XML document invalid.

**Consequence:** That filter also excludes `architecture` and untagged unit tests. It is **only appropriate for a selective task/job**, never as the sole CI test filter unless architecture and unit tests already have their own stages.

## 14. Designing CI So the Architecture Gate **Cannot Be Filtered Out**

A balanced pipeline can have multiple streams based on **level of evidence**, not just speed:

```mermaid
flowchart TD
    P[Pull request] --> A[Architecture gate: architecture]
    A --> U[Unit + module fast tests]
    U --> I[Integration: real modules, DB, broker]
    I --> F[Full application smoke / release checks]
    A -. Fails .-> R[Block merge and fix module dependency]
    U -. Fails .-> S[Fix behavior or test fixture]
    I -. Fails .-> T[Fix wiring / infrastructure / transaction]
```

### Suggested Policy

| Stage | Tag Selection | Mandatory Condition |
| --- | --- | --- |
| Architecture | `architecture` | **Always runs**, even if a PR touches only one module |
| Unit + fast module | Untagged unit per policy, or `module & !integration` | Never drop uncategorized unit tests |
| Module integration | `module & integration` | Real dependent modules are bootstrapped |
| Database/message integration | `integration & (db | broker | event)` if convention is clear | Test infrastructure ready; proper assertions/cleanup |
| Full app smoke | `integration & application` | Verifies startup and critical integrated flows |
| Release full regression | All required test categories | Never treat a small change as a reason to skip structural checks |

If using **Gradle** per Section 12, the pipeline can run `architectureTest`, then `test`, then `integrationTest`. If using **Maven** per Section 13, `./mvnw test` includes architecture + module/unit tests, while `./mvnw verify` adds the integration phase.

### 14.1. An Architecture Gate Must Have Assertions and a Non-Zero Test Count

To call a stage a "quality gate," a nice job name is not enough:

1. There is at least one `@Tag("architecture")` test whose assertions actually call `ApplicationModules.verify()` or an equivalent structural rule.
2. The runner discovers the class and `@Test` methods.
3. The job's tag filter **includes `architecture`**; it is not dropped by `excludedGroups` or `excludeTags`.
4. Reports show the **expected test count**. If a job suddenly selects **0 tests**, the pipeline must treat that as a configuration error rather than reporting architectural verification succeeded.
5. When a dependency violation is detected, the job fails and blocks merging — never silently soft-failing.

A build reporting "BUILD SUCCESS" with **zero architecture test cases executed** is no proof of architectural validity.

### 14.2. Avoid Abusing the `slow` Tag to Mask Failures

`slow` only describes measured test cost or team policy categorization. It is not a "flaky test list" to exclude permanently. If an `integration` or `architecture` test fails intermittently, investigate wiring, event timing, data isolation, transactions, and the runner; moving it to `slow` and excluding it forever from CI creates a verification blind spot.

### 14.3. Module-Selective Optimization Does Not Replace the Architecture Gate

Spring Modulith supports **change-aware test execution** in supported versions via the optional `spring-modulith-junit` artifact. Optimization based on project changes and the dependency graph differs from JUnit `@Tag`:

- **Tags**: added by developers to select tests by *evidence type/feature*.
- **Change-aware execution**: the framework may skip tests unaffected by changes according to the graph and configuration.
- **Architecture verification**: checks that whole-application boundaries remain intact, requiring an explicit gate in CI policy.

When using change-aware execution, understand the documentation on **optimization opt-out cases, reference commits, and classpath/build file changes** rather than assuming it equals `module & !integration`. Diff-based test selection must never allow global architectural violations to slip past.

## 15. Diagnosing Common Classification and Filtering Errors

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| Architecture gate passes yet ran zero tests | Tag filter excludes `architecture`, class undiscovered, or runner lacks JUnit | Inspect JUnit reports and expected test counts |
| `@Tag("architecture")` misses dependency violations | Missing `ApplicationModules.verify()` or real rule | Add genuine architectural assertions |
| `OrderInventoryIT` runs inside fast module job | Carries both `module` and `integration` | Filter `module & !integration` or `excludeTags("integration")` |
| Maven `*Tests` with `integration` runs in no phase | Surefire excludes tag; Failsafe does not discover filename | Rename to `*IT` or configure Failsafe `includes` |
| Gradle `includeTags("integration")` selects 0 tests | Test source set/classpath lacks tests, wrong tags, or missing engine | Check `testClassesDirs` and task reports |
| A `@Tag("db")` test always fails due to missing datasource | Tags do not start infrastructure | Configure datasource/Testcontainers, schema, and transactions |
| CI filters `module` and skips architecture | Tags do not form automatic hierarchies | Mandatory separate `architecture` stage |
| Filter `module & !integration` drops unit tests | Unit tests lack the `module` tag | Run a separate unit task or carefully include `none()` |
| Filter tag `module integration` is invalid | Tag name contains whitespace | Use two separate `@Tag` annotations |
| Maven XML fails to parse due to `&` | Unescaped ampersand in tag expression | Use `&amp;` in XML |
| Test runs in IDE but CI misses it | IDE runs class directly; build tool enforces naming conventions | Check Surefire/Failsafe patterns and Gradle sources |
| Tagged `event` yet lacks consumer assertions | Only uses `PublishedEvents`; real listener not loaded | Define `event` accurately; use `Scenario` when claiming consumer processing |
| `db` test passes using a mock repository | Not testing real persistence | Remove `db` or use a real repository/datasource |
| Method tag does not take effect as expected | Method undiscovered by JUnit, wrong import, or class filtered out | Check `org.junit.jupiter.api.Tag`, `@Test`, and runner/engine |
| Test runs twice across two stages | Overlapping expressions and task classpaths | Intentionally allow overlap or partition tags cleanly |
| An integration stage lacks infra in CI | Missing container/network/credentials/ports | Provision test infra first; use safe fixtures and clear cleanup |
| Test count shifts after refactoring | Renamed `*IT`/`*Tests` or edited annotations | Enforce naming/tag policy in code review |

### Root-Cause Checklist When Tests "Disappear"

1. **Source:** Does the method have `@Test`, `@ParameterizedTest`, or a valid test annotation? Is the class `abstract`/disabled?
2. **Class name:** With Maven, does it match Surefire or Failsafe patterns?
3. **Classpath:** Are the test engine and dependencies present on the running task's classpath?
4. **Effective tags:** Which tags exist on the class, superclass, enclosing/nested classes, and method?
5. **Filter:** Do include/exclude expressions contain negations or intersections that drop the test?
6. **Runner:** Is CI running `test`, `architectureTest`, `integrationTest`, or which Maven phase?
7. **Report:** How many tests actually ran in each stage, and do errors fail the build?

Never conclude "tags don't work" before checking **discovery, selection, and execution**. Most "missing tests" trace back to a mismatched filter or naming convention.

## 16. Practice Exercises: Building a Taxonomy and Verifying CI Paths

Perform these in a Spring Modulith project with at least `order` and `inventory` modules, starting from the Java examples in Sections 5–9.

### Exercise 1 — Classify Evidence Accurately

For each test case below, select tags and explain the **real assertions** required:

| Scenario | Dimensions to Consider |
| --- | --- |
| Verify module graph has no cycles | Architecture, no Spring context needed |
| `OrderService` rejects negative quantity with mocked `InventoryAvailability` | Module behavior, validation |
| `OrderService` publishes `OrderPlaced` with mocked inventory | Module behavior, event |
| `OrderService` receives response from real `InventoryService` bean | Module integration |
| JPA repository saves and reads entities via PostgreSQL Testcontainers | Integration, database |
| `notification` listener emits resulting event after receiving `OrderPlaced` | Integration, event, transaction |
| Full `@SpringBootTest` confirms application startup | Integration, application |

Do not tag `architecture` just because a test lives in an `architecture` package; nor tag `db` because a mocked repository is named `OrderRepository`. **Tags describe the scope of evidence, not production class names.**

### Exercise 2 — Fix an Empty Test Tagged Architecture

Initial code:

```java
@Tag("architecture")
class ArchitectureTests {
    @Test
    void verifiesModules() {}
}
```

Add `ApplicationModules.of(ShopApplication.class).verify()` and test it after deliberately making `order` import a class from `inventory.internal`. Explain why an empty test case can still show up as "passed" without providing any quality gate.

### Exercise 3 — Predict Which Tests Get Selected

Given the four classes in Sections 6–9, predict:

1. How many classes will filter `architecture` select?
2. Will filter `module & !integration` select `OrderInventoryIT`?
3. Will filter `integration & order` select `FullApplicationIT`?
4. Which class will filter `integration & application` select?
5. Will filter `event` select every method in `OrderModuleTests`?
6. Will filter `none()` select an untagged unit test?

Then compare against real test reports. Count **methods/invocations** rather than only classes when classes contain `@ParameterizedTest` or multiple methods with distinct tags.

### Exercise 4 — Gradle Practice

Apply the three tasks `test`, `architectureTest`, and `integrationTest` from Section 12. Run each task in turn and record a table:

```text
Task               Test classes run          Test count  Result
architectureTest    ...                       ...         ...
test                ...                       ...         ...
integrationTest     ...                       ...         ...
check               ...                       ...         ...
```

Intentionally change `test`'s filter to `includeTags("module")`, observe the architecture test disappearing from that task, then restore the mandatory architecture gate via `architectureTest`.

### Exercise 5 — Maven Practice

Configure Surefire/Failsafe as in Section 13. Rename `OrderInventoryIT` to `OrderInventoryTests` while **keeping** `@Tag("integration")`. Verify why the test can vanish from both Surefire and Failsafe reports, then fix it in one of two ways:

- Rename back to `*IT` per Failsafe convention.
- Or explicitly configure Failsafe `includes` to match the new name.

This exercise highlights a **test discovery** bug, not a bug in `@Tag`.

### Exercise 6 — Tag Expressions and XML

Write an expression selecting **architecture or non-integration module tests**. Use:

```text
architecture | (module & !integration)
```

Then rewrite it in Maven XML using `&amp;` and in Gradle Kotlin DSL using `includeTags("...")`. Explain why the two syntaxes differ in **escaping**, while carrying the exact same JUnit Platform filter logic.

### Exercise 7 — Multi-Tagging a Module Integration Test

Apply `@Tag("module")` and `@Tag("integration")` to an `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` class. Check:

- Does `module` select it?
- Does `module & integration` select it?
- Does `module & !integration` exclude it?
- When changing `mode` to `STANDALONE` without a mock, what error appears?

This exercise separates **filtering tests by tags** from **configuring bean/module scope**.

### Exercise 8 — Event System with a Real Consumer

Add a `notification` module with an `OrderPlaced` listener and its own resulting event. Create an integration test checking the resulting event with `Scenario` and correlation ID, tagged `@Tag("module")`, `@Tag("integration")`, `@Tag("event")`. Why is `PublishedEvents` of the source event alone insufficient to prove the consumer handled it?

### Exercise 9 — Database Lifecycle and Tags

Create a real repository in `order`, a test datasource, and a transaction manager, then write tests tagged `@Tag("db")` and `@Tag("integration")`. Implement one synchronously rolled-back test and one explicitly committed test. Verify test data does not affect subsequent runs before putting this group into CI.

### Exercise 10 — Preventing a "Zero-Test Gate"

Misconfigure the name or filter of the architecture task so it runs **0 tests**, then configure CI to detect that via report/test-count assertions or an appropriate build policy. Never conclude a green build verified architecture when zero `verify()` methods actually ran.

### Exercise 11 — Speed Optimization Without Hiding Regressions

Measure runtimes for `architecture`, `module & !integration`, `module & integration`, and `integration & application`. From actual measurements, decide whether a `slow` tag is helpful. If an important `slow` test still must run before merge or release, assign it a clear stage instead of excluding it indefinitely.

### Exercise 12 — Reviewing a Pull Request

Suppose a PR:

- Moves a class in `inventory` from public API to `internal`.
- Changes `OrderPlaced` publishing logic in `order`.
- Modifies JPA mappings for the order entity.

Identify the tags/stages needed to protect **architecture, module behavior, events, and database**. Explain why running only `module & !integration` is insufficient, while avoiding running a full-app test with no DB assertions and claiming mappings were checked.

## 17. Final Checklist and References

### Pre-Merge Checklist

| Question | Passing Criterion |
| --- | --- |
| Does the `architecture` tag have real assertions? | `ApplicationModules.verify()` or equivalent structural rules run and can fail |
| Does the `module` tag have the right context/behavior? | `@ApplicationModuleTest` and real assertions match the goal |
| Is the `integration` tag justified? | Uses real implementations/infrastructure, not mocks alone |
| Are module/feature tags clear? | `order` denotes target module/feature, not implicitly the whole bootstrap graph |
| Do method tags append rather than overwrite class tags? | Effective tag sets are understood accurately |
| Are tag names valid? | No whitespace or reserved expression characters |
| Are tag expressions cleanly parenthesized? | `architecture | (module & !integration)` is unambiguous |
| Do Gradle tasks use the right classpath and source set? | `testClassesDirs`, launcher, and test engine are aligned |
| Do Maven Surefire/Failsafe match class names? | `*Tests` and `*IT` align with plugin configuration; no dropped tests |
| Is the `architecture` stage mandatory? | Runs even when module/integration tests are filtered |
| Are zero-test stages caught? | Monitor test reports/counts and treat zero tests as a config failure |
| Is real infra present for `db`, `broker`, `web` tags? | Tags match actual assertions and runtime environment |
| Do event tests have correlation IDs and cleanup? | No cross-test event mismatches or state leaks |
| Are untagged unit tests safeguarded? | When using include-only filters, unit tests still have a dedicated stage |
| Does full CI regression cover all layers? | Protects architecture, module behavior, and integration together |

**Key takeaway:** JUnit `@Tag` is a **classification and filtering language**, not an execution engine or architectural verification mechanism. `architecture` must pair with `ApplicationModules.verify()`; `module` should have module behavior assertions within `@ApplicationModuleTest` where appropriate; `integration` must reflect real dependencies or infrastructure. A test can carry multiple tags, yet Gradle/Maven and JUnit Platform only run tests that are **discovered and match the filter**. Therefore, inspect annotations, tag expressions, naming conventions, build tasks, **actual executed test counts**, and assertions alike. A trustworthy CI quality gate is one that **cannot be silently filtered out**.

### References

- [JUnit 5.14.4 User Guide — Tagging and Filtering](https://docs.junit.org/5.14.4/writing-tests/tagging-and-filtering.html)
- [JUnit 5.14.4 User Guide — Tags and Tag Expressions](https://docs.junit.org/5.14.4/running-tests/tags.html)
- [JUnit 5.14.4 API — Tag](https://docs.junit.org/5.14.4/api/org.junit.jupiter.api/org/junit/jupiter/api/Tag.html)
- [JUnit 5.14.4 User Guide — Build Support: Gradle and Maven](https://docs.junit.org/5.14.4/running-tests/build-support.html)
- [Gradle User Manual — Testing in Java and JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html)
- [Maven Surefire — Using JUnit Platform and Filtering by Tags](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Maven Failsafe — Using JUnit Platform](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/junit-platform.html)
- [Maven Failsafe — Default Test Class Includes](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html)
- [Maven Failsafe — Lifecycle and Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
