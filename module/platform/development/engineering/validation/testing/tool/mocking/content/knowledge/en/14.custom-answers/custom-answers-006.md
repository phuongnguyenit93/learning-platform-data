# Simulating State Changes and Controlled Side Effects

## 1. Why Are Custom Answers Needed When Writing Unit Tests?

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we use test doubles and Mockito to isolate dependencies of the Java class under test. For a dependency that only needs to return a fixed response, `thenReturn(...)` is enough:

~~~java
when(inventory.available("SKU-BOOK")).thenReturn(5);
~~~

However, a dependency sometimes has **state that changes across calls**. For example, a warehouse has 5 books: reserving 2 leaves 3 available; reserving 2 more leaves 1; if a subsequent event-publishing step fails, the service may need to request releasing the reserved stock.

If the test only stubs `available(...)` to always return 5 and `reserve(...)` to always return `true`, the test cannot observe state transitions between calls. We can use Mockito's **custom Answers** to simulate a small, deterministic amount of state residing entirely in test memory.

- **`thenAnswer(invocation -> ...)`**: when a mock method returns a value, computes the response at **call time**; the callback can read arguments and update simulated data.
- **`doAnswer(invocation -> ...)`**: configures behavior when the mock is called, especially useful for `void` methods, such as appending a message to a test list or incrementing a counter.
- **`thenReturn(...)` / `doNothing()`**: usually more suitable when the test does not need custom logic.
- **Stateful fake**: more suitable than a long Answer when a dependency has multiple methods coordinating over shared state.

The goal of this lesson in the **Custom Answers** chapter is **simulating state changes and controlled side effects**, not reimplementing a database, broker, or business algorithm inside a mock.

After this lesson, you will be able to:

1. Use `InvocationOnMock` to retrieve actual call parameters.
2. Create simulated state using a `Map` and observe it after calling the real service.
3. Use `thenAnswer` for state-dependent responses and `doAnswer` for `void` side effects.
4. Test success, out-of-stock, event-publishing failure, and rollback/release call branches.
5. Distinguish input-dependent responses from response sequences based on **call count**.
6. Avoid sharing state across tests, avoid leaking mutable data, and minimize tests that break during refactoring.
7. Recognize the boundary between **unit tests with mocks/fakes** and **integration tests of the real system**.

> The examples use **Java 17+**, **JUnit Jupiter**, and **Mockito**. This is a simplified inventory model designed to teach testing techniques. It is not a production implementation of a stock-reservation system, transactions, concurrent locking, or a message broker.

## 2. Understanding "State" and "Side Effects" of a Test Double

An Answer callback can perform two distinct things.

**Simulated state transition:** reserving stock reduces the quantity in a `Map<String, Integer>` owned by the test.

~~~java
Map<String, Integer> availableBySku =
    new HashMap<>(Map.of("SKU-BOOK", 5));

// Inside the mock callback:
availableBySku.put("SKU-BOOK", 3);
~~~

**Controlled side effect:** calling `publish(...)` on a mock adds a message to a list owned by the test:

~~~java
List<Reservation> outgoing = new ArrayList<>();

// Inside the mock callback:
outgoing.add(reservation);
~~~

This is **not** a real inventory change or a real broker send. All data lives only in test memory, according to the fixture we set up.

| What to simulate | State/recording in test | Proves real integration? |
| --- | --- | --- |
| Stock after reservation | `Map<SKU, Integer>` changes | No |
| Event publishing command | `List<Reservation>` holds payload | No |
| Effect of releasing stock | Increases quantity back in map | No |
| Dependency port throws error | `thenThrow` or `doThrow` | No |
| Service called the right port | `verify(...)` | Only proves invocation to mock |
| Database committed or broker received event | Requires integration/contract test | Mockito alone is insufficient |

**Core principle:** simulate *just enough* to test the business branches of the real object. The more complex a test double becomes, the higher the risk it contains bugs of its own and hides production bugs.

## 3. When Does an Answer Execute?

With Mockito, the snippet below only **registers** the callback:

~~~java
when(inventory.available(anyString()))
    .thenAnswer(invocation -> {
        String sku = invocation.getArgument(0, String.class);
        return availableBySku.getOrDefault(sku, 0);
    });
~~~

The callback does not run merely because we wrote `when(...)`. It runs when code actually calls a method **matching the mock's stubbing**, such as `inventory.available("SKU-BOOK")`.

`InvocationOnMock` provides information about the call. In the main examples, we use:

- `invocation.getArgument(0, String.class)`: retrieves the parameter at position 0 — the first parameter.
- `invocation.getArgument(1, Integer.class)`: retrieves the second parameter if the signature is `int` (boxed to `Integer`).
- `invocation.getArguments()`: retrieves the array of arguments for more general needs.

For `void` methods:

~~~java
doAnswer(invocation -> {
    Reservation reservation =
        invocation.getArgument(0, Reservation.class);
    outgoing.add(reservation);
    return null; // Callback for a void method.
}).when(publisher).publish(any(Reservation.class));
~~~

When the mock receives `publish(reservation)`, the callback appends to `outgoing` and returns `null`. Returning `null` here is the return value of the **Answer callback**, not a value returned by `void publish(...)` to the caller.

### Comparing Configuration Styles

