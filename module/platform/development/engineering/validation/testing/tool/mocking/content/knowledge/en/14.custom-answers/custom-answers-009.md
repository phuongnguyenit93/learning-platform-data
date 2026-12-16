# When to Replace a Complex `Answer` with a Fake

> **Custom Answers — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Mockito allows using `thenAnswer(...)` and `doAnswer(...)` so a mock returns data or performs dynamic responses based on the call's arguments. This is very helpful for Java unit tests, yet when a callback begins containing a state-holding `Map`, multiple conditional branches, update rules, and coordination logic across multiple methods, stubbing can turn into **a miniature fake system** living right inside the test. This lesson helps you decide **when to keep a simple `Answer`, when to move to a fake with an explicit implementation**, and how to combine fakes with mocks, matchers, `verify`, and `ArgumentCaptor` to test just enough behavior without making tests brittle during refactoring.

## 1. Distinguishing Concepts Before Choosing a Tool

In testing, we replace a dependency of the **SUT (System Under Test)** with a *test double* so there is no need to connect to a real system. Common concepts:

| Concept | Role | Example |
| --- | --- | --- |
| **Stub** | Provides predetermined responses to control the SUT's execution path. | `when(prices.priceOf("BOOK")).thenReturn(...)`. |
| **Mock** | Allows verifying interactions at a necessary boundary. | `verify(events).reserved(...)`. |
| **Fake** | A simple yet working implementation of an interface, typically storing state in memory. | `InMemoryInventoryStore` using a `Map`. |
| **Spy** | Wraps a real object, able to run real methods by default while tracking calls. | `spy(new ArrayList<>())`. |
| **Answer** | A **way to define the response for a Mockito stubbing**, not a standalone type of test double by itself. | `thenAnswer(inv -> ...)`. |

An object created with `Mockito.mock(...)` can act both as a stub when returning data and as a mock in the sense of verifying interactions. If you use multiple `Answer`s to simulate an entire in-memory repository, in terms of **testing role**, you are building *fake-like* behavior inside a Mockito mock. When that behavior grows large, converting it into an **explicit fake class** is usually easier to understand and maintain.

**There is no rule that "Answers are always bad, fakes are always good."** The right choice depends on the kind of behavior being simulated, the degree of state, the number of interacting methods, and the test's requirements.

## 2. What Problem Does `Answer` Solve?

Mockito selects a stubbing when the mock call and arguments match, then uses that stub's response. For fixed values, `thenReturn(...)` is enough:

```java
when(prices.priceOf("BOOK"))
        .thenReturn(new BigDecimal("125.00"));
```

When the response depends on **arguments of the call itself**, `thenAnswer` lets you read arguments at runtime:

```java
when(prices.priceOf(anyString()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);
            return sku.startsWith("PROMO-")
                    ? new BigDecimal("80.00")
                    : new BigDecimal("100.00");
        });
```

In the snippet above:

1. `anyString()` is an **argument matcher** selecting calls with a non-`null` `String` argument.
2. The `Answer` reads the SKU from `InvocationOnMock` when the mock is called.
3. The callback returns an appropriate `BigDecimal` for `priceOf(String)`.
4. The SUT receives the price and continues computing just as it would with a real dependency.

This is a **short, stateless, side-effect-free, and very predictable** `Answer`. There is no clear reason to create a separate fake class just to replace it.

### `thenAnswer` and `doAnswer`

| API | When to use | Example |
| --- | --- | --- |
| `when(mock.method(...)).thenReturn(value)` | Fixed response. | Unit price `125.00` for SKU `BOOK`. |
| `when(mock.method(...)).thenAnswer(inv -> ...)` | Response of a **value-returning** method must depend on the invocation. | Look up price by SKU prefix. |
| `doAnswer(inv -> ...).when(mock).voidMethod(...)` | Simulate response of a `void` method. | Invoke a callback or update test data. |
| `doThrow(...).when(mock).voidMethod(...)` | `void` method needs to simulate a fixed error. | Event-sending gateway fails. |
| `doReturn(value).when(spy).method(...)` | Want to avoid calling the real method on a spy while stubbing. | Isolate a legacy call with side effects. |

