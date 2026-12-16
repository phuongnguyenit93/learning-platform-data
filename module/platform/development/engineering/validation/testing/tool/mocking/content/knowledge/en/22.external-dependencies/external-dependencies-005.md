# Mocking Payment Gateways and Simulating Business Outcomes

A payment service typically does not handle connections to banks or PSPs (*payment service providers*) itself. It sends a request to a **payment gateway**, receives a response, and decides whether to update the order status, send a receipt, or request reconciliation. In Java unit tests, we need to test **this business decision**, without sending real transactions externally.

Mockito lets you replace the payment gateway with a mock and control the outcomes: **approved**, **declined**, **pending**, **gateway unavailable**, or **unknown outcome**. Those outcomes are **not equivalent**. A timed-out transaction may already have been accepted by the gateway; calling again with a new key can cause duplicate charges. Therefore, tests must model the contract accurately rather than treating every exception as "payment failed."

> Lesson goal: **run the real service, mock the payment gateway at the I/O boundary, assert business outcomes, and verify side effects under the right conditions**. Do not mock in order to prove the bank actually collected money; that requires contract/integration tests and other operational safeguards.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Isolate the payment SDK/HTTP client behind a `PaymentGateway` interface so unit tests need no network.
2. Model `APPROVED`, `DECLINED`, `PENDING`, and infrastructure exceptions without conflating them.
3. Stub gateway responses with `when(...).thenReturn(...)` and `thenThrow(...)` in Mockito.
4. Write Java 17 + JUnit 5 unit tests verifying inputs, currency units, transaction IDs, and decline codes.
5. Precisely verify the payment request, including order ID, amount, currency, and **idempotency key**.
6. Verify sending a receipt **only after confirmed success**, never on declined, pending, or error branches.
7. Distinguish technical errors from returned business outcomes; recognize **unknown outcomes after timeouts**.
8. Understand the limits of mocks regarding idempotency, retries, webhooks, transactions, and distributed systems.
9. Use `ArgumentCaptor`, matchers, and `InOrder` deliberately, avoiding brittle tests.
10. Know when to use fakes, contract tests, or integration tests with a PSP sandbox instead of Mockito.

## 2. States That Must Not Be Equated

Define the **business semantics** before designing stubbing:

| Observed Gateway Result | Meaning | How the Service Should Handle It in the Example |
| --- | --- | --- |
| `APPROVED`, with transaction ID | The gateway confirms success for the operation | Record `PAID`, then request sending a success receipt |
| `DECLINED`, with reason code | The gateway returns an explicit rejection | Record `DECLINED`, **do not** send a paid receipt |
| `PENDING` | The gateway accepted the request, but no final result yet | Record `PENDING`, **do not** assume `PAID` |
| Connection failed and known request was not sent | Definitive connection failure | Propagate infrastructure error; retry behavior per contract |
| Timeout or lost connection **after it may have been sent** | **Unknown** whether money was charged | Do not record `PAID`/`DECLINED` based solely on timeout; needs lookup/reconciliation |
| Malformed response, missing transaction ID | Adapter contract violation | Fail fast or route to a designed error flow; do not send false confirmation |

In this lesson, `APPROVED` is the response after a **charge** request that the adapter contract confirms succeeded. If the real SDK uses an *authorize*-then-*capture* flow, an "authorized" status **does not automatically mean captured or settled**. Adapt the port and tests to the real workflow.

### Business Outcomes Differ from Technical Exceptions

Do not turn a normal payment decline into a "database unavailable" error; conversely, do not turn a network error into a business decline.

```text
DECLINED                  -> customer was not charged; final decision
PENDING                   -> no final decision yet; await update/reconciliation
GatewayUnavailable        -> dependency error; classify likelihood of having been sent
PaymentOutcomeUnknown     -> may already be processed; do not conclude charged or failed
APPROVED                  -> succeeded per the adapter's charge contract
```

This is why a test suite that only checks "returns true/false" is usually insufficient for payment logic.

## 3. Unit Test Boundary: Real SUT and Mocked Ports

```mermaid
flowchart LR
    T["JUnit 5 + Mockito"] --> S["REAL PaymentCheckoutService"]
    S --> G["PaymentGateway"]
    S --> O["OrderPaymentPort"]
    S --> R["PaidReceiptPort"]
    G -. "Unit test" .-> GM["Mockito mock"]
    O -. "Unit test" .-> OM["Mockito mock"]
    R -. "Unit test" .-> RM["Mockito mock"]
    G -. "Production" .-> GA["PaymentGatewayAdapter -> PSP"]
```

In this design:

- `PaymentCheckoutService` holds validation and decisions based on responses; **never mock the SUT**.
- `PaymentGateway` abstracts provider requests, responses, and errors.
- `OrderPaymentPort` is the boundary for updating order status.
- `PaidReceiptPort` is the boundary for notifying the customer of success.

Every port is an **interface** so tests can create mocks and production provides dedicated adapters. Mocking `PaymentGateway` proves only that the service **called the method** with the right parameters; it does not prove the PSP actually charged or refunded.

### Why Not Call a Static SDK Directly Inside the SUT?

