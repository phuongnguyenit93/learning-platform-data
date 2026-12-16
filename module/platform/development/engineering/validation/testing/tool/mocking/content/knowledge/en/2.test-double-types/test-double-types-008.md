# Choosing a real object, fake, stub, or mock based on the testing goal

## 1. Start from what needs to be proven

In Java unit tests, a dependency can be a real object from the application, or it can be replaced by a **test double** to control data and external effects. Choosing the wrong kind usually leads to two problems: tests build too many mocks even though the real object runs fine, or tests only verify calls without proving business state.

Module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** practices how to isolate dependencies with test doubles and Mockito, from stubbing and argument matchers to `verify` and `ArgumentCaptor`. This lesson focuses on the first decision: for each collaborator, should you use a real object, fake, stub, or mock so the test accurately expresses its goal?

Ask these questions in order:

1. Does the real object run fast, stay deterministic, and avoid I/O or hard-to-control side effects? If yes, prefer the real object.
2. Do you need a substitute with state and simple behavior to observe outcomes? Use a fake.
3. Do you need to force a dependency to return a specific response to enter the branch under test? Use a stub.
4. Do you need to confirm that an action across a dependency boundary occurred with appropriate arguments or call counts? Use a mock.
5. Only consider a spy when you need to wrap a real object for a specific reason; it is not the default choice.

Roles can be combined within the same test. What matters is that every test double has a clear reason tied to what the test needs to prove.

## 2. Distinguishing the options

### Real object

This is the actual application implementation, instantiated and used directly in the test. Common examples are pure price calculators, data converters, value objects, or domain objects themselves.

Use a real object when:

- The logic is deterministic: identical inputs produce identical outputs.
- Instantiation is lightweight and requires no network, database, filesystem, or real clock.
- The class's behavior is part of what needs to be tested.
- You do not need to alter the dependency's response to reach a special branch.

The big advantage is that tests run on real behavior and depend less on internal structure. If a total calculator is mocked, a service test might miss a bug in the calculator itself. When logic is small enough and stable, let it run for real.

Avoid using a real object if creating it opens connections to external services, reads environment data, depends on wall-clock time, or causes hard-to-reverse side effects. In that case, keep the real object for the class under test and replace the I/O boundary.

### Fake

A fake is a working substitute implementation that has behavior and usually state, simplified for testing purposes. A typical example is an in-memory repository replacing a database-backed repository.

A fake is suitable when the test needs to:

- Record changes to read state after an operation.
- Simulate a small dependency contract, such as saving and finding records.
- Run multiple steps against the same dependency without reconfiguring each call.
- Reuse a simple test implementation across multiple tests.

A fake does not need to simulate the entire database or real system. It only needs to implement the part of the contract the test uses. Still, the fake must be faithful enough on important rules: duplicate keys, quantity limits, ordering, or consistency if those rules are within the test's scope.

An overly complex fake can become a second system to maintain. When a fake starts recreating transactions, locking, query planners, or large amounts of business logic, consider integration tests with the real implementation.

### Stub

A stub supplies pre-defined responses to calls from the object under test. It helps control indirect inputs, such as forcing a payment gateway to return approved or declined.

A stub is suitable when:

- You want to test a success, failure, or boundary branch.
- The response comes from a dependency on which the test does not need to verify calls.
- Complex state is unnecessary; a few fixed answers are enough.

With Mockito, a mock configured via stubbing can play the stub role:

~~~java
PaymentGateway payments = mock(PaymentGateway.class);

when(payments.charge("ORD-1", 2_500L))
    .thenReturn(PaymentResult.approved("PAY-1"));
~~~

The configuration line above only specifies the dependency's response. It does not prove the test called the payment gateway, nor does it prove the service handled the result properly. Those must be checked with appropriate assertions or verifications.

Stubs usually do not need to remember call history. If a test starts configuring many response sequences, transitional states, and dependent rules, a fake may be easier to read and closer to real usage.

### Mock

A mock is a test double used to observe and verify interactions. The test sets expectations for a meaningful call: sending a notification, publishing an event, calling a payment gateway, or instructing an external service to perform an action.