For `void` methods, a `doAnswer` callback typically does `return null` after performing the required response. An unstubbed `void` mock performs no real side effects by default; `doNothing` is not needed in every case.

## 3. Signs an `Answer` Is Turning into a Hidden Fake

For example, we are testing a stock-reservation service. The dependency has two methods:

```java
interface InventoryStore {
    OptionalInt available(String sku);
    void setAvailable(String sku, int remaining);
}
```

One way to build the test with a mock is:

```java
InventoryStore store = mock(InventoryStore.class);
Map<String, Integer> stock = new HashMap<>(Map.of("BOOK", 5));

when(store.available(anyString()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);
            Integer remaining = stock.get(sku);
            return remaining == null
                    ? OptionalInt.empty()
                    : OptionalInt.of(remaining);
        });

doAnswer(invocation -> {
    String sku = invocation.getArgument(0, String.class);
    int remaining = invocation.getArgument(1, Integer.class);
    stock.put(sku, remaining);
    return null;
}).when(store).setAvailable(anyString(), anyInt());
```

This snippet requires `java.util.Map`, `java.util.HashMap`, `java.util.OptionalInt`, and appropriate Mockito static imports (`mock`, `when`, `doAnswer`, `anyString`, `anyInt`). It **can be technically valid**, yet the test now has to understand:

- A `Map` storing state outside the mock.
- A `thenAnswer` querying state.
- A `doAnswer` writing state.
- The relationship between the two stubbings to simulate a data store.
- What happens if the SUT calls an unstubbed method or passes arguments outside the matchers.

When adding `delete`, `findAll`, rollback, error injection, and default data, the number of callbacks and conditions can grow rapidly. **The Arrange section is no longer a few lines of setup; it has become an implementation of `InventoryStore`.**

### Five Signs to Consider Extracting a Fake

1. **Responses depend on multi-call history**: a later read must see data from an earlier write, not just the current arguments.
2. **Multiple methods share state**: `save`, `find`, and `delete` must view the same `Map` or list.
3. **Multiple tests duplicate the same set of `Answer`s** and all must be edited when test data structure changes.
4. **Setup is harder to read than SUT behavior**: readers spend more time understanding callbacks than what the test proves.
5. **Need to observe final state**: checking `available("BOOK") == 3` is more meaningful than verifying every `setAvailable(...)` call.

These are **design signals**, not a line-count rule. A very simple 15-line `Answer` might be fine; a 5-line `Answer` silently sharing global state can still be dangerous.

## 4. Alternative: A Narrow-Responsibility Fake

Instead of simulating a repository with multiple stubbings, create a small class implementing the exact interface:

```java
final class InMemoryInventoryStore implements InventoryStore {
    private final Map<String, Integer> balances;

    InMemoryInventoryStore(Map<String, Integer> initialStock) {
        this.balances = new HashMap<>(initialStock);
    }

    @Override
    public OptionalInt available(String sku) {
        Integer remaining = balances.get(sku);
        return remaining == null
                ? OptionalInt.empty()
                : OptionalInt.of(remaining);
    }

    @Override
    public void setAvailable(String sku, int remaining) {
        balances.put(sku, remaining);
    }
}
```

The point of this fake is **not to reproduce everything a real database does**. It only simulates **the minimal contract of the storage port**: reading available quantity and writing the new quantity into test memory.

Advantages:

- The `Map` logic sits in **one place**, separated from the Arrange–Act–Assert flow of tests.
- When the SUT updates stock, the test can read back the fake's state via the interface API.
- No need for `when(...)` for every SKU combination; data is seeded via an input `Map`.
- One fake class can serve many tests, though **each test should instantiate its own copy** so state does not leak.
- When a valid storage operation is added, the fake class provides one clear place to update instead of stacking more stubbings into many tests.

