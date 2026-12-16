# Updating Tests When Internal Structure Changes While Preserving Public Behavior

A genuine **refactor** changes how code is organized without **intentionally altering the behavior observable by callers or dependent components**. You may move validation into its own class, merge helpers, extract a mapper, introduce caching, change an internal calculation, or move a processing step into a pure collaborator. When that happens, good unit tests should stay green as long as the contract holds; tests should turn red only when there is a real deviation in outcomes, exceptions, or business side effects.

In Java projects using Mockito, the usual reason tests fail after refactoring is **tests coupled too tightly to structure**: verifying every call, stubbing private helpers of the SUT, enforcing unimportant query counts, or calling `verifyNoMoreInteractions(...)` on metrics/caches too. Yet the opposite extreme is equally dangerous: dropping all interaction verification allows a service to **send two payment charges, charge the wrong account, or emit a notification when declined** while a test checking only return values stays green.

This lesson belongs to the **Refactoring and Maintenance** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, where we practice using mocks, stubs, fakes, spies, argument matchers, `verify`, and `ArgumentCaptor` to isolate dependencies in JUnit 5 and Mockito. The goal is knowing **which parts of a test must stay intact and which parts may change when internal structure changes**, while preserving bug-detection power without making tests brittle under refactoring.

## 1. Defining "Public Behavior" Before Editing Tests

**Public behavior** in this lesson is not limited to a Java method's return value. It also includes whatever is observable **across the business boundary** that the service commits to:

| Component | Example Behavior to Preserve | Free to Change If Not Part of Contract? |
| --- | --- | --- |
| **Return value** | Returns `PAID` with transaction reference on successful payment | No |
| **Exception** | Invalid input throws `IllegalArgumentException` before charging | No |
| **Side-effect command** | Sends exactly one `charge` with the exact customer, order, and amount | No |
| **Negative behavior** | Never charges when unauthorized; never emits event after payment failure | No |
| **Mandatory business ordering** | Emits `PaidEvent` only after payment gateway accepts | No |
| **Private helpers** | Renaming/extracting/merging validation and mapping | Yes |
| **Code organization details** | Constructors of pure helpers, number of private methods | Yes |
| **Unbounded read-only lookups** | Caching or batching queries to optimize | Usually yes |
| **Extensible telemetry** | Adding permitted latency/tracing metrics | Yes if not part of this test's contract |

In real systems, a metric **may also** belong to an operational/SLO or compliance contract; in that case, separate tests should protect that metric. In this example, we **explicitly specify** that `MetricsPort` only holds telemetry outside the business API of `checkout`, so payment tests do not lock down metric call counts.

An easy principle to remember: **test stability is measured against the contract, not against how many lines of code stay unchanged**.

## 2. What Does a Brittle Test Look Like?

Suppose a test asserts:

```java
verify(permissions).canPay("C-7");
verify(payments).charge(expectedCharge);
verify(events).emit(expectedEvent);
verify(metrics).increment("checkout.paid");
verifyNoMoreInteractions(permissions, payments, events, metrics);
```

If a valid metric `checkout.validated` is added, the test can fail at `verifyNoMoreInteractions(metrics)` even though **the customer was still charged once and the event was still right**. If the service introduces a cache to avoid calling a read port repeatedly, a test locking down read counts can also turn red needlessly.

Conversely, the following test is **too weak**:

```java
assertEquals(CheckoutStatus.PAID,
             service.checkout(request).status());
```

If a buggy implementation calls the payment gateway twice and still returns `PAID`, this assertion may miss the bug. A minimal set of tests is needed covering: outcome, payment port arguments, command invocation counts, and forbidden behavior on invalid branches.

**The target balance:** do not drop verification, **choose the right verification backed by a business reason**.

## 3. Establishing a Shared Contract for a Running Example

We use a checkout service accepting VND payment requests with these illustrative rules:

1. Order ID and customer ID must be present; integer VND amount must be greater than 0 and must not exceed **50,000,000 VND** per transaction in this lesson.
2. Invalid input must be rejected **before** checking permissions, calling payment, or emitting events.
3. If `PermissionPort.canPay(customerId)` returns `false`, outcome is `DECLINED`; do not call the payment gateway and do not emit `PaidEvent`.
4. If permitted, the service calls `PaymentPort.charge(...)` **exactly once** with the exact IDs/amount.
5. If the provider declines, outcome is `DECLINED`; do not emit a paid event.
6. If the provider accepts, outcome is `PAID` with the transaction reference, and **one** `PaidEvent` is emitted with the exact order ID/transaction reference.
7. If the payment port throws an exception, the exception propagates out and **no `PaidEvent` is emitted**.
8. Emitting additional metrics is allowed to change; do not automatically treat metric counts as a business contract.

The 50-million limit is purely an **example assumption**, not banking regulatory information. `long amountVnd` represents whole VND amounts and avoids `double` precision errors.

```mermaid
flowchart TD
    A["CheckoutRequest"] --> B{"Valid input?"}
    B -- "No" --> C["IllegalArgumentException"]
    C --> D["No business ports called"]
    B -- "Yes" --> E["PermissionPort.canPay"]
    E --> F{"Permitted?"}
    F -- "No" --> G["DECLINED; no charge/emit"]
    F -- "Yes" --> H["PaymentPort.charge once"]
    H --> I{"Provider accepts?"}
    I -- "No" --> J["DECLINED; no emit"]
    I -- "Yes" --> K["PaidEventPort.emit once"]
    K --> L["PAID + providerId"]
```

This is the **testable contract**: implementations both before and after refactoring must satisfy the same diagram.

## 4. Models and Ports Used by Both Versions

The types below are declared **once** in the exercise package and have no Mockito dependencies. We use Java 17 `record` types to keep DTOs immutable across their declared fields.

