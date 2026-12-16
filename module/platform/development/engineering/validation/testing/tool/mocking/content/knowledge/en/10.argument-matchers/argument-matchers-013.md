# Choosing Matchers Strict Enough to Catch Business Discrepancies

## 1. Goal: Test the Right Contract Without Locking Down Implementation Details

In the **Argument Matchers** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we use Mockito to isolate dependencies in Java unit tests. Once you know `when(...)`, `verify(...)`, `eq(...)`, `any(...)`, and `argThat(...)`, the main challenge is no longer remembering syntax. It is deciding:

> **Which arguments must match strictly to catch business bugs, and which can vary without breaking the contract?**

Suppose a service submits a charge request for **14,500 cents** for an order. A test written as:

~~~java
verify(paymentGateway).charge(
    anyString(),
    any(ChargeCommand.class)
);
~~~

can stay green even if the code accidentally sends **12,000 cents**, the wrong currency, or the wrong idempotency key. The test only proves "one call happened with a non-null string and a non-null command," not that the payment request was correct.

Conversely, if a test compares a random trace ID for exact equality or requires the DTO to be *the same instance*, it can break after a valid refactoring even though the amount, transaction key, and outcome remain unchanged.

**A matcher that is strict enough** is one that:

1. **Rejects** inputs that violate the business contract.
2. **Accepts** variations that are irrelevant or permitted by the contract.
3. Is readable so teammates understand **why** a value is checked.
4. Allows changing object construction, helper calls, or metadata generation without pointless test edits.

This lesson focuses on choosing matchers in both **stubbing** and **verification**, combined with output assertions, `ArgumentCaptor`, and negative-path checks when needed. We do not use Mockito merely to verify every internal call.

### Learning Outcomes

After this lesson, you will be able to:

- Classify fields in a request into **must be exact**, **must satisfy a rule**, or **irrelevant to the current test**.
- Spot why an overly broad `any()` can hide bugs in amount, ID, currency, permissions, or idempotency.
- Apply literals, `eq(...)`, `argThat(...)`, and `ArgumentCaptor` using consistent criteria.
- Explain the difference between **broad stubbing to drive a branch** and **tight verification to protect the contract**.
- Design tests where "introduce a small business bug and it turns red; do a valid refactoring and it stays green."
- Avoid mixing matchers with literals, identity checks, missing null checks, and redundant call-count checks.

> The examples use **Java 17+**, **JUnit Jupiter**, and **Mockito**, simulating payment processing with test doubles. These are training examples: they do not send real charge requests and do not prove correctness of an external payment gateway.

## 2. Start from a Business Constraint Matrix

Before writing a matcher, list the fields of the request sent across the dependency boundary. For example:

| Field sent to payment gateway | Business meaning | How should it be checked? |
| --- | --- | --- |
| `merchantId` | Identifies the receiving account | **Exact value** of the configured merchant |
| `orderId` | Links transaction to the order | **Exact order ID** from the request |
| `amountCents` | Actual amount requested to charge | **Exact computed total**, not merely "greater than 0" |
| `currency` | Monetary unit | **Exact currency code** per contract, e.g., `VND` |
| `idempotencyKey` | Prevents duplicate processing per system strategy | **Exact key derivation rule**, stable for the same order |
| `traceId` | Traces one execution in logs | Usually just **non-null, non-blank** if the exact value is outside the contract |

From this table, we see why `any(ChargeCommand.class)` is too broad for a test checking a charge command. We also see why comparing the **entire** `ChargeCommand` against one fixed object can be too tight if `traceId` changes on each request.

Three-tier classification:

- **Tier A — exact value:** order ID, amount, currency, idempotency key. These are fields where being off by one character or one cent breaks business logic.
- **Tier B — rule or value set:** non-blank trace ID, delivery date within an allowed window, permission set containing required permission. Exact value does not need to be known beforehand.
- **Tier C — outside scenario:** optional adapter metadata, an unrelated logging field. Can be omitted or checked in a dedicated test.

**Note:** A/B/C are not fixed across every project. If a system requires `traceId` to propagate intact through a flow, it moves to **Tier A**. If currency is already enforced by a `Money` type forbidding invalid values, you still decide which boundary test protects that invariant.

## 3. Running Example: CheckoutService Sends a Charge Command

An application receives an order with item subtotal and delivery fee. `CheckoutService` computes the total, asks the payment gateway to charge it, and requests sending a receipt when approved.

We create a `PaymentGateway` and a `ReceiptSender`. Both interfaces are mocked; `CheckoutService`'s logic runs for real.

~~~java
package example.checkout;

record OrderRequest(
    String orderId,
    String buyerEmail,
    long itemsCents,
    long deliveryCents
) {}

record ChargeCommand(
    String orderId,
    long amountCents,
    String currency,
    String idempotencyKey,
    String traceId
) {}

record ChargeResult(boolean approved, String reference) {}