Code like `ProviderSdk.charge(order, amount)` inside a method can force unit tests to use `mockStatic` and know the SDK's name. Extracting `PaymentGateway` via the constructor keeps the service independent of provider, mock maker, and SDK version. The production adapter can still call the static SDK, and that boundary is verified by separate tests.

## 4. Designing DTOs That Keep Currency and Idempotency Keys Explicit

The example uses **Java 17** and `record`:

```java
record CheckoutRequest(
        String orderId,
        String customerEmail,
        long amountMinor,
        String currency,
        String idempotencyKey) {
}

record ChargeCommand(
        String orderId,
        long amountMinor,
        String currency,
        String idempotencyKey) {
}

enum GatewayChargeStatus {
    APPROVED,
    DECLINED,
    PENDING
}

record GatewayChargeResult(
        GatewayChargeStatus status,
        String transactionId,
        String declineCode) {
}
```

**Currency units:** `amountMinor` is the smallest currency unit for the given **currency**. The example supports only `"VND"`, where `250_000L` represents **250,000 VND**. Other currencies can have different decimal places; never assume every `amountMinor` can be divided by 100. Avoid `double` for money calculations due to representation error.

**Idempotency key:** `idempotencyKey` must be stable for **the same logical payment operation**, even across policy-driven retries. Never generate a new key just because the previous HTTP request timed out. A key alone does not guarantee exactly-once execution: you also need PSP support for deduplication, key scope and TTL, and application-side state persistence rules.

### Avoid Card Data in Mocks

Orchestration unit tests should use order ID, amount, currency, transaction ID, and reason codes. Never put real card numbers, CVVs, access tokens, or secrets into fixtures or logs. When an adapter needs sensitive details, isolate that responsibility, use provider-approved sandbox/test data, and follow security requirements.

## 5. Interfaces and Service Outcomes

```java
interface PaymentGateway {
    GatewayChargeResult charge(ChargeCommand command);
}

interface OrderPaymentPort {
    void markPaid(String orderId, String transactionId);
    void markDeclined(String orderId, String declineCode);
    void markPending(String orderId);
}

interface PaidReceiptPort {
    void sendPaidReceipt(
            String customerEmail,
            String orderId,
            String transactionId);
}

enum CheckoutStatus {
    PAID,
    DECLINED,
    PENDING
}

record PaymentOutcome(
        CheckoutStatus status,
        String transactionId,
        String declineCode) {
}

final class GatewayUnavailableException extends RuntimeException {
    GatewayUnavailableException(String message) {
        super(message);
    }
}

final class PaymentOutcomeUnknownException extends RuntimeException {
    PaymentOutcomeUnknownException(String message) {
        super(message);
    }
}
```

`GatewayChargeStatus` is the **PSP's** outcome; `CheckoutStatus` is the status **returned by the service**. Separating the two enums allows the service to perform mapping per the contract. Many systems also have `REFUNDED`, `CANCELLED`, `AUTHORIZED`, or reconciliation statuses; this lesson intentionally limits to three outcomes to focus on mocking.

Distinguish the two exceptions used in the model:

- `GatewayUnavailableException`: the adapter knows it could not request processing in the modeled case. In a real system, classify this strictly only when there is evidence the PSP never accepted the request.
- `PaymentOutcomeUnknownException`: the adapter cannot conclude whether the PSP processed the request, such as a lost connection after sending the request.

If a library throws only a generic timeout exception, **the adapter must not guess the final outcome**. Error classification must rely on what the SDK/protocol can actually observe and the reconciliation policy.

## 6. Real Service: Validation, Charge, Status Update, and Receipt

```java
import java.util.Objects;

final class PaymentCheckoutService {
    private final PaymentGateway gateway;
    private final OrderPaymentPort orders;
    private final PaidReceiptPort receipts;

    PaymentCheckoutService(
            PaymentGateway gateway,
            OrderPaymentPort orders,
            PaidReceiptPort receipts) {
        this.gateway = Objects.requireNonNull(gateway);
        this.orders = Objects.requireNonNull(orders);
        this.receipts = Objects.requireNonNull(receipts);
    }

    PaymentOutcome pay(CheckoutRequest request) {
        validate(request);

        ChargeCommand command = new ChargeCommand(
                request.orderId(),
                request.amountMinor(),
                request.currency(),
                request.idempotencyKey());

        GatewayChargeResult result = gateway.charge(command);
        if (result == null || result.status() == null) {
            throw new IllegalStateException(
                    "Cổng thanh toán trả phản hồi không hợp lệ");
        }

        return switch (result.status()) {
            case APPROVED -> {
                String transactionId = result.transactionId();
                if (transactionId == null || transactionId.isBlank()) {
                    throw new IllegalStateException(
                            "Thiếu mã giao dịch thành công");
                }

                orders.markPaid(request.orderId(), transactionId);
                receipts.sendPaidReceipt(
                        request.customerEmail(),
                        request.orderId(),
                        transactionId);

                yield new PaymentOutcome(
                        CheckoutStatus.PAID, transactionId, null);
            }

            case DECLINED -> {
                String code = result.declineCode();
                if (code == null || code.isBlank()) {
                    throw new IllegalStateException(
                            "Thiếu mã lý do từ chối");
                }

                orders.markDeclined(request.orderId(), code);
                yield new PaymentOutcome(
                        CheckoutStatus.DECLINED, null, code);
            }

            case PENDING -> {
                orders.markPending(request.orderId());
                yield new PaymentOutcome(
                        CheckoutStatus.PENDING, null, null);
            }
        };
    }

    private void validate(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.customerEmail() == null
                || request.customerEmail().isBlank()
                || request.amountMinor() <= 0
                || !"VND".equals(request.currency())
                || request.idempotencyKey() == null
                || request.idempotencyKey().isBlank()) {
            throw new IllegalArgumentException(
                    "Yêu cầu thanh toán không hợp lệ");
        }
    }
}
```

