# Code Coverage and Its Limits for Module Boundaries

In the **Module Coverage** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, the goal does not stop at the percentage of code executed by tests. We must prove two independent properties: each module's critical behavior is tested, and inter-module dependencies conform to Spring Modulith architecture. This lesson combines coverage measurement, verification with **ApplicationModules**, **@ApplicationModuleTest** testing, events, databases, and CI quality gates to curb regressions.

## 1. Distinguishing Code Coverage from Module Boundary Correctness

**Code coverage** shows which parts of code were executed when running a test suite. **Module boundaries** are rules about what other modules are allowed to see, call, or depend on. These two questions measure different things:

| Question | Appropriate Evidence | Cannot Be Concluded from That Evidence Alone |
| --- | --- | --- |
| Were code lines and conditional branches executed? | JaCoCo line/branch coverage | Whether assertions are accurate or business cases sufficient |
| Does `orders` depend validly on `inventory`? | ApplicationModules.verify() | Whether orders behave right when inventory is out of stock |
| Can beans in a module initialize and collaborate? | @ApplicationModuleTest | Whether external systems, DBs, or transactions work properly |
| Are events published and processed after commit? | Event, transaction, and integration tests | Line coverage alone can confirm this |

For example, 100% line coverage on a service can coexist with directly importing a repository from another module's internal package. Conversely, ApplicationModules.verify() can pass while the out-of-stock branch is completely untested. Therefore, **at least two separate quality gates** are required: an architecture gate and a behavioral/coverage gate.

## 2. Understanding Coverage Metrics Before Setting Thresholds

JaCoCo commonly provides **instruction**, **line**, **branch**, **method**, and **class coverage**. When discussing business risk, the two most closely tracked metrics are:

- **Line coverage**: ratio of lines with executed bytecode. Counting a line as covered does not mean every expression on that line was tested.
- **Branch coverage**: ratio of bytecode branches of decision structures like `if` and `switch` traversed. It does not equal every condition combination or every exception path.

For example, given the condition:

~~~java
if (unitPrice < 0 || quantity <= 0) {
    throw new IllegalArgumentException("Invalid quote");
}
return Math.multiplyExact(unitPrice, quantity);
~~~

A test with a valid price and positive quantity only traverses the success path. Fully verifying the condition's semantics requires at least a **negative price** case, an **invalid quantity** case, and if business rules require it, **arithmetic overflow** in multiplication. Even if these tests yield high coverage, they still do not prove other modules call only through the public API.

**Interpreting thresholds:** 80% or 90% is a governance target to flag suspicious drops, not a quality guarantee. Evaluate uncovered lines/branches alongside risk level, especially in payment handling, transactions, event publishing, and access control.

## 3. Identify Modules to Measure Before Reading Reports

Suppose a Spring Boot application has its startup class at **com.example.shop.ShopApplication** and two direct modules under the root package:

~~~text
com.example.shop
├── ShopApplication
├── orders
│   ├── OrderQuoteService
│   └── internal
│       └── ...
└── inventory
    ├── StockAvailability
    └── internal
        └── ...
~~~

Under Spring Modulith's default module detection, **orders** and **inventory** are application modules. Types in a module's root package typically form the default API; subpackages such as **inventory.internal** are internal details unless deliberately exposed via a named interface.

When tracking coverage per module:

1. Enumerate modules using the real Spring Modulith model instead of assuming any arbitrary package is a module.
2. Map classes belonging to a module onto the JaCoCo report, including subpackages and required business code.
3. Distinguish **application-wide coverage**, **package-level coverage**, and **properly aggregated module coverage**; these are not automatically equivalent measurements.
4. Inspect unit tests, module tests, and integration tests separately; if multiple tasks or source sets generate distinct JaCoCo execution files, the report must be configured to collect the right test set.

If a project uses explicitly declared modules, nested modules, or named interfaces, package names in a JaCoCo report may not suffice to infer architectural boundaries. Use the real module definition as the source of truth.

