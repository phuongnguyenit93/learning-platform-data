# Input Domain Partitioning, Boundary Values, and Empty Cases

## 1. Why Can Testing Pure Functions Still Miss Major Bugs?

In functional programming, a pure function produces the same result for the same inputs and modifies no external state. That is a significant advantage: we can supply inputs, receive outputs, and compare against expectations without mocking many dependencies.

However, **being easy to test does not mean having tested thoroughly**. A pricing function tested only with "buy 1 item" and "buy 2 items" can still fail when quantity is 0, negative, or huge. A list-processing function might work for a three-element list yet fail on an empty list. An `allMatch` call can return `true` on an empty `Stream`, allowing an approval check to pass a record with zero approvers.

Example:

```java
static boolean allApproved(
    java.util.List<Boolean> approvals
) {
    return approvals.stream().allMatch(Boolean::booleanValue);
}
```

For `List.of(true, true)`, the result is `true`. Yet for `List.of()`, the result is **also `true`**, because "every element is true" holds vacuously (*vacuous truth*). If the business requirement is "there must be at least one approver," this function is incomplete.

This lesson belongs to the **Testing** chapter of the **FUNCTIONAL_PROGRAMMING** module, serving the goals of understanding and applying pure functions, data immutability, higher-order functions, composition, recursion, lazy evaluation, side effects, Functor/Monad, and software design trade-offs. Its focus is test-case design techniques: **input domain partitioning**, **boundary value testing**, and **empty cases**. Examples use Java 17 and JUnit Jupiter 5; the concepts transfer to other languages.

### After This Lesson, You Will Be Able To

1. Translate a function contract into **equivalence partitions**.
2. Identify **boundary points** and choose values immediately below, right at, and immediately above each boundary.
3. Distinguish `null`, empty values, zero elements, not-found states, and failures.
4. Write tests for integers, floating-point numbers, strings, collections, `Optional`, `Stream`, and `Result` structures.
5. Properly verify algebraic laws over valid input domains.
6. Choose independent test oracles, avoiding tests that merely repeat the algorithm under test.
7. Recognize discrepancies caused by overflow, integer division, time, mutable state, and parallel processing.
8. Combine boundary examples, parameterized tests, and property-based testing in a controlled way.

## 2. Foundational Concepts: Input Domain, Equivalence Classes, and Oracles

An **input domain** is the set of values a function can be called with. Do not confuse it with the *valid* input domain.

Example:

```java
static int calculateFee(int quantity) { /* ... */ }
```

The `int` type allows every value from `Integer.MIN_VALUE` to `Integer.MAX_VALUE`. Yet the business contract might only allow `1 <= quantity <= 100`. Values outside this range are still part of the input domain reachable **from callers**, and the function needs a clear policy: reject, return a typed error, or handle otherwise.

### 2.1. Input Domain Partitioning

**Equivalence partitioning** divides the input domain into classes where values in the same class are expected to be processed by **the same rule**.

For `quantity` accepting only 1 through 100, an initial partition is:

| Class | Condition | Expectation |
| --- | --- | --- |
| A | `quantity < 1` | Rejected |
| B | `1 <= quantity <= 100` | Accepted |
| C | `quantity > 100` | Rejected |

These are three **behavioral classes**, not three sole test values. We can choose one representative per class to catch many bugs, then add boundaries to catch `<`/`<=`, off-by-one, and overflow defects.

### 2.2. Boundary Values

Boundaries are where processing rules can change state:

```text
... -1   0 | 1   2 ... 99  100 | 101  102 ...
         ^   ^           ^     ^
      invalid valid    valid invalid
```

For the closed interval `[1,100]`, common boundary selections are:

```text
0, 1, 2, 99, 100, 101
```

This is the *below-boundary – at-boundary – above-boundary* pattern, adjusted to the actual domain. For `int`, type-domain boundaries like `Integer.MIN_VALUE` and `Integer.MAX_VALUE` also exist. Not every scenario needs all extremes tested; prioritize by risk and overflow-prone computation paths.

### 2.3. Test Oracles

A **test oracle** is the basis for determining the correct output for an input: an independent formula, business table, invariant, or trusted reference implementation.

A test like:

```java
assertEquals(
    price * quantity,
    price * quantity
);
```

has no value: it does not call the function under test. Another test that computes `expected` using **the same complex logic copied from the implementation** can repeat the exact same bug. It is better to pick small inputs calculable by hand, use specification tables, or use a wider-domain arithmetic oracle.

## 3. Six-Step Process for Designing a Test Suite from a Contract

Before writing `@Test`, follow this process:

1. **Define the contract:** types, preconditions, postconditions, null policy, exceptions, ordering, and side effects.
2. **List data dimensions:** quantity, price, status, length, presence/absence, order, error type.
3. **Partition each dimension:** valid/invalid; empty/one/many; negative/zero/positive; matching elements present/absent.
4. **Select boundaries:** adjacent to behavior transitions and risky arithmetic extremes.
5. **Determine the oracle:** values, error types, required messages, input invariants, effect traces if any.
6. **Prioritize and automate:** example tests, parameterized tests, property/metamorphic tests, plus regression cases from real bugs.

Diagram:

```text
  Business description
         │
         ▼
   Explicit contract
         │
         ▼
  Equivalence classes
         │
         ▼
   Boundary values
         │
         ▼
  Expected / Oracle
         │
         ▼
   Named test suite
         │
         ▼
  Feedback → refine contract
```

A small decision table can save a lot of time compared to writing dozens of random tests only to realize later that empty cases were missed.

## 4. First Example: Parsing a Quantity into a Valid Value

Consider a function receiving a form string and returning a parse result. We pick an **explicit** specification:

- `null`, empty string, or whitespace-only string: malformed input error.
- Only ASCII digits `0-9` accepted, starting with `1-9`.
- No `+`, `-`, leading zeros, or leading/trailing spaces accepted.
- `0` is invalid.
- Only numbers in `1..Integer.MAX_VALUE` are accepted.
- Values exceeding `Integer.MAX_VALUE` produce an out-of-range error **distinct** from syntax errors.
- Do not throw exceptions for expected data errors; return a typed result.

This is **one sample policy**, not a universal integer-parsing rule for all systems.

### 4.1. Modeling the Result Type with a `sealed interface`

```java
sealed interface QuantityParse
    permits QuantityParse.Valid, QuantityParse.Invalid {

    record Valid(int value) implements QuantityParse {
        public Valid {
            if (value <= 0) {
                throw new IllegalArgumentException("positive required");
            }
        }
    }

    record Invalid(String code) implements QuantityParse {
        public Invalid {
            java.util.Objects.requireNonNull(code, "code");
        }
    }
}
```

Both variants are records, so they have content-based `equals` and `hashCode`. Tests can compare `new QuantityParse.Valid(1)` directly with the returned value without checking object identity.

### 4.2. The Function Under Test

```java
static QuantityParse parseQuantity(String raw) {
    if (raw == null || !raw.matches("[1-9][0-9]*")) {
        return new QuantityParse.Invalid("invalid_format");
    }

    try {
        return new QuantityParse.Valid(
            Integer.parseInt(raw)
        );
    } catch (NumberFormatException exception) {
        return new QuantityParse.Invalid("out_of_range");
    }
}
```

`Integer.parseInt` can throw when the number exceeds range, but we **only catch** `NumberFormatException` for a defined case. The function writes no external state; for the same `raw`, it returns identical result content.

**Remember:** This function intentionally does not `trim`. If a test passes `" 5 "` expecting `Valid(5)`, that test is proposing **a new policy**, not testing the stated specification.

## 5. Partitioning Input Strings: Beyond Just "Valid/Invalid"

For `parseQuantity`, split into multiple classes rather than one giant "invalid" bucket:

| Group | Representative Example | Expected Result |
| --- | --- | --- |
| Missing reference | `null` | `Invalid("invalid_format")` |
| Empty string | `""` | `Invalid("invalid_format")` |
| Whitespace only | `" "`, `"\t"` | `Invalid("invalid_format")` |
| Zero | `"0"` | `Invalid("invalid_format")` |
| Negative sign | `"-1"` | `Invalid("invalid_format")` |
| Plus sign | `"+1"` | `Invalid("invalid_format")` |
| Leading zero | `"01"` | `Invalid("invalid_format")` |
| Non-ASCII-digit chars | `"1a"`, `"1.2"` | `Invalid("invalid_format")` |
| Small valid values | `"1"`, `"2"` | `Valid(1)`, `Valid(2)` |
| Typical valid value | `"125"` | `Valid(125)` |
| Maximum `int` value | `"2147483647"` | `Valid(Integer.MAX_VALUE)` |
| One above max | `"2147483648"` | `Invalid("out_of_range")` |
| Very long digit string | `"999999999999999999999"` | `Invalid("out_of_range")` |
| Number with outer spaces | `" 5 "` | `Invalid("invalid_format")` |
| Non-ASCII digits | `"１２"` (fullwidth) | `Invalid("invalid_format")` |

