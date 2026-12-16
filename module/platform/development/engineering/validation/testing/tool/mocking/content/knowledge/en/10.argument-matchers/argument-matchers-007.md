# Building an ArgumentMatcher with Clear Error Messages

## 1. Why Do We Need a Matcher with a Clear Description?

In Java unit tests with Mockito, we often isolate repositories, HTTP clients, or payment gateways using **mocks**. When verifying data sent from a service to a dependency, you can combine `verify(...)` with `argThat(...)`. This is especially useful when the argument is an object with many properties.

For example:

~~~java
verify(paymentGateway).charge(argThat(command ->
    command != null
        && command.amountCents() == 259_900L
        && "VND".equals(command.currency())));
~~~

This works conceptually, yet if the test fails, a long lambda expression may not provide a clear **description of the expected condition** in Mockito's failure output. Readers struggle to see exactly what kind of payment command the test wanted, especially when multiple properties must match.

The solution is to build a **dedicated, clearly named `ArgumentMatcher<T>` that checks conditions in `matches(T)` and provides the expected description via `toString()`**. When verification fails due to mismatched arguments, Mockito includes this description in the *wanted invocation* section, making it easy to compare against the actual call.

Lesson objectives:

- Write a null-safe `ArgumentMatcher<ChargeCommand>` with clear business meaning.
- Use the matcher in `verify` to check arguments sent to a payment gateway.
- Override `toString()` so error messages display **the expected conditions**.
- Know when to use a matcher vs. `ArgumentCaptor` combined with assertions having specific messages.
- Keep tests focused on contracts, avoiding over-coupling to internal structure that makes tests brittle on refactoring.

## 2. How `ArgumentMatcher<T>` Works

`org.mockito.ArgumentMatcher<T>` is a functional interface with the method:

~~~java
boolean matches(T argument);
~~~

In a custom matcher, return:

- `true` when the actual argument meets the desired conditions;
- `false` when the argument does not fit, including `null` if the contract forbids `null`.

`matches(...)` **should be a pure function**: do not mutate the argument, write to a database, make network calls, or depend on call order. Mockito may evaluate a matcher multiple times while locating matching calls or formatting failure messages.

A matcher can also override `Object.toString()` to describe **the expected condition**. Unlike some other matcher libraries, Mockito does not require a `describeMismatch(...)` method and does not expect you to store mismatch state inside the matcher.

| Component | Role | Example |
| --- | --- | --- |
| `matches(actual)` | Decides whether the actual argument matches. | Comparing order ID, amount, currency. |
| `toString()` | Describes the expected condition for failure messages. | "payment command with amountCents=259900 and currency=VND". |
| `argThat(matcher)` | Registers the matcher in a Mockito call. | `verify(gateway).charge(argThat(matcher))`. |
| `ArgumentCaptor` | Captures the actual argument to check via separate assertions. | Comparing individual fields with specific messages. |

**Note:** `toString()` describes what was *expected*, while Mockito usually prints the *actual* call using the argument's string representation. Therefore, giving input objects a readable `toString()`—such as a Java `record`—also makes diagnostics clearer.

## 3. Scenario: Checking a Payment Command Going Through an Integration Port

Suppose `CheckoutService` reads an order and constructs a payment command. Business rules:

1. The order must exist and be payable.
2. When paying, the service passes the exact order ID, amount, and currency to `PaymentGateway`.
3. The command must carry a deterministic idempotency key derived from the order ID so the gateway can handle duplicate requests under its contract.
4. When the order is locked, the service does not call the payment gateway.

`CheckoutService` is **the real object under test**, while `OrderStore` and `PaymentGateway` are mocked. We only want to prove the service constructs the right command and handles business branches; no real payment provider connection is needed.

The example uses **Java 17**, **JUnit Jupiter 5**, and **Mockito 5**. Sample Maven test dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

These versions are pinned examples; in a real project, use versions managed by your build and a test runner supporting JUnit Platform.

## 4. Creating a Custom Matcher with `matches` and `toString`

Create `src/test/java/demo/DescriptiveArgumentMatcherTest.java`. The full sample class below is self-contained, including the service, two ports, and the matcher so their relationships are clear.

~~~java
package demo;