### Contract of the Illustrative Version

1. **Validation runs before any port.** Invalid input must not trigger a payment request.
2. `ChargeCommand` contains the exact order ID, amount, currency, and idempotency key from the valid request.
3. `APPROVED` must have a transaction ID; then the service marks the order paid **before** requesting the receipt.
4. `DECLINED` requires a decline code and does not send a success receipt.
5. `PENDING` is recorded as processing, not treated as paid, and sends no receipt.
6. If the gateway throws an exception, the service **neither records a final status nor sends a receipt** in this call.
7. If the returned status is `null` or required data is missing, the service fails fast.

**Important limitation:** This is a **minimal synchronous orchestration** model. It does not yet handle distributed transactions, retries after disconnects, delayed callbacks/webhooks, database deduplication, or asynchronous email delivery. Do not use this code verbatim as a production payment system. Those concerns are analyzed later so tests are not misunderstood.

## 7. JUnit 5 and Mockito Setup

The tests use `MockitoExtension` to initialize mocks for the three ports. `PaymentCheckoutService` is always a **real instance**.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PaymentCheckoutServiceTest {
    @Mock PaymentGateway gateway;
    @Mock OrderPaymentPort orders;
    @Mock PaidReceiptPort receipts;

    PaymentCheckoutService service;

    @BeforeEach
    void setUp() {
        service = new PaymentCheckoutService(
                gateway, orders, receipts);
    }

    private CheckoutRequest validRequest() {
        return new CheckoutRequest(
                "O-7",
                "buyer@example.test",
                250_000L,
                "VND",
                "pay-O-7-v1");
    }

    private ChargeCommand validCommand() {
        return new ChargeCommand(
                "O-7",
                250_000L,
                "VND",
                "pay-O-7-v1");
    }

    // Tests in the following sections belong inside this class.
}
```

In real code, place the `@Test` methods shown from Section 8 onward **inside `PaymentCheckoutServiceTest`**. The static imports above serve all examples. Do not pre-stub in `@BeforeEach`: each scenario decides what the gateway returns to avoid unused stubbing on invalid input tests.

`@Mock` on interfaces is the right choice. There is no need for `@Spy` on a real SDK or `@InjectMocks` on the service here, as constructor injection already shows the three dependencies explicitly.

## 8. Scenario 1 — PSP Confirms APPROVED

This is the happy path: the PSP confirms the charge succeeded along with a transaction ID.

```java
@Test
void thanhToanThanhCongThiDanhDauPaidVaGuiBienNhan() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.APPROVED,
                    "TX-99",
                    null));

    PaymentOutcome actual = service.pay(validRequest());

    assertEquals(
            new PaymentOutcome(
                    CheckoutStatus.PAID, "TX-99", null),
            actual);
    verify(gateway).charge(validCommand());
    verify(orders).markPaid("O-7", "TX-99");
    verify(receipts).sendPaidReceipt(
            "buyer@example.test", "O-7", "TX-99");
}
```

**What the test protects:**

- The gateway receives the **exact** order ID, amount, currency, and idempotency key.
- The service returns `PAID` and the transaction ID from the response.
- The order is requested to be marked successful.
- The receipt is requested only with the right customer and transaction ID.

Because `ChargeCommand` is a `record`, Mockito compares values with `equals(...)`: `validCommand()` constructs a new instance yet still matches the command built by the service.

Do not replace `verify(gateway).charge(validCommand())` with `verify(gateway).charge(any())` if the goal is catching wrong amounts or newly generated idempotency keys. Overly broad matchers can keep tests green even when the contract is violated.

## 9. Scenario 2 — DECLINED Is a Business Outcome, Not a Technical Exception

The PSP may **decline a technically valid transaction** due to limits, policy, or other reasons. The adapter safely returns a decline code instead of throwing `GatewayUnavailableException`.

```java
@Test
void biTuChoiThiGhiDeclinedVaKhongGuiBienNhan() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.DECLINED,
                    null,
                    "DO_NOT_HONOR"));

    PaymentOutcome actual = service.pay(validRequest());

    assertEquals(
            new PaymentOutcome(
                    CheckoutStatus.DECLINED, null, "DO_NOT_HONOR"),
            actual);
    verify(gateway).charge(validCommand());
    verify(orders).markDeclined("O-7", "DO_NOT_HONOR");
    verifyNoInteractions(receipts);
}
```

Do not call `assertThrows(...)` in this test, because **the illustrative service contract returns a normal `DECLINED` outcome**. Another application might use a domain exception for declines; what matters is distinguishing an *explicit decline* from an *unknown outcome due to lost connectivity*.

Do not send a "paid" receipt on this branch. A real system might send a **separate failure notification**, but that is a different port and contract, and should not reuse `sendPaidReceipt(...)`.

## 10. Scenario 3 — PENDING Must Not Be Treated as Success

A request may be accepted yet processed via a queue, extra verification, or callback. In that case:

```java
@Test
void dangXuLyThiGhiPendingVaKhongGuiBienNhan() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.PENDING,
                    null,
                    null));

    PaymentOutcome actual = service.pay(validRequest());

    assertEquals(
            new PaymentOutcome(CheckoutStatus.PENDING, null, null),
            actual);
    verify(orders).markPending("O-7");
    verifyNoInteractions(receipts);
}
```

Crucially, **PENDING is neither DECLINED nor PAID**. A real system needs a path to the final state, such as verified webhooks, reconciliation API queries, or scheduled jobs per policy. This unit test only proves how the service handles the **immediate PENDING response**; it does not prove subsequent state updates work.

## 11. Scenario 4 — Invalid Input Must Be Blocked Before Charge

Never call the PSP with zero amount, missing email/order ID, unsupported currency, or blank idempotency key.

```java
static Stream<CheckoutRequest> invalidRequests() {
    return Stream.of(
            new CheckoutRequest(
                    "", "buyer@example.test", 250_000L,
                    "VND", "pay-O-7-v1"),
            new CheckoutRequest(
                    "O-7", "   ", 250_000L,
                    "VND", "pay-O-7-v1"),
            new CheckoutRequest(
                    "O-7", "buyer@example.test", 0L,
                    "VND", "pay-O-7-v1"),
            new CheckoutRequest(
                    "O-7", "buyer@example.test", -1L,
                    "VND", "pay-O-7-v1"),
            new CheckoutRequest(
                    "O-7", "buyer@example.test", 250_000L,
                    "USD", "pay-O-7-v1"),
            new CheckoutRequest(
                    "O-7", "buyer@example.test", 250_000L,
                    "VND", "")
    );
}

