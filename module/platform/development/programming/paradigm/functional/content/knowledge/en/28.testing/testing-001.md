# Testing Pure Functions with Meaningful Inputs and Outputs

## Learning Objectives

A key benefit of **Functional Programming** is that *pure functions* can often be tested using a very compact model: **pass in deterministic values and verify whether the result matches the business meaning**. When a function does not read a database, clock, or mutable configuration and does not write to external state, testing requires little mock setup and does not have to guess execution timing.

However, **being easy to test does not automatically mean the tests are good**. A test that merely passes `2`, sees the function return `4`, and concludes "fully tested" can miss empty data, boundaries, overflow, invalid inputs, or an important business rule. The value of a test lies in **choosing inputs intentionally, determining expected outputs independently of the implementation, and being able to explain the meaning of every case**.

This lesson focuses on testing pure computations and data transformations in Java, while connecting to the module's patterns: **pure functions, immutable data, higher-order functions, composition, Optional/Result, Functor/Monad, and algebraic laws**.

After this lesson, you will be able to:

- Describe a pure function as a contract `f : A → B` and identify **inputs, outputs, preconditions, and postconditions**.
- Partition the input space into **equivalence classes**, boundary points, and special cases.
- Write example-based tests whose expected results **are derived from business rules**, rather than copying the computation under test.
- Verify **return values, data type structures, contract exceptions, and non-mutation of inputs**.
- Use JUnit Jupiter 5 with `@Test`, `@ParameterizedTest`, and `@CsvSource`/`@MethodSource`.
- Understand property-based testing, algebraic laws, metamorphic testing, and the limits of random test-generation loops.
- Distinguish testing the **functional core** from integration tests for databases, clocks, transactions, and I/O.
- Design a test suite that is deterministic, readable, sensitive to bugs, and independent of execution time, run order, or shared state.

> **Version:** The standalone program uses **Java 17+** and can run with the JDK without external testing libraries. The JUnit examples use **JUnit Jupiter 5** and require the `org.junit.jupiter` and `org.junit.jupiter.params` dependencies in the project's build system; these are separate test examples, not code to be pasted into the standalone Java file. If not using Java 17, you can replace `record` with an immutable data class and still apply all testing principles.

## 1. Why Are Pure Functions Often Easy to Test?

A pure function has two main characteristics:

1. **Given the same deterministic inputs, it produces the same observable result** according to its contract.
2. **It causes no externally observable side effects**, such as mutating shared variables, sending HTTP requests, writing to a database, or modifying caller-owned objects.

Example:

```java
static long totalCents(long unitPriceCents, int quantity) {
    return Math.multiplyExact(unitPriceCents, quantity);
}
```

Once both parameters are known, the result requires no clock, network, or repository:

```java
totalCents(12_000L, 2); // 24_000
totalCents(12_000L, 0); // 0
```

This function can throw `ArithmeticException` on multiplication overflow. An exception occurring under a deterministic input condition is not like a random failure caused by an external service disconnecting; when testing, we need to **explicitly state the valid domain or error policy**.

### 1.1. The Testing Model

```text
Intentional input
       ↓
  Pure function
       ↓
 Actual output
       │
       ├── Compare with expected result
       └── Check other contract clauses if needed
             (input unchanged, error type, invariant)
```

There is no requirement to stand up a `Database`, `Clock`, or `MessageQueue` to test the multiplication above.

### 1.2. Contrast with a Computation That Has Hidden Dependencies

```java
static long subtotalWithLiveTax(long subtotal) {
    int rate = GlobalConfig.currentTaxPercent();
    return subtotal + subtotal * rate / 100;
}
```

The result depends on configuration that can change between calls. To be stable, a test must control `GlobalConfig` and avoid interference from other tests.

One way to extract the core:

```java
static long totalWithTax(long subtotal, int taxPercent) {
    if (subtotal < 0 || taxPercent < 0 || taxPercent > 100) {
        throw new IllegalArgumentException("Invalid arguments");
    }

    long tax = Math.multiplyExact(subtotal, taxPercent) / 100L;
    return Math.addExact(subtotal, tax);
}
```

Reading `GlobalConfig.currentTaxPercent()` can be performed in an outer layer, then `taxPercent` is passed into the function. That gives the test clear control over **which input produces which output**.

### 1.3. Fewer Mocks Does Not Mean Dropping All Integration Tests

If an application service fetches tax rates from an external API and then calls `totalWithTax`, testing the pure function **cannot** prove that the API is called correctly, network errors are handled, or configuration updates are rolled out safely. Separate tests are still needed at effect boundaries.

## 2. What Makes Inputs and Outputs "Meaningful"?

A meaningful test case answers three questions:

- **Why was this specific input chosen?** It represents a rule, a boundary, a data class, or an important failure mode.
- **Why must the output be this value?** The expectation is derived from the **business contract**, not from the code being verified.
- **If the code is wrong, which test will fail?** Tests must be sensitive enough to catch a specific bug or class of bugs.

Shipping fee example:

> Empty orders incur no fee. Orders with a post-discount value from 1 to 49,999 cents incur a 4,000-cent fee. Orders of 50,000 cents or more ship for free. Negative values are invalid.

A table of clearly meaningful examples:

| Input (cents) | Fee Result (cents) | Reason Chosen |
| ---: | ---: | --- |
| `0` | `0` | Empty order |
| `1` | `4_000` | Smallest positive value |
| `49_999` | `4_000` | Just below threshold |
| `50_000` | `0` | Exactly at threshold |
| `50_001` | `0` | Just above threshold |
| `-1` | `IllegalArgumentException` | Out-of-domain input |

These cases are far more effective than randomly picking five numbers `10_000`, `20_000`, `30_000`, `35_000`, `40_000`: all five only test **the same region** that charges 4,000, while missing the free-shipping threshold.

### 2.1. The Happy Path Is Necessary but Insufficient

```java
assertEquals(4_000L, shippingFee(12_000L));
```

This case tells us a small order has the right fee. It **does not verify** zero fee for an empty order, the `>=` comparison at 50,000, or rejection of negative values.

### 2.2. "Meaningful" Does Not Mean "The Larger the Data, the Better"

An input like `9_999_999_999L` is not automatically better than `50_000L`. If the contract has a **50,000 threshold**, the exact threshold value is the strongest case to catch changing `>=` into `>`.

Conversely, extremely large data is meaningful when testing **overflow, domain limits, precision, or performance**.

### 2.3. Tests Must Distinguish Correct Products from Incorrect Ones

If two implementations produce the same results for the entire test suite, yet one uses `subtotal > 50_000` and the other uses `subtotal >= 50_000`, the test suite is missing the `50_000` case. Tests should be designed to distinguish between such behavioral hypotheses.

## 3. Start from the Contract, Not from the Implementation

Before writing the computation, write down the rules:

```text
shippingFee : long → long

Precondition:
  subtotalCents >= 0

Postcondition:
  subtotal = 0            → fee = 0
  0 < subtotal < 50_000  → fee = 4_000
  subtotal >= 50_000      → fee = 0

Exceptions:
  subtotal < 0            → IllegalArgumentException
```

From this contract, one implementation is:

```java
static long shippingFee(long subtotalCents) {
    if (subtotalCents < 0) {
        throw new IllegalArgumentException("Negative subtotal");
    }

    if (subtotalCents == 0 || subtotalCents >= 50_000L) {
        return 0L;
    }

    return 4_000L;
}
```

Thinking backward—writing the function first and having the test compute `expected = shippingFee(input)`—turns the test into a **mirror of the implementation**, losing independence.

### 3.1. What Is a Test Oracle?

A *test oracle* is the source used to decide **the right result**. In unit tests of pure functions, an oracle can be:

- An agreed-upon business rule table.
- An independently hand-calculated arithmetic example.
- A standards document or protocol specification.
- A simple reference implementation that is **logically independent** of optimized code.
- A mathematical property that every result must satisfy.

If `expected` is computed by the very function under test, the test can pass even for a buggy implementation.

### 3.2. Pay Attention to Units and Domain Terminology

`shippingFee(50_000)` only makes sense if everyone knows the input is in **cents/smallest currency unit**, not VND, USD, or percentages.

Names like `subtotalCents` and a postcondition returning `long` reduce unit-confusion risks. When multiple currencies exist, a value object like `Money(amount, currency)` is needed to avoid accidentally adding two different currencies.

### 3.3. Ambiguous Requirements Must Be Clarified Before Fixing Expectations

"10% discount" can leave open questions:

- Round to nearest, up, or down?
- Applied before or after shipping fees?
- Applied to empty orders?
- Is there a maximum discount cap?

If the specification does not state this, a test cannot turn a programmer's assumption into truth. In this lesson's examples, we explicitly choose **discounts in integer cents rounded down via integer division**, with shipping computed on **the post-discount amount**.

## 4. Equivalence Partitioning: Fewer Inputs Covering More Behavior

*Equivalence partitioning* divides the input space into groups where the system is expected to handle every value in a group by the **same rule**.

For `shippingFee`:

```text
Set A: subtotal < 0         → invalid
Set B: subtotal == 0        → free due to empty order
Set C: 0 < subtotal < 50000 → 4000 fee
Set D: subtotal >= 50000    → free due to reaching threshold
```

If we only pick inputs from Set C, we have not demonstrated that branches A, B, and D work properly. We can start with one representative per class, then add **boundaries** and special cases.

### 4.1. Representative Cases per Data Class

```java
shippingFee(-10L);    // Out of domain.
shippingFee(0L);      // Empty order.
shippingFee(20_000L); // Inside fee-charging region.
shippingFee(80_000L); // Above free-shipping threshold.
```

### 4.2. Combining Equivalence Classes with Boundary Value Analysis

If a rule has a threshold at `50_000`, pick the threshold itself and its two adjacent values:

```text
49_999   50_000   50_001
  ↑        ↑        ↑
below     at      above
```

This helps uncover common **off-by-one** bugs.

### 4.3. Multidimensional Spaces

A function `quote(cart, discountPolicy)` has multiple input dimensions:

| Dimension | Classes Worth Considering |
| --- | --- |
| Cart | Empty / single line / multiple lines |
| Line price | 0 / positive / very large |
| Quantity | 0 or negative (invalid) / 1 / many / very large |
| Discount | 0% / 1–99% / 100% / out of domain |
| Post-discount total | 0 / below threshold / at threshold / above threshold |
| Reference objects | null / non-null |
| Collections | Immutable / mutable passed in |

It is not always necessary to test **the entire Cartesian product** of all dimensions. Prioritize pairs of conditions likely to interact—such as **a discount causing the post-discount value to fall below the free-shipping threshold**.

## 5. A Consistent Business Model Throughout This Lesson

To focus on **meaningful inputs and outputs**, we use a small quoting specification:

1. Each `LineItem` has a SKU, a non-negative unit price, and a positive quantity.
2. `Cart` holds a list of line items; the cart may be empty.
3. `DiscountPolicy` has an integer percentage in the range 0–100.
4. `subtotal` is the sum of `unitPriceCents * quantity` across lines.
5. `discount` is `floor(subtotal * percent / 100)` for non-negative numbers.
6. `net = subtotal - discount`.
7. Shipping fee is calculated **on `net`**: `net=0 → 0`, `0<net<50_000 → 4_000`, `net>=50_000 → 0`.
8. `payable = net + shipping`.
9. Addition/multiplication must check for overflow at points that can overflow.

Concrete example:

```text
Book: 2 × 12,000 = 24,000 cents
Pen:  1 ×  6,000 =  6,000 cents

subtotal = 30,000
discount 10% = 3,000
net = 27,000
shipping = 4,000
payable = 31,000
```

We will use **31,000 cents** as the expected value of a core logic-integration test case. The result is computed **from the rules described beforehand**, not by running the code and copying its output.

### 5.1. Why Specify "Post-Discount" Explicitly?

If you test shipping with `subtotal=50_000` under a 10% discount policy, `net=45_000`. Under the chosen contract, **fee = 4,000**, even though the initial subtotal equals the free-shipping threshold.

This case catches a common bug: computing shipping from the **pre-discount** subtotal even though the spec requires computing it **post-discount**.

### 5.2. Clear Data Types

```java
record LineItem(String sku, long unitPriceCents, int quantity) {}

record Cart(List<LineItem> items) {}

record DiscountPolicy(int percent) {}

record Quote(
    long subtotalCents,
    long discountCents,
    long shippingCents,
    long payableCents
) {}
```

This is a minimal type sketch; the full program in Section 19 includes **compact constructors checking invariants** and computation methods. Because the outputs are represented by records, tests can compare `Quote` with expected using value-based `equals`.

## 6. Arrange – Act – Assert and Test Naming

A readable test should have three phases:

- **Arrange:** construct inputs with clear meaning.
- **Act:** invoke the exact computation under test.
- **Assert:** compare the result against an expectation determined from the contract.

JUnit Jupiter 5 example (assuming `PureFunctionTestingDemo` from Section 19):

```java
@Test
void shipping_is_free_exactly_at_threshold() {
    // Arrange
    long afterDiscount = 50_000L;

    // Act
    long fee = PureFunctionTestingDemo.shippingFee(afterDiscount);

    // Assert
    assertEquals(0L, fee);
}
```

The name `shipping_is_free_exactly_at_threshold` states a clear **behavior**. If the function changes `>=` to `>`, the test will immediately fail at the boundary.

### 6.1. Test Names Express Rules, Not Just Method Names

Compare:

```text
Vague tests:
  testShippingFee1
  works
  testCase42

Meaningful tests:
  shipping_is_zero_for_empty_order
  shipping_is_charged_one_cent_below_threshold
  shipping_is_free_exactly_at_threshold
  shipping_rejects_negative_subtotal
```

Clear names let you read CI reports without opening the implementation to guess what the test protects.

### 6.2. A Test Should Not Assert Unrelated Things Arbitrarily

One test can have multiple assertions if they together verify **a single business scenario**:

```java
@Test
void quote_uses_post_discount_amount_for_shipping() {
    // 1-line cart worth 50,000; 10% discount → net 45,000.
    var cart = new PureFunctionTestingDemo.Cart(
        List.of(new PureFunctionTestingDemo.LineItem(
            "BOOK", 50_000L, 1
        ))
    );

    var result = PureFunctionTestingDemo.quote(
        cart,
        new PureFunctionTestingDemo.DiscountPolicy(10)
    );

    assertAll(
        () -> assertEquals(50_000L, result.subtotalCents()),
        () -> assertEquals(5_000L, result.discountCents()),
        () -> assertEquals(4_000L, result.shippingCents()),
        () -> assertEquals(49_000L, result.payableCents())
    );
}
```

These four assertions together describe **one quote calculation**; they do not make the test vague when the name and data clearly explain the goal.

### 6.3. Tests Should Ask "What Is True?", Not "How Many Times Was an Internal Method Called?"

For pure functions, prefer **output values and invariants** over implementation structure. A test asserting that an internal method was called exactly three times can break during an algorithm refactor even when the business result remains right.

Mocks/spies are useful at **interaction boundaries** such as sending an email once, but should not replace checking meaningful outputs of pure functions.

## 7. JUnit 5: Checking Multiple Data Classes with Parameterized Tests

