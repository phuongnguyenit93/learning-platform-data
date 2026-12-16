# `verifyNoInteractions` to Check That No Interactions Occurred

> **Interaction Verification — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> When using test doubles and Mockito in Java unit tests, we often verify **that a call occurred** using `verify(...)`. Yet there are opposite requirements: **must not send a notification when the address is invalid, must not charge when the order is rejected, must not write data during a read-only operation**. Mockito provides `verifyNoInteractions(...)` to verify that one or more mocks **have not recorded any interactions**. This lesson guides using the API with the right scope, distinguishing it from `never()` and `verifyNoMoreInteractions(...)`, while avoiding tests that become brittle on refactor due to over-checking internal details.

## 1. When "Calling Nothing" Is a Meaningful Requirement

Suppose a payment service receives an order. There are two branches:

- **Valid order:** produces a confirmation result and asks the payment gateway to charge the exact amount.
- **Invalid order:** returns an error **before** touching the payment gateway or emitting notifications.

In the error branch, an assertion checking only the exception is not enough: the code could both charge money and throw an error. We need two kinds of evidence:

1. **Observable outcome:** `assertThrows(...)` confirms the operation was rejected.
2. **No side effects across boundaries:** `verifyNoInteractions(paymentGateway, notificationPort)` confirms that mocks belonging to those two ports recorded no calls at all.

This is a case where negative verification (*negative verification*) is genuinely valuable. It protects the business rule: *do not perform external effects before validation succeeds*.

On the other hand, if you want to prove a tax-calculation function returns the right result, checking `verifyNoInteractions` on every unnecessary helper can tie the test too closely to the current algorithm. **Only check the absence of interactions when that absence is part of the contract or a safety requirement.**

## 2. What Does `verifyNoInteractions(...)` Actually Check?

API in Mockito:

```java
verifyNoInteractions(mock);
verifyNoInteractions(mockA, mockB);
```

It accepts one or more **Mockito mocks/spies** and verifies that Mockito **has not recorded any calls to any mock in the list**. If any interaction occurred, verification fails and Mockito reports the unexpected interaction.

Minimal example:

```java
EmailSender emailSender = mock(EmailSender.class);

// No method has been called on the mock yet.
verifyNoInteractions(emailSender); // PASS.

emailSender.send("lan@example.com");

// The following statement will FAIL, because send(...) was called.
// verifyNoInteractions(emailSender);
```

In this example, `EmailSender` is an application interface with the method `void send(String address)`. Static imports for `Mockito.mock` and `Mockito.verifyNoInteractions` are required.

Three key points:

- **Checks all calls recorded by Mockito**, not just one specific method. If a mock has `send`, `cancel`, and `status`, calling any recorded method will cause `verifyNoInteractions(mock)` to fail.
- **Does not distinguish whether a call has already been `verify`'d or not.** A call already confirmed with `verify(mock).method()` is still an interaction; `verifyNoInteractions(mock)` will fail.
- **Includes interactions that happened during setup**, before the `@Test` body, if the same mock was used while initializing fixtures or in `@BeforeEach`. Therefore, use fresh mocks per test and avoid unintentional calls to mocks during setup.

Merely **declaring stubbing** such as `when(mock.fetch()).thenReturn(value)` should not be understood as a business call executed by the SUT; Mockito tracks stubbing separately. However, an unused stub can still be flagged as redundant by strict stubbing. With spies, setup can execute real methods depending on syntax, so be careful.

### Decision Flow

```mermaid
flowchart TD
    A[SUT behavior has been executed] --> B{Must a port be completely silent?}
    B -->|Yes| C[verifyNoInteractions on that exact port]
    B -->|No| D{Only forbid one specific action?}
    D -->|Yes| E[verify mock, never for forbidden method]
    D -->|No| F[Assert results and verify necessary effects]
    C --> G[Check only after work has completed]
    E --> G
    F --> G
```

## 3. Complete JUnit 5 + Mockito Example: Rejecting Before Creating Side Effects

We build `CheckoutService` taking two dependencies via constructor:

- `PaymentGateway` is the charging port with method `void charge(...)`.
- `NotificationPort` is the notification port with method `void orderConfirmed(...)`.

