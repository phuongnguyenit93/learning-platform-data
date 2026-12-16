# `argThat` and Matchers Written with Lambdas

In Mockito, a stub or an interaction verification needs to define **which calls count as matching**. When an argument is just a fixed string or number, `eq(...)` is usually enough. In Java unit tests, however, a dependency may accept a complex object: a payment command, an email request, a domain event, or a DTO with many fields. In that case, you may want to match *a few meaningful conditions* instead of requiring the entire object to equal one concrete instance.

`argThat(...)` lets you supply a custom **`ArgumentMatcher<T>`**. Because `ArgumentMatcher` is a functional interface, you can write the matching rule directly as a **lambda**, such as "an order with a positive amount and currency VND." This works both in **stubbing** (`when(...).thenReturn(...)`) and in **verification** (`verify(...)`).

This lesson belongs to the **Argument Matchers** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. We practice isolating dependencies in JUnit 5 with test doubles and Mockito, combining matchers, stubbing, `verify`, and `ArgumentCaptor`. The aim is to specify the true business contract while avoiding coupling tests to implementation details that change easily during refactoring.

## 1. What Does `argThat` Match?

Conceptually, Mockito's syntax is:

```java
import static org.mockito.ArgumentMatchers.argThat;

argThat(argument -> /* boolean expression */);
```

For example, when a method receives a `PaymentCommand`:

```java
argThat((PaymentCommand command) ->
    command != null
        && "O-42".equals(command.orderId())
        && command.amountInCents() == 200_000L
)
```

The lambda acts as an `ArgumentMatcher<PaymentCommand>`. Mockito invokes it to ask whether an **actual argument** satisfies the condition:

- Returns `true`: the call counts as matching **for that argument position**.
- Returns `false`: the call does not match that argument.
- If a call has multiple arguments, **every relevant matching condition** must match for the stub or `verify` to succeed.

In stubbing, the condition decides **which response is returned** when the mock receives a call. In verification, it decides **which recorded calls count toward the expected interaction count**. `argThat` itself does not invoke business services or generate return data.

```mermaid
flowchart TD
    A["Code under test calls dependency with an object"] --> B["Mockito evaluates argThat matcher"]
    B --> C{"matches(argument) returns true?"}
    C -- "Yes, across all parameters" --> D["Stub matches / verify counts call"]
    C -- "No" --> E["Stub does not match / verify skips call"]
    D --> F["Test continues asserting behavior"]
    E --> F
```

### Do Not Confuse with Java's `Predicate<T>`

Mockito uses `org.mockito.ArgumentMatcher<T>`, which has a single method `boolean matches(T argument)`. A lambda looks syntactically identical to Java's `Predicate<T>`, yet `argThat` accepts `ArgumentMatcher<T>` rather than a `Predicate<T>` instance directly:

```java
import org.mockito.ArgumentMatcher;

ArgumentMatcher<String> hasOrderPrefix =
    text -> text != null && text.startsWith("ORDER-");
```

You can pass `hasOrderPrefix` to `argThat(hasOrderPrefix)` inside `when` or `verify`. If you already have a `Predicate<String>`, you can adapt it via method reference or `value -> predicate.test(value)`, though there is no need to create extra classes for a short condition.

## 2. Full Example: Stubbing by Object Properties

Suppose an application uses a payment gateway. `CheckoutService` builds a `PaymentCommand` from input data, and the test needs the gateway to return a confirmation code when the command meets business criteria.

Application code (using `record`, compatible with Java 16+; Java 17 is convenient in practice):

```java
import java.util.Objects;

record PaymentCommand(String orderId, long amountInCents, String currency) {}

interface PaymentGateway {
    String authorize(PaymentCommand command);
}

final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    String checkout(String orderId, long amountInCents) {
        if (orderId == null || orderId.isBlank() || amountInCents <= 0) {
            throw new IllegalArgumentException("Invalid payment details");
        }

        PaymentCommand command =
            new PaymentCommand(orderId, amountInCents, "VND");
        return gateway.authorize(command);
    }
}
```