| Configuration style | When to use | Response/behavior |
| --- | --- | --- |
| `thenReturn(5)` | Fixed value | Matching calls all receive 5 |
| `thenReturn(5, 3, 1)` | Same call varies by turn | Calls 1, 2, 3, and then uses last value |
| `thenAnswer(inv -> map.get(...))` | Response depends on input/current state | Reads map on each invocation |
| `doNothing().when(mock).voidCall(...)` | Explicitly state void does nothing in a special case | Usually redundant on plain mocks |
| `doAnswer(inv -> { ...; return null; })` | Want to record a simulated side effect for void | Runs callback on each matching invocation |
| `doThrow(exception).when(mock).voidCall(...)` | Void must throw a fixed error | Simpler than an Answer used solely to throw |

Do not confuse `thenReturn(5, 3, 1)` with an inventory system: that sequence counts **call turns**, without knowing which SKU was reserved, whether stock was released, or whether the code queries multiple times.

## 4. Running Example: Reserving Stock and Publishing an Event

Suppose an ordering system has a service:

1. Validate the reservation request.
2. Query the warehouse for available quantity.
3. If enough is available, call `reserve(sku, quantity)` to request the hold.
4. If the reservation succeeds, build a `Reservation` message and call `publisher.publish(reservation)`.
5. If the publisher throws `PublishFailureException`, ask the warehouse to `release(sku, quantity)` and rethrow the exception.

The two external ports are replaced with mocks, while **`ReservationService` must be the real object**.

### 4.1. Small Domain and Dependency Ports

~~~java
package example.reservation;

record ReservationRequest(
    String requestId,
    String sku,
    int quantity
) {}

record Reservation(
    String reservationId,
    String sku,
    int quantity
) {}

interface InventoryPort {
    int available(String sku);
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface ReservationPublisher {
    void publish(Reservation reservation);
}

final class InsufficientStockException extends RuntimeException {
    InsufficientStockException(String sku) {
        super("Insufficient stock: " + sku);
    }
}

final class ReservationConflictException extends RuntimeException {
    ReservationConflictException(String sku) {
        super("Reservation failed: " + sku);
    }
}

final class PublishFailureException extends RuntimeException {
    PublishFailureException(String message) {
        super(message);
    }
}
~~~

### 4.2. Real Code That Tests Must Run

~~~java
package example.reservation;

final class ReservationService {
    private final InventoryPort inventory;
    private final ReservationPublisher publisher;

    ReservationService(
        InventoryPort inventory,
        ReservationPublisher publisher
    ) {
        this.inventory = inventory;
        this.publisher = publisher;
    }

    Reservation reserveAndPublish(ReservationRequest request) {
        if (request == null
                || request.requestId() == null
                || request.requestId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid reservation request"
            );
        }

        int available = inventory.available(request.sku());
        if (available < request.quantity()) {
            throw new InsufficientStockException(request.sku());
        }

        boolean reserved = inventory.reserve(
            request.sku(), request.quantity()
        );
        if (!reserved) {
            throw new ReservationConflictException(request.sku());
        }

        Reservation reservation = new Reservation(
            "RSV-" + request.requestId(),
            request.sku(),
            request.quantity()
        );

        try {
            publisher.publish(reservation);
        } catch (PublishFailureException ex) {
            inventory.release(request.sku(), request.quantity());
            throw ex;
        }

        return reservation;
    }
}
~~~

Two intentional points in this code:

- `available(...)` and `reserve(...)` are two separate calls. In reality, inventory can change between reading and reserving, so `reserve(...)` can still return `false`. Do not treat the initial read as a real transaction or lock.
- In the publish-failure branch, the code calls `release(...)`. Unit tests only prove that **the rollback command** was called and fake state changed as configured; they do not prove that compensation across a distributed system always succeeds. Production systems require idempotency rules, durable storage, and proper retry/reconciliation.

### 4.3. Two-Branch Diagram

~~~mermaid
flowchart TD
    A["reserveAndPublish(request)"] --> V{"Is data valid?"}
    V -->|No| E["Throw IllegalArgumentException"]
    V -->|Yes| Q["inventory.available(sku)"]
    Q --> N{"Enough stock?"}
    N -->|No| NS["Throw InsufficientStockException"]
    N -->|Yes| R["inventory.reserve(sku, quantity)"]
    R --> OK{"Reserve succeeded?"}
    OK -->|No| C["Throw ReservationConflictException"]
    OK -->|Yes| P["publisher.publish(reservation)"]
    P -->|Success| S["Return Reservation"]
    P -->|PublishFailureException| U["inventory.release(sku, quantity)"]
    U --> X["Propagate publish exception"]
~~~

## 5. Preparing the Test Class and Isolated Fixtures

The tests use `MockitoExtension` to create mocks, JUnit Jupiter for assertions, and constructor injection to pass the right mocks into the service.

~~~java
package example.reservation;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {
    @Mock InventoryPort inventory;
    @Mock ReservationPublisher publisher;

    private ReservationService service;

    @BeforeEach
    void setUp() {
        service = new ReservationService(inventory, publisher);
    }

    // The @Test methods below belong in this class.
}
~~~

Choose **local state per test**, not a `static Map` that can accumulate data from one test to the next. With `MockitoExtension`, mocks and interaction histories are also freshly initialized per test.

When setup needs reuse, you can create a helper inside **the test class itself** to register Answers, but only abstract operations that make tests easier to read. Avoid hiding an entire suite of stubbing inside helpers whose initial state is unclear.

## 6. Practicing `thenAnswer`: Decrementing Stock on Reservation

Simulate a warehouse with 5 books using a `Map` created inside the test. The `available` callback reads current stock. The `reserve` callback reads SKU and quantity, rejects if the quantity is invalid or insufficient, and decrements the map on success.

