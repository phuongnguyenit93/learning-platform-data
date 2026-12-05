# Ensuring Tests Fail When Verification Does Not Happen

## 1. What Must a "Green" Test Prove?

In JUnit Jupiter, a `@Test` method is **not required to contain assertions**. If a method runs to completion without throwing an error, JUnit reports **passed** even if the test verified no business contract whatsoever. This hazard is especially acute in Spring Modulith: a context starting up, a bean executing, or an event being filtered **does not mean** the requirement was verified.

Example of a **false-green test**:

```java
@Test
void orderShouldPublishEvent(PublishedEvents events) {
    orders.place(id, "SKU-READY", 2);
    events.ofType(OrderPlaced.class)
          .matching(OrderPlaced::orderId, id);
    // No assertion: filtering events merely returns an Iterable.
}
```

If production code drops `publishEvent(...)` completely, this test still passes. The same happens if you write `given(stock.available(...)).willReturn(true)` without `then(stock).should()...`; **stubbing is not verification**.

**Requirement for a trustworthy test case:** When the postcondition claimed by the test name **does not happen**, the test case must **fail observably to the JUnit runner and CI**. Achieve that through assertions, Mockito verifications, a `Scenario` terminal operation, or an equivalent check **that actually executes**.

This lesson belongs to the **JUnit integration** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module: verifying boundaries with `ApplicationModules`, practicing `@ApplicationModuleTest`, events, databases, and integrations, combined with CI quality gates. The focus is not the entire JUnit API, but the **path from stimulus to failure signal** whenever verification is omitted.

### Map of "Verification Gaps"

| Code Pattern | Why Can It Pass Falsely? | How to Make the Test Fail on Time |
| --- | --- | --- |
| `@Test` method only calls service | No postcondition checked | Assert result/state or required interaction |
| `given(mock...).willReturn(...)` | Stub defines return value; does not prove mock was called | `then(mock).should().method(...)` or assert outcome |
| `events.ofType(...).matching(...)` | Only filters events; does not check any exist | `assertThat(...).hasSize(1)` / `singleElement()` |
| `scenario.publish(...).forEventOfType(...)` | Missing **terminal operation** to execute scenario | `toArrive()` or `toArriveAndVerify(...)` |
| `optional.ifPresent(value -> assert...)` | When empty, callback never runs and test never fails | `assertThat(optional).isPresent()` or `hasValueSatisfying(...)` |
| `future.thenAccept(value -> assert...)` without waiting | Callback may not run before JUnit finishes | Await future completion and propagate exceptions to the test |
| `latch.await(timeout, unit)` without asserting result | `await` returns `false` on timeout instead of throwing `AssertionError` | `assertThat(awaited).isTrue()` |
| `@Tag("architecture")` on an empty method | Tags only classify; they do not verify structure | Call `ApplicationModules.verify()` in a CI-selected test |

**Distinguish two kinds of mistakes:** *Verification that never executed* differs from *verification that executed but checked a weak condition*. Both produce untrustworthy "passes"; the fixes are **forcing an execution point** and **writing contract-accurate assertions**, respectively.

## 2. Fail-Closed JUnit: Every Verification Branch Must Produce an Outcome

### `assertThrows` vs. Swallowing Errors in `try/catch`

If the contract states "invalid input must throw `IllegalArgumentException`," the snippet below is **insufficient**:

```java
@Test
void rejectsInvalidOrder_BAD() {
    try {
        orders.place(id, "SKU-READY", 0);
    } catch (IllegalArgumentException ignored) {
        // If the method throws NOTHING, the test still reaches the end and passes.
    }
}
```

Replace it with an assertion that can fail:

```java
IllegalArgumentException error = assertThrowsExactly(
        IllegalArgumentException.class,
        () -> orders.place(id, "SKU-READY", 0));
assertThat(error).hasMessage("INVALID_ORDER");
```

If the service throws nothing, `assertThrowsExactly` **fails**. If the service throws the wrong type or wrong message, the test also fails. For contracts accepting subtypes, use `assertThrows` instead of `assertThrowsExactly`; choose according to business rules.

### Optional Callbacks Are Not Existence Assertions

```java
// WRONG: Optional.empty() skips the callback and never fails.
store.findById(id).ifPresent(record ->
        assertThat(record.quantity()).isEqualTo(2));

// RIGHT: verifies that the record exists as well.
assertThat(store.findById(id))
        .as("Order %s must be saved", id)
        .hasValueSatisfying(record ->
                assertThat(record.quantity()).isEqualTo(2));
```