For a rule like shipping fees, multiple cases share the same structure. Instead of duplicating five test methods, use `@ParameterizedTest`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeeTest {

    @ParameterizedTest(name = "net={0}, fee={1}")
    @CsvSource({
        "0, 0",
        "1, 4000",
        "49999, 4000",
        "50000, 0",
        "50001, 0"
    })
    void shipping_fee_follows_threshold(
        long netCents,
        long expectedFeeCents
    ) {
        assertEquals(
            expectedFeeCents,
            PureFunctionTestingDemo.shippingFee(netCents)
        );
    }
}
```

Each row in the table generates an independent test invocation. A failure immediately points to which input broke the rule.

### 7.1. When Should You Avoid CSV?

If inputs include a multi-line `Cart`, a policy, and an expected `Quote`, CSV containing complex encoded strings becomes hard to read. In that case, `@MethodSource` or clear fixture builders are more suitable:

```java
static Stream<Arguments> quoteCases() {
    return Stream.of(
        Arguments.of(
            new PureFunctionTestingDemo.Cart(List.of()),
            new PureFunctionTestingDemo.DiscountPolicy(10),
            new PureFunctionTestingDemo.Quote(0, 0, 0, 0)
        ),
        Arguments.of(
            new PureFunctionTestingDemo.Cart(
                List.of(new PureFunctionTestingDemo.LineItem(
                    "BOOK", 30_000L, 1
                ))
            ),
            new PureFunctionTestingDemo.DiscountPolicy(10),
            new PureFunctionTestingDemo.Quote(
                30_000L, 3_000L, 4_000L, 31_000L
            )
        )
    );
}
```

This is a **parameter provider method** for JUnit; it requires importing `org.junit.jupiter.params.provider.Arguments`, `java.util.stream.Stream`, and `java.util.List`, then linking via `@MethodSource("quoteCases")`. Do not run this snippet alone as a `main` program.

### 7.2. Data-Driven Tests Must Not Copy Bugs

If a table of expected values is generated by calling `quote(cart, policy)` on the system under test itself, all cases could jointly "validate" a bug. **The source of expected values must be independent and trustworthy**.

## 8. Testing Pure Methods on Value Objects

In OOP, an instance method can also be pure if the receiver is an immutable value. Model:

```text
line.totalCents()  ≈  totalCents(line)
```

Example `LineItem`:

```java
record LineItem(String sku, long unitPriceCents, int quantity) {
    LineItem {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || unitPriceCents < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid line item");
        }
    }

    long totalCents() {
        return Math.multiplyExact(unitPriceCents, quantity);
    }
}
```

Meaningful cases:

| Case | Input | Expected |
| --- | --- | --- |
| Single item | `(price=12_000, qty=1)` | `12_000` |
| Multiple items | `(price=12_000, qty=3)` | `36_000` |
| Free item | `(price=0, qty=3)` | `0` |
| Invalid quantity | `qty=0` | `IllegalArgumentException` |
| Negative unit price | `price=-1` | `IllegalArgumentException` |
| Empty SKU | `sku=""` | `IllegalArgumentException` |
| Multiplication overflow | `price=Long.MAX_VALUE, qty=2` | `ArithmeticException` |

The record's calculation needs no database stub. Yet **invariants in the constructor** must still be tested so that tests do not accidentally use out-of-domain inputs as if they were valid `LineItem`s.

### 8.1. Value Equality Does Not Imply Same Object Identity

```java
LineItem a = new LineItem("A", 5_000L, 2);
LineItem b = new LineItem("A", 5_000L, 2);

assertEquals(a, b);   // Compares by record value equality.
// assertSame(a, b);   // Incorrect: two different instances.
```

When testing a pure function returning a value object, verify **`equals` and business content**, rather than requiring references to match under `==`.

### 8.2. Do Not Test Deep Immutability Using Only an Empty Record

A `record Cart(List<LineItem> items)` by default only holds a reference to a list. Tests need a case where the caller mutates the list after creating `Cart`. The `Cart` constructor must perform a **defensive copy** to block aliasing if the contract requires an immutable snapshot.

## 9. Testing Empty Data, Null, and Preconditions

A pure function is not by default a **total function** over all values of a Java type. A method can require non-null inputs or values in a valid domain; when violated, it can throw a defined exception.

### 9.1. Empty Is Not Null

Example:

```java
Cart empty = new Cart(List.of());
```

If an empty cart is a valid case, expected is:

```text
subtotal = 0
discount = 0
shipping = 0
payable = 0
```

Unlike:

```java
// new Cart(null)
```

which is invalid under a constructor using `List.copyOf`. A good test **distinguishes valid empty data** from **API precondition violations**.

### 9.2. Testing Exceptions with the Exact Error Type

In JUnit Jupiter:

```java
@Test
void negative_shipping_base_is_rejected() {
    assertThrows(
        IllegalArgumentException.class,
        () -> PureFunctionTestingDemo.shippingFee(-1L)
    );
}
```

Do not write:

```java
// Easy to mask bugs:
// assertThrows(Exception.class, () -> shippingFee(-1L));
```

because an overly broad test can accept an unintended exception type that violates the contract.

If the error message text is part of the public API, you can check the message or typed error code. Otherwise, avoid asserting on message strings that change easily during localization or refactoring.

### 9.3. Testing Overflow Tests the Arithmetic Contract

```java
@Test
void line_total_reports_overflow() {
    var item = new PureFunctionTestingDemo.LineItem(
        "MAX", Long.MAX_VALUE, 2
    );

    assertThrows(
        ArithmeticException.class,
        item::totalCents
    );
}
```

This catches accidentally replacing `Math.multiplyExact` with `*`, which silently overflows. If the product wants to return a `Result<Money, Overflow>` instead of an exception, the expected outcome must change according to **the design contract**, not the function name.

### 9.4. Special Values Differ from Absence

`Optional.of(0)` is an `Optional` **with a value**, unlike `Optional.empty()`. Similarly, `""` is a non-null string, and `Double.NaN` is a special `double` value, not "no number."

Tests must distinguish **valid boundary values** from **absence** and **invalid input**.

## 10. Testing Optional, Result, and Data Variants

A function in FP often returns a **context-carrying** type rather than a raw value, such as `Optional<T>` or `Result<T,E>`.

### 10.1. Optional: Present and Empty

```java
static Optional<String> nickname(String raw) {
    return Optional.ofNullable(raw)
        .map(String::strip)
        .filter(s -> !s.isEmpty());
}
```

Expected table:

| Input | Result |
| --- | --- |
| `null` | `Optional.empty()` |
| `""` | `Optional.empty()` |
| `"   "` | `Optional.empty()` |
| `" An "` | `Optional.of("An")` |
| `"Bình"` | `Optional.of("Bình")` |

JUnit example:

```java
assertEquals(Optional.empty(), nickname(null));
assertEquals(Optional.empty(), nickname("  "));
assertEquals(Optional.of("An"), nickname(" An "));
```

Testing with `equals` is enough. Avoid calling `Optional.get()` without checking presence; a test should not trigger `NoSuchElementException` during assertion when its goal is to test the empty branch.

### 10.2. Result: Verify Both Variant and Payload

Assuming Java 17:

```java
sealed interface ParseResult
    permits Parsed, Invalid {}

record Parsed(int value) implements ParseResult {}

