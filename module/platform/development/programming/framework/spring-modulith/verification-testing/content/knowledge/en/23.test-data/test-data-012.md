# Reducing Redundant Fixtures That Obscure Tests

> **Chapter:** Test data  
> **Scope:** `SPRING_MODULITH_VERIFICATION_TESTING` — hone skills for verifying Spring Modulith architectural boundaries with `ApplicationModules` and module dependency rules; practice `@ApplicationModuleTest`, event, database, integration tests, and CI quality gates to prevent illegal dependencies and regressions.

## 1. Glance at a Test and Know Immediately What Is Being Proven

**Business requirement:** When stock is insufficient, `orders` must not save the order and must not publish `OrderPlaced`.

A test can PASS yet still be hard to read because `Given` sets up many things that have zero impact on the outcome:

```java
// Anti-pattern: pseudocode illustrating excessive setup;
// these helpers are not part of the public API in the examples below.
@Test
void outOfStockDoesNotPlaceOrder() {
    var customer = aCustomer()
            .withContactEmail("buyer@example.test")
            .withThreeAddresses()
            .withLoyaltyTier("GOLD")
            .build();
    var product = aProduct()
            .withBrand("Sample Brand")
            .withNineImages()
            .withSeoMetadata()
            .build();
    var campaign = aCampaign().withTenRules().build();
    var payment = aPaymentMethod().withBillingProfile().build();
    var shipment = aShippingPlan().withThreeCarriers().build();

    seed(customer, product, campaign, payment, shipment);
    seedManyUnrelatedOrders(20);
    setStock(product.sku(), 0);

    assertThrows(OutOfStockException.class,
            () -> placeOrder(product.sku(), 2));
    assertEquals(0, orderCountFor(product.sku()));
}
```

To understand the final assertion, a reader must wade through customer, shipping, campaign, payment, and 20 orders. It is unclear whether **insufficient stock** caused the rejection or some extra fixture prevented execution; there is also no assertion that no event was published.

A leaner version expresses the exact contract on one screen:

```text
Given: StockAvailability reports out of stock for SKU-001
When:  place 2 units of SKU-001, orderId = scenario ID
Then:  OUT_OF_STOCK; writer not called; OrderPlaced not published
```

**Reducing redundant fixtures does not mean "as few lines as possible".** The goal is that every piece of data in `Given` has a reason to exist and ties directly to the action or assertions. A test with three contrast rows can be **better** than one with a single row if three rows are what catch a missing query filter.

## 2. Defining "Minimal Data That Still Distinguishes Right from Wrong"

Before writing a factory, build a role table for the data to prepare:

| Data | Serves the out-of-stock test? | Decision |
| --- | --- | --- |
| `orderId` | Yes: links the command and observable outcomes | Keep; allocate once |
| `sku` and `quantity` | Yes: inputs to the stock check | Keep |
| `StockAvailability=false` result | Yes: primary cause of the failure branch | Keep; name clearly |
| Did writer receive a save call? | Yes: checks absence of side effects | Local spy or mock |
| Did event publisher emit? | Yes: checks absence of events | Local spy or `PublishedEvents` |
| Customer address/loyalty | No, if the service never touches them on this path | Drop |
| Payment method/campaign | No, if never invoked | Drop |
| 20 other orders in database | No, if the test only checks the writer was not called | Drop |
| Spring/DB container | Unnecessary for an out-of-stock unit test | Save for integration tests |

### 2.1. Four Questions for Every Setup Line

1. **Cause:** If you delete this line, does the `When` branch change meaning?
2. **Observation:** Would any assertion catch this data being wrong?
3. **Ownership:** Does this data belong to this scenario, or is it dragging state from another test?
4. **Tier:** Are you testing a business decision, `@ApplicationModuleTest` wiring, or persistence/integration?

If you cannot answer any of those questions for a fixture, it is likely unnecessary noise or the test is missing an assertion.

### 2.2. "Minimal" Has Two Dimensions

| Minimal in quantity | Minimal in meaning |
| --- | --- |
| Do not create unneeded objects/rows | Keep **contrast** data capable of catching broken implementations |
| Do not build a customer/payment graph for a stock test | Keep `stock=false` and assert no save/event |
| Do not seed 30 orders for query filtering | Still keep at least one matching row and excluded rows |
| Do not boot a broker for an event-mapper unit test | For real listener retries, use the required broker/database |

Never turn a readable test into a test **incapable of FAILING on bugs**. Define a concrete "adversary": *if a developer forgets the stock check / drops `WHERE status` / publishes the event upon rejection, will this test turn red?*