Test with JUnit Jupiter and Mockito:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CheckoutServiceTest {
    @Test
    void authorizesMatchingPaymentCommand() {
        PaymentGateway gateway = mock(PaymentGateway.class);

        when(gateway.authorize(argThat((PaymentCommand command) ->
            command != null
                && "O-42".equals(command.orderId())
                && command.amountInCents() == 200_000L
                && "VND".equals(command.currency())
        ))).thenReturn("AUTH-9");

        CheckoutService service = new CheckoutService(gateway);

        assertEquals("AUTH-9", service.checkout("O-42", 200_000L));
    }
}
```

**Explanation:**

1. `gateway` is a mock: the test does not need to call a real payment system.
2. `argThat` specifies which input receives the simulated `"AUTH-9"` response. The condition is evaluated when the mock receives a matching call.
3. The real `CheckoutService` still constructs the payment command and calls the constructor-injected dependency.
4. The assertion verifies the **observable output from the service**, without forcing the test to also `verify` the exact same call.

If `CheckoutService` accidentally changes currency from `"VND"` to `"USD"`, the command fails to match the stub. Under default mock behavior for a `String`-returning method, the unmatched call typically returns `null`; `assertEquals("AUTH-9", ...)` catches the bug. This is one way to make the test reflect critical input requirements.

However, avoid repeating every condition when irrelevant to the scenario. If the goal is merely to prove the service returns the confirmation code from the gateway, a stub with `any(PaymentCommand.class)` paired with a separate test checking command contents may be easier to follow.

## 3. Example: Using a Lambda Matcher in `verify`

Suppose the application sends a notification once an order is paid. The notification port method returns `void`, so what needs checking is **the dispatch call and the sent data**, rather than a return value.

Application code:

```java
import java.util.Objects;

record Notification(String recipient, String template, String orderId) {}

interface NotificationPort {
    void dispatch(String channel, Notification notification);
}

final class OrderNotifier {
    private final NotificationPort port;

    OrderNotifier(NotificationPort port) {
        this.port = Objects.requireNonNull(port);
    }

    void notifyPaid(String orderId, String recipient) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing orderId");
        }
        port.dispatch(
            "email",
            new Notification(recipient, "ORDER_PAID", orderId)
        );
    }
}
```

Test:

```java
import org.junit.jupiter.api.Test;

import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class OrderNotifierTest {
    @Test
    void sendsPaidNotificationWithExpectedBusinessFields() {
        NotificationPort port = mock(NotificationPort.class);
        OrderNotifier service = new OrderNotifier(port);

        service.notifyPaid("O-42", "alice@example.test");

        verify(port).dispatch(
            eq("email"),
            argThat((Notification notification) ->
                notification != null
                    && "alice@example.test".equals(notification.recipient())
                    && "ORDER_PAID".equals(notification.template())
                    && "O-42".equals(notification.orderId())
            )
        );
    }
}
```

`verify(port).dispatch(...)` confirms there was exactly one call matching both conditions (since `verify` defaults to `times(1)`). You do not need `doNothing().when(port).dispatch(...)`: on a standard mock, unstubbed `void` methods already perform no real action.

In the example above, `eq("email")` checks the first argument and `argThat(...)` checks the second. **Both are matchers**—which is mandatory whenever a Mockito call uses a matcher for at least one argument.

## 4. Crucial Rule: Use Matchers for **All Arguments**

Mockito does not allow mixing matchers with raw values in the same stubbing or verification invocation.

**Wrong:**

```java
// Wrong: channel argument is a literal, while notification uses a matcher.
// verify(port).dispatch("email", argThat((Notification n) -> n != null));
```

Mockito can throw `InvalidUseOfMatchersException` because the number of registered matchers does not match the invocation's parameters.

**Right:**

```java
verify(port).dispatch(
    eq("email"),
    argThat((Notification n) ->
        n != null && "ORDER_PAID".equals(n.template()))
);
```

The same rule applies to stubbing:

```java
interface PriceQuotePort {
    long quote(String market, PaymentCommand command);
}

PriceQuotePort port = mock(PriceQuotePort.class);

when(port.quote(
    eq("VN"),
    argThat((PaymentCommand c) ->
        c != null && c.amountInCents() > 0)
)).thenReturn(12_000L);
```

`argThat` alone is not enough to match the call: `eq("VN")` must also match. If quoted with market `"US"`, the call does not match and `long` returns its default (`0L`) unless another stub exists.

Matchers must be used **inside** a call belonging to `when`/`doReturn(...).when`/`verify` or an equivalent Mockito API. `argThat` is not a data-filtering function returning a real value for use outside Mockito:

```java
// Do not use a matcher like an object factory or normal boolean function:
// PaymentCommand command = argThat(c -> c.amountInCents() > 0);
// It does not create any PaymentCommand.
```

Methods like `argThat` register a matcher into Mockito's internal state and usually return a **placeholder value** to satisfy the Java expression. Using it outside a mocking context can cause `InvalidUseOfMatchersException` or `null` errors.

## 5. Handling `null` and Data Types Safely

### 5.1. Lambdas Must Be `null`-Safe

If an actual call may pass a `null` argument, a matcher written like this is unsafe:

```java
// Unsafe when the argument is null:
// argThat((Notification n) -> n.recipient().endsWith("@example.test"))
```

Write guarded conditions:

```java
argThat((Notification n) ->
    n != null
        && n.recipient() != null
        && n.recipient().endsWith("@example.test")
)
```

Even when the object is non-`null`, its `recipient` field can still be `null`. The condition above handles both levels. Do not call `getClass()`, `equals(...)`, or accessors on an unchecked value.

If the goal is strictly **matching `null`**, use `isNull()`. If you only need a non-`null` object of a given type, `any(Notification.class)` is clearer. In modern Mockito, `any(Notification.class)` does not match `null`; `any()` is broader and can include `null`. When null has distinct meaning in a scenario, choose the matcher that accurately reflects the contract.

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.isNull;

verify(port).dispatch(eq("email"), isNull());

// Or: if you want to accept any non-null Notification:
verify(port).dispatch(eq("email"), any(Notification.class));
```