import java.util.Objects;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentMatcher;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class DescriptiveArgumentMatcherTest {

    record Order(String id,
                 long amountCents,
                 String currency,
                 boolean payable) {}

    record ChargeCommand(String orderId,
                         long amountCents,
                         String currency,
                         String idempotencyKey) {}

    interface OrderStore {
        Optional<Order> findById(String orderId);
    }

    interface PaymentGateway {
        boolean charge(ChargeCommand command);
    }

    static final class CheckoutService {
        private final OrderStore orders;
        private final PaymentGateway payments;

        CheckoutService(OrderStore orders, PaymentGateway payments) {
            this.orders = orders;
            this.payments = payments;
        }

        boolean pay(String orderId) {
            Order order = orders.findById(orderId)
                .orElseThrow(() ->
                    new IllegalArgumentException("Order not found"));

            if (!order.payable()) {
                throw new IllegalStateException(
                    "Order is not payable");
            }

            ChargeCommand command = new ChargeCommand(
                order.id(),
                order.amountCents(),
                order.currency(),
                "charge:" + order.id());

            return payments.charge(command);
        }
    }

    static final class ExpectedChargeMatcher
            implements ArgumentMatcher<ChargeCommand> {

        private final ChargeCommand expected;

        ExpectedChargeMatcher(ChargeCommand expected) {
            this.expected = Objects.requireNonNull(expected);
        }

        @Override
        public boolean matches(ChargeCommand actual) {
            return actual != null
                && Objects.equals(expected.orderId(), actual.orderId())
                && expected.amountCents() == actual.amountCents()
                && Objects.equals(expected.currency(), actual.currency())
                && Objects.equals(
                    expected.idempotencyKey(), actual.idempotencyKey());
        }

        @Override
        public String toString() {
            return "payment command with orderId=" + expected.orderId()
                + ", amountCents=" + expected.amountCents()
                + ", currency=" + expected.currency()
                + ", idempotencyKey=" + expected.idempotencyKey();
        }
    }

    @Mock
    OrderStore orders;

    @Mock
    PaymentGateway payments;

    @Test
    void sendsCorrectPaymentCommand() {
        Order order = new Order("ord-42", 259_900L, "VND", true);
        when(orders.findById("ord-42"))
            .thenReturn(Optional.of(order));
        when(payments.charge(any(ChargeCommand.class)))
            .thenReturn(true);

        CheckoutService service = new CheckoutService(orders, payments);
        assertTrue(service.pay("ord-42"));

        ChargeCommand expected = new ChargeCommand(
            "ord-42", 259_900L, "VND", "charge:ord-42");

        verify(payments).charge(
            argThat(new ExpectedChargeMatcher(expected)));
    }

    @Test
    void doesNotChargeLockedOrder() {
        Order order = new Order("ord-43", 50_000L, "VND", false);
        when(orders.findById("ord-43"))
            .thenReturn(Optional.of(order));

        CheckoutService service = new CheckoutService(orders, payments);
        assertThrows(IllegalStateException.class,
            () -> service.pay("ord-43"));

        verifyNoInteractions(payments);
    }
}
~~~

Inside the matcher:

- `Objects.equals(...)` prevents errors when a reference property can be `null`.
- `actual != null` is checked before accessing properties, ensuring the matcher does not throw `NullPointerException` if the call passes `null`.
- `matches(...)` only returns the matching result, without calling `assertEquals(...)` or writing errors to shared state.
- `toString()` describes **the four properties the test considers part of the contract**. Put only safe information into error messages; avoid printing tokens, passwords, or sensitive data.

The success test uses a relatively broad stub `any(ChargeCommand.class)` so the payment gateway returns `true` for any properly typed command. **Verification** then uses the specific matcher to check that the service built the right command. Separating them ensures that when data is wrong, the error points directly to the mismatched argument rather than failing earlier due to the mock returning default `false`.

The locked-order test does not stub the payment gateway; it verifies the behavior **never calls the gateway**. Do not stub methods that the tested branch does not use.

Run the test in a Maven project configured for JUnit Jupiter:

~~~powershell
mvn -Dtest=DescriptiveArgumentMatcherTest test
~~~

Expected output for the example code is **2 tests run, 0 failures, 0 errors**.

## 5. Inspecting the Failure Message When One Property Is Wrong