~~~java
@Test
void reserveUpdatesStockAndPublishesEvent() {
    Map<String, Integer> onHand = new HashMap<>(
        Map.of("SKU-BOOK", 5)
    );
    List<Reservation> published = new ArrayList<>();

    // Read state changing at call time.
    when(inventory.available(anyString()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);
            return onHand.getOrDefault(sku, 0);
        });

    // Mutate fake state and return boolean result.
    when(inventory.reserve(anyString(), anyInt()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);
            int quantity = invocation.getArgument(1, Integer.class);

            int current = onHand.getOrDefault(sku, 0);
            if (quantity <= 0 || current < quantity) {
                return false;
            }

            onHand.put(sku, current - quantity);
            return true;
        });

    // Record simulated side effect when void method is called.
    doAnswer(invocation -> {
        Reservation event =
            invocation.getArgument(0, Reservation.class);
        published.add(event);
        return null;
    }).when(publisher).publish(any(Reservation.class));

    Reservation actual = service.reserveAndPublish(
        new ReservationRequest("ORD-42", "SKU-BOOK", 2)
    );

    Reservation expected = new Reservation(
        "RSV-ORD-42", "SKU-BOOK", 2
    );

    // Public result.
    assertEquals(expected, actual);

    // Fake state changed accurately: 5 - 2 = 3.
    assertEquals(3, onHand.get("SKU-BOOK").intValue());

    // Side effect recorded in test memory.
    assertEquals(List.of(expected), published);

    // Key interactions still need verification.
    verify(inventory).available("SKU-BOOK");
    verify(inventory).reserve("SKU-BOOK", 2);
    verify(publisher).publish(expected);
    verify(inventory, never()).release(anyString(), anyInt());
}
~~~

**How to read the test:**

- `onHand` is test-double state, not the real production warehouse.
- `thenAnswer` on `available` **re-reads the map on each call**. If the map changes, later calls see the new value.
- `thenAnswer` on `reserve` both updates the map and returns a `boolean` so the service takes the right branch.
- `doAnswer` on `publisher.publish` appends a `Reservation` to the `published` list; nothing is sent over the network.
- The `assertEquals` calls check three things: service output, simulated state, and message content.
- `verify` ensures ports were called with the right arguments. No need to verify getters or internal helpers.

Data in the test follows the **simulated contract**. Do not rewrite the entire real inventory allocation algorithm inside this callback if the real inventory algorithm is what needs testing; in that case, test the real inventory implementation with its own unit/integration tests.

### Why Not Just Use `thenReturn(true)` for `reserve`?

If the test only needs to verify that the service receives `true` and publishes an event, `thenReturn(true)` is **completely sufficient**. In this example, the additional goal is to verify **state transitions and controlled side effects**; thus the callback intentionally updates the map.

If you do not assert `onHand` and do not need later calls to see updated stock, a multi-line `thenAnswer` is unnecessary complexity.

## 7. Two Reservations: Simulating Shared State Across Multiple Invocations

When reserving consecutively on the same mock within **the same test**, callbacks can maintain a single source of state:

~~~java
@Test
void repeatedReservationsSeeUpdatedStock() {
    Map<String, Integer> onHand = new HashMap<>(
        Map.of("SKU-BOOK", 5)
    );
    List<Reservation> published = new ArrayList<>();

    when(inventory.available(eq("SKU-BOOK")))
        .thenAnswer(invocation ->
            onHand.getOrDefault("SKU-BOOK", 0)
        );

    when(inventory.reserve(eq("SKU-BOOK"), anyInt()))
        .thenAnswer(invocation -> {
            int quantity = invocation.getArgument(1, Integer.class);
            int current = onHand.get("SKU-BOOK");
            if (quantity <= 0 || quantity > current) {
                return false;
            }
            onHand.put("SKU-BOOK", current - quantity);
            return true;
        });

    doAnswer(invocation -> {
        published.add(
            invocation.getArgument(0, Reservation.class)
        );
        return null;
    }).when(publisher).publish(any(Reservation.class));

    Reservation first = service.reserveAndPublish(
        new ReservationRequest("ORD-1", "SKU-BOOK", 2)
    );
    Reservation second = service.reserveAndPublish(
        new ReservationRequest("ORD-2", "SKU-BOOK", 2)
    );

    // After two turns: 5 -> 3 -> 1.
    assertEquals(1, onHand.get("SKU-BOOK").intValue());
    assertEquals(List.of(first, second), published);

    // Trying to reserve 2 more hits the stock-check branch and rejects.
    assertThrows(
        InsufficientStockException.class,
        () -> service.reserveAndPublish(
            new ReservationRequest("ORD-3", "SKU-BOOK", 2)
        )
    );

    // The third call must not reserve or publish.
    verify(inventory, times(2)).reserve("SKU-BOOK", 2);
    verify(publisher, times(2)).publish(any(Reservation.class));
}
~~~

Here, a third call re-reads stock `1` and throws `InsufficientStockException` **before** calling `reserve`. This behaves quite differently from stubbing `thenReturn(5, 3, 1)` on `available`: the callback reads the actual map state without depending on whether the number of queries changes during refactoring.

**Note:** even though the test uses distinct request IDs, this simple model **does not implement idempotency**. If the same request ID is resent, `ReservationService` could reserve stock again. Do not treat this test as proof that the system prevents duplicate processing.

## 8. `doAnswer` with `void`: Recording External Side Effects Safely

For `void` methods, a test cannot write:

~~~java
// Does not compile: publish(...) returns no value.
when(publisher.publish(any(Reservation.class)))
    .thenReturn(...);
~~~

Use `doAnswer` to simulate an action where the caller receives no return value:

~~~java
List<Reservation> sent = new ArrayList<>();

