# Concrete Values, equals, and Choosing the Right Declaration Mechanism

## 1. Interaction Testing Starts with the Question: Which Arguments Must Be Exact?

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we use test doubles and Mockito to isolate dependencies when writing Java unit tests: stubbing responses, verifying calls with `verify`, using argument matchers, and when needed, `ArgumentCaptor`. In the **Argument Matchers** chapter, the first challenge is not memorizing every `any...` method, but deciding **which arguments must match exactly and which only need to satisfy a condition**.

Suppose a payment service asks the bank to process 10,000 cents for order `ORD-1`. If a test only writes:

~~~java
verify(paymentGateway).authorize(any());
~~~

then a call with **the wrong order ID or the wrong amount** can still pass. Such a test does not genuinely protect the payment contract. On the other hand, if a test insists on verifying every internal object by **the exact same reference address**, it can fail after a valid refactoring even when the outgoing data has not changed.

This lesson guides you in choosing among:

- **Concrete values**: passing a literal or expected object directly into `when(...)` / `verify(...)`.
- **`equals()`-based comparison**: how Mockito normally matches arguments when no special matcher is used.
- **`eq(value)`**: a value-based matcher, especially needed when combined with matchers for other parameters.
- **`same(value)`**: true only when two variables point to **the exact same object**.
- **`argThat(predicate)`**: matching a subset of properties or published rules.
- **`ArgumentCaptor`**: capturing the actual argument passed to the mock and asserting multiple fields.
- Supporting matchers such as `anyString()`, `any(PaymentCommand.class)`, `isNull()`, and `nullable(...)`.

After this lesson, you will be able to distinguish matching by **value** from matching by **object identity**, know when to use a `record`/value object, avoid `InvalidUseOfMatchersException`, and keep tests strict enough to catch business bugs without becoming brittle during refactoring.

> The examples use **Java 17+**, **JUnit Jupiter**, and **Mockito 5.x**. The content is self-contained; no database or `@SpringBootTest` is needed. When a project uses Spring Boot, you can still write unit tests like this using constructor injection without starting the Spring context.

## 2. How Does Mockito Match Arguments When No Matcher Is Written?

Mockito's most natural syntax is to pass **the exact values the service should send**:

~~~java
when(directory.lookup("C-1")).thenReturn(customer);
verify(notifier).send("lan@example.test", receipt);
~~~

With calls like these, Mockito uses Java-style value comparison rules, typically **`equals()`**, to find matching calls. This is also why stubbing can match a new object created by the service, as long as that object defines value equality.

Three factors should be distinguished:

1. **Method name and signature:** `send(...)` cannot match `cancel(...)`.
2. **Parameter count and order:** `send(email, receipt)` differs from `send(receipt, email)`; Java may prevent swapping the order if the types are incompatible, but assigning wrong values of the same type can still occur.
3. **Per-argument matching rule:** literal, `equals()`, a provided matcher, or an identity check using `same(...)`.

When a call does not match a stubbing, a standard mock may use its **default answer** instead of the stubbed value. When using `MockitoExtension` with strict stubbing, Mockito can also detect stubbings invoked with mismatched arguments or left unused, depending on the context.

### Value Comparison Does Not Mean the Same Instance

With a Java `record`:

~~~java
record PaymentCommand(
    String orderId,
    String email,
    long amountCents
) {}

PaymentCommand first = new PaymentCommand(
    "ORD-1", "lan@example.test", 10_000L
);
PaymentCommand second = new PaymentCommand(
    "ORD-1", "lan@example.test", 10_000L
);

// first and second are two different instances.
// However, record generates equals/hashCode from its components.
assertEquals(first, second);
assertNotSame(first, second);
~~~

These are illustrative JUnit assertions; when placed in a test file, import them from `org.junit.jupiter.api.Assertions`. `assertEquals` goes through the record's value equality mechanism, whereas `assertNotSame` verifies two distinct references.

**Meaning in Mockito:** if the code under test creates a `new PaymentCommand(...)` equivalent to the expected object, `verify(gateway).authorize(expected)` can still pass. A verification using `same(expected)` will not, because the service did not pass **the exact `expected` instance**.

### equals Must Reflect the Meaning of the Data Type

