# Distinguishing Test Configuration Errors from Production Code Bugs

In the **Test failure** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module, a failing Spring Modulith test does not immediately mean production business logic is broken. `@ApplicationModuleTest` intentionally builds a narrow `ApplicationContext`, whereas production starts multiple modules with different configurations. A missing bean in a module test, an inactive profile, an uncommitted test transaction, or a contract-breaking test double can all make a test go red even though the production execution path is sound.

The reverse is equally important: **a test passing after adding a mock does not prove production is right**. If the real implementation or a business branch actually has a bug, a mock can mask it. The goal is finding a **proven root cause**, never labeling an error solely from the last exception line.

After this lesson, you will know how to identify failure phases; design controlled comparisons at the right module boundaries; write Java/JUnit tests confirming a setup error and a production bug independently; inspect test doubles, profiles, transactions, events, data, and CI quality gates. The examples below use Spring Boot, Spring Modulith, Java 17+, JUnit Jupiter, and AssertJ.

## 1. Classify by Cause, Not by Test Redness

To classify accurately, first separate **the test environment** from **the contract production must uphold**.

**A test configuration/design error** is caused by how the system is assembled or observed in tests: missing an intentional test dependency, opening the wrong module, using the wrong profile, a test double returning nonsense data, holding a transaction uncommitted, or an assertion expecting something outside the contract. If adjusting **only test setup** according to a valid design while leaving production code untouched lets the test verify expected behavior, that is strong evidence of a test bug.

**A production code or production configuration bug** is a flaw in real system behavior/configuration: a service emits the wrong payload, skips validation, a real adapter queries the wrong warehouse, a listener is unregistered in deployment config, a migration is broken, or a transaction on the production path is never opened. If a test with valid preconditions and a matching production model still proves a contract violation, that is evidence of a production bug.

**An error in the specification/assertion itself** occurs when the test expects the wrong thing. For example: an order is validly rejected yet the test still expects `OrderSubmitted`; or the test equates "source event published" with "AFTER_COMMIT listener ran". This is not a production bug simply because an assertion failed.

| Criterion | Leans toward test error | Leans toward production bug |
| --- | --- | --- |
| Occurs only when bootstrapping an isolated module | Missing cross-module bean, wrong test import/fixture | Could still be production if the module must satisfy its own dependency yet fails |
| Occurs in a production-like integration context | Could be fake test secrets/DB/clock | Raises probability of real wiring, query, validation, or listener bugs |
| `@TestConfiguration` supplies a contract-compliant fake and test turns green | Evidence of missing setup | Does not yet rule out real adapter bugs |
| Valid context; Act accepts; event payload wrong | Unlikely to be setup error | Service constructs wrong event |
| `PublishedEvents` has source, `Scenario` outcome wait times out | Could be test bootstrap/transaction flaw | Could be failing production listener; needs more evidence |
| `ApplicationModules.verify()` fails | Simple test invocation is rarely the cause | Source dependencies/module metadata violate architecture |

**Avoid absolute rules** like "`Failed to load ApplicationContext` = test error". Real production can also fail to start from a missing bean/config. Likewise, an `AssertionError` can stem from a bad fixture or a business bug. Always verify where the discrepancy originates.

## 2. Read Failures by Phase: Compile → Bootstrap → Arrange → Act → Assert

Classify failures by the **first step that fails**, not by the last exception in a long log.

| Phase | Typical symptom | First question | Appropriate check |
| --- | --- | --- | --- |
| **Compile/test discovery** | `cannot find symbol`, test not discovered | Are imports/packages/test versions right? | Inspect Java source and dependency versions |
| **Bootstrap** | `Failed to load ApplicationContext` + `NoSuchBeanDefinitionException` | Which context lacks the bean? | Check `@ApplicationModuleTest` mode, module, bean definitions |
| **Arrange** | `DataIntegrityViolationException`; fixture lacks state | Does data satisfy preconditions? | Validate fixtures, `flush`/readback as needed |
| **Act** | `IllegalStateException` from business branch | Did the service reject rightly or wrongly? | Record inputs, pre/post-Act state, business rules |
| **Event assertion** | Expected one `OrderSubmitted`, actual zero/two | Was it published with the right type and ID? | `PublishedEvents` filtered by type/correlation ID |
| **Async/transaction wait** | `Scenario` timeout | Is listener in context? Did commit happen? | Bean introspection, transaction boundary, callback logs |
| **Architecture** | `ApplicationModules.verify()` reports violation | Which internal API import or cycle? | Source dependency graph and exposed interfaces |