These are boundaries that need isolation because unit tests **must not charge real money or send real notifications**. They can be created with Mockito mocks; `CheckoutService` itself must be the **real** object so validation and orchestration logic are tested.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    interface PaymentGateway {
        void charge(String orderId, BigDecimal amount);
    }

    interface NotificationPort {
        void orderConfirmed(String orderId);
    }

    record Receipt(String orderId, BigDecimal amount) { }

    static final class CheckoutService {
        private final PaymentGateway payment;
        private final NotificationPort notification;

        CheckoutService(PaymentGateway payment,
                        NotificationPort notification) {
            this.payment = payment;
            this.notification = notification;
        }

        Receipt checkout(String orderId,
                         BigDecimal amount,
                         boolean sendNotification) {
            // Validation must complete before any side effects.
            if (orderId == null || orderId.isBlank()
                    || amount == null || amount.signum() <= 0) {
                throw new IllegalArgumentException("invalid order");
            }

            payment.charge(orderId, amount);
            if (sendNotification) {
                notification.orderConfirmed(orderId);
            }
            return new Receipt(orderId, amount);
        }
    }

    @Mock PaymentGateway payment;
    @Mock NotificationPort notification;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(payment, notification);
    }

    @Test
    void invalidOrderMustNotBeChargedOrNotified() {
        // Arrange + Act + Assert business error.
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(
                        "ORD-17", new BigDecimal("-10.00"), true)
        );

        assertEquals("invalid order", error.getMessage());

        // Not a single call passes through either side-effect port.
        verifyNoInteractions(payment, notification);
    }

    @Test
    void chargesButDoesNotSendWhenCustomerDeclinesNotification() {
        Receipt actual = sut.checkout(
                "ORD-18", new BigDecimal("250.00"), false);

        assertEquals("ORD-18", actual.orderId());
        assertEquals(new BigDecimal("250.00"), actual.amount());

        // Charging is allowed and required behavior.
        verify(payment).charge("ORD-18", new BigDecimal("250.00"));

        // The notification port specifically is completely unused.
        verifyNoInteractions(notification);
    }

    @Test
    void validOrderChargesAndSendsNotification() {
        Receipt actual = sut.checkout(
                "ORD-19", new BigDecimal("75.00"), true);

        assertEquals(new BigDecimal("75.00"), actual.amount());
        verify(payment).charge("ORD-19", new BigDecimal("75.00"));
        verify(notification).orderConfirmed("ORD-19");
    }
}
```

The example uses Java **17+** because of `record`, and Java 11+ for `String.isBlank()`. If the environment uses older Java, `Receipt` can be replaced with an immutable class and blank-string checks adjusted. Running with JUnit 5 requires JUnit Jupiter, Mockito, and the `mockito-junit-jupiter` module compatible with the project's versions.

### Explanation of Each Branch

| Scenario | Primary assertion | Interaction check | Reason |
| --- | --- | --- | --- |
| Negative amount, order rejected | `assertThrows` and error message | `verifyNoInteractions(payment, notification)` | Validation must block **all** side effects through both ports. |
| Customer does not want notification | Receipt has right order ID and amount | `verify(payment).charge(...)`, `verifyNoInteractions(notification)` | Charging is **allowed**, notification is **forbidden**. |
| Successful order requesting notification | Receipt has right values | `verify(payment).charge(...)` and `verify(notification).orderConfirmed(...)` | Both effects belong to the contract. |

**Special note:** in the second test, do **not** write `verifyNoInteractions(payment, notification)`, because `payment.charge(...)` is a valid interaction that must occur. Only apply the "completely silent" check to the **notification port**.

Unstubbed `void` methods on a mock do nothing by default, yet Mockito **still records the call**. Thus, you do not need `doNothing()` to prepare `charge` or `orderConfirmed`, and `verifyNoInteractions` still works properly if the SUT calls them by mistake.

## 4. Distinguishing `verifyNoInteractions`, `never()`, and `verifyNoMoreInteractions`

These three tools have similar names but check **three different conditions**.

| API | What does it ask? | When does it make sense? |
| --- | --- | --- |
| `verifyNoInteractions(mock)` | Has the mock had **no calls at all** recorded? | Payment gateway must be completely unused in an error branch. |
| `verify(mock, never()).method(...)` | Was **this matching method and arguments** called **0 times**? | Allow reading data while forbidding writes; or forbid one specific command. |
| `verifyNoMoreInteractions(mock)` | After the verified calls, are there any **unverified interactions** left? | Only when the contract requires the verified set of interactions to be exhaustive. |

### 4.1. `never()` Only Forbids Matching Calls

Suppose a repository has two operations:

```java
interface OrderRepository {
    Order find(String id);
    void save(Order order);
}
```

A read-only service might be permitted to call `find` but forbidden from calling `save`. In that case:

```java
OrderRepository repository = mock(OrderRepository.class);