doAnswer(invocation -> {
    Reservation message =
        invocation.getArgument(0, Reservation.class);
    sent.add(message);
    return null;
}).when(publisher).publish(any(Reservation.class));
~~~

When you need to inspect event contents, you can also **skip using an Answer** and use `ArgumentCaptor` after Act:

~~~java
ArgumentCaptor<Reservation> captor =
    ArgumentCaptor.forClass(Reservation.class);

verify(publisher).publish(captor.capture());

Reservation published = captor.getValue();
assertEquals("RSV-ORD-42", published.reservationId());
~~~

The two options differ:

| What you want | Simpler tool |
| --- | --- |
| Only inspect payload passed to publisher | `verify` + `ArgumentCaptor` or `eq(expected)` |
| Want a test list acting as a simulated outbox across multiple calls | `doAnswer` appending to a `List` |
| Only need publisher to do nothing | Do not stub `void` on a standard mock |
| Publisher must throw a fixed error | `doThrow(exception)` |
| Publisher reacts to payload contents | `doAnswer` with a short condition |

**Rule against redundancy:** if `ArgumentCaptor` already satisfies the goal, do not add a `doAnswer` recording a duplicate list just to prove the same thing. Use both only when the simulated state list plays a role in subsequent steps of a scenario, not merely to write more assertions.

## 9. Simulating an Error at Event Publishing and Requesting Rollback

The publish-failure branch illustrates a useful reason to simulate a **reversible side effect**. When 2 books have been reserved but the publisher reports an error, the service must request releasing the 2 books just reserved.

- `reserve(...)` reduces simulated state from 4 down to 2.
- `publisher.publish(...)` is stubbed to throw `PublishFailureException`.
- `release(...)` is `void`, so `doAnswer` increments simulated state from 2 back to 4.
- The test asserts the exception, that stock is restored **in the test double**, and that no success message was recorded.

~~~java
@Test
void publishFailureTriggersReleaseAndRestoresFakeStock() {
    Map<String, Integer> onHand = new HashMap<>(
        Map.of("SKU-BOOK", 4)
    );

    when(inventory.available("SKU-BOOK"))
        .thenAnswer(invocation ->
            onHand.get("SKU-BOOK")
        );

    when(inventory.reserve(eq("SKU-BOOK"), eq(2)))
        .thenAnswer(invocation -> {
            onHand.put(
                "SKU-BOOK",
                onHand.get("SKU-BOOK") - 2
            );
            return true;
        });

    doAnswer(invocation -> {
        String sku = invocation.getArgument(0, String.class);
        int quantity = invocation.getArgument(1, Integer.class);
        onHand.merge(sku, quantity, Integer::sum);
        return null;
    }).when(inventory).release("SKU-BOOK", 2);

    doThrow(new PublishFailureException("broker unavailable"))
        .when(publisher)
        .publish(any(Reservation.class));

    PublishFailureException thrown = assertThrows(
        PublishFailureException.class,
        () -> service.reserveAndPublish(
            new ReservationRequest("ORD-9", "SKU-BOOK", 2)
        )
    );

    assertEquals("broker unavailable", thrown.getMessage());

    // Fake state has been restored to 4.
    assertEquals(4, onHand.get("SKU-BOOK").intValue());

    // Key calls actually occurred.
    verify(inventory).reserve("SKU-BOOK", 2);
    verify(publisher).publish(
        new Reservation("RSV-ORD-9", "SKU-BOOK", 2)
    );
    verify(inventory).release("SKU-BOOK", 2);
}
~~~

**Interpreting the result properly:** this test proves `ReservationService` **called** release and the test callback incremented the map as configured. It **does not prove** that real inventory was successfully restored, or that the broker definitely did not receive the message before returning the error. In distributed systems, publish can fail after partial writes; compensation/idempotency requires its own contract and tests.

### What If `release` Also Fails?

In the current implementation:

~~~java
catch (PublishFailureException ex) {
    inventory.release(request.sku(), request.quantity());
    throw ex;
}
~~~

If `release(...)` also throws an unchecked exception, `throw ex` may never run: the exception from release escapes and replaces the original publish exception. This is a **Java control-flow rule**, not a Mockito bug.

If business requirements demand preserving both causes, you can design exception wrapping, `addSuppressed(...)`, reconciliation logging, or a durable compensation queue. That is a **new design** requiring its own tests—do not sneak changes into an Answer just to make a happy path green.

### `doThrow` or `doAnswer` for Generating Errors?

If you only want a fixed error:

~~~java
doThrow(new PublishFailureException("broker unavailable"))
    .when(publisher)
    .publish(any(Reservation.class));
~~~

is clearer than a callback that only executes `throw new PublishFailureException(...)`. Choose `doAnswer` when the error must depend on **arguments or state**, such as rejecting only messages with `quantity > 3` under a simulated test condition.

## 10. Answers Combining Arguments and State Without Tangling the Test

In the examples above, the callback reads both `sku` and `quantity`:

~~~java
when(inventory.reserve(anyString(), anyInt()))
    .thenAnswer(invocation -> {
        String sku = invocation.getArgument(0, String.class);
        int qty = invocation.getArgument(1, Integer.class);
        int current = onHand.getOrDefault(sku, 0);

        if (qty <= 0 || qty > current) {
            return false;
        }
        onHand.put(sku, current - qty);
        return true;
    });
~~~

This is a readable rule: **if stock is insufficient, reject; otherwise subtract the exact quantity and succeed**. It fits the purpose of simulating a simple inventory gateway.