@ParameterizedTest
@MethodSource("invalidRequests")
void requestSaiThiKhongGoiBatKyPortNao(
        CheckoutRequest invalid) {
    assertThrows(IllegalArgumentException.class,
            () -> service.pay(invalid));

    verifyNoInteractions(gateway, orders, receipts);
}

@Test
void requestNullThiKhongGoiPortNao() {
    assertThrows(IllegalArgumentException.class,
            () -> service.pay(null));

    verifyNoInteractions(gateway, orders, receipts);
}
```

`verifyNoInteractions(...)` is a **real business constraint** on this branch: invalid data must not create PSP transactions or state/email side effects. Do not stub the payment gateway because the service must throw **before touching the gateway**.

**Validation limitation:** the example checks only that email is non-blank, not email format per system policy; currency supports only `VND` to keep currency units unambiguous. When production adds other currencies, update validation and corresponding tests; never silently assume `amountMinor` follows the same scaling rule across all currencies.

## 12. Scenario 5 — GatewayUnavailableException

Suppose the adapter knows **the request was never accepted by the PSP**, so it can classify the error as `GatewayUnavailableException`:

```java
@Test
void congKhongKhaDungThiKhongCapNhatTrangThaiHayGuiMail() {
    GatewayUnavailableException unavailable =
            new GatewayUnavailableException("Connection unavailable");
    when(gateway.charge(validCommand()))
            .thenThrow(unavailable);

    RuntimeException actual = assertThrows(
            GatewayUnavailableException.class,
            () -> service.pay(validRequest()));

    assertSame(unavailable, actual);
    verify(gateway).charge(validCommand());
    verifyNoInteractions(orders, receipts);
}
```

In the illustrative service, the exception is **propagated to the caller**. It does not mark the order declined and does not send a receipt. In a real system, the caller or a higher-level workflow must have a consistent error-handling policy.

Do not write `catch (Exception) { markDeclined(...); }` for every network error: a false decline could send a "failed" notice after the PSP already processed the charge.

## 13. Scenario 6 — Timeout with Unknown Outcome

This is the easiest scenario to overlook: the request may have reached the PSP and funds **may already have been debited**, yet the client received no response due to a timeout.

```java
@Test
void ketQuaKhongChacChanThiKhongTuKetLuanPaidHayDeclined() {
    PaymentOutcomeUnknownException unknown =
            new PaymentOutcomeUnknownException(
                    "Response lost after request was sent");
    when(gateway.charge(validCommand()))
            .thenThrow(unknown);

    assertSame(
            unknown,
            assertThrows(
                    PaymentOutcomeUnknownException.class,
                    () -> service.pay(validRequest())));

    verify(gateway).charge(validCommand());
    verifyNoInteractions(orders, receipts);
}
```

**No interaction with `orders` in this test** means only that the illustrative service **does not make an immediate final decision**. It does **not** mean the actual status at the PSP is "unpaid."

In production, another mechanism may record `UNKNOWN`/`RECONCILIATION_REQUIRED` in the DB, use the same idempotency key to query/reconcile, or receive signed webhooks to determine the final status. Those mechanisms should be modeled with dedicated ports and tested separately.

Never create a retry with a **new idempotency key** just because an exception was thrown. Follow the PSP's deduplication contract and uncertain-transaction handling rules.

## 14. Scenario 7 — Invalid PSP Response

Never declare payment successful if the adapter returns:

- `null` instead of `GatewayChargeResult`.
- `status == null`.
- `APPROVED` without a transaction ID.
- `DECLINED` without a decline code in the example contract.

```java
@Test
void approvedNhungKhongCoTransactionIdThiBaoLoi() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.APPROVED,
                    "",
                    null));

    assertThrows(IllegalStateException.class,
            () -> service.pay(validRequest()));

    verifyNoInteractions(orders, receipts);
}