```java
enum CheckoutStatus {
    PAID, DECLINED
}

record CheckoutRequest(
    String orderId,
    String customerId,
    long amountVnd
) {}

record ChargeInstruction(
    String orderId,
    String customerId,
    long amountVnd
) {}

record ChargeReceipt(
    boolean accepted,
    String providerId
) {}

record PaidEvent(
    String orderId,
    String providerId
) {}

record CheckoutResult(
    CheckoutStatus status,
    String reference
) {}

interface PermissionPort {
    boolean canPay(String customerId);
}

interface PaymentPort {
    ChargeReceipt charge(ChargeInstruction instruction);
}

interface PaidEventPort {
    void emit(PaidEvent event);
}

interface MetricsPort {
    void increment(String key);
}

interface CheckoutUseCase {
    CheckoutResult checkout(CheckoutRequest request);
}
```

`PermissionPort` is a **read/decision** port; `PaymentPort` and `PaidEventPort` are **side-effect** ports. In unit tests, we mock all three plus `MetricsPort`. No real money or real events are sent from tests.

A `ChargeReceipt(true, "TX-900")` in a unit test only represents a **fake port** returning an accepted response; it does not prove a real-world bank committed the transaction. Atomicity with databases/brokers, retries/idempotency, and real-world delivery must be verified at the appropriate layer.

## 5. Before Refactor: Every Step Lives Inside `CheckoutService`

Here is the initial version. It is fairly long because it keeps validation and mapping directly inside one method, yet the contract is clear:

```java
import java.util.Objects;

final class CheckoutService implements CheckoutUseCase {
    static final long MAX_AMOUNT_VND = 50_000_000L;

    private final PermissionPort permissions;
    private final PaymentPort payments;
    private final PaidEventPort events;
    private final MetricsPort metrics;

    CheckoutService(
        PermissionPort permissions,
        PaymentPort payments,
        PaidEventPort events,
        MetricsPort metrics
    ) {
        this.permissions = Objects.requireNonNull(permissions);
        this.payments = Objects.requireNonNull(payments);
        this.events = Objects.requireNonNull(events);
        this.metrics = Objects.requireNonNull(metrics);
    }

    @Override
    public CheckoutResult checkout(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.amountVnd() <= 0
                || request.amountVnd() > MAX_AMOUNT_VND) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        if (!permissions.canPay(request.customerId())) {
            metrics.increment("checkout.denied");
            return new CheckoutResult(CheckoutStatus.DECLINED, null);
        }

        ChargeInstruction instruction = new ChargeInstruction(
            request.orderId(), request.customerId(), request.amountVnd());

        ChargeReceipt receipt = payments.charge(instruction);
        if (receipt == null) {
            throw new IllegalStateException("Missing payment receipt");
        }
        if (!receipt.accepted()) {
            metrics.increment("checkout.declined");
            return new CheckoutResult(CheckoutStatus.DECLINED, null);
        }

        events.emit(new PaidEvent(
            request.orderId(), receipt.providerId()));
        metrics.increment("checkout.paid");
        return new CheckoutResult(
            CheckoutStatus.PAID, receipt.providerId());
    }
}
```

The good point in this version is that **dependencies are injected via the constructor**; we can isolate external boundaries with Mockito. The maintainability issue is that `checkout` is doing too much. As validation conditions, command formatting, or event creation grow, the method gets longer.

A reasonable refactor moves **pure logic** into small helpers while preserving `CheckoutUseCase.checkout(...)`, return types, public exceptions, and payment/event boundaries.

## 6. An Old Test That Breaks Easily Even When the SUT Is Still Right

The example below assumes the test already instantiated the SUT and called `checkout` successfully:

```java
// Each call may be true, yet this whole assertion set is too tight.
verify(permissions).canPay("C-7");
verify(payments).charge(
    new ChargeInstruction("O-42", "C-7", 4_000L));
verify(events).emit(new PaidEvent("O-42", "TX-900"));
verify(metrics).increment("checkout.paid");
verifyNoMoreInteractions(
    permissions, payments, events, metrics);
```

Consequences:

- If a metric `checkout.validated` is added before checking permission, `verifyNoMoreInteractions(metrics)` fails.
- If a refactoring path adds a permitted read lookup, assertions over all interactions can fail.
- If a private helper is added and a test spies/verifies that helper, the test can also fail despite unchanged public behavior.

**Fair observation:** `verify(payments).charge(expected)` and `verify(events).emit(expected)` carry real value, yet **only check invocations matching `expected`**. If the SUT sends an extra command with a different payload, they might not catch it. Instead of sweeping every interaction on every mock, verify the **total count of dangerous commands per method** and use a captor to inspect contents.

`verifyNoMoreInteractions(...)` is not always wrong. It can be very appropriate when a contract specifies a narrow protocol port allowing only a closed set of commands. The mistake is **using it as the default closing line for every test**, including metrics and auxiliary queries permitted to change.

## 7. After Refactor: Extracting Pure Helpers While Preserving Public API

The new version keeps the `CheckoutService` class, the four-port constructor as before, the `checkout(CheckoutRequest)` method, and all key outcomes intact. We add three pure helpers: `CheckoutGuard`, `ChargeMapper`, and `PaidEventFactory`.

**Read the two blocks in sections 5 and 7 as two alternative versions of the same production file**, without copying both `CheckoutService` classes into the same package simultaneously.

```java
final class CheckoutGuard {
    static final long MAX_AMOUNT_VND = 50_000_000L;

    void requireValid(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.amountVnd() <= 0
                || request.amountVnd() > MAX_AMOUNT_VND) {
            throw new IllegalArgumentException("Invalid checkout request");
        }
    }
}

final class ChargeMapper {
    ChargeInstruction from(CheckoutRequest request) {
        return new ChargeInstruction(
            request.orderId(),
            request.customerId(),
            request.amountVnd()
        );
    }
}

final class PaidEventFactory {
    PaidEvent accepted(CheckoutRequest request, ChargeReceipt receipt) {
        return new PaidEvent(request.orderId(), receipt.providerId());
    }
}
```