Similarly, `stream.filter(...).findFirst()`, `anyMatch(...)`, or `Map.get(...)` only **compute values**. They do not fail unless their result is asserted. An `if (condition) assert...` without an `else` branch also easily leaves failure paths unchecked.

### `assertAll` and `assertDoesNotThrow` Do Not Invent Expectations

`assertAll("...", executables)` runs the assertions you wrote and collects failures; it cannot detect business conditions you **forgot to write**. `assertDoesNotThrow(() -> orders.place(...))` proves only that no exception was thrown — **not** that records or events were created.

When verifying multiple outcomes of one stimulus:

```java
OrderReceipt receipt = orders.place(id, "SKU-READY", 2); // Act once.

assertAll("Order acceptance postconditions",
    () -> assertThat(receipt.orderId()).isEqualTo(id),
    () -> assertThat(store.findById(id)).isPresent(),
    () -> assertThat(events.ofType(OrderPlaced.class)
            .matching(OrderPlaced::orderId, id)).hasSize(1)
);
```

This is an **excerpt inside a test case having `orders`, `store`, `events`, and `id`**. Each branch performs a failable assertion; never put side-effecting stimuli inside individual lambdas.

### `assumeTrue` and `@Disabled` Are Not Failure Signals

`Assumptions.assumeTrue(...)` can **abort** a test case when environmental preconditions fail; the result is not an assertion failure. `@Disabled` skips a test. Never use them to hide a missing mandatory verification. When architecture requires a gate to run, CI must inspect the **executed test count** and treat "0 architecture tests" as a configuration failure.

## 3. Minimal Sample Application to Spot False Greens

The examples use **Java 17+, Spring Boot 3.4/3.5, Spring Framework 6.2, Spring Modulith 1.4, and JUnit Jupiter 5**, with compatible BOMs. `@MockitoBean` belongs to Spring Framework 6.2. The main example uses an in-memory store to keep focus on verification; it does not claim to verify SQL transactions or brokers.

```text
src/main/java/com/example/shop/
  ShopApplication.java
  inventory/StockAvailability.java
  inventory/StockAvailabilityService.java
  order/OrderReceipt.java
  order/OrderRecord.java
  order/OrderPlaced.java
  order/OrderStore.java
  order/OrderService.java
src/test/java/com/example/shop/
  order/OrderVerificationTests.java
  ModuleArchitectureTests.java
```

Core Maven dependencies (added to a project already configured with Spring Boot/Modulith dependency management):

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

`src/main/java/com/example/shop/ShopApplication.java`:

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

`src/main/java/com/example/shop/inventory/StockAvailability.java`:

```java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

`src/main/java/com/example/shop/inventory/StockAvailabilityService.java`:

```java
package com.example.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class StockAvailabilityService implements StockAvailability {
    @Override
    public boolean available(String sku, int quantity) {
        return "SKU-READY".equals(sku) && quantity <= 3;
    }
}
```

`src/main/java/com/example/shop/order/OrderReceipt.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderReceipt(UUID orderId, String sku, int quantity) {}
```

`src/main/java/com/example/shop/order/OrderRecord.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderRecord(UUID orderId, String sku, int quantity) {}
```

`src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {}
```

`src/main/java/com/example/shop/order/OrderStore.java`:

```java
package com.example.shop.order;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Repository;

@Repository
public class OrderStore {
    private final ConcurrentMap<UUID, OrderRecord> records =
            new ConcurrentHashMap<>();

    public void save(OrderRecord record) {
        if (records.putIfAbsent(record.orderId(), record) != null) {
            throw new IllegalStateException("DUPLICATE_ORDER");
        }
    }

    public Optional<OrderRecord> findById(UUID id) {
        return Optional.ofNullable(records.get(id));
    }