A type representing a value such as `PaymentCommand` or `Money` should define a clear equality relation. With a `record`, Java generates `equals` and `hashCode` from its components. With a regular class, failing to override `equals` leaves the behavior inherited from `Object`, which is essentially **reference identity** comparison.

You should not add `equals` to every entity just to make a Mockito test pass. Entities have lifecycle identity, ORM proxies, or mutable fields that may call for different equality rules. Choose a matching mechanism aligned with the **data contract**, rather than altering the domain model to turn a temporary verify green.

## 3. Running Example: Processing Payment and Sending a Receipt

We have a service that processes payments. Simple contract:

1. Validate that the order ID, email, and amount are valid.
2. Create a `PaymentCommand` and call `PaymentGateway.authorize(command)`.
3. If the transaction is declined, throw `PaymentDeclinedException` and do not request sending a receipt.
4. If approved, create a `PaymentReceipt`, send it to the customer via `ReceiptNotifier.send(email, receipt)`, and return the receipt.
5. The order ID and **amount** on `PaymentCommand` are values that must be verified accurately, not just checking that "some command" was sent.

The code below can be placed in package `example.checkout`. Package-private types are grouped into a single snippet for readability; in a real project, they can be split into separate files.

~~~java
package example.checkout;

record PaymentCommand(
    String orderId,
    String email,
    long amountCents
) {}

record Authorization(boolean approved, String reference) {}

record PaymentReceipt(String orderId, String authorizationRef) {}

interface PaymentGateway {
    Authorization authorize(PaymentCommand command);
}

interface ReceiptNotifier {
    void send(String email, PaymentReceipt receipt);
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment declined: " + orderId);
    }
}

final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptNotifier notifier;

    CheckoutService(
        PaymentGateway gateway,
        ReceiptNotifier notifier
    ) {
        this.gateway = gateway;
        this.notifier = notifier;
    }

    PaymentReceipt pay(
        String orderId, String email, long amountCents
    ) {
        if (orderId == null || orderId.isBlank()
                || email == null || email.isBlank()
                || amountCents <= 0) {
            throw new IllegalArgumentException(
                "Invalid payment request"
            );
        }

        PaymentCommand command = new PaymentCommand(
            orderId, email, amountCents
        );
        Authorization authorization = gateway.authorize(command);

        if (!authorization.approved()) {
            throw new PaymentDeclinedException(orderId);
        }

        PaymentReceipt receipt = new PaymentReceipt(
            orderId, authorization.reference()
        );
        notifier.send(email, receipt);
        return receipt;
    }
}
~~~

**Example assumptions:** the payment gateway returns a non-null `Authorization`; timeouts or missing responses require a separate contract and tests. Arithmetic uses cents to avoid floating-point numbers for money; the example does not model idempotency, transaction reconciliation, or actual delivery.

Interaction diagram:

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as Real CheckoutService
    participant G as PaymentGateway mock
    participant N as ReceiptNotifier mock
    T->>G: stub authorize(expectedCommand)
    T->>S: pay("ORD-1", email, 10000)
    S->>S: new PaymentCommand(...)
    S->>G: authorize(newCommand)
    Note over G: Mockito compares using equals()
    G-->>S: Authorization(true, "AUTH-1")
    S->>N: send(email, receipt)
    S-->>T: PaymentReceipt
    T->>G: verify authorize(expectedCommand)
~~~

The test does not verify real payment processing or sending emails over the network. It verifies that the service invokes the **mocked dependency gateways** with appropriate data.

## 4. First Test: Passing the Expected Object Directly

Here is a JUnit Jupiter test class using Mockito. `MockitoExtension` initializes `@Mock` fields before each test; `CheckoutService` is instantiated as a real object via its constructor.

~~~java
package example.checkout;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptNotifier notifier;

    @Test
    void acceptsEqualPaymentCommandAndNotifies() {
        PaymentCommand expected = new PaymentCommand(
            "ORD-1", "lan@example.test", 10_000L
        );
        when(gateway.authorize(expected))
            .thenReturn(new Authorization(true, "AUTH-1"));

        CheckoutService service = new CheckoutService(
            gateway, notifier
        );

        PaymentReceipt actual = service.pay(
            "ORD-1", "lan@example.test", 10_000L
        );

        PaymentReceipt expectedReceipt =
            new PaymentReceipt("ORD-1", "AUTH-1");

        assertEquals(expectedReceipt, actual);
        verify(gateway).authorize(expected);
        verify(notifier).send(
            "lan@example.test", expectedReceipt
        );
    }
}
~~~