// Suppose SUT called repository.find("ORD-20").
// Want to confirm no data was written:
verify(repository, never()).save(any());

// DO NOT use verifyNoInteractions(repository),
// because reading data is also a recorded interaction.
```

`Order` is an illustrative application type; this snippet requires importing `Mockito.mock`, `Mockito.verify`, `Mockito.never`, and `ArgumentMatchers.any`. The classless `any()` form allows the matcher without forcing a specific instance; to express "never call `save` with any argument," `never()` fits better than `verifyNoInteractions` when `find` is allowed.

Remember that `verify(mock, never()).method(specificArgument)` only checks calls **matching that argument**. For example:

```java
verify(notification, never()).orderConfirmed("ORD-404");
```

does not prove `orderConfirmed("ORD-200")` was not called. If the true requirement is **do not notify for any order**, use `verifyNoInteractions(notification)` when every API on the port is forbidden, or `verify(notification, never()).orderConfirmed(anyString())` when only forbidding this method with non-`null` strings. `anyString()` does **not** match `null` in modern Mockito; if `null` must also be covered, choose a fitting matcher or use `verifyNoInteractions` on the right mock.

`never()` is equivalent to `times(0)` in count for a matching invocation, but expresses the business intent "never call that behavior" more clearly.

### 4.2. `verifyNoMoreInteractions` Only Checks Remaining Calls

Suppose a mock received one call:

```java
payment.charge("ORD-21", new BigDecimal("10.00"));

verify(payment).charge("ORD-21", new BigDecimal("10.00"));
verifyNoMoreInteractions(payment); // PASS: the call was verified.

// verifyNoInteractions(payment);  // FAIL: charge(...) still happened.
```

`verifyNoMoreInteractions` does not mean "there were no interactions from the start." It checks whether any **unverified** invocations remain. Using it too broadly across all tests makes them brittle when the SUT adds valid calls without changing the business contract.

For instance, if the SUT is allowed to query gateway status before charging, `verifyNoMoreInteractions` can fail the test after an implementation change that introduces no business bug. Apply this check only when the **exact list of interactions** is what you genuinely want to lock down.

### 4.3. Do Not Call Two APIs as If They Were Interchangeable

```java
// Port must not be used at all:
verifyNoInteractions(payment);

// Port may be used for other operations, but must not refund:
verify(payment, never()).refund("ORD-21");

// Verified all valid calls, forbid extra interactions:
verifyNoMoreInteractions(payment);
```

These are **three choices for three different contracts**, not three steps to run back-to-back in the same test. The second illustration assumes the `PaymentGateway` interface also has `refund(String orderId)`; it is not an API in the complete example in section 3.

## 5. How to Write Valuable "No Interaction" Tests

Follow the **Arrange – Act – Assert – Verify** order:

1. **Arrange:** construct the real SUT, passing mocks for the dependency ports that need isolation. Stub only the data truly needed for the scenario.
2. **Act:** invoke the public behavior of the SUT, even when the scenario expects an exception.
3. **Assert:** check the error, return value, or state. When using `assertThrows`, place the SUT call inside the lambda.
4. **Verify:** check which ports must remain silent, using `verifyNoInteractions` on the **exact set of mocks** subject to that requirement.

A weak test often only does this:

```java
PaymentGateway payment = mock(PaymentGateway.class);
verifyNoInteractions(payment);
```

This snippet only proves a newly created mock has no calls. It **does not test the SUT**, because no application behavior was executed at all. You must invoke the SUT in the Act step before checking the mock.

### The Difference Between "No Interactions Yet" and "Will Never Have Interactions"

`verifyNoInteractions` only reads the invocation history **at the moment the assertion is called**. It **does not register a permanent guard rule** to block any calls happening afterward.

```java
verifyNoInteractions(payment); // At this moment: may PASS.