## 3. A Small Java Model So Tests Need Not Spin Up an Entire Ecosystem

Consistent example: `orders` owns order placement; it queries stock through `inventory`'s public API, saves orders via its own module port, and publishes `OrderPlaced`. Files are separated by package without needing an entity graph or database to test the "out of stock" decision.

### 3.1. `inventory` Contract

`src/main/java/com/example/shop/inventory/StockAvailability.java`:

```java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean hasStock(String sku, int quantity);
}
```

At integration runtime, `inventory` provides an implementation of this interface. Unit/module tests supply stubs through the public API, **never** importing `inventory.internal` to seed data.

### 3.2. `orders` Command and Event

`src/main/java/com/example/shop/orders/PlaceOrderCommand.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId, String sku, int quantity
) {
    public PlaceOrderCommand {
        if (orderId == null || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("INVALID_ORDER_INPUT");
        }
    }
}
```

`src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

The event carries the three fields needed for the illustrative use case; avoid stuffing addresses, payments, or internal inventory models in just to make fixtures "more realistic".

### 3.3. `orders` Port and Service

`src/main/java/com/example/shop/orders/OrderWriter.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

interface OrderWriter {
    void save(UUID orderId, String sku, int quantity);
}
```

`src/main/java/com/example/shop/orders/OrderPlacementService.java`:

```java
package com.example.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import com.example.shop.inventory.StockAvailability;

@Service
public class OrderPlacementService {

    private final StockAvailability stock;
    private final OrderWriter writer;
    private final ApplicationEventPublisher events;

    public OrderPlacementService(
            StockAvailability stock,
            OrderWriter writer,
            ApplicationEventPublisher events) {
        this.stock = stock;
        this.writer = writer;
        this.events = events;
    }

    public OrderPlaced place(PlaceOrderCommand command) {
        if (!stock.hasStock(command.sku(), command.quantity())) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        writer.save(
                command.orderId(), command.sku(), command.quantity());
        OrderPlaced event = new OrderPlaced(
                command.orderId(), command.sku(), command.quantity());
        events.publishEvent(event);
        return event;
    }
}
```

This teaching service isolates **the stock check, write, and event**. It does not yet promise DB/event atomicity, idempotency, or transactions/retries. Those risks belong in dedicated integration tests, never dragged into **an out-of-stock unit test's fixtures**.

## 4. JUnit: Writing a Short `Given` While Asserting Full Behavior

A pure unit test needs neither `@SpringBootTest` nor Testcontainers when service collaborators are constructed right inside the method.

`src/test/java/com/example/shop/orders/OrderPlacementServiceTest.java`:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationEventPublisher;
import com.example.shop.inventory.StockAvailability;

class OrderPlacementServiceTest {

    @Test
    void outOfStockDoesNotWriteOrPublish() {
        UUID orderId = UUID.randomUUID();
        PlaceOrderCommand command =
                new PlaceOrderCommand(orderId, "SKU-001", 2);

        StockAvailability noStock = (sku, quantity) -> false;
        List<UUID> savedIds = new ArrayList<>();
        List<Object> published = new ArrayList<>();
        OrderWriter writer = (id, sku, quantity) -> savedIds.add(id);
        ApplicationEventPublisher events = published::add;
        OrderPlacementService service =
                new OrderPlacementService(noStock, writer, events);

        IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> service.place(command));

        assertEquals("OUT_OF_STOCK", failure.getMessage());
        assertTrue(savedIds.isEmpty(), "no order must be written");
        assertTrue(published.isEmpty(), "no event must be published");
    }

    @Test
    void availableStockWritesAndPublishesForThisOrder() {
        UUID orderId = UUID.randomUUID();
        PlaceOrderCommand command =
                new PlaceOrderCommand(orderId, "SKU-001", 2);

        StockAvailability hasStock = (sku, quantity) -> true;
        List<UUID> savedIds = new ArrayList<>();
        List<Object> published = new ArrayList<>();
        OrderWriter writer = (id, sku, quantity) -> savedIds.add(id);
        OrderPlacementService service = new OrderPlacementService(
                hasStock, writer, published::add);

        OrderPlaced returned = service.place(command);

        assertEquals(orderId, returned.orderId());
        assertEquals("SKU-001", returned.sku());
        assertEquals(2, returned.quantity());
        assertEquals(List.of(orderId), savedIds);
        assertEquals(1, published.size());
        OrderPlaced event = assertInstanceOf(
                OrderPlaced.class, published.get(0));
        assertEquals(orderId, event.orderId());
    }
}
```