    public void deleteById(UUID id) {
        records.remove(id);
    }
}
```

`src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final StockAvailability stock;
    private final OrderStore store;
    private final ApplicationEventPublisher publisher;

    public OrderService(StockAvailability stock,
                        OrderStore store,
                        ApplicationEventPublisher publisher) {
        this.stock = stock;
        this.store = store;
        this.publisher = publisher;
    }

    public OrderReceipt place(UUID id, String sku, int quantity) {
        if (id == null || sku == null || sku.isBlank()
                || quantity < 1 || quantity > 3) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        store.save(new OrderRecord(id, sku, quantity));
        publisher.publishEvent(new OrderPlaced(id, sku, quantity));
        return new OrderReceipt(id, sku, quantity);
    }
}
```

In this model, `order` depends on the **public** `StockAvailability` API of `inventory`. In the default `STANDALONE` `@ApplicationModuleTest`, the inventory implementation is replaced by `@MockitoBean`. The store is an in-memory singleton, so cleanup by test case ID is needed. If `publisher.publishEvent(...)` is removed, the next section shows how to **force the test red** rather than getting a false green.

## 4. `@ApplicationModuleTest`: Verification Must Execute Assertions

File `src/test/java/com/example/shop/order/OrderVerificationTests.java`:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertThrowsExactly;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("module")
@DisplayName("Order: every verification has a failure path")
@ApplicationModuleTest
class OrderVerificationTests {

    @Autowired OrderService orders;
    @Autowired OrderStore store;
    @MockitoBean StockAvailability stock;

    @Test
    @Tag("event")
    void orderMustPersistAndPublishExactlyOneMatchingEvent(
            PublishedEvents events) {
        // GIVEN
        UUID id = UUID.randomUUID();
        String sku = "SKU-READY";
        int quantity = 2;
        given(stock.available(sku, quantity)).willReturn(true);

        try {
            // WHEN: invoke real use case exactly once.
            OrderReceipt receipt = orders.place(id, sku, quantity);

            // THEN: breaking any expectation must produce an assertion/verification failure.
            var matchingEvents = events.ofType(OrderPlaced.class)
                    .matching(OrderPlaced::orderId, id);

            assertAll("Valid order requires all four postconditions",
                () -> assertThat(receipt)
                        .isEqualTo(new OrderReceipt(id, sku, quantity)),
                () -> assertThat(store.findById(id))
                        .contains(new OrderRecord(id, sku, quantity)),
                () -> then(stock).should()
                        .available(sku, quantity),
                () -> assertThat(matchingEvents)
                        .as("Must publish exactly one OrderPlaced for %s", id)
                        .singleElement()
                        .satisfies(event -> assertAll("Event payload",
                            () -> assertThat(event.sku()).isEqualTo(sku),
                            () -> assertThat(event.quantity())
                                    .isEqualTo(quantity)))
            );
        } finally {
            store.deleteById(id);
        }
    }

    @Test
    void invalidQuantityMustFailBeforeAnySideEffect(
            PublishedEvents events) {
        UUID id = UUID.randomUUID();

        try {
            // assertThrowsExactly guarantees test fails if exception does NOT occur.
            var failure = assertThrowsExactly(
                    IllegalArgumentException.class,
                    () -> orders.place(id, "SKU-READY", 0));

            assertAll("Validation blocks before boundary",
                () -> assertThat(failure)
                        .hasMessage("INVALID_ORDER"),
                () -> then(stock).shouldHaveNoInteractions(),
                () -> assertThat(store.findById(id)).isEmpty(),
                () -> assertThat(events.ofType(OrderPlaced.class)
                        .matching(OrderPlaced::orderId, id)).isEmpty()
            );
        } finally {
            store.deleteById(id);
        }
    }

    @Test
    void unavailableStockMustNotPublishOrPersist(
            PublishedEvents events) {
        UUID id = UUID.randomUUID();
        given(stock.available("SKU-OUT", 1)).willReturn(false);

        try {
            var failure = assertThrowsExactly(
                    IllegalStateException.class,
                    () -> orders.place(id, "SKU-OUT", 1));

            assertAll("Inventory rejects order",
                () -> assertThat(failure).hasMessage("OUT_OF_STOCK"),
                () -> then(stock).should().available("SKU-OUT", 1),
                () -> assertThat(store.findById(id)).isEmpty(),
                () -> assertThat(events.ofType(OrderPlaced.class)
                        .matching(OrderPlaced::orderId, id)).isEmpty()
            );
        } finally {
            store.deleteById(id);
        }
    }
}
```

### Try Breaking Verification to See If the Test Turns Red

On a **controlled** experimental branch (never commit production mutations), replace:

```java
publisher.publishEvent(new OrderPlaced(id, sku, quantity));
```

with:

```java
// Temporarily omit publishEvent to test test-case strength.
// publisher.publishEvent(new OrderPlaced(id, sku, quantity));
```

`orderMustPersistAndPublishExactlyOneMatchingEvent` must fail on `singleElement()` because **there is no event** with the matching `orderId`. If the test still passes, check whether you accidentally wrote only `events.ofType(...).matching(...)` without asserting, read a stale event from a hardcoded ID, or the runner did not select the test.

Likewise, changing the event's quantity to `quantity + 1` must fail the payload assertion even though event type and `orderId` still match. Therefore, `isNotEmpty()` or `hasSize(1)` alone is **insufficient** when the contract includes payload contents.