```java
import java.util.Objects;

final class CheckoutService implements CheckoutUseCase {
    private final PermissionPort permissions;
    private final PaymentPort payments;
    private final PaidEventPort events;
    private final MetricsPort metrics;

    // Pure helpers are instantiated for real, NOT mocked in unit tests.
    private final CheckoutGuard guard = new CheckoutGuard();
    private final ChargeMapper mapper = new ChargeMapper();
    private final PaidEventFactory eventFactory = new PaidEventFactory();

    CheckoutService(
        PermissionPort permissions,
        PaymentPort payments,
        PaidEventPort events,
        MetricsPort metrics
    ) {
        this.permissions = Objects.requireNonNull(permissions);
        this.payments = Objects.requireNonNull(payments);
        this.events = Objects.requireNonNull(events);
        this.metrics = Objects.requireNonNull(metrics);
    }

    @Override
    public CheckoutResult checkout(CheckoutRequest request) {
        guard.requireValid(request);

        // Additional telemetry, does NOT change this example's payment contract.
        metrics.increment("checkout.validated");

        if (!permissions.canPay(request.customerId())) {
            metrics.increment("checkout.denied");
            return new CheckoutResult(CheckoutStatus.DECLINED, null);
        }

        ChargeReceipt receipt = payments.charge(mapper.from(request));
        if (receipt == null) {
            throw new IllegalStateException("Missing payment receipt");
        }
        if (!receipt.accepted()) {
            metrics.increment("checkout.declined");
            return new CheckoutResult(CheckoutStatus.DECLINED, null);
        }

        events.emit(eventFactory.accepted(request, receipt));
        metrics.increment("checkout.paid");
        return new CheckoutResult(
            CheckoutStatus.PAID, receipt.providerId());
    }
}
```

Observable change at the telemetry layer: the new version adds metric `checkout.validated` **after validation passes**. We have already stated metrics may be extended and are not part of the business contract of these payment tests. Invariants to keep:

- Invalid input still throws `IllegalArgumentException` before permission/payment/event.
- Denied permission still triggers no charge/event.
- Exact IDs/amount are still sent to `PaymentPort` exactly once.
- Declined/erroneous receipt still emits no `PaidEvent`.
- Accepted receipt still emits one event and returns the transaction reference.

**No assertions in the contract unit tests need editing** merely because `CheckoutGuard`/`ChargeMapper`/`PaidEventFactory` appeared. That is a healthy sign: tests are anchored to real outcomes rather than forcing internals to live inside one method.

## 8. One JUnit 5 + Mockito Suite Working Both Before and After

We create mocks **only for external ports**; do not create `@Mock CheckoutGuard` or `@Spy CheckoutService`.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceContractTest {
    @Mock PermissionPort permissions;
    @Mock PaymentPort payments;
    @Mock PaidEventPort events;
    @Mock MetricsPort metrics;

    CheckoutService service;

    @BeforeEach
    void createSut() {
        service = new CheckoutService(
            permissions, payments, events, metrics);
    }

    // The @Test methods in the following sections belong in this class.
}
```

Use `@BeforeEach` strictly to **create the SUT and dependencies**, not to stub all branches in a shared fixture. With `MockitoExtension`, `@Mock` annotations are processed by the extension; do not simultaneously call `MockitoAnnotations.openMocks(this)`.

**Verification condition:** run the same test suite against the old implementation in section 5, then swap in the new implementation in section 7 and run again. We do not claim a build was run in this document; the examples illustrate test structures you can practice in an appropriate Java project.

## 9. Happy Path: Checking Outcome, Total Charge Count, and Event Contents

The most important test catches both sending wrong data and **duplicate charges with different payloads**. It does not verify metrics or pure helpers.

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

// Add this method to CheckoutServiceContractTest.
@Test
void paidCheckoutChargesOnceAndEmitsOneCorrectEvent() {
    when(permissions.canPay("C-7")).thenReturn(true);
    when(payments.charge(any(ChargeInstruction.class)))
        .thenReturn(new ChargeReceipt(true, "TX-900"));

    CheckoutResult result = service.checkout(
        new CheckoutRequest("O-42", "C-7", 4_000L));

    assertEquals(
        new CheckoutResult(CheckoutStatus.PAID, "TX-900"),
        result
    );

    ArgumentCaptor<ChargeInstruction> charges =
        ArgumentCaptor.forClass(ChargeInstruction.class);
    verify(payments, times(1)).charge(charges.capture());

    ChargeInstruction instruction = charges.getValue();
    assertEquals("O-42", instruction.orderId());
    assertEquals("C-7", instruction.customerId());
    assertEquals(4_000L, instruction.amountVnd());

    ArgumentCaptor<PaidEvent> emitted =
        ArgumentCaptor.forClass(PaidEvent.class);
    verify(events, times(1)).emit(emitted.capture());
    assertEquals(
        new PaidEvent("O-42", "TX-900"),
        emitted.getValue()
    );
}
```

Why not just write `verify(payments).charge(eq(expected))`? Because one valid call **plus** one unintended extra call would still satisfy a verification matching one `expected`. Using `times(1)` across **the whole method** with a captor guards the count regardless of payload, then asserts the real contents.

The Mockito `PaymentPort` mock isolates the bank; the `PaidEventPort` mock isolates the broker/notifier. The test only verifies the SUT **issued** the right commands—not that external systems actually settled payment or delivered the event.

**No need for `verifyNoMoreInteractions(permissions, payments, events, metrics)`.** Here charge count and event count are already constrained; adding a new metric is not a checkout contract bug.

## 10. Denied Branch: Verifying Forbidden Behavior

