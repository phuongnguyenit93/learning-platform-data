# Verifying Calls with Concrete Parameters and Matchers

In Java unit tests with Mockito, **stubbing** controls a dependency's results, while **interaction verification** answers the question: *did the unit under test send the right call to its collaborator?* It is not enough to know a payment gateway was called; sometimes we must know it was called with the **exact order ID and exact amount**, or that the system sent a notification to the **exact recipient with a body containing the transaction ID**.

Mockito provides the syntax `verify(mock).method(arguments)` to check interactions on a mock. We can use **concrete arguments** when the entire value is part of the contract, or use **argument matchers** such as `eq(...)`, `anyString()`, `contains(...)`, `startsWith(...)`, and `argThat(...)` when only part of a value must satisfy a condition.

The key point is **just-enough verification**: verify business-meaningful requirements without turning unit tests into a line-by-line mirror of the implementation. A test that only verifies without result assertions can still miss bugs, while a test that verifies every getter and every call order breaks easily during refactoring.

## 1. Learning Objectives

After this lesson, you can:

1. Use `verify(mock).method(value)` to check a call with concrete parameters.
2. Distinguish **value equality** (`equals`) from **reference identity** (`same`).
3. Combine `eq` with `anyString`, `contains`, `startsWith`, `endsWith`, `matches`, and `argThat`.
4. Avoid `InvalidUseOfMatchersException` when a call has multiple parameters.
5. Use `times(n)`, `never()`, and `verifyNoInteractions(...)` appropriately for each business branch.
6. Choose `ArgumentCaptor` or outcome assertions when they express requirements more clearly than matchers.
7. Distinguish an interaction **requested on a mock** from a side effect **actually succeeding in an external system**.
8. Write JUnit 5/Mockito unit tests for a real service covering success, out-of-stock, invalid input, and declined payment scenarios.

## 2. What Does Verify Check?

When a method of a real service calls a mock dependency, Mockito records the method name and call arguments. After the execution step (*Act*), the test can compare the recorded calls against expectations:

```java
verify(paymentGateway).charge("ORDER-7", 250_000L);
```

This means: there must exist **exactly one** `charge(...)` call matching those two parameters. It is shorthand for:

```java
verify(paymentGateway, times(1)).charge("ORDER-7", 250_000L);
```

The count rules are important:

- `verify(mock).method(args)` checks for **one matching call** by default.
- `verify(mock, times(2)).method(args)` checks for **two matching calls**.
- `verify(mock, never()).method(args)` checks for **zero matching calls**.
- **Other** calls on the mock do not automatically make a separate verification fail; to forbid them, state an additional requirement rather than assuming all other interactions are invalid.

`verify(...)` **does not invoke the business method on a real dependency**. It only checks the interaction history recorded by Mockito. Thus `verify(paymentGateway).charge(...)` does not prove money was actually charged; that belongs to integration/contract tests of the payment adapter.

```mermaid
flowchart LR
    T["Arrange: create mock, stub needed responses"] --> A["Act: run real service"]
    A --> M["Service calls method on mock"]
    M --> R["Mockito records method and arguments"]
    R --> V["Assert outcome and verify interactions"]
    V --> D{"Matching call and right count?"}
    D -- "Yes" --> P["Verification passes"]
    D -- "No" --> F["Verification fails"]
```

## 3. Concrete Arguments: Default Choice When Exact Values Matter

If the requirement is "charge 250,000 VND for order `ORDER-7`," express it directly:

```java
verify(paymentGateway).charge("ORDER-7", 250_000L);
```

Mockito compares parameters using the corresponding **equality** mechanism, without requiring both objects to be the same instance. For `String`, string content is compared with `equals`; for Java records, `equals` is compiler-generated from the components.

Example:

```java
record PaymentCommand(String orderId, long amountVnd) {}

interface PaymentCommandPort {
    void submit(PaymentCommand command);
}

PaymentCommandPort commands = mock(PaymentCommandPort.class);
commands.submit(new PaymentCommand("ORDER-7", 250_000L));

verify(commands).submit(new PaymentCommand("ORDER-7", 250_000L));
```

The two `PaymentCommand` objects are different instances yet **equal by value**, so verification succeeds. This is an example observing the mock directly to illustrate `equals`; real application tests should **call the real service** and verify the interactions the service produces.

If an object type does not override `equals` by value (Java classes default to identity), consider using a value object/record, `argThat(...)`, or `ArgumentCaptor`. Do not automatically reach for `same(...)` to solve a problem that needs content comparison.