However, if the callback starts handling hundreds of lines—warehouse partitioning, reservation expirations, promotions, quotas, currencies, transactions, synchronization, retries, and auditing—it has exceeded the scope of a reasonable stub.

A complexity sanity-check:

1. Can the callback be explained in **one or two sentences**?
2. Do you have to edit the callback every time a real-system business rule changes?
3. Are you testing the exact logic that the callback rewrote?
4. Could the test double and the implementation share the same bug?
5. Are you maintaining state across many methods and many scenarios?

If the answer to 2–5 is "yes", consider a **stateful fake** or testing the real implementation directly.

### Stubbing Match Conditions Still Must Be Right

`thenAnswer` does not automatically run for every call if the matcher does not match:

~~~java
when(inventory.available(eq("SKU-BOOK")))
    .thenAnswer(invocation -> onHand.get("SKU-BOOK"));
~~~

A call to `available("SKU-PEN")` does not match this stub. On a standard Mockito mock, it may receive the default value `0`; under strict stubbing, an argument-mismatch warning/error may occur depending on context.

Therefore, do not diagnose "callback did not run" solely by inspecting the `Map`. Check the actual invocation, matchers, injected mock instance, and executed code branch.

## 11. How Does a Stateful Answer Differ from a Fake?

Both **Mock + Answer** and **fake** can use an in-memory `Map`, yet they differ in organization and purpose.

A short Answer works well if only **one or two methods** of a dependency need to respond based on state in **a single test**. If you need many interrelated operations and a stable state model across multiple tests, a fake is usually easier to maintain.

Example small inventory fake:

~~~java
package example.reservation;

import java.util.HashMap;
import java.util.Map;

final class InMemoryInventory implements InventoryPort {
    private final Map<String, Integer> onHand = new HashMap<>();

    void seed(String sku, int count) {
        onHand.put(sku, count);
    }

    @Override
    public int available(String sku) {
        return onHand.getOrDefault(sku, 0);
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        int current = available(sku);
        if (quantity <= 0 || quantity > current) {
            return false;
        }
        onHand.put(sku, current - quantity);
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        onHand.merge(sku, quantity, Integer::sum);
    }
}
~~~

Using the fake in a unit test:

~~~java
InMemoryInventory inventory = new InMemoryInventory();
inventory.seed("SKU-BOOK", 5);

ReservationPublisher publisher =
    mock(ReservationPublisher.class);

ReservationService service =
    new ReservationService(inventory, publisher);

Reservation reservation = service.reserveAndPublish(
    new ReservationRequest("ORD-1", "SKU-BOOK", 2)
);

assertEquals(3, inventory.available("SKU-BOOK"));
verify(publisher).publish(reservation);
~~~

**Benefits:** the fake self-defines consistent operations; tests do not need to register multiple `when/doAnswer` blocks. **Limits:** the fake still does not prove real transactions, concurrency, stock locking, or real database behavior work properly.

| Criterion | Mock with `thenAnswer/doAnswer` | Fake `InMemoryInventory` |
| --- | --- | --- |
| Small scenario needing quick customization | Very suitable | Creating a class may be overkill |
| Multiple methods sharing long-lived state | Callbacks bloat easily | Usually clearer |
| Want to `verify(...)` each call on dependency | Natural with mocks | Fakes do not record interactions by default |
| Want to assert state after multiple commands | Can read the test's `Map` | Has a clearer state-inspection API |
| Want abnormal error reactions by argument | `thenAnswer/doAnswer` is convenient | May require configuring the fake |
| Testing real I/O, transactions, brokers | No | Also no; requires integration tests |

No single type of test double is always best. Choose whichever produces the **shortest and clearest scenario** to prove behavior.

## 12. Checking Side Effects: State Assertions and `verify` Complement Each Other

Suppose after reserving stock, a test asserts:

~~~java
assertEquals(3, onHand.get("SKU-BOOK").intValue());
~~~

This shows **the test callback updated the map**. It does not by itself prove the service sent the exact SKU, quantity, or message ID if the callback is too broad or wrong.

Conversely:

~~~java
verify(inventory).reserve("SKU-BOOK", 2);
~~~

proves the call occurred with those arguments, but does not tell you whether the callback reduced stock by 2.

When **both belong to the scenario's contract**—the command was sent accurately and simulated state reflects the command—combining them makes sense. If a test only cares that the service requested the right quantity, a `verify` with simple stubbing may already be enough.

### `ArgumentCaptor` or an Answer List?

When `publisher.publish(Reservation)` is a void method, there are two choices:

~~~java
// Option A: captor after Act.
ArgumentCaptor<Reservation> cap =
    ArgumentCaptor.forClass(Reservation.class);
verify(publisher).publish(cap.capture());
assertEquals("SKU-BOOK", cap.getValue().sku());
~~~

~~~java
// Option B: doAnswer before Act, writing to a list.
List<Reservation> outgoing = new ArrayList<>();
doAnswer(inv -> {
    outgoing.add(inv.getArgument(0, Reservation.class));
    return null;
}).when(publisher).publish(any(Reservation.class));
~~~

If you only need to inspect the payload **after a single call**, A is usually shorter. If the `outgoing` list itself serves as a state source for later steps in a multi-interaction scenario, B can add value.

Do not add both a captor and a list just to assert that the same single event was sent once—that is **oververification**.

## 13. Mutable Variables, Snapshots, and Reference Risks

An important pitfall: `thenAnswer` or `doAnswer` typically operates on **the exact object** passed in. If it is a mutable DTO, storing its reference in a list **does not create a snapshot** at call time.

Example:

~~~java
final class MutableNotification {
    String status;

    MutableNotification(String status) {
        this.status = status;
    }
}