When `permission = false`, permission must be checked, yet **no charge or event emission may occur**.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Add to CheckoutServiceContractTest.
@Test
void deniedPermissionNeverChargesOrPublishes() {
    when(permissions.canPay("C-7")).thenReturn(false);

    CheckoutResult result = service.checkout(
        new CheckoutRequest("O-42", "C-7", 4_000L));

    assertEquals(
        new CheckoutResult(CheckoutStatus.DECLINED, null),
        result
    );
    verifyNoInteractions(payments, events);
}
```

**Do not write** `verifyNoInteractions(permissions, payments, events, metrics)`: permission had to be read to decide, and metrics are allowed to run. Changing how telemetry is collected or extracting a validator does not invalidate this test.

This is a **right and necessary** negative verification, unlike the habit of verifying every call: if a refactor accidentally makes the service charge before checking permission, the test must turn red.

## 11. Invalid Input: Never Consulting Business Ports

When the request is invalid upfront, the service already has enough data to throw an exception. No need to stub `permissions`.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

// Add to CheckoutServiceContractTest.
@Test
void invalidAmountIsRejectedBeforeBusinessPorts() {
    CheckoutRequest invalid =
        new CheckoutRequest("O-42", "C-7", 0L);

    assertThrows(IllegalArgumentException.class,
        () -> service.checkout(invalid));

    verifyNoInteractions(permissions, payments, events);
}
```

Why not check `metrics`? In the illustrative SUT, invalid requests emit no metrics; yet this test group only commits to not touching **business ports**. If product policy requires emitting *no* telemetry whatsoever on invalid input, that must be stated and tested explicitly as a contract.

A refactor moving `validate` into another helper **requires no test change**: what the test protects is **rejecting before forbidden I/O**, not the private method name performing validation.

## 12. Provider Declines or Throws: Preserving Failure Contracts

With `ChargeReceipt(false, ...)`, the service must not claim payment succeeded and must not emit `PaidEvent`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Add to CheckoutServiceContractTest.
@Test
void rejectedChargeDoesNotEmitPaidEvent() {
    when(permissions.canPay("C-7")).thenReturn(true);
    when(payments.charge(any(ChargeInstruction.class)))
        .thenReturn(new ChargeReceipt(false, "TX-DECLINED"));

    CheckoutResult result = service.checkout(
        new CheckoutRequest("O-42", "C-7", 4_000L));

    assertEquals(
        new CheckoutResult(CheckoutStatus.DECLINED, null),
        result
    );
    verifyNoInteractions(events);
}
```

When the dependency violates its contract by returning `null`, both illustrative implementations throw `IllegalStateException`. The test below checks the specified public outcome, **not** which internal method detected `null`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Add to CheckoutServiceContractTest.
@Test
void nullReceiptFailsWithoutPaidEvent() {
    when(permissions.canPay("C-7")).thenReturn(true);
    // Explicitly return null to express an abnormal response.
    when(payments.charge(any(ChargeInstruction.class)))
        .thenReturn(null);

    assertThrows(IllegalStateException.class,
        () -> service.checkout(
            new CheckoutRequest("O-42", "C-7", 4_000L)));

    verifyNoInteractions(events);
}
```

When the provider throws an exception, use `thenThrow` because `charge` **has a return value**:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Add to CheckoutServiceContractTest.
@Test
void paymentFailureNeverPublishesPaidEvent() {
    when(permissions.canPay("C-7")).thenReturn(true);
    when(payments.charge(any(ChargeInstruction.class)))
        .thenThrow(new IllegalStateException("Provider unavailable"));

    assertThrows(IllegalStateException.class,
        () -> service.checkout(
            new CheckoutRequest("O-42", "C-7", 4_000L)));

    verifyNoInteractions(events);
}
```

**Limitation:** an exception at the payment port does not prove the real transaction never occurred; timeouts can happen after the provider received the command. Retry, idempotency, and reconciliation policies require separate design and testing. Here we only verify the service **does not emit a paid event when it does not receive a successful response**.

## 13. Using Parameterized Tests to Protect Boundaries Before and After Refactoring

A new validator helper can easily flip `<`/`<=` or `>`/`>=` by accident. Before refactoring, boundary tests should be in place:

| Amount `amountVnd` | Expected Behavior | Ports Called? |
| --- | --- | --- |
| `-1` | `IllegalArgumentException` | No business ports |
| `0` | `IllegalArgumentException` | No business ports |
| `1` | Valid request; proceeds to permission check | Yes if needed |
| `50_000_000` | Valid request right at the limit | Yes if needed |
| `50_000_001` | `IllegalArgumentException` | No business ports |

Invalid side test:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

// Add to CheckoutServiceContractTest.
@ParameterizedTest
@ValueSource(longs = {-1L, 0L, 50_000_001L})
void invalidAmountBoundariesNeverReachBusinessPorts(long amount) {
    assertThrows(IllegalArgumentException.class,
        () -> service.checkout(
            new CheckoutRequest("O-42", "C-7", amount)));

    verifyNoInteractions(permissions, payments, events);
}
```

Valid side test:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