An **illustrative** bootstrap stack trace, not a log executed from this lesson:

```text
java.lang.IllegalStateException: Failed to load ApplicationContext
Caused by: org.springframework.beans.factory.UnsatisfiedDependencyException:
  Error creating bean with name 'orderSubmissionService'
Caused by: org.springframework.beans.factory.NoSuchBeanDefinitionException:
  No qualifying bean of type
  'com.example.shop.inventory.api.StockAvailability' available
```

The only valid conclusion from that excerpt: **`OrderSubmissionService` was not injected with `StockAvailability` in the current context**. It is not enough to prove production lacks an implementation. You must check whether the test runs in `STANDALONE`, whether a fake bean exists, and whether the real app has a matching adapter.

### Use a Short Decision Tree

```mermaid
flowchart TD
    A["JUnit fails"] --> B{"ApplicationContext started?"}
    B -->|"No"| C["Read root cause and module bootstrap"]
    C --> D{"Only test scope missing bean?"}
    D -->|"Yes"| E["Fix test boundary/fake per contract"]
    D -->|"No or unclear"| F["Compare against production-like config"]
    B -->|"Yes"| G{"Fixture satisfies preconditions?"}
    G -->|"No"| H["Fix Arrange/expectations"]
    G -->|"Yes"| I{"Use case violates contract?"}
    I -->|"Yes"| J["Reproduce with minimal test and fix production"]
    I -->|"No/unclear"| K["Check event type, listener, commit, DB visibility"]
```

The crucial rule is **changing only one variable per controlled comparison**. If you simultaneously change bootstrap mode, edit the production service, enable every profile, and raise timeouts, a test turning green tells you nothing about which edit fixed the cause.

## 3. Cross-Module Java Scenario for Controlled Comparison

We use two default modules under root package `com.example.shop`:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── package-info.java
│   ├── OrderSubmitted.java
│   └── OrderSubmissionService.java
└── inventory/
    ├── api/
    │   ├── package-info.java
    │   └── StockAvailability.java
    └── internal/
        └── InventoryStockAdapter.java

src/test/java/com/example/shop/
├── ArchitectureVerificationTests.java
└── orders/
    └── OrderSubmissionModuleTests.java
```

The `orders` module needs to query stock via the **public port** `StockAvailability`. It must not import `inventory`'s internal repository. In this example, an order is accepted when the SKU is valid, quantity is positive, and stock confirms availability; it must then publish **exactly one** `OrderSubmitted` with the original quantity.

### 3.1. Inventory API and Module Dependency Rule

File `inventory/api/StockAvailability.java`:

```java
package com.example.shop.inventory.api;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

File `inventory/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("availability")
package com.example.shop.inventory.api;
```

File `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory :: availability")
package com.example.shop.orders;
```

The annotations in `package-info.java` describe API exposure and dependency restrictions. They **do not automatically create a Spring bean** for `StockAvailability`. That is the core difference between **architectural validity** and **runtime wiring completeness**.

A sample adapter inside `inventory`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.api.StockAvailability;
import org.springframework.stereotype.Service;

@Service
class InventoryStockAdapter implements StockAvailability {

    @Override
    public boolean available(String sku, int quantity) {
        // Minimal adapter for the example; real production might query a DB.
        return sku.startsWith("SKU-")
                && quantity > 0
                && quantity <= 10;
    }
}
```

This adapter can be instantiated in the full application context. However, an `@ApplicationModuleTest` for **orders** in default `STANDALONE` mode must not assume beans belonging to **inventory** are bootstrapped.

### 3.2. Contract-Compliant Production Service and Event

File `orders/OrderSubmitted.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderSubmitted(
        UUID orderId,
        String sku,
        int quantity) {
}
```

File `orders/OrderSubmissionService.java`:

```java
package com.example.shop.orders;

