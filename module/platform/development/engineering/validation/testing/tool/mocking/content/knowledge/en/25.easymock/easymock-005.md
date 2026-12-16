# Declaring Exceptions, `void` Methods, and Call Counts in EasyMock

EasyMock is a test-double library on the JVM. Like Mockito, it lets you replace external collaborators of a Java service so unit tests focus on business logic. However, the way tests are structured in **EasyMock** typically follows three distinct phases: **record expectations → replay (execute) → verify (check)**. For value-returning methods, `void` methods, exceptions, and call counts, the **record** phase defines most of the rules the test needs to protect.

This lesson belongs to the **EasyMock** chapter of the module on test doubles and Mockito for isolating dependencies in Java unit tests. Its focus is:

- Declaring value-returning methods with `expect(...).andReturn(...)` or `expect(...).andThrow(...)`.
- Declaring `void` methods by **calling the method in the record phase** and then using `expectLastCall()`.
- Constraining call counts with `once()`, `times(n)`, `times(min, max)`, `atLeastOnce()`, and `anyTimes()`.
- Calling `replay(...)` and `verify(...)` at the right moments; understanding why unexpected calls and missing calls are caught differently.
- Keeping the **real SUT**, mocking only I/O ports, and combining output assertions with verification of meaningful interactions; avoiding tests that break on refactoring.

The examples use Java 17 and JUnit Jupiter (JUnit 5). EasyMock and Mockito are compared to help shift mindsets—**do not mix matchers or APIs from both libraries in the same expectation**.

## 1. The Record–Replay–Verify Model

EasyMock has two primary usage states. When created, a mock starts in **record** mode: calls to the mock **declare expectations**, rather than executing business work. After `replay(mock)`, corresponding calls from the SUT are matched against those declared expectations.

~~~mermaid
flowchart LR
    A["createMock(...)"] --> B["Record: declare call<br/>+ return/throw/count"]
    B --> C["replay(mock)"]
    C --> D["Act: real SUT calls mock"]
    D --> E["Assert result / exception"]
    E --> F["verify(mock)"]
    F --> G["Check expectations<br/>were satisfied"]
~~~

Small example:

~~~java
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;

interface StockReader {
    int availableUnits(String sku);
}

StockReader stock = createMock(StockReader.class);

// RECORD: not yet a real call from the SUT.
expect(stock.availableUnits("SKU-7"))
    .andReturn(8)
    .once();

// REPLAY: switch mock to receive real calls.
replay(stock);

// ACT + ASSERT:
assertEquals(8, stock.availableUnits("SKU-7"));

// VERIFY: confirm the single-call expectation was satisfied.
verify(stock);
~~~

This snippet only demonstrates mock syntax. In real unit tests, **do not call the mock directly just to check the value the test itself configured**. Inject `stock` into a real service, call the service, assert the business result, and then verify the mock.

### Quick Comparison with Mockito

| Purpose | EasyMock | Mockito |
| --- | --- | --- |
| Create mock | `EasyMock.createMock(Port.class)` | `Mockito.mock(Port.class)` |
| Stub value-returning method | `expect(mock.read()).andReturn(value)` | `when(mock.read()).thenReturn(value)` |
| Stub method throwing exception | `expect(mock.read()).andThrow(error)` | `when(mock.read()).thenThrow(error)` |
| Stub `void` method throwing error | `mock.write(); expectLastCall().andThrow(error)` | `doThrow(error).when(mock).write()` |
| Specify call count | `expect(...).andReturn(x).times(2)` or `expectLastCall().times(2)` | `verify(mock, times(2)).method(...)` |
| Switch to execution | `replay(mock)` | No separate `replay` phase. |
| Check missing expectations | `verify(mock)` | Explicit `verify(mock).method(...)`. |

**Do not copy syntax mechanically:** In EasyMock, call-count expectations are usually written **before the SUT runs**. In Mockito, you typically stub beforehand and verify **after the SUT runs**. This difference explains why an EasyMock test can fail due to an **uninvoked call** even when output assertions pass.

## 2. Distinguishing Value-Returning Methods from `void` Methods

Java does not permit an expression returning `void` as an argument to `expect(...)`. EasyMock therefore has two declaration styles.

### Methods with a Return Value

~~~java
interface InventoryPort {
    boolean available(String sku, int quantity);
}

InventoryPort inventory = createMock(InventoryPort.class);

expect(inventory.available("SKU-7", 2))
    .andReturn(true)
    .once();
~~~

`expect(...)` accepts a **call expression** that produces a return value, and `andReturn(...)` specifies the result EasyMock supplies during replay.

### `void` Methods

~~~java
interface OrderWriter {
    void save(String orderId);
}

OrderWriter writer = createMock(OrderWriter.class);

// RECORD: call the void method to specify the expected invocation.
writer.save("ORD-17");
expectLastCall().once();
~~~