These two `verify` statements **are independent syntax examples**; do not place both in the same test unless the business logic actually triggers both kinds of calls.

### 5.2. Generic Inference and Explicitly Typed Lambdas

If Java does not infer the lambda's parameter type as expected (for example, with complex overloads), declare the parameter type explicitly:

```java
argThat((PaymentCommand command) ->
    command != null && command.amountInCents() >= 1_000L)
```

Or extract the matcher:

```java
import org.mockito.ArgumentMatcher;

ArgumentMatcher<PaymentCommand> eligiblePayment =
    command -> command != null && command.amountInCents() >= 1_000L;

when(gateway.authorize(argThat(eligiblePayment)))
    .thenReturn("AUTH-OK");
```

Extracting a matcher clarifies the type and lets you reuse **stable business rules**. However, a single-use variable for a tiny predicate can make tests unnecessarily verbose.

### 5.3. Primitive Parameters: Use `intThat`, `longThat`...

`argThat` is a generic API returning a placeholder; if passed directly to a primitive parameter like `int`, Java may try to **unbox `null`**, triggering a `NullPointerException` **while declaring the stubbing or verify**.

Misuse example:

```java
interface RetryPolicy {
    boolean permit(int attempts);
}

RetryPolicy policy = mock(RetryPolicy.class);

// Risk of NullPointerException from unboxing the placeholder value:
// when(policy.permit(argThat((Integer n) -> n > 0))).thenReturn(true);
```

Use specialized primitive matchers:

```java
import static org.mockito.ArgumentMatchers.intThat;

when(policy.permit(intThat(attempts -> attempts >= 1 && attempts <= 3)))
    .thenReturn(true);
```

Similarly, Mockito provides `longThat`, `doubleThat`, and related primitive matchers. For simple cases, pick `anyInt()`, `eq(2)`, or `intThat` according to the rule you want to express. Never use generic `argThat` on primitives just because it resembles DTO examples.

## 6. When Is `argThat` Better Than `eq`, `any`, or `ArgumentCaptor`?

No single matcher is "strongest" in all cases. Your choice should depend on **what the test needs to prove**:

| Need | Suitable Tool | Reason |
| --- | --- | --- |
| Full comparison against a known value | `eq(expected)` or pass a literal if no other matcher is used | Short, relies on meaningful `equals` |
| Accept any valid object of a type | `any(Type.class)` | Ignores irrelevant fields |
| Check a few business conditions on a DTO | `argThat(dto -> ...)` | Bundles multiple conditions into one matcher |
| Check `null` or non-`null` | `isNull()`, `notNull()`, or typed matcher | Expresses boundary cases accurately |
| Inspect and assert many fields after the call | `ArgumentCaptor<T>` | Readable assertions with clear expected/actual messages |
| Match a string by simple pattern | `startsWith(...)`, `contains(...)`, or `matches(...)` if appropriate | Avoids writing a lambda just to check a string |

Since `Notification` is a `record` in the example, the syntax below also checks the entire object accurately:

```java
verify(port).dispatch(
    eq("email"),
    eq(new Notification("alice@example.test", "ORDER_PAID", "O-42"))
);
```

Because a `record` has component-based `equals`, `eq` is very clean. If a DTO contains varying fields outside the test's contract—such as a timestamp or random request ID—`argThat` lets you match only the required fields:

```java
verify(port).dispatch(
    eq("email"),
    argThat((Notification n) ->
        n != null && "ORDER_PAID".equals(n.template()))
);
```

Do not skip checking `recipient` or `orderId` if those two fields are also requirements to prove. "Fewer conditions" does not equal "a better test"—conditions must be **sufficient to catch business discrepancies**.