import com.example.shop.inventory.api.StockAvailability;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderSubmissionService {

    private final StockAvailability stock;
    private final ApplicationEventPublisher publisher;

    public OrderSubmissionService(
            StockAvailability stock,
            ApplicationEventPublisher publisher) {
        this.stock = stock;
        this.publisher = publisher;
    }

    public void submit(UUID orderId, String sku, int quantity) {
        Objects.requireNonNull(orderId, "orderId");
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive");
        }
        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("Not enough stock");
        }

        publisher.publishEvent(new OrderSubmitted(
                orderId, sku, quantity));
    }
}
```

`ShopApplication.java` carries `@SpringBootApplication` at `com.example.shop`. The next sections use **this same service class** and public port to show how *the exact same sound production code* can fail when test setup is incomplete, and how *the exact same sound test setup* catches a genuine production bug.

## 4. Comparison A — Production Is Right, @ApplicationModuleTest Lacks a Bean

A module test without importing a test double:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class BrokenOrderModuleTests {

    @Autowired
    OrderSubmissionService service;

    @Test
    void submitsOrder() {
        // Cannot run if the StockAvailability bean is absent.
    }
}
```

Suppose `orders` bootstraps in `STANDALONE` and no `StockAvailability` bean comes from test setup. The context cannot instantiate `OrderSubmissionService` due to the missing constructor dependency. **The test never reaches Act**. This is strong evidence of **missing test wiring**, not evidence of a bug in `submit(…)`.

### 4.1. Fix with a Contract-Compliant Fake

Complete test file:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.shop.inventory.api.StockAvailability;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrderSubmissionModuleTests.StockFixture.class)
class OrderSubmissionModuleTests {

    @Autowired
    OrderSubmissionService service;

    @Autowired
    ApplicationContext context;

    @TestConfiguration(proxyBeanMethods = false)
    static class StockFixture {

        @Bean
        StockAvailability stockAvailability() {
            // Purposeful and predictable fake rules.
            return (sku, quantity) ->
                    sku.startsWith("SKU-")
                    && quantity > 0
                    && quantity <= 10;
        }
    }

    @Test
    void contextContainsOneStockPort() {
        assertThat(context.getBeanNamesForType(
                StockAvailability.class)).hasSize(1);
    }

    @Test
    void acceptedOrderPublishesCorrectPayload(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        String sku = "SKU-BOOK";
        int quantity = 3;

        service.submit(orderId, sku, quantity);

        var submitted = events.ofType(OrderSubmitted.class)
                .matching(e -> orderId.equals(e.orderId()));

        assertThat(submitted)
                .hasSize(1)
                .allSatisfy(event -> {
                    assertThat(event.sku()).isEqualTo(sku);
                    assertThat(event.quantity())
                            .isEqualTo(quantity);
                });
    }

    @Test
    void unavailableStockIsRejectedWithoutEvent(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();

        assertThatThrownBy(() ->
                service.submit(orderId, "SKU-BOOK", 11))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("Not enough stock");

        assertThat(events.ofType(OrderSubmitted.class)
                .matching(e -> orderId.equals(e.orderId())))
                .isEmpty();
    }
}
```

Why this test is more trustworthy than "opening app-wide component scan":

1. Keeps the **real production service** and public `StockAvailability` port; replaces only the part **outside the module under test** with a fake.
2. Fixes **precisely one omission** of `STANDALONE`: providing a bean to satisfy the constructor dependency.
3. The `getBeanNamesForType(…)` assertion supplies evidence that the context has exactly one candidate of that type.
4. `PublishedEvents` verifies the source event by `orderId`, payload, and count; not merely asserting the service threw no exception.
5. The negative test checks the rejection branch, preventing an "always true" fake from accepting every input.

**Limitation:** This test **does not verify the real `InventoryStockAdapter`** or inventory SQL. It verifies the contract of the **orders module against a simulated port**. If the production adapter is broken, this module test can still pass. An integration test using the real adapter must guard that part.

### 4.2. When to Replace the Fake with DIRECT_DEPENDENCIES?

If the goal is testing real **`orders` ↔ `inventory`** wiring, you can use:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersInventoryIntegrationTests {
    // Inject OrderSubmissionService and test with real inventory.
}
```