**What was simplified:** No customer entity, shipping graph, payment gateway, SQL seed, or application context. `savedIds` and `published` are **method-local** recorders, needing no global resets and leaking nothing to other tests.

**What was preserved:** A concrete command, the required stock outcome, and assertions on both side effects. If production refactoring drops the stock check, `outOfStockDoesNotWriteOrPublish` FAILS. If the success path forgets to publish, the second test FAILS.

### 4.1. When Do You Need Mockito?

Mockito earns its keep when you must verify **exact interactions** with a complex collaborator (such as a repository receiving a multi-field aggregate) or want `verifyNoInteractions(...)`. Do not add four `@Mock` fields needlessly just because every unit test "must use mocks".

In this example, two local `List`s clearly express "not written / not published". If the service grows to pass a rich aggregate, an `ArgumentCaptor` can be cleaner than writing a multi-line recording fake. Pick whichever lets a reader grasp **what matters** in seconds, not whichever has the fewest lines.

## 5. Use Factories When They Cut Repetition **Without Hiding Key Variables**

When dozens of tests repeat the `PlaceOrderCommand` constructor, a small helper pays off. Yet an "everything optional" builder sometimes just moves a long fixture into an even longer file, hiding default assumptions from tests.

### 5.1. Small Factory with Named Defaults

`src/test/java/com/example/shop/orders/OrderCommands.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

final class OrderCommands {

    private OrderCommands() {}

    static PlaceOrderCommand standard() {
        return new PlaceOrderCommand(
                UUID.randomUUID(), "SKU-001", 2);
    }

    static PlaceOrderCommand withQuantity(int quantity) {
        return new PlaceOrderCommand(
                UUID.randomUUID(), "SKU-001", quantity);
    }
}
```

Key points: `standard()` conveys valid data by name; `withQuantity(...)` exposes only the variable tests actually vary. Every invocation builds a **fresh command with its own ID**, never a `static mutable Order`. Because `PlaceOrderCommand` is a validating record, the helper cannot silently construct invalid state.

Example focusing on a quantity-driven branch:

```java
@Test
void stockCheckSeesRequestedQuantity() {
    PlaceOrderCommand command = OrderCommands.withQuantity(5);
    // Create a method-scoped stock fake and verify quantity=5
    // when calling OrderPlacementService.place(command).
}
```

This fragment highlights the varying parameter, not a complete behavioral test. In a real test using the factory, keep `When` and `Then` exercising the service. If a test just calls `OrderCommands.standard()` without using its output meaningfully, the factory helps nothing.

### 5.2. For a One-Off Test, Direct Constructors Can Be Clearer

```java
PlaceOrderCommand command = new PlaceOrderCommand(
        UUID.randomUUID(), "SKU-BACKORDER", 4);
```

There is no need to write `anOrder().withSku(...).withQuantity(...).build()` just to wrap a three-argument constructor. A good helper should be **reused across multiple tests with a shared meaning** or encapsulate genuinely verbose yet stable setup (such as valid data for an invariant-heavy aggregate).

### 5.3. Object Mother, Builder, and `@BeforeEach`: Choose by Signal

| Tool | Use when | Sign of overuse |
| --- | --- | --- |
| Named factory like `standard()` | Many tests share one valid baseline | Generic name `createDefault()` with opaque defaults |
| Builder with `with...` | Many required fields where tests tweak a few each | Builder has dozens of flags producing nonsensical states |
| Object Mother | Repeating domain variants: `paidOrder()`, `cancelledOrder()` | Mother builds the entire entity graph for every test |
| `@BeforeEach` | Lightweight collaborators needed fresh per method | Preparing 8 objects when only 1 of 3 tests uses them |
| Parameterized test | Same behavior across meaningful boundary values | Packing unrelated failure causes into one vaguely named test |
| JSON/SQL test fixture files | Exact historical payloads/schemas needed | Every test loads a massive unused snapshot |

Never pollute production APIs with `@Builder` or test-only constructors when a test-only factory suffices. Conversely, if test setup balloons because the domain truly has complex invariants, check whether the public domain API offers an ergonomic way to build valid aggregates.

### 5.4. Negative Cases Do Not Have to Go Through Happy-Path Builders