Why separate `invalid_format` and `out_of_range`? Because they correspond to two distinct implementation branches: digit pattern matching and conversion to `int`. A test suite checking only that "both return `Invalid`" without asserting **the error code** can miss an error-classification bug.

### 5.1. Numeric Boundaries

For valid positive integer strings:

```text
"0"    → invalid_format
"1"    → Valid(1)
"2"    → Valid(2)
...
"2147483646" → Valid(...)
"2147483647" → Valid(Integer.MAX_VALUE)
"2147483648" → out_of_range
```

Choosing inputs immediately below and above limits catches comparison or conversion bugs better than testing only `"100"`.

### 5.2. Unicode Digit Characters Are Not Automatically Accepted

Java has several APIs that recognize Unicode digit characters, whereas regex `[0-9]` in this specification intentionally describes **ASCII digits**. If an application serves multiple locales and needs to accept other digits, update the specification, normalize input, and add separate tests.

## 6. JUnit 5: Parameterized Testing from Partition Tables

JUnit Jupiter supports `@ParameterizedTest` to express one test intent across multiple inputs. The examples below use `org.junit.jupiter.params`, which requires the corresponding dependency in the project.

### 6.1. Testing Valid Values with `@CsvSource`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class QuantityParserTest {
    @ParameterizedTest
    @CsvSource({
        "1, 1",
        "2, 2",
        "125, 125",
        "2147483647, 2147483647"
    })
    void parsesValidQuantities(
        String raw,
        int expected
    ) {
        assertEquals(
            new QuantityParse.Valid(expected),
            parseQuantity(raw)
        );
    }
}
```

In this example, `parseQuantity` is a static method in the production or test class being called. If declared on `QuantityParser`, use `QuantityParser.parseQuantity(raw)`. You do not need to test every `int` value; what matters is covering the identified classes and boundaries.

### 6.2. Testing Malformed Syntax with `@ValueSource`

```java
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest
@ValueSource(strings = {
    "", " ", "\t", "0", "-1", "+1",
    "01", "1a", "1.2", " 5 ", "１２"
})
void rejectsMalformedInput(String raw) {
    assertEquals(
        new QuantityParse.Invalid("invalid_format"),
        parseQuantity(raw)
    );
}
```

`@ValueSource(strings=...)` does not pass a Java `null` argument. To test `null`, use `@NullSource` or `@NullAndEmptySource` depending on the goal.

### 6.3. Null Needs Its Own Test or Source

```java
import org.junit.jupiter.params.provider.NullSource;

@ParameterizedTest
@NullSource
void rejectsNull(String raw) {
    assertEquals(
        new QuantityParse.Invalid("invalid_format"),
        parseQuantity(raw)
    );
}
```

If the same policy applies to both `null` and empty strings, `@NullAndEmptySource` can be used. Still, **`null` and empty remain two distinct values**; the annotation only feeds both into the same test method.

### 6.4. Testing Numeric Overflow with `@MethodSource`

```java
import java.util.stream.Stream;
import org.junit.jupiter.params.provider.MethodSource;

@ParameterizedTest
@MethodSource("tooLargeInputs")
void rejectsOutOfRange(String raw) {
    assertEquals(
        new QuantityParse.Invalid("out_of_range"),
        parseQuantity(raw)
    );
}

static Stream<String> tooLargeInputs() {
    return Stream.of(
        "2147483648",
        "999999999999999999999"
    );
}
```

`@MethodSource` suits large datasets or complex structures. It can also construct `Arguments` containing multiple fields; avoid cramming unreadable CSV when expectations are records, enums, or multi-input combinations.

## 7. Partition Not Only by Type, but Also by **Business Meaning**

An important principle: **two equally valid values can still belong to two different classes that require separate testing**.

Example quantity tiering rule:

```java
static String tier(int quantity) {
    if (quantity < 1 || quantity > 100) {
        throw new IllegalArgumentException("invalid quantity");
    }

    if (quantity <= 10) {
        return "SMALL";
    }

    if (quantity <= 50) {
        return "MEDIUM";
    }

    return "LARGE";
}
```

The valid partition is no longer just `[1,100]` but:

| Class | Range | Expectation |
| --- | --- | --- |
| Invalid below | `(-∞,0]` | Exception |
| SMALL | `[1,10]` | `"SMALL"` |
| MEDIUM | `[11,50]` | `"MEDIUM"` |
| LARGE | `[51,100]` | `"LARGE"` |
| Invalid above | `[101,+∞)` | Exception |

Boundary test values: `0,1,2,9,10,11,49,50,51,99,100,101`.

Testing only `5` and `70` could miss accidentally using `quantity < 10` instead of `quantity <= 10`.

### 7.1. Inclusive vs. Exclusive Boundaries

The two formulas:

```text
1 <= quantity <= 10
1 <= quantity < 10
```

differ at **`quantity = 10`**. Therefore, boundary tests have high fault-detection power against off-by-one bugs.

### 7.2. Discrete vs. Continuous Domains

For integers, "just below" 10 is 9. For real numbers, there is no single value "just below 10" mathematically. In `double`, `Math.nextDown(10.0)` and `Math.nextUp(10.0)` pick adjacent representable values, though you must check whether that matches the intended business precision/unit.

If prices are integer cents or `BigDecimal` with fixed scale, boundaries should be chosen in **valid currency units**, not merely by `double` bit representations.

## 8. Designing Test Suites with Multi-Condition Decision Tables

Real-world inputs often have multiple dimensions. Suppose an ordering policy specifies:

- Product SKU must be present and non-blank.
- Quantity must be between 1 and 100.
- Customer must be active.
- Order receives a discount if the customer is a VIP member.

Decision table:

| Valid SKU | Valid Quantity | Active | VIP | Expectation |
| --- | --- | --- | --- | --- |
| No | Any | Any | Any | SKU error |
| Yes | No | Any | Any | Quantity error |
| Yes | Yes | No | Any | Inactive error |
| Yes | Yes | Yes | No | Create order without discount |
| Yes | Yes | Yes | Yes | Create order with discount |

You also need an **error precedence rule** when multiple conditions fail simultaneously. For example, invalid SKU and quantity = 0: which error comes first? If the specification does not specify, the test should not invent an error message; confirm the contract first.

### 8.1. You Do Not Always Need the Full Cartesian Product

With 10 independent boolean flags, all combinations total `2^10 = 1024` cases, before even counting numeric boundaries. Running every combination is not always efficient.

Practical strategy:

1. Cover every equivalence class.
2. Prioritize risky boundaries.
3. Test **likely fault-inducing interactions**, especially multiple conditions failing together.
4. Use pairwise/covering arrays when dimensionality is large and low-order interactions are assumed.
5. Use property-based testing to generate more data within rule-governed domains.

Pairwise **does not prove** all three-way or four-way interactions are bug-free. If an important invariant involves several dimensions simultaneously, write dedicated cases for it.

## 9. A Pure Pricing Core for Testing Arithmetic Boundaries

We pick an example rich in numeric boundaries: computing a quote from quantity, integer VND unit price, and integer discount percentage. Contract:

- `quantity` is positive.
- `unitPriceVnd >= 0`.
- `discountPercent` lies in `[0,100]`.
- `subtotalVnd = quantity × unitPriceVnd` must fit in `long`.
- `discountVnd = floor(subtotalVnd × discountPercent / 100)`; since terms are non-negative, this rounds down.
- `totalVnd = subtotalVnd − discountVnd`.
- Input domain violation: `IllegalArgumentException`.
- Product exceeding `long` range: `ArithmeticException`.
- No I/O performed, no argument mutation.

### 9.1. Result Type

```java
record Quote(
    long subtotalVnd,
    long discountVnd,
    long totalVnd
) {}
```

Records have content-based equality. Tests can use `assertEquals(new Quote(...), actual)`; do not use `==` to compare object identity.

### 9.2. Illustrative Java 17 Implementation

```java
import java.math.BigInteger;

final class Pricing {
    private Pricing() {}

    static Quote quote(
        int quantity,
        long unitPriceVnd,
        int discountPercent
    ) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        if (unitPriceVnd < 0) {
            throw new IllegalArgumentException(
                "price must be nonnegative"
            );
        }

        if (discountPercent < 0 || discountPercent > 100) {
            throw new IllegalArgumentException(
                "discount outside [0,100]"
            );
        }

        long subtotal = Math.multiplyExact(
            (long) quantity,
            unitPriceVnd
        );