This is an **integration test class definition pattern**, not a complete test. `DIRECT_DEPENDENCIES` opens modules that **`orders` directly depends on**, which can include `inventory` per the module graph. If inventory's adapter requires JPA, a datasource, or migrations, the integration test must provide them. Do not use a wider mode solely to get a unit-level module test to start.

## 5. Comparison B — Test Setup Is Right Yet Production Code Publishes Wrongly

Keep the exact same fake and three tests from section 4.1. Suppose `OrderSubmissionService` picks up a bug during refactoring: when constructing the event, the developer increments quantity by one:

```java
// BUGGY snippet introduced into OrderSubmissionService.submit(...).
// Validations and stock.available(...) calls remain unchanged.
publisher.publishEvent(new OrderSubmitted(
        orderId, sku, quantity + 1)); // Production bug.
```

With stimulus `submit(orderId, "SKU-BOOK", 3)`:

```text
Input:           quantity = 3
Fake port:       accepts 3, returns true
Service event:   quantity = 4  <-- violation
Test expected:   quantity = 3
```

`acceptedOrderPublishesCorrectPayload` **starts the context cleanly**, `submit` follows the valid branch, and `PublishedEvents` records the event. Yet the `event.quantity() == quantity` assertion fails. This is a **production behavior defect** caught by a valid test setup.

Never "fix" this by changing the expectation to 4 or making the fake return a value that bypasses the branch. Fix the exact line in production:

```java
publisher.publishEvent(new OrderSubmitted(
        orderId, sku, quantity));
```

### 5.1. Controlled Experiment

| Run | Production code | Test configuration | Expected result | Inference |
| --- | --- | --- | --- | --- |
| A | Correct | No `StockAvailability` fake | Bootstrap fails | Module test setup lacks dependency |
| B | Correct | Clear contract fake | Right event payload, test passes | Module test config suffices for this contract |
| C | `quantity + 1` | Same exact fake kept | Payload assertion fails | Bug resides in production behavior |
| D | Fixed back to `quantity` | Same fake kept | Test passes | Production code change resolved violation |

Changing **only one variable at a time** makes the conclusion grounded. If you both add a fake and edit the service at once, the test turning green fails to isolate the cause.

### 5.2. Do Not Let a Test Double Mask Bugs in the Dependency Itself

Suppose `InventoryStockAdapter` in production has a bug:

```java
// Buggy example in real adapter:
return quantity <= 100; // Should only allow up to 10.
```

The `orders` test using the fake still passes because **the real adapter never ran**. Therefore additional tests are required:

- Unit/contract test directly on `InventoryStockAdapter` ensuring `quantity = 11` rejects.
- Integration test bootstrapping real inventory with stock data and contract assertions.
- Cross-module test when behavior depends simultaneously on real orders and real inventory.

**A passing test is meaningful only within the boundary that the test actually booted and observed.** This principle prevents falsely concluding "production works because every module test is green".

## 6. Listener Missing in Test Differs from Broken Production Listener

A second common confusion is `Scenario` timeouts. When `orders` publishes `OrderSubmitted` and `notifications` receives it, static dependencies point in this direction:

```text
notifications -- imports orders.OrderSubmitted --> orders

Runtime event:
orders -- publish OrderSubmitted --> notifications listener
```

An `@ApplicationModuleTest` placed in **`orders`** bootstraps `orders` by default and does not automatically load consumer `notifications`. Even `DIRECT_DEPENDENCIES` from `orders` **does not guarantee** loading modules that **depend on** `orders`. If a test in `orders` tries to wait for `NotificationPrepared`, timing out can be a **test scope design mistake**, not a broken production listener.

### 6.1. Verifying the Listener Inside the Consumer Module Itself

Suppose production has:

```java
package com.example.shop.notifications;

import java.util.UUID;

public record NotificationPrepared(UUID orderId) {
}
```

Listener belonging to `notifications`:

```java
package com.example.shop.notifications.internal;

import com.example.shop.notifications.NotificationPrepared;
import com.example.shop.orders.OrderSubmitted;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class OrderNotificationListener {

    private final ApplicationEventPublisher publisher;

    public OrderNotificationListener(
            ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @EventListener
    public void on(OrderSubmitted event) {
        publisher.publishEvent(
                new NotificationPrepared(event.orderId()));
    }
}
```