`PlaceOrderCommand`'s constructor rejects non-positive quantities. To test that rule, supply bad input **right at the validation boundary**:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class OrderCommandValidationTest {

    @ParameterizedTest
    @ValueSource(ints = {0, -1})
    void rejectsNonPositiveQuantity(int invalidQuantity) {
        assertThrows(IllegalArgumentException.class,
                () -> new PlaceOrderCommand(
                        UUID.randomUUID(), "SKU-001", invalidQuantity));
    }
}
```

Never build an "unsafe" builder using reflection to punch past record validation. When testing how a database handles legacy `quantity = 0` rows, treat that as a **separate persistence/legacy scenario** with an appropriate SQL fixture.

## 6. Database Fixtures: Fewer Rows, Yet Keep Enough **Negative Controls**

Another anti-pattern is seeding dozens of orders/customers/payment records just to test a simple query. For "list `PLACED` orders of customer A", **three rows** typically catch both bugs: dropping the status filter and dropping the customer filter.

### 6.1. Illustrative Production Query and Schema

Suppose `orders`'s real migration defines:

```sql
CREATE TABLE order_projection (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('PLACED', 'CANCELLED'))
);
```

`src/main/java/com/example/shop/orders/OrderReadService.java`:

```java
package com.example.shop.orders;

import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {

    private final JdbcTemplate jdbc;

    public OrderReadService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<UUID> placedOrderIdsFor(UUID customerId) {
        return jdbc.query(
            "SELECT id FROM order_projection "
                + "WHERE customer_id = ? AND status = 'PLACED' "
                + "ORDER BY id",
            (rs, rowNum) -> rs.getObject("id", UUID.class),
            customerId
        );
    }
}
```

The example intentionally omits a `Customer` entity or payment/shipping tables. In a real domain, pick queries/services and valid rows matching your project's own migrations rather than inventing a test table differing from production.

### 6.2. Three Rows Serving Three Distinct Roles

| Row | Customer | Status | Why needed? |
| --- | --- | --- | --- |
| `A1` | `CUSTOMER_A` | `PLACED` | **Positive control**: must be returned |
| `A2` | `CUSTOMER_A` | `CANCELLED` | **Negative control** for status filter |
| `B1` | `CUSTOMER_B` | `PLACED` | **Negative control** for customer filter |

With only row `A1`, a buggy `SELECT id FROM order_projection` or a query forgetting `status` still PASSES. Adding 30 extra rows adds no new discriminating role.

### 6.3. Scoped Spring/JDBC Integration Test

`src/test/java/com/example/shop/orders/OrderReadServiceTest.java`:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class OrderReadServiceTest {

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    OrderReadService reader;

    private void row(UUID id, UUID customerId, String status) {
        jdbc.update(
            "INSERT INTO order_projection "
                + "(id, customer_id, status) VALUES (?, ?, ?)",
            id, customerId, status);
    }

    @Test
    void filtersBothStatusAndCustomer() {
        UUID customerA = UUID.randomUUID();
        UUID customerB = UUID.randomUUID();
        UUID placedA = UUID.randomUUID();
        UUID cancelledA = UUID.randomUUID();
        UUID placedB = UUID.randomUUID();

        try {
            row(placedA, customerA, "PLACED");
            row(cancelledA, customerA, "CANCELLED");
            row(placedB, customerB, "PLACED");

            List<UUID> actual = reader.placedOrderIdsFor(customerA);

            assertEquals(List.of(placedA), actual);
        } finally {
            jdbc.update(
                "DELETE FROM order_projection WHERE id IN (?, ?, ?)",
                placedA, cancelledA, placedB);
        }
    }
}
```

**Scope limitations:** the project must configure `DataSource`/JDBC, a DB driver, and the migration creating `order_projection`; all dependencies of a full `@SpringBootTest` must be satisfied. The test needs no "seed the world" SQL. `finally` cleans up those exact three IDs, though if the DB disconnects or the process is killed, the test environment still needs clean reinitialization. Never target a real production table/schema.

### 6.4. Confirm Trimmed Fixtures Retain Discriminating Power

When trimming dozens of rows, keep at least one negative control for **each critical `WHERE` predicate**. Temporarily change the query to only `WHERE status = 'PLACED'`; row `B1` must FAIL the test. Change it to only `WHERE customer_id = ?`; row `A2` must FAIL the test. These two checks verify simplification **did not make the test easy to fool**.

## 7. `@ApplicationModuleTest`: Keep Necessary Wiring, Drop Unrelated Business Data

When moving from unit tests to Spring Modulith module tests, setup often bloats because authors try to populate customer/product/inventory and payment tables just so a service boots. To test the **`OrderPlaced` contract**, you need only:

1. The real `OrderPlacementService` bean.
2. A controlled `StockAvailability`.
3. A goal-appropriate `OrderWriter`, which may be a no-op since persistence is **not** under test here.
4. Events collected by Spring via `PublishedEvents`.

### 7.1. Lean Test Config Holding No Cross-Scenario State

`src/test/java/com/example/shop/orders/OrderModuleEventsTest.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import com.example.shop.inventory.StockAvailability;

@ApplicationModuleTest
@Import(OrderModuleEventsTest.Collaborators.class)
class OrderModuleEventsTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class Collaborators {

        @Bean
        @Primary
        StockAvailability stockAvailable() {
            return (sku, quantity) -> true;
        }

        @Bean
        @Primary
        OrderWriter orderWriter() {
            // No-op solely because this test does NOT verify persistence.
            return (id, sku, quantity) -> {};
        }
    }

    @Autowired
    OrderPlacementService service;

    @Test
    void publishesOrderIdentityWithoutUnrelatedFixture(
            PublishedEvents published) {
        UUID orderId = UUID.randomUUID();
        PlaceOrderCommand command =
                new PlaceOrderCommand(orderId, "SKU-001", 2);

        service.place(command);

        assertThat(published.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.orderId()).isEqualTo(orderId);
                    assertThat(event.sku()).isEqualTo("SKU-001");
                    assertThat(event.quantity()).isEqualTo(2);
                });
    }
}
```

**Why this fixture shines:** No `Customer` entity, payment method, fulfillment graph, or 20 existing orders. `@TestConfiguration` supplies only the collaborators needed by the behavioral path under test.

**Technical caveats to remember:**

- `@ApplicationModuleTest` bootstraps the module's application context. **Other** beans inside the module — such as `OrderReadService` injecting `JdbcTemplate` — may still require a test database or matching bean replacements. The annotation does not automatically isolate a context from all infrastructure.
- `@Primary` resolves injection by type when multiple candidates exist, yet does not resolve **bean name** collisions or every custom qualifier. Depending on Spring Boot version and wiring, use your project's supported bean-replacement mechanism.
- `PublishedEvents` proves **at least one** matching `OrderPlaced` exists; `anySatisfy` does not prove *exactly one*. If the contract requires an exact count, add a count assertion using your Spring Modulith version's `PublishedEvents` API.
- A no-op writer suits **event contract tests**; it does **not** prove transactions, committed rows, or the event publication registry. Write a separate real DB integration test when persistence is the goal.

### 7.2. Split Setup by Boundary Instead of One "Super Fixture"

| Goal | Data required | What NOT to add just "to look like production" |
| --- | --- | --- |
| Unit: out of stock | Command, `stock=false`, write/event recorders | Spring context, DB, payment |
| Module: event contract | Command, `stock=true`, writer stub, `PublishedEvents` | Customer graph, outbox/broker |
| DB: query filter | A1/A2/B1, IDs/cleanup | Hundreds of orders, images, shipping |
| Event listener retry | Same `eventId`/payload across 2 deliveries, receipt/effect | Two random event IDs faking a duplicate |
| Transaction rollback | Rows inside **one transaction**, fault at target step | Full application data dump |
| Structural `verify()` | Code/module metadata | **Zero business fixtures needed** |

Whenever you find yourself building the whole system to test one small rule, ask first: "Is this truly the integration boundary I mean to test?" If not, drop down to a unit test or a leaner module test.

## 8. When Richer Fixtures Are **Genuinely Necessary**

Deleting fixtures merely because they look long can destroy test fidelity. Every dataset should map to a **concrete risk**.

### 8.1. Event Redelivery: Two Deliveries, One Logical Event

A dedicated fixture for systems **carrying `eventId` in their contract** must keep event identity constant without forcing identical Java object references. Standalone JUnit check of fixture semantics:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;

class DuplicateDeliveryFixtureTest {

    record IdentifiedOrderEvent(
            UUID eventId, UUID orderId, String sku, int quantity) {}

    @Test
    void redeliveryHasSameLogicalIdentityAndPayload() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        IdentifiedOrderEvent first = new IdentifiedOrderEvent(
                eventId, orderId, "SKU-001", 2);
        IdentifiedOrderEvent redelivery = new IdentifiedOrderEvent(
                first.eventId(), first.orderId(),
                first.sku(), first.quantity());

