# Risks when test doubles no longer reflect the dependency's contract

## 1. Test doubles must preserve the commitments the unit relies on

In Java unit tests, a **test double** is an object replacing a real dependency so tests can control data and scenarios. Mockito can create mocks, configure stubbing, and verify interactions; a fake can provide a simple in-memory implementation. These techniques help isolate the unit under test, but are only useful when the constructed behavior still aligns with the **dependency's contract**.

A dependency's contract is more than method signatures in an interface. It also includes:

- **Valid inputs:** which values are accepted, which conditions must be rejected, and how `null`, negative numbers, or out-of-domain data are handled.
- **Outcomes:** what return values signify; when data is not found, does it return `Optional.empty()`, return `null`, or signal an error?
- **Errors:** which cases return a failure result, which throw an exception, and which error types the caller can handle.
- **Effects:** does the operation write data, deduct stock, publish events, or send requests?
- **Operational properties:** ordering, atomicity, idempotency, timeouts, retries, and consistency levels if they are part of the integration port's commitment.

A mock can compile cleanly even when it simulates the contract incorrectly. This is dangerous because tests stay green, creating the illusion that the system is verified while tests actually rely on a world that does not exist in production.

## 2. How does contract drift happen?

Contract drift typically appears when production code or dependencies change without corresponding updates to test doubles. Some common cases:

| Drift source | What can the test double get wrong? | Consequence |
| --- | --- | --- |
| Input rules change | Stub returns success for every argument, including invalid data. | Tests miss input-validation bugs or passing wrong parameters. |
| Result semantics change | Fake returns `null` while the new adapter returns `Optional.empty()`, or treats `false` as equivalent to an exception. | Execution branches in tests differ from real execution. |
| Error reporting changes | Mock only stubs the success case, never simulating timeouts, auth errors, or missing resources. | Tests do not verify how the unit recovers or propagates errors. |
| Side effects change | Fake only updates a map while the real adapter also publishes events or writes audit logs. | Tests miss required effects or assert stale state. |
| Storage characteristics change | Fake does not simulate transactions, unique constraints, result ordering, or concurrency. | Tests pass even though database integration fails. |
| Contract narrows or expands | Old stub permits broader inputs than the new contract, or fake lacks support for new behavior. | Tests may yield false positives or false negatives. |

There are two forms of mismatch to recognize:

- **False positive:** the test passes because the mock/fake allows behavior that the real dependency would reject.
- **False negative:** the test fails because the mock/fake demands an old detail, even though the new behavior still satisfies the contract.

Not every implementation change is a contract change. A dependency can be optimized internally without altering external commitments. Tests should follow the contract used by the unit, not lock onto every implementation detail.

## 3. Example: an overly permissive inventory mock

Suppose the application has an inventory port. The port's contract specifies:

1. The SKU must exist; a non-existent SKU raises `UnknownSkuException`.
2. Order quantity must be greater than 0; invalid values raise `IllegalArgumentException`.
3. If stock is sufficient, `reserve` reserves the exact quantity and returns `accepted = true`.
4. If stock is insufficient, `reserve` returns `accepted = false` without partially reserving stock.

Minimal declarations:

~~~java
record Reservation(boolean accepted, int remaining) {}

interface InventoryPort {
    Reservation reserve(String sku, int quantity);
}

class UnknownSkuException extends RuntimeException {
    UnknownSkuException(String sku) {
        super("Không tìm thấy SKU: " + sku);
    }
}
~~~

The examples use `record` (Java 16 and above). For older Java versions, replace `record` with a data class with corresponding constructors and accessors.

A service using this port:

~~~java
interface OrderRepository {
    void save(Order order);
}

record Order(String sku, int quantity) {}

class OrderService {
    private final InventoryPort inventory;
    private final OrderRepository orders;