## 4. Practical Example: Ordering, Charging, and Sending Notifications

We create a real service with three external boundary dependencies: inventory check, payment charging, and notification sending. The example uses Java 17 and JUnit 5.

### 4.1. Defining Java Contracts

```java
record PurchaseOrder(
        String orderId,
        String sku,
        int quantity,
        long totalVnd,
        String email) {
}

record ChargeReceipt(String transactionId) {}

enum PurchaseStatus {
    PAID,
    OUT_OF_STOCK
}

record PurchaseResult(PurchaseStatus status, String transactionId) {}

interface InventoryGateway {
    boolean isAvailable(String sku, int quantity);
}

interface PaymentGateway {
    ChargeReceipt charge(String orderId, long amountVnd);
}

interface MessageGateway {
    void send(String recipient, String subject, String body);
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}

final class PurchaseService {
    private final InventoryGateway inventory;
    private final PaymentGateway payments;
    private final MessageGateway messages;

    PurchaseService(
            InventoryGateway inventory,
            PaymentGateway payments,
            MessageGateway messages) {
        this.inventory = java.util.Objects.requireNonNull(inventory);
        this.payments = java.util.Objects.requireNonNull(payments);
        this.messages = java.util.Objects.requireNonNull(messages);
    }

    PurchaseResult place(PurchaseOrder order) {
        if (order == null
                || order.orderId() == null || order.orderId().isBlank()
                || order.sku() == null || order.sku().isBlank()
                || order.quantity() <= 0
                || order.totalVnd() <= 0
                || order.email() == null || order.email().isBlank()) {
            throw new IllegalArgumentException("Invalid purchase order");
        }

        if (!inventory.isAvailable(order.sku(), order.quantity())) {
            return new PurchaseResult(PurchaseStatus.OUT_OF_STOCK, null);
        }

        ChargeReceipt receipt =
                payments.charge(order.orderId(), order.totalVnd());

        String subject = "Order " + order.orderId() + " paid";
        String body = "Transaction ID: " + receipt.transactionId()
                + "; Total: " + order.totalVnd() + " VND";

        messages.send(order.email(), subject, body);
        return new PurchaseResult(
                PurchaseStatus.PAID, receipt.transactionId());
    }
}
```

**Important business rules:** invalid orders are rejected before calling dependencies; out-of-stock orders do not charge or send notifications; successful payment notifies the exact recipient with payment details; when the payment gateway throws an error, no success notification may be sent.