The most important point: `expected` in the test and `command` in `CheckoutService` are created by **two separate `new` expressions**. Stubbing and verification still match because **`PaymentCommand` is a `record` with value-based `equals`**.

The test proves three independent requirements:

- `assertEquals(expectedReceipt, actual)`: the public return value is correct.
- `verify(gateway).authorize(expected)`: the gateway receives the exact order ID, email, and amount by value.
- `verify(notifier).send("lan@example.test", expectedReceipt)`: the receipt notification is called once with the right data.

There is no need for `eq(expected)` here: both `authorize` and `send` use concrete arguments without mixing in any matcher. Choosing the simplest form helps readers understand the test faster.

### What Happens If the Amount Is Wrong?

Suppose the service accidentally uses `amountCents - 1_000L` when creating `PaymentCommand`. The value sent to the gateway is no longer equal to `expected`. In that case:

- The stubbing `authorize(expected)` may not match; on a normal mock, the method may return `null`, causing an error when calling `authorization.approved()`.
- With strict stubbing, Mockito may report an error about arguments not matching the stubbing.
- Even if the test uses a broader stub to let execution continue, value-based verification or a captor can still detect the wrong amount.

Do not fix business discrepancies by replacing all matchers with `any()`: that weakens the test's ability to catch incorrect billing amounts.

## 5. When to Use eq(), and Is It Different from equals()?

`eq(expected)` is an **argument matcher using value comparison**, following the equality semantics appropriate for the argument. It is typically useful when **another parameter in the same call uses a matcher**:

~~~java
verify(notifier).send(
    eq("lan@example.test"),
    any(PaymentReceipt.class)
);
~~~

Mockito requires: **if one argument is written with a matcher, all remaining arguments in that same call must also be described with matchers**. Therefore, the following syntax is invalid:

~~~java
// Wrong: mixing a literal and a matcher in the same send(...) call.
verify(notifier).send(
    "lan@example.test",
    any(PaymentReceipt.class)
);
~~~

Correct syntax:

~~~java
verify(notifier).send(
    eq("lan@example.test"),
    any(PaymentReceipt.class)
);
~~~

If the goal is to verify the **full contents of the receipt**, use concrete literals/records as in Section 4; `any(PaymentReceipt.class)` is too broad if the receipt could have the wrong order ID or payment reference.

### eq and Literals Are Usually Equivalent When Checking Value

~~~java
// Natural form, without using matchers.
verify(gateway).authorize(
    new PaymentCommand("ORD-1", "lan@example.test", 10_000L)
);

// Value-comparison matcher form, unnecessary in this case.
verify(gateway).authorize(
    eq(new PaymentCommand("ORD-1", "lan@example.test", 10_000L))
);
~~~

Both approaches generally express the same criterion of **value equality**. The main difference is that `eq` participates in Mockito's argument-matcher mechanism; it does not turn `equals` comparison into a same-instance check.

Note that Mockito provides matcher overloads for primitive types to preserve the right type in the call. For example, for a `long`, write `eq(10_000L)` instead of an `int` literal if the method expects `long`.

## 6. equals() vs. same(): Value Equality Is Different from the Same Object

Let's compare:

| Syntax | Meaning | When Appropriate |
| --- | --- | --- |
| `verify(mock).accept(expected)` | Actual argument matches the supplied value, usually via `equals` | DTOs, records, strings, value objects |
| `verify(mock).accept(eq(expected))` | Matcher checking value equality | When combined with another matcher |
| `verify(mock).accept(same(expected))` | Actual argument is **the exact `expected` instance** | Contract truly requires keeping one reference |
| `verify(mock).accept(argThat(rule))` | Actual argument satisfies a predicate | Only a subset of fields matter |
| `verify(mock).accept(captor.capture())` | Captures the argument for later assertions | Need to check multiple properties or complex expressions |