interface NotificationSink {
    void send(MutableNotification notification);
}
~~~

In a test:

~~~java
NotificationSink sink = mock(NotificationSink.class);
List<MutableNotification> sent = new ArrayList<>();

doAnswer(invocation -> {
    sent.add(
        invocation.getArgument(0, MutableNotification.class)
    );
    return null;
}).when(sink).send(any(MutableNotification.class));

MutableNotification notification =
    new MutableNotification("CREATED");

sink.send(notification);
notification.status = "UPDATED";

// The list holds the same reference; status is now UPDATED.
assertSame(notification, sent.get(0));
assertEquals("UPDATED", sent.get(0).status);
~~~

This **does not prove** that at the moment `send(...)` was called the status was `UPDATED`. It proves that the reference stored in the list **was mutated afterward**.

If the test needs to check state right at invocation time, create an immutable snapshot **inside the callback**:

~~~java
List<String> statusesAtSend = new ArrayList<>();

doAnswer(invocation -> {
    MutableNotification item =
        invocation.getArgument(0, MutableNotification.class);
    statusesAtSend.add(item.status); // Snapshot current String.
    return null;
}).when(sink).send(any(MutableNotification.class));
~~~

In a new test, after setting up the stubbing above, calling `sink.send(notification)` with status `CREATED` and then changing it to `UPDATED` leaves `statusesAtSend` containing `"CREATED"`. Remember to replace/adjust old stubs per test; do not stack multiple configurations on the same mock and accidentally let a later stub overwrite an earlier stub's behavior.

**Recommendation:** prefer immutable `record`/value objects and immutable collections for published messages. `List.copyOf(...)` only creates an unmodifiable list; it **does not deep-copy** mutable elements inside.

## 14. Do Not Share State Between Tests and Do Not Simulate Concurrency by Luck

### Each Test Must Create Its Own State

Right:

~~~java
@Test
void oneScenario() {
    Map<String, Integer> stock =
        new HashMap<>(Map.of("SKU-BOOK", 5));
    // Configure Answer inside the test itself.
}
~~~

Avoid when there is no reset mechanism:

~~~java
static final Map<String, Integer> STOCK =
    new HashMap<>(Map.of("SKU-BOOK", 5));
~~~

If one test reduces the map to 3, the next test may start at 3 instead of 5. Outcomes depend on **test execution order**, leading to flaky tests. Avoid holding static published lists or counters unless the test suite manages their lifecycle deliberately and with complete isolation.

### Multi-Threading Requires Different Mechanisms

`HashMap` and `ArrayList` used in the examples are not safe for concurrent writes. In single-threaded synchronous tests, they are simple and appropriate. If the code under test uses threads/async:

- Do not infer callback completion order solely from API call order.
- Use controlled synchronization protocols/test hooks instead of `Thread.sleep(...)`.
- Consider thread-safe fakes or dedicated integration tests for race conditions.
- Do not assume replacing with `ConcurrentHashMap` accurately simulates real warehouse transactions/atomicity.

In particular, `getOrDefault` followed by `put` is not an atomic update if multiple threads reserve concurrently. A real inventory system needs dedicated concurrency constraints; this test does not prove invariants under contention.

## 15. What Should You Use to Simulate Retries or Turn-Based Changes?

The scenario "first call fails, second call succeeds" can use **stub chaining** instead of an Answer with a counter:

~~~java
when(inventory.reserve("SKU-BOOK", 2))
    .thenReturn(false, true);
~~~

However, **setting up that stubbing does not make the service retry on its own**. With `ReservationService` in this lesson, one call to `reserveAndPublish(...)` calls `reserve(...)` at most once. If the gateway returns `false`, the service throws `ReservationConflictException`; it **does not call a second time**. If retry is truly required, production code must implement the retry rule and tests must verify it.

When responses change by **SKU and quantity**, `thenAnswer` using `InvocationOnMock` fits better than turn-based chaining. When responses only need to be fixed for a given set of arguments, `thenReturn` remains shorter and clearer.

| Requirement | Preferred option |
| --- | --- |
| A SKU always has 5 items in the test | `thenReturn(5)` |
| A call fails first, then succeeds per protocol | `thenReturn(false, true)` |
| Inventory changes on reserve/release | `thenAnswer/doAnswer` or fake |
| `void` publisher needs to record an event list | `doAnswer` |
| `void` publisher only needs a fixed failure | `doThrow` |
| Verify which event was sent | `ArgumentCaptor` or literal `verify` |
| Simulated inventory needs rich behavior and rules | Self-contained fake, tested separately if needed |

Only use a counter like `AtomicInteger` inside an Answer when **call count itself is part of the scenario**. Do not force tests to depend on the number of cache lookups or state reads if that order is irrelevant to business behavior.

## 16. Edge Branches: Insufficient Stock, Conflict, and Invalid Data

Not every test needs a stateful Answer. For branches needing a fixed result, minimal stubs are usually easier to maintain.

### 16.1. Insufficient Stock: Must Not Reserve or Publish Events

~~~java
@Test
void insufficientStockDoesNotReserveOrPublish() {
    when(inventory.available("SKU-BOOK")).thenReturn(1);

    InsufficientStockException thrown = assertThrows(
        InsufficientStockException.class,
        () -> service.reserveAndPublish(
            new ReservationRequest("ORD-51", "SKU-BOOK", 2)
        )
    );

    assertEquals("Insufficient stock: SKU-BOOK", thrown.getMessage());

    verify(inventory).available("SKU-BOOK");
    verify(inventory, never()).reserve(anyString(), anyInt());
    verifyNoInteractions(publisher);
}
~~~

