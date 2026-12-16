# AdditionalMatchers and Combining Matching Conditions

In the **Argument Matchers** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we use **test doubles** and **Mockito** to isolate dependencies in Java unit tests, from stubbing to interaction verification. When a call from the system under test (SUT) must match a **value range**, **one of several choices**, or a **negated condition**, `AdditionalMatchers` help express the intent clearly.

For example, instead of creating separate stubbings for each quantity from 1 to 3, you can express: "For zone `INNER` **or** `NEAR`, and weight from 1 to 3 kg **inclusive**, return a fee of 25,000 VND." The key is understanding **how matchers evaluate conditions on a single argument**, using them inside the proper Mockito context, and knowing when an exact comparison or `argThat` is easier to read.

After this lesson, you will be able to:

1. Use `and`, `or`, and `not` from `org.mockito.AdditionalMatchers` to combine conditions for **the same parameter**.
2. Use `gt`, `geq`, `lt`, and `leq`, distinguishing open bounds from closed bounds.
3. Combine `AdditionalMatchers` with `ArgumentMatchers.eq` and `argThat` inside `when(...).thenReturn(...)` and `verify(...)`.
4. Spot mistakes such as mixing matchers with literals, overly broad matching, missing `null` checks, parameter type mismatches, and brittle refactoring-sensitive tests.

## 1. When Are AdditionalMatchers Needed?

Mockito has two API groups that often appear together:

| API | Role | Meaning Examples |
| --- | --- | --- |
| `org.mockito.ArgumentMatchers` | Core matchers such as `eq`, `anyInt`, `isNull`, `argThat`. | Argument must equal `"INNER"`; or satisfy a test-defined predicate. |
| `org.mockito.AdditionalMatchers` | Logical combinators, comparisons, and extra specialized matchers. | Within range `[1, 3]`; not equal to `"BLOCKED"`; equal to one of two values. |

Static import example from the corresponding classes:

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.AdditionalMatchers.and;
import static org.mockito.AdditionalMatchers.or;
import static org.mockito.AdditionalMatchers.not;
import static org.mockito.AdditionalMatchers.gt;
import static org.mockito.AdditionalMatchers.geq;
import static org.mockito.AdditionalMatchers.lt;
import static org.mockito.AdditionalMatchers.leq;
```

There is no "`AdditionalMatchers`" object to instantiate. These methods are **static APIs**. When used inside `when(...)` or `verify(...)`, Mockito registers the condition to evaluate against the argument passed by the SUT to its collaborator.

**Matchers are not business input data.** The value returned by `eq(...)`, `and(...)`, or `anyInt()` is only a placeholder required by Java syntax; the real condition is stored internally by Mockito to handle the mocked call. Therefore, never save a matcher's return value in a variable to pass to production code, nor call matchers standalone outside `when`, `verify`, or corresponding Mockito APIs.

## 2. Combining Conditions with `and`, `or`, and `not`

Combinator matchers operate on **the same parameter position**:

| Matcher | Satisfied when | Example | Expected outcome |
| --- | --- | --- | --- |
| `and(a, b)` | Both `a` **and** `b` are true. | `and(geq(1), leq(3))` | Matches 1, 2, 3; rejects 0, 4. |
| `or(a, b)` | At least one of `a`, `b` is true. | `or(eq("INNER"), eq("NEAR"))` | Matches `INNER` or `NEAR`. |
| `not(a)` | Condition `a` is false. | `not(eq("BLOCKED"))` | Matches strings other than `BLOCKED`; must consider `null` separately. |

Illustrative examples in the **stubbing** context of `RateGateway` having `int feeFor(String zone, int weightKg)`:

```java
// Either zone, and weight within [1, 3].
when(rates.feeFor(
        or(eq("INNER"), eq("NEAR")),
        and(geq(1), leq(3))))
    .thenReturn(25_000);

// Any zone other than "BLOCKED" and weight greater than 3.
when(rates.feeFor(
        not(eq("BLOCKED")),
        gt(3)))
    .thenReturn(40_000);