With `PaymentCommand`, the service creates a new object; therefore `same(expected)` **is not appropriate** even when every field of the record is populated accurately. Do not modify service code just to pass the exact instance constructed by the test to the gateway, because the service is entitled to create a new value object with the same meaning.

### When a Class Does Not Override equals

A legacy class:

~~~java
final class LegacyCommand {
    final String orderId;
    final long amountCents;

    LegacyCommand(String orderId, long amountCents) {
        this.orderId = orderId;
        this.amountCents = amountCents;
    }
}

LegacyCommand first = new LegacyCommand("ORD-1", 10_000L);
LegacyCommand second = new LegacyCommand("ORD-1", 10_000L);

// Because the class inherits Object.equals, the following holds:
assertNotEquals(first, second);
~~~

The two objects look identical in their fields, yet **are not equal according to `equals`**, because the class has not defined value equality. If you write `when(mock.call(first))` and the production code creates another `new LegacyCommand(...)`, the stubbing may fail to match.

Options to consider:

1. If the type **truly is a value object**, use a record or define `equals/hashCode` according to the domain contract.
2. If you cannot modify the legacy class, use `argThat(...)` to check the meaningful fields.
3. If you need to inspect fields after the call occurs, use `ArgumentCaptor` and assert the fields.
4. `refEq(expected)` can compare fields via reflection, but you must understand its limitations; it is rarely the first choice.

**Do not** use `same` to work around a missing `equals` unless identity is a real requirement. `same` usually makes tests stricter in an undesirable way.

## 7. Choosing Matchers Based on Required Strictness

There is no "strongest" matcher for every situation. The right matcher is one that accepts valid inputs according to the contract and rejects inputs that break business rules.

| Matcher / Notation | Accepted Scope | Considerations |
| --- | --- | --- |
| Literal, expected record | Specific value via `equals` | Default preference when input must be exact |
| `eq(value)` | Value equal to `value` | Used when combining with other matchers |
| `same(value)` | Exact `value` instance | Only when reference identity matters |
| `any()` | Any object, **including null** | Can mask null bugs and wrong data |
| `any(PaymentCommand.class)` | Non-null object of the matching type | Does not compare fields; usually too broad for amounts |
| `anyString()` | Non-null string | Does not match `null` |
| `anyInt()` / `anyLong()` | Corresponding integer value; does not match null wrapper | Does not constrain positive range or currency unit |
| `isNull()` | Only `null` | Use when a null branch is part of the contract |
| `notNull()` | Non-null | Does not inspect contents |
| `nullable(String.class)` | `null` or valid String | When the API accepts null by contract |
| `argThat(predicate)` | Argument satisfying custom condition | Predicate should be short, null-safe, and meaningful |
| `refEq(expected, excludedFields...)` | Field comparison via reflection, optionally excluding specified fields | Suits legacy types lacking `equals`, but couples to internal structure |

Matchers should be **strict enough to catch bugs**. For payments, order ID and amount are critical: typically use an expected record or a matcher explicitly checking both fields. For a system-generated correlation ID, requiring a non-null, properly formatted ID may be enough if the contract does not require a specific known value.

### A Simple Decision Flow

~~~mermaid
flowchart TD
    A["Need to match a parameter"] --> B{"Must the entire value be exact?"}
    B -->|Yes| C["Literal / record / equals"]
    B -->|No| D{"Only need non-null/right type?"}
    D -->|Yes| E["any(Type.class) / notNull()"]
    D -->|No| F{"Only a few properties need to match?"}
    F -->|Yes| G["Short argThat(predicate)"]
    F -->|Need to inspect many fields after call| H["ArgumentCaptor + assertions"]
    C --> I{"Must combine with matchers on other parameters?"}
    I -->|Yes| J["eq(value) for the exact parameter"]
    I -->|No| K["Keep literal syntax"]
~~~

If the property-checking logic starts getting long and complicated, avoid writing a giant predicate. Use a captor and clearly named assertions, or an assertion helper in the test.

## 8. argThat: When Only Some Properties Matter

`argThat` accepts a predicate. For example, suppose the reference generated by `PaymentGateway` has the prefix `AUTH-` and the test only wants to verify that the order ID in the receipt is right without depending on the exact reference string:

~~~java
@Test
void checksReceiptContractUsingPartialMatcher() {
    when(gateway.authorize(any(PaymentCommand.class)))
        .thenReturn(new Authorization(true, "AUTH-XYZ"));

    CheckoutService service =
        new CheckoutService(gateway, notifier);

    PaymentReceipt actual =
        service.pay("ORD-2", "mai@example.test", 5_000L);

    assertEquals("ORD-2", actual.orderId());

    verify(notifier).send(
        eq("mai@example.test"),
        argThat(receipt ->
            receipt != null
                && "ORD-2".equals(receipt.orderId())
                && receipt.authorizationRef() != null
                && receipt.authorizationRef().startsWith("AUTH-")
        )
    );
}
~~~

This test is an **additional method inside `CheckoutServiceTest` from Section 4**, using the defined `@Mock` fields and corresponding static imports.

Here:

- `eq("mai@example.test")` verifies the exact email and obeys the "all arguments are matchers" rule when the second parameter uses `argThat`.
- The predicate checks the fields that actually belong to the contract.
- The `receipt != null` and `authorizationRef() != null` guards prevent a `NullPointerException` thrown by the custom matcher.
- `any(PaymentCommand.class)` in stubbing simply lets the gateway return a result for a non-null input; if the test's goal is the amount sent to the gateway, **you also need to verify or capture the amount**, rather than letting a broad matcher hide bugs.

Do not convert every test to `argThat`. When the full data is known, `verify(notifier).send(email, new PaymentReceipt(...))` is clearer and easier to maintain.

## 9. ArgumentCaptor: When You Need to Read and Check Arguments After Act

`ArgumentCaptor` is also tied to the matcher mechanism, but it serves a different need: instead of encoding every condition inside a predicate, you **capture the argument that was actually passed** and inspect it in detail.

~~~java
@Test
void capturesPaymentCommandAndChecksItsFields() {
    when(gateway.authorize(any(PaymentCommand.class)))
        .thenReturn(new Authorization(true, "AUTH-3"));

    CheckoutService service =
        new CheckoutService(gateway, notifier);

    service.pay("ORD-3", "minh@example.test", 7_000L);

    ArgumentCaptor<PaymentCommand> commandCaptor =
        ArgumentCaptor.forClass(PaymentCommand.class);

    verify(gateway).authorize(commandCaptor.capture());

    PaymentCommand sent = commandCaptor.getValue();
    assertEquals("ORD-3", sent.orderId());
    assertEquals("minh@example.test", sent.email());
    assertEquals(7_000L, sent.amountCents());
}
~~~

In this example, the captor grabs the **object passed through the call on the mock**; it does not prove a real bank charged the money. The test still runs the real `CheckoutService`, while `PaymentGateway` is a test double.

**Choose a captor over a predicate when**:

- Multiple properties need assertions, such as ID, email, amount, and metadata.
- You want detailed per-field JUnit failure messages.
- The data is constructed inside the service, making it inconvenient to construct a complete expected object.
- Multiple calls occur and you need to inspect all arguments via `getAllValues()`, though you should consider whether the call count belongs to the contract.

**Avoid using a captor inside `when(...)`** when you only want to prepare a response. Stubbing matchers should express the condition for returning data; a captor is much better suited to `verify(...)` after the Act phase.

For a three-field record where every field is already known, the test using **concrete values** in Section 4 remains cleaner than this captor example.

## 10. Null, Data Types, and Primitives: Common Points of Confusion

Mockito distinguishes these matchers:

~~~java
any()                          // can match null
any(String.class)              // does not match null
anyString()                    // does not match null
isNull()                       // matches only null
notNull()                      // does not match null
nullable(String.class)         // null or String
eq("lan@example.test")         // exact value by equality
~~~

This matters when an API allows passing null. Consider a standalone interface:

~~~java
interface NullableSink {
    void accept(String value);
}

NullableSink sink = mock(NullableSink.class);
sink.accept(null);

verify(sink).accept(isNull()); // Matches the null that was passed.
~~~

If you use `verify(sink).accept(anyString())` for the `null` call above, verification will fail to match. Meanwhile, `any()` accepts `null`, so it can inadvertently hide a "required argument must have a value" bug.

**Primitives and wrappers:** `anyLong()` is for non-null `long` or `Long`, `anyInt()` is for non-null `int` or `Integer`. When a signature takes a nullable wrapper, choose `isNull` or `nullable(Long.class)` if testing null values, rather than assuming `anyLong()` accepts null.