        assertNotSame(first, redelivery);
        assertEquals(first, redelivery);
    }
}
```

`IdentifiedOrderEvent` illustrates a **different event contract** from the simpler `OrderPlaced` in Section 3. This test confirms only that **two fixture instances model the same event**; consumer integration tests still need two deliveries, receipt checks, and **one committed effect**. Never over-simplify by merging two logical events into a vague `orderId` comparison or faking redelivery with two random event IDs.

### 8.2. Transaction Rollback: Data at **Two Write Points**

When the use case is "atomic order and outbox writes", minimal fixtures still include an order identity, an event identity, and a fault on the second write. Tests must assert **0 committed orders / 0 committed outbox rows** after rollback, then 1/1 after a successful retry. Asserting only the exception is insufficient.

Do not drag in marketing campaigns, contact addresses, or loyalty histories if they never participate in the transaction being proven.

### 8.3. Multi-Predicate Queries: Keep Every Negative Control

`placedOrderIdsFor(customerA)` intentionally has three rows: A1 positive, A2 negative status, B1 negative customer. Deleting A2 "to shrink the fixture" lets a missing status filter slip past. Deleting B1 does the same for the customer filter.

Sound rule: **every row must have a named role; never delete a row solely because it is not returned**. Often the "not returned" row is precisely what distinguishes right from wrong behavior.

### 8.4. Schema Compatibility: Keep Historical Fixtures Separate

When a V2 public event/schema adds a field, keep a V1 payload intentionally omitting that field to test migrations/upcasters. Never blindly upgrade **every** fixture to V2 and erase legacy compatibility coverage.

Distinguish:

- **V2 happy-path fixtures:** complete per the current contract.
- **Historical V1 fixtures:** used strictly in clearly named compatibility/migration tests.
- **Invalid fixtures:** data intentionally violating a specific constraint.

Keeping all three means more than one fixture, yet each exists for a **meaningful failure** it is responsible for catching.

## 9. Refactoring Fixtures Without Weakening Bug Detection

Never start by deleting 60 lines of setup and running tests just to see if the suite stays green. Follow a reviewable five-step workflow:

### Step 1 — State `Given–When–Then` and the Target Bug Clearly

Example out-of-stock test:

```text
Target bug:
  When StockAvailability.hasStock(...) = false,
  the service still calls OrderWriter or publishes OrderPlaced.

Given genuinely needed:
  command(sku=SKU-001, qty=2)
  stock=false
  empty write/event recorders

Then:
  OUT_OF_STOCK
  writer calls = 0
  OrderPlaced publications = 0
```

Any fixture field outside this verification path becomes a **candidate for removal**.

### Step 2 — Sort Setup into Required, Contrast, and Noise

| Category | Action |
| --- | --- |
| Required preconditions to execute | Keep; name meaningfully |
| Contrast data to catch bugs | Keep even when absent from expected output |
| State created solely by a shared `@BeforeEach` | Move into the tests that actually need it or a dedicated factory |
| External-module data seeded via `internal` | Replace with public API stubs or properly scoped integration harnesses |
| Static mutable fixtures | Instantiate fresh per method; drop global resets |

### Step 3 — Remove Gradually Without Changing Contracts Simultaneously

Refactor tests in focused steps:

1. Keep the same test names, behaviors, and key assertions.
2. Delete or replace with local stubs one uninvolved fixture at a time.
3. After each batch, confirm the test still FAILS if the target bug is injected.
4. Never add production defaults/`@NamedInterface` exemptions just to keep old fixtures running.
5. If production behavior needs changes, split into a separate commit/task for cleaner review.

### Step 4 — Inject an Intentional Negative Probe

On a test branch, remove the stock check inside `OrderPlacementService.place`; the out-of-stock unit test **must FAIL**. In `OrderReadService`, remove `status = 'PLACED'`; the three-row DB test **must FAIL**. Revert to clean code before merging.

This negative probe confirms the trimmed fixtures retain **discriminating power**. It does not replace full mutation testing, yet is invaluable when refactoring heavy test setups.

### Step 5 — Review Helper Names and Scope

A good test reads nearly like a business sentence:

```text
outOfStockDoesNotWriteOrPublish
  Given:  command + stock=false
  When:   place(command)
  Then:   OUT_OF_STOCK, no write, no publish