### Do Not Confuse a Verification Failure with a Setup Failure

If the stock mock returns `false`, `orders.place(...)` throws `OUT_OF_STOCK` **before** verification runs. The test turns red, yet the reason is **setup not matching the success scenario**, which does not prove the event assertion caught a missing publication. When testing mutations, keep fixtures consistent so failures map directly to the postcondition being guarded.

## 5. `PublishedEvents`: Filtering Data Is Not Verification

Spring Modulith 1.4 documentation illustrates injecting `PublishedEvents` into `@ApplicationModuleTest` methods to observe a test case's Spring application events. `ofType(...).matching(...)` returns a collection matching the type/predicate; **it does not mean "at least one event must exist."**

### Four Ways to Write It and Their Protection Levels

| Code After `orders.place(...)` | If No Event | If Event Has Wrong SKU |
| --- | --- | --- |
| `events.ofType(OrderPlaced.class);` | **May pass** (no assertion) | **May pass** |
| `events.ofType(...).matching(OrderPlaced::orderId, id);` | **May pass** (filter only) | **May pass** |
| `assertThat(events.ofType(...).matching(...)).hasSize(1);` | **Fails** | Might not fail on wrong SKU |
| `assertThat(...).singleElement().satisfies(e -> assertThat(e.sku()).isEqualTo(sku));` | **Fails** | **Fails** |

If the goal is ensuring an event is published exactly once, use `hasSize(1)`/`singleElement()` rather than `isNotEmpty()`. If the goal includes payload, check every meaningful field. Each assertion should express a **specific contract**, not just pad test lines.

### Beware Lambdas That Never Execute

```java
// WRONG: when iterable is empty, forEach skips the callback and test passes.
events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::orderId, id)
        .forEach(event ->
                assertThat(event.quantity()).isEqualTo(2));

// RIGHT: guarantee exactly one element exists before asserting payload.
assertThat(events.ofType(OrderPlaced.class)
        .matching(OrderPlaced::orderId, id))
        .singleElement()
        .satisfies(event ->
                assertThat(event.quantity()).isEqualTo(2));
```

**General rule:** `Iterable.forEach(...)`, `Stream.allMatch(...)`, or `Optional.ifPresent(...)` can succeed *vacuously* on zero elements. Always assert **cardinality/presence** before asserting element contents.

### `AssertablePublishedEvents` as an Alternative

When a project uses AssertJ, Spring Modulith can inject `AssertablePublishedEvents` for a dedicated assertion API:

```java
@Test
void emitsOrderEvent(AssertablePublishedEvents events) {
    UUID id = UUID.randomUUID();
    given(stock.available("SKU-READY", 1)).willReturn(true);
    try {
        orders.place(id, "SKU-READY", 1);
        assertThat(events)
                .contains(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id);
    } finally {
        store.deleteById(id);
    }
}
```

This is an **illustrative method placed inside `OrderVerificationTests`** with `orders`/`stock`/`store` fields and corresponding static imports; import `org.springframework.modulith.test.AssertablePublishedEvents` when using it. For contracts requiring **exact event count and full payload**, the `PublishedEvents` filter plus `singleElement().satisfies(...)` syntax in Section 4 is clearer.

**Limitation:** Both `PublishedEvents` and `AssertablePublishedEvents` test **publication** only. They do not confirm another module's consumer committed processing. To conclude "notification completed," use a real consumer observation point in the next section.

## 6. `Scenario`: Missing Terminal Operation Means the Test Never Ran

In **Spring Modulith 1.4**, `Scenario` uses a fluent DSL: starting from `publish(...)` or `stimulate(...)`, describing the expected event/state, and finally **calling a terminal method** to execute the scenario and await verification.

### Comparing a Very Subtle Bug

```java
// WRONG: builds the DSL without executing the scenario.
@Test
void shouldHandleOrder_BAD(Scenario scenario) {
    scenario.publish(new OrderPlaced(id, "SKU-READY", 1))
            .andWaitAtMost(Duration.ofSeconds(3))
            .forEventOfType(NotificationRecorded.class)
            .matching(event -> event.orderId().equals(id));
    // Fluent return value ignored; missing toArrive/toArriveAndVerify.
}
```

According to the 1.4 Javadoc, builders carry `@CheckReturnValue`, which IDEs or static analysis may flag when ignored, yet **never assume that annotation automatically makes JUnit fail at runtime**. The snippet above can finish "passed" without the stimulus ever running.

**Correct version**:

```java
scenario.publish(new OrderPlaced(id, "SKU-READY", 1))
        .andWaitAtMost(Duration.ofSeconds(3))
        .forEventOfType(NotificationRecorded.class)
        .matching(event -> event.orderId().equals(id))
        .toArriveAndVerify(event ->
                assertThat(event.orderId()).isEqualTo(id));
```

If no `NotificationRecorded` with the matching ID arrives within the timeout, the terminal `toArriveAndVerify(...)` **fails** because the wait condition is unmet; if an event arrives with the wrong payload, the assertion callback **fails**. You can use `toArrive()` if the contract **only requires a matching event to appear**, while `toArriveAndVerify(...)` is clearer when checking payload details.

### Minimal Yet Complete Real Consumer Example

Add the `notification` module to the sample app with a resulting event:

`src/main/java/com/example/shop/notification/NotificationRecorded.java`:

```java
package com.example.shop.notification;

import java.util.UUID;

public record NotificationRecorded(UUID orderId, String channel) {}
```

`src/main/java/com/example/shop/notification/NotificationJournal.java`:

```java
package com.example.shop.notification;

import java.util.UUID;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
public class NotificationJournal {
    private final Set<UUID> handled = ConcurrentHashMap.newKeySet();

    public void record(UUID id) { handled.add(id); }
    public boolean contains(UUID id) { return handled.contains(id); }
    public void remove(UUID id) { handled.remove(id); }
}
```

`src/main/java/com/example/shop/notification/NotificationListener.java`:

```java
package com.example.shop.notification;

import com.example.shop.order.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class NotificationListener {
    private final NotificationJournal journal;
    private final ApplicationEventPublisher publisher;

    public NotificationListener(NotificationJournal journal,
                                ApplicationEventPublisher publisher) {
        this.journal = journal;
        this.publisher = publisher;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        journal.record(event.orderId());
        publisher.publishEvent(
                new NotificationRecorded(event.orderId(), "EMAIL"));
    }
}
```

This listener writes to an **in-memory journal** and emits an event confirming processing was recorded; it **does not send real emails**. Because it uses `@TransactionalEventListener(AFTER_COMMIT)`, tests need a transaction manager to trigger the listener. In a project with Spring Boot dependency management, add:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>test</scope>
</dependency>
```

In test scope, embedded H2 plus the JDBC starter lets Spring Boot auto-configure a datasource and transaction manager unless overridden. Since the journal is in-memory, the example **needs no SQL tables**. Do not treat this demo setup as production configuration.

`Scenario` test in package `order` explicitly loading the consumer:

```java
package com.example.shop.order;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.mockito.BDDMockito.given;

import java.time.Duration;
import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import com.example.shop.notification.NotificationJournal;
import com.example.shop.notification.NotificationRecorded;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("integration")
@ApplicationModuleTest(extraIncludes = "notification")
class OrderScenarioVerificationTests {
    @Autowired OrderService orders;
    @Autowired OrderStore store;
    @Autowired NotificationJournal journal;
    @MockitoBean StockAvailability stock;

    @Test
    void notificationMustFinishForThisOrder(Scenario scenario) {
        UUID id = UUID.randomUUID();
        given(stock.available("SKU-READY", 1)).willReturn(true);

        scenario.stimulate(
                    () -> orders.place(id, "SKU-READY", 1))
                .andCleanup(() -> {
                    store.deleteById(id);
                    journal.remove(id);
                })
                .andWaitAtMost(Duration.ofSeconds(3))
                .forEventOfType(NotificationRecorded.class)
                .matching(event -> event.orderId().equals(id))
                // TERMINAL: forces execution/waiting/verification.
                .toArriveAndVerify((event, receipt) -> assertAll(
                    "Consumer recorded this exact order",
                    () -> assertThat(receipt.orderId()).isEqualTo(id),
                    () -> assertThat(event.channel()).isEqualTo("EMAIL"),
                    () -> assertThat(journal.contains(id)).isTrue()
                ));
    }
}
```

`stimulate(...)` executes the **real use case** (validation + mocked inventory + event), not merely publishing a fake event. `Scenario` executes the stimulus in a transaction so the `AFTER_COMMIT` listener runs. `extraIncludes = "notification"` is required because the consumer depends **inversely** on `order`; forward dependency modes from `order` do not include the consumer automatically.

**When the listener does not run at all**, `Scenario`'s timeout makes the test fail, instead of a green test whose callback simply never executed. **When the journal or channel is wrong**, the callback assertions fail the test. When protecting durable side effects, cleanup must handle committed side effects directly rather than relying on an outer test transaction's rollback.

### Verification by State: Ensuring the Predicate Truly Must Hold

When no resulting event exists yet state is observable:

```java
scenario.publish(new OrderPlaced(id, "SKU-READY", 1))
        .andWaitAtMost(Duration.ofSeconds(3))
        .forStateChange(
                () -> journal.contains(id),
                Boolean.TRUE::equals)
        .andVerify(isRecorded ->
                assertThat(isRecorded).isTrue());