record CheckoutReceipt(
    String orderId,
    long paidCents,
    String paymentReference
) {}

interface PaymentGateway {
    ChargeResult charge(String merchantId, ChargeCommand command);
}

interface ReceiptSender {
    void send(String email, CheckoutReceipt receipt);
}

interface RequestIdGenerator {
    String nextId();
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment declined: " + orderId);
    }
}
~~~

Service:

~~~java
package example.checkout;

final class CheckoutService {
    private final PaymentGateway payments;
    private final ReceiptSender receipts;
    private final RequestIdGenerator requestIds;
    private final String merchantId;

    CheckoutService(
        PaymentGateway payments,
        ReceiptSender receipts,
        RequestIdGenerator requestIds,
        String merchantId
    ) {
        this.payments = payments;
        this.receipts = receipts;
        this.requestIds = requestIds;
        this.merchantId = merchantId;
    }

    CheckoutReceipt checkout(OrderRequest order) {
        if (order == null
                || order.orderId() == null
                || order.orderId().isBlank()
                || order.buyerEmail() == null
                || order.buyerEmail().isBlank()
                || order.itemsCents() < 0
                || order.deliveryCents() < 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        long total = Math.addExact(
            order.itemsCents(), order.deliveryCents()
        );

        ChargeCommand command = new ChargeCommand(
            order.orderId(),
            total,
            "VND",
            "order:" + order.orderId(),
            requestIds.nextId()
        );

        ChargeResult result = payments.charge(merchantId, command);
        if (!result.approved()) {
            throw new PaymentDeclinedException(order.orderId());
        }

        CheckoutReceipt receipt = new CheckoutReceipt(
            order.orderId(), total, result.reference()
        );
        receipts.send(order.buyerEmail(), receipt);
        return receipt;
    }
}
~~~

Example assumptions:

- Money is modeled using `long` in cents to illustrate exact addition; real systems must handle overflow, currency, and monetary invariants.
- In this code, the key `"order:" + orderId` is an idempotency rule **chosen for this exercise**. Production implementations must account for retries, amount changes, and gateway requirements.
- `RequestIdGenerator` simulates a trace ID source, not another payment gateway.
- If `payments.charge(...)` returns `null`, the example may throw `NullPointerException`; testing error protocols or timeouts needs a separate contract.

Boundary diagram:

~~~mermaid
flowchart LR
    T[JUnit test] --> S[Real CheckoutService]
    S --> G[PaymentGateway mock]
    S --> R[ReceiptSender mock]
    S --> I[RequestIdGenerator mock]
    G --> C["merchantId + ChargeCommand"]
    C --> A["A: orderId, amount, currency, idempotencyKey"]
    C --> B["B: valid traceId"]
~~~

## 4. Overly Broad Test: Green Even When the Outgoing Amount Is Wrong

Suppose the JUnit Jupiter test class has these mocks:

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
    @Mock PaymentGateway payments;
    @Mock ReceiptSender receipts;
    @Mock RequestIdGenerator requestIds;

    // Tests in the following sections belong in this class.
}
~~~

A test that poorly protects the contract might look like:

~~~java
@Test
void weakTestOnlyChecksThatGatewayWasCalled() {
    when(requestIds.nextId()).thenReturn("trace-001");
    when(payments.charge(
        anyString(), any(ChargeCommand.class)
    )).thenReturn(new ChargeResult(true, "PAY-1"));

    CheckoutService service = new CheckoutService(
        payments, receipts, requestIds, "merchant-main"
    );

    service.checkout(new OrderRequest(
        "ORD-101", "buyer@example.test", 12_000L, 2_500L
    ));

    // Too broad: does not check order ID, amount, currency,
    // idempotency key, or traceId.
    verify(payments).charge(
        anyString(), any(ChargeCommand.class)
    );
}
~~~

This test proves a call occurred with matching argument types, **yet does not protect charging the full 14,500 cents**.

To see the danger, suppose a refactoring accidentally breaks `ChargeCommand`:

~~~java
// BUG ILLUSTRATION: forgot to add delivery fee to charged amount.
ChargeCommand command = new ChargeCommand(
    order.orderId(),
    order.itemsCents(), // WRONG: must be total = items + delivery
    "VND",
    "order:" + order.orderId(),
    requestIds.nextId()
);
~~~

With broad stubbing and verification in the weak test, the charge command is still accepted and verification can still pass. If the receipt returned by the service is still built from the right `total`, even asserting `CheckoutReceipt` **may fail to catch** the wrong amount sent to the payment gateway.

That is a **boundary observability gap**: the outgoing command is wrong while the in-memory return value looks right. We need a verification checking the command's contents.

## 5. Contract-Aligned Test: Broad-Enough Stubbing, Tight-Enough Verification

A readable pattern is:

1. **Arrange:** stub broadly enough for the mock to return a response for the branch under test.
2. **Act:** invoke the real behavior once.
3. **Assert:** check the service's public output.
4. **Verify:** check the exact business fields at the payment gateway.

