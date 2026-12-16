# Verifying an Invocation with `verify`

## 1. The First Test: From Return Value to Meaningful Calls

In the **First Test** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we use Mockito to isolate a dependency of the object under test. Once we know how to create mocks and stub responses, the next question is: **how do we prove the service sent the exact command to a dependency?**

For example, after payment succeeds, the service must request sending a receipt to the customer. Returning `true` to the caller does not prove the receipt-sending request was made. That is where Mockito's `verify` comes in:

~~~java
verify(receiptSender).sendReceipt("buyer@example.test", "ORD-001");
~~~

This line checks that `sendReceipt` was invoked **exactly once** with those two matching arguments. If there were zero calls, more than one call with those arguments, or only calls with different arguments, the check fails.

This topic ties together the module's skills: distinguishing mock, stub, fake, and spy; using `when(...).thenReturn(...)` to set up execution conditions; using argument matchers, `verify`, and later `ArgumentCaptor` to observe interactions; and above all, choosing interactions that **truly belong to the contract** so tests do not break on refactoring.

After this lesson, you will be able to:

- Write a JUnit Jupiter test using Mockito following **Arrange – Act – Assert/Verify**.
- Understand precisely what `verify(mock).method(arguments)` checks and what it **does not** check.
- Distinguish the default **once** behavior from `times(1)`, `times(2)`, `never()`, and `verifyNoInteractions(...)`.
- Verify exact arguments, use `eq` or `anyString` with clear justification, and avoid overly broad matchers.
- Recognize overly tight interaction tests, verify failure messages, and cases better suited to state assertions or integration tests.

## 2. When Is an Invocation Part of the Contract?

Consider three requirements when a user checks out:

| Requirement | Observable Thing | Appropriate Verification Tool |
| --- | --- | --- |
| Service returns `true` when payment is accepted | Return value | `assertTrue(...)` |
| Order persists `PAID` status | Post-operation state | Assertion with real object, fake repository, or integration test |
| Service requests sending a receipt **once** | Call crossing the notification boundary | Mockito `verify(...)` |

Interaction testing makes sense when **the command sent to a collaborator itself** is the committed behavior. Other examples:

- When an order is confirmed, publish exactly one `OrderConfirmed` event.
- When payment is declined, **do not** request sending a success receipt.
- When a user requests account deletion, call the data-deletion port with the right user ID.
- When placing an order, send only one charge request per processing run to prevent duplicate billing.

Conversely, if you only need the final total, `assertEquals(expectedTotal, actualTotal)` is usually clearer than verifying an internal helper like `calculateSubtotal()`. Do not use `verify` simply because an object was created with Mockito.

### Mock, Stub, and Real Object in This Example

In this lesson, the object under test is a **real `CheckoutService`**. We replace two dependencies:

- **PaymentGateway:** a Mockito mock used **as a stub**, because the test configures `true` or `false` responses via `when(...).thenReturn(...)`.
- **ReceiptSender:** a Mockito mock used to **verify interactions**, because the test needs to know whether the service requested sending a receipt with the right arguments and count.

An object created with `mock(...)` can be used for stubbing or verification; the terminology describes its **role in the test**, not only the API call. No spy, database, or Spring context is needed for this lesson.

## 3. Small Application Code for Practice

Suppose the simple business contract is:

1. Each order has an order ID, buyer email, and total amount in cents to avoid floating-point rounding.
2. `CheckoutService` sends a charge request to `PaymentGateway`.
3. If payment is accepted, the service calls `ReceiptSender.sendReceipt(email, orderId)` exactly once and returns `true`.
4. If payment is declined, the service sends no receipt and returns `false`.

We use Java 17+ (since the example uses `record`), JUnit Jupiter, and Mockito. In a real project, place the application classes under `src/main/java` and the test class under `src/test/java`, sharing the `example.checkout` package.

**Application code — `CheckoutService.java` and dependency types:**

~~~java
package example.checkout;

record Order(String id, String email, long totalCents) {}

interface PaymentGateway {
    boolean charge(String orderId, long amountCents);
}

interface ReceiptSender {
    void sendReceipt(String email, String orderId);
}

final class CheckoutService {
    private final PaymentGateway payments;
    private final ReceiptSender receiptSender;

    CheckoutService(
        PaymentGateway payments,
        ReceiptSender receiptSender
    ) {
        this.payments = payments;
        this.receiptSender = receiptSender;
    }