record Invalid(String reason) implements ParseResult {}
```

A parser returns `Parsed(12)` for `"12"` and `Invalid("NOT_NUMBER")` for `"x"`. Tests should check **both variant type and data**:

```java
assertEquals(new Parsed(12), parse("12"));
assertEquals(new Invalid("NOT_NUMBER"), parse("x"));
```

If a test only runs `assertTrue(parse("x") instanceof Invalid)`, it does not check whether `reason` has the right meaning. If error code constants are part of the contract, verify them.

### 10.3. Each Error Branch Has a Distinct Meaning

A parser might distinguish:

- Missing input: `MISSING`.
- Not a number: `NOT_NUMBER`.
- Out of range: `OUT_OF_RANGE`.

If the business needs to report all three causes, test all three. Do not collapse all of them into `Optional.empty()` merely because `Optional` is simpler: that **loses important output detail**.

### 10.4. Testing map/flatMap Laws

For `Optional` and pure, well-typed functions, we can verify invariants:

```java
Optional<Integer> source = Optional.of(5);
Function<Integer, Integer> f = n -> n + 2;
Function<Integer, Integer> g = n -> n * 3;

assertEquals(
    source.map(f).map(g),
    source.map(f.andThen(g))
);

assertEquals(
    source,
    source.map(Function.identity())
);
```

This is **sampling** the Functor laws; it is not a mathematical proof for arbitrary objects or callbacks with side effects. With `flatMap`, use functions returning `Optional` and avoid mappers that violate the contract by returning null.

## 11. Property-Based Testing: From Specific Examples to General Properties

Example-based tests:

```text
shippingFee(49_999) = 4_000
shippingFee(50_000) = 0
```

are essential, especially at boundary points. **Property-based testing** adds another perspective: instead of checking only a few fixed expectations, we specify **predicates that must hold across many valid inputs**.

For non-overflowing quotes:

```text
discount >= 0
discount <= subtotal

net = subtotal - discount
payable = net + shipping

shipping ∈ {0, 4_000}
```

With `DiscountPolicy(0)`, discount is always `0`; with `DiscountPolicy(100)`, discount equals subtotal within the non-overflowing multiplication domain.

### 11.1. Properties Must Be Stronger Than "Calling the Function Doesn't Crash"

```java
// Weak:
// for (...) {
//     quote(cart, policy);
// }
```

This test only learns the function did not throw an exception on some inputs; it does not check whether the amounts are right. Better:

```java
Quote q = quote(cart, policy);

assertTrue(q.discountCents() >= 0);
assertTrue(q.discountCents() <= q.subtotalCents());
assertEquals(
    q.subtotalCents() - q.discountCents() + q.shippingCents(),
    q.payableCents()
);
```

These invariants support verification. **They do not completely replace example tests**: if both `subtotal` and `discount` are miscalculated by the same bug, some relationships can still hold. Therefore, always combine them with hand-calculated expected cases.

### 11.2. Data Generation Must Respect the Valid Domain

A simple test-generation loop (requiring no external libraries) can use a fixed seed:

```java
Random random = new Random(2026L);

for (int i = 0; i < 1_000; i++) {
    long price = random.nextInt(1, 100_001);
    int quantity = random.nextInt(1, 101);
    int percent = random.nextInt(0, 101);

    Cart cart = new Cart(List.of(
        new LineItem("SKU-" + i, price, quantity)
    ));
    DiscountPolicy policy = new DiscountPolicy(percent);

    Quote q = quote(cart, policy);

    if (q.discountCents() > q.subtotalCents()) {
        throw new AssertionError("Discount exceeds subtotal");
    }
}
```

The inputs are bounded so `long` multiplication and discount calculation in the example do not overflow. The `2026L` seed allows replaying the dataset on failure. **Randomness lives in the test generator**, not in the pure function under test.

### 11.3. Use a Property-Based Framework When Appropriate

Libraries like **jqwik** or **QuickTheories** can generate data, replay cases, and support *shrinking*—finding a smaller input that still causes the test to fail. They extend JUnit rather than being a built-in part of Java.

Conceptual example:

```text
@Property
for all valid Cart, DiscountPolicy:
    discount <= subtotal
    payable = subtotal - discount + shipping
```

This is a **conceptual specification**, not runnable Java code without declaring the corresponding arbitraries, generators, and dependencies. When using a real framework, ensure generators include **boundaries** and failure-inducing cases, not only mid-range numbers.

### 11.4. Shrinking Turns Confusing Failures into Clear Examples

Suppose a random case discovers a bug on a 120-line cart. Shrinking may find a 1-line cart and a specific discount rate that still triggers the bug, making investigation much easier.

However, shrinking quality depends on the framework, generator, and data constraints. Never assume every random test suite automatically simplifies counterexamples.

## 12. Metamorphic Testing: Checking Relationships Across Multiple Inputs

Sometimes it is hard to know the exact expected value for each large input. **Metamorphic testing** checks relationships between related inputs that outputs must obey.

### 12.1. Reordering Line Items Does Not Change the Subtotal

For a non-overflowing cart and an order-independent summation rule:

```text
subtotal([A, B, C]) = subtotal([C, A, B])
```

Example:

```java
List<LineItem> items = List.of(
    new LineItem("A", 1_000L, 2),
    new LineItem("B", 3_000L, 1),
    new LineItem("C", 500L, 3)
);

List<LineItem> reversed = new ArrayList<>(items);
Collections.reverse(reversed);

assertEquals(
    new Cart(items).subtotalCents(),
    new Cart(reversed).subtotalCents()
);
```

If order actually affects business rules (e.g., applying promotions by line position), do not declare this permutation property.

### 12.2. Adding a Valid Line Increases the Subtotal Correspondingly

```text
subtotal(cart.added(item))
    =
subtotal(cart) + item.totalCents()
```

Within the non-overflow domain, this is a very useful property for catching bugs in `added` or `subtotalCents`.

### 12.3. A 0% Discount Is the Identity on Pre-Discount Amount

```text
discount(subtotal, 0%) = 0
net(subtotal, 0%) = subtotal
```

However, **payable can exceed subtotal** due to shipping fees. A test writing `payable == subtotal` for every 0% cart is wrong under the example contract.

### 12.4. A Metamorphic Relation Differs from a Complete Oracle

A buggy function can still satisfy certain relations. For instance, a function always returning `0` satisfies "result does not change when reordered" without returning the real total. Therefore, use **specific expected examples + properties + error cases** instead of picking only one test style.

## 13. Algebraic Laws Help Generate Tests for Composed Functions

In Functional Programming, many transformations satisfy **identity, associativity, composition**, or Functor/Monad laws.

### 13.1. Identity Property

With `Function.identity()`:

```java
Function<String, String> id = Function.identity();

assertEquals("An", id.apply("An"));
```

This case is simple and mainly illustrates the concept. Stronger is checking that a general mapping preserves identity:

```java
List<String> source = List.of("A", "B", "C");

assertEquals(
    source,
    source.stream().map(Function.identity()).toList()
);
```

### 13.2. Composition of `map`

```java
Function<Integer, Integer> addTwo = n -> n + 2;
Function<Integer, Integer> triple = n -> n * 3;

List<Integer> numbers = List.of(1, 2, 3);

List<Integer> separate = numbers.stream()
    .map(addTwo)
    .map(triple)
    .toList();

List<Integer> composed = numbers.stream()
    .map(addTwo.andThen(triple))
    .toList();

assertEquals(separate, composed);
```

The chosen inputs do not overflow and both functions are pure. With callbacks that have side effects, timing or invocation counts can vary by pipeline and terminal operation; do not blindly apply value laws as laws preserving all external behavior.

### 13.3. Associativity in Reductions

Combining operations used in parallel reductions generally need to be associative:

```text
combine(combine(a, b), c)
    =
combine(a, combine(b, c))
```

Example sum within non-overflow domain:

```java
long a = 10L, b = 20L, c = 30L;