        // Widen intermediate computation to avoid overflow when
        // subtotal * discountPercent exceeds long.
        long discount = BigInteger.valueOf(subtotal)
            .multiply(BigInteger.valueOf(discountPercent))
            .divide(BigInteger.valueOf(100))
            .longValueExact();

        long total = subtotal - discount;

        return new Quote(subtotal, discount, total);
    }
}
```

Why use `BigInteger` when multiplying for the discount? Even if `subtotal` fits in `long`, `subtotal * 100` can exceed `long`. Using a sufficiently large intermediate preserves **the stated rounding rule** instead of arbitrarily falling back to `double`.

**Note:** This is an illustrative monetary rule in an integer VND domain. Real accounting systems may use `BigDecimal` with a different scale/rounding policy. When changing policy, both contract and tests must change.

## 10. Partitioning Inputs of `Pricing.quote`

There are three value axes:

### 10.1. Quantity

| Class | Representative Values | Expectation |
| --- | --- | --- |
| Negative | `-1`, `Integer.MIN_VALUE` | `IllegalArgumentException` |
| Zero | `0` | `IllegalArgumentException` |
| Small positive | `1`, `2` | Valid if price fits |
| Large positive | `Integer.MAX_VALUE` | Valid or overflow depending on price |

### 10.2. Unit Price

| Class | Representative Values | Expectation |
| --- | --- | --- |
| Negative | `-1L`, `Long.MIN_VALUE` | `IllegalArgumentException` |
| Zero | `0L` | Valid, `subtotal = 0` |
| Small positive | `1L`, `100L` | Valid if product fits |
| Very large | `Long.MAX_VALUE` | Possibly valid when `quantity = 1`, overflow when `quantity >= 2` |

### 10.3. Discount Rate

| Class | Representative Values | Expectation |
| --- | --- | --- |
| Below 0 | `-1` | `IllegalArgumentException` |
| At 0 | `0` | Discount equals 0 |
| Mid-range | `1`, `50`, `99` | Formula exercises integer division |
| At 100 | `100` | Total equals 0 |
| Above 100 | `101` | `IllegalArgumentException` |

**Key takeaway:** Having `quantity` and `unitPriceVnd` individually valid is **not enough**; their product can overflow. Therefore, you must include an **interaction** class between the two dimensions rather than testing each parameter in isolation.

## 11. Testing `long` Multiplication Boundaries

When `quantity = 2`, the largest non-overflowing price is `Long.MAX_VALUE / 2` (integer division).

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PricingTest {
    @Test
    void acceptsLargestSafeUnitPriceForTwoUnits() {
        long unitPrice = Long.MAX_VALUE / 2;

        Quote result = Pricing.quote(2, unitPrice, 0);

        assertEquals(
            new Quote(
                unitPrice * 2,
                0L,
                unitPrice * 2
            ),
            result
        );
    }

    @Test
    void rejectsFirstUnitPriceThatOverflowsForTwoUnits() {
        long unitPrice = Long.MAX_VALUE / 2 + 1;

        assertThrows(
            ArithmeticException.class,
            () -> Pricing.quote(2, unitPrice, 0)
        );
    }
}
```

This is a high-detection-power test pair: **right at the valid boundary** and **immediately beyond the boundary**. Calling `Math.multiplyExact` in production is verified using a `long`-domain oracle: we do not directly copy the implementation to compute expectations.

### 11.1. The Boundary Is Not at `Long.MAX_VALUE` for Every Quantity

If `quantity = 100`, the maximum safe unit price differs from when `quantity = 2`:

```text
maximumSafeUnitPrice =
    floor(Long.MAX_VALUE / quantity)
```

Thus testing only `Long.MAX_VALUE` for the price parameter is insufficient. One parameter's valid domain can **depend on another parameter**.

### 11.2. Simultaneously Invalid Inputs

```java
assertThrows(
    IllegalArgumentException.class,
    () -> Pricing.quote(0, Long.MAX_VALUE, 101)
);
```

The function reports the quantity error first because it checks `quantity` first. If error ordering is a public contract, the test should check **type, message, and side effects**; otherwise, the test only needs to assert rejection on this input group.

## 12. Testing Discount Policies and Integer Division

Certain values readily expose off-by-one bugs:

| Subtotal | Percent | Floor Discount | Total |
| ---: | ---: | ---: | ---: |
| 0 | 10 | 0 | 0 |
| 1 | 10 | 0 | 1 |
| 9 | 10 | 0 | 9 |
| 10 | 10 | 1 | 9 |
| 11 | 10 | 1 | 10 |
| 99 | 10 | 9 | 90 |
| 100 | 10 | 10 | 90 |
| 101 | 10 | 10 | 91 |
| 100 | 0 | 0 | 100 |
| 100 | 100 | 100 | 0 |

JUnit example:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

@ParameterizedTest
@CsvSource({
    "1, 10, 0, 1",
    "9, 10, 0, 9",
    "10, 10, 1, 9",
    "11, 10, 1, 10",
    "99, 10, 9, 90",
    "100, 10, 10, 90",
    "101, 10, 10, 91",
    "100, 0, 0, 100",
    "100, 100, 100, 0"
})
void respectsIntegerDiscountPolicy(
    long unitPrice,
    int percent,
    long expectedDiscount,
    long expectedTotal
) {
    Quote actual = Pricing.quote(1, unitPrice, percent);

    assertEquals(
        expectedDiscount,
        actual.discountVnd()
    );

    assertEquals(
        expectedTotal,
        actual.totalVnd()
    );
}
```

If the formula were switched to `Math.round` or `double`, several cases would change results. Tests target **the exact rounding policy**, not just a few neat round numbers.

### 12.1. An Independent Oracle for Large Data

In a property-based test suite, expectations can be calculated with `BigInteger` and compared against the function under test. Yet if production also uses `BigInteger`, supplement with **a hand-calculated example table** so a bug in the division/rounding rule is not duplicated in both implementation and oracle.

## 13. Empty Cases: Not Just `null`

Distinguish at least six states:

| State | Example | Meaning |
| --- | --- | --- |
| Null reference | `List<String> items = null` | No `List` object |
| Empty list | `List.of()` | `List` exists, zero elements |
| List containing empty string | `List.of("")` | One element, which is the empty string |
| Empty `Optional` | `Optional.empty()` | `Optional` wrapper exists, value absent |
| Empty `Stream` | `Stream.empty()` | Pipeline has 0 elements |
| Error `Result` | `Err("invalid")` | Failure outcome carrying error info |

These states are not interchangeable.

```java
List<String> a = List.of();
List<String> b = List.of("");

System.out.println(a.size()); // 0
System.out.println(b.size()); // 1
```

In `a`, there are no elements to test empty-string handling. In `b`, there is one empty-string element to process. A function assuming "all elements are non-empty" can behave differently between the two cases.

### 13.1. Null Policy Belongs to the Contract

A function receiving `List<T>` may:

1. Forbid `null` and throw `NullPointerException`.
2. Treat `null` as an empty list.
3. Return a typed error.
4. Follow another domain-specific rule.

No single policy fits every API. During refactoring, turning `null` into `List.of()` can mask data errors if callers previously received a format error.

## 14. Empty Sets in Algebra: Fold Identities

One reason FP handles empty collections cleanly is that aggregation operations have **identity elements**:

```text
Addition:    0 + x = x
Multiply:    1 × x = x
List concat: [] ++ xs = xs
And:         true && p = p
Or:          false || p = p
```

With Java Streams:

```java
import java.util.List;

List<Integer> empty = List.of();

int sum = empty.stream()
    .mapToInt(Integer::intValue)
    .sum(); // 0

long count = empty.stream()
    .count(); // 0L

int product = empty.stream()
    .reduce(1, (a, b) -> a * b); // 1
```

This is **the contract of folding with an identity**, not a claim that averages, extrema, or quantiles on empty data are always meaningful.

### 14.1. `reduce` Without Identity Returns `Optional`

```java
java.util.Optional<Integer> max = empty.stream()
    .max(Integer::compareTo);

// Optional.empty()
```

That expresses "no maximum value exists" rather than inventing a sentinel number that could collide with valid data.

### 14.2. Do Not Pick the Wrong Identity Just to Avoid `Optional`

```java
int wrongMin = List.of(7, 3, 5).stream()
    .reduce(0, Integer::min);

// wrongMin = 0, while the minimum of the data is 3.
```

Using identity `0` for minimum over positive numbers can always yield `0`. This is a logic bug, not a syntax issue. Use `min` returning `OptionalInt`/`Optional<T>`, or an identity proven valid for the domain.

## 15. Empty Streams: `anyMatch`, `allMatch`, and `noneMatch`

The three match operations return different results on an empty `Stream`:

```java
import java.util.stream.Stream;