```

Renaming `createAllDependenciesForOrderTest()` to `orderWithStockUnavailable()` accomplishes nothing if the helper inside still builds DB, payment, shipping, and customer graphs the test ignores. Inspect **what the helper actually initializes**, not just its name.

## 10. Quality Gate: After Trimming, Tests Must Still Run and Catch Bugs

A fixture-cleanup effort succeeds only with **two independent proofs**:

1. **Behavioral tests** still prove cause and effect across unit, module, event, and database layers at the right tiers.
2. **Architectural verification** still enforces module boundaries without being bypassed because tests switched to fakes or moved fixtures into another package.

### 10.1. Structural Tests Need Zero Business Data

`src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void moduleDependenciesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Seed no SQL, mock no `StockAvailability`, and build no `OrderCommands` for this test. It analyzes application modules and dependency rules rather than executing order-placement use cases. If `orders` imports `inventory.internal` against policy, `verify()` must fail even when unit/module tests PASS.

Never "shrink" fixtures by relaxing `@ApplicationModule(allowedDependencies = ...)`, exposing `internal` packages via `@NamedInterface`, or letting modules touch internal repositories. Fix test setups via **public APIs** or properly scoped test harnesses; keep the structural gate independent.

### 10.2. Illustrative Build Commands

With Maven Wrapper and configured JUnit Platform/Surefire:

```bash
# Confirm structural test is discovered.
./mvnw -B -Dtest=ModuleArchitectureTest test

# Run the configured test lifecycle in the build.
./mvnw -B verify
```

With Gradle Wrapper and `useJUnitPlatform()`:

```bash
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew check
```

These are **two build-tool options**, not a requirement to run both. Maven `verify` does not automatically run `*IT` classes unless Failsafe is configured; Gradle `check` does not automatically run custom `integrationTest` tasks unless wired into the task graph. Inspect test reports and real subproject configs before concluding.

### 10.3. Post-Refactor Verification Matrix

| Test | Minimal input | Intentional bug that MUST fail it |
| --- | --- | --- |
| `outOfStockDoesNotWriteOrPublish` | Command + `stock=false` + 2 recorders | Removing stock check |
| `availableStockWritesAndPublishesForThisOrder` | Command + `stock=true` + 2 recorders | Skipping publish or save |
| `filtersBothStatusAndCustomer` | 3 rows A1/A2/B1 | Dropping status filter or customer filter |
| `publishesOrderIdentityWithoutUnrelatedFixture` | Command + bean stubs + `PublishedEvents` | Event carries wrong ID/SKU/quantity |
| `moduleDependenciesRemainValid` | Zero business fixtures | Illegal import of `inventory.internal` |

If after trimming, a test still PASSES even when its target bug is introduced, refactoring accidentally stripped vital contrast data or a key assertion.

### 10.4. Reading CI Output: "Less Setup" Never Means "Fewer Tests"

Before merging, confirm:

- `ModuleArchitectureTest` and behavioral tests appear in JUnit reports with **executed tests > 0**.
- Unit tests did not turn `@Disabled` or go "green" via broken discovery filters.
- Module event tests boot a valid Spring context rather than degenerating into assertions on self-constructed fixture objects.
- DB tests run against real schema migrations, not hand-rolled in-memory fake lists.
- Test suites never collide on shared `orderId`s or DB rows under parallel execution.
- Test-failure exit codes propagate into required CI checks.

Never use `-DskipTests`, `-x test`, `ignoreFailures`, CI `continue-on-error: true`, or shell `|| true` to dodge a test that is painful to boot due to bloated fixtures. To cut suite cost, move tests that need no DB down to the unit tier while keeping integration tests guarding transactions/schemas in the right gate.

### 10.5. When Full Suites FAIL While Isolated Tests PASS

Do not assume the test needs *more* fixtures. Search for:

- `@BeforeEach` or `static` fixtures holding shared mutable state.
- Spring `ApplicationContext` caches and singleton fakes retaining data across methods.
- Database rows, queues, or event publications left behind by another scenario.
- Hardcoded IDs shared across integration tests on the same schema.
- Cleanup deleting another test's data, or async listeners finishing after a test ends.

**The fix stays true to our theme:** create state scoped strictly to **each test**, use unique IDs, clean up accurately, and strip unrelated setup. Never add dozens of rows just to "stabilize" a test polluted by shared state.

## 11. Hands-On Exercise and Checklist: What to Delete, What to Keep?

**Prompt:** The `orders` test suite uses a `fullCheckoutFixture()` helper that creates a customer, billing profile, shipping address, inventory snapshot, campaign, payment gateway, 20 orders, and an event recorder every time. It is used by three tests: out-of-stock, published event, and order status filtering.

### Part A — Rewrite the Test Intent

Name the three scenarios:

1. `outOfStockDoesNotWriteOrPublish` — checks decision + side effects.
2. `publishesOrderIdentityWithoutUnrelatedFixture` — checks event contract in `@ApplicationModuleTest`.
3. `filtersBothStatusAndCustomer` — checks DB query.