// Add to CheckoutServiceContractTest.
@ParameterizedTest
@ValueSource(longs = {1L, 50_000_000L})
void validBoundaryAmountsAreChargedUnchanged(long amount) {
    when(permissions.canPay("C-7")).thenReturn(true);
    when(payments.charge(any(ChargeInstruction.class)))
        .thenReturn(new ChargeReceipt(true, "TX-BOUNDARY"));

    CheckoutResult result = service.checkout(
        new CheckoutRequest("O-42", "C-7", amount));

    assertEquals(CheckoutStatus.PAID, result.status());

    org.mockito.ArgumentCaptor<ChargeInstruction> captor =
        org.mockito.ArgumentCaptor.forClass(ChargeInstruction.class);
    verify(payments, times(1)).charge(captor.capture());
    assertEquals(amount, captor.getValue().amountVnd());
}
```

JUnit Jupiter requires a compatible `junit-jupiter-params` dependency to use `@ParameterizedTest`. These tests protect boundary conditions **regardless** of whether validation is inline, extracted into `CheckoutGuard`, or restructured as pure functions.

## 14. What May Change in Tests When Internal Structure Changes?

It is not a rigid rule that "tests may never be touched". Certain test edits are **valid and necessary** when SUT assembly or test infrastructure changes:

| Test Component | May Need Updating? | Example |
| --- | --- | --- |
| **Fixture / SUT construction** | Yes | Service constructor accepts a new real dependency |
| **External mock at a new seam** | Yes, if collaborator performs real I/O | Replacing `PaymentPort` with a new `PaymentFacade` |
| **Test construction data** | Possibly | A new DTO for an internal contract while public inputs stay unchanged |
| **Private helper names in verifications** | Should **remove** such verification | `validate()` moved into `CheckoutGuard.requireValid()` |
| **Stubbing an internal mapper** | Should **remove**, run real mapper | Do not mock pure `ChargeMapper` |
| **Public result assertions** | No, if contract stays unchanged | `PAID`, `DECLINED`, exceptions |
| **Charge/event assertions at business ports** | No, if contract stays unchanged | One charge, exact amount, one `PaidEvent` |
| **Verifying internal metrics** | Keep only if metrics are the test's contract | Do not require `checkout.validated` in payment tests |

**Right maintenance mindset:** update how *the system under test is assembled* when needed, while preserving how *public behavior is judged* unless business requirements have an approved change.

If after refactoring the service class is renamed while keeping the `CheckoutUseCase` interface intact, you might only change one line in the fixture factory:

```java
CheckoutUseCase service = new RefactoredCheckoutService(
    permissions, payments, events, metrics);
```

This illustrates a **hypothetical replacement class**, not one declared in section 7. The point: tests programming to the public interface can preserve assertions while assembly changes.

## 15. Distinguishing Whether a Red Test Is "Right" or "Brittle"

When a test turns red after refactoring, do not immediately edit the assertion back to green. Classify it:

1. **Different public outcome:** returning `PAID` when `permission = false`, or dropping invalid-input exceptions. Usually a real regression; **fix production code or confirm a new requirement**.
2. **Wrong side effects:** extra charge, altered amount, emitting event before provider acceptance. Real regression; **keep the oracle**.
3. **Fixture cannot construct SUT:** constructor added a collaborator. Setup may need updating **without changing the oracle**.
4. **Unused stub because call graph changed:** `UnnecessaryStubbingException` warning. Remove/move the unused stub instead of disabling strictness everywhere.
5. **Verification tied to helper/metrics fails:** check whether it belongs to the contract; if not, **remove the superfluous verification**.
6. **Timing failures with async code:** inspect completion, executor cleanup, and thread scheduling. Never bump `sleep` arbitrarily.
7. **Tests depend on static/global state:** isolate state sources and lifecycles rather than "resetting until errors vanish".

| Symptom | First Diagnostic Step |
| --- | --- |
| `Wanted but not invoked` | Is that invocation contractual or just an old helper? |
| `TooManyActualInvocations` | Does call count matter at this boundary? |
| `NoInteractionsWanted` | Which mock received the call? Is that call valid after refactoring? |
| `UnnecessaryStubbingException` | Which test still needs the old stub? |
| `PotentialStubbingProblem` | Which arguments did the SUT pass; do old/new stubs match the contract? |
| `ClassCastException` in generics | Raw types / unchecked casts or wrong mock data? |
| Passes alone, red in CI | Shared mocks, resource leaks, async races, or competing fixtures? |

Never assume "red test after structural change" means the test was brittle. It may be catching a **real bug introduced during refactoring**. Always inspect **what behavior changed** before deciding to edit tests.

## 16. `verifyNoMoreInteractions`: Protecting a Protocol or Locking Down Implementation?

These two choices are not equivalent:

```java
// Usually too broad when the service has telemetry and valid lookups:
verifyNoMoreInteractions(permissions, payments, events, metrics);
```

versus:

```java
// Protects a concrete requirement:
verify(payments, times(1)).charge(chargeCaptor.capture());
verify(events, times(1)).emit(eventCaptor.capture());
```

The second snippet assumes `chargeCaptor` and `eventCaptor` were already declared with `ArgumentCaptor` in the test before verification. It constrains **each dangerous method to be called only once**, regardless of payload, and then inspects the captured data.

`verifyNoMoreInteractions` still makes sense when a **narrow protocol port** explicitly specifies "besides these exact checked calls, no other calls may hit this port". In that case, scope it to **only the mock with a closed interaction set**; never pass every mock just to make the test "stricter".

Notes:

- `verifyNoInteractions(mock)`: the mock has received **zero invocations** at all.
- `verify(mock, never()).method(...)`: forbids **one invocation pattern**.
- `verifyNoMoreInteractions(mock)`: no **unverified** invocations remain at the moment of the call.
- `verify(mock, only()).method(...)`: that method with matching arguments is the **sole interaction on the mock**.

If an asynchronous SUT still has unfinished tasks, the verifications above do not automatically forbid calls **occurring in the future**.

## 17. `STRICT_STUBS` Helps Keep Setup Clean During Refactoring

JUnit 5 and `MockitoExtension` can use `Strictness.STRICT_STUBS` to catch unused stubs or certain mismatches between stubs and invocations.

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class CheckoutStrictContractTest {
    // @Mock fields, @BeforeEach, and @Test methods as in earlier examples.
}
```

A brittle setup before refactoring:

```java
@BeforeEach
void setUp() {
    when(permissions.canPay("C-7")).thenReturn(true);
    when(payments.charge(any(ChargeInstruction.class)))
        .thenReturn(new ChargeReceipt(true, "TX-DEFAULT"));
    service = new CheckoutService(
        permissions, payments, events, metrics);
}
```

These stubs are unused in invalid-input or `permission = false` tests; under `STRICT_STUBS`, they can cause `UnnecessaryStubbingException`. If a refactor removes a call that used to consume a stub, the strictness error signals you to **review the fixture**.

**Preferred fix:** keep `@BeforeEach` strictly creating the SUT, and place `when(...)` inside the exact test needing that response. Never add `lenient()` across all mocks or switch the suite to `LENIENT` just because refactored code calls a dependency less often.