boolean any = Stream.<Integer>empty()
    .anyMatch(n -> n > 0); // false

boolean all = Stream.<Integer>empty()
    .allMatch(n -> n > 0); // true

boolean none = Stream.<Integer>empty()
    .noneMatch(n -> n > 0); // true
```

Because:

```text
anyMatch(p)  ≡ there exists x satisfying p(x)
allMatch(p)  ≡ for all x, p(x)
noneMatch(p) ≡ there exists no x satisfying p(x)
```

On an empty set there is no element witnessing existence, so `anyMatch` is `false`. Nor is there any counterexample to the universal statement, so `allMatch` is `true`. `noneMatch` is `true` because no element satisfies the predicate.

### 15.1. Turn Logic Rules into Business Tests

If an approval group requires **at least one member and all approved**, the right function is:

```java
static boolean approved(
    List<Boolean> approvals
) {
    java.util.Objects.requireNonNull(
        approvals,
        "approvals"
    );

    return !approvals.isEmpty()
        && approvals.stream()
            .allMatch(Boolean::booleanValue);
}
```

Test table:

| Input | Result |
| --- | --- |
| `[]` | `false` |
| `[true]` | `true` |
| `[false]` | `false` |
| `[true,true]` | `true` |
| `[true,false]` | `false` |

The tests cover **empty, one element, multiple elements**, as well as `false` positions in the list. With `List.of(true, null)`, `List.of` forbids `null` at creation time; if real sources can contain `null`, construct via another API and define the null policy.

### 15.2. Do Not Measure Correctness by Callback Invocation Counts

`allMatch` can short-circuit. Tests should verify **the boolean and business conditions**, rather than asserting a predicate ran an exact number of times on a parallel stream.

## 16. Empty Values in `Optional`: Absent vs. Present Containing Empty

`Optional.ofNullable` yields empty on `null`, yet **an empty string is still a present value**:

```java
import java.util.Optional;

Optional<String> absent =
    Optional.ofNullable(null);

Optional<String> presentEmpty =
    Optional.of("");

System.out.println(absent.isEmpty()); // true
System.out.println(presentEmpty.isPresent()); // true
```

`Optional<String>` distinguishes:

```text
None
Some("")
Some("A")
```

A test suite containing only `Optional.empty()` and `Optional.of("A")` misses the policy for `Some("")`.

### 16.1. Mapper Returning Null in `Optional`

```java
Optional<String> result = Optional.of("A")
    .map(value -> (String) null);

// result.isEmpty() == true
```

By the `Optional.map` contract, a `null` mapper result becomes empty. Meanwhile, `flatMap` requires the callback to return **a non-null `Optional`**:

```java
// Throws NullPointerException when the first Optional has a value:
// Optional.of("A")
//     .flatMap(value -> (Optional<String>) null);
```

These are two classes to partition: **empty/present `Optional` input** and **callback behavior** when invoked. If callbacks must never return `null`, a test catching `null` can serve as a contract guard rather than silently permitting data loss.

## 17. `Optional` from Searches: Test First, Middle, Last, and Not Found

A function:

```java
static Optional<Integer> findFirstEven(
    List<Integer> values
) {
    return values.stream()
        .filter(n -> n % 2 == 0)
        .findFirst();
}
```

has at least five groups:

| Input | Expectation |
| --- | --- |
| `[]` | `Optional.empty()` |
| `[1,3,5]` | `Optional.empty()` |
| `[2,3,4]` | `Optional.of(2)` |
| `[1,2,4]` | `Optional.of(2)` |
| `[1,3,4]` | `Optional.of(4)` |

Add `[4,2]` to verify "first" by encounter order: the result must be `4`, not the smallest value `2`.

### 17.1. `findFirst` vs. `findAny`

`findFirst` on an ordered `List` stream preserves the first element in encounter order. `findAny` is allowed to return any matching element and should not be tested by asserting one fixed element when multiple match.

For `findAny`, the oracle should check:

```text
If a matching element exists:
    result is present
    value belongs to source
    value satisfies condition

If no matching element exists:
    result is empty
```

This is an important example: **the oracle must match the contract**, not the coincidence of a single run.

### 17.2. Sources with `null` Elements

`List.of(null)` throws NPE immediately at creation; to test lists containing `null`, use `Arrays.asList((Integer) null)` or a `List` permitting nulls.

If a predicate auto-unboxes `Integer` like `n % 2`, `null` can trigger NPE. Do not silently add `filter(Objects::nonNull)` when the existing contract requires rejecting invalid data.

## 18. Collection Size Partitioning: 0, 1, 2, N, and Very Large

When a function processes `List<T>`, size is often an independent partitioning axis:

| Size | Common Risks |
| --- | --- |
| 0 | Wrong identity, `get(0)`, division by zero |
| 1 | Assuming a next or previous element exists |
| 2 | First combine step, sorting/ties |
| Small N | Ordering, duplicates, `null` in the middle |
| Large N | Count/sum overflow, memory, performance, stack |
| Infinite/lazy | Non-termination, limits, short-circuiting |

Example calculating the mean by summing and dividing:

```java
static OptionalDouble meanOf(
    List<Integer> values
) {
    if (values.isEmpty()) {
        return OptionalDouble.empty();
    }

    long sum = values.stream()
        .mapToLong(Integer::longValue)
        .sum();

    return OptionalDouble.of(
        (double) sum / values.size()
    );
}
```

Tests must distinguish **empty** from **an actual average of `0.0`**:

```java
assertTrue(meanOf(List.of()).isEmpty());

assertEquals(
    0.0,
    meanOf(List.of(-1, 1)).orElseThrow()
);
```

**Limitations:** `long` sum can still overflow if the list is large enough; `double` average can lose precision on huge values. For input domains demanding exact precision, use a `BigInteger`/`BigDecimal` policy or checked summation.

## 19. Collectors on Empty Sources: Misleading Default Values

Java `Collectors` have several empty behaviors worth testing:

| Operation | Empty Stream |
| --- | --- |
| `Collectors.counting()` | `0L` |
| `Collectors.summingInt(...)` | `0` |
| `Collectors.summingLong(...)` | `0L` |
| `Collectors.averagingInt(...)` | `0.0` |
| `Collectors.averagingLong(...)` | `0.0` |
| `Collectors.summarizingInt(...)` | Count 0, Sum 0, Average 0.0 |
| `Stream.min(...)` | `Optional.empty()` |
| `Stream.max(...)` | `Optional.empty()` |
| `groupingBy(...)` from empty source | Empty `Map` |

### 19.1. An Average of 0 Does Not Mean Data Exists

```java
double average = List.<Integer>of().stream()
    .collect(
        java.util.stream.Collectors.averagingInt(
            Integer::intValue
        )
    );

// average == 0.0
```

If the UI needs to distinguish "no data" from "mean is 0," retain the count or return `OptionalDouble` per contract.

### 19.2. Empty `IntSummaryStatistics` Has Sentinel Min/Max

```java
var stats = java.util.stream.IntStream.empty()
    .summaryStatistics();

System.out.println(stats.getCount());   // 0
System.out.println(stats.getSum());     // 0
System.out.println(stats.getAverage()); // 0.0
System.out.println(stats.getMin());     // Integer.MAX_VALUE
System.out.println(stats.getMax());     // Integer.MIN_VALUE
```

These are initial values for accumulation, **not business min/max of an empty set**. Reporting tests should verify code **never displays sentinels as valid metrics**.

### 19.3. Grouping and Partitioning Differ with Zero Elements

`groupingBy` on an empty source returns an empty `Map`. `partitioningBy` returns a `Map` with two keys `true`/`false` by contract, using the downstream collector's result for each branch even when a branch has no elements.

```java
var counts = List.<Integer>of().stream()
    .collect(java.util.stream.Collectors.partitioningBy(
        n -> n > 0,
        java.util.stream.Collectors.counting()
    ));

// counts.get(true) == 0L
// counts.get(false) == 0L
```

This needs testing if the UI decides to display both categories even when one category has zero records.

## 20. `sequence` and `traverse`: Empty Input Is a Success Case

In FP, `sequence` turns a list of optional results into an optional result holding a list:

```text
List<Optional<T>>
       │
       ▼
Optional<List<T>>
```

The usual contract is:

- If all `Optional`s have values: `Some(List of values)`.
- If any `Optional` is empty: `None`.
- If **the input list is empty**: `Optional.of(List.of())`.

This is the identity/empty-product law: no element failed, so the "all must be present" condition holds vacuously.

### 20.1. Java 17 Implementation

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

static <T> Optional<List<T>> sequence(
    List<Optional<T>> input
) {
    Objects.requireNonNull(input, "input");

    List<T> output = new ArrayList<>(input.size());

    for (Optional<T> item : input) {
        Objects.requireNonNull(item, "item");

        if (item.isEmpty()) {
            return Optional.empty();
        }

        output.add(item.orElseThrow());
    }

    return Optional.of(List.copyOf(output));
}
```