~~~java
@Test
void chargesCorrectAmountCurrencyAndIdempotencyKey() {
    when(requestIds.nextId()).thenReturn("trace-001");
    when(payments.charge(
        anyString(), any(ChargeCommand.class)
    )).thenReturn(new ChargeResult(true, "PAY-1"));

    CheckoutService service = new CheckoutService(
        payments, receipts, requestIds, "merchant-main"
    );

    OrderRequest order = new OrderRequest(
        "ORD-101", "buyer@example.test", 12_000L, 2_500L
    );

    CheckoutReceipt actual = service.checkout(order);

    // Public return value of the service.
    CheckoutReceipt expectedReceipt = new CheckoutReceipt(
        "ORD-101", 14_500L, "PAY-1"
    );
    assertEquals(expectedReceipt, actual);

    // Data sent across payment boundary must match contract.
    verify(payments).charge(
        eq("merchant-main"),
        argThat(command ->
            command != null
                && "ORD-101".equals(command.orderId())
                && command.amountCents() == 14_500L
                && "VND".equals(command.currency())
                && "order:ORD-101".equals(command.idempotencyKey())
                && command.traceId() != null
                && !command.traceId().isBlank()
        )
    );

    // Outgoing receipt must also have the right data.
    verify(receipts).send(
        "buyer@example.test", expectedReceipt
    );
}
~~~

**Why does initial stubbing use `anyString()` and `any(ChargeCommand.class)`?** The goal of stubbing is to guide the service down the `APPROVED` path so we can observe the outgoing command. If an ultra-exact expected command is used in stubbing, when the code sends the wrong amount, the stub can **miss** and return `null`, failing with a `NullPointerException` before reaching verification. Intentionally broad stubbing paired with tight verification produces failures that pinpoint **which input contract was violated**.

**Why does `traceId` only need to be non-blank?** In this illustrative contract, the trace token serves tracing; the exact generated token is not a value business billing needs to pin down. If the system requires a trace passed verbatim from request to gateway, replace the condition with equality against the original trace.

**Why `eq("merchant-main")`?** `charge` has two parameters. Because the command parameter uses `argThat`, every remaining parameter of **that same call** must use a matcher. `eq` preserves the exact merchant check while obeying Mockito's rule.

There is no need to habitually add `verifyNoMoreInteractions(payments, receipts, requestIds)`. If the contract only cares about one correct charge request and one correct receipt notification, forbidding all other calls can make tests brittle when a valid interaction is added later.

## 6. Strictness Spectrum: From Too Broad to Unnecessarily Tight

For `ChargeCommand`, these variations carry different meanings:

| Verification Form | What does it protect? | Issue |
| --- | --- | --- |
| `verify(payments).charge(anyString(), any())` | A syntactically matching call occurred | Too broad; can accept null command and arbitrary merchant |
| `verify(payments).charge(anyString(), any(ChargeCommand.class))` | Non-null command of the right type | Still masks wrong amount, currency, idempotency |
| `verify(payments).charge(eq("merchant-main"), any(ChargeCommand.class))` | Exact merchant and right command type | Does not protect fields inside the command |
| `verify(payments).charge(eq("merchant-main"), argThat(rule))` | Checks the chosen invariants | Suits cases where only a subset of fields need constraints |
| `verify(payments).charge(eq("merchant-main"), eq(expectedCommand))` | Checks everything via `equals()` | Good when all fields (including trace) must be exact and deterministic |
| `verify(payments).charge(eq("merchant-main"), same(expectedCommand))` | Exact same instance | Usually too strict when the service constructs a new command |

The "right" level is not always `argThat`. If every field of a record is fixed and important, **concrete values** or `eq(expectedCommand)` are usually shortest and clearest. If only some fields belong to the contract, `argThat` or a captor fits better.

### Concrete Values When No Matchers Are Needed

For `ReceiptSender`, both email and receipt are already known:

~~~java
verify(receipts).send(
    "buyer@example.test",
    new CheckoutReceipt("ORD-101", 14_500L, "PAY-1")
);
~~~

Mockito compares arguments using standard `equals()`. `CheckoutReceipt` is a `record`, so two new objects with equal components still match. There is no need for `eq` when **no other matcher is used in the same invocation**.

### When Combining Literals with Matchers Is Needed

For example, when only the exact email is needed while the receipt content is outside this test's concern:

~~~java
verify(receipts).send(
    eq("buyer@example.test"),
    any(CheckoutReceipt.class)
);
~~~

This syntax is valid yet **weaker** than the literal version; use it only if receipt contents genuinely lie outside the test's scope. Never loosen it just to make a test pass.

Wrong:

~~~java
// Wrong: mixing literal and matcher in the same invocation.
verify(receipts).send(
    "buyer@example.test",
    any(CheckoutReceipt.class)
);
~~~

This mistake usually triggers `InvalidUseOfMatchersException`.