assertEquals(
    Math.addExact(Math.addExact(a, b), c),
    Math.addExact(a, Math.addExact(b, c))
);
```

However, floating-point `double` has rounding error and is not always bit-for-bit associative. When summing money, choose integer minor units or `BigDecimal` under an explicit policy.

### 13.4. Law Tests Do Not Replace Business Domain Checks

A parser might satisfy certain `Optional` laws while **still misclassifying strings**. Testing `map` laws does not prove `parse("12")` returns `12` or that `"abc"` fails with the exact error code. **Algebraic laws and business contracts are two complementary layers of testing**.

## 14. Verifying Non-Mutation of Inputs and External State

Because a key criterion of a pure function is having no external effects, tests can include assertions for **non-interference**.

### 14.1. Mutable Inputs Are Snapshotted Before Calling

```java
List<LineItem> source = new ArrayList<>();
source.add(new LineItem("BOOK", 12_000L, 1));

Cart cart = new Cart(source);
Quote before = quote(cart, new DiscountPolicy(0));

source.add(new LineItem("PEN", 2_000L, 1));

Quote after = quote(cart, new DiscountPolicy(0));

assertEquals(before, after);
assertEquals(1, cart.items().size());
```

This case essentially verifies **`Cart`'s defensive copy**. A record with only `final` fields that retains the caller's mutable list will cause the result to change after the caller mutates the original list.

### 14.2. Pure Transformations Do Not Mutate the Receiver

```java
Cart original = new Cart(List.of());
LineItem pen = new LineItem("PEN", 2_000L, 1);

Cart updated = original.added(pen);

assertEquals(List.of(), original.items());
assertEquals(List.of(pen), updated.items());
```

If an implementation replaces `added` by mutating the old list, the test detects the contract violation.

### 14.3. Enforcing "No I/O" by Design

For a genuinely pure function, its dependencies **include no** repository, HTTP client, or logger inside the function body. The strongest guard is not mocking a service and asserting `verifyNoInteractions`, but **designing a signature that accepts only values**, making it hard for I/O to slip into the logic.

A data transformation could still call static globals or hidden singletons; code reviews and tests must inspect those dependency sources. Absolute absence of side effects cannot be proven by a few unit tests alone.

### 14.4. Repeating a Test Is Not Proof of Purity

```java
assertEquals(quote(cart, policy), quote(cart, policy));
```

This check helps verify determinism in one scenario, yet a method reading `System.currentTimeMillis()` could also happen to return the same value twice. To evaluate purity, inspect **the contract and code**, not just a few runs.

## 15. Time, Randomness, and Configuration: Turn Environmental Data into Inputs

A hard-to-test design:

```java
static boolean expired(Instant deadline) {
    return Instant.now().isAfter(deadline);
}
```

The outcome depends on real wall-clock time; tests must wait, can flake at boundaries, and are hard to replay.

Extract into a pure function:

```java
static boolean expiredAt(Instant deadline, Instant now) {
    Objects.requireNonNull(deadline, "deadline");
    Objects.requireNonNull(now, "now");

    return now.isAfter(deadline);
}
```

Meaningful cases:

| Deadline | Now | Expected |
| --- | --- | --- |
| `12:00:00` | `11:59:59` | `false` |
| `12:00:00` | `12:00:00` | `false` |
| `12:00:00` | `12:00:01` | `true` |

Here, the rule is **expired after the deadline** (`isAfter`), not "at or after"; hence the equality case is critical.

### 15.1. The Outer Layer Reads the Time Value

```java
Instant now = clock.instant(); // Effect at outer layer.
boolean shouldExpire = expiredAt(deadline, now);
```

Injecting `Clock` helps test the application service, though `clock.instant()` itself still reads a time-state source. The pure core receives **a known `Instant now`**, without calling the clock inside the function.

### 15.2. Randomness Must Be Controlled via Input or Seed

A function calling `new Random().nextInt()` internally does not have a deterministic result. For testing:

- Pass a random value generated in the outer layer into the pure function.
- Or pass a seeded generator when **testing logic that uses the generator**, explicitly noting that generator state is not pure.
- In property-based tests, use reproducible seeds and log counterexamples on failure.

### 15.3. Locale, Timezone, and Currency Are Also Important Inputs

`toLowerCase()` can depend on the default locale; monetary amounts can depend on currency and rounding rules; displayed times depend on zone. A meaningful test must **pin these dependencies with concrete values**, such as `Locale.ROOT` or `ZoneId.of("UTC")`, or pass them into the function.

## 16. Streams, Parallelism, and Determinism in Tests

Pure functions are especially helpful when each element of a `Stream` can be processed independently:

```java
List<Quote> sequential = carts.stream()
    .map(cart -> quote(cart, policy))
    .toList();

List<Quote> parallel = carts.parallelStream()
    .map(cart -> quote(cart, policy))
    .toList();

assertEquals(sequential, parallel);
```

If `carts` is a `List` with encounter order, `policy` is immutable, and `quote` is pure, `toList()` preserves encounter order. However:

- Callbacks in a parallel pipeline may execute in a different order.
- Pure functions can throw exceptions on invalid inputs; error-handling behavior must be consistent.
- `findAny` may select a different element than `findFirst`.
- If reduction uses a non-associative combiner, results can still depend on partitioning.
- With `double`, rounding differences can appear when additions are grouped differently.

### 16.1. Tests Should Avoid Shared Mutable Outputs

Avoid:

```java
List<Quote> shared = new ArrayList<>();

carts.parallelStream()
    .forEach(cart -> shared.add(quote(cart, policy)));
```

`ArrayList` is not thread-safe and results can be dropped or corrupted. Use `map(...).toList()` or a collector with the right contract. That keeps the test focused on **the computation's output**, without accidentally testing a data race introduced by the test itself.

### 16.2. Parallel Tests Do Not Prove Absolute Thread Safety

A passing `sequential.equals(parallel)` test does not mean there are no data races under every schedule. You must **reason about ownership, immutability, safe publication, and API contracts**, combined with concurrency tools/tests when shared state exists.

### 16.3. For Parallel Reductions, Test Combining Laws

A custom collector needs a neutral supplier, consistent accumulator/combiner, and accurate characteristics. Tests that only run the collector sequentially might never execute the combiner. When needed, test the combiner on **independent** subsets of data and compare against the final expected value.

## 17. Test Quality: Coverage, Mutation Testing, and False Confidence

### 17.1. Code Coverage Is Helpful but Insufficient

Coverage measures how many lines or branches were executed. Yet a test that executes a branch without **asserting the right output** can still yield high coverage while catching bugs poorly.

Example:

```java
@Test
void visits_all_shipping_branches_without_asserting() {
    shippingFee(0);
    shippingFee(20_000);
    shippingFee(50_000);
}
```

This snippet exercises the branches but **does not protect the fee rules**. An implementation always returning `999` would still make this test pass.

### 17.2. Mutation Testing Measures Assertion Sensitivity

Mutation testing introduces small faulty code variants such as:

- Changing `>=` to `>`.
- Changing `== 0` to `!= 0`.
- Changing `+` to `-`.
- Removing a validation branch.
- Returning a constant instead of the computed result.

A strong test suite should **detect and fail faulty mutants**. For example, `shippingFee(50_000) == 0` catches a mutant changing `>= 50_000` to `> 50_000`.

Tools like **PIT** can support mutation testing in Java; they require project-level setup and configuration. A high mutation kill rate does not prove absolute correctness, and **equivalent mutants** can exist that do not alter observable behavior.

### 17.3. Expectations Should Not Accidentally Mirror Current Bugs

An anti-pattern:

```java
long expected = quote(cart, policy).payableCents();
long actual = quote(cart, policy).payableCents();