## 4. Counterexample: High Coverage with Boundary-Violating Dependencies

Suppose module **inventory** has a public type **StockJpaRepository** inside package **com.example.shop.inventory.internal**. This public type is still **internal to Spring Modulith** due to its package location.

~~~java
// com/example/shop/orders/CheckoutService.java
package com.example.shop.orders;

import com.example.shop.inventory.internal.StockJpaRepository;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final StockJpaRepository repository;

    public CheckoutService(StockJpaRepository repository) {
        this.repository = repository;
    }
}
~~~

Java can compile this dependency if the repository interface/class is declared public. Tests for CheckoutService might even execute every line using a mock. However, **orders** now knows **inventory**'s persistence details, causing inventory refactors to break orders and violating the rule to use only exposed APIs.

The fix is to define a contract in inventory's API package and let inventory implement it:

~~~java
// com/example/shop/inventory/StockAvailability.java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean available(String sku);
}
~~~

~~~java
// com/example/shop/orders/CheckoutService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final StockAvailability stockAvailability;

    public CheckoutService(StockAvailability stockAvailability) {
        this.stockAvailability = stockAvailability;
    }

    public boolean canCheckout(String sku) {
        return stockAvailability.available(sku);
    }
}
~~~

This example assumes inventory provides a Spring bean implementing StockAvailability. After fixing, orders behavioral tests still must verify true/false outcomes, while architecture tests must confirm no reference to **inventory.internal** remains. One check cannot replace the other.

## 5. Verifying Boundaries with ApplicationModules in JUnit

Place an architecture test in the application's root package so CI catches internal imports, cyclic dependencies, and configured module rules:

~~~java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void respectsDeclaredModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

**ApplicationModules.of(...)** builds the module model from the application; **verify()** checks Spring Modulith architectural rules, including valid module API access and dependency cycles. This is a standard JUnit test: when it fails, the test task must fail and block the quality gate.

If `orders` is only allowed to depend on `inventory`, declare it in **com/example/shop/orders/package-info.java**:

~~~java
@ApplicationModule(allowedDependencies = "inventory")
package com.example.shop.orders;

import org.springframework.modulith.ApplicationModule;
~~~

**allowedDependencies** restricts which target modules may be depended upon; it does **not** turn every subpackage of `inventory` into a public API. If an API in a subpackage genuinely needs to be exposed, define **@NamedInterface** on that package and reference the interface name in dependency rules. Never widen an API merely to make an architecture test pass.

## 6. Measuring Single-Module Behavior with @ApplicationModuleTest

**@ApplicationModuleTest** boots a test context scoped to the module containing the test, suitable for verifying real Spring beans and behavior without starting the entire application by default. To observe meaningful coverage, the service must contain business branches and the test must include assertions.

~~~java
// src/main/java/com/example/shop/orders/OrderQuoteService.java
package com.example.shop.orders;

import org.springframework.stereotype.Service;

@Service
public class OrderQuoteService {

    public int quote(int unitPrice, int quantity) {
        if (unitPrice < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote");
        }
        return Math.multiplyExact(unitPrice, quantity);
    }
}
~~~

~~~java
// src/test/java/com/example/shop/orders/OrderQuoteModuleTests.java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderQuoteModuleTests {

    @Autowired
    OrderQuoteService quotes;

    @Test
    void calculatesQuote() {
        assertEquals(600, quotes.quote(200, 3));
    }

    @Test
    void rejectsNegativePrice() {
        assertThrows(IllegalArgumentException.class, () -> quotes.quote(-1, 3));
    }

    @Test
    void rejectsZeroQuantity() {
        assertThrows(IllegalArgumentException.class, () -> quotes.quote(200, 0));
    }

    @Test
    void rejectsOverflow() {
        assertThrows(ArithmeticException.class,
                () -> quotes.quote(Integer.MAX_VALUE, 2));
    }
}
~~~