**Method overloads:** if an interface overloads `send(String)` and `send(Object)`, a overly generic matcher like `any()` can make code ambiguous or cause overload resolution issues at compile time. Use typed matchers like `anyString()` or `any(String.class)` to target the intended signature.

**Varargs parameters:** matching individual elements vs. the whole array has changed across Mockito major versions. In Mockito 5, specify the appropriate array type, such as `any(String[].class)`, if the intent is to match a varargs array. Do not assume a bare `any()` always means "any number of elements" across all versions.

## 11. Why Must Matchers Not Be Used Outside when and verify?

Mockito does not return an actual matcher object from `eq(...)` or `anyString()` for you to store in a variable and pass around. Matcher functions **register a matcher with Mockito and return a dummy value fitting the signature** (typically `null` or a primitive default).

Example of what **not to do**:

~~~java
// Wrong idea: this does not obtain a "flexible email value".
String emailMatcher = eq("lan@example.test");

// Wrong: calling a matcher in a place that is not a Mockito-managed invocation.
service.pay("ORD-4", anyString(), 10_000L);
~~~

The right way is to place matchers **directly inside the mock method invocation in `when(...)` or `verify(...)`**:

~~~java
verify(notifier).send(
    eq("lan@example.test"),
    any(PaymentReceipt.class)
);
~~~

The reason is that matchers are stored in Mockito's internal context for that stubbing or verification. Using them in the wrong place can trigger `InvalidUseOfMatchersException`, or even inject an accidental `null` into application code.

### The Rule Against Mixing Matchers with Literals

Wrong and right examples when calling a two-parameter method:

~~~java
// WRONG:
verify(notifier).send(
    "lan@example.test",
    any(PaymentReceipt.class)
);

// RIGHT: both are matchers:
verify(notifier).send(
    eq("lan@example.test"),
    any(PaymentReceipt.class)
);

// RIGHT: both are concrete values, no matcher needed:
verify(notifier).send(
    "lan@example.test",
    new PaymentReceipt("ORD-1", "AUTH-1")
);
~~~

This rule applies to **both stubbing and verification**. Once any parameter uses `argThat`, `any...`, `isNull`, or `capture()`, all remaining parameters of **that same invocation** must be expressed using appropriate matchers.

## 12. refEq: Should Reflection Be Used to Bypass equals?

For legacy classes that do not override `equals()`, Mockito provides `refEq(expected, String... excludedFields)`. It compares fields using reflection and can ignore listed field names.

Illustrative example using `LegacyCommand` from Section 6:

~~~java
LegacyCommand expected =
    new LegacyCommand("ORD-1", 10_000L);

// If the gateway has a method accepting LegacyCommand,
// its argument fields can be checked via reflection:
verify(legacyGateway).authorize(refEq(expected));
~~~

The snippet above **assumes** a `LegacyPaymentGateway legacyGateway` with an `authorize(LegacyCommand)` method and that the object was used by the code under test; it is a syntax illustration, not part of the earlier `CheckoutService` test suite.

`refEq` can be helpful when a type cannot be modified and you want to check its data fields. However:

- Reflection comparison is not the domain's `equals` contract; it depends on field structure.
- Unimportant fields can be excluded, but excluding too many causes the test to miss bugs.
- Comparison has limits on nested objects; do not assume it substitutes for full **deep equality**.
- Refactoring that renames or restructures internal fields can break the test even when the external contract is unchanged.

**Prefer** value objects/records, `argThat`, or a captor when the contract can be expressed more clearly. Do not reach for reflection matchers merely to avoid thinking about which fields actually matter.

## 13. When Should You Verify vs. Only Assert the Return Value?

An accurate matcher is only useful when **the interaction itself is worth testing**. For instance, with a payment command, a wrong amount has direct consequences and must be checked:

~~~java
verify(gateway).authorize(
    new PaymentCommand(
        "ORD-1", "lan@example.test", 10_000L
    )
);
~~~

Conversely, do not verify every internal data transformation step inside `CheckoutService`: calling getters, normalizing strings, creating temporary DTOs, or invoking helpers. If the contract only requires returning the right `PaymentReceipt`, an assertion on the result may suffice.