@Test
void declinedKhongCoMaLyDoThiBaoLoi() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.DECLINED,
                    null,
                    null));

    assertThrows(IllegalStateException.class,
            () -> service.pay(validRequest()));

    verifyNoInteractions(orders, receipts);
}

@Test
void gatewayTraNullThiBaoLoiThayViKetLuanDeclined() {
    when(gateway.charge(validCommand()))
            .thenReturn(null);

    assertThrows(IllegalStateException.class,
            () -> service.pay(validRequest()));

    verifyNoInteractions(orders, receipts);
}
```

In a real system, a missing transaction ID even though the PSP says success may need to enter an **investigation/reconciliation flow** rather than merely throwing. This lesson uses `IllegalStateException` to clearly separate a **contract violation** from an explicit `DECLINED` outcome. Unit tests document the chosen policy; they do not decide payment policy for every business.

## 15. When Updating the Order Fails After a Successful Charge

A subtle failure occurs when the PSP confirms `APPROVED`, yet saving the order status fails. Example:

```java
@Test
void capNhatPaidLoiThiKhongGuiBienNhanNgay() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.APPROVED,
                    "TX-99",
                    null));

    doThrow(new IllegalStateException("Order DB unavailable"))
            .when(orders).markPaid("O-7", "TX-99");

    assertThrows(IllegalStateException.class,
            () -> service.pay(validRequest()));

    verify(gateway).charge(validCommand());
    verify(orders).markPaid("O-7", "TX-99");
    verifyNoInteractions(receipts);
}
```

This test confirms **no receipt is sent after the order update throws**, because the implementation calls `markPaid` before `sendPaidReceipt`. However, the PSP **may already have collected the funds**. Never use `assertThrows` to conclude the transaction did not happen and retry the charge with a new key.

In production, you must design to **restore consistency** when PSP and DB drift out of sync: idempotency, persisting payment intents, intermediate states, outboxes, reconciliation jobs, and appropriate compensating rules. Mockito unit tests do not guarantee atomicity across two systems.

## 16. When Should You Verify Order with `InOrder`?

The order **mark order paid before requesting a receipt** may be a contract worth protecting. In that case, on the `APPROVED` branch:

```java
@Test
void daGhiPaidRoiMoiGuiBienNhan() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.APPROVED,
                    "TX-99",
                    null));

    service.pay(validRequest());

    InOrder critical = inOrder(orders, receipts);
    critical.verify(orders).markPaid("O-7", "TX-99");
    critical.verify(receipts).sendPaidReceipt(
            "buyer@example.test", "O-7", "TX-99");
}
```

Verify only the **necessary relationship** between the two ports. If independent auditing and metrics are added later, do not drag them into an `InOrder` chain merely because source code currently invokes them in some order. Tests overly coupled to implementation details turn red on harmless refactorings.

**Limitation:** `InOrder` proves only that mock calls were recorded in order during a single test run. It does **not** prove the DB committed before the email reached the customer. Verifying actual commit/event ordering requires appropriate integration/architecture tests, such as an outbox.

## 17. `ArgumentCaptor`: Reading Exact Information Sent to the PSP

A payment command often has many fields. If you want to assert each field explicitly after the Act step, use `ArgumentCaptor<ChargeCommand>`:

```java
@Test
void captureLenhThanhToanVaKiemTraKhoaChongTrung() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.PENDING,
                    null,
                    null));

    service.pay(validRequest());

    ArgumentCaptor<ChargeCommand> commandCaptor =
            ArgumentCaptor.forClass(ChargeCommand.class);
    verify(gateway).charge(commandCaptor.capture());

    ChargeCommand sent = commandCaptor.getValue();
    assertEquals("O-7", sent.orderId());
    assertEquals(250_000L, sent.amountMinor());
    assertEquals("VND", sent.currency());
    assertEquals("pay-O-7-v1", sent.idempotencyKey());
}
```

A captor is especially helpful when a command is complex, carries metadata, or is normalized before sending. If `ChargeCommand` is a small record and an exact full match is needed, `verify(gateway).charge(validCommand())` is usually more concise.

**Using a captor does not make the PSP idempotent.** The test only ensures the service passed the right key. Whether the PSP ignores duplicate transactions, preserves state on retries, and honors key lifetimes must be tested at the adapter/contract level and system design level.

## 18. Idempotency: What Can Mocks Prove and Not Prove?

A customer double-clicking "Pay," or a system retrying after a timeout, can resend the same operation. The rule **never charge twice** typically requires both application-side and PSP-side measures:

1. Identify a stable **business payment operation** (e.g., order ID + payment version).
2. Reuse the same `idempotencyKey` for attempts belonging to **the same logical operation**.
3. The PSP/adapter must honor the corresponding idempotency contract; do not assume all providers share the same TTL, scope, or repeatable parameter rules.
4. The application must have a policy for updating state and handling delayed responses, retries, and duplicate webhooks.
5. Side effects like sending emails need their own deduplication (especially when asynchronous).

Simple test example of **passing the key**:

```java
verify(gateway).charge(new ChargeCommand(
        "O-7", 250_000L, "VND", "pay-O-7-v1"));