## 7. When to Use eq, argThat, or ArgumentCaptor?

The same contract can be expressed with several tools. Pick the **shortest one that still makes clear what is being protected**.

### 7.1. `eq(value)` — When the Entire Value Must Be Exact

If every field of `ChargeCommand` is known and worth checking (including trace if fixed by contract):

~~~java
ChargeCommand expected = new ChargeCommand(
    "ORD-101", 14_500L, "VND",
    "order:ORD-101", "trace-001"
);

verify(payments).charge(
    eq("merchant-main"), eq(expected)
);
~~~

Using `eq(expected)` does not mean same instance. It uses type-appropriate equality; `record` provides component-based `equals`. For legacy classes without `equals` overridden, two identical-looking objects may still not be equal; in those cases consider a value object, `argThat`, or a captor rather than reaching mechanically for `same`.

Drawback if trace is truly non-contractual metadata: this verification will fail when a valid implementation produces `trace-002`. In that case `argThat` or a captor expresses the contract better.

### 7.2. `argThat(predicate)` — When Only a Subset of Fields Must Match

~~~java
verify(payments).charge(
    eq("merchant-main"),
    argThat(command ->
        command != null
            && command.amountCents() == 14_500L
            && "VND".equals(command.currency())
            && "ORD-101".equals(command.orderId())
            && "order:ORD-101".equals(command.idempotencyKey())
    )
);
~~~

Predicates should be **concise, readable, null-safe, and reflect the contract**. If condition logic grows long, switch to a named matcher helper or a captor with separate assertions.

Also be careful: this snippet did not check for a valid `traceId`. It is appropriate only if trace ID genuinely lies outside the contract under test. When it must be non-null/non-blank, add the explicit check as in Section 5; do not accidentally drop conditions just to keep the predicate short.

### 7.3. `ArgumentCaptor` — When Multiple Assertions Need Clear Error Messages

Sometimes a five-field predicate is hard to read and hides which field failed. You can capture the command and assert each invariant:

~~~java
ArgumentCaptor<ChargeCommand> captor =
    ArgumentCaptor.forClass(ChargeCommand.class);

verify(payments).charge(
    eq("merchant-main"), captor.capture()
);

ChargeCommand sent = captor.getValue();

assertNotNull(sent);
assertNotNull(sent.traceId());

assertAll(
    () -> assertEquals("ORD-101", sent.orderId()),
    () -> assertEquals(14_500L, sent.amountCents()),
    () -> assertEquals("VND", sent.currency()),
    () -> assertEquals("order:ORD-101", sent.idempotencyKey()),
    () -> assertFalse(sent.traceId().isBlank())
);
~~~

Place this snippet **after the Act step**, replacing the `verify(payments).charge(...argThat...)` block in Section 5's test. Do not include both just to check the same requirements twice.

Here, `assertNotNull(sent)` and `assertNotNull(sent.traceId())` sit **before** `assertAll` so a missing command or trace does not turn into a `NullPointerException` inside field-reading assertions. The remaining assertions have individual failure reports, identifying the broken business field.

A captor only proves **the argument passed to the mock**, not that money was actually charged. Nor does a captor replace asserting the `CheckoutReceipt` return value.

### 7.4. No Captor Needed for Simple Expected Records

When data is completely known and has proper `equals`, this snippet:

~~~java
verify(receipts).send(
    "buyer@example.test",
    new CheckoutReceipt("ORD-101", 14_500L, "PAY-1")
);
~~~

is usually better than creating a captor, capturing, and asserting all three fields. Choose a captor because **inspecting multiple fields individually is helpful**, not out of a belief that it is always "stronger" than `eq`.

## 8. A Useful Check: Intentionally Introduce a Business Bug (Mutation Thinking)

To evaluate a matcher, imagine small bugs inside `CheckoutService`. A good test must turn **red** when a change violates the contract, while staying **green** on valid implementation changes.

| Intentional change | Violates business rules? | How matcher should react |
| --- | --- | --- |
| `amountCents = itemsCents`, dropping delivery fee | Yes | **Fail**: amount must be 14,500 |
| `currency = "USD"` instead of `"VND"` | Yes | **Fail**: wrong currency |
| `orderId = "ORD-999"` | Yes | **Fail**: transaction tied to wrong order |
| `idempotencyKey = "order:ORD-999"` | Yes | **Fail**: key mismatches order |
| `merchantId = "merchant-test"` | Yes if configuration requires main merchant | **Fail** |
| `traceId = ""` | Yes if trace must have a value | **Fail** |
| `traceId` changed from `"trace-001"` to another valid ID | No, if exact value is not required | **Pass** |
| Building `ChargeCommand` via a factory with the same data | No | **Pass** |
| Reordering pure helpers while final command stays accurate | No | **Pass** |
| Changing implementation from class to equivalent record matching data contract | Not necessarily | **Pass** if test protects only boundary data |