### 4.2. Complete Test Class

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.contains;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PurchaseServiceTest {
    @Mock InventoryGateway inventory;
    @Mock PaymentGateway payments;
    @Mock MessageGateway messages;

    PurchaseService service;

    @BeforeEach
    void setUp() {
        service = new PurchaseService(inventory, payments, messages);
    }

    private PurchaseOrder order(String id, int quantity) {
        return new PurchaseOrder(
                id, "BOOK-9", quantity, 250_000L, "lan@example.test");
    }

    @Test
    void chargesRightAmountAndSendsNotificationOnSuccess() {
        when(inventory.isAvailable("BOOK-9", 2)).thenReturn(true);
        when(payments.charge("ORDER-7", 250_000L))
                .thenReturn(new ChargeReceipt("TX-99"));

        PurchaseResult actual = service.place(order("ORDER-7", 2));

        assertEquals(new PurchaseResult(PurchaseStatus.PAID, "TX-99"),
                actual);
        verify(inventory).isAvailable("BOOK-9", 2);
        verify(payments).charge("ORDER-7", 250_000L);
        verify(messages).send(
                eq("lan@example.test"),
                eq("Order ORDER-7 paid"),
                contains("Transaction ID: TX-99")
        );
    }

    @Test
    void doesNotChargeOrNotifyWhenOutOfStock() {
        when(inventory.isAvailable("BOOK-9", 2)).thenReturn(false);

        PurchaseResult actual = service.place(order("ORDER-8", 2));

        assertEquals(
                new PurchaseResult(PurchaseStatus.OUT_OF_STOCK, null),
                actual);
        verify(inventory).isAvailable("BOOK-9", 2);
        verifyNoInteractions(payments, messages);
    }

    @Test
    void rejectsInvalidInputWithoutCallingExternalSystems() {
        assertThrows(IllegalArgumentException.class,
                () -> service.place(order("ORDER-9", 0)));

        verifyNoInteractions(inventory, payments, messages);
    }

    @Test
    void doesNotNotifySuccessWhenPaymentIsDeclined() {
        when(inventory.isAvailable("BOOK-9", 1)).thenReturn(true);
        when(payments.charge("ORDER-10", 250_000L))
                .thenThrow(new PaymentDeclinedException("Card declined"));

        assertThrows(PaymentDeclinedException.class,
                () -> service.place(order("ORDER-10", 1)));

        verify(payments).charge("ORDER-10", 250_000L);
        verifyNoInteractions(messages);
    }
}
```

In the success test, the two calls to `inventory` and `payments` are verified with **concrete arguments**, because SKU, quantity, order ID, and amount must be exact. For the notification, recipient and subject are checked exactly with `eq`, while the body only needs to contain the transaction ID; this allows adding non-critical text without breaking the test.

In the error branches, `verifyNoInteractions(...)` protects the requirement of **no side effects**. Do not stub `messages.send(...)` to succeed because a `void` method on a mock already does nothing by default.

## 5. Verify Syntax with Matchers and Argument Coordination Rules

`MessageGateway.send(...)` takes three parameters. Mockito requires: **if one argument uses a matcher, then all arguments of that same call must use matchers**.

**Wrong:**

```java
verify(messages).send(
        "lan@example.test",  // Literal is not a matcher.
        "Order ORDER-7 paid",
        contains("TX-99")    // Matcher.
);
```

This snippet can cause `InvalidUseOfMatchersException` because the number of registered matchers does not match the method's parameter count.

**Right:**

```java
verify(messages).send(
        eq("lan@example.test"),
        eq("Order ORDER-7 paid"),
        contains("TX-99")
);
```

**Also right when checking all exact values:** no matchers are needed at all.

```java
verify(messages).send(
        "lan@example.test",
        "Order ORDER-7 paid",
        "Transaction ID: TX-99; Total: 250000 VND"
);
```

The second option is tighter and will fail if non-contract phrasing changes. Choose according to the actual requirement, not how many matchers you can write.

The same rule applies to stubbing:

```java
when(payments.charge(eq("ORDER-7"), anyLong()))
        .thenReturn(new ChargeReceipt("TX-99"));
```

This requires `import static org.mockito.ArgumentMatchers.anyLong;`. However, if the **exact amount** is a business requirement worth protecting, stub `charge("ORDER-7", 250_000L)` instead of `anyLong()` to avoid accidentally accepting wrong amounts.

## 6. Common Matchers and Practical Meaning

| Matcher | Matching condition | When to use |
| --- | --- | --- |
| `eq("ORDER-7")` | Equal in value per `equals` | Order ID, email, or status must be exact |
| `anyString()` | Any **non-null** string, including empty string | String content is genuinely irrelevant to the scenario |
| `anyLong()`, `anyInt()` | Corresponding primitive value | Numeric parameter is not part of the contract under test |
| `any(PaymentCommand.class)` | A **non-null** instance of the matching type | Only care that a type-valid command was supplied |
| `contains("TX-99")` | String contains the literal substring | Body contains the transaction ID |
| `startsWith("Order ORDER-7")` | String starts with the literal prefix | Formatting requirement at the start of a message |
| `endsWith("VND")` | String ends with the literal suffix | Unit requirement at the end of a message |
| `matches("TX-\\d{2}")` | Regex matches the **entire string** | Transaction ID follows a specific format |
| `isNull()` | Actual argument is `null` | Contract permits or requires null |
| `notNull()` | Actual argument is not `null` | Do not care about other contents |
| `argThat(predicate)` | Custom condition returning `true` | Checking multiple fields or special rules |
| `same(instance)` | **Same reference** as `instance` | Identity itself is truly the contract |

Be careful with `anyString()` and `any(Class)`: in modern Mockito, type-checking matchers **do not match `null`**. The zero-argument `any()` can match `null`; when checking nullability explicitly, write `isNull()` or `nullable(String.class)` to state intent clearly.

Literal string matchers are case-sensitive and whitespace-sensitive. `matches(...)` takes a **Java regex**; write `"TX-\\d{2}"` in Java source so the regex receives `TX-\d{2}`. Unlike `contains(...)`, `matches(...)` checks the whole string, not just a substring.

## 7. How Value Equality and Reference Identity Differ

With value objects or records, you usually want to compare **values**, not whether an object was instantiated on the same line of code.

```java
PaymentCommand actual = new PaymentCommand("ORDER-7", 250_000L);
PaymentCommand expected = new PaymentCommand("ORDER-7", 250_000L);