In this test, using `thenAnswer` to complicate inventory is unnecessary. We only need to force `available` to return 1 and then check **that forbidden side effects did not occur**.

### 16.2. Gateway Rejects Reservation Even Though the Read Was Sufficient

Simulating a race/conflict between `available` and `reserve`:

~~~java
@Test
void reserveConflictDoesNotPublish() {
    when(inventory.available("SKU-BOOK")).thenReturn(5);
    when(inventory.reserve("SKU-BOOK", 2)).thenReturn(false);

    assertThrows(
        ReservationConflictException.class,
        () -> service.reserveAndPublish(
            new ReservationRequest("ORD-52", "SKU-BOOK", 2)
        )
    );

    verify(inventory).reserve("SKU-BOOK", 2);
    verifyNoInteractions(publisher);
}
~~~

This branch has its own meaning: **reading enough stock** does not guarantee **reserving succeeds**. Using `thenReturn(false)` accurately reproduces the situation without a state-mutating callback.

### 16.3. Invalid Request: Should Not Call Any Dependency

~~~java
@Test
void invalidRequestSkipsAllDependencies() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.reserveAndPublish(
            new ReservationRequest("ORD-53", "SKU-BOOK", 0)
        )
    );

    verifyNoInteractions(inventory, publisher);
}
~~~

No stubbing is needed. With `MockitoExtension` and strict stubbing, preparing an unused Answer can trigger an **unnecessary stubbing** failure. Let each test declare only the behaviors that branch needs.

## 17. Limits of Side-Effect Simulation: When to Escalate the Test Level?

The callbacks above provide great value at the unit-test level: deterministically creating error conditions, verifying that the service requests updates/releases/publishes properly, and observing simulated state after each step.

However, they do not prove:

- That the DB actually commits or rolls back on error.
- That two concurrent reservations do not exceed available stock.
- That the real broker receives events, avoids duplicates, and consumers process them in the expected order.
- That a release command actually compensates an earlier reserve call on another system.
- That idempotency keys, transactions, or reconciliation work properly when the network drops.
- That an async listener finishes side effects before a method returns.

For these requirements, appropriate **integration/contract/end-to-end tests** and reliability designs (e.g., transactions, outbox, locking/idempotency, bounded retries, reconciliation) are required. Do not use `verify(publisher).publish(...)` to claim a message was actually delivered.

### Separating Test Responsibilities

- **`ReservationService` unit tests:** branch decisions, data sent to ports, conditions requesting rollback.
- **`InMemoryInventory` unit tests if the fake is complex:** protect simulated state-update rules so the fake itself has no bugs.
- **Real `InventoryPort` adapter integration tests:** verify persistence/transactions/concurrency.
- **Publisher adapter integration tests:** verify serialization, broker behavior, and contract error handling.

This separation keeps tests fast and trustworthy without pushing the entire system into a hard-to-maintain Mockito Answer.

## 18. Common Errors and Diagnostics

| Symptom | Possible cause | Appropriate fix |
| --- | --- | --- |
| Callback does not run | Matcher mismatch, service uses different mock, branch never reaches call | Check actual invocation, constructor injection, and conditions |
| `NullPointerException` in `thenAnswer` | Map missing key while code unboxes null | Use `getOrDefault` or build complete fixtures |
| `InvalidUseOfMatchersException` | Mixed literal with `anyInt()` in the same call | Use `eq(...)` for literals when another matcher is present |
| Stock after test is wrong | Reserve/release callback updated wrong SKU/quantity | Assert map, verify exact arguments, keep callbacks simple |
| Other tests affected even when run independently | Shared mutable `static Map/List` not reset | Build per-test state |
| Error when using `when(...)` on a `void` method | `when` does not accept void calls | Use `doAnswer/doThrow` or do not stub |
| Captured event "changes after sending" | List holds same mutable reference | Snapshot at invocation time or use immutable objects |
| Retry test passes even though code does not retry | Only stubbed a return sequence without asserting real count/logic | Verify actual retry behavior occurs |
| Test hard to understand due to nested Answers | Test double is reimplementing domain logic | Switch to a fake or separate test responsibilities |
| Strict stubbing reports unused stub | Callback unused on error/validation branch | Remove unnecessary stubbing, avoid default lenient |
| Test counts two events when only one call happened | Confusing payload element count with invocation count | Use `verify(times(n))`/Captor within proper scope |
| Test assumes real warehouse was updated | Simulated map exists only in test | Add integration tests for the real adapter |
| Flaky race-condition test | Callback `HashMap` not thread-safe, async not finished | Synchronize properly or design dedicated concurrency tests |

### Checking a Callback in Priority Order

1. **Is there a matching invocation?** Check parameters and matchers.
2. **Is the Answer running at the expected time?** It only runs when the mock is called.
3. **Does the mock reference the right state container?** Avoid using a different local map than the one in assertions.
4. **Does the method return a value or `void`?** Choose `thenAnswer` or `doAnswer` accordingly.
5. **Is the exception caught by the service?** Assert the handled outcome if the exception does not escape.
6. **Are mutable objects shared?** Be careful with references after the call.
7. **Is the test duplicating business logic that needs to be tested?** If so, shrink the callback or switch to a fake/real test.

## 19. Practice Exercises

**Exercise A — State-reading Answer:** Create a `Map<String,Integer>` containing `"SKU-PEN" → 6`. Stub `inventory.available(anyString())` with `thenAnswer` returning the quantity for the SKU; return 0 for missing SKUs. Explain why the result is read at **invocation time**, not declaration time.