A mock is suitable when **sending a command is part of the contract under test**. For example, after an order is successfully paid, the system must send a confirmation email exactly once. We can verify that call with Mockito:

~~~java
OrderNotifier notifier = mock(OrderNotifier.class);

// Invoke the service under test here.

verify(notifier).sendConfirmation("ORD-1", "buyer@example.test");
~~~

Mocks are generally not a good choice to replace every class in the system. There is no need to mock value objects, DTOs, pure calculators, or every internal method just to increase verification counts. When a test checks too many calls that carry no meaning to users or integration boundaries, it easily fails during refactoring.

### Spy

A spy wraps a real object and allows observing or replacing selected calls. Unstubbed methods usually continue running the real implementation.

A spy can be useful when working with legacy code where dependencies are hard to extract, or when only one specific call needs overriding. However, spies often couple tests to internal details and can accidentally execute real methods while configuring stubbing.

With a spy, the following syntax can invoke the real method during setup:

~~~java
when(spy.someMethod()).thenReturn(value);
~~~

You can use this form to avoid calling the real method during stubbing:

~~~java
doReturn(value).when(spy).someMethod();
~~~

If you need spies frequently, review the design to extract dependencies via constructors or interfaces, then use fakes or mocks at appropriate boundaries. A spy is a specialized tool, not a "stronger" tier of mock.

## 3. Quick selection table

| What is needed in the test? | Option to consider | Example |
| --- | --- | --- |
| Run real, fast, deterministic logic | Real object | Total calculator, domain rules |
| Read state after multiple operations | Fake | In-memory inventory, fake repository |
| Control a dependency's response | Stub | Payment gateway returning approved/declined |
| Verify an outgoing action | Mock | Sending email, publishing events |
| Wrap a real object to override part of its behavior | Spy, used sparingly | Hard-to-extract legacy collaborator |

A short way to remember: **real to run logic; fake for state; stub to control responses; mock to check interactions.** This is a guiding heuristic, not a rigid rule. A Mockito object created with `mock(...)` can be used as a stub if the test only configures answers; it only acts in the interaction-verifying mock role when the test actually uses `verify` to check that behavior.

## 4. End-to-end example: placing orders and reserving inventory

Suppose an order-placement service needs four collaborators:

- A total calculator is pure application logic.
- An inventory store must reserve stock on each order and release it if payment is declined.
- A payment gateway returns an approved or declined result.
- A notifier must send confirmation when an order is paid.

We choose the roles as follows:

| Dependency | Choice | Reason |
| --- | --- | --- |
| OrderTotalCalculator | Real object | Deterministic calculation and logic that should run |
| InventoryPort | Fake | Need to observe remaining quantity and release behavior |
| PaymentGateway | Stub via Mockito | Need to force approved or declined payment branches |
| OrderNotifier | Mock via Mockito | Need to confirm notification is sent at the right time |

The example uses Java 17+ (`record`), JUnit Jupiter 5, and Mockito. Types are placed in one snippet for ease of reading; a real project can split each type into its own file.

~~~java
record PurchaseRequest(
    String orderId,
    String sku,
    int quantity,
    long unitPriceCents,
    String email
) {}

record PaymentResult(boolean approved, String reference) {
    static PaymentResult approved(String reference) {
        return new PaymentResult(true, reference);
    }

    static PaymentResult declined(String reason) {
        return new PaymentResult(false, reason);
    }
}

record OrderReceipt(
    String orderId,
    long totalCents,
    String paymentReference
) {}

interface InventoryPort {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentGateway {
    PaymentResult charge(String orderId, long amountCents);
}

interface OrderNotifier {
    void sendConfirmation(String orderId, String email);
}

final class OrderTotalCalculator {
    long total(PurchaseRequest request) {
        if (request.quantity() <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (request.unitPriceCents() < 0) {
            throw new IllegalArgumentException("Price cannot be negative");
        }
        return Math.multiplyExact(
            request.quantity(), request.unitPriceCents()
        );
    }
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String reason) {
        super("Payment declined: " + reason);
    }
}

final class OrderPlacementService {
    private final OrderTotalCalculator calculator;
    private final InventoryPort inventory;
    private final PaymentGateway payments;
    private final OrderNotifier notifier;