// expected.equals(actual) == true thanks to record.
// expected == actual        == false because they are two instances.
```

Mockito provides:

```java
verify(commands).submit(eq(expected));    // Compares via equality.
verify(commands).submit(same(expected));  // Compares identity; passes only if this exact instance was passed.
```

These two `verify` statements represent **two different comparison scenarios** and do not both succeed by default for every call. If production creates a new instance with equivalent content, `eq` can match while `same` does not.

**When to use `same`?** When preserving the exact same instance is the requirement (for example, forwarding the same token object whose identity matters). For common needs like sending DTOs, requests, or events, checking by equality or business fields is more durable.

When a class does not override `equals`, `eq(new SomeDto(...))` can fail even with identical data because default equality relies on identity. That is why designing proper value objects—or using `argThat`/`ArgumentCaptor` when needed—is worthwhile.

## 8. argThat When Conditions Are More Complex Than a Single Matcher

Suppose we want to ensure the body contains the transaction ID **and** the total amount, without caring about extra greetings or punctuation. `argThat` lets you use a predicate:

```java
verify(messages).send(
        eq("lan@example.test"),
        eq("Order ORDER-7 paid"),
        argThat(body -> body != null
                && body.contains("TX-99")
                && body.contains("250000 VND"))
);
```

This snippet requires:

```java
import static org.mockito.ArgumentMatchers.argThat;
```

**Always handle `null`** in the predicate if the actual argument might be null. Calling `body.contains(...)` directly on `null` causes the matcher itself to throw `NullPointerException`, making error messages harder to read.

If the condition is reused, give it a meaningful name:

```java
private static org.mockito.ArgumentMatcher<String> receiptBody(
        String transactionId, long amountVnd) {
    return body -> body != null
            && body.contains(transactionId)
            && body.contains(amountVnd + " VND");
}

// In verification:
verify(messages).send(
        eq("lan@example.test"),
        eq("Order ORDER-7 paid"),
        argThat(receiptBody("TX-99", 250_000L))
);
```

The helper should express only the **contract**; do not copy the entire message-building logic from production into a matcher and test two copies of the same algorithm.

### Matchers Are Not Normal String-Checking Functions

Incorrect usage:

```java
String expectedBody = contains("TX-99");
verify(messages).send(eq("lan@example.test"),
        eq("Order ORDER-7 paid"), expectedBody);
```

`contains(...)` registers a matcher inside Mockito and returns a dummy value to satisfy the Java expression; it is not a `String` result you can store and pass as data. Call matchers **directly inside `verify(...)` or `when(...)`**.

## 9. ArgumentCaptor When You Need to Inspect Actual Arguments for Multiple Assertions

`ArgumentCaptor<T>` retrieves the argument sent to a mock, allowing JUnit assertions on its contents:

```java
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;

ArgumentCaptor<String> bodyCaptor =
        ArgumentCaptor.forClass(String.class);

// After service.place(order("ORDER-7", 2)) has run:
verify(messages).send(
        eq("lan@example.test"),
        eq("Order ORDER-7 paid"),
        bodyCaptor.capture()
);

String body = bodyCaptor.getValue();
assertTrue(body.contains("TX-99"));
assertTrue(body.contains("250000 VND"));
```

`ArgumentCaptor` fits when:

- You want to check **multiple properties** of the same argument;
- The argument is a large DTO requiring field-specific assertions with clear failure messages;
- You want to analyze arguments across a sequence of calls via `getAllValues()`.

If you only need a single `contains("TX-99")` condition, a matcher inside `verify` is usually easier to read. Captors should also **not be used for stubbing**; when defining responses, `when(...).thenReturn(...)` or `thenAnswer(...)` with appropriate matchers expresses intent more clearly.

## 10. Invocation Counts: times, never, atLeastOnce, and Limits to Remember

`verify` not only matches values, it can also check counts:

```java
verify(payments, times(1)).charge("ORDER-7", 250_000L);
verify(messages, never()).send(
        eq("wrong@example.test"), anyString(), anyString());
verify(inventory, atLeastOnce()).isAvailable(eq("BOOK-9"), anyInt());
```

These lines are syntax examples applied to **interactions already executed in an appropriate test context**. Static imports needed:

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.atLeastOnce;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
```

| Verification form | Meaning |
| --- | --- |
| `verify(mock).call(args)` | Exactly 1 matching call |
| `verify(mock, times(2)).call(args)` | Exactly 2 matching calls |
| `verify(mock, never()).call(args)` | No matching calls |
| `verify(mock, atLeastOnce()).call(args)` | At least 1 matching call |
| `verifyNoInteractions(mock)` | No interactions recorded on the mock |
| `verifyNoMoreInteractions(mock)` | No **unverified** interactions remain |