assertEquals(expected, actual);
```

This test essentially compares the function to itself; it does not verify expectations against business rules. Replace with:

```java
Quote actual = quote(cart, policy);
assertEquals(31_000L, actual.payableCents());
```

The expectation `31_000L` comes from the arithmetic example described in Section 5.

### 17.4. Do Not Treat Text Snapshot Tests as the Sole Oracle

Snapshots of JSON or `toString` can be useful when output structures are large. However, if you merely update the snapshot every time the implementation changes, the test no longer protects business semantics. For critical outputs like payable money, assert **specific fields and invariants**.

## 18. Designing Maintainable, Non-Flaky Test Suites

### 18.1. Independent Tests Without Order Dependencies

Each test should build its own inputs without mutating data shared with other tests. If multiple tests append to a shared mutable `static List`, outcomes can depend on execution order, especially under parallel test execution.

Good:

```java
@Test
void empty_cart_has_zero_subtotal() {
    Cart cart = new Cart(List.of());
    assertEquals(0L, cart.subtotalCents());
}
```

No global list cleanup is needed after the test.

### 18.2. Fixtures Should Expose Important Data

A helper can keep data concise:

```java
static Cart cartOf(LineItem... items) {
    return new Cart(List.of(items));
}
```

However, if a helper silently defaults discounts, fees, currencies, and user status, tests become hard to understand. Keep data **directly relevant to the rule** visible near the assertion.

### 18.3. Do Not Depend on Real Wall-Clock Time

Avoid:

```java
Thread.sleep(1000);
assertTrue(expired(Instant.now().minusMillis(1)));
```

This test is slow, can flake, and tests a time-dependent function. With the pure function `expiredAt(deadline, now)`, check the exact boundary using two fixed `Instant` values.

### 18.4. Do Not Overuse Tolerance

For prices stored in `long cents`, check **exact equality**. For floating-point calculations, use a tolerance selected according to desired precision:

```java
assertEquals(0.3, 0.1 + 0.2, 1e-12);
```

Do not set an overly loose tolerance just to make tests pass; and do not apply "approximate" comparison to integer cent amounts when the contract requires an exact match.

### 18.5. Prioritize Testing at the Domain Boundary

Important tests usually align with **public method promises**: payable amount, free-shipping condition, error types, empty-input results, and non-mutation of inputs. Do not couple tests to how code is split across private helpers unless those helpers represent a contract worth testing separately.

## 19. Complete Java 17+ Program: Pure Pricing and Framework-Free Tests

Place the full code below into `PureFunctionTestingDemo.java`. It compiles and runs on JDK 17+; checks use `AssertionError` to clearly illustrate **inputs, expectations, and error behavior** without requiring JUnit.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class PureFunctionTestingDemo {

    record LineItem(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        LineItem {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                unitPriceCents < 0 ||
                quantity <= 0) {
                throw new IllegalArgumentException(
                    "Invalid line item"
                );
            }
        }

        long totalCents() {
            return Math.multiplyExact(
                unitPriceCents, quantity
            );
        }
    }

    record Cart(List<LineItem> items) {
        Cart {
            items = List.copyOf(items);
        }

        long subtotalCents() {
            long sum = 0L;

            for (LineItem item : items) {
                sum = Math.addExact(
                    sum, item.totalCents()
                );
            }

            return sum;
        }

        Cart added(LineItem item) {
            Objects.requireNonNull(item, "item");

            List<LineItem> updated = new ArrayList<>(items);
            updated.add(item);

            return new Cart(updated);
        }
    }

    record DiscountPolicy(int percent) {
        DiscountPolicy {
            if (percent < 0 || percent > 100) {
                throw new IllegalArgumentException(
                    "Percent outside 0-100 range"
                );
            }
        }

        long discountCents(long subtotal) {
            if (subtotal < 0) {
                throw new IllegalArgumentException(
                    "Negative subtotal"
                );
            }

            // Sample rule: round down via integer division.
            // Multiplication may report ArithmeticException on overflow.
            return Math.multiplyExact(
                subtotal, percent
            ) / 100L;
        }
    }

    record Quote(
        long subtotalCents,
        long discountCents,
        long shippingCents,
        long payableCents
    ) {}

    static long shippingFee(long netCents) {
        if (netCents < 0) {
            throw new IllegalArgumentException(
                "Negative amount for shipping calculation"
            );
        }

        if (netCents == 0 || netCents >= 50_000L) {
            return 0L;
        }

        return 4_000L;
    }

    static Quote quote(
        Cart cart,
        DiscountPolicy policy
    ) {
        Objects.requireNonNull(cart, "cart");
        Objects.requireNonNull(policy, "policy");

        long subtotal = cart.subtotalCents();
        long discount = policy.discountCents(subtotal);
        long net = Math.subtractExact(subtotal, discount);
        long shipping = shippingFee(net);
        long payable = Math.addExact(net, shipping);

        return new Quote(
            subtotal, discount, shipping, payable
        );
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static void expectIllegalArgument(Runnable action) {
        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            return;
        }

        throw new AssertionError(
            "Expected IllegalArgumentException"
        );
    }

    static void expectArithmetic(Runnable action) {
        try {
            action.run();
        } catch (ArithmeticException expected) {
            return;
        }

        throw new AssertionError(
            "Expected ArithmeticException"
        );
    }

    public static void main(String[] args) {
        // 1) Shipping fee boundary table.
        long[][] shippingCases = {
            {0L, 0L},
            {1L, 4_000L},
            {49_999L, 4_000L},
            {50_000L, 0L},
            {50_001L, 0L}
        };

        for (long[] sample : shippingCases) {
            long actual = shippingFee(sample[0]);

            check(actual == sample[1],
                "Wrong shipping fee for " + sample[0]);
        }

        expectIllegalArgument(() -> shippingFee(-1L));

        // 2) Business case with hand-calculated expected quote.
        Cart cart = new Cart(List.of(
            new LineItem("BOOK", 12_000L, 2),
            new LineItem("PEN", 6_000L, 1)
        ));

        DiscountPolicy tenPercent = new DiscountPolicy(10);

        Quote expected = new Quote(
            30_000L, 3_000L, 4_000L, 31_000L
        );

        Quote actual = quote(cart, tenPercent);

        check(actual.equals(expected),
            "Two-line quote is incorrect");

        // 3) Discount can push net below threshold.
        Cart threshold = new Cart(List.of(
            new LineItem("BOOK", 50_000L, 1)
        ));

        Quote afterDiscount = quote(threshold, tenPercent);

        check(afterDiscount.equals(new Quote(
            50_000L, 5_000L, 4_000L, 49_000L
        )), "Fee must be calculated on net");

        // 4) Empty case: empty cart has zero amounts and fee.
        check(quote(
            new Cart(List.of()), tenPercent
        ).equals(new Quote(0, 0, 0, 0)),
            "Empty cart is wrong");

        // 5) 100% policy: net=0 so no shipping fee charged.
        check(quote(
            cart, new DiscountPolicy(100)
        ).equals(new Quote(
            30_000L, 30_000L, 0, 0
        )), "100% policy is wrong");

        // 6) Do not mutate old Cart when adding a line item.
        Cart original = new Cart(List.of());
        Cart updated = original.added(
            new LineItem("A", 1_000L, 1)
        );

        check(original.items().isEmpty(),
            "Old Cart was mutated");
        check(updated.items().size() == 1,
            "New Cart missing item");

        // 7) Defensive copy against caller mutation.
        List<LineItem> draft = new ArrayList<>();
        draft.add(new LineItem("A", 1_000L, 1));

        Cart snapshot = new Cart(draft);
        draft.add(new LineItem("B", 2_000L, 1));

        check(snapshot.items().size() == 1,
            "Snapshot was affected by alias");

        // 8) Preconditions and arithmetic.
        expectIllegalArgument(
            () -> new DiscountPolicy(101)
        );
        expectIllegalArgument(
            () -> new LineItem("BAD", -1L, 1)
        );
        expectArithmetic(
            () -> new LineItem(
                "MAX", Long.MAX_VALUE, 2
            ).totalCents()
        );

        System.out.println("PASS: all meaningful cases");
        System.out.println(actual);
    }
}
```