    boolean checkout(Order order) {
        boolean accepted = payments.charge(
            order.id(), order.totalCents()
        );

        if (accepted) {
            receiptSender.sendReceipt(order.email(), order.id());
        }

        return accepted;
    }
}
~~~

To run tests with `@ExtendWith(MockitoExtension.class)`, the project needs JUnit Jupiter and the `mockito-junit-jupiter` artifact in test dependencies, along with a compatible Mockito core. With Spring Boot, `spring-boot-starter-test` typically manages this test dependency bundle; with plain Java, configure JUnit Platform and matching versions in Maven/Gradle. **The test here does not need `@SpringBootTest`** because the service object is instantiated directly.

### Visualizing the Interaction Flow

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as Real CheckoutService
    participant P as PaymentGateway mock
    participant R as ReceiptSender mock
    T->>P: stub charge(...) returns true
    T->>S: checkout(order)
    S->>P: charge(orderId, total)
    P-->>S: true
    S->>R: sendReceipt(email, orderId)
    S-->>T: true
    T->>R: verify sendReceipt(email, orderId)
~~~

**Key point:** the `sendReceipt(...)` call is actually executed inside `checkout(...)` during the **Act** step. `verify(...)` at the end of the test only **inspects the interaction history recorded by Mockito**; it does not send a new receipt.

## 4. Writing the First Test: Arrange – Act – Assert – Verify

Here is a test you can place in `src/test/java/example/checkout/CheckoutServiceTest.java`:

~~~java
package example.checkout;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway payments;

    @Mock
    ReceiptSender receiptSender;

    @Test
    void guiBienNhanMotLanKhiThanhToanThanhCong() {
        // Arrange: create the real object and configure gateway response.
        Order order = new Order(
            "ORD-001", "buyer@example.test", 125_000L
        );
        when(payments.charge("ORD-001", 125_000L))
            .thenReturn(true);

        CheckoutService service =
            new CheckoutService(payments, receiptSender);

        // Act: invoke the behavior under test.
        boolean accepted = service.checkout(order);

        // Assert: check the return value.
        assertTrue(accepted);

        // Verify: check that sending the receipt occurred exactly once.
        verify(receiptSender).sendReceipt(
            "buyer@example.test", "ORD-001"
        );
    }
}
~~~

Read the test step by step:

| Step | Statement | Meaning |
| --- | --- | --- |
| **Arrange** | `@Mock`, `when(payments.charge(...)).thenReturn(true)` | Creates isolated environment and forces gateway to accept payment |
| **Act** | `service.checkout(order)` | Triggers the real code under test |
| **Assert** | `assertTrue(accepted)` | Proves the service's public outcome |
| **Verify** | `verify(receiptSender).sendReceipt(...)` | Proves a receipt request with exact arguments crossed the boundary |

**Why are both checks useful together?** The service might return `true` while forgetting to send the receipt: `assertTrue` still passes, while `verify` catches the bug. Conversely, the service might send the receipt yet return `false`: `verify` passes, while `assertTrue` catches the bug. The two checks target two different parts of the contract.

`MockitoExtension` initializes `@Mock` fields before each test and helps manage stubbing usage. In this test, we pass mocks via constructor, so `@InjectMocks` is unnecessary. Instantiating the real object directly makes it obvious which dependencies are being replaced.

## 5. Understanding `verify` Syntax Accurately

Common syntax:

~~~java
verify(mock).method(expectedArgument1, expectedArgument2);
~~~

In effect, it is equivalent to:

~~~java
verify(mock, times(1))
    .method(expectedArgument1, expectedArgument2);
~~~

`times(1)` is the default when no `VerificationMode` is specified. In the example:

~~~java
verify(receiptSender).sendReceipt(
    "buyer@example.test", "ORD-001"
);
~~~

Mockito looks for calls to `sendReceipt` on **that exact `receiptSender` mock**, compares arguments against the expected values, and requires **exactly one matching call**. Under standard usage, Mockito compares arguments via `equals` when no special argument matcher is used. For value objects, `record` types, or objects with proper `equals`, comparison is predictable.

**Three parts have distinct roles:**

- `verify(receiptSender)`: selects the mock and the default verification rule.
- `.sendReceipt(...)`: selects the method to check; this syntax describes the expected invocation.
- `"buyer@example.test", "ORD-001"`: describes the arguments that must match.

Mockito can report failures such as `Wanted but not invoked` when no matching call occurred, `Argument(s) are different` when arguments mismatch, or count-mismatch messages when called too many times. Exact message wording depends on the Mockito version.