```

This is an **excerpt inside a class with the listener, transaction manager, and `journal`**, not a complete test case. Remember `Boolean.FALSE` is a **non-null** object; choosing the predicate-free overload that checks only for a "non-null value" can satisfy the condition immediately while state is still `false`. Express the **exact target value**. `andVerify(...)` is the terminal operation for state results; never stop at `forStateChange(...)`.

## 7. Async Verification: Exceptions on Another Thread Do Not Automatically Become JUnit Failures

A test can finish before a worker thread finishes. If an assertion throws inside a `CompletableFuture` while the test case **never awaits or observes the future**, the runner may never see the failure.

```java
// ANTI-PATTERN: do not include in CI as a valid verification.
@Test
void asynchronousAssertionMayNotReachJUnit() {
    CompletableFuture.runAsync(() ->
            assertThat(2 + 2).isEqualTo(5));
    // No join/get; method may pass even though worker fails.
}
```

Version that observes exceptions properly:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class FutureVerificationTests {

    @Test
    void eventuallyComputesExpectedResult() throws Exception {
        CompletableFuture<Integer> operation =
                CompletableFuture.supplyAsync(() -> 2 + 2);

        // get(timeout) awaits completion and throws if worker fails
        // or misses the deadline.
        Integer result = operation.get(2, TimeUnit.SECONDS);

        assertThat(result).isEqualTo(4);
    }
}
```

If a producer uses `@Async void` and throws an exception, that exception may go to `AsyncUncaughtExceptionHandler` or executor logs **instead of the JUnit thread**. Putting assertions inside production listeners is not a reliable strategy. Wait for **observable resulting events, state, or futures** inside the test method; never swallow errors in empty `try/catch` blocks.

### `CountDownLatch.await(...)` Returns a Boolean — Assert It

```java
boolean completed = latch.await(2, TimeUnit.SECONDS);
assertThat(completed)
        .as("Listener must complete before deadline")
        .isTrue();
```

Calling only `latch.await(2, TimeUnit.SECONDS);` returns `false` on timeout yet **does not force the test to fail**. Moreover, a zeroed latch **does not prove business data is right**; after `await`, still assert the event/state for the current correlation ID. For Spring Modulith event flows, `Scenario` typically expresses completion conditions more clearly than manual latches.

### Threads, Transactions, and Late Side Effects

Do not wrap DB work relying on a Spring test-managed transaction inside `assertTimeoutPreemptively(...)`: JUnit runs the executable on another thread and can write data **outside the test's rolled-back transaction**. Prefer `@Timeout(threadMode = SAME_THREAD)` and `Scenario`'s own deadlines. A scenario timeout also does not **cancel** a running listener; post-timeout cleanup must account for late-committed data using unique IDs and isolated infrastructure when needed.

## 8. "Red Control": Deliberately Breaking a Postcondition to Test the Test

A test case that once passed **does not prove** it can catch a broken postcondition. When reviewing new tests or tests suspected of false greens, use a **controlled negative control/mutation check**:

| Experimental Change in Code / Fixture | Which Test Must Turn Red? | Signal to Observe |
| --- | --- | --- |
| Remove `publisher.publishEvent(...)` | `orderMustPersistAndPublishExactlyOneMatchingEvent` | `singleElement()` fails because event never arrives |
| Publish `OrderPlaced` with `quantity + 1` | Publication test | Payload assertion fails despite matching event type/ID |
| Remove `store.save(...)` | Accepted-order test | `Optional.contains(expected)` fails |
| Remove quantity validation before stock call | Invalid-quantity test | Wrong exception or `shouldHaveNoInteractions()` fails |
| Deliberately alter SKU when querying stock | Boundary test | Mock verification or outcome difference fails |
| Remove `NotificationListener` or omit consumer module | `notificationMustFinishForThisOrder` | `Scenario` terminal times out/fails |
| Build `Scenario` without `toArriveAndVerify(...)` | Test-strength check | If JUnit stays green, you caught a **verification gap** to fix |
| Change `NotificationRecorded.channel` to `"SMS"` | Consumer test | Callback payload assertion fails |