**Difference between `never` and `verifyNoInteractions`**: if a gateway received `charge("ORDER-7", ...)` and not `charge("ORDER-8", ...)`, then `never().charge("ORDER-8", ...)` still passes, whereas `verifyNoInteractions(gateway)` fails because an interaction occurred. Use the negative condition matching the contract:

- *"Must not charge any order if out of stock"* → `verifyNoInteractions(payments)`.
- *"Must not send notification to the wrong address"* → `never().send(eq(wrongEmail), ..., ...)`, while adding strong verification that the right notification was sent if that is the expected outcome.

**Be careful with `verifyNoMoreInteractions`:** forcing every call to be verified can break tests when code adds a non-behavior-changing interaction. Use it when *no operations outside the allowed list* is a genuine requirement, such as a workflow with tightly controlled side effects.

## 11. Verifying Order Only When Ordering Is Part of the Contract

In a payment workflow, sometimes the requirement is to **charge successfully before sending the paid notification**. When this order matters, `InOrder` checks it:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

InOrder sequence = inOrder(payments, messages);

sequence.verify(payments).charge("ORDER-7", 250_000L);
sequence.verify(messages).send(
        eq("lan@example.test"),
        eq("Order ORDER-7 paid"),
        contains("TX-99")
);
```

This example only makes sense after **Act** runs `service.place(...)` in a success scenario. `InOrder` verifies the order among the selected calls, and does not imply all other calls are forbidden. If stricter limits are needed, review `InOrder`'s `verifyNoMoreInteractions` and weigh carefully because it tightens the test contract.

There is no need to verify order among `inventory`, `payments`, and `messages` in every test merely to document implementation structure. Check ordering only when **violating the order breaks business rules**.

## 12. Stubbing and Verification Are Two Different Steps

In the success test:

```java
when(inventory.isAvailable("BOOK-9", 2)).thenReturn(true);
when(payments.charge("ORDER-7", 250_000L))
        .thenReturn(new ChargeReceipt("TX-99"));

PurchaseResult result = service.place(order("ORDER-7", 2));

assertEquals(PurchaseStatus.PAID, result.status());
verify(payments).charge("ORDER-7", 250_000L);
```

The two `when(...)` lines are **simulated inputs from dependencies**. `assertEquals(...)` checks the **observable business result**. `verify(...)` checks the **collaboration request sent to the payment gateway**.

There is no need to verify every stubbed method just because a `when(...)` line exists:

- If the service's return value already protects the behavior, assertions alone may suffice.
- If a method has side effects or sent arguments are a required contract, `verify` catches bugs that output assertions miss.
- If a test only verifies `inventory.isAvailable(...)` without asserting order status, a service that checks inventory properly and returns the wrong status can still keep the test green.

With a default mock, unstubbed calls can return `false`, `0`, or `Optional.empty()`. Therefore, in tests of important branches, stub data explicitly even if a value happens to match the default, and include opposing scenarios.

## 13. Common Errors and How to Read Failures

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `Wanted but not invoked` | Service did not enter the branch, called another mock, or did not call the expected method | Check input data, branches, setup, and injected objects |
| `Arguments are different` | Actual SKU, email, amount, or content differs from expectation | Inspect the actual arguments Mockito reports; fix the bug or align expectation with the contract |
| `TooManyActualInvocations` | Default verification expects once, yet multiple matching calls occurred | Investigate duplicate side effects; use `times(2)` only when truly permitted |
| `InvalidUseOfMatchersException` | Mixing matchers with literals or using matchers outside stubbing/verify | Use `eq(...)` for parameters needing exact values |
| `verify(mock, never())` passes yet test still has side effects | Only forbids **one matching call pattern**, not all interactions | Use `verifyNoInteractions` if the contract forbids all calls |
| `anyString()` fails to match | Actual value may be `null` | Check the contract; use `isNull()` or `nullable(String.class)` when needed |
| `eq(expectedDto)` fails even though fields look alike | DTO does not define value-based equality | Use record/`equals`, `argThat`, or a captor |
| Test turns red when editing email greeting | Verification is over-specified on non-contract phrasing | Use `contains`, `startsWith`, or inspect structured payloads |
| Test only verifies and misses wrong status | Missing business-outcome assertion | Add `assertEquals` or `assertThrows` |
| Using `verifyNoMoreInteractions` in every test | Constrains minor internal operations | Verify meaningful side effects, limit unnecessary constraints |

When verification fails, do not rush to replace all matchers with `any()`. Read the **wanted invocation** and **actual invocation** to see whether the difference lies in method name, call count, or arguments. A mismatched amount or recipient ID may be the exact bug the test is meant to catch.

### Do Not Verify the Object Under Test as a Mock

The business object `PurchaseService` must be a **real instance**, while `InventoryGateway`, `PaymentGateway`, and `MessageGateway` are mocks:

```java
PurchaseService service =
        new PurchaseService(inventory, payments, messages);