```

These two calls are **two alternative examples**; do not put both verbatim into one test unless they serve the same scenario. In the first call, `or` checks the **zone parameter** and `and` checks the **weight parameter**. The combined condition reads:

\[
(\text{zone = INNER}\ \lor\ \text{zone = NEAR})
\ \land\ (1 \leq \text{weightKg} \leq 3)
\]

Mockito already combines conditions across **different parameter positions** by requiring every position's matcher to match for the call to match. `AdditionalMatchers.and(...)` combines two conditions **for one argument**; it does not compare two fields across two separate parameters simultaneously.

In particular, `and(eq("INNER"), eq("NEAR"))` can never hold for a normal string value because one zone cannot simultaneously equal two different names. For alternatives, always use `or`.

## 3. Distinguishing `gt`, `geq`, `lt`, and `leq`

These matcher names map to comparison operators:

| Matcher | Meaning | If argument is `3` | If argument is `4` |
| --- | --- | --- | --- |
| `gt(3)` | Greater than 3: `> 3` | Does not match | Matches |
| `geq(3)` | Greater than or equal to 3: `>= 3` | Matches | Matches |
| `lt(3)` | Less than 3: `< 3` | Does not match | Does not match |
| `leq(3)` | Less than or equal to 3: `<= 3` | Matches | Does not match |

To express intervals:

```java
// Closed interval [1, 3]: accepts both 1 and 3.
and(geq(1), leq(3))

// Open interval (1, 3): accepts only integers strictly between.
and(gt(1), lt(3))

// A value outside [1, 3].
or(lt(1), gt(3))
```

These lines illustrate **matcher expressions** only; in runnable code, place them inside `when(...)` or `verify(...)` as shown in the complete examples.

**Watch the data types:** `and(geq(1), leq(3))` fits `int` parameters; when the method takes `long`, use `1L`, `3L` to select the right overload:

```java
// Suppose gateway.charge(String orderId, long amountVnd).
verify(gateway).charge(
        eq("ORD-42"),
        and(geq(100_000L), leq(500_000L)));
```

When the amount must be exactly 300,000 VND, `verify(gateway).charge("ORD-42", 300_000L)` is a stronger and clearer assertion. **Use ranges only when the contract genuinely permits multiple values.**

## 4. Complete Example: Shipping Fee and Matching Conditions

To see how matchers affect tests, we need a **real SUT**. Suppose `ShippingQuoteService` validates inputs, asks `RateGateway` for a fee, and publishes the quote via `QuotePublisher`. This is Java 17 code; types can be split into separate files in the same package:

```java
interface RateGateway {
    int feeFor(String zone, int weightKg);
}

interface QuotePublisher {
    void publish(Quote quote);
}

record Quote(String zone, int weightKg, int feeVnd) {}

final class ShippingQuoteService {
    private final RateGateway rates;
    private final QuotePublisher publisher;

    ShippingQuoteService(RateGateway rates, QuotePublisher publisher) {
        this.rates = rates;
        this.publisher = publisher;
    }