// If SUT is called AFTER verification and executes charge,
// the earlier verification does not automatically re-run.
// sut.checkout(...);
```

Therefore, always execute the behavior before verification and ensure asynchronous work has finished if the SUT runs on another thread.

## 6. Mock Setup and JUnit Lifecycle: Common Bugs from `@BeforeEach`

`verifyNoInteractions` does not look only at calls inside the `@Test` body; it sees all interactions Mockito recorded on **the same mock instance** since the mock was created or since history was cleared.

Example of setup causing failure:

```java
@ExtendWith(MockitoExtension.class)
class FragileTest {
    @Mock NotificationPort notification;
    CheckoutService sut;

    @BeforeEach
    void setUp() {
        // This call is a real interaction with the mock, even though no email is sent.
        notification.orderConfirmed("SETUP");
        // If a test later calls verifyNoInteractions(notification),
        // verification will FAIL even before the SUT calls notification.
    }

    @Test
    void rejectsInvalidOrder() {
        // Suppose the order-rejection branch is executed here.
        // verifyNoInteractions(notification) will not pass.
    }
}
```

This condensed example intentionally illustrates an anti-pattern, using application types introduced in section 3. **The solution is to remove the unintended call in setup**, not `reset(mock)` to hide it.

### Stubbing Does Not Mean an SUT Call

```java
when(catalog.find("ORD-22")).thenReturn(order);
```

On a regular mock, this is a **stubbing declaration**: do not take it as proof that the SUT read the catalog. However, if every test puts this stub in `@BeforeEach` while an error-branch scenario does not use it, `MockitoExtension` in strict stubbing mode can report `UnnecessaryStubbingException`. Put stubs in the specific test that needs the data, and avoid blanket `lenient()`.

### Do Not Share Mocks Between Tests

Do not use a `static final` mock to "save object creation": `final` only locks the reference, while invocation history and stubbing inside the mock remain mutable. Each test should have its own mocks via `@Mock` + `MockitoExtension` with the default `PER_METHOD` lifecycle, or create local mocks with `mock(...)`.

In particular, `verifyNoInteractions` can fail flakily if another test shares the mock and made calls on it. Independent tests must not depend on execution order or whether the suite enables parallel execution.

## 7. `reset` and `clearInvocations` Are Not the Primary Way to Fix Tests

Mockito has APIs to wipe mock state, but do not use them just to make `verifyNoInteractions` pass:

| API | Effect | Risk in this kind of test |
| --- | --- | --- |
| `reset(mock)` | Clears stubbing and invocation history. | Hides prior behavior, may wipe data the test needs. |
| `clearInvocations(mock)` | Clears invocation history, keeps stubbing. | Erases evidence that the port was called. |
| Fresh mock per test | Starts with independent state. | Best default choice. |

Warning example:

```java
payment.charge("ORD-23", new BigDecimal("10.00"));

// Wrong in spirit: clearing history to make the assertion pass.
// clearInvocations(payment);
// verifyNoInteractions(payment);
```

If the SUT charged when it was not allowed to, let verification catch the bug. Only use clearing invocations when intentionally dividing clear **phases within a single test** whose contract is defined per phase, not to "clean up bugs" before asserting.

## 8. Asynchronous Scenarios: Must Wait for Work to Complete

Suppose the SUT offloads sending notifications to a `CompletableFuture`. If a test calls `verifyNoInteractions(notification)` **immediately after starting** the task, the fact that the mock has not yet received a call at check time **does not prove** the system will not send later.

```java
CompletableFuture<Void> work = sut.processAsync(invalidOrder);

// Wait for the work to finish or complete per the contract:
work.join();

// After confirming the work has ended:
verifyNoInteractions(notification);
```

This is a conceptual pattern; `sut.processAsync(...)`, `invalidOrder`, and `notification` are illustrative application components, requiring `import java.util.concurrent.CompletableFuture`. Fire-and-forget asynchronous cases that return no future or have no completion-waiting mechanism are **hard to test deterministically**. Design a seam for a scheduler/executor or a way to observe completion, instead of adding `Thread.sleep(...)` with guessed durations.

Even when using Mockito with tests running in parallel, do not let tests share mocks. Checking invocation counts on a mock while threads are still interacting can hit race conditions; establish a clear completion boundary before verifying.

## 9. Choose the Right Mock at the Right Boundary

A real system may have many dependencies. Not every dependency must remain silent when an operation is rejected.

For example, order cancellation might need to **read order status**, yet strictly **must not** issue a refund command if the order was never paid:

```java
// Suppose SUT read orderRepository.findById("ORD-30"),
// received UNPAID status, and did not call refundPort.