### What Is Proven, and What Is Not?

The check above proves `CheckoutService` **issued a call** to `ReceiptSender` exactly once with the two specified strings. It **does not prove an email actually arrived in an inbox**, does not prove the SMTP adapter works, and does not prove the customer received the message. To test the real mail-sending system, you need an integration or end-to-end test at the appropriate boundary.

Also do not confuse `verify` with `when`:

~~~java
when(payments.charge("ORD-001", 125_000L))
    .thenReturn(true);              // Configure response (stub).

verify(receiptSender).sendReceipt(
    "buyer@example.test", "ORD-001"
);                                // Verify a call occurred.
~~~

Configuring `when(...)` alone is not an assertion. A test without meaningful assertions or verifications can pass green even when business behavior is wrong.

## 6. Verifying Call Counts: Default, `times`, and `never`

A clear way to read common `VerificationMode` options:

| Syntax | What Is Checked | When to Use |
| --- | --- | --- |
| `verify(sender).sendReceipt(email, id)` | Exactly **1 time** with these arguments | When the contract requires one call |
| `verify(sender, times(1)).sendReceipt(email, id)` | Equivalent to row above | When emphasizing the count for readability |
| `verify(sender, times(2)).sendReceipt(email, id)` | Exactly **2 matching calls** | Only when sending twice is actually required |
| `verify(sender, never()).sendReceipt(email, id)` | Zero calls **matching these arguments** | When forbidding that exact interaction |
| `verifyNoInteractions(sender)` | Mock received zero calls of any kind | When all interactions with `sender` are forbidden |
| `verify(sender, atLeastOnce()).sendReceipt(email, id)` | At least one matching call | When upper call count is not a constraint |

For transaction receipts, the default **once** usually makes sense: sending twice could spam the customer with duplicate notifications. Do not relax `times(1)` to `atLeastOnce()` just to make a failing test pass; first determine the valid count per the contract.

For example, suppose a developer accidentally writes:

~~~java
if (accepted) {
    receiptSender.sendReceipt(order.email(), order.id());
    receiptSender.sendReceipt(order.email(), order.id()); // Duplicate-send bug
}
~~~

A test using `verify(receiptSender).sendReceipt(...)` will fail because there are two matching calls, catching the duplicated side-effect bug.

**Scope note:** `verify(sender).method(args)` only checks one specific call signature. If besides the matching call there was another call to a different method or to the same method with different arguments, the current verify **does not automatically forbid** extra interactions. To forbid another action, express that requirement with an appropriate separate check.

## 7. Verifying the Branch That Must Not Be Called

A good test checks not only what must happen on success, but also **side effects that must not happen on failure**.

If the gateway declines the charge, the service must return `false` and send no receipt:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Placed in CheckoutServiceTest, where payments and receiptSender already have @Mock.
@Test
void khongGuiBienNhanKhiThanhToanBiTuChoi() {
    Order order = new Order(
        "ORD-002", "buyer@example.test", 125_000L
    );
    when(payments.charge("ORD-002", 125_000L))
        .thenReturn(false);

    CheckoutService service =
        new CheckoutService(payments, receiptSender);

    boolean accepted = service.checkout(order);

    assertFalse(accepted);
    verifyNoInteractions(receiptSender);
}
~~~

Using `verifyNoInteractions(receiptSender)` is the clearest choice here because the requirement says **do not interact with the receipt sender**.

Compare with:

~~~java
verify(receiptSender, never())
    .sendReceipt("buyer@example.test", "ORD-002");
~~~

The line above only forbids **a call with those exact two arguments**. If the service sent a receipt with a different order ID or email, `never()` with concrete arguments could still pass. When the requirement is "send no receipt at all," `verifyNoInteractions(receiptSender)` is stricter and more accurate when this mock solely serves receipt sending.

If a mock object has methods that are allowed while **only one specific method is forbidden**, you can use `never()` with appropriate matchers, for example:

~~~java
verify(receiptSender, never())
    .sendReceipt(anyString(), anyString());
~~~

Keep in mind `anyString()` **does not match `null`**; if you also want to forbid calls passing `null`, consider a broader matcher like `any()` (appropriately typed) or a wider no-interaction check. Choose the verification mode based on the contract rather than defaulting every test to `never()`.

## 8. Verifying Exact Arguments: Literals, Matchers, and Captors

### Start with Concrete Values

When the email and order ID are known, this is the shortest and clearest form:

~~~java
verify(receiptSender).sendReceipt(
    "buyer@example.test", "ORD-001"
);
~~~

With this example, the test catches sending to the right email with the wrong order ID, or vice versa.

### Use Argument Matchers Only When Flexibility Is Needed

Mockito supports `eq(...)`, `anyString()`, `argThat(...)`, and many other matchers.

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;

verify(receiptSender).sendReceipt(
    eq("buyer@example.test"), anyString()
);
~~~

This checks the exact email while accepting **any non-null string** as the order ID. It fits if order IDs are auto-generated by the system and the current test is **not** meant to verify the order ID value. If the exact order ID matters, this matcher is too broad and can hide bugs.

One Mockito syntax rule: when one parameter uses a matcher in a call, **all remaining parameters in that same call must also be supplied via matchers**.

~~~java
// Valid: both arguments are described using matchers.
verify(receiptSender).sendReceipt(
    eq("buyer@example.test"), eq("ORD-001")
);

// Invalid: mixing a matcher with a raw value.
verify(receiptSender).sendReceipt(
    eq("buyer@example.test"), "ORD-001"
);
~~~

The invalid form can throw `InvalidUseOfMatchersException`. Conversely, when matchers are not needed, you can use **both literals** as in the first test.

### When Should You Use ArgumentCaptor?

`verify` with literals is ideal for small, clear arguments. When a call takes a complex DTO or values built inside the service, `ArgumentCaptor` lets you capture the actual argument and assert the fields you care about.

Small example based on the existing receipt call:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;

import org.mockito.ArgumentCaptor;

// After calling service.checkout(order) in the happy-path test:
ArgumentCaptor<String> emailCaptor =
    ArgumentCaptor.forClass(String.class);

verify(receiptSender).sendReceipt(
    emailCaptor.capture(), eq("ORD-001")
);

assertEquals("buyer@example.test", emailCaptor.getValue());
~~~

This is still **interaction verification**, because the captor only grabs **the argument passed into the mock call**. It does not confirm an email was actually sent and creates no persistent state. In simple examples, `verify(...).sendReceipt("buyer@example.test", "ORD-001")` is cleaner; a captor shines when the argument is an object with many fields to assert.

Do not put a captor inside `when(...)` to guess incoming arguments. Typically stub just enough to run the branch, then capture inside `verify(...)` after the action.

## 9. How Tests Fail and How to Read Failure Messages

Try intentionally changing one line to understand what `verify` means:

| Change in `CheckoutService` | What Happens to the Original Happy-Path Test? | What Was Caught |
| --- | --- | --- |
| Remove `receiptSender.sendReceipt(...)` entirely | `verify` fails because there is no invocation | Missing receipt-sending action |
| Call `sendReceipt(...)` twice | `verify` fails due to too many calls | Duplicate receipt sending |
| Swap `email` and `orderId` when calling | `verify` fails due to wrong arguments | Wrong outbound data |
| Return `false` even when gateway accepts, yet still send receipt | `assertTrue` fails | Wrong public return value |
| Send receipt even when gateway declines | Decline-branch test fails at `verifyNoInteractions` | Side effect on wrong branch |

When you see a Mockito message like "Wanted but not invoked", check in order:

1. **Did Act actually run?** Did the test call `service.checkout(order)` before `verify`?
2. **Is it the right mock?** Is the `receiptSender` passed to the constructor the exact mock being verified?
3. **Did it take the right branch?** If `payments.charge(...)` returned `false`, the receipt branch did not execute.
4. **Are the arguments right?** Check email/order ID ordering, whitespace, types, and `equals`.
5. **Is the count right?** A different number of calls will fail `times(1)`.
6. **Is there an asynchronous call?** If the action runs on another thread after `checkout` returns, verifying immediately may run too early.

**For asynchronous code:** wait for a controlled completion signal, such as a `CompletableFuture` returned from the API or an appropriate synchronization primitive, **and then verify**. Mockito has a `timeout(...)` mechanism, but it should not be used to mask a test design that depends on thread-scheduling luck.

## 10. Common Beginner Mistakes

### Mistake 1: Verifying Before Calling the Code Under Test

~~~java
// Wrong order:
verify(receiptSender).sendReceipt(
    "buyer@example.test", "ORD-001"
);

service.checkout(order);
~~~

At the time of `verify`, the call has not happened yet, so the test fails. Move `verify` below the Act step.

### Mistake 2: Calling `verify` on a Real Object