**Do not confuse strict stubs with checking every interaction.** An unstubbed `void` method can still be called without failing the test automatically; add `verifyNoInteractions`/`never` wherever business rules forbid calls.

## 18. When a Helper Is Extracted into a Dependency: Mock It or Use the Real Object?

Suppose `CheckoutGuard` or `ChargeMapper` is later injected into the constructor after refactoring:

```java
CheckoutService(
    PermissionPort permissions,
    PaymentPort payments,
    PaidEventPort events,
    MetricsPort metrics,
    CheckoutGuard guard,
    ChargeMapper mapper
) { /* ... */ }
```

For **pure, fast** helpers, construct real instances:

```java
CheckoutGuard guard = new CheckoutGuard();
ChargeMapper mapper = new ChargeMapper();
// Pass both into the new constructor when assembling the fixture.
```

If you mock `CheckoutGuard` and stub `requireValid` to behave "correctly", tests stop testing real validation. If you mock `ChargeMapper` and stub a canned command, tests fail to catch the SUT/mapper sending the wrong amount. **Over-mocking extracted classes can erode bug-catching power during a seemingly harmless refactor.**

When a new collaborator **genuinely involves I/O**, time, randomness, or an unstable API, create a dedicated port and mock it. Still verify:

- Do values from the new port affect business inputs?
- Which interactions with the new port belong to the contract?
- Do existing assertions on results, charges, and events still catch bugs if the new port returns wrong data or goes uncalled?

**Test-double selection rule:** mock external dependencies to keep tests deterministic; run pure business logic for real so tests stay meaningful.

## 19. Do Not Spy on the SUT to Verify Refactored Helpers

Anti-pattern:

```java
CheckoutService spyService = spy(new CheckoutService(
    permissions, payments, events, metrics));

// Never verify a private helper / implementation detail.
// verify(spyService).validate(request);
```

The example above illustrates a misguided intent: `validate` in the old code was not even a public method you could verify directly on the class in section 5. To force tests to inspect private methods, legacy code sometimes resorts to reflection or partial-mocking frameworks, tightly coupling tests to structure.

Furthermore:

```java
when(spyService.checkout(request)).thenReturn(expectedResult);
```

can **execute the real `checkout` right while stubbing the spy**, triggering side effects on `PaymentPort`. And since `checkout` is stubbed, calling it later no longer tests real SUT logic.

If you must spy to block a side-effecting method in legacy code, `doReturn(...).when(spy).method(...)` avoids running the stubbed method during setup—though it does not neutralize constructors or other methods. For the checkout example, **never spy on the service**; mocking `PermissionPort`, `PaymentPort`, and `PaidEventPort` via constructor injection is enough.

## 20. Call Ordering: Keep When Contractual, Drop When Incidental

Sometimes order **is a real requirement**. For example, `PaidEvent` may be emitted **only after** receiving an accepted receipt from the payment gateway. With a synchronous SUT, you can additionally test:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

// Inside a happy-path test that already invoked the SUT:
InOrder order = inOrder(payments, events);
order.verify(payments).charge(
    new ChargeInstruction("O-42", "C-7", 4_000L));
order.verify(events).emit(new PaidEvent("O-42", "TX-900"));
```

Yet `InOrder` only checks **invocation order**; it does not prove external transactions committed or async tasks completed. And there is no need to pin down the order of metrics, caches, or formatters unless the contract requires it.

The provider-declined and provider-exception tests with `verifyNoInteractions(events)` already protect key branches of **emit event only when charge succeeds**. Putting `InOrder` into every test can lengthen the suite without adding much sensitivity.

**If a refactor moves to async**, invocation order no longer guarantees completion: explicit `CompletableFuture`/`Future`/latch handles and clear two-step semantics are required.

## 21. When Refactoring Changes Timing or Asynchrony

A refactor might keep the public `checkout` method while moving internals onto a worker/queue. Re-examine the **synchronous contract**:

- If `checkout` previously returned `PAID` **only after `PaymentPort` accepted**, it cannot arbitrarily return `PAID` immediately on enqueue if callers rely on the final result. That is a **behavior change**, not a pure structural refactor.
- If the contract from the start was `submit` returning `ACCEPTED/QUEUED`, switching workers can be an internal refactor, yet tests must await the completion signal of the phase under test.
- Recording a mock call does not mean the task finished; `verify(mock, timeout(...))` only waits for an invocation conditionally.

Example of a **different** method returning a completion handle:

```java
java.util.concurrent.CompletionStage<CheckoutResult> stage =
    asyncCheckout.checkoutAsync(request);

CheckoutResult result = stage.toCompletableFuture()
    .get(1, java.util.concurrent.TimeUnit.SECONDS);