### 20.2. Key Test Table

```java
assertEquals(
    Optional.of(List.of()),
    sequence(List.<Optional<Integer>>of())
);

assertEquals(
    Optional.of(List.of(1)),
    sequence(List.of(Optional.of(1)))
);

assertEquals(
    Optional.of(List.of(1, 2)),
    sequence(List.of(
        Optional.of(1),
        Optional.of(2)
    ))
);

assertTrue(
    sequence(List.of(
        Optional.of(1),
        Optional.<Integer>empty()
    )).isEmpty()
);
```

If business rules require **at least one line**, enforce that condition separately. Do not alter the general `sequence` definition to return `None` on an empty list and break the abstraction's fold law.

### 20.3. Avoid Dropping Data When Filtering Out Empty `Optional`s

```java
List<Integer> present = List.of(
    Optional.of(1),
    Optional.<Integer>empty(),
    Optional.of(3)
).stream().flatMap(Optional::stream).toList();

// [1, 3]
```

This expresses **partial acceptance**, not "all-or-nothing" `sequence`. In CSV/batch processing, it also loses failure positions; tests must reflect the actual desired policy.

## 21. Testing `Result` and Short-Circuit Correctness

Suppose a `Result<T,E>` type has `Ok(value)` and `Err(error)`, with rules:

- `map` transforms only `Ok`.
- `flatMap` continues on `Ok`, preserves `Err` on failure.
- `mapError` transforms only the error.
- An error result does not automatically throw an exception merely because it is `Err`.

Minimal equivalence classes for `flatMap`:

| Input | Callback | Expectation |
| --- | --- | --- |
| `Ok` | Returns `Ok` | Transformed `Ok` |
| `Ok` | Returns `Err` | New `Err` |
| `Err` | Not invoked | Original `Err` preserved |

Testing that the callback **does not run on `Err`** is useful because it belongs to the short-circuit contract:

```java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

// Assuming Result.err(...) and flatMap(...) follow the contract above.
Result<Integer, String> original = Result.err("bad");

Result<Integer, String> after = original.flatMap(value -> {
    calls.incrementAndGet();
    return Result.ok(value + 1);
});

// calls.get() == 0.
// after.equals(Result.err("bad")) == true.
```

Here `AtomicInteger` is solely a test observation tool; it is **not a pattern for writing pure production callbacks**. For generic APIs, also test callbacks returning `null` if the contract forbids nulls.

## 22. Functor/Monad Laws Also Have Data Domains to Partition

Algebraic laws are a strong oracle source, provided preconditions are stated clearly.

### 22.1. Identity for `map`

```text
fa.map(identity) = fa
```

With `Optional`:

```java
import java.util.function.Function;

Optional<Integer> present = Optional.of(5);
Optional<Integer> absent = Optional.empty();

assertEquals(
    present,
    present.map(Function.identity())
);

assertEquals(
    absent,
    absent.map(Function.identity())
);
```

Testing only `Some` while forgetting `None` misses a crucial branch of the abstraction.

### 22.2. Composition of `map`

```text
fa.map(f).map(g)
    =
fa.map(x -> g(f(x)))
```

Pick `f`/`g` functions whose results hit boundaries, such as:

- Integer `0`.
- Empty string.
- Empty list.
- A value of exact maximum length.

**However**, JDK's `Optional.map` turns a `null`-returning mapper into `Empty`, so general Functor laws may not hold for arbitrary nullable callbacks. State the laws over **pure, total, non-null-contract-compliant functions** within the chosen scope.

### 22.3. Monad `flatMap`

Three standard laws:

```text
Left identity:
    of(a).flatMap(f) = f(a)

Right identity:
    m.flatMap(Optional::of) = m

Associativity:
    m.flatMap(f).flatMap(g)
       = m.flatMap(a -> f(a).flatMap(g))
```

Write tests covering **both `Some` and `None`**, functions returning `Some`, and functions returning `None`. Testing only `f(n) = Optional.of(n+1)` fails to cover failure paths.

### 22.4. Do Not Force Laws onto Effectful Callbacks

If `f` reads a clock, updates a counter, uses randomness, or queries a DB, refactoring compositions can alter effect counts or timing. Pure laws do not prove equivalence for arbitrary Java callbacks.

## 23. Testing Null and Mutable Collections: Observing Aliasing

A common oversight when "switching to functional programming" is assuming `record` or `Optional` **automatically provides deep immutability**.

```java
record Basket(List<String> items) {}

List<String> source = new java.util.ArrayList<>();
source.add("A");

Basket basket = new Basket(source);
source.add("B");

System.out.println(basket.items()); // [A, B]
```

A test that only checks `basket.items()` immediately upon construction misses the alias.

### 23.1. If the Contract Requires a Snapshot

```java
record SafeBasket(List<String> items) {
    SafeBasket {
        items = List.copyOf(items);
    }
}
```

Test:

```java
List<String> source =
    new java.util.ArrayList<>(List.of("A"));

SafeBasket basket = new SafeBasket(source);

source.add("B");

assertEquals(
    List.of("A"),
    basket.items()
);

assertThrows(
    UnsupportedOperationException.class,
    () -> basket.items().add("C")
);
```

With `List<String>`, `String` is immutable so the example yields the desired content snapshot. With `List<MutablePerson>`, `List.copyOf` only protects list structure, **not deep copying each `Person`**. Tests must try mutating inner element state if the contract demands deep immutability.

### 23.2. Difference Between `Stream.toList()` and `Collectors.toCollection`

`Stream.toList()` returns an unmodifiable `List`. If an older API returned a mutable `ArrayList`, switching to `toList()` can break callers. Alongside content checks, test **mutability** if it is part of the contract.

## 24. Floating-Point Boundaries: Approximation, `NaN`, Infinity, and Signed Zero

`double` has data classes that integers lack:

| Class | Example | What to Test |
| --- | --- | --- |
| Negative finite | `-1.5` | Acceptance policy |
| Negative zero | `-0.0` | Equality/comparison rules |
| Positive zero | `0.0` | Zero boundary |
| Positive finite | `1.5` | Approximate result |
| Tiny/subnormal | `Double.MIN_VALUE` | Underflow/precision |
| Huge finite | `Double.MAX_VALUE` | Overflow during calculation |
| `NaN` | `Double.NaN` | Validation/policy |
| Pos/neg infinity | `Double.POSITIVE_INFINITY` | Validation/policy |

If business logic requires a **finite** measurement, test:

```java
static boolean validReading(double value) {
    return Double.isFinite(value);
}

assertFalse(validReading(Double.NaN));
assertFalse(validReading(Double.POSITIVE_INFINITY));
assertFalse(validReading(Double.NEGATIVE_INFINITY));
assertTrue(validReading(0.0));
assertTrue(validReading(-0.0));
```

### 24.1. Avoid `==` for General Floating-Point Computation Results

```java
double actual = 0.1 + 0.2;
double expected = 0.3;

assertEquals(expected, actual, 1e-12);
```

A tolerance of `1e-12` only makes sense if meaningful for the value range and operation. Large numbers may need relative or unit-based tolerances; for money, prefer `BigDecimal` or integer minor units instead of relying on `double`.

### 24.2. `NaN` Needs Its Own Oracle

`Double.NaN == Double.NaN` evaluates to `false` under Java's `==`. If code has a policy of returning `NaN`, tests must use checks like `Double.isNaN(actual)` rather than standard numeric comparison.

### 24.3. The Sign of Zero Can Matter at Bit Level

`-0.0` and `0.0` are equal under arithmetic `==`, yet operations like `1.0 / x` yield `-Infinity` and `+Infinity` respectively. Only test signed-zero distinction if the contract actually cares; do not bloat tests needlessly.

## 25. Fold Addition and Overflow: Test the Valid Domain of Laws

Consider:

```java
static long sumAmounts(List<Long> amounts) {
    return amounts.stream()
        .mapToLong(Long::longValue)
        .sum();
}
```

Primitive `long` summation can **overflow** silently without throwing. If the business goal is an exact monetary total, testing only `[1,2,3]` is not enough.

```java
List<Long> large = List.of(
    Long.MAX_VALUE,
    1L
);

// sumAmounts(large) does not return the true mathematical sum.
```

Two design directions require different tests:

- **Legacy contract allows wraparound** per Java arithmetic: test preservation of legacy behavior on a pure refactor.
- **New contract forbids overflow**: use `Math.addExact` or a larger type and test that out-of-domain inputs report an error.

Never silently switch from the first direction to the second inside a commit billed as "refactor only." They are **two different specifications**.