These are **diagnostic experiments**, not changes to leave on a production branch. Once you confirm the test turns **red for the right reason**, revert the mutation and rerun to confirm **green**. For controlled automation, you can consider mutation testing (e.g., PIT) with compatible configuration and a fast suite; mutation scores are a signal, not a replacement for reviewing business contracts.

### Three Trustworthy Verification Steps

1. **Green** with the right implementation: test executes, assertions complete, and the report names the test case.
2. **Red** when deleting the exact behavior the test claims to guard: failure comes from **verification**, not unrelated context startup errors.
3. **Green again** after reverting: proves repeatability and clean fixtures.

**Do not confuse "red test" with "right test"**: a test can turn red because of misconfigured dependencies or H2 failing to start. A red-control is only valid when the failure pinpoints the postcondition under attack. Record evidence in the pull request (describing the mutation and catching assertion) without committing broken production code or a permanently failing test.

### Conditional Verification Also Needs a Negative Control

Bad code example:

```java
if (store.findById(id).isPresent()) {
    assertThat(store.findById(id).orElseThrow().quantity())
            .isEqualTo(2);
}
// If no record exists, zero assertions run.
```

Fix:

```java
assertThat(store.findById(id))
        .as("Order %s must exist with quantity=2", id)
        .hasValueSatisfying(record ->
                assertThat(record.quantity()).isEqualTo(2));
```

When `save(...)` is deliberately removed, the fixed version reliably **fails on the empty record**. This is a case of "**verification not happening**" due to a skipped `if` branch — distinct from omitting a `Scenario` terminal, yet following the same fail-closed principle.

## 9. CI Must Also Fail When **Zero Tests Execute**

Even a test case with great assertions is useless if the pipeline **never discovers or selects it**. JUnit `@Tag` only classifies; Gradle/Maven filters and class-naming rules decide which tests get scheduled. "BUILD SUCCESS" with **0 architecture tests** is no proof of valid architecture.

Example of a dedicated architecture gate:

`src/test/java/com/example/shop/ModuleArchitectureTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTests {
    @Test
    void moduleBoundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks boundaries/module dependencies modeled by Spring Modulith. **Tags do not do this for you**; if you delete the `verify()` line, the method still passes. If project code enforces custom rules beyond the default model, declare `allowedDependencies` or add corresponding ArchUnit/custom verification rules.

### Running Groups Separately Without Dropping the Architecture Gate

In a Gradle Java project already configured with JUnit Platform, you can add an architecture task:

```kotlin
import org.gradle.api.tasks.testing.Test

val architectureTest by tasks.registering(Test::class) {
    group = "verification"
    description = "Spring Modulith architecture verification"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    useJUnitPlatform {
        includeTags("architecture")
    }
}