assertEquals(CheckoutStatus.PAID, result.status());
verify(payments, times(1)).charge(any());
```

This snippet illustrates a **hypothetical** `asyncCheckout`, not a method of the synchronous `CheckoutService` declared earlier. It only shows waiting for completion before verifying; the stage must genuinely represent **the entire operation under test**. If the stage only signals "enqueued", the test must not conclude "charged".

Never patch flaky tests with arbitrary `Thread.sleep(...)`. Async lifecycles require futures/latches, controllable executors, and resource-releasing teardowns.

## 22. Intentional Fault Matrix: Can Refactored Tests Catch Bugs?

One way to evaluate quality is building a **fault matrix** instead of counting `verify` lines.

| Code | Intentional Fault After Refactor | Violated Contract | Test That Must Catch It |
| --- | --- | --- | --- |
| F1 | `CheckoutGuard` allows `amount = 0` | Invalid input must be rejected | Invalid + boundary tests |
| F2 | `ChargeMapper` turns amount 4,000 into 400 | Must charge exact amount | `ChargeInstruction` captor |
| F3 | `ChargeMapper` assigns a different `customerId` | Never charge wrong customer | `ChargeInstruction` captor |
| F4 | Calls `charge` twice with two different payloads | Only one charge | `times(1)` across entire `charge` method |
| F5 | `Permission = false` yet still charges | Never charge when forbidden | `verifyNoInteractions(payments, events)` |
| F6 | Receipt declined yet still emits event | Emit only when accepted | `verifyNoInteractions(events)` |
| F7 | Alters `providerId` in `PaidEvent` | Event matches transaction | Captor or `equals` on event |
| F8 | Swallows provider exception and returns `PAID` | Errors must not report success | `assertThrows` |
| F9 | Adds only metric `checkout.validated` | **Does not** violate checkout contract | Business tests **should stay green** |
| F10 | Splits formatter into 2 helpers with identical output | **Does not** violate contract | Business tests **should stay green** |

F1–F8 target **bug detection**. F9–F10 target **refactoring resilience**. A good suite should fail on F1–F8 and still pass on F9–F10 within the defined scenario scope.

**Do not report this table as executed mutation-testing results.** It is a verification plan. To claim a mutant was "killed", you must inject the fault in an isolated environment, run the tests, record results, and restore the code.

### Mutation Testing and Interpretation Limits

Tools such as PIT can mutate conditions or return values and run tests. However:

- Not every business bug like double-charging is generated by default mutators.
- Behaviorally equivalent mutants cannot be killed by any test.
- A higher mutation score does not guarantee tests tolerate harmless refactors.
- Never compare percentages when class/mutator/test scope has changed.

Combining mutation testing with a **manual fault matrix** and contract review yields far more insight than a single coverage percentage.

## 23. Characterization Tests for Undocumented Legacy Code

In legacy code, what actually counts as the contract may still be unknown. **Characterization tests** record observed system behavior before refactoring to reduce compatibility risks.

Workflow:

1. Pick a public `checkout(...)` path and a representative set of inputs.
2. Record return values, exceptions, and critical port commands/events.
3. Confirm with business owners **which behaviors must stay** and **which behaviors are bugs**.
4. Codify tests around behaviors confirmed as contracts.
5. Refactor in small steps, running tests continuously.
6. Once the domain is better understood, remove tests that merely memorize worthless implementation details.

**Warning:** never assume "current behavior" is always right. If legacy code sends two emails due to a bug, a characterization test locking down "two emails" will protect that bug. When encountering discrepancies, decide whether each is a **compatibility requirement**, a **bug to fix**, or **changeable telemetry**, rather than blindly copying every mock call.

## 24. Layering Tests to Limit Cascading Edits

A project may verify the same flow across multiple layers:

| Layer | What to Protect | Impact When Refactoring Internal Helpers Only |
| --- | --- | --- |
| **SUT unit tests** | Returns/exceptions, port commands, payloads, forbidden side effects | Usually unchanged |
| **Pure helper tests** | Complex rules/transformations if extracted into stable components | Can add or shift responsibility |
| **Wiring tests** | Spring beans/qualifiers/constructor injection wire the right implementations | Update if DI configuration changes |
| **Adapter contract tests** | Mapping `ChargeInstruction` to proper HTTP/SDK requests | Update only if adapter or provider contract changes |
| **Integration tests** | Real DB/broker/transactions/idempotency in test environment | Should not depend on service helper names |

For instance, extracting `ChargeMapper` into a pure class means `CheckoutService` unit tests already have a captor on `PaymentPort` protecting amounts and IDs. **No new tests are needed for every mapper getter/setter.** Yet if the mapper contains complex logic such as rounding or currency conversion, dedicated tests at the mapper boundary can be valuable.

If Spring constructor/wiring changes, only update the tests assembling the context/fixture—not payment expectations. Do not confuse `@InjectMocks` with Spring DI: Mockito injection does not replace Spring bean resolution, especially when multiple implementations share an interface.

## 25. Small-Step Refactoring Strategy with Continuous Verification

```mermaid
flowchart TD
    A["Write/read SUT contract"] --> B["Run baseline on old code"]
    B --> C["Identify brittle verifies & missing oracles"]
    C --> D["Add tests for key outcomes/side effects"]
    D --> E["Refactor one small piece"]
    E --> F{"Contract tests still pass?"}
    F -- "No" --> G["Classify regression vs overly tight test"]
    G --> H{"Did contract change?"}
    H -- "Yes, out of scope" --> I["Fix production / align requirements"]
    H -- "No" --> J["Fix fixture or drop implementation verify"]
    I --> E
    J --> E
    F -- "Yes" --> K["Run boundary + error + fault checks"]
    K --> L["Review and merge incrementally"]
