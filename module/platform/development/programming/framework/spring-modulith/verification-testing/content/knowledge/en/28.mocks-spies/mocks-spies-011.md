# Resetting Mocks Between Scenarios

## 1. Which Boundary Does "Between Scenarios" Mean?

In a Spring Modulith test, at least three distinct things are often lumped together as "test state":

1. **Mockito mock state:** recorded calls (*invocations*), `when(...).thenReturn(...)` setups (*stubbings*), and answer counters/sequences.
2. **Spring test context state:** injected beans/mocks, cached `ApplicationContext`, active listeners, transaction managers, and executors.
3. **Business state:** rows in the database, published events, publications in the Event Publication Registry, caches/queues, and external side effects.

**Resetting Mockito affects only the first item.** It does not delete JPA rows, retract published events, cancel sent HTTP requests, or necessarily stop an async listener.

In the **Mocks and Spies** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** course, the goal is verifying module boundaries via `ApplicationModules`, `@ApplicationModuleTest`, databases, events, and CI quality gates. Therefore, "resetting mocks between scenarios" is not just picking a Mockito API: you must identify **which scenario**, **when it truly ends**, and **which state must be isolated**.

### Two Meanings of "Scenario" to Keep Separate

**A. Two independent JUnit methods**:

~~~java
@Test void acceptsOrder() { /* scenario A */ }
@Test void rejectsOrder() { /* scenario B */ }
~~~

With `@MockitoBean` managed by Spring Test and the default `AFTER` reset mode, mocks are normally reset **after each test method**. Spring may **reuse the same `ApplicationContext`** for both; resetting mocks does not mean Spring creates a new context.

**B. Two stimulate/observe phases inside the *same* method**:

~~~java
@Test
void twoStepsInsideOneTest() {
    // Stimulus A; verify outcome A.
    // Stimulus B; verify outcome B.
}
~~~

Automatic resets at the **test method** boundary do not run between steps A and B. Even when using Spring Modulith's `Scenario` to describe an event flow, each stimulate/wait call is **not automatically** a Mockito reset boundary.

**Decision question before calling `reset(...)`:** Do you need to "clear verified invocations from step A to count step B separately," or do you need to "wipe and reconfigure the mock's answers"? Those two needs have different answers.

## 2. Comparing reset(), clearInvocations(), and @MockitoBean Reset Modes

| Mechanism | Clears invocations? | Clears stubbings? | Boundary/meaning |
| --- | --- | --- | --- |
| `Mockito.clearInvocations(mock)` | **Yes.** | **No.** | Clears call history at a checkpoint while preserving `when(...)`. |
| `Mockito.reset(mock)` | **Yes.** | **Yes.** | Restores the mock to default behavior; must restub before use. |
| `@MockitoBean(reset = MockReset.AFTER)` | **Yes, after test method.** | **Yes.** | Spring Test resets the registered mock after each test method; this is the annotation's common default. |
| `@MockitoBean(reset = MockReset.BEFORE)` | **Yes, before test method.** | **Yes.** | Choose when you need mocks cleaned before each method instead of after. |
| `@MockitoBean(reset = MockReset.NONE)` | **Not automatically.** | **Not automatically.** | Use only with an explicit state/isolation management strategy. |
| `@Mock` with `MockitoExtension` | Managed by Mockito/JUnit per test lifecycle. | Per test lifecycle. | Pure unit tests: rarely need manual reset between methods. |

In Spring Framework 6.2+, `@MockitoBean` and `@MockitoSpyBean` expose the `reset` attribute using `org.springframework.test.context.bean.override.mockito.MockReset`. In older Spring Boot versions, `@MockBean`/`@SpyBean` have a corresponding reset API in a **different package/version**; do not mix imports.

### 2.1. JUnit Snippet Proving the Behavioral Difference

~~~java
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

class ClearVersusResetTests {

    interface StockPort {
        boolean available(String sku);
    }

    @Test
    void clearKeepsStubsButResetDropsThem() {
        StockPort stock = mock(StockPort.class);
        when(stock.available("SKU-1")).thenReturn(true);

        assertThat(stock.available("SKU-1")).isTrue();
        verify(stock).available("SKU-1");

        clearInvocations(stock);
        verifyNoInteractions(stock);

        // Stub remains intact; this is the FIRST call after checkpoint.
        assertThat(stock.available("SKU-1")).isTrue();
        verify(stock).available("SKU-1");

        reset(stock);
        verifyNoInteractions(stock);

        // Unstubbed primitive boolean -> Mockito returns false.
        assertThat(stock.available("SKU-1")).isFalse();
    }
}
~~~

In this method, `reset(stock)` is an **illustration** to contrast the two behaviors. It is not advice to call `reset` routinely. More common in practice is `clearInvocations` at a **checkpoint between two phases**, or splitting two phases into **two independent tests**.