`expectLastCall()` attaches configuration to the **most recently recorded mock call**, here `writer.save("ORD-17")`.

You cannot write:

~~~java
// DOES NOT COMPILE: save(...) returns void.
// expect(writer.save("ORD-17")).andReturn(...);
~~~

In EasyMock, **recording a void call in record mode** does not execute the real adapter's method body. The call is matched once the test switches the mock to replay and the SUT calls `save(...)`.

### Avoid Recording Multiple Calls Before Calling `expectLastCall()`

~~~java
writer.save("ORD-17");
expectLastCall().once();

writer.save("ORD-18");
expectLastCall().once();
~~~

The structure above is unambiguous: each configuration applies to **the exact call just recorded**. Recording two methods back-to-back and then calling `expectLastCall().andThrow(...)` easily attaches the exception to the wrong method.

## 3. Running Business Model: Order Checkout

A simple order workflow has external port dependencies:

- `StockPort`: checks stock availability.
- `PaymentPort`: charges payment; can return `false` when declined or throw a **temporarily unavailable** error.
- `OrderStore`: persists confirmed orders via a `void` method.
- `ConfirmationSender`: sends confirmation via a `void` method.

Java 17 definitions:

~~~java
record CheckoutCommand(
    String orderId,
    String sku,
    int quantity,
    long totalMinorUnits
) {}

record StoredOrder(
    String orderId,
    String sku,
    int quantity,
    long totalMinorUnits
) {}

enum CheckoutStatus {
    CONFIRMED,
    OUT_OF_STOCK,
    PAYMENT_DECLINED,
    RETRY_REQUIRED
}

record CheckoutResult(
    String orderId,
    CheckoutStatus status
) {}

interface StockPort {
    boolean available(String sku, int quantity);
}

interface PaymentPort {
    boolean charge(String orderId, long totalMinorUnits)
        throws PaymentUnavailableException;
}

interface OrderStore {
    void save(StoredOrder order);
}

interface ConfirmationSender {
    void sendConfirmation(String orderId);
}

final class PaymentUnavailableException extends Exception {
    PaymentUnavailableException(String message) {
        super(message);
    }
}

final class StorageUnavailableException extends RuntimeException {
    StorageUnavailableException(String message) {
        super(message);
    }
}

final class NotificationUnavailableException
        extends RuntimeException {
    NotificationUnavailableException(String message) {
        super(message);
    }
}
~~~

Here `PaymentUnavailableException` is a **checked exception** because it extends `Exception` directly. The signature `PaymentPort.charge(...)` declares `throws PaymentUnavailableException`, allowing both real implementations and tests to model valid failure conditions at this boundary.

`StorageUnavailableException` and `NotificationUnavailableException` are **unchecked exceptions**, suited to illustrating how `void` methods can throw errors even without declaring `throws` in their signatures.

## 4. Real SUT: Branching Decisions and Side-Effect Order

The service validates input, checks stock, charges payment, saves the order, and only then sends confirmation.

~~~java
import java.util.Objects;

final class CheckoutService {
    private final StockPort stock;
    private final PaymentPort payment;
    private final OrderStore orders;
    private final ConfirmationSender notifications;

    CheckoutService(
            StockPort stock,
            PaymentPort payment,
            OrderStore orders,
            ConfirmationSender notifications) {
        this.stock = Objects.requireNonNull(stock);
        this.payment = Objects.requireNonNull(payment);
        this.orders = Objects.requireNonNull(orders);
        this.notifications = Objects.requireNonNull(notifications);
    }

    CheckoutResult checkout(CheckoutCommand command) {
        Objects.requireNonNull(command, "command");

        if (command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.totalMinorUnits() <= 0) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }

        if (!stock.available(
                command.sku(), command.quantity())) {
            return new CheckoutResult(
                command.orderId(), CheckoutStatus.OUT_OF_STOCK
            );
        }

        boolean charged;
        try {
            charged = payment.charge(
                command.orderId(), command.totalMinorUnits()
            );
        } catch (PaymentUnavailableException failure) {
            return new CheckoutResult(
                command.orderId(), CheckoutStatus.RETRY_REQUIRED
            );
        }

        if (!charged) {
            return new CheckoutResult(
                command.orderId(), CheckoutStatus.PAYMENT_DECLINED
            );
        }

        orders.save(new StoredOrder(
            command.orderId(),
            command.sku(),
            command.quantity(),
            command.totalMinorUnits()
        ));

        notifications.sendConfirmation(command.orderId());

        return new CheckoutResult(
            command.orderId(), CheckoutStatus.CONFIRMED
        );
    }
}
~~~

Processing flow:

~~~mermaid
flowchart TD
    A["checkout(command)"] --> B{"Input valid?"}
    B -->|No| X["IllegalArgumentException"]
    B -->|Yes| C{"stock.available?"}
    C -->|No| D["OUT_OF_STOCK<br/>no charge/save/send"]
    C -->|Yes| E{"payment.charge?"}
    E -->|Checked exception| F["RETRY_REQUIRED<br/>no save/send"]
    E -->|false| G["PAYMENT_DECLINED<br/>no save/send"]
    E -->|true| H["orders.save (void)"]
    H -->|Exception| I["Propagate error<br/>no send"]
    H -->|Success| J["notifications.sendConfirmation (void)"]
    J -->|Exception| K["Propagate error<br/>save was already requested"]
    J -->|Success| L["CONFIRMED"]
~~~

**Contract to protect:** When stock is insufficient or payment is declined/fails, the order must not be saved and confirmation must not be sent. When saving fails, confirmation must not be sent. However, if confirmation fails **after save has already been called**, a test cannot claim "not saved."

Separating I/O into interfaces allows unit tests to run the real `CheckoutService` without connecting to real payment gateways, databases, or email servers.

## 5. Pure EasyMock Fixture with JUnit Jupiter

`MockitoExtension` is not needed to use EasyMock. In each test, we create **fresh mocks**, record expectations, replay, invoke the SUT, and then verify.

~~~java
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutServiceEasyMockTest {
    private StockPort stock;
    private PaymentPort payment;
    private OrderStore orders;
    private ConfirmationSender notifications;
    private CheckoutService service;

    @BeforeEach
    void setUp() {
        stock = createMock(StockPort.class);
        payment = createMock(PaymentPort.class);
        orders = createMock(OrderStore.class);
        notifications = createMock(ConfirmationSender.class);

        service = new CheckoutService(
            stock, payment, orders, notifications
        );
    }

    private CheckoutCommand command() {
        return new CheckoutCommand(
            "ORD-17", "SKU-7", 2, 100_000L
        );
    }

    private StoredOrder storedOrder() {
        return new StoredOrder(
            "ORD-17", "SKU-7", 2, 100_000L
        );
    }

    private void replayAll() {
        replay(stock, payment, orders, notifications);
    }

    private void verifyAll() {
        verify(stock, payment, orders, notifications);
    }

    // The @Test methods in the following sections belong to this class.
}
~~~

Each new test gets its own mocks and SUT. `replayAll()` is just a small helper calling EasyMock `replay(...)` on all four mocks; `verifyAll()` does the same for `verify(...)`. Avoid placing all expectations in `@BeforeEach` because failure branches never touch some ports.

**Java syntax note:** the `@Test` snippets in Sections 6–12 are methods **added to `CheckoutServiceEasyMockTest` above**, using its declared fields and helpers. They are not standalone Java files.

## 6. Success Scenario: Value-Returning Methods and Two `void` Methods

We need stock to return `true`, payment to return `true`, save to be called once, and confirmation to be sent once.

~~~java
@Test
void thanhCongThiLuuVaGuiMoiThuMotLan()
        throws PaymentUnavailableException {
    // RECORD: value-returning methods.
    expect(stock.available("SKU-7", 2))
        .andReturn(true)
        .once();

    expect(payment.charge("ORD-17", 100_000L))
        .andReturn(true)
        .once();

    // RECORD: void methods. Call method, then expectLastCall.
    orders.save(storedOrder());
    expectLastCall().once();

    notifications.sendConfirmation("ORD-17");
    expectLastCall().once();

    // REPLAY: switch all mocks to matching mode.
    replayAll();

    // ACT: call the real SUT.
    CheckoutResult actual = service.checkout(command());

    // ASSERT: protect business output.
    assertEquals(
        new CheckoutResult("ORD-17", CheckoutStatus.CONFIRMED),
        actual
    );

    // VERIFY: declared call counts were satisfied.
    verifyAll();
}
~~~

Because `StoredOrder` is a Java `record` with value-based `equals`, the expectation `orders.save(storedOrder())` matches a different `StoredOrder` instance created by the service as long as all field values match.

### Why Does `expectLastCall().once()` Follow the `void` Method?

Calling `orders.save(storedOrder())` in the **record** phase tells EasyMock **which exact void method** will be called with **which arguments**. `expectLastCall().once()` sets the call count for that expectation. If the service fails to call save, `verifyAll()` catches the unmet expectation. If the service calls save an extra time beyond the allowed count, a normal mock can fail immediately when the extra call occurs during replay.

**Do not confuse them:** `orders.save(...)` in record does not write to a database; it only records an expectation. The actual call from `CheckoutService` during replay also goes to the **mock**, not a real database adapter.

## 7. Declaring Exceptions for Methods **with a Return Value**

To simulate a payment gateway temporarily unavailable, use `expect(...).andThrow(exception)`:

~~~java
@Test
void thanhToanBaoLoiThiTraRetryVaKhongLuuKhongGui()
        throws PaymentUnavailableException {
    expect(stock.available("SKU-7", 2))
        .andReturn(true)
        .once();

    expect(payment.charge("ORD-17", 100_000L))
        .andThrow(
            new PaymentUnavailableException("Gateway timeout")
        )
        .once();

    // Do not record orders.save or notifications.sendConfirmation:
    // this branch's contract strictly forbids calling them.
    replayAll();

    CheckoutResult actual = service.checkout(command());

    assertEquals(
        new CheckoutResult("ORD-17", CheckoutStatus.RETRY_REQUIRED),
        actual
    );
    verifyAll();
}
~~~

Key points to understand:

1. `PaymentPort.charge(...)` has return type `boolean`; when throwing an exception, no boolean value is returned.
2. The exception is configured **in the record phase**, and only actually thrown when the SUT invokes the matching method and arguments in the replay phase.
3. The service catches `PaymentUnavailableException` and returns `RETRY_REQUIRED`, so the test **asserts the result**, rather than using `assertThrows` against the service itself.
4. There are no expectations for `orders` and `notifications`. With **normal mocks**, any forbidden call to these two ports is an **unexpected invocation**, failing the test.

### Checked Exceptions Must Match the Method Signature

In the example, `PaymentUnavailableException` extends `Exception` and `charge(...)` declares `throws PaymentUnavailableException`. When writing real integration or adapter tests, keep checked exception types consistent with the interface.

Do not force an arbitrary checked exception onto a method that does not declare it. EasyMock enforces checked-exception validity for mocked methods; an exception incompatible with the signature will be rejected when setting up the expectation. For *unchecked* errors, `RuntimeException` and `Error` subtypes do not require `throws` in Java signatures.

### `void` Calls Can Also Throw Checked Exceptions

If a signature looks like:

~~~java
interface RemoteAuditPort {
    void append(String event) throws java.io.IOException;
}
~~~

then the corresponding checked exception must be handled at the call site. The `expectLastCall().andThrow(new IOException(...))` pattern will be illustrated with a real SUT in Section 9.

## 8. Declaring Exceptions for `void` Methods

For `void` methods, **never use `expect(voidMethod())`**; instead, invoke the method during record and attach `andThrow(...)` via `expectLastCall()`.

~~~java
@Test
void luuNemLoiThiKhongGuiXacNhan()
        throws PaymentUnavailableException {
    expect(stock.available("SKU-7", 2))
        .andReturn(true)
        .once();
    expect(payment.charge("ORD-17", 100_000L))
        .andReturn(true)
        .once();

    // Void method called in RECORD.
    orders.save(storedOrder());

    // When this call happens during REPLAY, throw exception.
    expectLastCall()
        .andThrow(new StorageUnavailableException("Database down"))
        .once();

    // Do not record notifications.sendConfirmation(...).
    replayAll();

    StorageUnavailableException thrown = assertThrows(
        StorageUnavailableException.class,
        () -> service.checkout(command())
    );

    assertEquals("Database down", thrown.getMessage());
    verifyAll();
}
~~~

Expected behavior:

- `orders.save(...)` was **called once** while the service ran, and the mock threw the exception.
- Because sending happens after saving, `notifications.sendConfirmation(...)` **was not called**.
- `verifyAll()` checks all recorded expectations; an unexpected notification call would be rejected by the normal mock during replay.

**Do not conclude "no record exists in the database" from this test alone.** Mocks do not execute transactions, commits/rollbacks, or networking. A real repository can fail after the server has already processed the request. When you need proof of rollback, write an integration test at the database boundary.

### When the `void` Notification Throws an Error

If the service saves first and sends afterward, an error in the sender **does not undo** the already-invoked save expectation:

~~~java
@Test
void guiXacNhanNemLoiThiKhongTraConfirmed()
        throws PaymentUnavailableException {
    expect(stock.available("SKU-7", 2))
        .andReturn(true)
        .once();
    expect(payment.charge("ORD-17", 100_000L))
        .andReturn(true)
        .once();

    orders.save(storedOrder());
    expectLastCall().once();

    notifications.sendConfirmation("ORD-17");
    expectLastCall()
        .andThrow(new NotificationUnavailableException("Mail down"))
        .once();

    replayAll();

    NotificationUnavailableException thrown = assertThrows(
        NotificationUnavailableException.class,
        () -> service.checkout(command())
    );

    assertEquals("Mail down", thrown.getMessage());
    verifyAll();
}
~~~

This test protects that the error propagates on the right branch, but does not prove the system has retry or outbox support. If business rules require notifications to be *eventually delivered*, design and test a dedicated **delivery guarantee mechanism** instead of only mocking a void method and asserting an exception.

## 9. Standalone Example: Checked Exception on a `void` Method

A checked exception commonly appears on file, socket, or I/O library ports. To avoid turning the test into a test of the mock itself, let us create a real SUT:

~~~java
import java.io.IOException;
import java.util.Objects;