The key quality is **discriminating power**. A matcher checking "positive amount" will not distinguish 12,000 from 14,500. A matcher checking "non-null currency string" will not distinguish VND from USD. Conversely, a matcher relying on `same(expectedCommand)` can fail even when the data did not change.

Do not clutter your tests by mutating production code just to test every combination. The table above is a tool for **reviewing assertion quality**. In mature testing workflows, mutation testing tools automatically inject changes to see whether tests catch them; here, reasoning alone suffices without running such a tool.

## 9. Stubbing and Verification Have Different Roles

Mockito lets the same matchers appear in `when` and `verify`, yet **their purposes differ**.

~~~java
// ARRANGE: steer service into the success branch.
when(payments.charge(
    anyString(), any(ChargeCommand.class)
)).thenReturn(new ChargeResult(true, "PAY-1"));

// ACT:
CheckoutReceipt receipt = service.checkout(order);

// ASSERT outcome:
assertEquals(14_500L, receipt.paidCents());

// VERIFY outgoing gateway contract:
verify(payments).charge(
    eq("merchant-main"),
    argThat(command ->
        command != null
            && command.amountCents() == 14_500L
            && "VND".equals(command.currency())
            && "ORD-101".equals(command.orderId())
            && "order:ORD-101".equals(command.idempotencyKey())
    )
);
~~~

Using a **broad matcher in stubbing** does not mean the test is weak: the subsequent `verify` can check exact data. Yet **without sufficiently tight assertions/verifications**, broad stubbing easily masks bugs.

Conversely, **exact** stubbing is sometimes right—for example, when calling with another account ID must be treated as a test setup failure:

~~~java
when(payments.charge(
    eq("merchant-main"),
    any(ChargeCommand.class)
)).thenReturn(new ChargeResult(true, "PAY-1"));
~~~

This avoids returning success if the merchant is wrong. Still, when the test needs clear failure reporting on wrong merchant alongside the other fields, explicit verification expresses the goal more clearly.

### Strict Stubbing Does Not Replace Contract-Aligned Matchers

`MockitoExtension` helps detect unused stubs or mismatched calls. It does not inherently know that **14,500 cents** is the right total. A valid `any(ChargeCommand.class)` stub can still accept a command with the wrong amount. Never treat a green build under strict stubbing as proof of business contract correctness.

Likewise, when Mockito reports a stubbing argument mismatch, do not immediately replace all matchers with `any()` to turn the test green. Determine whether the discrepancy is:

- A code bug: wrong amount, order ID, or currency.
- An outdated test fixture: expected amount changed under a valid requirement update.
- A non-contractual implementation detail: a new trace token, or a reconstructed DTO with equivalent data.

Loosen the matcher only in the last case if the contract truly allows it.

## 10. Null, Equality, and Typed Matchers: Picking the Right Semantics

Mockito has several easily confused matchers:

| Matcher | Main Meaning | Notes |
| --- | --- | --- |
| `any()` | Any object, **possibly null** | Unsuitable when command must be non-null |
| `any(ChargeCommand.class)` | Non-null instance compatible with `ChargeCommand` | Does not check components |
| `anyString()` | Non-null string | Does not match null |
| `eq("merchant-main")` | Value equal to expected string | Needed when another argument in the same invocation uses a matcher |
| `isNull()` | Exact null | Use only if null carries meaning |
| `notNull()` | Non-null | Does not inspect contents |
| `nullable(String.class)` | Null or compatible String | Use for APIs genuinely permitting null |
| `argThat(rule)` | Value satisfying predicate | Predicate should handle null if needed |

Example:

~~~java
when(payments.charge(
    anyString(), any(ChargeCommand.class)
)).thenReturn(new ChargeResult(true, "PAY-1"));
~~~

It will **not match** if merchant is `null` or command is `null`. A standard mock may then return its default value or strict stubbing may report a configuration mismatch.

**Do not confuse `any()` with a real generated sample object.** Matchers participate only in Mockito's matching engine; calling `any()` outside `when/verify` to pass into real code does not produce a valid object.

### Value Equality Does Not Mean Same Instance

`ChargeCommand` is a Java `record`, with component-based `equals`:

~~~java
ChargeCommand a = new ChargeCommand(
    "ORD-101", 14_500L, "VND", "order:ORD-101", "trace-001"
);
ChargeCommand b = new ChargeCommand(
    "ORD-101", 14_500L, "VND", "order:ORD-101", "trace-001"
);

assertEquals(a, b);
assertNotSame(a, b);
~~~

If every field must be exact, `eq(a)` or passing `a` directly to `verify` matches `b` by value. `same(a)` will not, because `b` is a different object.

For ordinary classes not overriding `equals`, value comparison may not work as expected. If an object is genuinely a DTO/value object, consider defining proper equality. If the class cannot be modified, `argThat` or a captor lets you inspect contractual fields without relying on identity.

### Decimal Number Cases