    OrderService(InventoryPort inventory, OrderRepository orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    void placeOrder(String sku, int quantity) {
        Reservation reservation = inventory.reserve(sku, quantity);
        if (!reservation.accepted()) {
            throw new IllegalStateException("Không đủ hàng");
        }
        orders.save(new Order(sku, quantity));
    }
}
~~~

Suppose a test just wants to pass through the success branch and writes an overly broad stub:

~~~java
when(inventory.reserve(anyString(), anyInt()))
    .thenReturn(new Reservation(true, 10));

service.placeOrder("SKU-KHONG-TON-TAI", 1);

verify(orders).save(any(Order.class));
~~~

The test above can pass even when the SKU does not exist. `anyString()` and `anyInt()` allow many inputs; the mock always returns a success result. Under the contract, the real dependency must throw `UnknownSkuException`, yet the test double erased that distinction. The test is proving "the service saves the order if the dependency reports success", rather than proving the real dependency would report success in this scenario.

A more purposeful test simulates the error per the contract and verifies the service does not save the order:

~~~java
when(inventory.reserve("SKU-KHONG-TON-TAI", 1))
    .thenThrow(new UnknownSkuException("SKU-KHONG-TON-TAI"));

assertThrows(UnknownSkuException.class,
    () -> service.placeOrder("SKU-KHONG-TON-TAI", 1));

verifyNoInteractions(orders);
~~~

This test confirms how `OrderService` reacts when the inventory port reports a non-existent SKU. It still does not prove that the adapter connected to the database or inventory service actually complies with the contract. That requires a separate test running through the real adapter.

## 4. Stubbing and matchers: controlling scenario scope

Broad stubbing is not always wrong. If a test only cares that the service handles a successful result regardless of specific data, `any()` can keep the test concise. However, if arguments carry business meaning, broad matchers can hide parameter-passing bugs.

### Stubbing on meaningful inputs

When a test depends on a specific SKU and quantity, use exact values or narrow matchers:

~~~java
when(inventory.reserve(eq("BOOK-001"), eq(2)))
    .thenReturn(new Reservation(true, 8));

service.placeOrder("BOOK-001", 2);

verify(inventory).reserve(eq("BOOK-001"), eq(2));
~~~

Mockito requires using matchers for all arguments in the same call if a matcher is used for any argument. Therefore, do not mix `eq("BOOK-001")` with a raw `2` in the same `when` or `verify` call.

### Capturing parameters to inspect passed data

When the object being saved or sent has multiple properties to inspect, `ArgumentCaptor` lets you see the exact data the service passed to the dependency:

~~~java
ArgumentCaptor<Order> orderCaptor =
    ArgumentCaptor.forClass(Order.class);

verify(orders).save(orderCaptor.capture());

Order saved = orderCaptor.getValue();
assertEquals("BOOK-001", saved.sku());
assertEquals(2, saved.quantity());
~~~

A captor is useful when inspecting multiple fields of an object. If you only need to assert a simple condition, `argThat(...)` can be shorter. Do not use a captor solely to repeat what is already clearly confirmed via the unit's return value.

### Simulating all committed outcomes and errors

If the contract permits multiple outcomes, tests should select the cases affecting the unit's decisions:

~~~java
when(inventory.reserve("BOOK-001", 2))
    .thenReturn(new Reservation(false, 1));

assertThrows(IllegalStateException.class,
    () -> service.placeOrder("BOOK-001", 2));

verify(orders, never()).save(any(Order.class));
~~~

Here, the mock simulates the "insufficient stock" outcome per the contract. If the real contract specifies that this case throws a dedicated exception instead of returning `accepted = false`, the test must simulate the corresponding exception. Do not pick an error-reporting style merely because it is convenient to test.

## 5. Fakes can drift from contracts even without Mockito

Fakes usually contain real logic at a simplified level. For instance, an `InMemoryInventory` backed by a `Map<String, Integer>` may suit unit tests needing inventory state. However, the fake must preserve the same important rules as the real port:

- Reject non-existent SKUs.
- Reject invalid quantities.
- Only deduct stock when sufficient stock exists.
- Never allow a failed request to mutate inventory.

A fake that merely executes `stock.put(sku, stock.get(sku) - quantity)` can produce negative stock or null errors when an SKU does not exist yet. If the real adapter rejects those scenarios, the fake is simulating a different contract.

Even a carefully written fake is not automatically equivalent to a real storage system. A `HashMap` cannot prove database transactions, isolation, unique constraints, collation, query ordering, pagination, or concurrency handling. Use fakes for the logic they simulate accurately; use integration tests for properties requiring a real database.

## 6. Keeping test doubles synchronized with the contract

Contract drift can be reduced with a few concrete habits:

1. **Define contracts at clear boundaries.** Create interfaces/ports where the application depends on a database, HTTP, message broker, or external service. Document committed inputs, outcomes, errors, and effects.
2. **Update tests alongside contract changes.** Whenever return types, input conditions, error semantics, or side effects change, find related stubs and fakes and adjust them.
3. **Keep stubs narrow when arguments matter.** Use `eq(...)`, `argThat(...)`, or `ArgumentCaptor` to catch wrong data being passed. Only use broad matchers when any matching value is valid for the test's purpose.
4. **Use Mockito's strict stubbing.** `MockitoExtension` with JUnit 5 checks unused stubs and certain stubbing mismatches by default. This helps catch stale stubs or mismatched arguments, though it does not prove mocks comply with the full contract.
5. **Do not suppress warnings arbitrarily with `lenient()`.** Only use lenient when there is a specific reason, such as intentionally shared stubs for certain tests. If many stubs go unused, revisit your fixtures and setup scope.
6. **Write contract tests for fakes and adapters.** Run the same core behavioral suite against both the in-memory fake and the real adapter (for example, a database adapter running against a test database). When the contract changes, a shared test suite reveals what has not been updated.
7. **Add integration tests for real environment properties.** Use a real database, HTTP client, or broker in a test environment when verifying mappings, protocols, transactions, timeouts, or configuration.

## 7. Contract tests: verifying multiple implementations against the same commitment

For a port with multiple implementations, you can write a reusable contract test suite. For example, `InventoryPort` has an in-memory implementation and a database-backed implementation. Each implementation provides a port pre-populated with SKU `BOOK-001` having three units in stock.

~~~java
abstract class InventoryPortContractTest {
    protected abstract InventoryPort createWithThreeBooks();