Place the test in `com.example.shop.notifications`:

```java
package com.example.shop.notifications;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.notifications.internal.OrderNotificationListener;
import com.example.shop.orders.OrderSubmitted;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class NotificationListenerModuleTests {

    @Autowired
    ApplicationContext context;

    @Autowired
    ApplicationEventPublisher publisher;

    @Test
    void listenerIsPresentAndProducesOutcome(
            Scenario scenario) {

        assertThat(context.getBeanNamesForType(
                OrderNotificationListener.class))
                .hasSize(1);

        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() ->
                        publisher.publishEvent(
                                new OrderSubmitted(
                                        orderId, "SKU-BOOK", 2)))
                .andWaitForEventOfType(NotificationPrepared.class)
                .matching(result ->
                        orderId.equals(result.orderId()))
                .toArriveAndVerify(result ->
                        assertThat(result.orderId())
                                .isEqualTo(orderId));
    }
}
```

This test verifies **the listener bean is present** and the consumer reacts to the public event per contract. It does not need to call services inside `orders` because the focus is **`notifications`'s behavior**. Pair it with the publisher module test in section 4 to separate the two contracts.

### 6.2. Listener Bean Exists Yet Callback Does Not Run?

Once `getBeanNamesForType(…)` locates the listener, inspect:

- Does the `@EventListener` method accept the right event type?
- Is there an `@TransactionalEventListener(AFTER_COMMIT)` awaiting an uncommitted transaction?
- Does the bean have a condition/SpEL filter dropping events?
- Did an `@Async` listener throw an exception on a worker thread?
- Does the outcome event have the right type and `matching(orderId)`?
- Does the listener only mutate database state without **ever emitting an outcome event** in the contract?

A bean existing does not guarantee invocation succeeds, yet **no bean existing** is strong evidence to pause investigating callback logic and fix test bootstrap/registration first.

## 7. Test Profiles, Conditional Configuration, and Test Doubles Misleading Conclusions

Even with the right module scope, test settings diverging from production can create false negatives or false positives.

### 7.1. @Profile / @ConditionalOnProperty Excluding the Listener

Example of a property-gated listener:

```java
@Component
@ConditionalOnProperty(
        prefix = "notifications",
        name = "enabled",
        havingValue = "true")
public class OrderNotificationListener {
    // @EventListener on(OrderSubmitted ...)
}
```

If the test omits `notifications.enabled=true`, the bean may **not be registered**. In a targeted diagnostic test, you can use:

```java
@ApplicationModuleTest
@TestPropertySource(properties = "notifications.enabled=true")
class NotificationsEnabledModuleTests {
    // Assert listener bean exists, then test behavior.
}
```

These snippets illustrate **a conditional variant**, not a second version to run alongside the unconditional listener in section 6. Import `org.springframework.boot.autoconfigure.condition.ConditionalOnProperty` and `org.springframework.test.context.TestPropertySource`.

Classify carefully:

- If **only the test** lacks the property while production config intentionally enables the listener: test configuration error.
- If **production deployment** also lacks the required property and a needed listener fails to run: production configuration bug, not "just a test issue".
- If the listener **must default to off** per contract, a test expecting outcomes without turning the feature on may have **wrong expectations**.

With `@Profile("notifications")`, similarly compare the test's active profiles against the deployment contract. Never enable a real production profile in CI just to pass a test if that profile connects to live gateways, secrets, or external data.

### 7.2. Test Doubles Must Exercise Contract Branches, Not Just Make the Context Green

A fake like:

```java
@Bean
StockAvailability stockAvailability() {
    return (sku, quantity) -> true;
}
```

lets every order pass stock checks. If a test must verify the insufficient-stock branch, this fake **cannot produce that scenario**. A failing negative test in that case can be a **broken test fixture**, not `OrderSubmissionService` ignoring stock.

At minimum, verify the fake's assumptions:

```java
@Test
void stockFakeSupportsBothBranches() {
    StockAvailability fake = (sku, quantity) ->
            sku.startsWith("SKU-")
            && quantity > 0
            && quantity <= 10;

    assertThat(fake.available("SKU-BOOK", 3)).isTrue();
    assertThat(fake.available("SKU-BOOK", 11)).isFalse();
    assertThat(fake.available("INVALID", 2)).isFalse();
}
```

This method uses JUnit, AssertJ, and `StockAvailability` already introduced; in a project it can sit in its own test. A fake does not have to model every inventory rule, yet the branches the module test relies on must be **designed purposefully**.

### 7.3. When Does Mocking Make Tests “Too Green”?

If the goal is testing `OrderSubmissionService`, faking the **external port `StockAvailability`** is valid. However, do not mock `OrderSubmissionService` itself and conclude the production use case publishes `OrderSubmitted` properly; you are no longer running the logic under test.

Similarly, mocking `ApplicationEventPublisher` to verify an invocation can help in unit tests, yet never replaces `PublishedEvents` when verifying real events published in a module test. Explicitly state **which objects are real and which are doubles** in every test.

### 7.4. Bean Overriding and Duplicate Test Configuration

If you switch from `STANDALONE` to `DIRECT_DEPENDENCIES` while still `@Import`ing the same fake, the context may contain both the fake and the real adapter of the same type, causing `NoUniqueBeanDefinitionException`; if they share a **bean name**, it may cause `BeanDefinitionOverrideException`. Both errors are **wiring setup issues** in the current context, not proof that the service's algorithm is wrong.

`@Primary` or `@Qualifier` can select **one among differently named beans**, yet cannot resolve a collision of **two bean definitions with the same name**. Choose one clear test scope: contract tests with a fake, or integration tests with the real adapter.

## 8. Transactions and Databases: Tests Can Create Failures Production Does Not Have

A major difference between tests and runtime is the **commit point**. `@TransactionalEventListener(phase = AFTER_COMMIT)` does not receive post-commit events until the source transaction **commits cleanly**.

### 8.1. Test-Managed Transactions Creating a Wait Cycle

Anti-pattern example:

```java
@Test
@Transactional
void waitsForAfterCommitInsideOpenTestTransaction(
        Scenario scenario) {
    // Stimulate publishing event inside the test's transaction.
    // Immediately wait for AFTER_COMMIT listener.
    // Commit normally does not happen before the method ends.
}
```

Spring Test normally rolls back test-managed transactions after the method. In this case:

1. `PublishedEvents` may see the event **published**.
2. The `AFTER_COMMIT` listener has not fired because the transaction has not committed.
3. `Scenario` waits for the result and times out.
4. Adding `@Commit` to the method does not resolve waiting **inside the method**, because commit still happens at the end of the test lifecycle.

This is a **test transaction coordination error** if the real production path commits cleanly as designed.

### 8.2. Create a Genuinely Committed Transaction Before Waiting

In an integration test with a `PlatformTransactionManager`:

```java
TransactionTemplate tx =
        new TransactionTemplate(transactionManager);

scenario.stimulate(() ->
                tx.executeWithoutResult(status ->
                        publisher.publishEvent(
                                new OrderSubmitted(
                                        orderId, "SKU-BOOK", 2))))
        .andWaitForEventOfType(NotificationPrepared.class)
        .matching(result ->
                orderId.equals(result.orderId()))
        .toArriveAndVerify(result ->
                assertThat(result.orderId())
                        .isEqualTo(orderId));
```

**Snippet prerequisites:** this is an **integration test body**, requiring `transactionManager`, `publisher`, `scenario`, `orderId`, and `TransactionTemplate` import. The listener must genuinely use `@TransactionalEventListener(AFTER_COMMIT)` and emit `NotificationPrepared`. Never wrap this inside an outer test `@Transactional` keeping a transaction open: `TransactionTemplate` defaults to `REQUIRED` propagation so it may **merely join** without committing independently.

If the source transaction committed yet the real listener still fails, or production code publishes **outside a transaction** while the listener keeps `fallbackExecution = false`, that may be a production transaction-boundary bug. Verify along the real call path (including `@Transactional` self-invocation bypassing proxies), rather than tweaking only tests.

### 8.3. H2/Test Slices Differing from the Production Database