**Limits:** if the fake has to reproduce locking, transaction isolation, constraints, or complex SQL query semantics, a `HashMap` does not guarantee parity with a real database. Fakes are tools for unit tests; critical database properties should be additionally confirmed with integration tests or contract tests.

## 5. Complete JUnit 5 Example: Real SUT + Storage Fake + Event Mock

The following Java 17+ example uses:

- `ReservationService`: **real SUT**, responsible for validation, computing remaining quantity, and emitting an event after saving.
- `InventoryStore`: in-memory fake, responsible only for storing and reading quantities.
- `ReservationEvents`: Mockito mock, to verify whether the event-sending effect occurred properly.

In particular, the fake **does not decide** "whether stock may be reserved," because that is the business logic of `ReservationService`. Avoid placing the same insufficient-stock check in both the fake and the SUT.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.HashMap;
import java.util.Map;
import java.util.OptionalInt;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {

    interface InventoryStore {
        OptionalInt available(String sku);
        void setAvailable(String sku, int remaining);
    }

    interface ReservationEvents {
        void reserved(String orderId, String sku, int quantity);
    }

    record ReservationReceipt(
            String orderId, String sku, int remaining) { }

    static final class ReservationService {
        private final InventoryStore inventory;
        private final ReservationEvents events;

        ReservationService(InventoryStore inventory,
                           ReservationEvents events) {
            this.inventory = inventory;
            this.events = events;
        }

        ReservationReceipt reserve(
                String orderId, String sku, int quantity) {
            if (orderId == null || orderId.isBlank()
                    || quantity <= 0) {
                throw new IllegalArgumentException("invalid reservation");
            }

            OptionalInt current = inventory.available(sku);
            if (current.isEmpty()) {
                throw new IllegalArgumentException("unknown SKU");
            }
            if (current.getAsInt() < quantity) {
                throw new IllegalStateException("insufficient stock");
            }

            int remaining = current.getAsInt() - quantity;
            inventory.setAvailable(sku, remaining);
            events.reserved(orderId, sku, quantity);

            return new ReservationReceipt(orderId, sku, remaining);
        }
    }

    static final class InMemoryInventoryStore implements InventoryStore {
        private final Map<String, Integer> stock;

        InMemoryInventoryStore(Map<String, Integer> initialStock) {
            // Copy input: tests cannot mutate the fake from the original map.
            stock = new HashMap<>(initialStock);
        }

        @Override
        public OptionalInt available(String sku) {
            Integer quantity = stock.get(sku);
            return quantity == null
                    ? OptionalInt.empty()
                    : OptionalInt.of(quantity);
        }

        @Override
        public void setAvailable(String sku, int remaining) {
            stock.put(sku, remaining);
        }
    }

    @Mock ReservationEvents events;

    private InMemoryInventoryStore inventory;
    private ReservationService sut;

    @BeforeEach
    void setUp() {
        // Each test starts with a fake holding its own state.
        inventory = new InMemoryInventoryStore(
                Map.of("BOOK", 5, "PEN", 3));
        sut = new ReservationService(inventory, events);
    }

    @Test
    void reservesTwoBooksSuccessfully() {
        // Act.
        ReservationReceipt receipt =
                sut.reserve("ORD-71", "BOOK", 2);

        // Assert output and business state first.
        assertEquals("ORD-71", receipt.orderId());
        assertEquals("BOOK", receipt.sku());
        assertEquals(3, receipt.remaining());
        assertEquals(3, inventory.available("BOOK").orElseThrow());

        // Verify a single effect across the event port.
        verify(events).reserved("ORD-71", "BOOK", 2);
    }

    @Test
    void insufficientStockDoesNotDecrementOrEmitEvent() {
        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.reserve("ORD-72", "BOOK", 9)
        );

        assertEquals("insufficient stock", error.getMessage());
        assertEquals(5, inventory.available("BOOK").orElseThrow());
        verifyNoInteractions(events);
    }

    @Test
    void unknownSkuDoesNotCreateNewRecord() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.reserve("ORD-73", "MISSING", 1)
        );

        assertEquals("unknown SKU", error.getMessage());
        assertEquals(false, inventory.available("MISSING").isPresent());
        verifyNoInteractions(events);
    }

    @Test
    void twoReservationsReadUpdatedState() {
        ReservationReceipt first =
                sut.reserve("ORD-74", "BOOK", 2);
        ReservationReceipt second =
                sut.reserve("ORD-75", "BOOK", 2);

        assertEquals(3, first.remaining());
        assertEquals(1, second.remaining());
        assertEquals(1, inventory.available("BOOK").orElseThrow());

        // Event count matters when SUT processes two orders.
        verify(events, times(1)).reserved("ORD-74", "BOOK", 2);
        verify(events, times(1)).reserved("ORD-75", "BOOK", 2);
    }
}
```

In this test, `@Mock` and `MockitoExtension` manage the `events` mock per test run, while the `inventory` fake is freshly created in `@BeforeEach`. No `when(...).thenAnswer(...)` or `doAnswer(...)` is needed to make the repository work; read/write logic belongs to the fake, and reservation logic belongs to the SUT.

### Why Still Use a Mockito Mock for `ReservationEvents`?

Because checking events is an **interaction across a boundary with external effects**: a successful reservation emits an event; an invalid reservation does not. With a `void` interface, an unstubbed mock performs no side effects by default yet still records invocations for `verify` or `verifyNoInteractions`.

If you also replaced `ReservationEvents` with a fake holding an event list, the test could assert that list too. However, when you only need to check a simple call with specific arguments, a mock + `verify` is usually shorter. **Choose a combination of test doubles according to each dependency's responsibility**, rather than forcing every dependency into one technique.

## 6. Before and After Extracting a Fake: How Do Tests Change?

With stateful `Answer`s, Arrange can go through many steps:

```text
Create mock InventoryStore
  → Create external Map
  → Stub available() with thenAnswer reading Map
  → Stub setAvailable() with doAnswer writing Map
  → Instantiate SUT
  → Run SUT
  → Assert Map / verify event