```

If you mock `PurchaseService` itself and verify `service.place(...)`, the branching logic never runs for real. Such a unit test mainly confirms the call the test itself made, without proving the service works properly. Control dependencies with stubbing and check the service through outputs and interactions.

## 14. Choosing Matching Granularity to Keep Tests Less Brittle

Choosing how to verify should follow **parameter meaning**, not Mockito complexity:

| Requirement to protect | Typically appropriate verification |
| --- | --- |
| Payment gateway must receive **exact order ID and amount** | `verify(payments).charge("ORDER-7", 250_000L)` |
| Notification must go to **exact email** | `eq("lan@example.test")` |
| Body must **contain transaction ID** | `contains("TX-99")` |
| Subject must **start with order ID** | `startsWith("Order ORDER-7")` |
| Code follows specific alphanumeric format | `matches("TX-\\d{2}")` |
| DTO must have three valid fields | `argThat(dto -> ...)` or `ArgumentCaptor` |
| No side effects when data is invalid | `verifyNoInteractions(payments, messages)` |
| Must not charge twice | `verify(payments, times(1)).charge(...)` |

When results are structured, verifying with a **record/DTO that has proper equality** is usually easier to maintain than parsing `toString()` with regex. Do not verify internal getters or data-reading sequence if they do not affect the business contract.

A durable verification clearly answers: **If this condition is wrong in production, who is affected and how?** If there is no clear answer, it may be just an implementation detail not worth constraining.

## 15. Practice Exercises

Suppose the application has these ports:

```java
interface UserDirectory {
    java.util.Optional<String> phoneOf(String userId);
}

interface OtpGenerator {
    String nextCode();
}

interface SmsGateway {
    void send(String phone, String body);
}
```

`OtpService.sendCode(String userId)` must look up the phone number, generate an OTP, and request sending an SMS. Write the service yourself using constructor injection, then create four unit tests with `MockitoExtension`:

1. **Invalid user ID:** call no ports at all; assert the error and `verifyNoInteractions(...)`.
2. **Phone not found:** stub `phoneOf("U-1") → Optional.empty()`; do not call `OtpGenerator` or `SmsGateway`.
3. **Successful send:** stub `phoneOf("U-1") → Optional.of("0900000000")` and `nextCode() → "482391"`; verify SMS sent to **exact number**, body **contains OTP**; assert the business outcome if the service returns a result.
4. **OTP generation error:** stub a valid directory lookup then make `nextCode()` throw an exception; verify **no SMS is sent**.

Try writing three styles of SMS verification:

```java
verify(sms).send("0900000000", "OTP code: 482391");

verify(sms).send(eq("0900000000"), contains("482391"));

verify(sms).send(
        eq("0900000000"),
        argThat(body -> body != null
                && body.startsWith("OTP code:")
                && body.contains("482391"))
);
```

These three lines illustrate **three independent choices** to place inside tests that actually called the service; they are not meant to all be kept at once. The first is strictest about full content, the second only requires the OTP, and the third also requires the prefix. Explain which choice fits the real contract and why `anyString()` should not be used for the recipient phone number.

**Bug experiment:** replace the outgoing phone number in the service with `"0000000000"` and re-run the test. A verification checking the exact number must fail; if the test remains green, you may have used an overly broad matcher.

## 16. Summary

**`verify(mock).method(args)` checks the actual call sent to a mock dependency.** When a parameter must be exact, use concrete values; when only one property matters, use a matcher expressing that exact property. If a call contains any matcher, all remaining arguments must also use matchers, commonly `eq(...)` for values needing exact equality.

Combine verification with **assertions on business outcomes**, use `never` or `verifyNoInteractions` for forbidden side effects, and tighten `times`/`InOrder` only when count or ordering is genuinely a requirement. The goal is not counting as many calls as possible, but **catching real bugs, avoiding sending wrong data, and keeping tests stable during refactoring**.