### `ArgumentCaptor` Is a Good Choice When Clear Failure Messages Are Needed

For an object with many important fields, rather than writing a long `&&` lambda, capture the argument and use separate assertions:

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class OrderNotifierCaptorTest {
    @Test
    void sendsNotificationWithAllRequiredDetails() {
        NotificationPort port = mock(NotificationPort.class);
        new OrderNotifier(port).notifyPaid("O-42", "alice@example.test");

        ArgumentCaptor<Notification> captor =
            ArgumentCaptor.forClass(Notification.class);

        verify(port).dispatch(eq("email"), captor.capture());
        Notification sent = captor.getValue();

        assertEquals("alice@example.test", sent.recipient());
        assertEquals("ORDER_PAID", sent.template());
        assertEquals("O-42", sent.orderId());
    }
}
```

A captor grabs the argument from **an invocation that already occurred**, while `argThat` specifies a condition evaluated **directly during matching**. For stubbing, prefer `argThat` or other matchers over a captor whenever possible; captors shine in verification and post-execution inspection.

## 7. Extracting Complex Matchers into Named Methods or Classes

A short lambda is usually easy to read:

```java
argThat((PaymentCommand c) ->
    c != null && "VND".equals(c.currency()))
```

However, a multi-line condition containing reusable rules or applied across multiple tests becomes hard to follow. You can extract it into a business-named method:

```java
private static boolean isValidVndPayment(PaymentCommand c) {
    return c != null
        && c.amountInCents() > 0
        && "VND".equals(c.currency())
        && c.orderId() != null
        && c.orderId().startsWith("O-");
}
```

Then:

```java
verify(gateway).authorize(argThat(
    CheckoutServiceTest::isValidVndPayment
));
```

These two snippets illustrate placing `isValidVndPayment` in the `CheckoutServiceTest` class itself and passing a method reference to `argThat`. If you do not want to verify the call in a test already checking the gateway's return value, you can use the same matcher in stubbing. Avoid checking the exact same condition in both stub and verify if it adds no extra value.

When you need an **error message explaining the condition** instead of seeing an unmatched anonymous lambda, create a named `ArgumentMatcher`:

```java
import org.mockito.ArgumentMatcher;

final class ValidVndPayment implements ArgumentMatcher<PaymentCommand> {
    @Override
    public boolean matches(PaymentCommand command) {
        return command != null
            && command.amountInCents() > 0
            && "VND".equals(command.currency());
    }

    @Override
    public String toString() {
        return "PaymentCommand with positive amount and currency=VND";
    }
}
```

Usage:

```java
verify(gateway).authorize(argThat(new ValidVndPayment()));
```

With a matcher that has a meaningful `toString()`, diagnostic messages when verification fails are usually much clearer than staring at an anonymous lambda. Still, **never create a dedicated class just for a simple condition** that can be written with `eq` or a short lambda.

## 8. Matchers Must Be Pure and Side-Effect-Free

A matcher should be a predicate function **that does not mutate state**:

```java
// Good matcher: only reads data, returns boolean.
argThat((PaymentCommand c) ->
    c != null && c.amountInCents() > 0)