```

This is necessary, yet **not sufficient** to claim the application guarantees exactly-once charges. Two calls to `service.pay(...)` in the demo code will trigger **two gateway calls**, even with the same idempotency key; Mockito does not deduplicate repeated interactions. If business rules require calling the PSP at most once, add payment-state/locking/idempotency checks in the SUT or orchestration layer and test that behavior specifically.

### Retrying Is Not "Whenever an Error Happens, Call Again"

`GatewayUnavailableException` and `PaymentOutcomeUnknownException` require different policies depending on whether the request may have reached the PSP. A valid retry may reuse the same key and look up the transaction, but must rely on the **PSP contract and stored state**, never just `catch (Exception)` and re-charge immediately.

Do not simulate a retry with `thenReturn(APPROVED)` after `thenThrow(timeout)` while forgetting to ask: **might the first timeout already have charged?** Tests must reflect the idempotency/reconciliation strategy, not merely hit an expected code branch.

## 19. Real Adapter: Handling HTTP/SDK and Response Mapping

A production adapter can implement `PaymentGateway` and call a real SDK:

```java
final class ProviderPaymentAdapter implements PaymentGateway {
    private final ProviderClient client;

    ProviderPaymentAdapter(ProviderClient client) {
        this.client = java.util.Objects.requireNonNull(client);
    }

    @Override
    public GatewayChargeResult charge(ChargeCommand command) {
        ProviderResponse response = client.charge(
                command.orderId(),
                command.amountMinor(),
                command.currency(),
                command.idempotencyKey());

        // The conversion logic below only illustrates responsibility;
        // a real SDK must have matching types/classification rules.
        return mapProviderResponse(response);
    }