verifyNoInteractions(refundPort);

// Do not use verifyNoInteractions(orderRepository),
// because reading the repository is allowed and counts as an interaction.
```

If you want to confirm no data writes while still allowing reads, use a specific-method verification:

```java
verify(orderRepository, never()).save(any());
```

The types `orderRepository`, `refundPort`, and `save` are illustrative contracts. If final state is observed via a fake repository, **assert the fake's state** instead of over-verifying internal storage operations. Only verify actions whose occurrence or non-occurrence determines external system behavior.

### Do Not Overgeneralize Beyond What Mocks Can Prove

`verifyNoInteractions(payment)` asserts no invocations were recorded by Mockito **on that `payment` mock**. It **does not** prove the whole application never initiated any payment along every path; the SUT might be calling another port or a real object not injected into the test.

For the test to be meaningful, ensure the SUT **actually uses the injected mock** for the boundary of interest. This is also why constructor injection is usually easier to test than static singletons or hidden `new PaymentGatewayImpl()` calls inside the SUT.

## 10. When Should You Not Use `verifyNoInteractions`?

There are cases where this API is **too strict**:

- **Repository allowed to read:** you only want to forbid writes, not `findById`. Use `verify(..., never()).save(...)` or assert data did not change.
- **Dependency with multiple valid methods:** checking "no interactions at all" fails when legal operations like `healthCheck` or `getConfiguration` are added.
- **Business outcome already proves behavior:** if a pure computation returns the right result, verifying every helper is redundant and makes tests brittle.
- **Side effect modeled by a fake:** sometimes asserting fake state reads more easily than verifying exact calls.
- **Process still running:** an early check can pass even though async work will dispatch the command afterward.

| Requirement | Appropriate choice |
| --- | --- |
| Must not use payment gateway in validation branch | `verifyNoInteractions(payment)` |
| May charge, must not send notification | `verify(payment).charge(...)` and `verifyNoInteractions(notification)` |
| May read repository but must not save | `verify(repository, never()).save(...)` or assert state |
| Verified valid calls, want to forbid any other call | `verifyNoMoreInteractions(...)` if that is a true requirement |
| Want to confirm no specific command with specific arguments | `verify(mock, never()).method(eq(value))` |
| Want to inspect sent request content when interaction happens | `ArgumentCaptor` or `argThat(...)` |
| Want to confirm return value, exception, state | JUnit assertions (`assertEquals`, `assertThrows`, ...) |

## 11. Connection to Test Doubles, Matchers, and `ArgumentCaptor`

In Mockito, `mock(...)` can both provide responses like a **stub** and record invocations to verify like a **mock in the interaction sense**. A **fake** with simple state (such as an in-memory repository) is often suitable for asserting stored results. A **spy** wraps real behavior and still records invocations; be careful because unstubbed methods can run real code.

`verifyNoInteractions` does not require matchers or captors because it **does not inspect one specific invocation**, but rather checks **the absence of any recorded invocations**. When there is an actual requirement to send an effect with correct data, switch to `verify` and matchers/captors:

```java
// Example port taking a request object:
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(paymentPort).charge(captor.capture());