Expected output:

```text
PASS: all meaningful cases
Quote[subtotalCents=30000, discountCents=3000, shippingCents=4000, payableCents=31000]
```

### 19.1. Why Are the Tests in This Program Stronger Than Just Running `main`?

The program does not merely print a quote; it includes **concrete oracles**:

- 5 critical fee points, including exact threshold.
- A two-line case with an independent expectation.
- A case where post-discount amount crosses the fee threshold.
- Empty cart and 100% discount.
- Checks that the old cart is unmutated and the copy is alias-free.
- Checks for error types on invalid inputs and multiplication overflow.

Each check protects a decision stated in the contract, even though they remain **a set of examples** rather than a proof for all possible inputs.

### 19.2. Why Are No Mocks Needed?

`shippingFee`, `DiscountPolicy.discountCents`, `Cart.subtotalCents`, and `quote` do not call a database or read a clock. They accept/read immutable values and return new values. Thus, tests simply construct in-memory data and compare against expectations.

### 19.3. Intentional Limitations of the Example

- No payment transactions or inventory checks.
- No multi-currency or country-specific tax rules.
- The integer percentage rule rounds down, while multiplication can overflow; real applications must pick an appropriate domain or numeric type.
- Some error cases use exceptions rather than a `Result` type with error codes.
- No performance benchmarks or property-based frameworks are executed.
- One must not conclude a product is "QA complete" solely because the demo self-checks pass.

## 20. Reference JUnit 5 Test Suite for the Program Above

The examples in this section belong in **a separate test file**. They require JUnit Jupiter on the classpath and should be placed in the same package as `PureFunctionTestingDemo` to access package-private members of the example.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.MethodSource;