    @Test
    void rejectsNonPositiveQuantity() {
        InventoryPort port = createWithThreeBooks();

        assertThrows(IllegalArgumentException.class,
            () -> port.reserve("BOOK-001", 0));
    }

    @Test
    void reportsUnknownSku() {
        InventoryPort port = createWithThreeBooks();

        assertThrows(UnknownSkuException.class,
            () -> port.reserve("UNKNOWN", 1));
    }

    @Test
    void insufficientStockDoesNotPartiallyReserve() {
        InventoryPort port = createWithThreeBooks();

        Reservation tooMany = port.reserve("BOOK-001", 4);
        assertFalse(tooMany.accepted());

        Reservation allAvailable = port.reserve("BOOK-001", 3);
        assertTrue(allAvailable.accepted());
    }
}
~~~

Concrete test classes extend this test suite and implement the factory using either the fake or the real adapter. For the database adapter, the factory must seed test data in the database and clean up between tests using transactions or an appropriate fixture mechanism. JUnit Jupiter supports `@Test` methods inherited from an abstract superclass.

The example above verifies three parts of the contract: invalid input, unknown SKU, and failed operations not losing reservable stock. If the system must guarantee atomicity under concurrent requests, concurrency tests must be added against the real adapter and database; a sequential in-memory fake does not provide sufficient evidence for that property.

Contract tests do not replace unit tests. Unit tests use mocks to verify that a unit reacts properly to controlled dependency outcomes. Contract tests verify whether each implementation of a port upholds its published commitments. Integration tests verify that real components connect and operate properly at the integration boundary.

## 8. Do not let interaction verification turn into locking down implementation

When spotting contract drift, a knee-jerk reaction to add many `verify(...)` calls can make tests hard to maintain. Only verify interactions that carry contract meaning:

- You should confirm the service calls `reserve` with the right SKU and quantity because that data governs stock reservation.
- You should confirm no order is saved when the port reports insufficient stock because that is a critical business effect.
- It is not necessary to verify how many times an internal helper is called, call order of methods outside the contract, or every getter invocation.

`verifyNoMoreInteractions(...)` and order checking with `InOrder` should only be used when zero extra interactions or strict ordering is genuinely a commitment. Using them on every mock can cause internal refactors to fail tests even when external behavior has not changed.

With spies, remember that real methods can still run. Spying on an adapter or stateful object may accidentally invoke the database, network, or mutate real data. If you must stub a spy, consider `doReturn(...).when(spy)...` or `doThrow(...).when(spy)...` to avoid executing the real method during stub setup; first, however, examine whether the dependency can be extracted behind a clearer interface.

## 9. Checklist when updating test doubles after a change

When a dependency changes, review in order:

1. **Signatures:** did method names, parameter types, return types, or generics change?
2. **Semantics:** what do `null`, empty, `false`, exceptions, or partial results now mean?
3. **Conditions:** how are boundary values, negative numbers, unknown SKUs, duplicates, or repeated requests handled?
4. **Effects:** do successes and failures write data, publish events, or call external services?
5. **Operational properties:** are transactions, idempotency, ordering, timeouts, and retries part of the contract?
6. **Evidence:** which unit tests need re-stubbing, which fakes need updating, which contract tests need adding, and which integration tests must run?

A good test double does not need to simulate the entire real system. It needs to simulate **the exact portion of the contract the unit relies on**, while making clear the assumptions that unit tests alone cannot prove. When the contract changes, update test doubles and verify the corresponding adapters so green tests continue to carry real-world meaning.