### 2.2. Things That Are NOT Reset

~~~text
Mockito.reset(inventoryMock)
    ├─ clears stubs/invocations on inventoryMock
    ├─ DOES NOT delete shop_orders in the database
    ├─ DOES NOT clear already-observed PublishedEvents
    ├─ DOES NOT undo publications / broker deliveries
    └─ DOES NOT synchronize still-running listeners
~~~

If a test passes only after "resetting the mock and hoping the system returns to square one," it may be overlooking DB fixtures, async work, context caching, or idempotency state.

## 3. Running Example: Mock Only the Inventory API, Keep the orders Module Real

Suppose a Spring Boot application lives in `com.example.shop`, with two application modules `catalog` and `orders`:

~~~text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── api
│   │   ├── InventoryAvailability.java
│   │   └── package-info.java
│   └── internal
│       └── InventoryService.java
└── orders
    ├── OrderService.java
    ├── OutOfStockException.java
    ├── package-info.java
    ├── events
    │   ├── OrderSubmitted.java
    │   └── package-info.java
    └── internal
        ├── OrderEntity.java
        └── OrderRepository.java
~~~

The `orders` module queries only `catalog.api.InventoryAvailability` for stock availability. We **mock solely that cross-module public collaborator**; `orders`'s repository and the event publisher remain real to yield persistence/event evidence. Never import `catalog`'s internal implementation or repository just to make stubbing easier.

### 3.1. catalog API and Module Constraints

File `catalog/api/InventoryAvailability.java`:

~~~java
package com.example.shop.catalog.api;

import java.util.UUID;

public interface InventoryAvailability {
    boolean isAvailable(UUID skuId, int quantity);
}
~~~

File `catalog/api/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.catalog.api;
~~~

File `orders/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog :: api")
package com.example.shop.orders;
~~~

### 3.2. Real Repository, Event, and Transactional Service