**Exercise B — State-mutating Answer:** Stub `inventory.reserve(anyString(), anyInt())` to decrement stock if the quantity is positive and does not exceed current stock. Starting from 6, reserve 2 and then reserve 3; predict the remaining amount. When trying to reserve 2 more, what does the callback return?

**Exercise C — `void` side effect:** Use `doAnswer` on `publisher.publish(...)` to collect `Reservation` objects into a `List`. Write assertions checking there is exactly one message with ID `RSV-ORD-60`, SKU `SKU-PEN`, and quantity 2. Why should `when(publisher.publish(...))` not be used?

**Exercise D — rollback:** Start with stock 4. Configure reserve to subtract 2, publisher `doThrow(PublishFailureException)`, and release to add 2 via `doAnswer`. Assert the final stock is 4, the exception reaches the caller, and there is exactly one release call with the expected SKU/quantity.

**Exercise E — two requests:** Call `reserveAndPublish` twice against the same fake state, reserving 2 each time from an initial stock of 5. On the third call, also try to reserve 2. What happens? When should you use `getAllValues()` or an outgoing list to inspect two messages?

**Exercise F — mutable data:** A mutable message is passed to `publish` and later mutated. If you store the **reference** in a list inside `doAnswer`, what value is seen after the mutation? Fix the callback to store an immutable copy or field snapshot.

**Exercise G — choosing test doubles:** A warehouse port has `available/reserve/release/expire/renew/transfer` and many interdependent state rules. Why can a fake class be clearer than six separate Answers? Which test level protects the real DB implementation?

**Exercise H — checking matchers:** Write a stubbing for `reserve("SKU-PEN", quantity)` where quantity can vary. Fix the invalid statement `when(inventory.reserve("SKU-PEN", anyInt()))` according to Mockito rules.

**Exercise I — diagnosing unexecuted callback:** A test configures `when(inventory.available(eq("SKU-PEN"))).thenAnswer(...)`, but the service calls `available("SKU-BOOK")`. Diagnose why the Answer is not executed and does not automatically return `SKU-PEN` state.

**Exercise J — test design:** A teammate wants to use `doAnswer` to simulate transactions, broker retries, cache eviction, multi-threaded synchronization, and serialization inside a single service test. Propose how to split this into appropriate mock/fake unit tests, adapter unit tests, and integration tests.

### Answer Hints

| Exercise | Key point to reach |
| --- | --- |
| A | `getArgument(0, String.class)` then `map.getOrDefault(sku, 0)`, read per invocation |
| B | 6 → 4 → 1; trying to reserve 2 more returns `false` and leaves 1 unchanged |
| C | `doAnswer(...return null).when(publisher).publish(...)`; list contains the exact expected `Reservation` |
| D | Fake state 4 → 2 → 4; `verify(inventory).release("SKU-PEN", 2)` and `assertThrows` |
| E | First two succeed, third throws `InsufficientStockException`; inspect event/call count per contract |
| F | Reference may reflect later state; snapshot at the moment the callback runs |
| G | Fake encapsulates consistent behavior and avoids bloated callbacks; DB requires integration tests |
| H | `when(inventory.reserve(eq("SKU-PEN"), anyInt()))` |
| I | `eq("SKU-PEN")` does not match `SKU-BOOK`, so the mock applies default/strict-stubbing behavior |
| J | Service unit tests cover orchestration; fakes cover small state rules; adapters/brokers/transactions need layer-appropriate tests |

## 20. Pre-Finalization Test Checklist

- [ ] I have identified **which state belongs to the test double**, without confusing it with real production data.
- [ ] `thenAnswer` is only used when the response must be computed **at invocation time**.
- [ ] `doAnswer` is used when a simulated side effect is needed on a `void` method.
- [ ] I use `thenReturn/doThrow` when only fixed responses/errors are needed.
- [ ] Callbacks read the right parameter positions/types via `InvocationOnMock`.
- [ ] Matchers are tight enough not to mask wrong SKUs or quantities.
- [ ] State containers are local to each test and do not leak across tests.
- [ ] Assertions cover service output and simulated state when both are part of the goal.
- [ ] Important interactions are verified when needed to protect the right boundary.
- [ ] I do not needlessly verify the same payload twice with both a captor and a list.
- [ ] For mutable objects, I know Answers/captors do not automatically snapshot data.
- [ ] Error branches verify **forbidden side effects** and intentional rollback operations.
- [ ] I do not treat mock release/publish calls as proof of real compensation/delivery.
- [ ] I do not use plain map state to assume concurrent updates are thread-safe.
- [ ] When an Answer starts duplicating significant domain logic, I consider a fake or testing the real implementation.
- [ ] Tests do not depend on query counts or helper ordering unless those belong to the contract.
- [ ] I know which requirements must be verified via integration tests.

### References

- [Mockito — `Answer` API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/stubbing/Answer.html)
- [Mockito — `InvocationOnMock` API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/invocation/InvocationOnMock.html)
- [Mockito — `when`, `thenAnswer`, `doAnswer`, `doThrow`, and `verify`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito — `ArgumentMatchers`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentMatchers.html)
- [Mockito — `ArgumentCaptor`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)

---

**Key takeaway:** **Custom Answers** let a mock return responses or produce simulated side effects based on **arguments and state at call time**. Use `thenAnswer` for dynamically computed values and `doAnswer` for `void` actions; scope state to each test, assert outcomes and key interactions, and test failure/rollback branches. When simulation becomes more complex than the behavior under test, choose a fake or test the real implementation. Mockito helps test how a service orchestrates dependencies, not replace testing real transactions and I/O.