~~~java
ReceiptSender realSender = new SmtpReceiptSender(/* real config */);

// Invalid if realSender is not a Mockito mock/spy.
verify(realSender).sendReceipt("buyer@example.test", "ORD-001");
~~~

Mockito `verify` operates on mocks/spies created by Mockito. For real implementations, inspect outcomes/state via appropriate APIs or use an integration test. Do not inject mocks into the object under test itself just to verify each of its methods.

### Mistake 3: Not Using the Prepared Mock

~~~java
ReceiptSender senderInTest = mock(ReceiptSender.class);

// Setup bug: service is constructed with a different sender.
CheckoutService service =
    new CheckoutService(payments, anotherSender);

service.checkout(order);

// Verifying senderInTest with zero calls will fail.
verify(senderInTest).sendReceipt(
    "buyer@example.test", "ORD-001"
);
~~~

Always check the **object identity** injected into the service. This mistake often occurs when mixing two mock-creation styles, or when a Spring context injects a bean different from the `@Mock` field in the test.

### Mistake 4: Stubbing Only and Assuming Interactions Were Checked

~~~java
when(payments.charge("ORD-001", 125_000L))
    .thenReturn(true);

// No Act call yet and no assertion/verification either.
~~~

Stubbing only provides fake responses to prepare execution conditions. It does not check whether `sendReceipt` happened.

### Mistake 5: Verifying Everything Out of Fear of Missing Something

~~~java
verify(payments).charge("ORD-001", 125_000L);
verify(receiptSender).sendReceipt(
    "buyer@example.test", "ORD-001"
);
// Plus verifying every internal getter/helper...
~~~

This is not always wrong, yet verifications should reflect **the contract**. If the primary requirement is sending a receipt after successful payment, focus on the receipt and return value. If each checkout must also send at most one charge command, verifying `payments.charge(...)` once is valuable too.

### Mistake 6: Overusing `verifyNoMoreInteractions`

~~~java
verify(receiptSender).sendReceipt(
    "buyer@example.test", "ORD-001"
);
verifyNoMoreInteractions(receiptSender);
~~~

`verifyNoMoreInteractions` forbids any **unverified** call on that mock. It is helpful if the contract truly forbids any extra interaction; using it in every test causes tests to fail when a valid action is added without altering business requirements. **Do not add it just "to be safe."**

### Mistake 7: Confusing Matching Call Count with Total Calls

`verify(receiptSender).sendReceipt("buyer@example.test", "ORD-001")` confirms one call matching those arguments; it does not claim the entire mock received only a single call across all situations. When an interface has multiple capabilities, clearly decide which interactions are forbidden and which are allowed.

## 11. Verifying Just Enough So Tests Stay Resilient to Refactoring

Mockito is especially useful when a dependency is a **boundary with business meaning**: sending email, publishing events, requesting charges, calling HTTP clients, or interacting with storage. These boundaries can be hard to observe from return values alone.

Even so, tests bound tightly to every internal call become fragile. Compare:

| Test Reflecting the Contract | Test Coupled to Implementation Details |
| --- | --- |
| `verify(sender).sendReceipt(expectedEmail, expectedId)` when required to send receipt once | Verify call counts of every string-formatting helper before building the email |
| `verify(paymentGateway).charge(expectedId, expectedAmount)` when charge count is a risk | Verify the call order of every intermediate calculation |
| `verifyNoInteractions(sender)` when payment is declined | `verifyNoMoreInteractions` on all dependencies in every test |
| `assertEquals(expectedTotal, actualTotal)` for pure calculation | Mock an adder and verify it was called while never asserting the return value |

Self-check question before adding a `verify`:

> If we change the algorithm or class split while still performing the exact behavior users care about, should this verification still pass?

If the answer is **yes**, yet the test would fail due to changing helper calls, consider replacing that verification with an output/state assertion. Conversely, if a change makes the payment gateway receive the wrong amount or sends the receipt twice, `verify` needs to catch that bug.

**Place tests at stable boundaries:** in this lesson, `ReceiptSender` is an application-defined port. Verifying at this port detects whether the service requested sending a receipt without depending on the specific email provider inside the adapter. A separate integration test is responsible for verifying the real adapter.

## 12. No Spring Context Needed to Verify a Call

The first test creates a real `CheckoutService` via constructor and uses Mockito `@Mock`; it runs as a plain Java unit test. Even in a Spring Boot project, the same approach applies whenever you only need to test service logic.