    OrderPlacementService(
        OrderTotalCalculator calculator,
        InventoryPort inventory,
        PaymentGateway payments,
        OrderNotifier notifier
    ) {
        this.calculator = calculator;
        this.inventory = inventory;
        this.payments = payments;
        this.notifier = notifier;
    }

    OrderReceipt place(PurchaseRequest request) {
        long total = calculator.total(request);

        if (!inventory.reserve(request.sku(), request.quantity())) {
            throw new OutOfStockException(request.sku());
        }

        PaymentResult result =
            payments.charge(request.orderId(), total);

        if (!result.approved()) {
            inventory.release(request.sku(), request.quantity());
            throw new PaymentDeclinedException(result.reference());
        }

        notifier.sendConfirmation(request.orderId(), request.email());

        return new OrderReceipt(
            request.orderId(), total, result.reference()
        );
    }
}
~~~

This example models payment results cleanly as approved or declined. It does not yet model timeouts or indeterminate states of external transactions; a real system needs a separate contract for handling those situations.

## 5. Writing a stateful fake

The inventory fake keeps quantities in a map. It implements the portion of the inventory contract needed for order-placement tests: reserving stock when available, rejecting when insufficient, and releasing when needed.

~~~java
import java.util.HashMap;
import java.util.Map;

final class InMemoryInventory implements InventoryPort {
    private final Map<String, Integer> quantities = new HashMap<>();

    InMemoryInventory(Map<String, Integer> initial) {
        quantities.putAll(initial);
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        int available = quantities.getOrDefault(sku, 0);
        if (quantity <= 0 || available < quantity) {
            return false;
        }
        quantities.put(sku, available - quantity);
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        quantities.merge(sku, quantity, Integer::sum);
    }