PaymentRequest sent = captor.getValue();
assertEquals("ORD-19", sent.orderId());
assertEquals(new BigDecimal("75.00"), sent.amount());
```

This is a **DTO-accepting API variant** (different from the `charge(String, BigDecimal)` signature in the complete example); `PaymentRequest` is a separately defined application type, requiring `import org.mockito.ArgumentCaptor`. For multi-parameter calls with matchers, if one parameter uses a matcher like `eq(...)` or `any(...)`, then **all parameters in the same call** must use matchers.

A sound interaction-verification test will:

- **Assert outputs first** when needed: receipt, status, or exception.
- **Verify allowed/required side effects**: for example, `charge(...)` with the right amount.
- **Verify forbidden side effects**: `verifyNoInteractions(notification)` or `never()`, matching the boundary scope.
- **Avoid over-verifying** helpers that are merely implementation details.

## 12. Common Traps

**Trap 1: Verifying without Acting.**

```java
// SUT not called yet: this only checks a fresh mock.
verifyNoInteractions(payment);
```

**Fix:** invoke the behavior under test before checking interactions.

**Trap 2: Using `verifyNoInteractions` when another call is allowed.**

```java
// SUT is allowed to call repository.findById(...).
// verifyNoInteractions(repository); // Too broad if only forbidding save.
verify(repository, never()).save(any());
```

**Trap 3: Thinking `verify(...)` clears the call.**

```java
verify(payment).charge("ORD-19", new BigDecimal("75.00"));
// verifyNoInteractions(payment); // Still FAILS because an interaction occurred.
```

**Trap 4: Using `reset` to "fix" an interaction failure.**

That erases evidence. Fix the SUT or setup instead of clearing invocation history before verification.

**Trap 5: Checking before async completes.**

`verifyNoInteractions` at an early moment does not establish that no call will happen in the future. Wait for work to finish via a deterministic synchronization mechanism before checking.

**Trap 6: Overconfidence because no call appeared on the mock.**

If the SUT is using a real object different from the created mock, verification still passes while the test does not control the right dependency. Use dependency injection to guarantee the exact mock is passed into the SUT.

**Trap 7: Using `verifyNoInteractions` on read-only dependencies as well.**

This couples the test to how the SUT fetches data and breaks easily when refactoring. Pick only ports where all interactions are genuinely forbidden.

## 13. Practice Checklist

1. State the **no-interaction rule** in business language, such as "invalid orders must not be charged."
2. Isolate the exact **dependency boundary** that must stay silent: payment, email, audit, or another port.
3. Instantiate the **real SUT** with fresh mocks for each test; avoid shared state.
4. Arrange minimal data; do not put unnecessary stubs in `@BeforeEach`.
5. Execute the SUT; for async, wait for a deterministic completion signal.
6. Assert the error/outcome or business state first.
7. Use `verifyNoInteractions` for ports that **must not have any API called**.
8. If forbidding only one behavior, use `verify(mock, never()).method(...)` and properly scoped matchers.
9. If using `verifyNoMoreInteractions`, ensure the exact set of calls is genuinely a requirement, not just an implementation detail.
10. After refactoring, ask: "If external behavior remains right, should the test pass?" If yes, do not lock down unnecessary internal interactions.

## 14. Self-Check Questions

**1. Mock `PaymentGateway` was just created, SUT has not run; calling `verifyNoInteractions(payment)` passes. Does this test prove the SUT's error branch did not charge?**  
No. It only proves the mock is empty. You must run the SUT's error branch first and then verify.

**2. `verify(payment).charge(...)` passed. Can you follow with `verifyNoInteractions(payment)`?**  
Not if you want the test to pass, because the verified call is still a recorded interaction. `verifyNoInteractions` does not ignore verified invocations.

**3. A valid order is charged, but the customer declines emails; how should the two ports be checked?**  
Use `verify(payment).charge(...)` to prove payment and `verifyNoInteractions(notification)` to prove the email port remained completely silent.

**4. A read-only service called `findById` on the repository and did not call `save`. Is `verifyNoInteractions(repository)` appropriate?**  
No. If only forbidding writes, use `verify(repository, never()).save(...)` or assert state did not change.

**5. How does `verifyNoMoreInteractions(mock)` differ from `verifyNoInteractions(mock)`?**  
`verifyNoMoreInteractions` checks that no **unverified** invocations remain; `verifyNoInteractions` requires that no invocations at all were recorded.

**6. If an async task has not finished, does passing `verifyNoInteractions(notification)` suffice to prove it does not send a notification?**  
No. Wait for completion/synchronization reliably before checking; otherwise the test risks passing because it ran too early.

**7. A test calls `clearInvocations(payment)` after the SUT accidentally charges, and then `verifyNoInteractions(payment)` passes. Is it trustworthy?**  
No. History was erased so the test hid a bug. Keep the history and fix the root cause of the wrong interaction.

**8. Does `verifyNoInteractions` guarantee the entire system never charged?**  
No. It only inspects calls Mockito recorded on the passed mocks; the test must ensure the SUT actually uses those exact mocks.

**Remember:** `verifyNoInteractions(mockA, mockB)` is meaningful when the contract requires **one or more entire ports to remain completely silent** after the SUT's behavior has completed. If only forbidding a specific method, choose `never()`; if forbidding remaining unverified calls, consider `verifyNoMoreInteractions()`. Tie verification to **business side effects**, combine with outcome assertions, and keep mocks independent so tests stay accurate without becoming brittle on refactor.