    Quote quote(String zone, int weightKg) {
        if (zone == null || zone.isBlank() || weightKg <= 0) {
            throw new IllegalArgumentException("Invalid shipment");
        }

        int fee = rates.feeFor(zone, weightKg);
        if (fee < 0) {
            throw new IllegalStateException("Negative delivery fee");
        }

        Quote quote = new Quote(zone, weightKg, fee);
        publisher.publish(quote);
        return quote;
    }
}
```

In this example, `ShippingQuoteService` is the **SUT**, while `RateGateway` and `QuotePublisher` are collaborators. An object created with `@Mock RateGateway` acts primarily **as a stub** supplying fee values; `@Mock QuotePublisher` acts **as a mock/test spy** when we verify the published quote.

### Three Test Cases Using Matchers

Complete test example using JUnit 5 and Mockito:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.AdditionalMatchers.and;
import static org.mockito.AdditionalMatchers.geq;
import static org.mockito.AdditionalMatchers.gt;
import static org.mockito.AdditionalMatchers.leq;
import static org.mockito.AdditionalMatchers.not;
import static org.mockito.AdditionalMatchers.or;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ShippingQuoteServiceTest {
    @Mock RateGateway rates;
    @Mock QuotePublisher publisher;

    private ShippingQuoteService sut;

    @BeforeEach
    void setUp() {
        sut = new ShippingQuoteService(rates, publisher);
    }

    @Test
    void supportsNearbyZonesWithinConfiguredWeightBand() {
        // Arrange: one stub applies to two zones and the [1, 3] band.
        when(rates.feeFor(
                or(eq("INNER"), eq("NEAR")),
                and(geq(1), leq(3))))
            .thenReturn(25_000);

        // Act: real SUT requests fee for 2 kg in zone INNER.
        Quote actual = sut.quote("INNER", 2);

        // Assert: quote content and key business effect.
        Quote expected = new Quote("INNER", 2, 25_000);
        assertEquals(expected, actual);
        verify(publisher).publish(expected);
    }

    @Test
    void rejectsInvalidFeeReturnedForHeavyNonBlockedZone() {
        // Arrange: negate one value and check open lower bound.
        when(rates.feeFor(not(eq("BLOCKED")), gt(3)))
            .thenReturn(-1);

        // Act + Assert: negative fee is rejected by SUT.
        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.quote("REMOTE", 4));
        assertEquals("Negative delivery fee", error.getMessage());

        // Must not publish an invalid-fee quote.
        verifyNoInteractions(publisher);
    }

    @Test
    void canInspectCombinedConditionsOnPublishedObject() {
        // Arrange: exact condition is clear enough, no AdditionalMatchers needed.
        when(rates.feeFor("INNER", 2)).thenReturn(25_000);

        // Act
        Quote actual = sut.quote("INNER", 2);
        assertEquals(new Quote("INNER", 2, 25_000), actual);

        // Assert: when the target is a multi-field rule on one object.
        verify(publisher).publish(argThat(q ->
                q != null
                && "INNER".equals(q.zone())
                && q.weightKg() >= 1
                && q.weightKg() <= 3
                && q.feeVnd() == 25_000));
    }
}
```

**Explanation of the three test cases:**

1. **Case 1:** `or(eq("INNER"), eq("NEAR"))` matches `"INNER"`; `and(geq(1), leq(3))` matches 2. Mockito returns `25_000` and the SUT executes its real logic. The output is compared using `record Quote`, which defines field-based `equals`.
2. **Case 2:** `not(eq("BLOCKED"))` matches `"REMOTE"` and `gt(3)` matches weight 4. The test verifies the SUT throws when receiving a negative fee and never calls the publisher. This is a business rule: do not publish an invalid quote.
3. **Case 3:** `argThat` fits when a **single object** has multiple fields to check together. The lambda returns a boolean and checks `q != null` before reading fields. When the full `Quote` is known and has reliable `equals`, `verify(publisher).publish(new Quote(...))` is simpler and stronger.

Matchers here are tools to **configure collaborator responses** or **verify key behaviors**. They are not the test's goal in themselves; the goal remains proving `ShippingQuoteService` returns accurate quotes and prevents invalid side effects.

## 5. Combining Matchers According to Mockito's Rules

### Rule: Once One Argument Uses a Matcher, All Arguments in That Call Must Use Matchers

When using matchers in a stubbing or verification invocation, **the remaining parameter positions of that exact call** must also be supplied via matchers:

```java
// VALID: both parameters of feeFor use matchers.
when(rates.feeFor(eq("INNER"), and(geq(1), leq(3))))
    .thenReturn(25_000);

// VALID: no matchers, all concrete values.
when(rates.feeFor("INNER", 2)).thenReturn(25_000);

// INVALID: mixing literal "INNER" with a matcher for the second argument.
// when(rates.feeFor("INNER", and(geq(1), leq(3))))
//     .thenReturn(25_000);
```

The invalid call can throw `InvalidUseOfMatchersException`. Fix it by wrapping the fixed value in `eq("INNER")`. The same rule applies to `verify`:

```java
// Assuming SUT called rates.feeFor("INNER", 2).
verify(rates).feeFor(eq("INNER"), and(geq(1), leq(3)));
```

However, when the exact argument is known and important, `verify(rates).feeFor("INNER", 2)` is usually clearer than accepting 1, 2, and 3 alike.

### A Combined Matcher Counts for One Parameter Position

The expression `and(geq(1), leq(3))` combines two sub-matchers into a condition for **one argument** of `feeFor`. Containing two calls (`geq` and `leq`) does not add an extra parameter to `feeFor`.

Never compute boolean combinations using Java operators such as `geq(1) && leq(3)`: matcher APIs return placeholder values rather than `Predicate` objects or actual comparison results. Combining matchers must be done via `AdditionalMatchers.and/or/not` or `ArgumentMatchers.argThat` with an appropriately typed predicate.

## 6. When Conditions Get Complex: Choose `argThat` or Split Tests

`and`, `or`, and `not` are very readable for "numeric range," "one of a few options," or "not equal to X." Yet when multiple fields inside **a single object** relate to one another, `argThat` can be easier to understand:

```java
verify(publisher).publish(argThat(q ->
        q != null
        && q.zone().startsWith("IN")
        && q.weightKg() >= 1
        && q.feeVnd() >= 0));
```

If you want to verify a relationship **between two arguments at different positions** (for example, price must exceed a threshold depending on quantity), a single `and(...)` cannot reference both arguments simultaneously. One option is `ArgumentCaptor` to capture the arguments after the call and assert the relationship:

```java
// Suppose PricingGateway sends report(int quantity, long totalVnd).
// Illustrative snippet, requiring corresponding mocks and SUT call.
ArgumentCaptor<Integer> quantityCaptor =
        ArgumentCaptor.forClass(Integer.class);
ArgumentCaptor<Long> amountCaptor =
        ArgumentCaptor.forClass(Long.class);

verify(pricingGateway).report(
        quantityCaptor.capture(),
        amountCaptor.capture());

int quantity = quantityCaptor.getValue();
long amountVnd = amountCaptor.getValue();
assertEquals(quantity * 10_000L, amountVnd);
```

`ArgumentCaptor` inspects the actual values sent by the SUT after execution, making it suitable for cross-parameter assertions; in this snippet `PricingGateway`, `report`, and both captors must be declared in the real test. When exact values can be computed directly, `verify` with concrete arguments is simpler.

**Do not turn a test case into a giant logic puzzle.** If nested `and(or(...), not(...))` expressions become hard to read, consider splitting business scenarios, giving tests clear names, or using `argThat` with a readable condition.

## 7. Subtle Pitfalls That Cause Confusion

### 7.1. `not(eq("BLOCKED"))` Can Include `null`

Negating a value says only that the argument **does not equal** that value. It does not guarantee the argument is non-`null`. In our example, the SUT explicitly rejects `zone == null` before calling `rates`. If testing a collaborator directly and you want "non-null AND not `BLOCKED`," `argThat` expresses both clearly:

```java
// Suppose gateway.validateZone(String zone) is called by SUT.
verify(gateway).validateZone(argThat(zone ->
        zone != null && !zone.equals("BLOCKED")));
```

`ArgumentMatchers.anyString()` also does not match `null` in modern Mockito releases. When `null` is a valid contract case, use an appropriate matcher such as `isNull()` or `nullable(String.class)`.

### 7.2. Open and Closed Interval Boundaries Are Easy to Off-By-One

`and(gt(1), lt(3))` matches only the integer **2**, not 1 or 3. `and(geq(1), leq(3))` matches 1, 2, and 3. When business logic has fee thresholds, write tests at **boundary values** and **just outside boundaries** (0, 1, 3, 4), rather than running a single midpoint value and assuming all boundaries hold.

### 7.3. Overly Broad Matchers Can Mask Bugs