```

Do not record data or call external APIs inside a matcher lambda:

```java
// Avoid:
// argThat((PaymentCommand c) -> {
//     observedPayments.add(c);
//     return true;
// })
```

Reasons:

1. Mockito may evaluate a matcher multiple times while finding a stub, verifying, or formatting error messages. **There is no guarantee that "a lambda matcher is called exactly once."**
2. If a matcher appends objects to a `List`, the element count depends on Mockito's internal matching/inspection pass rather than business invocation count.
3. If a matcher performs network calls, file writes, or mutates data, tests become flaky and hard to debug.
4. If a matcher calls `assertEquals(...)` inside instead of returning `boolean`, a mismatch throws `AssertionError` mid-matching, making failure reports confusing.

Use `ArgumentCaptor` when you need to collect sent arguments, `doAnswer(...)` when you need to simulate a mock's side effect upon invocation, and `argThat` solely to **judge whether a call matches a rule**.

## 9. Common Errors and Fixes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `InvalidUseOfMatchersException` | Mixing literals with matchers or calling matchers outside `when`/`verify` | Use `eq` for remaining arguments; call matchers only in Mockito context |
| `NullPointerException` while evaluating lambda argument | Missing `null` checks for object/fields | Add `arg != null` before reading properties |
| `NullPointerException` right when stubbing a method taking `int` | Generic `argThat` placeholder `null` got unboxed | Use `intThat`, `anyInt`, or `eq(intValue)` |
| Stub does not match and mock returns `null`/`0` | Predicate or another argument is too strict / mismatched | Inspect actual passed data; review all matchers |
| `verify` reports "Wanted but not invoked" / "Arguments are different" | Call did not happen or predicate failed to match | Inspect invocation history and actual data; use a captor to diagnose |
| Test passes despite wrong data | Predicate is too broad, e.g., only `c != null` | Check all conditions belonging to the business contract |
| Test breaks when adding a new field to DTO | Matcher checks irrelevant fields | Keep only conditions meaningful for that test |
| Cryptic failure from a long lambda | Many combined conditions without showing which failed | Split into assertions with a captor or use a named matcher |
| Behavior changes across multi-test runs | Matcher mutates shared state / reads global state | Keep matchers pure, with independent fixtures per test |

### Do Not Use `verify` Just to Compensate for an Unmatched Stub

For example, if you already have:

```java
when(gateway.authorize(argThat((PaymentCommand c) ->
    c != null && c.amountInCents() == 200_000L
))).thenReturn("AUTH-9");
```

then after calling `CheckoutService.checkout(...)`, asserting the `"AUTH-9"` result already partially proves a matching call hit the stub. Adding `verify(gateway).authorize(...)` with **that exact same predicate** adds little new information. Verify when the interaction itself is an independent requirement, such as "do not call the payment gateway on invalid input":

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

PaymentGateway gateway = mock(PaymentGateway.class);
CheckoutService service = new CheckoutService(gateway);

assertThrows(
    IllegalArgumentException.class,
    () -> service.checkout("", 200_000L)
);
verifyNoInteractions(gateway);
```

This is another example of **testing interactions just enough**: not sending external requests when data is invalid is a valuable business invariant.

## 10. Checklist When Choosing Matchers in Unit Tests

Before adding `argThat` to a test, ask yourself:

1. **Does the argument already have meaningful `equals`?** If you want an exact value match, `eq(expected)` may be clearer.
2. **Does the condition genuinely belong to the business contract?** Check only fields relevant to the scenario.
3. **Did another parameter use a matcher?** If so, use `eq` or an appropriate matcher for every parameter in the same call.
4. **Could `null` appear?** Make the lambda safe against null objects and fields; use `isNull` when matching `null`.
5. **Is the parameter primitive?** Prefer `intThat`/`longThat` or the matching primitive matcher to avoid `null` unboxing.
6. **Does the lambda have side effects?** Matchers should return `boolean` without updating lists, calling services, or depending on time.
7. **On mismatch, will the error be easy to understand?** With multiple properties, consider `ArgumentCaptor` and separate `assertEquals` calls.
8. **Am I overusing verify?** Focus on observable outcomes; verify only interactions important to the system contract.

### Self-Check Questions

**Question 1.** Why can `verify(port).dispatch("email", argThat(...))` throw `InvalidUseOfMatchersException`?

**Answer:** Because the same call uses a matcher for the second parameter and a literal for the first. Write `eq("email")` for the first parameter.

**Question 2.** Why is `argThat((Notification n) -> n.template().equals("PAID"))` unsafe for all inputs?

**Answer:** If `n` or `n.template()` is `null`, the matcher can throw `NullPointerException`. Guard for null or write `"PAID".equals(n.template())` after checking `n != null`.

**Question 3.** When a method takes `int`, why should you avoid `argThat((Integer n) -> n > 0)`?

**Answer:** Generic `argThat` can return a `null` placeholder, which Java unboxes to `int` during setup and throws `NullPointerException`. Use `intThat(n -> n > 0)`.

**Question 4.** If you need to inspect the full contents of `Notification` sent by the service, should you choose `argThat` or `ArgumentCaptor`?

**Answer:** `ArgumentCaptor` combined with `verify` is usually more convenient because you can assert each field and get clearer failure messages. `argThat` fits when you want a concise matching rule right inside the call.

**Question 5.** Should you increment a counter inside an `argThat` lambda to count how many times a dependency was called?

**Answer:** No. Matchers can be evaluated multiple times; use `verify(mock, times(n))` when invocation count is a requirement to check.

**Key takeaway:** `argThat` lets you express a matching rule based on **business properties of an argument**, often as an `ArgumentMatcher<T>` lambda. Use it in stubbing and `verify` in the right context, pair it with `eq` for other parameters, avoid primitive unboxing, and guard against null. Check only the necessary conditions; when you want to inspect argument details and assert fields individually, `ArgumentCaptor` can be simpler. This approach keeps dependencies isolated with mocks while keeping Java unit tests readable, reliable, and resilient to refactoring.