    private GatewayChargeResult mapProviderResponse(
            ProviderResponse response) {
        throw new UnsupportedOperationException(
                "Cần adapter cụ thể của PSP");
    }
}
```

`ProviderClient` and `ProviderResponse` are **hypothetical SDK types**, not a specific PSP's API. The snippet illustrates adapter responsibility, not runnable code: compiling it requires defining the two SDK types and `mapProviderResponse` logic.

A real adapter should:

- Map PSP response statuses to **APPROVED/DECLINED/PENDING** consistent with charge semantics.
- Map transport errors known to be unsent differently from errors with **unknown outcomes**.
- Pass the idempotency key per SDK standards.
- Protect sensitive data; never log tokens or card details.
- Configure timeouts and retries per the provider contract.
- Be **contract/integration** tested against a sandbox or appropriate infrastructure test double.

A unit test of `PaymentCheckoutService` **does not prove the adapter works properly**. It proves only that the service reacts properly to values the adapter is **assumed** to return.

## 20. Mock, Stub, Fake, Spy: Picking the Right Test Double

| Situation | Approach | Reason |
| --- | --- | --- |
| A charge returns `APPROVED` | Mockito `when(...).thenReturn(...)` | Small, fixed scenario |
| A charge returns `DECLINED` or `PENDING` | Intentional stubbing | Clear control of business branches |
| Gateway throws timeout/transport error | `thenThrow(...)` | Tests error paths without network dependency |
| Want to verify exact request sent to PSP | `verify(...)` or `ArgumentCaptor` | Verifies amount, currency, key |
| Multiple transactions with stateful/simulated idempotency keys | Narrow-contract in-memory fake | Easier to manage state than a long `Answer` |
| Testing real HTTP SDK | Contract/integration test | Mocks do not test serialization/auth/timeouts |
| Spying on a real network client | Usually **avoid** | Risks unintended I/O |

Mock and stub **are not necessarily two separate classes**: a Mockito mock configured with `thenReturn` is acting as a stub for the response. A stateful fake may be warranted if a test tracks multiple requests/keys, though the more complex a fake grows, the more easily it drifts from real PSP semantics.

## 21. Designing Test Data: Choosing Non-Overlapping Scenarios

| Input/Request | Gateway Mock | Expected Status | Order Port | Receipt Port |
| --- | --- | --- | --- | --- |
| Valid | `APPROVED, TX-99` | `PAID` | `markPaid` | Send exactly 1 receipt |
| Valid | `DECLINED, DO_NOT_HONOR` | `DECLINED` | `markDeclined` | None |
| Valid | `PENDING` | `PENDING` | `markPending` | None |
| Amount 0 | **Not called** | `IllegalArgumentException` | None | None |
| Unsupported currency | **Not called** | `IllegalArgumentException` | None | None |
| Blank idempotency key | **Not called** | `IllegalArgumentException` | None | None |
| Valid | `GatewayUnavailableException` | Exception | None | None |
| Valid | `PaymentOutcomeUnknownException` | Exception; needs reconciliation in larger systems | None in demo service | None |
| Valid | `APPROVED` missing transaction ID | `IllegalStateException` | None | None |
| Valid | `DECLINED` missing decline code | `IllegalStateException` | None | None |
| Valid | `null` | `IllegalStateException` | None | None |
| Valid | `APPROVED`, order write fails | Order write exception | `markPaid` attempted | None |

This matrix ensures **two distinct failure classes are not conflated**: invalid input is blocked before the port, while gateway failures happen **after the request is sent**. Forbidden side effects are verified accordingly.

Tests should fail if:

- The service sets `PAID` when the response is still `PENDING`.
- The service sends a receipt when the PSP declines or has no transaction ID.
- The service sends the wrong amount/currency or drops the idempotency key.
- The service converts a timeout into `DECLINED` despite an unknown outcome.
- The service calls the PSP with invalid data bypassing validation.

Tests **should not necessarily** fail when a developer renames an internal helper, restructures internal adapter DTOs while keeping the contract, or adds permitted independent metrics.

## 22. Common Mockito Mistakes in Payment Testing

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Service receives `null` from gateway despite stubbing | `ChargeCommand` mismatch: missing key/currency/amount | Check wanted/actual; stub the exact record and verify command |
| `APPROVED` test passes despite wrong amount | Broad `any(ChargeCommand.class)` stub without verifying command | Use literal record or captor |
| `UnnecessaryStubbingException` in invalid-input test | Gateway stubbed in `@BeforeEach`, yet service exits early | Move stub into the specific test |
| Test expects exception for `DECLINED` | Conflating business outcome with technical error | Assert `PaymentOutcome.DECLINED` per contract |
| Test uses `thenReturn(null)` to simulate DECLINED | Causes contract error instead of decline branch | Return `GatewayChargeResult(DECLINED, ...)` |
| Receipt sent on `PENDING` branch yet test misses it | Only asserts status, forgets side effects | `verifyNoInteractions(receipts)` |
| Test only verifies gateway without asserting `PaymentOutcome` | Fails to prove service mapped the status properly | Add `assertEquals(...)` |
| Test breaks when refactoring audit/metrics | `InOrder` or `verifyNoMoreInteractions` over-constrained | Verify only mandatory business order/behavior |
| `doThrow` not triggered when stubbing a `void` method | Method/args mismatch or SUT never reaches it | Check flow and use `verify(...)` |
| Timeout treated as payment declined | Missing unknown-outcome classification | Separate unknown status/reconciliation policy |
| Retry uses a new idempotency key | Generates a new UUID per attempt | Pick a key stable per payment operation |
| Unit tests pass, yet real PSP returns different status | Adapter mapping/SDK contract untested | Write contract/integration tests with sandbox |
| Tests fail intermittently when hitting network sandbox | Unit tests hitting real infrastructure | Mock ports; move SDK tests to integration suite |

**Diagnostic tip:** before adding `any()` matchers to make a test green, inspect the **non-sensitive** fields of `ChargeCommand`. A wrong amount `250,000 -> 25,000` or a different key is a serious bug, not a minor stubbing issue.

## 23. Limitations: Webhooks, Reconciliation, Idempotency, and Distributed Transactions

Mockito unit tests are very helpful, yet **cannot prove alone**:

1. That the PSP recorded **exactly one** real transaction.
2. That a timed-out request was not charged twice.
3. That delayed, duplicate, or out-of-order webhooks are handled safely.
4. That email events are delivered once across DB commits and worker retries.
5. That the adapter serializes `amountMinor`/currency and idempotency headers in the PSP's exact format.
6. That credentials and webhook signatures are verified accurately.
7. What final amount settled, or whether refunds/chargebacks occurred.

A multi-layered test plan:

```mermaid
flowchart TD
    U["Unit test PaymentCheckoutService + Mockito"] --> C["Contract test PaymentGatewayAdapter"]
    C --> I["Integration test with sandbox / test PSP"]
    I --> E["Workflow test: webhook, retry, outbox, reconciliation"]
```

- **Unit tests:** test business logic branches when the adapter returns the described statuses or exceptions.
- **Contract tests:** test the adapter's command/response/exception conversions against the SDK or controlled HTTP stubs.
- **Integration tests:** test interaction with the PSP sandbox, auth, serialization, callbacks, connectivity, and infrastructure errors.
- **Workflow/system tests:** test idempotency, out-of-order webhooks, delayed responses, retry handling, and state consistency.

In payment systems, the gap between "there was a `verify(gateway).charge(...)` call" and "the customer was actually charged once" is huge. Never use unit tests to assert properties that only an integration environment and proper state design can prove.

## 24. Practice Exercise: Event Ticket Payment Gateway

Given a ticketing service with interfaces:

```java
record TicketPaymentCommand(
        String bookingId,
        long amountVnd,
        String idempotencyKey) {
}