In systems using `BigDecimal`, two numbers representing the same numeric value may not be equal by `equals`:

~~~java
new java.math.BigDecimal("10.0")
    .equals(new java.math.BigDecimal("10.00")); // false

new java.math.BigDecimal("10.0")
    .compareTo(new java.math.BigDecimal("10.00")); // 0
~~~

If the contract cares only about **numeric value**, a matcher can use `compareTo(...) == 0`. If the contract cares about scale/representation precision as well, `equals` is a meaningful constraint. Never automatically relax currency comparisons; first establish your domain's rules for units, rounding, and precision.

## 11. When Should Dynamic Data Be Checked by Rule Instead of Value?

Besides `traceId`, many commands contain dynamic fields: timestamps, request nonces, UUIDs, correlation IDs, temp filenames, or metadata lists. Overly exact matchers on these fields produce flaky tests.

For example, when the trace contract only requires **non-blank**:

~~~java
argThat(command ->
    command != null
        && command.traceId() != null
        && !command.traceId().isBlank()
        && command.amountCents() == 14_500L
)
~~~

If traces must follow a specific structure (such as UUID), the matcher can check the format per contract, yet never assert an exact randomly generated UUID unless intentionally injected.

For timestamps, you have at least three options:

1. **Inject a `Clock`** and fix the instant in tests if an exact timestamp value is required.
2. **Check a valid window** if the contract only requires a timestamp near the present or inside a processing window.
3. **Skip checking the timestamp** in a unit test targeting a different contract, and test it in a dedicated test.

Do not accept "any timestamp" when a payment deadline, effective date, or expiry is core to the business rule. Whenever time affects money, authorization, or validity, it becomes a field that must be protected.

### Collections: Does Order Really Matter?

If an argument is `List<Item>`, list `equals` checks **contents and order**. If the contract permits reordering, verifying against a fixture-ordered list can be too tight. You can capture and compare as a set or multiset depending on whether duplicate elements matter.

Do not convert a list to a set mechanically: a `Set` discards multiplicity. For instance, an order containing two lines with the same SKU but different quantities requires a comparison preserving multiplicity. Pick a comparison matching the real contract.

## 12. Negative Paths Also Need Appropriate Strictness

Matchers are not just for the happy path. When payment is declined, a typical requirement is **sending no receipt at all**.

~~~java
@Test
void declinedPaymentDoesNotSendReceipt() {
    when(requestIds.nextId()).thenReturn("trace-002");
    when(payments.charge(
        anyString(), any(ChargeCommand.class)
    )).thenReturn(new ChargeResult(false, "DECLINED"));

    CheckoutService service = new CheckoutService(
        payments, receipts, requestIds, "merchant-main"
    );

    assertThrows(
        PaymentDeclinedException.class,
        () -> service.checkout(new OrderRequest(
            "ORD-102", "buyer@example.test", 12_000L, 2_500L
        ))
    );

    verify(payments).charge(
        eq("merchant-main"),
        argThat(command ->
            command != null
                && "ORD-102".equals(command.orderId())
                && command.amountCents() == 14_500L
                && "VND".equals(command.currency())
                && "order:ORD-102".equals(command.idempotencyKey())
        )
    );
    verifyNoInteractions(receipts);
}
~~~

On this branch, writing:

~~~java
verify(receipts, never()).send(
    eq("buyer@example.test"),
    any(CheckoutReceipt.class)
);
~~~

can be **too narrow** to express "do not send any receipt." If the code accidentally sends to another email, `never()` scoped to a specific email can still pass; `verifyNoInteractions(receipts)` fails on any interaction with the receipt sender.

For dependencies with multiple responsibilities, `verifyNoInteractions` may be too strict because other interactions are permitted. In that case, forbid **the exact side-effect method** using an appropriate matcher.

### Invalid Input: Verify Boundary Is Not Called

~~~java
@Test
void invalidOrderNeverStartsPayment() {
    CheckoutService service = new CheckoutService(
        payments, receipts, requestIds, "merchant-main"
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(new OrderRequest(
            "ORD-103", "buyer@example.test", -1L, 2_500L
        ))
    );

    verifyNoInteractions(payments, receipts, requestIds);
}
~~~

No stubbing is needed: validation must terminate before calling dependencies. This test protects the valuable business invariant "never attempt payment for an invalid order."

## 13. Counting Calls: Just Enough, Without Missing Duplicate Charges

`verify(payments).charge(...)` by default means **exactly one matching call** satisfying the given conditions. That is helpful, yet does not automatically forbid a second call that **does not match** the matchers.

For example, if the service sends two charge requests:

- First: exact `ORD-101` and 14,500 cents.
- Second: wrong amount or order ID.

A once-only verification for the **matching call** can still pass; it does not by itself prove the payment gateway was called only once overall.

If the contract requires **each `checkout(...)` to send at most one total charge request**, combine meaningful verification with an overall count check, such as:

~~~java
// After ACT and the exact-command verification in the test:
verify(payments, times(1)).charge(
    anyString(), any(ChargeCommand.class)
);
~~~

This counts only calls matching those two matchers; it does not cover calls with null arguments or other methods. If you want to forbid **any additional unverified interactions** on the `payments` mock, you can call:

~~~java
verifyNoMoreInteractions(payments);
~~~

after verifying the legitimate call. Do this only if the contract truly forbids all other interactions; tests can become brittle if a valid call to the gateway is added later.

**Reasonable choice:** when duplicate charging is a risk, you need an explicit rule catching a second call (not merely verifying one matching call). You can inspect the method's call count using a captor and `times(1)` with an appropriately scoped matcher, or verify in an integration test that idempotency is truly enforced. A Mockito unit test **does not by itself guarantee** an external transaction is never processed twice.

## 14. Distinguishing Implementation Bugs from Test Mistakes

When `verify(...argThat(...))` fails, do not immediately loosen the predicate. Diagnose in order:

1. **Did the call happen?** Did the test invoke `service.checkout(order)` before `verify`?
2. **Right mock?** Is the verified `payments` the same instance passed into `CheckoutService`?
3. **Right method and merchant?** Was `charge` called with an unexpectedly altered merchant?
4. **Which key field differs?** Check `orderId`, `amountCents`, `currency`, and `idempotencyKey`.
5. **Is there an unnecessary constraint?** A trace ID that changed value while staying valid may not need exact matching.
6. **Is the matcher null-safe?** A predicate dereferencing a null object throws an exception rather than returning false.
7. **Were there extra calls?** Verifying one matching call does not forbid non-matching calls.
8. **Did the test assert public outcomes?** Verifying interactions does not replace asserting the receipt or state.
9. **Was stubbing unmatched?** If `when(...)` is overly specific, the test may hit a default answer before reaching verify.
10. **Did the test target legitimately change?** If requirements truly changed the amount or merchant, update expectations to the new contract rather than loosely relaxing matchers.

### Helping Errors Pinpoint the Exact Wrong Field

If a predicate gets long, prefer a captor with individual assertions:

~~~java
ArgumentCaptor<ChargeCommand> captor =
    ArgumentCaptor.forClass(ChargeCommand.class);

verify(payments).charge(
    eq("merchant-main"), captor.capture()
);

ChargeCommand command = captor.getValue();
assertNotNull(command);

assertEquals("ORD-101", command.orderId(), "orderId");
assertEquals(14_500L, command.amountCents(), "amountCents");
assertEquals("VND", command.currency(), "currency");
assertEquals(
    "order:ORD-101",
    command.idempotencyKey(),
    "idempotencyKey"
);
assertNotNull(command.traceId(), "traceId");
assertFalse(command.traceId().isBlank(), "traceId");
~~~

When amount is wrong, the assertion clearly reports the actual and expected values of `amountCents`. That is the benefit of captors in tests with multiple critical fields. Still, remember to ensure the mock was called the expected number of times and with the right merchant.

## 15. Common Matcher Selection Mistakes

| Symptom | Root Cause | How to Re-select |
| --- | --- | --- |
| Test stays green despite wrong amount sent | `any(ChargeCommand.class)` in verify is too broad | `eq(expected)`, `argThat` with exact amount, or captor |
| Test turns red when trace ID changes | Comparing entire DTO when trace does not need exactness | Check non-blank trace instead of full equality |
| `InvalidUseOfMatchersException` | Mixing literals and matchers in one invocation | `eq(...)` for literals when another parameter uses a matcher |
| Test turns red when service constructs a new DTO with identical data | Misused `same(...)` | Use value equality or property checks |
| Test stays green despite currency being USD | Checked only positive amount or non-null DTO | Check exact currency |
| Wrong idempotency key goes undetected | Omitted transaction key in matcher | Verify key follows the exact derivation rule |
| Predicate throws `NullPointerException` | Missing null check before reading fields | Use `command != null && ...` |
| Test misses a second charge command | Verified only one matching call, ignoring extra interactions | Check total call count or additional interactions per contract |
| Test breaks on internal algorithm changes | Verified helpers/getters or meaningless ordering | Assert outputs and external boundaries |
| Stubbing reports argument mismatch | Fixed stub to a full DTO including dynamic metadata | Stub broadly enough, then verify key fields |
| Overly complex matcher hides failure cause | Predicate encodes multiple business branches | Split tests or use captor with labeled assertions |

No matcher is "best" simply because it checks the most fields. A good matcher must reject the bugs the test is responsible for catching while avoiding unrequested constraints.

## 16. Practice Exercises with Evaluation Criteria

**Exercise A — spotting weaknesses:** A test currently uses:

~~~java
verify(payments).charge(
    anyString(), any(ChargeCommand.class)
);
~~~

List at least **four business bugs** this test could miss. Rewrite the verification using `eq` and `argThat` for order `ORD-101` totaling 14,500 cents, currency VND, and key `order:ORD-101`.