interface RemoteAuditPort {
    void append(String event) throws IOException;
}

final class AuditService {
    private final RemoteAuditPort audit;

    AuditService(RemoteAuditPort audit) {
        this.audit = Objects.requireNonNull(audit);
    }

    boolean recordEvent(String event) {
        try {
            audit.append(event);
            return true;
        } catch (IOException failure) {
            return false;
        }
    }
}
~~~

EasyMock + JUnit Jupiter test:

~~~java
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.io.IOException;
import org.junit.jupiter.api.Test;

class AuditServiceEasyMockTest {
    @Test
    void ghiAuditLoiIoThiTraFalse() throws IOException {
        RemoteAuditPort remote = createMock(RemoteAuditPort.class);
        AuditService service = new AuditService(remote);

        // RECORD: void method declaring throws IOException.
        remote.append("ORDER-17:CONFIRMED");
        expectLastCall()
            .andThrow(new IOException("Disk is full"))
            .once();

        replay(remote);

        // ACT/ASSERT: run real logic handling IOException.
        assertFalse(service.recordEvent("ORDER-17:CONFIRMED"));

        verify(remote);
    }
}
~~~

The example clearly distinguishes:

- `expectLastCall()` is used for `void` methods.
- `andThrow(new IOException(...))` simulates a **declared** checked exception.
- `assertFalse(...)` proves `AuditService` applies its business policy when I/O fails.
- `verify(remote)` proves the exact invocation occurred in the replay phase.

## 10. Call Counts: `once` and `times(n)`

In EasyMock, **cardinality is part of the expectation in the record phase**. If no count is specified on a regular expectation, the default usually requires **one call**; in business tests, adding `once()` can make intent clearer.

### Once

~~~java
expect(stock.available("SKU-7", 2))
    .andReturn(true)
    .once();

orders.save(storedOrder());
expectLastCall().once();
~~~

### Exact Multiple Calls

~~~java
expect(stock.available("SKU-7", 2))
    .andReturn(true)
    .times(2);

orders.save(storedOrder());
expectLastCall().times(2);
~~~

These two lines mean **matching calls are allowed/required exactly twice**, not "at most twice." If only one call occurs, `verify(...)` detects the shortfall; if a third call happens, EasyMock normal mocks can fail immediately on that call.

### Complete Test with Two Checkouts

In the `CheckoutServiceEasyMockTest` fixture from Section 5, the SUT holds no state, so we can invoke the same command twice to illustrate a contract of **two independent operations**:

~~~java
@Test
void haiYeuCauThanhCongThiMoiCongDuocGoiHaiLan()
        throws PaymentUnavailableException {
    expect(stock.available("SKU-7", 2))
        .andReturn(true)
        .times(2);

    expect(payment.charge("ORD-17", 100_000L))
        .andReturn(true)
        .times(2);

    orders.save(storedOrder());
    expectLastCall().times(2);

    notifications.sendConfirmation("ORD-17");
    expectLastCall().times(2);

    replayAll();

    CheckoutResult first = service.checkout(command());
    CheckoutResult second = service.checkout(command());

    CheckoutResult expected =
        new CheckoutResult("ORD-17", CheckoutStatus.CONFIRMED);

    assertEquals(expected, first);
    assertEquals(expected, second);

    verifyAll();
}
~~~

**Business note:** This is a **call-counting example**, not a recommendation to charge the same order ID twice in a real payment system. In production, payments often require an **idempotency key** and must prevent duplicate charges. When testing "one order is charged only once," design the service and expected interactions around deduplication policies rather than copying this counting exercise into production code.

Counting calls is only valuable when the count is an **important contract**. If a service switches from one batch query to two sub-queries without changing business results, a `times(2)` test without a business reason becomes brittle.

## 11. Call-Count Ranges: `times(min, max)`, `atLeastOnce`, `anyTimes`

EasyMock lets you express more flexible call counts when requirements do not demand an exact single number:

~~~java
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

interface MetricsPort {
    int sampleCount(String jobId);
}

MetricsPort metrics = createMock(MetricsPort.class);

// One or two calls are both accepted.
expect(metrics.sampleCount("JOB-7"))
    .andReturn(10)
    .times(1, 2);

replay(metrics);

// The real SUT may call once or twice per the contract.
// After the SUT finishes:
verify(metrics);
~~~

Options:

| API | Accepted Matching Calls | When Meaningful |
| --- | --- | --- |
| `once()` | Exactly 1. | A contractual save/write/send command. |
| `times(2)` | Exactly 2. | A business reason requires two calls. |
| `times(1, 3)` | From 1 to 3, inclusive. | A contract allows a bounded range. |
| `atLeastOnce()` | 1 or more. | Interaction is required without a fixed upper bound. |
| `anyTimes()` | 0 or more times. | Optional auxiliary interaction, not a success criterion. |