### 25.1. Domain-Restricted Associativity

In mathematical integers:

```text
(a+b)+c = a+(b+c)
```

Yet with `Math.addExact`, one grouping can overflow at an intermediate step while another does not when large positive and negative values cancel out. Hence property tests for parallel reduction must specify **safe numeric ranges** or use `BigInteger` as an independent oracle.

### 25.2. Comparing Totals with Intermediate Results

If only the final total matters and all values are non-negative, you can pick datasets where `sum <= Long.MAX_VALUE` to avoid overflow in every partial sum. With mixed positive/negative values, be more careful.

## 26. Emptiness After Filtering, Grouping, and Transformation

A **non-empty** list can become an empty `Stream` **after `filter`**:

```java
List<Integer> values = List.of(1, 3, 5);

var even = values.stream()
    .filter(n -> n % 2 == 0)
    .toList();

// even.isEmpty() == true.
```

Thus tests must examine not only **source** size, but also size after transformations.

### 26.1. Empty Due to Filtering vs. Data Errors

If input contains `null` records and the function uses `filter(Objects::nonNull)`, an empty result could mean "every record was dropped." If the contract demands **rejecting bad data**, filtering silently discards information and tests must catch it.

### 26.2. Grouping After Filtering Can Omit Keys

```java
record Sale(String category, boolean paid, long amount) {}

List<Sale> sales = List.of(
    new Sale("book", false, 100L),
    new Sale("pen", true, 50L)
);

var paid = sales.stream()
    .filter(Sale::paid)
    .collect(java.util.stream.Collectors.groupingBy(
        Sale::category,
        java.util.stream.Collectors.counting()
    ));

// "book" does not appear in the Map.
```

If you want to keep the `book` group with count `0`, `Collectors.filtering` downstream of `groupingBy` may be the right choice:

```java
var paidPerCategory = sales.stream()
    .collect(java.util.stream.Collectors.groupingBy(
        Sale::category,
        java.util.stream.Collectors.filtering(
            Sale::paid,
            java.util.stream.Collectors.counting()
        )
    ));

// "book" -> 0; "pen" -> 1.
```

That is a **contract difference**. Tests should distinguish "key absent" from "key present with value 0."

## 27. Time Has Boundaries Too: Before, At, and After Deadline

For deadline-based logic, the condition is often:

```java
static boolean expiredAt(
    java.time.Instant deadline,
    java.time.Instant now
) {
    return !now.isBefore(deadline);
}
```

This definition treats **exactly at the deadline as already expired**.

Choose test values:

```java
import java.time.Instant;

Instant deadline =
    Instant.parse("2026-01-01T00:00:00Z");

assertFalse(
    expiredAt(deadline, deadline.minusNanos(1))
);

assertTrue(
    expiredAt(deadline, deadline)
);

assertTrue(
    expiredAt(deadline, deadline.plusNanos(1))
);
```

If `deadline.isBefore(now)` were used instead, the **exact deadline** case would behave differently—a classic boundary bug.

### 27.1. Do Not Let Tests Depend on Real `Instant.now()`

Reading the system clock in tests makes results depend on execution timing. Pass an explicit `Instant` or inject `Clock.fixed` into adapters.

### 27.2. Time Zones and Daylight Saving Time

If business logic depends on local dates/times, day-rollover boundaries, DST gaps/overlaps, or user time zones create new equivalence classes. `Instant` represents a UTC point in time, while `LocalDateTime` carries no time zone. Never use UTC timestamp comparisons to infer "expires at 17:00 local time" without specifying a `ZoneId`.

## 28. Ordering, Duplicates, and Equality Are Partitioning Dimensions

For collections, element count is not the only dimension. The same values can appear in different orders or with repetitions:

```text
[]               empty
[A]              single element
[A, A]           two duplicate elements
[A, B]           two distinct elements
[B, A]           same value set, different order
[A, null]        contains null element
```

For picking the first matching item, order is part of the contract. For counting distinct elements, duplicates are part of the contract. For summation, duplicates are summed **multiple times** unless the specification says to deduplicate.

### 28.1. `Map` Does Not Guarantee Order by Default

`HashMap` and the default `groupingBy` make no business-meaningful iteration-order promises. Tests must not assert entry order unless the API requires it. If sorted reports are needed, use `TreeMap` or explicit sorting at the boundary and test that rule.

### 28.2. Content Equality vs. Identity

Java records normally implement component-wise `equals`. Tests should use `assertEquals` for value comparisons rather than `assertSame`, unless **preserving the exact instance** is truly a requirement of legacy OOP code.

## 29. Testing Pure Functions: Right Output and Unmutated Input

For a list transformation:

```java
static List<Integer> doubled(
    List<Integer> input
) {
    return input.stream()
        .map(n -> n * 2)
        .toList();
}
```

A more thorough test:

```java
import java.util.ArrayList;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

@Test
void doublesWithoutModifyingInput() {
    List<Integer> input = new ArrayList<>(
        List.of(1, 2, 3)
    );

    List<Integer> before = List.copyOf(input);

    List<Integer> output = doubled(input);

    assertEquals(List.of(2, 4, 6), output);
    assertEquals(before, input);
}
```

This function uses `int` multiplication, which can overflow; if the contract demands exact integer math, add tests for `Integer.MAX_VALUE` and the overflow policy. If the contract restricts numbers to small ranges, state the domain explicitly instead of generalizing arbitrarily.

### 29.1. Do Not Claim "Pure" Merely Because There Are No Setters

A function might read globals, call the clock, log, mutate mutable elements inside a list, or invoke an effectful callback. Non-mutation tests catch **one class of mistakes**, but reviewing dependencies and aliasing possibilities is still needed to verify effect boundaries.

## 30. Property-Based Testing: Generating Domain Data and Shrinking Counterexamples

Manual examples are great for locking down critical boundaries, yet cannot cover countless combinations. **Property-based testing** draws many inputs from a defined domain and verifies **invariant properties**.

For `Pricing.quote`, we can test:

```text
For all quantity > 0,
unitPriceVnd >= 0,
discountPercent ∈ [0,100],
and subtotal fitting in long:

    subtotalVnd >= 0
    discountVnd >= 0
    discountVnd <= subtotalVnd
    totalVnd = subtotalVnd - discountVnd
    0 <= totalVnd <= subtotalVnd
```

Note that the relation must restrict inputs so the function **does not overflow**. If a generator also creates invalid inputs, separate them into a "properly rejected" property rather than expecting a `Quote` every time.

### 30.1. Good Generators Do Not Sample Uniformly at Random Alone

Over huge value ranges, boundary numbers like `0`, `1`, `100`, `101`, `Long.MAX_VALUE` have tiny odds of being picked uniformly at random.

Generators should prioritize:

- Boundary values and their neighbors.
- Empty, single-element, and multi-element data.
- `null` according to source policy.
- Duplicates, reversed order, sorted and unsorted inputs.
- Combinations that overflow multiplication or addition.
- Very long strings, Unicode, whitespace.
- Representative normal cases.

### 30.2. Shrinking

A good property-based framework attempts to **shrink counterexamples**: if a 1,000-element `List` fails, it searches for a shorter `List` or smaller numbers that still fail. The goal is not generating thousands of anonymous tests, but **finding a minimal case that clearly demonstrates the bug**.

This document does not depend on a specific property-based library. Libraries such as jqwik or QuickTheories have their own APIs and version changes; verify your project's actual dependencies when applying them.

### 30.3. Save Seeds for Reproducibility

For randomly generated data, failure reports should record **the seed and shrunk counterexample** for replay. If a bug only manifests under a specific parallel schedule, data seeds **cannot automatically replay thread scheduling**; appropriate concurrency testing tools are needed instead.

## 31. Metamorphic Testing: Testing Relationships Across Multiple Calls

When exact results are hard to know for every input, we can verify **valid relationships** across input transformations.

For `doubled` in the non-overflow domain:

```text
doubled(xs ++ ys)
    =
doubled(xs) ++ doubled(ys)
```

With `xs = [1,2]` and `ys = [3]`:

```java
List<Integer> left = doubled(
    List.of(1, 2, 3)
);

List<Integer> right = new ArrayList<>(
    doubled(List.of(1, 2))
);
right.addAll(doubled(List.of(3)));

assertEquals(left, right);
```

This law tests that `doubled` preserves order and distributes over `List` concatenation. It does not hold for every list function: `sorted`, `distinct`, or "append a summary element" follow different laws.

### 31.1. Properties Must Have Preconditions

With a function using `Math.addExact`, regrouping might throw overflow in one summation order and not another. With floating-point numbers, regrouping can change rounding error. Never label a property an "FP law" without documenting its domain and expected equivalence relation.

## 32. Pairwise Testing and High-Risk Interactions