```

With a fake:

```text
Create InMemoryInventoryStore(Map.of(...))
  → Instantiate SUT
  → Run SUT
  → Assert output + fake state
  → Verify important events
```

```mermaid
flowchart TD
    A{What does the dependency need to simulate?}
    A -->|A fixed response| B[thenReturn]
    A -->|Short argument-based response| C[thenAnswer]
    A -->|Short callback / void error| D[doAnswer or doThrow]
    A -->|Read/write state across multiple methods| E[Explicit fake]
    E --> F[Test asserts fake state]
    B --> G[Test calls real SUT]
    C --> G
    D --> G
    F --> G
    G --> H[Verify only necessary business effects]
```

The key change is not just fewer lines of setup. **The mental model becomes clearer**: the fake represents a stateful store, while the test describes expected business behavior.

## 7. When Should You **Keep** an `Answer`?

Turning every `Answer` into a fake is a form of over-abstraction. The following situations are usually reasonable to keep as callbacks:

### 7.1. Simple Response as a Function of Arguments

```java
when(calculator.square(anyInt()))
        .thenAnswer(invocation -> {
            int n = invocation.getArgument(0, Integer.class);
            return n * n;
        });
```

If the callback is short, pure, and matches the dependency's contract, creating a `FakeSquareCalculator` just to return one value can make the test longer. However, if **the SUT is testing that exact squaring calculation**, do not use a callback copying that algorithm as the expected result: the test could miss shared bugs. Here, `Answer` stands for a **dependency's** method, not the logic under test.

### 7.2. Concise Synchronous Callback Simulation

Suppose an API tries sending a command and invokes a callback upon receiving an ACK:

```java
interface AckClient {
    void send(String id, java.util.function.Consumer<String> callback);
}

AckClient client = mock(AckClient.class);