Example with a `void` method:

~~~java
interface AuditSink {
    void observe(String key);
}

AuditSink audit = createMock(AuditSink.class);

audit.observe("CHECKOUT");
expectLastCall().anyTimes();

replay(audit);

// The real SUT may call zero, one, or many times.
verify(audit);
~~~

**Distinction:** `anyTimes()` only permits an invocation if it happens; **it does not prove the invocation must happen**. If the requirement is "at least one audit event must be recorded," `atLeastOnce()` is more accurate.

Avoid configuring `anyTimes()` on ports that charge money, send emails, or update databases just to make tests fail less often: doing so can hide bugs that trigger side effects too many times. Likewise, do not use a wide range like `times(1, 100)` to mask flakiness in concurrent code; find out why the count varies.

## 12. When a Port Must Not Be Called: Expecting **Zero** Calls

A notable difference from Mockito: EasyMock mocks during replay **do not allow unrecorded interactions by default**. Thus, to test "no save, no send" when out of stock, we only record the **allowed** behavior on the inventory port:

~~~java
@Test
void hetHangThiKhongChargeKhongSaveKhongSend() {
    expect(stock.available("SKU-7", 2))
        .andReturn(false)
        .once();

    // No expectations on payment/orders/notifications.
    replayAll();

    CheckoutResult result = service.checkout(command());

    assertEquals(
        new CheckoutResult("ORD-17", CheckoutStatus.OUT_OF_STOCK),
        result
    );

    verifyAll();
}
~~~

If the SUT calls `payment.charge(...)`, `orders.save(...)`, or `notifications.sendConfirmation(...)`, EasyMock **normal mocks** throw `AssertionError` for an **unexpected invocation**. In this example, the test does not need Mockito's `verify(mock, never())` to express the same contract.

Pitfall to avoid: **do not use `createNiceMock(...)` and assume omitting expectations still forbids interactions.** Nice mocks permit unexpected calls and return default values, serving a different purpose; they can make "must not be called" tests pass falsely if proper checks are missing.

### Invalid Input Must Not Call Any External Port

~~~java
@Test
void inputSaiThiKhongGoiBatKyCongNgoaiNao() {
    replayAll();

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(
            new CheckoutCommand("ORD-17", "SKU-7", 0, 100_000L)
        )
    );

    verifyAll();
}
~~~

None of the four mocks have expectations. With normal mocks, any unexpected call is an error, so the test protects the boundary.

**Do not confuse this with calling `verifyAll()` before the SUT runs**: at that point no calls have happened yet; the test must run the Act step before verifying.

## 13. `createMock`, `createStrictMock`, and `createNiceMock`

EasyMock has mock types with different strictness levels:

| Type | Recorded Calls | Calls Outside Expectations | Call Ordering |
| --- | --- | --- | --- |
| `createMock(Port.class)` (normal mock) | Must meet required expectations and call counts. | Usually an error during replay. | Does not enforce strict order among normal expectations. |
| `createStrictMock(Port.class)` | Must meet expectations and call counts. | Is an error. | **Expected call order also matters.** |
| `createNiceMock(Port.class)` | Required expectations can still be verified. | Allows unexpected calls, returns default values. | Does not enforce strict order. |

Example creating a strict mock for a port with protocol ordering:

~~~java
import static org.easymock.EasyMock.createStrictMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

interface TransactionPort {
    void begin();
    void commit();
}

TransactionPort transaction =
    createStrictMock(TransactionPort.class);

transaction.begin();
expectLastCall().once();

transaction.commit();
expectLastCall().once();

replay(transaction);

// When real SUT calls transaction.begin() then commit():
verify(transaction);
~~~

`createStrictMock(...)` makes sense if **the sequence begin then commit** is part of the protocol. Do not enforce ordering on stock checks, metrics, or logging if business requirements do not care about order. When multiple mocks collaborate, verify whether **cross-mock ordering** is truly part of the contract or merely an implementation detail; individual strict mocks are not the default choice for testing an entire workflow.

### Why Is `createNiceMock(...)` Dangerous for Negative Paths?

~~~java
import static org.easymock.EasyMock.createNiceMock;

ConfirmationSender sender =
    createNiceMock(ConfirmationSender.class);

// If sendConfirmation(...) is not recorded,
// an unexpected send call can be silently swallowed.
~~~

If the goal is "payment declined → strictly do not send confirmation," use a **normal mock** or another explicit check rather than a nice mock just to avoid errors.

## 14. Matchers with EasyMock: Right Type and Right Scope

When exact arguments cannot be known upfront or only certain fields matter, EasyMock provides matchers such as `eq(...)`, `anyString()`, `anyInt()`, `anyObject(...)`, and custom matchers. Use **EasyMock matchers** in the record phase; do not mix `org.mockito.ArgumentMatchers` into EasyMock expectations.

Example:

~~~java
import static org.easymock.EasyMock.anyInt;
import static org.easymock.EasyMock.eq;
import static org.easymock.EasyMock.expect;

expect(stock.available(eq("SKU-7"), anyInt()))
    .andReturn(true)
    .once();
~~~

Here EasyMock records an expectation with matchers without calling a real inventory port.

### Do Not Mix Matchers and Literals in the Same Call

~~~java
// Violates matcher rules:
// expect(stock.available("SKU-7", anyInt())).andReturn(true);

// Use matchers for both arguments:
expect(stock.available(eq("SKU-7"), anyInt()))
    .andReturn(true);
~~~

Once a matcher is used, all arguments in the same call must follow EasyMock's matcher rules. This differs from normal Java object comparison; the literal `"SKU-7"` in the first example is not a matcher.

### Avoid Overly Broad Matchers That Hide Bugs

~~~java
// Do not use if the contract requires exact quantity 2:
expect(stock.available(anyString(), anyInt()))
    .andReturn(true);
~~~

If the SUT accidentally sends `quantity = 1` instead of `2`, the overly broad expectation still matches. When an argument is known, using concrete values is clearer.

### Overloads Are Resolved by Java at Compile Time

If an interface defines both `find(String)` and `find(UUID)`, a matcher like `anyString()` helps select the `String` overload. An insufficiently specific generic matcher can cause an ambiguous method call. EasyMock cannot "guess" test intent when Java code does not compile.

## 15. Common Mistakes with Exceptions, `void`, and Call Counts

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `expect(writer.save(...))` does not compile | `save` returns `void`. | Call `writer.save(...)` in record, then `expectLastCall()`. |
| Test calls SUT, mock reports it is still in record state | Forgot `replay(...)`. | Replay **all mocks** before Act. |
| `Unexpected method call` | SUT called unrecorded method/arguments, or exceeded count. | Check branches, arguments, injected mocks, and expectations. |
| `Verification failed` | Missing required call or minimum count not reached. | Check scenario and `once()/times(...)`; do not add fake calls to "make the count." |
| Invalid checked exception | `andThrow(...)` uses an exception not permitted by the method signature. | Use an exception matching `throws`, or redesign the contract. |
| `expectLastCall()` attached to the wrong method | Recorded multiple calls before configuring the last one. | Put `expectLastCall()` immediately after the `void` method to configure. |
| `assertThrows(...)` catches no exception | SUT caught the exception and returned a status. | Assert output per the SUT's contract; do not expect propagation. |
| "Did not send" test passes even though it sent | Used nice mock that swallowed unrecorded invocation. | Use normal mock for ports forbidden from being called. |
| Test only checks values directly from the mock | Never ran real SUT logic. | Construct SUT with the mocks, call SUT, and assert results. |
| Test fails due to unrelated ordering | Overuse of `createStrictMock`. | Use normal mock; enforce order only when required by the domain. |
| Test breaks when internal query count changes | Locked `times(n)` to an implementation detail. | Assert outputs; keep counts only with business meaning. |
| Test passes while real database/email adapter fails | I/O was replaced with mocks. | Add integration/contract tests at the real boundaries. |

Do not "fix" a failing test by converting every mock to `createNiceMock(...)` or putting `anyTimes()` on every method. That hides both **real business bugs** and broken test configurations.

## 16. Call-Count Granularity and Verification Strictness

The same service can have different count contracts across operations:

| Business Invariant | EasyMock Expression | Rationale |
| --- | --- | --- |
| Every confirmed order must be saved exactly once | `orders.save(order); expectLastCall().once()` | Duplicate writes can create duplicate records. |
| Declined payment must never send confirmation | Do not record sender call; use normal mock. | Any send call is forbidden. |
| Allow at most three retries | `expect(port.send(...)).andReturn(...).times(1, 3)` in a matching model. | Protects both retry cap and result. |
| Metrics may be updated any number of times | `expectLastCall().anyTimes()` if that is the desired protocol. | Avoid locking tests to internal metrics. |
| At least one audit event must occur | `expectLastCall().atLeastOnce()` | Interaction is required without a fixed upper bound. |
| Request must pass validation before I/O | Normal mocks with no expectations for I/O on invalid input. | Zero interactions allowed. |

If a requirement demands **different responses across successive calls**—for example, timeout on attempt 1 and success on attempt 2—declare explicit expectations per call using EasyMock's API and test the **retry policy** itself. Do not use `times(2)` with a single return value when the domain requires two different outcomes.

In asynchronous systems, invocations can occur after the Act step returns. EasyMock's `verify(...)` does not wait for background tasks to finish; you must **await an appropriate future/latch/completion signal** before verifying. Arbitrary `Thread.sleep(...)` calls do not prove all invocations have finished.

## 17. Exercise: Rewrite a Payment Scenario with EasyMock