Decision table:

| What you want to prove | Usually appropriate check |
| --- | --- |
| Final total is correct | `assertEquals(expected, actual)` on the real result |
| Gateway received exact order ID and amount | `verify(gateway).authorize(expectedCommand)` |
| Only some fields of command must match | `argThat(...)` or `ArgumentCaptor` |
| Gateway is not called on invalid input | `verifyNoInteractions(gateway)` |
| No receipt sent when payment is declined | `verifyNoInteractions(notifier)` |
| Data was actually persisted | Stateful fake for unit tests; integration test for real persistence |

### Negative-Path Example: Avoid Using Matchers to Hide Bugs

Declined payment test:

~~~java
@Test
void declinedPaymentDoesNotSendReceipt() {
    PaymentCommand expected = new PaymentCommand(
        "ORD-5", "lan@example.test", 10_000L
    );
    when(gateway.authorize(expected))
        .thenReturn(new Authorization(false, "DECLINED"));

    CheckoutService service =
        new CheckoutService(gateway, notifier);

    assertThrows(
        PaymentDeclinedException.class,
        () -> service.pay("ORD-5", "lan@example.test", 10_000L)
    );

    verify(gateway).authorize(expected);
    verifyNoInteractions(notifier);
}
~~~

Here there is no need for `never()` with a specific email or receipt. The requirement is **not sending any receipt at all** on the declined path, so `verifyNoInteractions(notifier)` expresses it better.

For invalid input:

~~~java
@Test
void invalidAmountDoesNotCallDependencies() {
    CheckoutService service =
        new CheckoutService(gateway, notifier);

    assertThrows(
        IllegalArgumentException.class,
        () -> service.pay("ORD-6", "lan@example.test", 0L)
    );

    verifyNoInteractions(gateway, notifier);
}
~~~

Do not configure unnecessary stubbing on this branch because the service's validation logic stops before calling any mock.

## 14. Common Errors and How to Fix Them

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `InvalidUseOfMatchersException` | Mixing matchers and literals; or calling a matcher outside `when/verify` context | Use `eq` for literal arguments in an invocation with matchers; place matchers directly |
| `Wanted but not invoked` when objects have identical fields | Class lacks value-based `equals`, or argument truly differs | Inspect the type's `equals`; use a record, `argThat`, or captor |
| `verify(...same(expected))` fails after refactoring | Code creates a new instance with the same data | Use equality instead of identity unless the contract requires the same instance |
| Unmatched stubbing returning `null` | Actual argument differs from stubbed value | Compare actual command; check amount, ID, types, and strictness |
| `anyString()` does not match `null` | Matcher only accepts non-null strings | Use `isNull()` or `nullable(String.class)` if null is valid |
| Test stays green despite gateway receiving wrong amount | Overly broad `any()` in both stub and verify | Assert exact amount via record, `argThat`, or captor |
| `argThat` matcher throws NPE itself | Predicate accesses a field on null | Add null-safe checks |
| Test fails when DTO class changes even with same data | Verification relies on identity/reflection/internal fields | Switch to value equality or check contract fields |
| Treating verify as proof of real persisted state | Verify only observes calls on a mock | Use a stateful fake or integration test at the right boundary |
| Hard-to-read test code due to nested matchers | Matching criteria are not expressed clearly | Simplify to literals, build an expected record, or use captor + assertions |

**When reading a Mockito failure**, inspect both the "wanted" and "actual invocation" sections: is it a different method, a different mock instance, a different amount, or a different value under `equals`? Check both the Act step and the objects injected into the service. Do not fix it with a broader matcher before understanding whether the mismatch is a business bug or an unnecessary constraint in the test.

## 15. Practice Exercises

**Exercise A — equals and records:** Create two `PaymentCommand` objects that are distinct instances but have the same three fields. Write `assertEquals` and `assertNotSame`. Explain why `verify(gateway).authorize(expected)` can match the new object created by `CheckoutService`.

**Exercise B — catching a wrong amount:** Change the amount in the expected `PaymentCommand` to 9,000 cents while the code sends 10,000 cents. Predict the outcome when using a concrete-value matcher vs. replacing it with `any(PaymentCommand.class)`. Which protects the business rule better?