doAnswer(invocation -> {
    java.util.function.Consumer<String> callback =
            invocation.getArgument(1);
    callback.accept("ACK");
    return null;
}).when(client).send(eq("ORD-71"), any());
```

The example requires static imports `Mockito.mock`, `Mockito.doAnswer`, `ArgumentMatchers.eq`, and `ArgumentMatchers.any`. The callback only simulates **a synchronous ACK response** and maintains no complex state, so `doAnswer` is a great fit.

This is not an exact simulation of a real async system; if production invokes the callback from another thread, tests also need to check the async protocol and completion timing. Avoid `Thread.sleep(...)` to guess results.

### 7.3. Simulating a Conditional Error

```java
doAnswer(invocation -> {
    String recipient = invocation.getArgument(0, String.class);
    if (recipient.endsWith("@blocked.example")) {
        throw new IllegalStateException("recipient blocked");
    }
    return null;
}).when(notifications).send(anyString());
```

If a test needs a small argument-based failure mode, `doAnswer` avoids building an entire fake email service. If the error is fixed for one specific case, `doThrow(...)` is even simpler.

### 7.4. Describing a Short Sequence of Responses, Not a Storage System

```java
when(statusClient.poll("job-1"))
        .thenReturn("PENDING", "RUNNING", "DONE");
```

When call-count variation is a retry/polling requirement, consecutive stubbing does not even **need an `Answer`**. If a state machine becomes truly complex and reused in many places, a fake may make more sense.

### 7.5. Single-Use Dynamic Response Not Repeated Across Tests

If a short `Answer` serves only one test and its intent is clear, extracting a separate class can create another place to read. Do not refactor solely based on the number of callbacks appearing in a test file.

## 8. Is a Stateful `Answer` Always Wrong?

No. Small state tied to **a single interaction** can still be a reasonable choice. For example, recording snapshot data when a mock receives a mutable request:

```java
List<String> capturedOrderIds = new ArrayList<>();

doAnswer(invocation -> {
    MutableRequest request =
            invocation.getArgument(0, MutableRequest.class);
    capturedOrderIds.add(request.orderId());
    return null;
}).when(gateway).send(any(MutableRequest.class));
```

The list is initialized **locally inside the test**; `MutableRequest` and `gateway` are illustrative application dependency types. If the SUT can mutate the request after sending, `ArgumentCaptor` only keeps a reference to the object rather than creating an immutable snapshot; `doAnswer` can immediately extract the needed field at invocation time. That is an intentional use case for `Answer`.

However, if the callback must support `send`, `cancel`, and `query`, maintain multiple lists, and check transitions, it is time to consider a dedicated stateful fake.

**Key boundary:** `Answer` state used to observe **one small effect** differs from state meant to simulate **the entire behavior of a dependency**.

## 9. Do Not Move Business Logic into the Fake

An opposite mistake happens when extracting a complex `Answer` into a fake and dumping business rules into the fake:

```java
// Anti-pattern: storage fake decides for itself whether stock can be reserved.
@Override
public void setAvailable(String sku, int remaining) {
    if (remaining < 0) {
        throw new IllegalStateException("insufficient stock");
    }
    stock.put(sku, remaining);
}
```

If the requirement under test is "**`ReservationService` must prevent reserving more than available stock**," having the fake throw an error on negative quantities can accidentally hide a missing validation in the SUT.

In the example in Section 5, the fake's `setAvailable` simply writes to the `Map`. **The SUT** checks `current.getAsInt() < quantity` before writing. The test `insufficientStockDoesNotDecrementOrEmitEvent` catches wrong behavior by asserting the quantity remains unchanged and verifying no event was emitted.

When designing a fake, distinguish:

- **Infrastructure contract the fake must simulate:** read, write, look up by key; handle missing keys per interface convention.
- **Business rules belonging to the SUT:** minimum order quantity, total calculation, payment conditions, state transitions.
- **Complex semantics of real infrastructure:** transaction isolation, concurrency, database constraints, network timeouts; these should be additionally verified at the appropriate integration/contract layer.

The more a fake tries to replicate the entire real system, the more easily it becomes a second system that needs maintenance while still failing to guarantee real-world behavior.

## 10. Combining Fake and Mock: Assert State First, Verify Effects After

One way to write refactoring-resistant tests is to **rely on observable outputs and state**. For example, after a successful reservation:

```java
ReservationReceipt receipt =
        sut.reserve("ORD-71", "BOOK", 2);