**Exercise B — amount mutation:** Keeping the code in Section 3, change the single line constructing the command to pass `itemsCents` instead of `total`. Predict how the weak test in Section 4 and the `argThat` test in Section 5 react. Why is asserting `CheckoutReceipt.paidCents()` alone still insufficient?

**Exercise C — dynamic data:** `RequestIdGenerator` starts returning a different yet valid trace ID. Should the payment-verification test pass or fail? In what case must it pass, and in what case must it fail?

**Exercise D — choosing strictness levels:** For each field `merchantId`, `amountCents`, `currency`, `idempotencyKey`, and `traceId`, choose "exact value," "satisfy rule," or "no check needed in this test." Explain based on the contract you assume.

**Exercise E — captor:** Replace `argThat` with `ArgumentCaptor<ChargeCommand>`, asserting each field explicitly. When the command has the wrong currency but the right amount, at which assertion must the test fail?

**Exercise F — matcher rule:** Fix the following snippet to be valid while keeping the merchant exact:

~~~java
verify(payments).charge(
    "merchant-main",
    argThat(command -> command.amountCents() == 14_500L)
);
~~~

Also make the predicate null-safe.

**Exercise G — duplicate charges:** If the service calls the gateway twice—once right and once with the wrong amount—why can `verify(payments).charge(eq("merchant-main"), argThat(...right amount...))` still pass? Suggest an additional check to protect the "only one charge command" requirement.

**Exercise H — declined branch:** Write a test where the gateway returns `approved=false`. The requirement is to send **no** receipt at all, not even to another email. Choose `verifyNoInteractions(receipts)` or `never().send(eq(expectedEmail), any())`? Explain.

**Exercise I — valid refactoring:** In the service, replace `ChargeCommand` construction with a factory keeping the main fields intact while producing a new valid trace. Should the matcher change? If the test used `same` with an externally built command, what problem occurs?

### Guided Answers

| Exercise | Answer Criteria |
| --- | --- |
| A | At least: wrong merchant, order ID, amount, currency, idempotency; verify key fields |
| B | Weak test can stay green; strict matcher fails on amount; receipt may still reflect the right `total` |
| C | Passes if exact trace is outside contract; fails if non-blank/format/trace propagation is a mandatory invariant that was violated |
| D | Merchant, amount, currency, key are usually exact; trace usually satisfies a non-blank rule |
| E | Captor captures inside `verify`; `assertEquals("VND", command.currency())` must fail |
| F | `eq("merchant-main")` combined with `argThat(command -> command != null && command.amountCents() == 14_500L)` |
| G | Verify counts only matching calls; forbid/capture extra calls or verify total calls across the method |
| H | `verifyNoInteractions(receipts)` protects sending nothing; `never` with one email can miss other emails |
| I | Should pass if command still satisfies contract; `same` can fail due to different instance despite equivalent data |

## 17. Pre-Merge Matcher Review Checklist

- [ ] I have explicitly identified the **contract** of the dependency invocation.
- [ ] High-risk business fields are checked accurately: order ID, amount, currency, transaction key.
- [ ] Dynamic fields are constrained only by rules the contract genuinely requires.
- [ ] Matchers are strict enough for tests to fail when off by one cent or wrong currency.
- [ ] Matchers do not require the same instance unless identity is a real requirement.
- [ ] When combining matchers with concrete values in the same invocation, all parameters are valid matchers.
- [ ] `argThat` checks for null and does not embed overly complex business algorithms.
- [ ] When multiple fields need comparison, I considered `ArgumentCaptor` with clear diagnostic assertions.
- [ ] Stubbing intentionally serves the execution branch; verification intentionally proves the contract.
- [ ] I do not mistake one matching call for a guarantee of no extra calls.
- [ ] For forbidden branches, I pick `never` or `verifyNoInteractions` with the right scope.
- [ ] Tests assert observable outcomes/state where needed.
- [ ] Tests stay green after a valid refactoring that preserves boundary data.
- [ ] I understand mocks verify only commands sent to a test double, not real external transactions.

### References

- [Mockito ArgumentMatchers — eq, any, argThat, same, null, and matcher combination rules](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentMatchers.html)
- [Mockito API — stubbing and verify](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito ArgumentCaptor](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [JUnit Jupiter User Guide — Assertions](https://docs.junit.org/current/user-guide/)
- [Java SE 17 — Records](https://docs.oracle.com/en/java/javase/17/language/records.html)

---

**Key takeaway:** The best matcher is neither the one that accepts the most nor the one that compares the most fields. Choose a checking level **strict enough that a business-breaking change turns the test red**, yet **flexible enough that a valid refactoring does not break the test**. Use literals/`eq` for exact values, `argThat` for property-level invariants, and `ArgumentCaptor` when separate assertions give better diagnostics. Always pair interaction verification with public outcomes and unintended-side-effect prevention.