Placing the test in **com.example.shop.orders** lets Spring Modulith identify the right module. In the default **STANDALONE** mode, the module boots primarily with its own beans. When direct dependency modules also need to run, use **@ApplicationModuleTest(mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)**; when all transitive dependencies are needed, consider **ALL_DEPENDENCIES**. Only widen scope when the scenario truly requires it, because overly broad tests easily mask coupling.

The test above illustrates verifying module logic and wiring; to obtain coverage ratios, you still must run a measurement tool like JaCoCo. The **@ApplicationModuleTest** annotation alone neither calculates coverage nor replaces **ApplicationModules.verify()**.

## 7. Selecting Test Scenarios by Boundary Risk

A module typically has more paths requiring verification than line counts suggest. Use this matrix when adding tests:

| Interaction Point | Minimum Tests | Gap If Looking Only at Coverage |
| --- | --- | --- |
| `orders` API calling `inventory` | In stock, out of stock, error from inventory | Calls pass through without checking contract, timeouts, or errors |
| Input validation | Valid values, missing or invalid data | `if` line executes while an important branch lacks assertions |
| State transitions | Before/after state and invariants | Test might just call the method and exit |
| Inter-module events | Event type, payload, consumer receipt, duplicate handling | Test only observes `publishEvent` call |
| Persistence | Save and reload, unique constraints, rollback | Using mock repositories skips real DB checks |
| Transactions and integration | Commit, rollback, retry, dependency failure | Line coverage rarely reflects side-effect timing |

Prioritize testing **public contracts** between modules, including failure paths. For modules with complex behavior, covering 100% of simple lines while ignoring post-commit failures is an unsafe strategy.

## 8. Event Coverage: Publishing Does Not Mean Consumers Handled It Right

On the producer side, events can be recorded using Spring Framework's test infrastructure. The example below uses a Java record and Spring event publisher:

~~~java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {
}
~~~

~~~java
// com/example/shop/orders/OrderCreationService.java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderCreationService {

    private final ApplicationEventPublisher events;

    public OrderCreationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void create(UUID orderId) {
        events.publishEvent(new OrderPlaced(orderId));
    }
}
~~~

~~~java
// src/test/java/com/example/shop/orders/OrderEventsTests.java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

@ApplicationModuleTest
@RecordApplicationEvents
class OrderEventsTests {

    @Autowired
    OrderCreationService orders;

    @Autowired
    ApplicationEvents events;

    @Test
    void publishesOrderPlacedWithCorrectId() {
        UUID id = UUID.randomUUID();

        orders.create(id);

        assertEquals(1L, events.stream(OrderPlaced.class)
                .filter(event -> event.orderId().equals(id))
                .count());
    }
}
~~~

This test proves the producer publishes the right event in the test context. It does **not** yet prove a listener in another module succeeded, the transaction committed, or event publication was handled durably. For async flows, Spring Modulith's **Scenario** can trigger behavior, await terminal events/conditions, and verify outcomes; for **@TransactionalEventListener(phase = AFTER_COMMIT)** flows, tests must actually commit rather than relying on automatically rolled-back test transactions.

Especially in asynchronous communication, add tests for idempotency, retries, duplicate event handling, and error recovery if the system guarantees them. The number of listener lines executed cannot determine those properties.

## 9. Coverage with Repositories, Databases, and Transactions

Unit tests with mocked repositories help verify service branching, yet cannot check queries, JPA mappings, constraints, or commit ordering. For modules with persistence:

1. Use **@ApplicationModuleTest** for business flows needing Spring beans and real module repositories; configure an appropriate datasource/test profile.
2. Use **Testcontainers** or an equivalent test DB environment when behavior depends on a real engine, migrations, transaction isolation, or engine-specific constraints.
3. After write operations, verify state re-read from a fresh persistence context or after flush/clear if needed; avoid assertions looking only at in-memory Java objects.
4. Test rollbacks on business failures and post-commit side effects/events with tests that define clear transaction boundaries.