tasks.named("check") {
    dependsOn(architectureTest)
}
```

This is a **configuration snippet** to integrate into a real `build.gradle.kts` with the Java plugin; it does not replace an entire build script. Another job running only `module & !integration` will **not automatically select** architecture tests. Ensure the architecture stage is scheduled and contains real assertions, especially when optimizing test runs by source changes.

### Two Mandatory Checks in CI Reports

1. **Status:** If `verify()` fails, the runner must return a non-zero exit code, the job must be a **required check**, and merging must be blocked.
2. **Count:** Execution reports must show at least one architecture test case actually ran (not merely discovered/skipped). If the executed count drops to **0**, the pipeline must flag a **test-selection error** via a dedicated report/test-count check appropriate for your CI.

Never assume an `includeTags(...)` setting automatically fails Gradle/Maven across all versions when a filter selects 0 test cases. Verify actual runner behavior and maintain an **independent guard** on test reports whenever the architecture gate is mandatory.

### Diagnostic Matrix for Cases That "Should Have Failed"

| Symptom | First Check | Proper Fix |
| --- | --- | --- |
| Test drops an event yet passes | Is there `assertThat(...).hasSize(1)` or only a filter? | Add an assertion that can fail |
| `Scenario` does not run listener yet test passes | Does the DSL chain end with `toArrive...()`/`andVerify(...)`? | Add terminal operation |
| Listener throws exception yet test passes | Does the async thread exception reach the test? | Await event/state/future and fail when missing |
| Record missing yet assertion callback never ran | Is there `Optional.ifPresent` or `if (present)`? | Assert presence first |
| Stock not called yet test passes | Only stubbed, or verified with `verify/then(...).should()`? | Verify according to boundary contract |
| Latch times out yet test passes | Was `await`'s boolean return value asserted? | `assertTrue(completed)` + assert state |
| Mock repository passes yet DB lacks rows | Only testing invocation, not reading real DB | Dedicated repository/datasource integration test |
| `@Disabled`/assumption aborts yet job passes | Are skipped/aborted tests in reports? | Never skip required gates |
| Architecture job passes with 0 tests | Test discovery/naming/tag filter? | Guard test count and invoke `verify()` |

**Key takeaway:** "Failing when verification does not happen" has **two levels**: the test case must execute assertions or terminal operations, and CI must actually **execute that test case**. Missing either one leaves a green result with zero guarantee.

## 10. Review Checklist, Exercises, and References

### Pre-Merge Checklist

| Check Question | Passing Criterion |
| --- | --- |
| Is a clear postcondition stated? | Test name and assertions protect the same contract |
| If production behavior is removed, does the test turn red? | Verified via negative control or explicit assertion logic |
| Is there an assertion after `PublishedEvents.ofType(...)`? | Checks cardinality/payload, not merely calling filter |
| Are there callbacks that run only when data exists? | Asserts presence/cardinality so callbacks cannot be silently skipped |
| With Mockito, is interaction verified when required? | Never confuses stubbing with verification |
| With `Scenario`, is a terminal operation called? | `toArrive...()`/`andVerify(...)` executes the scenario |
| Are events/state filtered by unique ID? | Never matches events from other tests |
| Do eventual outcomes have proper timeouts and predicates? | Not merely sleeping or checking non-null values |
| Do async exceptions reach the JUnit thread? | Future awaited or Scenario waits for explicit outcome |
| Do negative tests verify absence properly? | No forbidden records/events/interactions after error paths |
| Does cleanup run even when assertions fail? | Properly scoped `finally`, rollback, or `Scenario` cleanup |
| Do architecture tests execute real verification? | Calls `ApplicationModules.verify()` or equivalent rule |
| Does CI detect 0 selected tests? | Checks executed test counts; required checks never skipped |

### Focused Practice Exercises

1. **Spot a false-green test:** Write a `@Test` containing only `events.ofType(OrderPlaced.class).matching(...)`. Remove publication in `OrderService`. Is the test green or red? Add `hasSize(1)` and explain the change.
2. **Verify event count:** Modify `OrderService` to publish two `OrderPlaced` events for the same ID. Compare `isNotEmpty()` with `singleElement()`, picking the assertion matching the "one command — one event" contract.
3. **Verify payload:** Keep type and ID right, yet alter quantity in the event. Write a `satisfies(...)` callback that fails on the wrong field.
4. **Omitted Mockito verification:** Stub `stock.available(...)` while deliberately removing the `stock.available(...)` call from the use case and replacing it with static logic. Identify which assertion/mock verification catches the uncalled dependency.
5. **Absent Optional:** Compare `Optional.ifPresent(assertion)` with `hasValueSatisfying(...)` when removing `store.save(...)`.
6. **Scenario missing terminal:** Build `scenario.publish(...).forEventOfType(...).matching(...)` without calling `toArrive()`. Then add the terminal operation and watch the test fail when the listener is not loaded.
7. **Unawaited Future:** Write `CompletableFuture.runAsync(...)` with a deliberately failing assertion. Compare ignoring the future against `future.get(timeout)` propagating the exception to JUnit.
8. **Rejection branch:** Make `OrderService` publish an event before throwing `INVALID_ORDER`. Which test must assert **no event** to catch this bug?
9. **Red/green mutation:** With at least two postconditions (state and event), perform a red-control check and revert the mutation. Note which assertion produced the failure.
10. **Zero-test CI:** Alter the architecture task's tag filter so zero test cases run. Build a guard using JUnit XML/test-report counts and required checks, refusing meaningless "successful" builds.

### References

- [JUnit Jupiter 5.14 — Assertions, assertThrows, and assertAll](https://docs.junit.org/5.14.4/api/org.junit.jupiter.api/org/junit/jupiter/api/Assertions.html)
- [JUnit Jupiter User Guide — Writing Tests](https://docs.junit.org/5.14.4/writing-tests/index.html)
- [Mockito Javadoc — verify and BDDMockito](https://site.mockito.org/javadoc/current/org/mockito/Mockito.html)
- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — Testing Published Events](https://docs.spring.io/spring-modulith/reference/1.4/events.html)
- [Spring Modulith 1.4 API — Scenario](https://docs.spring.io/spring-modulith/docs/1.4.0/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith 1.4 API — Scenario.When.EventResult](https://docs.spring.io/spring-modulith/docs/1.4.0/api/org/springframework/modulith/test/Scenario.When.EventResult.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