assertEquals(3, receipt.remaining());
assertEquals(3, inventory.available("BOOK").orElseThrow());

verify(events).reserved("ORD-71", "BOOK", 2);
```

We do not need to add:

```java
// Usually unnecessary if changing storage details remains valid:
verify(inventoryMock).available("BOOK");
verify(inventoryMock).setAvailable("BOOK", 3);
verifyNoMoreInteractions(inventoryMock);
```

Those lines are an example of **an alternative design using a Mockito mock** for the repository, not code applicable directly to the `inventory` fake in the main example. They lock down access counts and methods, easily breaking when the SUT legitimately changes caching, batching, or storage mechanics.

Note there are exceptions: if **the number of calls to a billed system** or **not writing on invalid input** is a real requirement, verifying those effects still has value. The choice is not mechanically "mock vs. fake," but **what the contract needs to protect**.

### When You Need to Inspect Requests Sent to a Payment Gateway

If a port accepts a DTO and the test needs to check multiple fields:

```java
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(payment).charge(captor.capture());

PaymentRequest sent = captor.getValue();
assertEquals("ORD-71", sent.orderId());
assertEquals(new BigDecimal("250.00"), sent.amount());
```

This is a variant interface `PaymentPort.charge(PaymentRequest)`, distinct from `ReservationEvents` in Section 5. `ArgumentCaptor` is used to **capture arguments at the verification step**, not as a replacement for a storage fake. For a short condition, `argThat(...)` can be more concise.

## 11. Error Injection: When Is a Mock More Useful Than a Fake?

The in-memory fake in Section 5 only simulates **normal storage**. If you want to test how the system handles an I/O error occurring while updating stock, you can use a Mockito mock with an error-throwing stub:

```java
InventoryStore store = mock(InventoryStore.class);
ReservationEvents events = mock(ReservationEvents.class);
ReservationService sut = new ReservationService(store, events);

when(store.available("BOOK")).thenReturn(OptionalInt.of(5));

doThrow(new IllegalStateException("storage unavailable"))
        .when(store).setAvailable("BOOK", 3);

IllegalStateException error = assertThrows(
        IllegalStateException.class,
        () -> sut.reserve("ORD-76", "BOOK", 2)
);