    int available(String sku) {
        return quantities.getOrDefault(sku, 0);
    }
}
~~~

This is a fake because it has working behavior and retains state across calls. It does not just return a fixed value. Tests can invoke the order-placement service and then read the remaining quantity to confirm the outcome.

A fake does not prove the real database persists properly, nor does it test transactions, locking, or ORM configuration. It helps unit tests check service logic without a database. Storage infrastructure properties still require integration tests.

## 6. Combining real, fake, stub, and mock in one test

The success test below uses all four roles:

- The real calculator performs the arithmetic.
- The fake inventory records the reserved quantity.
- Mockito is configured as a stub so the payment gateway returns an approved result.
- The mock notifier is verified because sending confirmation is an action that must occur.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Map;
import org.junit.jupiter.api.Test;

class OrderPlacementServiceTest {
    @Test
    void datHangThanhCongKhiThanhToanDuocChapNhan() {
        var calculator = new OrderTotalCalculator();
        var inventory = new InMemoryInventory(Map.of("BOOK-1", 5));
        var payments = mock(PaymentGateway.class);
        var notifier = mock(OrderNotifier.class);

        var request = new PurchaseRequest(
            "ORD-1", "BOOK-1", 2, 1_250L, "buyer@example.test"
        );

        when(payments.charge("ORD-1", 2_500L))
            .thenReturn(PaymentResult.approved("PAY-1"));

        var service = new OrderPlacementService(
            calculator, inventory, payments, notifier
        );

        OrderReceipt receipt = service.place(request);

        assertEquals(
            new OrderReceipt("ORD-1", 2_500L, "PAY-1"),
            receipt
        );
        assertEquals(3, inventory.available("BOOK-1"));
        verify(notifier).sendConfirmation(
            "ORD-1", "buyer@example.test"
        );
    }
}
~~~

The three assertions/verifications above prove three distinct things:

1. The returned receipt has the right order ID, total amount, and payment reference.
2. The quantity in the fake decreases from 5 to 3.
3. The confirmation notification is sent with the right order ID and email.

Stubbing the payment gateway merely sets the context to exercise the success branch. If you want to assert that the payment gateway was called exactly once with the right total amount, that is a separate interaction requirement and a corresponding `verify` can be added. Do not add `verify` just because Mockito allows it.

## 7. Choosing a stub to control branches and a fake to verify state

When payment is declined, the test needs to force the payment gateway to return a declined result. A stub is a concise choice because the response is an indirect input to the service.

~~~java
@Test
void hoanKhoVaKhongGuiThongBaoKhiThanhToanBiTuChoi() {
    var calculator = new OrderTotalCalculator();
    var inventory = new InMemoryInventory(Map.of("BOOK-1", 5));
    var payments = mock(PaymentGateway.class);
    var notifier = mock(OrderNotifier.class);

    var request = new PurchaseRequest(
        "ORD-2", "BOOK-1", 2, 1_250L, "buyer@example.test"
    );

    when(payments.charge("ORD-2", 2_500L))
        .thenReturn(PaymentResult.declined("DECLINED"));

    var service = new OrderPlacementService(
        calculator, inventory, payments, notifier
    );

    assertThrows(
        PaymentDeclinedException.class,
        () -> service.place(request)
    );

    assertEquals(5, inventory.available("BOOK-1"));
    verify(notifier, never()).sendConfirmation(
        anyString(), anyString()
    );
}
~~~

This test needs a stub, a fake, and a mock because each answers a different question:

- The stub forces the dependency into the declined outcome.
- The fake shows that stock quantity was released back.
- The mock confirms no confirmation notification is sent when payment fails.
- The exception assertion confirms the service's public outcome.

If you only used a mock inventory and verified `reserve`/`release`, the test could prove two calls occurred without directly proving the final quantity is right. The fake makes that state directly observable.

Another case is out-of-stock. When the fake rejects reserving stock, the payment gateway and notifier must not be called:

~~~java
@Test
void khongThanhToanKhiKhoHetHang() {
    var calculator = new OrderTotalCalculator();
    var inventory = new InMemoryInventory(Map.of("BOOK-1", 0));
    var payments = mock(PaymentGateway.class);
    var notifier = mock(OrderNotifier.class);

    var request = new PurchaseRequest(
        "ORD-3", "BOOK-1", 1, 1_250L, "buyer@example.test"
    );

    var service = new OrderPlacementService(
        calculator, inventory, payments, notifier
    );

    assertThrows(
        OutOfStockException.class,
        () -> service.place(request)
    );

    verifyNoInteractions(payments, notifier);
}
~~~

Here, zero interaction is a meaningful constraint: when stock cannot be reserved, the system must not charge money or send a confirmation notification. This check does not need to apply to the calculator or inventory because both must be called to determine the outcome.

## 8. When should you use a real object?

Real objects are usually the best choice for domain logic and lightweight components:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderTotalCalculatorTest {
    @Test
    void tinhTongTienTuSoLuongVaDonGia() {
        var calculator = new OrderTotalCalculator();
        var request = new PurchaseRequest(
            "ORD-4", "BOOK-1", 3, 1_250L, "buyer@example.test"
        );

        assertEquals(3_750L, calculator.total(request));
    }

    @Test
    void tuChoiSoLuongKhongHopLe() {
        var calculator = new OrderTotalCalculator();
        var request = new PurchaseRequest(
            "ORD-5", "BOOK-1", 0, 1_250L, "buyer@example.test"
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.total(request)
        );
    }
}
~~~

There is no benefit to mocking the calculator and configuring it to return 3,750 in a test intended to verify that very calculation. Doing so replaces the logic under test with a simulated response, preventing bugs in the real implementation from being caught.

Real objects also fit value objects, comparators, pure parsers, deterministic validators, and in-memory collections. If an object instantiates quickly, has no environment dependencies, and creates no side effects, try using the real one before reaching for a test double.

## 9. Boundaries to maintain when creating test doubles

### Fakes must be simple and trustworthy

A fake should only simulate the rules that tests need. Do not copy the entire production implementation into the fake; both versions could share the same bug and give tests a false sense of safety.

When a fake is widely reused, consider contract tests: run the same set of contract checks against both the fake and the real implementation (if instantiable in a suitable test environment). This helps detect when the fake has drifted from the dependency's promised behavior.

### Stubs must control indirect inputs accurately

Stubs should configure responses relevant to the branch under test. There is no need to stub every call if default values do not affect behavior. Conversely, do not rely on Mockito default values when doing so makes test intent hard to read; explicitly configure important responses.

A simple stub is usually easier to understand than a long sequence of responses. If a dependency must remember many steps and state transitions for a test to run, consider a fake.

### Mocks must only verify meaningful interactions

Mock boundaries whose calls produce observable effects: payment gateways, notifications, event publishing, or external service calls. Only verify arguments, counts, or order when those are actual requirements.

Avoid verifying getters, internal helpers, or individual computation steps. Renaming, extracting classes, or optimizing algorithms should not fail tests if public behavior remains right.

### Spies need a specific justification

Spies can be helpful in certain transitional situations, but they often indicate an object has overly broad responsibilities or is hard to substitute. If a test has to spy on the object under test itself to control an internal method, consider extracting that dependency into a collaborator with a clear contract.

## 10. Common misconceptions

| Misconception | Problem | Better choice |
| --- | --- | --- |
| Mocking every dependency | Tests are locked to implementation details | Use real objects for lightweight logic; only replace boundaries needing isolation |
| Calling a Mockito mock a stub in every situation | Confuses API name with role in the test | Check whether the test is configuring responses or verifying interactions |
| Using a mock repository and verifying `save` to conclude data was stored | Only proves the call, not persisted state | Use a fake to read state; use integration tests for the database |
| Using fakes for every external service | Fakes can over-simulate behavior and quickly drift from reality | Fakes for small contracts, integration/contract tests for infrastructure |
| Using spies to call or control internal methods | Tests depend on class structure | Test through public APIs or extract a collaborator |
| Stubbing every call even when it has no effect | Tests become long and hard to read | Only stub responses that determine the branch under test |
| Verifying every call after every test | Valid refactoring breaks tests | Verify side effects and interactions belonging to the contract |

A useful signal: if removing a `verify` leaves the test still thoroughly checking all required behavior, that `verify` may be unnecessary. If replacing a mock with a real object makes the test simpler and more stable, prefer the real object.

## 11. Practice exercises

**Exercise A — choosing a real object:** Write a test for `OrderTotalCalculator` with quantity 4 and unit price 2,000 cents. Explain why there is no need to mock the calculator.

**Exercise B — choosing a fake:** Extend `InMemoryInventory` to test two consecutive stock reservations. Confirm the remaining quantity after each reservation and when the second reservation exceeds available stock.

**Exercise C — choosing a stub:** Write tests for the approved and declined payment branches using two different responses from `PaymentGateway`. Which part is test setup, and which part is the assertion?

**Exercise D — choosing a mock:** Suppose the contract requires sending a confirmation email only after payment succeeds. Write `verify` for the success case and `never` for the declined case. Explain why this is a contract interaction.

**Exercise E — reviewing a spy:** A test has to spy on `OrderPlacementService` to stub an internal `calculateTotal` method. Propose a refactoring so the test can use a real object for the calculator and substitute dependencies via the constructor.

**Self-assessment hints:** A runs real logic; B needs state so a fake fits; C needs response control so a stub fits; D needs to prove the email-sending action so a mock fits; E consider separating responsibilities and injecting dependencies instead of relying on a spy.

## 12. Checklist before finalizing a test

- [ ] I have identified the business behavior that needs to be proven.
- [ ] Lightweight, deterministic logic is executed using real objects.
- [ ] Any fake simulates only the necessary portion of the contract and allows observing state.
- [ ] Any stub controls only the responses needed for the branch under test.
- [ ] Any mock verifies only interactions meaningful to the contract.
- [ ] Any spy (if present) resolves a specific obstacle where a simpler dependency extraction is not yet available.
- [ ] The test has assertions on outcomes or state, not solely stubbing setup.
- [ ] Verifications do not constrain implementation details that may change during refactoring.

---

**Practical principle:** Choose test doubles according to the question the test needs to answer. Use real objects to test real logic, fakes to verify state through a simple implementation, stubs to control responses, and mocks to verify important interactions. When every choice has a clear purpose, tests become easier to read, better at catching bugs, and more resilient when code is refactored.