Use `@SpringBootTest` only when you genuinely need to verify Spring wiring, configuration, or integrated behavior inside an `ApplicationContext`. In a Spring context test, plain `@Mock` **does not automatically replace** beans injected by Spring into the service. With Spring Framework 6.2+ and modern Spring Boot, you can use Spring Test's `@MockitoBean` to replace a bean in the context, though that is a different problem from verifying a single call in an isolated unit test.

How to keep the first test simple:

1. Do not start a server or database.
2. Do not boot a Spring container.
3. Instantiate one real service and two Mockito mocks.
4. Stub just the response needed for the branch under test.
5. Act once; assert the outcome and verify one important interaction.

## 13. Self-Practice Exercises

**Exercise A — Missing call.** Delete the `receiptSender.sendReceipt(...)` line in `CheckoutService` and run `guiBienNhanMotLanKhiThanhToanThanhCong`. Where does the test fail? Why doesn't `assertTrue(accepted)` alone catch the bug?

**Exercise B — Duplicate call.** Call `sendReceipt(...)` twice in the success branch. Predict the result of `verify(receiptSender).sendReceipt(...)`. Try rewriting it as `verify(receiptSender, times(1)).sendReceipt(...)` and compare: does the result change?

**Exercise C — Wrong arguments.** Swap `order.email()` and `order.id()` in the receipt-sending call. Explain why Mockito fails the test. Try writing the verification using `eq(...)` for both parameters.

**Exercise D — Declined branch.** Write a test where the gateway returns `false`. Check the result with `assertFalse` and forbid any call to `ReceiptSender`. Explain why `verifyNoInteractions` is usually better than `never()` with specific arguments in this situation.

**Exercise E — Avoiding brittle tests.** Someone suggests adding a verification that the service calls a `normalizeEmail()` helper once. If the business requirement is only to send the receipt to the right email, what would you check instead? Why?

**Exercise F — ArgumentCaptor.** Keep the happy-path test, but replace literal verification with a captor for the email combined with `eq("ORD-001")` for the order ID. Which assertion proves the right email was passed? What can you still not conclude about whether the email was successfully delivered over the network?

### Answer Guide

| Exercise | Outcome or Key Point |
| --- | --- |
| A | `verify` reports no invocation; return value may still be `true` |
| B | Both `verify(mock).method(...)` and `verify(mock, times(1)).method(...)` fail because two matching calls occurred |
| C | Wrong arguments fail `verify`; when using matchers, every parameter in the call must use a matcher |
| D | `assertFalse` + `verifyNoInteractions(receiptSender)` accurately expresses not sending any receipt |
| E | Assert public behavior or verify data reaching `ReceiptSender` without binding to internal helpers |
| F | `emailCaptor.getValue()` reflects the argument passed to the mock; it does not prove the real adapter succeeded in sending mail |

## 14. Checklist for a Valuable `verify` Test

- [ ] I identified which invocations are part of the business contract.
- [ ] The object under test is the real implementation; only dependencies needing isolation use test doubles.
- [ ] Dependency responses are clearly stubbed when they affect the branch under test.
- [ ] The **Act** step runs before calling `verify`.
- [ ] I am verifying the exact mock instance injected into the service.
- [ ] Method name, parameter order, and expected values are accurate.
- [ ] The default count of once is genuinely what I want to verify.
- [ ] For forbidden branches, I chose properly between `never()` and `verifyNoInteractions(...)`.
- [ ] If matchers are used, all arguments in the call are validly expressed with matchers.
- [ ] The test includes outcome/state assertions when those are part of what must be proven.
- [ ] The test will not fail simply because an internal helper is legitimately refactored.
- [ ] I understand `verify` proves **the command crossed the mock**, not that external system effects completed.

### References

- [Mockito documentation — verification, stubbing, and argument matchers](https://site.mockito.org/)
- [Mockito API — `verify`, `times`, `never`, and `ArgumentCaptor`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [JUnit User Guide — writing and running Jupiter tests](https://docs.junit.org/current/user-guide/)
- [Mockito JUnit Jupiter — `MockitoExtension`](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org.mockito.junit.jupiter/org/mockito/junit/jupiter/MockitoExtension.html)

---

**Key takeaway:** `verify(mock).method(expectedArguments)` is a concise way to state that **an important invocation must happen exactly once with the right arguments**. Use it after the Act step, combine it with assertions when needed, and verify only interactions belonging to the contract. When tests focus on observable behavior rather than implementation details, Mockito catches real defects while keeping tests resilient across refactors.