```

**Step-by-step execution hints:**

1. Before refactoring, run existing tests and understand any already-red tests.
2. Fill missing oracles: no charge when denied, no event when provider fails, accurate payloads.
3. Extract **one pure helper** such as validation; re-run contract tests.
4. Extract mapper; re-run tests, especially amount/`customerId`.
5. Extract event factory; re-run happy/declined tests.
6. Update the fixture only if constructors/seams actually changed.
7. Remove verifications targeting non-contract helpers/metrics; **never drop assertions protecting side effects**.
8. Run required integration tests if wiring, transactions, or adapters changed.
9. Review the diff to confirm no unrequested changes to public APIs or error policies slipped in.

Never judge quality purely by "fewer test lines is better". The goal is **enough contract-aligned assertions to catch bugs**, without breaking under valid implementation changes.

## 26. Checklist for Refactoring Pull Requests

| Review Question | What to Do If Unclear? |
| --- | --- |
| Where is the before/after public contract stated? | Document returns, exceptions, commands, and negative behavior |
| Did the meaning of `PAID`/`DECLINED` change? | If yes, it is no longer a pure refactor |
| Do side-effect commands keep exact counts? | Use captor/`times` on dangerous methods |
| Is invalid input still rejected before I/O? | Test validation and `verifyNoInteractions` |
| Do provider declines/errors emit false events? | Test negative + exception paths |
| Are tests verifying private helpers, metrics, or caches? | Re-evaluate coupling to implementation |
| Does `STRICT_STUBS` report unused stubs? | Move/remove unused stubs; no blanket lenient |
| Were newly extracted pure helpers mocked too? | Consider real objects to keep testing logic |
| Are there new constructor/bean wirings? | Update fixtures or wiring tests; preserve oracles |
| Are there new workers/threads? | Await completion, clean up resources, check semantics |
| Is there random ID/timestamp data? | Inject deterministic sources or assert contract fields |
| Did critical bugs slip through after dropping verifications? | Try fault matrix/mutation; add targeted oracles |
| Are tests green only because expectations were bent to match SUT? | Cross-check the contract before approving the PR |

This checklist is a review aid; it **does not replace** business requirements or project CI gates.

## 27. Common Anti-Patterns After Refactoring

### 27.1. Changing Tests to Match New Implementation Without Asking Business

```java
// Production accidentally sends 2 charges.
// Do not fix like this:
verify(payments, times(2)).charge(any());
```

If the contract is **one charge per checkout**, the test must keep failing; fix production, not the expectation.

### 27.2. Deleting All Verification Because "Tests Are Brittle"

Keeping only `assertEquals(PAID, result.status())` can miss charging the wrong amount or emitting wrong events. Keep key verifications at business boundaries, especially payment commands.

### 27.3. Adding `verifyNoMoreInteractions` on Every Mock "For Safety"

This routinely locks down metrics/caches and turns tests red on harmless optimizations. Use it when a **closed interaction set** is required on a narrow port, not as a reflex at the end of every test.

### 27.4. Using `lenient()` to Hide All Unused Stubs

After refactoring, many old stubs are no longer needed. Delete or move them to the tests that need them; `lenient` is for explained exceptions, not a default target.

### 27.5. Stubbing the Method Under Test on a Spy

```java
// Does not protect checkout logic:
doReturn(new CheckoutResult(CheckoutStatus.PAID, "TX-900"))
    .when(spyService).checkout(request);
```

When the test calls `checkout`, it can simply receive the stubbed value instead of running real logic. Mock external ports, never the business method under test.

### 27.6. Verifying Only the Exact Payload, Missing Extra Payloads

`verify(payments).charge(expected)` does not forbid `charge(unexpected)`. When total call count is contractual, use `verify(payments, times(1)).charge(captor.capture())` and assert the data.

### 27.7. Using `Thread.sleep` to "Stabilize" Tests After Async Refactoring

Sleep does not prove worker completion and breeds flakiness. Use proper completion signals; likewise, do not treat `verify(timeout(...))` as a timeout for the entire task.

## 28. Self-Check Questions

**Question 1.** A refactor extracts `CheckoutGuard` and `ChargeMapper` while keeping all checkout outcomes unchanged. Must every test be edited to verify both new helpers?

**Answer:** No. Tests should keep assertions on public results, exceptions, charges, and events. Update fixtures only if constructors/seams actually changed; pure helpers should run for real.

**Question 2.** Why can `verify(payments).charge(expected)` miss a second charge command?

**Answer:** It counts calls **matching `expected`**. If another call carries a different payload, that verification can still pass. When the contract allows only one total charge, use `times(1)` across the method and a captor.

**Question 3.** Adding `metrics.increment("checkout.validated")` turns a test red at `verifyNoMoreInteractions(metrics)`. Must production code be reverted?

**Answer:** No. If the extra metric is permitted and outside the checkout contract, the test may have over-verified. Remove the metrics constraint from business tests or write dedicated telemetry tests.

**Question 4.** `Permission = false`, yet after refactoring a `PaymentPort.charge` call occurs. Should the test be green or red?

**Answer:** Red. This is a side-effect regression capable of unauthorized charges; `verifyNoInteractions(payments, events)` must catch it.

**Question 5.** `STRICT_STUBS` reports an old stub is no longer used. What is the default fix?

**Answer:** Inspect the scenario, delete the stub or move it to a test that actually needs it. Do not disable strictness or apply `lenient()` across the board by default.

**Question 6.** Constructor changed while keeping `CheckoutUseCase.checkout` and all public behavior intact. Is editing tests allowed?

**Answer:** Yes. You may update the **assembly/fixture** part to construct the SUT with the new collaborator. Contract assertions should stay unchanged unless requirements changed.

**Question 7.** When a refactor moves from synchronous to asynchronous, is adding `verify(timeout(500))` enough?

**Answer:** No. Confirm whether the sync/async contract truly stayed intact, await completion at the right boundary, manage executors, and distinguish invocation from task completion.

**Question 8.** If a characterization test captures buggy behavior in legacy code, should new code be forced to repeat the bug?

**Answer:** Not automatically. Confirm which behaviors are accepted contracts and which are bugs to fix. Characterization tests document current state; they do not replace business decisions.

**Question 9.** How do you tell a meaningful verification from one coupled merely to implementation?

**Answer:** Ask which specific business bug it catches. A duplicate charge or wrong amount is worth catching; adding a metric or renaming a helper usually is not.

**Question 10.** Why can't passing Mockito unit tests alone prove the bank settled payment and the broker recorded the event?

**Answer:** Because mocks replace external systems. Unit tests prove the SUT issued the right commands; real interactions, transactions, idempotency, and delivery require corresponding integration/contract tests.

**Takeaway:** A successful refactor **changes structure while preserving the contract**. Protect return values, exceptions, data, and counts of side-effect commands; use `verifyNoInteractions`/`never` for forbidden branches, `ArgumentCaptor` to inspect real payloads, and `STRICT_STUBS` to keep fixtures clean. Never pin down helper names/counts, metrics, or lookups outside the contract. When a test turns red after refactoring, separate **regressions to fix in production** from **implementation-coupled verifications to fix in tests**. This approach lets you refactor Java confidently without sacrificing bug detection or making unit tests brittle to maintain.