A `@DataJpaTest` using H2 can pass while production PostgreSQL still fails due to SQL dialect, migrations, enum mappings, collations, JSON types, or transaction isolation. Conversely, a test slice missing proper schemas/seeds can fail while production queries are valid.

To classify:

| Symptom | Verification step |
| --- | --- |
| JPA test fails with `DataIntegrityViolationException` | Read root constraint; check fixtures and test migrations |
| H2 green, production-equivalent DB red | Run DB integration with matching dialect/migrations, check SQL/DDL |
| Repository sees row in same tx yet listener misses it | Check commits, connections/isolation, and async threads |
| `saveAndFlush` green yet data not durable | Remember **flush is not commit**; re-read after independent commit |
| Test slice lacks non-JPA bean | Check slice scope; do not rush to edit production services |

A production-like infrastructure test, such as a Spring Boot integration test running a containerized database and deployment migrations, gives stronger evidence about real adapter behavior. Still, if a test runs with wrong profiles, secrets, or schemas, note those limits clearly.

## 9. Practical Comparison Workflow: Change Only One Variable at a Time

When a failure is unclear, follow a bounded workflow instead of trying random annotations.

### Step 1 — Write a Hypothesis from Current Evidence

For example:

```text
Failure: Failed to load ApplicationContext
Module under test: orders
Bootstrap mode: STANDALONE
Missing type: inventory.api.StockAvailability
Production service: OrderSubmissionService
Hypothesis: inventory adapter absent because only orders bootstrapped
Confidence: hypothesis, not confirmed
```

Never write "production service broken" if the `@Test` body never executed.

### Step 2 — Check the Contract of the Module Under Test

Identify a case with clear inputs/fixtures and outputs. In our example: `submit(orderId, "SKU-BOOK", 3)` must publish one `OrderSubmitted` with quantity 3. Distinguish the valid path from the quantity 11 rejection path.

### Step 3 — Minimal Setup Experiment

In the `STANDALONE` context, add **one** `StockAvailability` fake via `@TestConfiguration` and assert bean count. If the context starts and the event test runs, your missing-test-dependency hypothesis has supporting evidence.

### Step 4 — Behavior Experiment with Fixed Setup

Keeping the fake and stimulus fixed, assert event type, count, payload, and state. If an assertion fails (such as `quantity = 4` instead of 3), the test provides evidence of a behavioral bug **in the real running code**.

### Step 5 — Real Adapter Experiment

Intentionally shift **test scope** to integration with real `inventory`, avoiding importing both the fake and the adapter. If the test fails only when the real adapter runs, investigate the adapter's implementation/data/config instead of blaming `orders`.

### Step 6 — Check Runtime Differences

Compare profiles, `@ConditionalOnProperty`, transaction managers, datasources, schemas, clocks, timezones, feature flags, and listener bean registrations. Focus strictly on factors **that can explain the exact observed failure**.

### Step 7 — Record What Is Proven and What Remains Unproven

Handoff example:

```text
Observed:
  - STANDALONE test cannot create OrderSubmissionService:
    missing StockAvailability
  - @Import test fake -> context starts
  - acceptedOrderPublishesCorrectPayload passes

Conclusion:
  - Confirmed: isolated test lacked a required external port bean
  - Not proven: InventoryStockAdapter production SQL is correct

Next validation:
  - Inventory adapter contract test
  - Orders-inventory integration test
  - ApplicationModules.verify()
```

### Step 8 — Re-run the Right Gates, Avoiding False Greens

After fixing setup, re-run **the failing test**, followed by related adapter/integration tests. If real production code changed, add a regression test to the smallest suite capable of catching it again. Never tweak assertions/timeouts/feature flags just to hide symptoms without a causal explanation.

**Two helpful controls:**

- **Positive control:** a valid input must produce the expected outcome.
- **Negative control:** a rejected input must not produce the outcome. If a fake always returns `true`, the negative control immediately flags insufficient setup.

You do not need to start the full application for every check. The goal is **an experiment whose cause can be attributed**, not context size.

## 10. Preventing Wrong Conclusions with CI Quality Gates and Practice

### 10.1. Architecture Verification Is Not a Runtime Wiring Test