class PureFunctionTestingDemoTest {

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "1, 4000",
        "49999, 4000",
        "50000, 0",
        "50001, 0"
    })
    void shipping_fee_matches_business_table(
        long netCents,
        long expected
    ) {
        assertEquals(
            expected,
            PureFunctionTestingDemo.shippingFee(netCents)
        );
    }

    @Test
    void shipping_rejects_negative_net() {
        assertThrows(
            IllegalArgumentException.class,
            () -> PureFunctionTestingDemo.shippingFee(-1L)
        );
    }

    static Stream<Arguments> quoteExamples() {
        return Stream.of(
            Arguments.of(
                new PureFunctionTestingDemo.Cart(List.of()),
                new PureFunctionTestingDemo.DiscountPolicy(10),
                new PureFunctionTestingDemo.Quote(0, 0, 0, 0)
            ),
            Arguments.of(
                new PureFunctionTestingDemo.Cart(List.of(
                    new PureFunctionTestingDemo.LineItem(
                        "BOOK", 12_000L, 2
                    ),
                    new PureFunctionTestingDemo.LineItem(
                        "PEN", 6_000L, 1
                    )
                )),
                new PureFunctionTestingDemo.DiscountPolicy(10),
                new PureFunctionTestingDemo.Quote(
                    30_000L, 3_000L, 4_000L, 31_000L
                )
            ),
            Arguments.of(
                new PureFunctionTestingDemo.Cart(List.of(
                    new PureFunctionTestingDemo.LineItem(
                        "BOOK", 50_000L, 1
                    )
                )),
                new PureFunctionTestingDemo.DiscountPolicy(10),
                new PureFunctionTestingDemo.Quote(
                    50_000L, 5_000L, 4_000L, 49_000L
                )
            )
        );
    }

    @ParameterizedTest
    @MethodSource("quoteExamples")
    void quote_follows_contract(
        PureFunctionTestingDemo.Cart cart,
        PureFunctionTestingDemo.DiscountPolicy policy,
        PureFunctionTestingDemo.Quote expected
    ) {
        assertEquals(
            expected,
            PureFunctionTestingDemo.quote(cart, policy)
        );
    }

    @Test
    void cart_add_creates_a_new_value() {
        var original =
            new PureFunctionTestingDemo.Cart(List.of());

        var item = new PureFunctionTestingDemo.LineItem(
            "A", 1_000L, 1
        );

        var updated = original.added(item);

        assertAll(
            () -> assertEquals(List.of(), original.items()),
            () -> assertEquals(List.of(item), updated.items())
        );
    }

    @Test
    void large_quantity_reports_overflow() {
        var item = new PureFunctionTestingDemo.LineItem(
            "MAX", Long.MAX_VALUE, 2
        );

        assertThrows(ArithmeticException.class,
            item::totalCents);
    }
}
```

### 20.1. How to Read the Test Suite

- `@CsvSource` guards the shipping fee rule across equivalence classes and boundaries.
- `@MethodSource` feeds multi-field business structures with an easily checkable **expected `Quote`**.
- `assertThrows` explicitly checks out-of-domain errors or arithmetic overflow.
- `assertAll` verifies both old and new states within **the same immutability scenario**.
- No mocks appear because pure calculations have no infrastructure dependencies.
- Tests run independently: each builds its own inputs and modifies no external `static` mutable state.

### 20.2. What Should Still Be Added?

A production test suite might additionally cover:

- Tests for 0% and 100% discounts across various subtotals.
- Tests for a free line item and multiple lines in different orders.
- Tests for `LineItem.quantity=0`, null/empty SKU, and null `Cart` argument.
- Tests where summing multiple lines causes `Math.addExact` to report overflow.
- Property-based tests over the valid domain.
- Tests verifying caller-supplied lists passed into `Cart` remain unmutated.
- Whenever business rules change, update **the contract and reasoned oracle** before changing the implementation.

## 21. Common Misconceptions

1. **"Pure functions don't need tests because they always return the same result."** False: they can still compute the wrong rule, mishandle boundaries, or overflow.
2. **"One happy path is enough."** False: you must consider data classes, boundaries, errors, and interacting conditions.
3. **"Expected values can be computed by the function under test itself."** False: that is usually a test tautology and fails to verify the contract.
4. **"The larger the input, the better."** No: meaningful boundary values are usually stronger than arbitrary huge numbers.
5. **"A test only needs to check that no exception is thrown."** Insufficient: assert the proper outputs or invariants.
6. **"100% line coverage proves correctness."** False: executed code is not guaranteed to be verified by a strong oracle.
7. **"Empty data and null are the same state."** False: an API may accept an empty cart while rejecting a null `Cart`.
8. **"Optional.empty and Optional.of(0) are the same."** False: absence differs from a present value of `0`.
9. **"A record cannot be affected by a mutable list inside it."** False: a record is not deeply immutable without defensive copying.
10. **"If the result is a record, use assertSame."** Usually wrong: use value equality rather than demanding the same instance.
11. **"Pure functions never throw exceptions."** No: they may enforce preconditions or report overflow; document the error policy.
12. **"Any exception can be lumped under assertThrows(Exception.class)."** False: the error type is part of the contract's meaning.
13. **"Only property-based tests are needed; drop all specific examples."** No: properties can be weak or fail to differentiate the same bug.
14. **"Random testing always finds every bug."** No: it depends on generators, domains, seeds, and defined properties.
15. **"Checking one invariant automatically proves all fields are right."** False: multiple fields can be wrong simultaneously while still satisfying a relationship.
16. **"Passing mutation testing completely proves the code is 100% bug-free."** No: it only measures one class of hypothetical changes, and equivalent mutants or other defects remain.
17. **"A function with an injected `Clock` is pure."** Not if it calls `clock.instant()` internally; passing a concrete `Instant` into the core is cleaner.
18. **"Pure tests should wait with Thread.sleep to test time."** Unnecessary; use fixed timestamps and boundary cases.
19. **"Stream.map is always pure."** False: callbacks can log or mutate external state.
20. **"A passing parallel test once proves thread-safety."** No: you must analyze concurrency contracts and explicitly test shared state.
21. **"To keep tests fast, share a global mutable fixture."** Easily introduces order/parallel execution dependencies; create independent fixtures.
22. **"Pure unit tests replace all integration tests."** False: I/O, transactions, retries, and authorization require other tests.
23. **"Adding tests for private helpers proves the public API."** No: critical tests must follow observable contracts.
24. **"When refactoring, just update expectations to match the new output."** False: only update expectations when business requirements change, not to chase buggy implementations.

## 22. Practice Exercises

**Exercise 1 — Meaningful tests.** For the shipping fee rule in Section 3, write five cases with expectations and explain why each case matters more than picking five random positive numbers.

**Exercise 2 — Choosing boundaries.** If the free-shipping threshold changes from 50,000 to 75,000 cents, which cases must change? Write three inputs near the new threshold.

**Exercise 3 — Independent oracle.** A test writes `expected = quote(cart, policy)` and compares it to `actual = quote(cart, policy)`. Explain the problem and replace it with a hand-calculated expectation.

**Exercise 4 — Partition table.** For `DiscountPolicy(percent)` accepting 0–100, partition the inputs and pick representatives to test the constructor.

**Exercise 5 — Total functions.** Given `divide(a, b)` throwing on `b=0`, write a test with the exact exception type; if errors are represented as a sealed result instead, how would the expectation change?

**Exercise 6 — Optional.** A nickname normalizer accepts null, empty string, whitespace, or a valid name. Write an input → `Optional<String>` table and three key assertions.

**Exercise 7 — Discount and fee.** A cart has subtotal 50,000 cents with a 10% discount. Shipping is calculated on net. Compute and assert the entire `Quote`, explaining which bug this catches.

**Exercise 8 — Sum laws.** Write a metamorphic test showing that reversing the order of line items does not change `subtotalCents` in the non-overflowing domain.

**Exercise 9 — Input immutability.** Write a test creating a `Cart` from an `ArrayList`, mutating the source list afterward, and asserting `Cart` remains unchanged.

**Exercise 10 — Properties.** Write three properties that must hold for every valid `Quote` in the non-overflowing domain, and explain why at least one concrete expected case is still needed.

**Exercise 11 — Overflow.** Set `unitPriceCents=Long.MAX_VALUE` and `quantity=2`. When using `Math.multiplyExact`, what is expected? Why is checking "just some large value" insufficient?

**Exercise 12 — Time.** Refactor `expired(deadline)` using `Instant.now()` into `expiredAt(deadline, now)`. Write tests for before, at, and after the deadline.

**Exercise 13 — JUnit.** Write a `@ParameterizedTest` with `@CsvSource` for the shipping thresholds. When should you switch to `@MethodSource`?

**Exercise 14 — Typed results.** With `Parsed(int) | Invalid(reason)`, propose two cases where asserting only `instanceof Invalid` is too weak.

**Exercise 15 — Mutation.** Predict which tests will fail when changing `net >= 50_000` to `net > 50_000`. If no test fails, what is the test suite missing?

**Exercise 16 — Pure vs integration.** An application reads `DiscountPolicy` from a database, calls `quote`, and saves the order. What belongs in pure unit tests, and what needs integration tests?

**Exercise 17 — Parallel.** Compare `carts.stream().map(quote).toList()` and `carts.parallelStream().map(quote).toList()` when `quote` is pure and input is ordered. Why does seeing equal outputs not prove the entire system is concurrency-safe?

**Exercise 18 — Test suite design.** Create a minimal test plan for quoting: input–expected table, exception cases, `Cart` immutability, property-based checks, and DB persistence failure tests. Classify unit tests vs integration tests.

### Suggested Answers

- **Exercise 1:** `0→0`, `1→4000`, `49999→4000`, `50000→0`, `50001→0`; add `-1→IllegalArgumentException` if testing the negative domain. These guard empty, positive, and below/at/above threshold cases.
- **Exercise 2:** `74999`, `75000`, `75001`, updating threshold-dependent expectations; keep checking the empty case as well.
- **Exercise 3:** Expectations must come from the contract, e.g., 30,000 cart with 10% off, net 27,000, shipping 4,000 → `Quote(30000,3000,4000,31000)`.
- **Exercise 4:** Out-of-domain below 0, valid 0, valid 1–99, valid 100, out-of-domain above 100. Verify `-1`/`101` throw `IllegalArgumentException`.
- **Exercise 5:** `assertThrows(ArithmeticException.class, () -> divide(10,0))`; with a sealed result, assert `DivideByZero` instead of an exception.
- **Exercise 6:** `null`, `""`, and `"   "` → empty; `" An "` → `Optional.of("An")`. Assert with `equals`, never calling `get()` on empty.
- **Exercise 7:** Subtotal 50,000, discount 5,000, net 45,000, shipping 4,000, payable 49,000; catches computing shipping before discount.
- **Exercise 8:** Build two `Cart`s with the same items in reversed order; `assertEquals(a.subtotalCents(), b.subtotalCents())` for non-overflowing data.
- **Exercise 9:** Use `List.copyOf` in `Cart`; after mutating the caller's list, `cart.items()` and `subtotalCents()` stay unchanged.
- **Exercise 10:** `0<=discount<=subtotal`; `shipping∈{0,4000}`; `payable=subtotal-discount+shipping` in the non-overflowing domain. A hand-calculated example catches correlated bugs across two fields.
- **Exercise 11:** `ArithmeticException`; use inputs right across the boundary to ensure overflow is caught rather than picking an arbitrary big number.
- **Exercise 12:** `now<deadline → false`; `now=deadline → false`; `now>deadline → true` under the `isAfter` rule.
- **Exercise 13:** `@CsvSource` for primitive data; `@MethodSource` when inputs include records/lists or complex expectations.
- **Exercise 14:** Empty input requires code `MISSING` and `"abc"` requires `NOT_NUMBER`; verify the reason payload, not just the `Invalid` type.
- **Exercise 15:** `net=50000→shipping0` fails when `>=` becomes `>`; if no test fails, boundary tests are missing.
- **Exercise 16:** Pure unit tests for pricing from `Cart`/`Policy`; integration tests for reading policy, authorization, saving orders, retries/transactions.
- **Exercise 17:** With an ordered `List` and pure mapper, `toList` preserves encounter order; shared state/DB/transactions outside the core still require separate proof and testing.
- **Exercise 18:** Unit tests: thresholds/empty/arithmetic errors, expected `Quote`, input immutability, properties; integration tests: DB policy loading, save conflicts, rollbacks, retries, and idempotency.

## Conclusion

**Testing pure functions with meaningful inputs and outputs** starts from the contract: knowing which values are valid, which boundaries matter, which outputs are truly right under the rules, and how errors must be expressed. When inputs are stable and free of hidden side effects, tests become clear comparisons between **an intentionally chosen input** and **an expected output explainable independently of the implementation**.

To build a strong suite, combine **hand-calculated examples, equivalence partitioning, boundary checks, exceptions/invariants, non-mutation checks, property-based testing, and algebraic laws**. Use JUnit parameterized tests to reduce duplication without losing each case's meaning. Never mistake high coverage, many random cases, or a single passing parallel run for absolute proof of correctness.

In pragmatic Functional Programming design, the **functional core** holds transformations testable by values, while the **imperative shell** handles I/O, synchronization, and commits and must be integration-tested against its contract. That separation makes business logic both **easier to reason about** and **quicker to expose discrepancies** whenever requirements or implementations change.