**Exercise C — matcher rule:** A test writes `verify(notifier).send("lan@example.test", any(PaymentReceipt.class))`. Fix it into valid syntax. If you want to verify both the exact email and exact receipt, write a version that needs no matchers at all.

**Exercise D — value vs. identity:** The `LegacyCommand` class does not override `equals`. Are two instances with the same values equal? How would you choose among `same`, `argThat`, `refEq`, or defining `equals` if you cannot modify the production class?

**Exercise E — partial check:** Write a verify for `notifier.send(...)` requiring only email `mai@example.test`, a receipt with `orderId="ORD-8"`, and `authorizationRef` prefixed with `AUTH-`. How must the predicate handle null?

**Exercise F — captor:** Stub the gateway with `any(PaymentCommand.class)` to return a successful `Authorization`; call `CheckoutService.pay("ORD-9", "minh@example.test", 25_000L)`. Use `ArgumentCaptor` to assert the exact order ID, email, and amount sent to the gateway.

**Exercise G — null:** `NullableSink.accept(null)` was called. Which matchers definitely match: `any()`, `anyString()`, or `isNull()`? Which matcher expresses most clearly that the contract **requires null**?

**Exercise H — resilient tests:** A team wants to verify every helper method and always uses `same` for every DTO. Propose how to write tests that constrain data only at the payment/receipt boundary so valid refactorings do not break the tests.

### Answer Hints

| Exercise | Key Point to Remember |
| --- | --- |
| A | Records generate value-based `equals`; two `new` objects with different references are still equal |
| B | Overly broad matchers can miss wrong amounts; equality or a captor preserves the exact requirement |
| C | Use `eq("lan@example.test")` together with `any(...)`; or two literals/records with no matchers |
| D | A class that does not override `equals` usually compares identity; prefer domain value semantics or checking key properties |
| E | `eq(email)` combined with `argThat(receipt -> receipt != null && ...)` |
| F | `captor.capture()` inside `verify(gateway).authorize(...)`, assert all three fields on `getValue()` |
| G | Both `any()` and `isNull()` match null, but `isNull()` states the intent; `anyString()` does not match |
| H | Verify contract calls by value/properties, assert results; do not lock down identity or internal helpers |

## 16. Pre-Commit Test Checklist

- [ ] I have identified which parameters must be **exact** according to business rules.
- [ ] When a value object/record exists, I prefer concrete values or `equals`.
- [ ] I know `eq(value)` is based on equality, **not** a same-instance check.
- [ ] I use `same(value)` only when identity is genuinely part of the contract.
- [ ] I do not mix matchers with literals in the same invocation.
- [ ] I do not call `any/eq/argThat` outside a stubbing or verification context.
- [ ] I distinguish matchers for null and non-null values.
- [ ] Stubbing matchers are not so broad that they hide wrong order IDs or amounts.
- [ ] `argThat` predicates are concise, null-safe, and check the right properties.
- [ ] I use `ArgumentCaptor` during verification when multiple fields need inspection.
- [ ] I do not treat `verify` as proof that data was persisted or real payment occurred.
- [ ] Tests remain valid when the code creates a new DTO with the same values or changes internal helpers.
- [ ] Any additional verifications reflect public behavior, not every implementation detail.

### Official References

- [Mockito ArgumentMatchers — `eq`, `same`, `argThat`, `refEq`, null, and the all-arguments-are-matchers rule](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/ArgumentMatchers.html)
- [Mockito API — argument matching, stubbing, and verify](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/Mockito.html)
- [Mockito ArgumentCaptor](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/ArgumentCaptor.html)
- [JUnit Jupiter User Guide — assertions](https://docs.junit.org/current/user-guide/)
- [Java SE 17 — record classes](https://docs.oracle.com/en/java/javase/17/language/records.html)

---

**Key takeaway:** Start with **concrete values and `equals()`** when the contract requires exact data. Use `eq` to combine with other matchers, `argThat` when only some fields matter, and `ArgumentCaptor` when you want to inspect multiple properties after the call. `same` is only appropriate when **the same instance** is a genuine requirement. Broader matchers do not mean better tests: choose a matching level strict enough to catch business bugs, without locking tests into implementation details that can change during refactoring.