Using the four ports of `CheckoutService` defined in Section 3, build a test suite covering these branches:

1. **Success:** stock available, payment returns `true`, save and confirmation occur **exactly once**.
2. **Out of stock:** stock returns `false`; payment, store, and sender are not called.
3. **Declined:** stock available, payment returns `false`; store and sender are not called.
4. **Gateway timeout:** `PaymentPort.charge(...)` throws `PaymentUnavailableException`; service returns `RETRY_REQUIRED`, no save/send.
5. **Save error:** `OrderStore.save(...)` (void) throws `StorageUnavailableException`; service propagates error, no send.
6. **Sender error:** save is called, then sender (void) throws `NotificationUnavailableException`; test must not conclude "not saved."
7. **Two calls:** use `times(2)` in a two-execution scenario to understand semantics; explain why this should not be applied literally to charging real money twice.
8. **Fix the test yourself:** change `ConfirmationSender` to a nice mock in the declined branch; describe the risk of missing an unexpected send call.
9. **Compare with Mockito:** rewrite one test using `when–thenReturn`, `doThrow(...).when(...)`, and `verify(..., times(1))`; point out what corresponds to record/replay/verify.

### Skeleton for a `void` Method Throwing an Error

~~~java
OrderStore orders = createMock(OrderStore.class);

StoredOrder expected = new StoredOrder(
    "ORD-17", "SKU-7", 2, 100_000L
);

// RECORD:
orders.save(expected);
expectLastCall()
    .andThrow(new StorageUnavailableException("Write failed"))
    .once();

// Add stock/payment expectations before replay.
// REPLAY all mocks.
// ACT with real CheckoutService.
// ASSERT exception propagates and ConfirmationSender is not called.
// VERIFY all mocks.
~~~

### Self-Check Questions for Reflection

- If you forget `replay(orders)`, in which phase does the error occur?
- If the SUT calls `orders.save(...)` twice when `once()` is expected, is it caught at replay or verify?
- If the SUT **never calls** `orders.save(...)`, what mechanism catches the missing expectation?
- Why does `expectLastCall().andThrow(...)` work for `void`, while `expect(voidMethod())` will not compile?
- When using `createNiceMock(...)`, is "not declaring an expectation" still enough to prove no email was sent?
- If the service catches a checked exception and returns `RETRY_REQUIRED`, should the test use `assertThrows` or `assertEquals(status)`?

These questions matter more than memorizing syntax mechanically: they force you to determine **which calls are contractual**, **when exceptions must appear**, and **which call counts are necessary**.

## 18. Checklist Before Finalizing an EasyMock Test

- **SUT:** Does it run the real service with mocks injected via constructor?
- **Record:** Were all allowed/required calls declared **before** `replay`?
- **Return:** Do value-returning methods use `expect(...).andReturn(...)` or `andThrow(...)` with matching types?
- **Void:** Are `void` methods recorded via direct calls followed by `expectLastCall()`?
- **Exception:** Are checked exceptions compatible with the method's `throws` clause? Does the SUT catch or propagate?
- **Count:** Do `once/times/min-max/atLeastOnce/anyTimes` reflect the contract rather than hiding bugs?
- **Replay:** Were **all mocks** replayed before the Act step?
- **Assert:** Do you check business results/exceptions observable by the caller?
- **Verify:** Did you verify all mocks after the workflow completed?
- **Negative path:** Are there zero expectations for forbidden ports, using normal mocks rather than nice mocks?
- **Strictness:** Did you avoid enforcing order when order is not part of the contract?
- **Matchers:** Are EasyMock matchers used in the right context and with the right types?
- **Isolation:** Does every test have fresh fixtures without sharing invocation history or mutable data?
- **Async:** If workers/futures exist, did you await completion signals instead of arbitrary `Thread.sleep`?
- **Boundary:** Do you recognize EasyMock only verifies Java calls, not transactions, HTTP protocols, or real delivery?
- **Maintainability:** Does the test prioritize business outcomes and critical side effects without locking every implementation detail?

**References:** [EasyMock User Guide](https://easymock.org/user-guide.html), [EasyMock API Documentation](https://easymock.org/api/), [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/), and [Mockito Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html). Cross-check APIs against your project's actual EasyMock/JUnit/Mockito versions; never migrate calls between libraries simply by swapping imports.

**Key Takeaways:** EasyMock uses the **record → replay → verify** cycle. For value-returning methods, declare `expect(methodCall).andReturn(...)` or `andThrow(...)`; for **`void`** methods, call the method in record and then use `expectLastCall().once()` or `andThrow(...)`. Constraints such as `once()`, `times(n)`, `atLeastOnce()`, and `anyTimes()` must be grounded in the **business contract**, not incidental counts in the implementation. Keep the SUT real, use normal mocks to catch forbidden interactions, and assert results before verifying; that makes Java unit tests trustworthy and resilient during refactoring.