Suppose an API has these dimensions:

| Dimension | Classes |
| --- | --- |
| List | Empty / one / many |
| Customer | VIP / regular |
| Price | Zero / positive / near-overflow |
| SKU data | Valid / missing |
| Mode | Sequential / parallel |

Full combinations: `3 × 2 × 3 × 2 × 2 = 72`. Pairwise testing selects a smaller case set guaranteeing **every pair of values across any two dimensions** appears at least once.

Yet if a bug only triggers when **empty list + VIP + zero price** occur together, a pairwise suite might omit that exact three-way combination. Therefore:

- Use pairwise as a **complement** to curb combinatorial explosion.
- Write explicit regression cases for known risky interactions.
- Do not delete critical boundary/empty tests just because a pairwise tool is in use.

## 33. Testing Branches of a Dependent Chain

Consider the pipeline:

```text
findCustomer(id) : Optional<Customer>
       │ flatMap
       ▼
findAddress(customer) : Optional<Address>
       │ map
       ▼
city : Optional<String>
```

Cases to test:

| Find Customer | Find Address | Result | Next Callback Called? |
| --- | --- | --- | --- |
| Missing | Cannot run | `None` | No |
| Found | Missing | `None` | Yes, `findAddress` called |
| Found | Found | `Some(city)` | Yes |
| Found | Found, empty `city` | `Some("")` or error, per contract | Yes |
| Repository error | Error | Exception/`Result.Err`, not `None` | Per adapter |

Testing only "customer and address both found" fails to test **short-circuiting** or distinguish the two causes of absence. When causes must be preserved, `Result` with typed errors fits better than plain `Optional`.

### 33.1. Do Not Test Unreachable Values Everywhere

If `Customer`'s constructor forbids a `null` ID and the repository guarantees valid `Customer` objects, you do not have to fabricate `Customer(null, ...)` in every core test. Still, raw-input ingestion boundaries **must** test `null` and malformed inputs. Test invariants where they are established.

## 34. Testing Side Effects: Empty Inputs May Skip Dependencies

A service following Functional Core / Imperative Shell typically:

1. Receives a request.
2. Validates/computes purely.
3. Persists via repository if valid.
4. Emits an event.

Testing missing/empty cases must verify whether dependencies **are or are not invoked**, if that is part of the contract.

```java
interface Store {
    void save(String id);
}

static void saveWhenPresent(
    Optional<String> id,
    Store store
) {
    id.ifPresent(store::save);
}
```

Test using a fake:

```java
List<String> calls = new ArrayList<>();
Store store = calls::add;

saveWhenPresent(Optional.empty(), store);
assertEquals(List.of(), calls);

saveWhenPresent(Optional.of("O-1"), store);
assertEquals(List.of("O-1"), calls);
```

Here I/O is replaced by a fake to check **invocation conditions**; it does not make `saveWhenPresent` a pure function.

### 34.1. Do Not Rely on Short-Circuiting as a Transaction

With `Stream.anyMatch`, `Optional.flatMap`, or fail-fast `traverse`, if an earlier callback already wrote to a DB, stopping early later does not automatically roll it back. Tests must operate at the orchestration/transaction layer and inspect real state, not just return values.

## 35. Parallel Testing: Invariants Instead of Execution Schedules

When switching a pipeline from `stream()` to `parallelStream()`, work splitting can change. Tests you should not write:

```java
// Bad if the API does not promise a specific element:
// assertEquals(7, values.parallelStream().findAny().get());
```

Tests you should write:

- `findFirst` on an ordered `Stream` still returns the first element by encounter order.
- `findAny`, if present, returns a value **belonging to the set of matching elements**.
- `Collectors.groupingBy` with valid aggregation returns contract-compliant totals; do not demand ordered maps when none are guaranteed.
- Custom `Collector` combines accumulators accurately without leaking shared state.
- If business logic requires side-effect ordering, **do not use an unordered parallel pipeline** instead of a sequential loop.

### 35.1. False Confidence from a Single Run

A test running 100 times without catching a race **does not prove thread safety**. When concurrency risk matters, apply stress testing, instrumentation, or proper synchronization/ownership analysis. Pure-data tests remain valuable, yet are insufficient to prove correctness of concurrent systems.

## 36. Testing Recursion and Nested Data Structures

A recursive function on trees or nested lists can fail on **depth**, not just element count.

Useful partitions:

1. Empty tree / absent root per policy.
2. Single-node tree.
3. Two-node tree (left child only or right child only).
4. Small balanced tree.
5. Deeply skewed tree.
6. Cyclic structure if the API allows circular references.
7. Node containing invalid/null payload.

### 36.1. Immutable Tree Model Example

```java
sealed interface IntTree
    permits IntTree.Empty, IntTree.Node {

    record Empty() implements IntTree {}

    record Node(
        int value,
        IntTree left,
        IntTree right
    ) implements IntTree {
        public Node {
            java.util.Objects.requireNonNull(left);
            java.util.Objects.requireNonNull(right);
        }
    }
}
```

A tree traversal algorithm might use `Empty` as its base case; tests should include at least one **Empty-only** case, one leaf `Node`, and one skewed tree to catch base-case and stack-depth issues.

### 36.2. Do Not Use Extreme Depth in Every Unit Test

Java does not guarantee tail-call optimization. Deep recursion can throw `StackOverflowError` even when the mathematical logic is right. Large-depth tests should serve a specific purpose (verifying allowed limits or proving an iterative/trampoline design is needed), rather than making all unit tests heavy and flaky.

## 37. Lazy Evaluation: "Empty After Filter" Does Not Mean Every Callback Ran

Streams are lazy for intermediate operations:

```java
var filtered = List.of(1, 2, 3).stream()
    .filter(n -> n > 10);

// No terminal operation yet.
// When findFirst() runs:
var first = filtered.findFirst();

// Optional.empty().
```

This differs from building a full result `List` before calling `findFirst`. Some operations like `sorted` require consuming more data; short-circuiting ones like `findFirst`, `anyMatch`, or `limit` can stop early. Therefore:

- Focus tests on **data results**.
- Test callback invocation counts only when a specific implementation/contract guarantees it and it is truly the goal.
- Never put business I/O inside `peek` assuming every element will be processed.
- Infinite sources paired with operations like `sorted` may fail to terminate even when the terminal operation is `findFirst`.

### 37.1. Empty Inputs Also Need Testing with Expensive Functions

If a pipeline wraps a costly external call and the contract requires **not calling it when data is absent**, a fake/counter can verify the empty branch **triggers no callbacks**. This is part of an effect contract, unlike testing internal `parallelStream` scheduling.

## 38. Structuring Maintainable Test Suites

A helpful test suite makes clear to readers:

- **What condition** is being checked?
- **Why** does this case belong to this partition?
- **Which rule** defines the expectation?
- **Where** are the boundaries?
- **What semantics** do empty cases carry?
- When a test fails, does it point to a **logic bug**, a **contract change**, or an **infrastructure error**?

Test names should express semantics:

```text
parseQuantity_rejectsNull
parseQuantity_rejectsLeadingZero
parseQuantity_acceptsMaxInt
parseQuantity_rejectsAboveMaxInt

quote_acceptsOneUnitAtZeroPrice
quote_rejectsQuantityZero
quote_acceptsLargestSafeProduct
quote_rejectsOverflowProduct
quote_appliesFloorDiscountAtBoundary

sequence_emptyInputIsPresentEmptyList
allApproved_emptyGroupIsNotApproved
findFirstEven_returnsEmptyWhenNoMatch
```

You do not need a test for every single character if cases add no new partition or boundary. Nor should you lump everything into one giant test where failure obscures which class broke.

## 39. Minimal Pre-Completion Checklist for Any New Function

| Category | Review Question |
| --- | --- |
| Contract | Are valid/invalid domains and expected errors documented? |
| Partitions | Are normal, malformed syntax, and out-of-domain classes covered? |
| Boundaries | Are below/at/above points covered for every major threshold? |
| Empty | Are `null`, empty string, empty `List`, and empty `Optional` tested where relevant? |
| Collections | Are 1 element, many, duplicates, reversed order, and nullable elements covered if allowed? |
| Arithmetic | Are zero, negative, min/max, overflow/underflow, and rounding tested? |
| FP | Are `Some`/`None`, `Ok`/`Err`, base cases, identities, and short-circuiting covered? |
| Purity | Are tests verifying inputs stay unmutated and dependencies aren't called out of contract? |
| Errors | Are error types/codes and error timing checked where significant? |
| Parallelism | Are ordering, combiners, and shared mutable state checked if used? |
| Oracle | Is it independent of the implementation and scoped to the right domain? |
| Regression | Do real bugs have small, stable, clear reproduction tests? |