assertEquals("storage unavailable", error.getMessage());
verifyNoInteractions(events);
```

This example illustrates **an independent test** creating a new SUT and dedicated mocks, requiring imports `Mockito.mock`, `Mockito.when`, `Mockito.doThrow`, `Mockito.verifyNoInteractions`, and JUnit assertions. It shows **you should not force a fake to support every kind of infrastructure failure** just to avoid mocks.

A pragmatic rule:

- **Fakes** test flows where simple read/write state matters.
- **Mockito mocks + `thenReturn`/`doThrow`** test specific error cases.
- **Short `Answer`s** test dynamic responses or callbacks hard to express as constants.
- **Integration tests** verify real implementations comply with infrastructure protocols.

These techniques **complement** one another. A good test suite does not need to "pick one and discard all other techniques."

## 12. Costs and Limits of Fakes

Switching to a fake helps reduce clutter across many tests, yet it also has costs:

| Aspect | Short `Answer` in test | Explicit fake |
| --- | --- | --- |
| Setup cost | Very low if just one callback. | Requires a class/implementation and seed data. |
| Visibility of a test's conditions | Clear when logic is tiny. | Must open fake definition if behavior is non-obvious. |
| Coordinating multiple stateful methods | Quickly tangles with multiple `thenAnswer`/`doAnswer`. | Usually easier to follow via real fields and methods. |
| Reuse across tests | Can duplicate setup or create complex helpers. | Easy to create a fresh instance with isolated state. |
| Inspecting final state | Often requires holding state outside the mock. | Can assert via the fake's API. |
| Fidelity to real implementation | Describes only stubbed responses. | Still a simulation; does not guarantee transactions/SQL/concurrency. |
| Risk of drifting from production | Callbacks can copy logic or miss cases. | Fakes can also diverge from real infrastructure if overbuilt. |
| Thread safety | Not guaranteed automatically. | Sample `HashMap` fake is also **not** thread-safe. |

**Each test must own its own mutable instance.** Do not make a fake a singleton or `static` shared across the entire suite. Global state and parallel test runs easily cause order-dependent failures. For asynchronous code, use clear synchronization rules before asserting state; do not guess with `Thread.sleep(...)`.

### Does a Fake Need to Be "As Complete as Production"?

No. A fake needs enough of the contract for the tests that use it. However, if **omitting a core behavior** of the interface lets tests pass even though production cannot work that way, it is time to add contract/integration tests, fix the fake, or change how the dependency is split.

For example: a fake repository ignores a unique-key constraint while business code relies on the database to block duplicate IDs. Unit tests on the fake can mislead the author. When a unique constraint is an important condition, verify it at a layer with a real database or a concrete contract test—do not claim a `HashMap` fake proves it.

## 13. A Small Refactoring Path from `Answer` to Fake

If existing tests use multiple `Answer`s on the same mock repository, you can migrate step by step:

1. **Find shared state:** identify `Map`, `List`, counter, or flag variables being read and written by callbacks.
2. **Identify the interface contract:** only the methods the SUT actually depends on, such as `available` and `setAvailable`.
3. **Move minimal state and read/write operations into a fake class**, without moving SUT validation or algorithms into the fake.
4. **Instantiate a fresh fake in each test**, seeding data via constructor or an explicit setup method.
5. **Keep the real SUT** and inject the fake in place of the repository mock; other effect ports can remain Mockito mocks.
6. **Convert internal verifications into state assertions** when the contract is read/write outcomes, while keeping verifications for critical side effects.
7. **Rerun success, invalid-input, and multi-step scenarios** to ensure the fake meets test needs; Content QA / real test execution workflows are handled at the appropriate verification stage.

In particular, **do not replace every `Answer` in bulk** at once if only a few callbacks are actually causing clutter. Moving the shared stateful parts first immediately shows the benefit of separating responsibilities.

## 14. Common Anti-Patterns

### 14.1. Callback Performing the SUT's Own Business Logic

```java
// Do not let the mock repository compute the order's remaining quantity
// on behalf of ReservationService and then assert that exact value.
```

If a test double contains the logic that needs testing, the test can pass even if the SUT does the wrong thing. A storage fake should be simple, not a clone of the SUT.

### 14.2. One Shared Fake for All Tests

```java
// Do not do this:
static final InMemoryInventoryStore SHARED =
        new InMemoryInventoryStore(Map.of("BOOK", 5));
```

Tests mutating shared state can cause hard-to-reproduce failures. Choose a new instance in `@BeforeEach` or locally per `@Test`.

### 14.3. Turning a Two-Line Callback into an Entire Abstraction Hierarchy

```java
when(prices.priceOf("BOOK"))
        .thenReturn(new BigDecimal("125.00"));