Example scenarios worth testing: when creating an order but payment recording fails, does the transaction leave the order in an invalid state? When submitting two orders with the same idempotency key, does the real unique constraint block the duplicate? When inventory returns an error, does `orders` transition state and emit events properly? These questions cannot be answered from line coverage percentages alone.

Distinguish **module tests with simulated DB**, **module tests with real DB**, and **multi-module integration tests** in reporting. Each group addresses a different risk class and may require separate source set/JaCoCo configurations to feed into the aggregate report.

## 10. JaCoCo Reporting and Quality Gates in CI

For a project using **Gradle Groovy DSL** and JUnit Jupiter, JaCoCo can be configured similarly to the example below (assuming Java/Spring plugins and test dependencies are already set up):

~~~groovy
plugins {
    id 'jacoco'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}

tasks.named('jacocoTestReport') {
    dependsOn tasks.test
    reports {
        html.required = true
        xml.required = true
    }
}

tasks.named('jacocoTestCoverageVerification') {
    dependsOn tasks.test
    violationRules {
        rule {
            element = 'PACKAGE'
            includes = [
                'com.example.shop.orders',
                'com.example.shop.orders.*'
            ]
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.80
            }
        }
    }
}

tasks.named('check') {
    dependsOn tasks.named('jacocoTestCoverageVerification')
}
~~~

**Measurement note:** the example above sets thresholds for packages matching patterns; it does not automatically produce an exact aggregated coverage metric for the whole `orders` application module. For a module-level aggregate gate, explicitly identify the class set belonging to the module, merge execution data from relevant test tasks, and enforce thresholds on that set. Never report coverage of only the root package and call it coverage of every subpackage.

In a Gradle project's CI pipeline, a step can run:

~~~yaml
- name: Verify tests, module boundaries and coverage
  run: ./gradlew check jacocoTestReport
~~~

The gate protects module boundaries **only when** **ModuleArchitectureTests** is actually discovered and executed by the **test** task. The coverage gate enforces the configured ratio **only when** JaCoCo receives the right execution data and the verification task is wired into **check**. If integration tests live in a separate task, add that task to the pipeline and combine measurement data properly. Inspect both XML/HTML reports and test results instead of trusting CI step labels alone.

## 11. Acceptance Checklist and Self-Check Exercise

Use this checklist to review changes affecting multiple application modules:

- [ ] Module model is recognized accurately by Spring Modulith; API/internal packages are clearly documented.
- [ ] A JUnit test calls **ApplicationModules.of(...).verify()** and runs in CI.
- [ ] No direct imports into other modules' internal packages; allowed dependencies are declared accurately.
- [ ] **@ApplicationModuleTest** classes live in the module's package and choose the appropriate bootstrap mode.
- [ ] Success paths, invalid inputs, and dependency failures have explicit assertions.
- [ ] Events are verified at least for payload; if consumers/after-commit apply, integration tests verify actual outcomes.
- [ ] Critical persistence/transaction behaviors are verified against an appropriate DB.
- [ ] JaCoCo reports collect the right test tasks, distinguishing package coverage from module coverage.
- [ ] CI thresholds fail when intentionally introducing a boundary violation or dropping coverage below threshold.
- [ ] The team reviews uncovered branches by risk rather than merely optimizing percentages.

**Short exercise:** Start from the `orders`/`inventory` example. (1) Create public interface `StockAvailability` in `inventory` and its implementation in `inventory.internal`. (2) Write unit or module tests for both in-stock and out-of-stock cases. (3) Temporarily change `CheckoutService`'s constructor to depend on a public type in `inventory.internal`; observe that behavioral tests can still pass while **ModuleArchitectureTests** must fail. (4) Restore the dependency via `StockAvailability`, re-run tests, inspect JaCoCo reports for `orders`, and explain which behaviors remain unverified.

**Completion criteria:** explain why high coverage does not protect module boundaries; identify the evidence behind each quality gate; write an **ApplicationModules.verify()** test, an **@ApplicationModuleTest** with assertions, and clearly state when extra event/DB/integration tests are needed.