Write a short `Given–When–Then` (a few lines max) for **each** scenario; underline which data actually drives the branch under test.

### Part B — Separate Fixtures by Test Tier

1. For the unit test, replace `fullCheckoutFixture()` with `PlaceOrderCommand` and two local recorders.
2. For the module test, use a test configuration supplying `StockAvailability` and `OrderWriter`; observe `PublishedEvents`.
3. For the DB query, keep **exactly three rows**: positive A1 and two negative controls A2/B1.
4. Never put SQL setup inside unit tests, and never treat a no-op repository as proof of persistence.
5. Never build a shared helper if a direct constructor is shorter and appears only once.

### Part C — Prove Refactored Fixtures Still Catch Bugs

| Probe edit on a temporary branch | Test that MUST turn FAIL | Reason |
| --- | --- | --- |
| Remove rejection branch when `stock=false` | Out-of-stock unit test | Test asserts exception and zero side effects |
| Remove `publisher.publishEvent(event)` | Happy-path unit + module event tests | Both verify real event publication |
| Remove `status='PLACED'` from SQL | DB query test | Row `A2` exposes the bug |
| Remove `customer_id = ?` from SQL | DB query test | Row `B1` exposes the bug |
| Import `inventory.internal` from `orders` | Architectural test | Module dependency violates contract |

Restore clean source code after each negative probe. If a test still PASSES, add the **missing assertion or contrast row**, rather than restoring the bloated fixture.

### Part D — Review Cost and Clarity

Record **before and after** for each test:

- Number of objects/DB rows created in `Given`.
- Number of fields a reader must parse before reaching `When`.
- Number of external resources used (DB, broker, HTTP, files).
- Number of assertions tied directly to the target bug.
- Whether negative probes flip tests to FAIL.
- Whether tests run cleanly both standalone and in the full suite/CI.

Skip arbitrary KPIs like "max 10 lines per test". A DB test with three rows, migrations, and cleanup is longer than a unit test — and rightfully so because it guards a different risk.

### Fixture Review Checklist

- [ ] Test names state a specific behavior or failure condition.
- [ ] Every object/row in `Given` has a clear role: input, condition, or contrast control.
- [ ] Unrelated data can be deleted without changing behavior or assertions.
- [ ] **Negative controls** needed to catch bugs are never removed merely because they are "not returned".
- [ ] Unit tests never boot Spring/DB when local collaborators suffice.
- [ ] `@ApplicationModuleTest` uses only beans/data needed for event contracts without pretending to be DB integration.
- [ ] `PublishedEvents` observes real events and checks key fields.
- [ ] DB tests use real migrations/schemas, minimal rows, and ID-scoped cleanup.
- [ ] Factories carry domain-meaningful names without hiding surprising defaults or sharing mutable state.
- [ ] Negative inputs are supplied at the target layer, never punching past validation via reflection.
- [ ] Event redelivery/rollback/legacy variants keep **purposeful** differences without oversimplifying semantics.
- [ ] Tests never seed another module through `internal` solely for setup convenience.
- [ ] `ApplicationModules.verify()` executes independently and is never suppressed.
- [ ] Negative probes confirm target bugs fail the suite.
- [ ] CI reports prove required tests executed without skips or swallowed errors.

### Self-Check

1. Why can a test with fewer rows become **weaker** if a negative control is dropped?
2. For an out-of-stock test, which fixtures beyond the command, stock outcome, and side-effect observation are actually needed?
3. Why is `@BeforeEach` building a full customer/payment graph harmful when only one test method uses it?
4. When should you use a named factory, and when is a direct constructor more readable?
5. Why can an `@ApplicationModuleTest` using a no-op writer never prove DB rows committed?
6. If a query test seeds only a `PLACED` row for customer A, which broken implementations still PASS?
7. After refactoring fixtures, what negative probe proves the test still catches forgotten event publication?
8. Why does structural `ApplicationModules.verify()` need zero `Order` fixtures?

**Key Takeaway:** Reducing redundant fixtures means **stripping data that neither explains behavior nor distinguishes right from wrong**, not blindly deleting objects and assertions. Unit tests need only local collaborators; `@ApplicationModuleTest` needs only wiring/event contracts; DB tests keep necessary contrast rows. After refactoring, inject target bugs, run `ApplicationModules.verify()`, and inspect JUnit/CI reports to ensure the suite became **easier to read without growing weaker**.