```

This is a clear stub. Creating a `FakePriceCatalogFactory` and multiple helper classes just to return a fixed price usually brings no benefit.

### 14.4. `Answer` Performing Real I/O or Sleeping to Wait

```java
// Avoid generating responses by hitting real networks or databases,
// calling Thread.sleep(...), or depending on the system clock inside an Answer.
```

Unit tests must be fast and deterministic. When real infrastructure needs testing, move it to integration tests. When time is needed, inject a `Clock`; when asynchrony is needed, use controllable executors/test schedulers.

### 14.5. Broad Matchers Losing Information

```java
verify(events).reserved(anyString(), anyString(), anyInt());
```

That line only proves an event was emitted with three type-compatible arguments—not the right order, SKU, and quantity. For business side effects, prefer `verify(events).reserved("ORD-71", "BOOK", 2)` or `eq(...)`/`ArgumentCaptor` when needed.

### 14.6. A Fake That Is Too "Real" Without Contract Verification

If a fake adds caching, retries, transactions, locking, and complex exception handling, it becomes separate code that needs its own tests and synchronization with production. Keep fakes small or use an integration environment when real semantics must be verified.

## 15. Checklist for Choosing `Answer` vs. Fake

Before editing tests, ask yourself:

- **Does the response depend only on the arguments of a single invocation?** If yes and the logic is short, `thenAnswer` is usually enough.
- **Do multiple methods share state?** If yes, an explicit fake may be simpler.
- **Does the test need to inspect the final result of a data store?** A fake lets you assert state instead of verifying every read/write command.
- **Is a set of stubbings repeated across many tests?** If yes, a fake can reduce duplication while keeping tests independent.
- **Is the callback copying SUT logic?** Fix the dependency boundary; put only minimal infrastructure behavior into the fake.
- **Only need to simulate an error, callback, or short response sequence?** Use `doThrow`/`doAnswer`/consecutive stubbing first.
- **Checking SQL, transaction, or concurrency semantics?** A fake alone is insufficient; integration/contract tests are needed.
- **If the SUT is refactored while keeping outputs and effects right, should this test still pass?** If yes, avoid verifying every internal call and favor output/state assertions.

## 16. Self-Check Questions

**1. A mocked `PriceCatalog` uses `thenAnswer` to return `80.00` for SKUs starting with `PROMO-`, holding no state. Must it be converted to a fake?**  
No. A short, pure, understandable `Answer` can be appropriate; adding a fake class just to replace a tiny callback can create unnecessary abstraction.

**2. A test creates a `Map`, stubs `find` with `thenAnswer` reading the Map and `save` with `doAnswer` writing the Map. When many tests use this setup, what should be considered?**  
Extract an explicit stateful fake repository. Tests simply seed data, call the real SUT, and assert fake state.

**3. Should a fake check `quantity <= available` itself if that exact rule is being tested in `ReservationService`?**  
No—do not let the fake "solve on behalf of" the business logic under test. The fake should only store and read according to the minimal infrastructure contract.

**4. A unit test needs a `void` port to throw an error when receiving a specific request. Is a separate fake needed?**  
Not necessarily. `doThrow` for a fixed error or `doAnswer` for a conditional error is usually clear enough.

**5. Once a fake stores inventory, is `verify(store).setAvailable(...)` needed to prove success?**  
Not by default. Asserting the inventory value after the SUT call is usually more appropriate; verify save counts or sequences only when they are real requirements.

**6. Can `ArgumentCaptor` replace a fake to simulate multi-step read/write state?**  
No. A captor captures arguments passed during verification; it does not implement read/write methods or maintain repository logic.

**7. Does a `HashMap` fake prove atomicity when multiple threads reserve stock simultaneously?**  
No. `HashMap` does not guarantee thread safety or transaction semantics; appropriate-layer tests and explicit concurrency designs are needed.

**8. To inspect a mutable request at the exact moment of sending, does a captor snapshot contents automatically?**  
No. A captor holds references; a small `doAnswer` copying key fields at invocation time or using immutable DTOs can be more appropriate.

**9. What matters most when choosing between `Answer` and a fake?**  
**Simulation responsibility:** simple per-call responses call for an Answer; a dependency that must maintain consistent state across multiple operations calls for a fake. In both cases, the SUT must remain real code and tests must assert business behavior.

**Conclusion:** Use `Answer` for **short, dynamic per-invocation responses**, especially callbacks and certain failure modes. When `Answer`s begin cooperating to implement **a stateful store or multi-method protocol**, a **small, explicit fake created fresh per test** usually makes code easier to read and more resilient. Combine fakes to assert state, mocks to verify boundary effects, and matchers/captors to verify exact data; never let test doubles replace the logic that actually needs testing.