A checklist is not a quota for "writing hundreds of tests." It helps a team **avoid overlooking high-risk data classes** when implementing seemingly simple functions.

## 40. Practice Exercises

### Exercise 1 — Quantity Domain Partitioning

Specification: accepts quantity from 1 to 100; returns `SMALL` for 1..10, `MEDIUM` for 11..50, `LARGE` for 51..100. Build a partition table, list boundaries, and write at least ten test cases with expectations.

### Exercise 2 — Positive Integer Strings

From `parseQuantity` in this lesson, create tests for `null`, `""`, `" "`, `"0"`, `"01"`, `"+1"`, `"1"`, `"2147483647"`, and `"2147483648"`. Distinguish syntax errors from out-of-range errors.

### Exercise 3 — Null vs. Empty

For `Optional<String>`, write tests proving `Optional.empty()` differs from `Optional.of("")` and both differ from `Optional.of(" ")`. Then design a rule for "has non-blank username."

### Exercise 4 — Three Match Operations

Write tests for `anyMatch`, `allMatch`, and `noneMatch` on `List.of()`, `List.of(1)`, `List.of(-1)`, and `List.of(1,-1)`. Explain vacuous truth.

### Exercise 5 — Total Amount Boundaries

With `Pricing.quote(2, price, 0)`, find the largest non-overflowing price and the smallest overflowing price; write both tests and explain how the oracle was determined.

### Exercise 6 — Discount Rounding

For subtotals `9,10,11,99,100,101` and 10% off, compute the floor expected table. Write a `@ParameterizedTest` that catches accidentally switching the formula to round-to-nearest.

### Exercise 7 — Preserving Search Order

Write tests for `filter(...).findFirst()` on lists with a matching item at the start, middle, end, and none. Add `[4,2]` to prove "first" is not "smallest."

### Exercise 8 — Sequence

Implement `sequence(List<Optional<T>>)` and test four cases: empty list, single `Some`, multiple `Some`, and one containing `None`. Why is an empty input `Some(empty List)`?

### Exercise 9 — Empty Mean

Evaluate `Collectors.averagingInt` on an empty list and on `[-1,1]`. Both yield `0.0`, yet how do their semantics differ? Design a report type with count and `OptionalDouble` to tell them apart.

### Exercise 10 — Records and Aliasing

Create a record holding a `List<String>`. Write a test proving mutating the source list affects the record. Then fix the record with `List.copyOf` and retest. Explain the limits of shallow copying.

### Exercise 11 — Validation and Independent Errors

Three fields exist: SKU, quantity, postal code. Partition each field and write a table of multi-error cases. Compare fail-fast vs. accumulate-all; choose the policy suited to a UI form.

### Exercise 12 — Finding Empty Groups

Compare `stream.filter(...).collect(groupingBy(...))` with `groupingBy(..., filtering(...))` when every element in one group fails the predicate. Test the difference between "missing key" and "key present with count=0."

### Exercise 13 — Double and NaN

Write tests for a function accepting only `Double.isFinite`. Cover `-0.0`, `+0.0`, negative/positive finite numbers, `NaN`, and both infinities. When is tolerance-based comparison needed?

### Exercise 14 — Deadlines

Define "expired when `now >= deadline`." Write three tests with `deadline.minusNanos(1)`, `deadline`, and `deadline.plusNanos(1)`. Why does using real `Instant.now()` inside tests reduce stability?

### Exercise 15 — Property-Based

Propose a generator for `Pricing.quote` mixing normal and boundary inputs. Write at least five properties with preconditions. An overflow case must assert an exception rather than a valid `Quote` property.

### Exercise 16 — Recursion

Write an Empty/Node tree type and a node-counting function. Choose tests for Empty, one Node, skewed tree, and balanced tree. Explain Java stack depth risks and why tail-call optimization cannot be assumed.

### Exercise 17 — Pure Core and Fake Side Effects

A service saves only when given a present `Optional<Order>`. Use a fake `Store` recording calls to test both `None`/`Some` and call counts. Why does this test not turn the service into a pure function?

### Exercise 18 — Preserving Behavior in Refactoring

An old loop returned a mutable `ArrayList`; a new version uses `Stream.toList()`. Write both content and mutability tests. Explain why content tests can pass while the refactor still breaks the contract.

### Exercise 19 — Multidimensional Partition Table

Design a test suite for a request having valid/invalid SKU, in-range/out-of-range quantity, VIP true/false, and empty/non-empty list. Identify interactions that need separate testing beyond pairwise.

### Exercise 20 — Test Plan Report

Create a brief document with four columns: **Partition**, **Representative Value**, **Oracle**, **Risk Covered** for a function under development. Tag cases as happy path, boundary, negative, empty, and regression.

## 41. Self-Assessment Questions

1. What is equivalence partitioning, and how does it differ from picking random values?
2. Can a single valid input class need further subdivision according to business rules?
3. Why do boundary tests readily catch `<`/`<=` bugs?
4. For `[1,100]`, what are the six typical boundary values?
5. Is Java's `int` parameter range identical to the allowed business domain?
6. Is `null` always equivalent to an empty list?
7. How do `List.of()` and `List.of("")` differ?
8. Are `Optional.empty()` and `Optional.of("")` the same?
9. Does this lesson's `parseQuantity` trim automatically, and why or why not?
10. Why should `"2147483648"` be tested separately from `"abc"`?
11. Can `@ValueSource` supply `null`?
12. What roles do `@NullSource` and `@NullAndEmptySource` serve?
13. How can a test oracle accidentally copy a production bug?
14. Why can `quantity` and `unitPrice` each be valid yet still cause overflow?
15. When should `Math.multiplyExact` be chosen, and when does adding it represent a contract change?
16. Which direction does integer division round discounts for non-negative inputs?
17. What risk does `BigInteger` avoid when computing the intermediate discount?
18. What bug can `reduce` with the wrong identity introduce?
19. What do `anyMatch`, `allMatch`, and `noneMatch` return on an empty `Stream`?
20. Why might `allMatch` require `!list.isEmpty()` to meet business rules?
21. What does `Collectors.averagingInt` return on an empty source?
22. Why should `IntSummaryStatistics.getMin()` on an empty source never be displayed?
23. How do `groupingBy` and `partitioningBy` differ on empty sources?
24. What should `sequence(List.of())` return by general law?
25. What information can `flatMap(Optional::stream)` drop when discarding `None`?
26. What bugs do 1-element, 2-element, duplicate, and reversed-order lists help uncover?
27. How does `findFirst` differ from `findAny` in ordering guarantees?
28. Why do records not automatically guarantee deep immutability?
29. Why should property-based generators prioritize boundary data?
30. How does shrinking help when a long counterexample is found?
31. Does pairwise testing cover every three-way interaction?
32. When testing Monad laws, why must both `Some`/`None` or `Ok`/`Err` be included?
33. How do `Optional.map` and `Optional.flatMap` differ on null callbacks?
34. Why should callback counts on a parallel stream not be tested as a general contract?
35. Can `Double.NaN` be compared using `==` like ordinary numbers?
36. When should floating-point tolerance match measurement units instead of an arbitrary constant?
37. Why should time boundaries be tested using `Clock.fixed` or explicit `Instant`s?
38. Does Java guarantee tail-call optimization for recursion?
39. Does a passing test suite prove no race conditions exist?
40. During a refactor, what behaviors besides return values may need preservation?

## 42. Conclusion: Design Tests from the Data Domain, Not Code Structure

**Input domain partitioning** helps select genuinely distinct behavioral classes instead of redundant lookalike inputs. **Boundary values** uncover conditional, off-by-one, overflow, and rounding defects right where contracts change state. **Empty cases** protect rules easily overlooked when adopting folds, Streams, `Optional`, `Result`, `map`, and `flatMap`.

A sustainable testing strategy combines:

```text
Clear contract
      │
      ▼
Equivalence partitions
      │
      ▼
Boundary cases
      │
      ▼
Empty / null / missing / error
      │
      ▼
Example tests + Parameterized tests
      │
      ▼
Property / Metamorphic tests
      │
      ▼
Regression cases + Review
```

In Functional Programming, algebraic reasoning is a major strength, yet **every law has a domain of applicability**. Testing a fold is not merely testing a three-element list; one must inspect empty lists, identities, order, overflow, and potential side effects. Testing `Optional` is not just `Some`; it must include `None`, `Some` holding an empty value, and null policies. Testing `Result` is not just `Ok`; it must verify `Err` and short-circuiting conditions.

**The most important principle:** Do not ask "have I written enough tests?" Ask **"have I chosen the right data classes, state transitions, and absent-data cases to verify the contract?"** Done well, pure functional code becomes far more trustworthy, and integrating it into object-oriented applications becomes much safer.