enum TicketGatewayStatus {
    ACCEPTED,
    REJECTED,
    WAITING
}

record TicketGatewayResult(
        TicketGatewayStatus status,
        String transactionId,
        String reasonCode) {
}

interface TicketPaymentGateway {
    TicketGatewayResult charge(TicketPaymentCommand command);
}

interface TicketBookingPort {
    void markPaid(String bookingId, String transactionId);
    void markRejected(String bookingId, String code);
    void markWaiting(String bookingId);
}

interface TicketIssuer {
    void issue(String bookingId);
}
```

Design `TicketCheckoutService` taking the three ports via constructor, rejecting blank `bookingId`, non-positive amount, and blank idempotency key. Exercise contract:

- `ACCEPTED` with transaction ID → `markPaid` then `issue` once, returning a success status.
- `REJECTED` with reason code → `markRejected`, do not issue ticket.
- `WAITING` → `markWaiting`, do not issue ticket.
- Gateway throws `PaymentOutcomeUnknownException` → do not mark rejected/paid; do not issue ticket; real systems require reconciliation.
- `ACCEPTED` missing transaction ID → report contract error and do not issue ticket.

### Required Tests

1. **Success:** stub `ACCEPTED/TX-55`, assert the result, and verify `charge` receives the exact booking ID, amount, and key.
2. **Rejected:** stub `REJECTED/DO_NOT_HONOR`, verify `markRejected` and `verifyNoInteractions(ticketIssuer)`.
3. **Pending/waiting:** stub `WAITING`, assert non-final status and no ticket issued.
4. **Invalid input:** `@ParameterizedTest` with amount `0`, negative amount, whitespace-only booking ID, blank key; verify no interactions with any port.
5. **Gateway timeout with unknown outcome:** `thenThrow(new PaymentOutcomeUnknownException(...))`, verify no ticket issued and not marked rejected.
6. **Response missing transaction ID:** assert error; no ticket issued.
7. **`markPaid` failure:** use `doThrow(...)` on the booking update port; verify no ticket issued and explain the risk that money may already have been collected.
8. **Captor:** capture `TicketPaymentCommand`, assert the key value is stable and contains no card data.
9. **Critical order:** use `InOrder` to verify `markPaid` precedes `issue`.
10. **Self-assessment:** point out which tests stay green if the PSP changes while `TicketPaymentGateway` remains unchanged, and which tests must be written specifically for the new adapter.

### Self-Check Questions

- Why does `DECLINED` not necessarily have to be modeled as an exception?
- Why does a timeout not mean "transaction failed"?
- What distinguishes `PENDING` from `APPROVED`?
- Why use `long amountMinor` instead of `double amount`?
- What does `verify(gateway).charge(command)` prove, and what does it **not** prove?
- Does retrying with the same idempotency key guarantee exactly-once across all PSPs?
- Why must tests verify that no receipt or ticket is issued on the pending branch?
- When should you use `ArgumentCaptor` instead of comparing an entire `record`?

## 25. Checklist Before Adding Payment Gateway Unit Tests to the Suite

1. Is the **real SUT** being called, or did you accidentally mock the service itself?
2. Are **I/O ports** injected via constructor instead of calling static SDKs or creating clients internally?
3. Do **APPROVED, DECLINED, PENDING** have separate tests?
4. Are **invalid inputs** blocked before calling the PSP?
5. Do tests assert the **exact `amountMinor` and currency** with `verify`/Captor?
6. Do tests protect an **accurate idempotency key stable per logical operation**?
7. Does **APPROVED require a transaction ID**, and is the decline code checked per contract?
8. Is **no receipt/ticket issued** on declined, pending, and unknown-outcome branches?
9. If **updating the order fails after a successful charge**, do tests and operational design account for reconciliation?
10. Do tests use **sensible strict stubbing**, rather than stubbing every branch up front and enabling global leniency?
11. Does `InOrder` lock down only mandatory business ordering?
12. Are **real PSP, webhook, idempotency, retry, and security** properties covered by a dedicated integration/contract test plan?

When a line is unclear, clarify the gateway/adapter contract and order state rules before expanding Mockito stubbing. Adding more mocks cannot substitute for a coherent design.

## 26. Summary

**Mock payment gateways to test business decisions, not to pretend you are testing real bank transactions.** An injected `PaymentGateway` lets unit tests control `APPROVED`, `DECLINED`, `PENDING`, connection failures, and uncertain outcomes. On the **real service**, assert `PaymentOutcome`, verify requests carry the right amount/currency/idempotency key, and verify permitted side effects.

Three principles to remember: **do not treat timeouts as declines**, **do not issue receipts without confirmed success**, and **never default to retrying with a new key when the outcome is unknown**. Mockito catches orchestration bugs; contract/integration tests along with idempotency, outbox, reconciliation, and webhook designs protect the full payment lifecycle in real production systems.