Boundary verification test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void dependenciesRespectModuleApis() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If `orders` imports `inventory.internal.InventoryRepository` or creates an illegal cycle, `verify()` can fail even while tests with a fake `StockAvailability` run fine. Conversely, `verify()` passing **does not prove** a `StockAvailability` bean is registered in a `STANDALONE` context.

**Three independent questions:**

1. `ApplicationModules.verify()`: *Are cross-module dependencies valid?*
2. `@ApplicationModuleTest`: *Within this context scope, does the use case behave properly?*
3. Integration tests: *Do real adapters, transactions, DBs, and listeners work in the deployment configuration?*

### 10.2. CI Gates by Error Type Caught

| Gate | What it proves | Failure hint |
| --- | --- | --- |
| Compile + test discovery | Source/test dependencies and APIs compatible | Fails to compile, tests undiscovered |
| Architecture | `ApplicationModules.verify()` | Internal package imports, cycles, wrong allowlists |
| Module context smoke | Matching port bean, valid fixtures | Missing test fake/profile/condition |
| Module behavior | `PublishedEvents` exact count, ID, payload | Service bug, wrong test expectation |
| Adapter contract | Real inventory implementation returns per data | Fake masking adapter bug |
| Consumer contract | Listener bean present, `Scenario` outcome right | Wrong bootstrap, event type, transaction |
| Persistence integration | Schema/migrations and post-commit data | SQL dialect, constraints, isolation |
| Production-like smoke | Deployment config lacks no dependencies/features | Real production configuration bug |

**Never enable production profiles with live secrets or real gateways in unisolated CI**. "Production-like" means **equivalent and safe configuration/infrastructure structure**, not hitting live services indiscriminately.

### 10.3. Diagnostic Practice Exercises

1. **Intentional missing bean:** run `BrokenOrderModuleTests` in `STANDALONE`. Write a conclusion solely from `NoSuchBeanDefinitionException`; do not blame `submit`.
2. **Minimal setup fix:** add `StockFixture`. Verify `getBeanNamesForType(StockAvailability.class)` returns one candidate and both positive/negative paths run.
3. **Introduce production bug:** change production `quantity` to `quantity + 1` in the event. Keep the test setup unchanged; note which assertion catches the bug.
4. **Contract-breaking fake:** change the fake to `return true` for all SKUs/quantities. Show why `unavailableStockIsRejectedWithoutEvent` fails even though validation and publishing code are untouched.
5. **Switch bootstrap mode:** use `DIRECT_DEPENDENCIES` with the real inventory adapter. Remove the fake so there are not two beans of the same type. Separate adapter SQL bugs from `orders` service bugs.
6. **Consumer in wrong module:** in an `orders` `STANDALONE` test, wait for `NotificationPrepared`; explain why `notifications`'s listener does not appear automatically.
7. **Property condition:** toggle `notifications.enabled` and measure bean registration; distinguish a test feature flag from missing production config.
8. **AFTER_COMMIT:** use a rolling-back test-managed transaction then wait for the post-commit listener. Build an integration test that genuinely commits before waiting instead of raising timeouts.
9. **Database dialect mismatch:** compare repository test results on H2 vs. a database matching deployment dialect; do not claim production is broken until reproduced with matching schema/config.
10. **Architecture:** keep `ApplicationModules.verify()` and deliberately import an internal type to see that architectural flaws cannot be solved by `@MockBean` or `@TestConfiguration`.

**Completion criteria:** for each failure, the learner documents **observed evidence**, **root hypothesis**, **one single-variable comparison**, **bounded conclusion**, and **minimal regression test**.

### 10.4. Conclusion

There is no single test that proves whether a failure is "test-only" or "definitely production". The effective method is classifying by phase, building a **valid yet isolated test setup**, verifying both positive and negative contracts, and then **holding setup constant** while checking real behavior. In Spring Modulith, `@ApplicationModuleTest(STANDALONE)` lacking an external port may be test wiring; a service building `OrderSubmitted` with the wrong quantity remains a production bug even after the context is fixed. Conversely, a green test using a fake does not prove production adapters, transactions, listeners, or databases work. Maintain separate architecture, module, adapter, and integration quality gates in CI to avoid both **false negatives** and **false confidence**.

## References

- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Application Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Framework Reference — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework Reference — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