`verify(payment).charge(anyString(), and(gt(0L), lt(1_000_000L)))` can pass even if the SUT bills the wrong customer or wrong amount. For payments, the right customer and right amount are usually the contract; assert specifically with `verify(payment).charge("C-01", 300_000L)`. Range matchers help when **multiple values are valid** and that flexibility is the test's intent.

### 7.4. Overlapping Stubbings Create Confusion

Suppose the same mock has two stubbings matching `feeFor("INNER", 2)`, one for `[1, 3]` and another with a very broad matcher. Which applies depends on stubbing precedence and setup order, making the test hard to follow. Pick one intentional response per test case, or split scenarios into independent tests. Avoid configuring multiple stubs just to "cover everything."

### 7.5. `cmpEq` and `aryEq` Carry Specific Semantics

`AdditionalMatchers` also provides specialized matchers:

```java
// Illustration: BigDecimal values can share numeric value with different scale.
// When the contract compares via compareTo, cmpEq fits.
verify(billingGateway).charge(
        org.mockito.AdditionalMatchers.cmpEq(
                new java.math.BigDecimal("10.0")));

// Illustration: matching array contents rather than reference identity.
verify(reportGateway).submit(
        org.mockito.AdditionalMatchers.aryEq(new int[]{1, 2, 3}));
```

These two snippets assume the SUT called mocks with `charge(BigDecimal)` and `submit(int[])` respectively; they illustrate API usage, not a standalone test. `cmpEq` compares via `Comparable.compareTo`: `BigDecimal("10.0")` and `BigDecimal("10.00")` count as numerically equivalent even though `equals` differs due to `scale`. `aryEq` fits when array content comparison is required.

These are **Mockito library** matchers, not business validation algorithms. Pick comparison semantics matching the SUT's true contract.

## 8. Self-Practice

**Exercise 1.** A stub must match zone `"INNER"` or `"NEAR"`, and weight from **2 to 5 kg inclusive**. Write the matcher expression.

**Sample Answer:**

```java
when(rates.feeFor(
        or(eq("INNER"), eq("NEAR")),
        and(geq(2), leq(5))))
    .thenReturn(30_000);
```

**Exercise 2.** Which integers among 2, 3, 4, 5 does `and(gt(2), lt(5))` match?

**Answer:** Only 3 and 4. Both `gt` and `lt` are open bounds.

**Exercise 3.** Why is `verify(rates).feeFor("INNER", and(geq(1), leq(3)))` invalid?

**Answer:** Within the same invocation, the second argument uses a matcher while the first uses a literal. Fix it as `verify(rates).feeFor(eq("INNER"), and(geq(1), leq(3)))` or use two concrete values if known.

**Exercise 4.** The SUT calls a payment gateway with customer ID and amount. When should you prefer `verify(payment).charge("C-01", 300_000L)` over `verify(payment).charge(anyString(), and(gt(0L), lt(1_000_000L)))`?

**Answer:** When the contract requires charging the exact customer `C-01` for exact `300,000 VND`. An overly broad condition will miss serious errors.

**Exercise 5.** You want to verify an event has `zone() != null`, `weightKg()` in `[1, 3]`, and `feeVnd() >= 0`. What should you choose?

**Answer:** `argThat(event -> event != null && ...)` fits a single multi-field object. If the exact full event is known upfront and has reliable `equals`, concrete-value comparison is even easier to read.

**Exercise 6.** Is `not(eq("BLOCKED"))` sufficient to require a non-null input different from `BLOCKED`?

**Answer:** No. Negating `eq("BLOCKED")` does not enforce non-null. Use `argThat(zone -> zone != null && !zone.equals("BLOCKED"))` or validate null inside the SUT.

## Key Takeaways

**`AdditionalMatchers` helps express per-argument conditions with `and`, `or`, `not`, and comparisons `gt/geq/lt/leq`.** Combine them with `ArgumentMatchers.eq` in multi-parameter calls; use `argThat` for multi-field rules on a complex object and `ArgumentCaptor` when inspecting outgoing values. Above all, **matchers must express the real business contract**: match exact values when exactness is required, use ranges or combinators when multiple values are genuinely valid, and avoid brittle or weak tests.