File `orders/internal/OrderEntity.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.UUID;

@Entity
@Table(name = "shop_orders")
public class OrderEntity {

    @Id
    private UUID id;

    @Column(name = "sku_id", nullable = false)
    private UUID skuId;

    @Column(nullable = false)
    private int quantity;

    protected OrderEntity() {}

    public OrderEntity(UUID id, UUID skuId, int quantity) {
        this.id = id;
        this.skuId = skuId;
        this.quantity = quantity;
    }

    public UUID getId() { return id; }
    public UUID getSkuId() { return skuId; }
    public int getQuantity() { return quantity; }
}
~~~

File `orders/internal/OrderRepository.java`:

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
~~~

File `orders/events/OrderSubmitted.java`:

~~~java
package com.example.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
        UUID orderId, UUID skuId, int quantity) {}
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

File `orders/OutOfStockException.java`:

~~~java
package com.example.shop.orders;

public class OutOfStockException extends RuntimeException {
    public OutOfStockException() {
        super("Not enough stock");
    }
}
~~~

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.catalog.api.InventoryAvailability;
import com.example.shop.orders.events.OrderSubmitted;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Objects;
import java.util.UUID;

@Service
public class OrderService {

    private final InventoryAvailability inventory;
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderService(InventoryAvailability inventory,
                        OrderRepository orders,
                        ApplicationEventPublisher publisher) {
        this.inventory = inventory;
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public void place(UUID orderId, UUID skuId, int quantity) {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(skuId);
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive");
        }
        if (!inventory.isAvailable(skuId, quantity)) {
            throw new OutOfStockException();
        }

        orders.save(new OrderEntity(orderId, skuId, quantity));
        publisher.publishEvent(
                new OrderSubmitted(orderId, skuId, quantity));
    }
}
~~~

The example intentionally keeps a single outbound dependency to focus on **the lifecycle of the `InventoryAvailability` mock**. If a real system also performs stock reservation/decrement, a cross-module contract ensuring consistency under concurrency is needed; boolean availability here **does not** prove atomic stock reservation.

## 4. Two JUnit Scenarios: @MockitoBean Reset AFTER Does the Right Job

Place the test under `com.example.shop.orders` so `@ApplicationModuleTest` selects the `orders` module. In `STANDALONE` mode, `catalog.internal.InventoryService` is not bootstrapped; Spring Test supplies the `InventoryAvailability` mock.

~~~java
package com.example.shop.orders;

import com.example.shop.catalog.api.InventoryAvailability;
import com.example.shop.orders.events.OrderSubmitted;
import com.example.shop.orders.internal.OrderRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockReset;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ApplicationModuleTest
class OrderModuleMockLifecycleTests {

    @Autowired OrderService orders;
    @Autowired OrderRepository repository;

    // AFTER is also the default; stated explicitly to clarify lifecycle.
    @MockitoBean(reset = MockReset.AFTER)
    InventoryAvailability inventory;

    @Test
    void acceptsWhenInventoryIsAvailable(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID skuId = UUID.randomUUID();

        when(inventory.isAvailable(skuId, 2)).thenReturn(true);

        orders.place(orderId, skuId, 2);

        verify(inventory).isAvailable(skuId, 2);
        assertThat(repository.findById(orderId))
                .get()
                .satisfies(row -> {
                    assertThat(row.getSkuId()).isEqualTo(skuId);
                    assertThat(row.getQuantity()).isEqualTo(2);
                });
        assertThat(events.ofType(OrderSubmitted.class)
                .matching(OrderSubmitted::orderId, orderId))
                .hasSize(1);
    }

    @Test
    void rejectsWhenInventoryIsNotAvailable(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID skuId = UUID.randomUUID();

        // Independent of the other test's true stub.
        when(inventory.isAvailable(skuId, 2)).thenReturn(false);

        assertThatThrownBy(() ->
                orders.place(orderId, skuId, 2))
                .isInstanceOf(OutOfStockException.class);

        verify(inventory).isAvailable(skuId, 2);
        assertThat(repository.existsById(orderId)).isFalse();
        assertThat(events.ofType(OrderSubmitted.class)
                .matching(OrderSubmitted::orderId, orderId))
                .isEmpty();
    }
}
~~~

**No `@BeforeEach void resetIt() { reset(inventory); }` is needed.** Spring Test manages resetting the overridden bean via `MockReset.AFTER`; each test declares its own stubbing. Method order does not matter, and both use unique UUIDs so neither requires a globally empty database to pass.

### Exact Things to Observe

| Fact | Evidence in test |
| --- | --- |
| Mock after test A does not leak `true` stubbing/invocations into test B. | Reset mode managed by Spring Test; B explicitly stubs `false` and verifies its own call. |
| Real order is saved when stock is sufficient. | Real JPA repository `findById`. |
| Order is not saved when out of stock. | Real JPA repository `existsById` returns false. |
| Spring actually publishes `OrderSubmitted`. | `PublishedEvents` with unique `orderId`. |
| Other module listeners completed or broker received it. | **Not proven** by these two tests. |

This test needs Spring Modulith test support, a datasource, the `shop_orders` schema, and a transaction manager. **Do not put `@Transactional` on the entire test class** if you need to conclude `OrderService.place` opened and committed a real transaction before querying; a default-rollback outer test transaction changes the meaning of the evidence.

### 4.1. Never Verify Resets Using Fixed JUnit Ordering

Never write "test B passes because test A ran first" or use `@TestMethodOrder` to share stubbing. A sound suite must pass when:

- Running method B alone.
- Running the class in any order.
- Re-running method A repeatedly.

If B needs A to create data, extract a single **workflow test** with explicit setup/steps instead of disguising dependencies between two JUnit methods.

## 5. Multiple Steps Inside One Method: Timely clearInvocations()

Suppose you must test two order placements **within a single use-case test** to prove each stimulus checks inventory once. Because both steps live in one `@Test`, automatic `AFTER` resets run **only after the method ends**.

Without clearing, the second `verify(inventory).isAvailable(skuId, 1)` sees **two invocations**, and Mockito throws `TooManyActualInvocations`. When you need a formal checkpoint, use `clearInvocations` — **preserving the stub** for part B to keep using.

~~~java
// Add this method to OrderModuleMockLifecycleTests.
@Test
void eachStimulusCallsInventoryOnceWithinOneTest(
        PublishedEvents events) {
    UUID skuId = UUID.randomUUID();
    UUID firstOrderId = UUID.randomUUID();
    UUID secondOrderId = UUID.randomUUID();

    when(inventory.isAvailable(skuId, 1)).thenReturn(true);

    // ===== Scenario A =====
    orders.place(firstOrderId, skuId, 1);
    verify(inventory).isAvailable(skuId, 1);
    assertThat(repository.existsById(firstOrderId)).isTrue();
    assertThat(events.ofType(OrderSubmitted.class)
            .matching(OrderSubmitted::orderId, firstOrderId))
            .hasSize(1);

    // Checkpoint after A is fully verified; clear only invocation history.
    org.mockito.Mockito.clearInvocations(inventory);
    org.mockito.Mockito.verifyNoInteractions(inventory);

    // ===== Scenario B =====
    // The true stub from A STILL applies.
    orders.place(secondOrderId, skuId, 1);
    verify(inventory).isAvailable(skuId, 1);
    assertThat(repository.existsById(secondOrderId)).isTrue();
    assertThat(events.ofType(OrderSubmitted.class)
            .matching(OrderSubmitted::orderId, secondOrderId))
            .hasSize(1);
}
~~~

This checks the invocation contract **per step**, **not** as two independent tests. The mock was cleared once between A and B, yet **both rows and both events still exist**. Hence every DB/event assertion filters by `orderId`, never asserting `assertThat(repository.count()).isEqualTo(1)` or `assertThat(events.ofType(OrderSubmitted.class)).hasSize(1)` at the end of step B.

### 5.1. Cases Where clearInvocations Is *Unneeded*

If the real goal is "calling `orders.place` twice checks stock twice," assert the **total of two invocations**:

~~~java
verify(inventory, org.mockito.Mockito.times(2))
        .isAvailable(skuId, 1);
~~~

When the goal fits a single total assertion, `clearInvocations` only adds noise and can hide extra calls **prior to the checkpoint**. Clear history only when **the contract requires per-phase accounting** and phase A has already been thoroughly verified.

### 5.2. Sequential Stubbing Is Not Rewound by clearInvocations

~~~java
when(inventory.isAvailable(skuId, 1))
        .thenReturn(true, false);

orders.place(firstOrderId, skuId, 1);  // Receives true.
clearInvocations(inventory);          // Clears calls, DOES NOT rewind stub.

assertThatThrownBy(() ->
        orders.place(secondOrderId, skuId, 1))
        .isInstanceOf(OutOfStockException.class); // Receives false.
~~~

This is a **standalone snippet** (needing `skuId`, IDs, imports, and `@Test` as above); do not paste it into a method already stubbing `thenReturn(true)` without cleaning setup. `clearInvocations` preserves the *answer sequence state*; when two separate decisions are needed, **intentionally** restub or split tests instead of expecting a reset to "rewind" the sequence.

## 6. When Does reset() Between Steps Lead a Test to Wrong Conclusions?

A common mistake is choosing `reset(mock)` when you only wanted to clear invocation history:

~~~java
// Illustrative snippet inside OrderModuleMockLifecycleTests.
UUID skuId = UUID.randomUUID();
when(inventory.isAvailable(skuId, 1)).thenReturn(true);

orders.place(UUID.randomUUID(), skuId, 1);
verify(inventory).isAvailable(skuId, 1);

// Reset wipes BOTH stubs and calls.
org.mockito.Mockito.reset(inventory);

// In Mockito, an unstubbed boolean defaults to false:
// service.place(...) will throw OutOfStockException.
assertThatThrownBy(() ->
        orders.place(UUID.randomUUID(), skuId, 1))
        .isInstanceOf(OutOfStockException.class);
~~~

This is a side effect of resetting, **not proof** that "scenario B has a stock outage." If you forget to restub, test B can take the wrong branch solely because the mock's configuration was wiped. With `clearInvocations(inventory)`, the `true` answer stays; with `reset(inventory)`, you must rewrite:

~~~java
org.mockito.Mockito.reset(inventory);
when(inventory.isAvailable(skuId, 1)).thenReturn(true);
~~~

However, if every step needs resetting and reconfiguring like an independent test, **split them into separate `@Test` methods**. Tests need less cleanup boilerplate, run independently more easily, and avoid hiding bugs that appear only due to phase ordering.

### 6.1. Choosing BEFORE, AFTER, or NONE?

`@MockitoBean` allows configuring:

~~~java
@MockitoBean(reset = MockReset.AFTER)
InventoryAvailability inventory;
~~~

This is the common default: each test method sets up stubs, verifies interactions, and Spring Test resets the mock after the test method finishes. If your suite policy prefers resetting **before each test method**:

~~~java
@MockitoBean(reset = MockReset.BEFORE)
InventoryAvailability inventory;
~~~

These two snippets show **alternative configurations**; never declare both on the same bean in one test class. `BEFORE` does not reset between `Scenario.stimulate(...)` calls inside one method.

`MockReset.NONE` disables auto-reset:

~~~java
@MockitoBean(reset = MockReset.NONE)
InventoryAvailability inventory;
~~~

Use `NONE` only when you have a **specific reason and custom isolation**; if `ApplicationContext` is cached, stubs and invocation history can bleed across methods, producing false positives or `TooManyActualInvocations` depending on test order. It is especially dangerous when a test using `verifyNoInteractions` accidentally inherits calls from a prior test.

### 6.2. @BeforeEach Beats @BeforeAll for Stubbing

With auto reset `AFTER`, declare needed stubs **inside each test** or in `@BeforeEach`:

~~~java
@BeforeEach
void prepareInventory() {
    when(inventory.isAvailable(
            any(UUID.class), eq(1)))
            .thenReturn(true);
}
~~~

This snippet needs imports for `BeforeEach`, `UUID`, `any`, `eq`, and `when`. Use shared setup only when **every** test genuinely needs that stub; "out-of-stock" tests should explicitly declare the answer for their own case rather than relying on a hidden default. When shared setup is unnecessary, per-method stubbing as in Section 4 is clearer.

**Never place multi-test stubs once in `@BeforeAll` expecting them to survive**: resets after the first test can wipe the stub and leave the second test running on default behavior. Even with `@TestInstance(PER_CLASS)`, mock beans in the Spring context reset per test method, not per test-instance lifetime.

### 6.3. Unit @Mock vs. @MockitoBean

`@ExtendWith(MockitoExtension.class)` plus JUnit's default `PER_METHOD` lifecycle typically creates fresh mocks per method. Thus pure unit tests also **do not need** manual resets between methods. Conversely, `@MockitoBean` is a bean override in the **Spring Test `ApplicationContext`**, where context caching can reuse the same injected bean instance across methods. Framework auto-reset isolates **Mockito state** without rebuilding the entire context.

### 6.4. Spies Also Reset History, Not Real Effects

If you wrap a real service with:

~~~java
@MockitoSpyBean(reset = MockReset.AFTER)
AuditService auditService;
~~~

the spy may have executed **real JPA writes, HTTP calls, or cache mutations**. Mockito's reset does not undo those side effects. Never use a spy thinking "keep real logic yet reset state" when database isolation is needed; persistent state must be cleaned or reset via its own contract.

## 7. Scenario and Async Listeners: Never Reset While Work Is Still Running

Spring Modulith provides `Scenario` for tests that trigger events and await an outcome. However, **the end of a `Scenario` step is not an automatic call to `Mockito.reset`**. Especially with `@ApplicationModuleListener` or `@Async`, an event can be published in the source transaction while the listener runs on another thread **after commit**.

~~~mermaid
sequenceDiagram
    participant Test
    participant Orders as OrderService
    participant Pub as Spring event publisher
    participant Worker as Async listener
    participant Mock as Mock outbound gateway
    Test->>Orders: Stimulus A
    Orders->>Pub: publish OrderSubmitted(A)
    Orders-->>Test: source transaction completes
    Pub-->>Worker: after-commit delivery (async)
    Note over Test,Worker: Listener may still be running
    Test-->>Mock: reset() too early
    Worker->>Mock: send(A) after reset
    Note over Mock,Test: Invocation leaks into phase B or fails checks
~~~

**Mistake:** Test A observes `OrderSubmitted(A)` in `PublishedEvents`, immediately calls `reset(notificationGateway)`, and starts B. `PublishedEvents` proves the producer emitted the event, **not that listener A finished processing**. Phase B may then see late calls from A, or A's stubbing may be wiped before listener A uses it.

### 7.1. The Right Checkpoint Is *After Outcome A Is Observed*

In an integration test loading the real listener, if the listener:

1. Receives `OrderSubmitted(A)`.
2. Calls `NotificationGateway.send(A)` (mocked at the outbound boundary).
3. Saves `NotificationReceipt(A)` in its own processing transaction.

you can wait for **the receipt row to commit** and verify the gateway before clearing invocation history:

~~~java
// Snippet for an integration test loading the real listener,
// notificationGateway is @MockitoBean, receipts is real JPA.
await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(receipts.existsByOrderId(firstOrderId))
                        .isTrue());

verify(notificationGateway).send(firstOrderId);

// Checkpoint only after callback A and its side effect are confirmed.
clearInvocations(notificationGateway);

// Now stimulate scenario B with its own unique ID.
~~~

This snippet requires Awaitility, repositories/fixtures, and a listener with matching execution order; it is **not a standalone test class**. In particular, delivered events may be reprocessed on retry: to verify "no duplicates," assert durable idempotency/business state and publication completion rather than relying purely on mock resets.

### 7.2. await verify(...) and await State Are Two Different Proofs

~~~java
await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                verify(notificationGateway)
                        .send(firstOrderId));
~~~

This waits only for **the invocation to occur**. If the listener must still write/commit to a database or mark publication completed **after calling the gateway**, the test cannot conclude it finished. Prefer awaiting **durable outcome conditions** whenever that is the business goal.

### 7.3. Why Can Even Post-Method Reset AFTER Fail to Rescue Broken Async Tests?

Spring Test's auto-reset runs with the test method lifecycle and does not wait indefinitely for unfinished async callbacks. If a test ends right after publishing an event, a listener can keep calling the same mock **after teardown**, polluting the next test. The fix is **awaiting listener A at the right observable boundary** and managing executors/registries and fixtures, not switching reset mode to `NONE` or adding fixed `Thread.sleep` calls.

When using Spring Modulith's `Scenario` API, choose wait conditions for **events or state** matching the real objective; waiting for **an event to be emitted** does not guarantee **a listener finished processing it**. Check the `Scenario` API against your project's Spring Modulith version and never treat the stimulus DSL as a Mockito isolation mechanism.

## 8. Spring Context Cache, Parallel Tests, and Non-Mockito State

An `@ApplicationModuleTest` can reuse a **Spring Test-cached `ApplicationContext`** for speed. Resetting mocks `AFTER` cleans stubs/invocations between methods, yet **does not create a fresh `ApplicationContext`, fresh datasource, or fresh thread pool**.

### 8.1. State Sources, Proper Handling, and Failure Signals

| State | Cleared by `reset(mock)`? | Proper isolation |
| --- | --- | --- |
| `InventoryAvailability` stubbing | **Yes.** | Auto-reset `AFTER` between JUnit methods; stub per test. |
| Mock invocation counts | **Yes.** | `clearInvocations` when checkpointing within one method. |
| `shop_orders` rows | **No.** | Unique UUIDs, fixture cleanup/migrations, transaction isolation. |
| `PublishedEvents` observed in method | **No.** | Filter by event/business ID; understand collector lifecycle. |
| Incomplete publications in registry | **No.** | Registry store/transaction cleanup, test recovery per target. |
| Caches, static fields, singleton mutable state | **No.** | Reset real state; use isolated contexts when needed. |
| Broker topics or HTTP provider side effects | **No.** | Isolated test containers/namespaces/keys, provider sandboxes, and cleanup. |
| Unfinished `@Async` callbacks | **No.** | Await completion/outcomes and control executors. |

`@DirtiesContext` can force Spring to build a fresh context when hard-to-reset state cannot be avoided, yet **should never be the default fix just because a mock holds stale invocations**: it slows the suite down and still does not clean external databases or brokers outside the context.

### 8.2. JUnit @Nested, @RepeatedTest, and @ParameterizedTest

Across separate test methods/invocations, Spring Test lifecycles typically reset **per test execution**. However, `@Nested` classes can share contexts; `@TestInstance(PER_CLASS)` retains the test instance; and `@RepeatedTest` does not clean business state/databases between repetitions. Therefore:

- Stub in each invocation or `@BeforeEach`.
- Use unique data IDs or controlled fixture cleanup.
- Never rely on test execution order.
- Assert outcomes by scenario ID, never by global DB `repository.count()`.

### 8.3. Parallel Execution on the Same Mocked Spring Bean

Two test methods or classes can share the **same cached context and mock bean**. If they run in parallel, one test can invoke/verify the mock while another resets or stubs it, causing races and nondeterministic results. Mockito also makes no thread-safety guarantee when one thread resets a mock **concurrently** while another thread uses it.

Sound options:

1. Do not run integration tests in parallel if they share mutable mocks/contexts.
2. Separate test contexts or profiles when strong isolation is needed; weigh bootstrap cost.
3. For multi-phase workflows, use one test with explicit checkpoints and **await async completion**.
4. If you must parallelize, scope collaborators/fixtures separately rather than mutating stubs on a shared singleton mock.

`@Execution(SAME_THREAD)` on **one** class helps serialize tests inside that class, yet does not stop other classes sharing the same context from running concurrently. Parallelism policies must be aligned at the suite/CI level.

### 8.4. A Mock Different from the Object Injected Into the Service

If you manually create:

~~~java
InventoryAvailability local =
        org.mockito.Mockito.mock(InventoryAvailability.class);
org.mockito.Mockito.reset(local);
~~~

only `local` is reset. If `OrderService` injects the `@MockitoBean InventoryAvailability inventory` from the Spring context, `local` **is not the object the service calls**. Resetting or verifying the wrong mock yields false evidence. Use the exact field injected by Spring Test into the SUT or test, without creating disconnected duplicate mocks of the same type.

## 9. Diagnosing Flaky Tests: Separating Stub Leaks, Invocation Leaks, and Business State Leaks

A failure that appears only when running the **whole class**, yet vanishes when running **one test**, is not automatically a Mockito reset bug. Identify which layer is leaking:

| Symptom | What to inspect | Layer-appropriate verification & fix |
| --- | --- | --- |
| `TooManyActualInvocations` in step B inside the **same method**. | Invocation A remains on the mock. | Assert A first; if counting B separately, call `clearInvocations` after checkpoint. |
| Step B rejected even though A stubbed `true`. | `reset(mock)` ran between steps, wiping stubbing. | Replace with `clearInvocations` or restub B explicitly. |
| Test method B inherits stub from method A. | `MockReset.NONE`, stubbing outside per-test setup, or reset listener missing. | Use `MockReset.AFTER`, stub per method, check test integration setup. |
| B fails only under parallel execution. | Another test stubs/resets the same cached mock. | Isolate contexts or disable parallelism for mock-sharing tests. |
| Mock was reset yet `repository.count()` keeps growing. | Database was not cleaned. | Fixture/transaction cleanup, unique IDs; do not call extra `Mockito.reset`. |
| `PublishedEvents` still shows two events after `clearInvocations`. | Event collector is not the inventory mock. | Filter with `matching(OrderSubmitted::orderId, id)`; understand collector scope. |
| Invocation appears *after* test A while B is running. | Late async listener execution. | Await outcome A completely; check registry/retries instead of resetting mid-flight. |
| `verify` sees zero calls even though service ran. | Verifying a disconnected manual mock, different qualifier/bean override, or cross-module issue. | Inspect the actual Spring-injected object; avoid duplicate manual mocks. |
| After `reset(spy)` DB still contains audit row. | Spy ran the real method. | Clean real data; remove spy if invocation tracking is unneeded. |
| After `@DirtiesContext` duplicate records still remain. | Database/container is still reused. | Clean DB per schema/tenant; rebuilding context does not wipe the DB. |

### 9.1. Minimal Ordered Debugging Process

1. **Scope it:** does the error occur within one multi-step method, between two JUnit methods, between two classes, or only in parallel?
2. **Check mock type:** `MockitoExtension` `@Mock`, `@MockitoBean`/Boot `@MockBean`, or spy? Is the mock really the bean used by the SUT?
3. **Check reset mode:** default `AFTER`, or changed to `NONE`? Does the test use `@BeforeAll` or shared static setup?
4. **Check call counts before/after checkpoints:** did assertion A actually run before `clearInvocations`? Are any callbacks from A still unfinished?
5. **Inspect stubbing:** did `reset` wipe config? Which element is a sequential `thenReturn` on?
6. **Inspect non-mock state:** query DB by business ID; inspect events/registry/queues/caches instead of repeatedly resetting Mockito.
7. **Check isolation:** unique IDs, schema cleanup, Spring context caching, and parallel execution.
8. **Check module boundaries:** run `ApplicationModules.verify()` if a mock was created merely to patch over calling another module's internal package.

### 9.2. When You Need to Prove Auto-Reset in the Test Setup Itself

If a suite suspects auto-reset is not firing, you can write a **temporary diagnostic test** using the Spring-managed mock:

~~~java
@Test
void diagnosticStartsWithNoInventoryInteractions() {
    // Use only when context startup/fixtures do not call inventory.
    org.mockito.Mockito.verifyNoInteractions(inventory);
}
~~~

This test is meaningful only when it **does not depend on any prior test**, and context initialization does not intentionally call `inventory`. Never keep a test that passes only when another method runs or does not run before it. A more durable solution is establishing the right reset mode, per-test stubbing, and awaiting async outcomes to completion.

## 10. Quality Gates, Exercise, and Checklist for Scenario Resets

### 10.1. Focused Test Matrix

| Quality gate | What to guarantee | Appropriate test |
| --- | --- | --- |
| **Unit mock lifecycle** | `clearInvocations` keeps stubs; `reset` clears both. | JUnit + Mockito test in Section 2. |
| **Per-method isolation** | Method A's stubbing never affects B. | `@ApplicationModuleTest` with `MockReset.AFTER`, per-method stubs. |
| **Within-method checkpoint** | Verify A before clearing; count B separately. | Two-stimulus test in Section 5. |
| **Correct negative path** | Mock `false` saves no order and emits no `OrderSubmitted`. | Real DB + `PublishedEvents`, filtered by `orderId`. |
| **Async completion** | Never reset while listener A is still running. | `Scenario`/Awaitility with business side effects or registry state. |
| **Context/parallel isolation** | No reset/stub races across context-sharing tests. | Test suite policy, parallelism config, and context fixtures. |
| **Persistent state isolation** | Mock resets are never used as DB/broker cleanup. | JPA/integration fixtures, ID-scoped state assertions. |
| **Architecture** | `orders` depends only on `catalog :: api`. | `ApplicationModules.of(ShopApplication.class).verify()`. |

Independent architecture gate:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

The architecture test verifies module dependency rules, public/named interfaces, and cycles under Spring Modulith; it **does not reset Mockito** or test transactions/event processing. Quality gates complement rather than replace one another.

### 10.2. Exercise: Fixing a Suite That Passes Only in Isolation

A team has the following test class:

~~~java
@ApplicationModuleTest
class FragileOrderTests {

    @MockitoBean(reset = MockReset.NONE)
    InventoryAvailability inventory;

    @Autowired OrderService orders;
    @Autowired OrderRepository repository;

    @Test
    void firstScenario() {
        UUID skuId = UUID.randomUUID();
        when(inventory.isAvailable(skuId, 1))
                .thenReturn(true);
        orders.place(UUID.randomUUID(), skuId, 1);
        verify(inventory).isAvailable(skuId, 1);
    }

    @Test
    void secondScenario() {
        // No stub for the SKU used here.
        orders.place(UUID.randomUUID(),
                UUID.randomUUID(), 1);
    }
}
~~~

This is an **intentionally buggy scenario** requiring imports from earlier sections. Questions:

1. Why can `MockReset.NONE` let invocations/stubbing from one method leak into another through a Spring-cached context?
2. Why can't `secondScenario` assume stock is available by default?
3. If you add `reset(inventory)` at the start of every method, does the test now have database/event and async isolation?
4. To give B its own `true` stub without depending on A/B order, how should the test change?
5. If A and B are two phases inside **one test**, where should `clearInvocations` be placed?
6. If A emits an event to an async `@ApplicationModuleListener` that uses a mock gateway, when may phase B begin?

**Answers and Fixes:**

1. With `NONE`, Spring Test skips auto-reset; the cached mock retains stubs/invocations. Switch back to default `@MockitoBean(reset = MockReset.AFTER)` unless you have a specific reason and dedicated isolation.
2. Mockito returns `false` by default for unstubbed booleans; method B may throw `OutOfStockException`. That reflects missing setup, not necessarily a business defect.
3. No. Mockito reset clears only mock state; DB rows, event collectors, registry records, and async tasks are separate state.
4. B creates its own `skuId`, stubs `when(inventory.isAvailable(skuId, 1)).thenReturn(true)`, and asserts rows/events by B's `orderId`; both tests become self-contained.
5. Verify A's behavior completely, ensure all necessary async work from A has finished, **then** call `clearInvocations` if the goal is counting B separately while keeping stubs. If counting totals, do not clear — verify `times(2)`.
6. Only after observing adequate evidence for A — such as committed durable state or an outcome properly awaited with `Scenario`. Producer `PublishedEvents` seeing the event is not enough to prove the receiver finished.

### 10.3. Checklist Before Merging

- [ ] Clarified whether "scenario" means **a JUnit method** or **a phase within the same method**.
- [ ] `@MockitoBean` uses an appropriate reset mode; prefer default `AFTER`.
- [ ] Never put cross-test stubs in `@BeforeAll` expecting them to survive resets.
- [ ] Each test defines its own inputs/stubs and never relies on test order.
- [ ] When only clearing invocation history, use `clearInvocations`, not `reset`.
- [ ] When `reset` is used intentionally, restub all necessary behavior afterward.
- [ ] When using sequential `thenReturn`, understand `clearInvocations` does not rewind to the first answer.
- [ ] When clearing between phases A and B, verify A before clearing so bugs in A are never masked.
- [ ] The verified/reset mock is the exact bean injected into the SUT, not a separate local mock.
- [ ] `@ApplicationModuleTest` mocks only cross-module public collaborators; repositories and publishers stay real when DB/event evidence is needed.
- [ ] Event and row assertions filter by business ID; never confuse mock resets with cleanup.
- [ ] With async listeners, await **outcome A** before clearing/resetting or finishing the test.
- [ ] Never use fixed `Thread.sleep` to mask races; use `Scenario`/Awaitility with conditions.
- [ ] Context caching and parallel test policies prevent methods/classes from resetting the same mock concurrently.
- [ ] Never use `@DirtiesContext` as a default shortcut merely to wipe mock history.
- [ ] If a spy triggers real side effects, isolate data/caches via separate mechanisms.
- [ ] Run `ApplicationModules.verify()` and quality gates for transactions/events whenever correctness depends on them.

**Conclusion:** To reset mocks cleanly between scenarios, **choose the right boundary**. Separate JUnit methods using `@MockitoBean` are already reset automatically by Spring Test under `MockReset.AFTER`; manual `Mockito.reset` is unnecessary. Two phases inside a single method should use `clearInvocations` only after the prior phase is fully verified, because it keeps stubbings intact; `reset` wipes stubbings too and easily triggers unintended branches. In Spring Modulith, mock lifecycles must sit alongside transactions, `PublishedEvents`, async listeners, the registry, and database state: **no Mockito reset API substitutes for real state verification and isolation**.

### References

- [Spring Framework — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): bean overrides, reset modes, and Spring Test integration.
- [Spring Framework — TestContext Framework, context caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): reusing `ApplicationContext` and isolation requirements.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional/async module listeners and publication lifecycle.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): named interfaces and `ApplicationModules.verify()`.
- [Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/Mockito.html): `reset`, `clearInvocations`, stubbing, and verification.
- [JUnit 5 — Test Instance Lifecycle](https://junit.org/junit5/docs/current/user-guide/#writing-tests-test-instance-lifecycle): `PER_METHOD` and `PER_CLASS`.

> Compatibility note: examples assume Spring Framework 6.2+, Spring Modulith test support, Spring Boot/JPA, Mockito, and JUnit 5 with appropriate schema/transaction configuration; older versions may use Boot's `@MockBean` and `MockReset` in a different package. Snippets within a class require matching imports and fixtures. This is STEP_4 knowledge authoring; **Gradle execution and specialist Content QA have not yet been run**.