To observe diagnostics, inside `sendsCorrectPaymentCommand`, **temporarily** change the expected currency in verification to `"USD"`:

~~~java
ChargeCommand wrongExpectation = new ChargeCommand(
    "ord-42", 259_900L, "USD", "charge:ord-42");

verify(payments).charge(
    argThat(new ExpectedChargeMatcher(wrongExpectation)));
~~~

This is **an intentional failure experiment**, temporarily replacing the two lines creating `expected` and calling `verify` in the success test; do not leave it in the final version.

Mockito's output conveys something like:

~~~text
Wanted but not invoked:
payments.charge(
    payment command with orderId=ord-42,
    amountCents=259900, currency=USD,
    idempotencyKey=charge:ord-42
);

Actual invocation:
payments.charge(
    ChargeCommand[orderId=ord-42, amountCents=259900,
    currency=VND, idempotencyKey=charge:ord-42]
);
~~~

This is **an illustration**, not the exact output string of a specific Mockito release. Layout, line wrapping, and how the actual invocation is formatted vary across versions and invocation counts. Still, the text from the matcher's `toString()` makes the **wanted** section far clearer.

Looking at the message, you immediately see the issue: `currency=USD` was expected while the object actually sent by the service had `currency=VND`. Without overriding `toString()`, Mockito might only display a generic matcher description or an obscure type name.

**Distinguishing two failure types:** when `matches(...)` returns `false`, Mockito reports an argument mismatch during verification. If you throw `AssertionError` inside `matches(...)`, the test can abort mid-matching, losing the **wanted/actual** context Mockito provides. Therefore, matchers should return a boolean; keep assertions at the test layer.

## 6. `toString()` Should Describe the Contract, Not List Every Field

In practice, DTOs can carry `traceId`, timestamps, metadata, or debug information. Not every property is worth verifying.

| Property | Should match strictly? | Reason |
| --- | --- | --- |
| `orderId` | Usually yes | Must charge the right order. |
| `amountCents` | Yes | Wrong amount is a critical business bug. |
| `currency` | Yes | Wrong currency affects payment processing. |
| `idempotencyKey` | Yes if committed by the system | Ensures retries for the same order produce consistent keys. |
| Random `traceId` | Usually no | Value changes every run unless part of the test contract. |
| Field order in DTO | No | Implementation detail unrelated to command meaning. |

Name matchers after their intent: `ExpectedChargeMatcher`, `ValidShipmentMatcher`, or `RequestWithRequiredHeaders`. A matcher that carries business meaning and accurately describes its conditions is usually more resilient than a chain of predicates checking the entire deep structure.

If a matcher starts accumulating many conditional branches or reading environment data, it may be a sign that the test is trying to verify too much at once. Split into meaningful assertions or choose an appropriate integration test level.

## 7. When Should You Use `ArgumentCaptor` and Assertions Instead of a Matcher?

`ArgumentMatcher` answers: *"Was there a call whose argument satisfied this condition?"* If you want to know **exactly which fields differed and why**, `ArgumentCaptor` combined with JUnit Jupiter's `assertAll` usually produces more detailed diagnostics.

In the test after calling `service.pay("ord-42")`, you can **replace the matcher verification** with:

~~~java
ArgumentCaptor<ChargeCommand> captor =
    ArgumentCaptor.forClass(ChargeCommand.class);

verify(payments).charge(captor.capture());
ChargeCommand actual = captor.getValue();

assertAll("ChargeCommand sent to payment gateway",
    () -> assertEquals("ord-42", actual.orderId(), "orderId"),
    () -> assertEquals(259_900L, actual.amountCents(), "amountCents"),
    () -> assertEquals("VND", actual.currency(), "currency"),
    () -> assertEquals(
        "charge:ord-42", actual.idempotencyKey(), "idempotencyKey"));
~~~

Import `org.mockito.ArgumentCaptor` and the JUnit assertions as in the main example. `assertAll(...)` collects multiple failed assertions and displays the label of every field that differed from expectations. The captor only has data to inspect when `charge(...)` was actually called; if the service did not call the gateway, `verify(...)` fails before reaching the assertions.

Choose based on your goal:

| Need | Approach |
| --- | --- |
| Verify a concise business rule reused across multiple tests | Named matcher with a clear `toString()`. |
| Compare individual properties and see detailed mismatch messages | `ArgumentCaptor` + `assertEquals` / `assertAll`. |
| Compare an object with reliable value-based `equals(...)` | `verify(gateway).charge(expected)` may suffice, no matcher needed. |
| Verify only the service's return value | Prefer output assertions; do not verify internal interactions unnecessarily. |

For a Java `record`, default `equals` and `toString` already compare and display components by value. If the contract genuinely requires **the entire record to match identically**, `verify(gateway).charge(expected)` can be shorter and even easier to diagnose than a custom matcher.

## 8. Matchers for Multi-Parameter Methods: Avoid Mixing Literals

In Mockito, if one argument of **the same call** uses a matcher, all remaining arguments must also use matchers, including `eq(...)` for fixed values.

Suppose another gateway has the signature:

~~~java
interface RegionalPaymentGateway {
    boolean charge(String region, ChargeCommand command);
}
~~~

When a test has a mock `regionalGateway`:

~~~java
verify(regionalGateway).charge(
    eq("HCM"),
    argThat(new ExpectedChargeMatcher(expected)));
~~~

Both arguments use matchers: `eq("HCM")` and `argThat(...)`. Writing `charge("HCM", argThat(...))` causes `InvalidUseOfMatchersException` at runtime because a literal and a matcher were mixed in the same invocation. The same rule applies to `when(...)` and `doReturn(...).when(...)`.

Never invoke matchers outside stubbing or verification contexts—for example, to assign a real value to a variable: `argThat(...)` registers a condition with Mockito rather than generating a business object for the service to use.

## 9. Common Mistakes When Writing Custom Matchers

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Not overriding `toString()` | The `wanted` message can be generic. | Return a concise description with key properties and expected values. |
| Accessing `actual.field()` when `actual == null` | `NullPointerException` inside the matcher. | Check `null` first before accessing properties. |
| Calling `assertEquals(...)` inside `matches` | Test aborts mid-matching, hiding wanted/actual context. | Return `true`/`false` in the matcher; assert in the test. |
| Matcher updates `lastMismatch` or uses shared state | Diagnostics may be corrupted when Mockito calls the matcher multiple times. | Keep matchers immutable; for per-field diffs use captor + `assertAll`. |
| Matcher checks too many incidental fields | Refactoring DTO or changing metadata breaks tests despite intact contract. | Check only fields required by the behavior. |
| Stubbing with an overly tight matcher in Arrange | Unexpected calls get default values, causing failures before verification. | When testing outgoing data, stub broadly enough to enter the branch, then verify tightly. |
| Using matchers in place of integration tests | Tests stay green even if real protocol/API breaks. | Add contract or integration tests for real adapters. |

`MockitoExtension` helps detect unused stubs or mismatched stub arguments in some strict-stubbing scenarios, but **it cannot guarantee** that a matcher reflects the real external system's contract.

## 10. Practice Exercises and Completion Criteria

Try the following steps with `DescriptiveArgumentMatcherTest`:

1. Keep the passing test from Section 4 and verify it passes with `currency=VND`, `amountCents=259900`.
2. Temporarily change the expectation to `currency=USD` as in Section 5; read the failure output and locate the **wanted** and **actual** lines. Restore `VND`.
3. Remove the matcher's `toString()` override, rerun the intentionally failing test, and compare message readability. Then restore `toString()`.
4. Add a test for the unpayable-order branch; confirm `verifyNoInteractions(payments)` passes without any matcher.
5. Replace `verify(...argThat(...))` with `ArgumentCaptor` and `assertAll`. Intentionally set the wrong `amountCents` in the assertion to observe JUnit pinpointing which field differed.

Evaluate your tests with three questions: **(1)** When the matcher fails, can a reader immediately see what condition was expected? **(2)** Is `matches` pure, null-safe, and checking only the contract? **(3)** Are there any assertions or verifications checking unnecessary details that would break on refactoring?

**Key takeaway:** a good `ArgumentMatcher<T>` does more than compare accurately; it helps readers understand **why a call did not match**. Return a boolean from `matches`, override `toString()` to describe expectations, and use the matcher in `verify` when business conditions must be verified. When per-field comparison is needed, `ArgumentCaptor` combined with labeled assertions is an effective complement.
