# Benefits for reasoning, reuse, and testing

A **pure function** is not merely a syntactic choice in functional programming. It is a design approach that lets us **understand a computation without tracing the entire application state**, **reuse the same rule across multiple contexts**, and **test with clear input/output data**.

Imagine a function calculating shipping fees. If it silently reads the clock, queries a database, checks a global configuration variable, and writes to order history, a maintainer must understand many things to answer: "Why does this order have a 20,000 VND fee?". If data fetching is separated from calculation and needed values are passed as parameters, the answer may depend solely on the **cart** and **fee policy**.

This lesson belongs to the **Purity** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. The goal is applying pure-function thinking and immutable data to reason about, compose, and test the business core. Examples are written in **Java 17**, yet the principles apply across many languages and software design styles.

## 1. Learning objectives

After this lesson, you will be able to:

- State the three main benefits of pure functions: **local reasoning**, **reuse under value semantics**, and **independent testing**.
- Use **referential transparency** to explain why a pure expression can be replaced with its corresponding value within an appropriate contract scope.
- Distinguish **pure functions** from functions merely returning stable results, thread-safe methods, idempotent operations, or callbacks written with lambdas.
- Design immutable data types, pass input dependencies explicitly, and separate the **functional core** from the **imperative shell**.
- Reuse a business calculation across HTTP APIs, batch jobs, CLI tools, and test suites without duplicating rules.
- Write JUnit 5 tests for standard examples, edge cases, arithmetic exceptions, and metamorphic relations across multiple runs.
- Recognize the limits of purity: **it does not automatically guarantee business correctness, performance, resource bounds, concurrency safety, or algebraic laws outside valid domains**.

## 2. Recap: necessary conditions for a pure function

In the standard value model, a function is considered pure when:

1. **The output is determined by the modeled input values.** Given identical valid inputs, it yields the same result under the contract.
2. **There are no side effects observable outside the computation scope.** It does not arbitrarily mutate shared state, write files, call the network, alter inputs, or consume a hidden stateful source that alters behavior.

Example:

```java
static long lineAmount(long unitPriceVnd, int quantity) {
    return Math.multiplyExact(unitPriceVnd, (long) quantity);
}
```

This is a computation from two values. If the input domain requires non-negative price and positive quantity, enforce those invariants at the boundary or inside data types. `Math.multiplyExact` makes overflow surface as `ArithmeticException` instead of silently returning a wrong result.

Conversely:

```java
static long lineAmountAndLog(long unitPriceVnd, int quantity) {
    long amount = Math.multiplyExact(
            unitPriceVnd, (long) quantity
    );

    System.out.println("Computed " + amount);
    return amount;
}
```

Both methods may return **the same monetary amount**, yet the second also writes to stdout. If its call is replaced with the computed monetary value, the log line disappears.

Another case:

```java
static long amountFromCatalog(String sku, int quantity) {
    long price = repository.findPrice(sku);
    return Math.multiplyExact(price, (long) quantity);
}
```

This is **sketch code** using an application-provided `repository`. The method depends on external state: for the same `sku` and `quantity`, catalog prices can change, and the query can also fail. It is not a pure computation from two Java parameters alone.

### 2.1. Purity is about behavior, not syntax

| Observable sign | Enough to claim pure? | Why? |
| --- | --- | --- |
| Two calls return the same value | **No** | Could still log, update counters, or read state that happened not to change |
| Method uses `static` | **No** | `static` methods can still read/write global variables |
| Method uses lambdas or Streams | **No** | Callbacks can perform I/O or mutate state |
| All fields are `final` | **No** | Referenced objects can still be mutable |
| Method uses loops and local variables | **Does not negate purity** | Non-leaking local mutation can be merely an implementation detail |
| Inputs/outputs are immutable values, no effects | **Favorable design condition** | Easier to uphold contracts and reason about |
| Method has passing unit tests | **No** | Tests cover only the behaviors actually checked |

We will not repeat all side-effect theory; the focus of this lesson is **the design and testing benefits gained when this contract is upheld**.

## 3. First benefit: local reasoning

**Local reasoning** is the ability to understand a computation from its **contract, inputs, and function body** without opening every other service, global variable, or execution thread.

Example:

```java
static boolean qualifiesForFreeShipping(
        long subtotalVnd,
        long thresholdVnd
) {
    return subtotalVnd >= thresholdVnd;
}
```

We can answer immediately:

- For `subtotalVnd = 300_000`, `thresholdVnd = 300_000`, the result is `true`.
- Call order across HTTP requests, batch jobs, or unit tests does not affect the comparison.
- No database or clock mock is needed to understand the output.

Local reasoning reduces **mental context load** when reading and editing code. The more hidden dependencies exist, the more external states a developer must track simultaneously.

### 3.1. How does the number of states to consider change?

Compare two designs:

```text
Design A:
calculateShipping(cart)
    ├── reads GLOBAL_POLICY
    ├── reads CURRENT_USER
    ├── calls database for prices
    ├── checks Clock.now()
    ├── writes audit log
    └── returns shipping fee

Design B:
calculateShipping(pricedCart, shippingPolicy)
    └── computes from two validated values
```

With Design A, when the output is wrong we must inspect configuration, login session, database, time, and logging. With Design B, the computation has **fewer logical variables**; integration bugs are investigated separately in the adapters supplying inputs.

This does not mean system B **has no I/O**. I/O still occurs, yet in clearly accountable places. The core creates no extra dependencies of its own.

### 3.2. Referential transparency and substitution

With a pure function:

```java
static int square(int value) {
    return value * value;
}

int total = square(4) + square(5);
```

In a numeric domain free of overflow confusion:

```text
square(4) + square(5)
= 16 + 25
= 41
```

We replace calls with **values** without losing logs, changing counters, or dropping an interaction with another system.

That is the intuition behind *referential transparency*: replacing an expression with its corresponding value **does not alter observable behavior** in the defined context.

Conversely:

```java
static int squareWithAudit(int value) {
    System.out.println("square(" + value + ")");
    return value * value;
}
```

`squareWithAudit(4) + squareWithAudit(5)` still yields the arithmetic value `41`, yet replacing the calls with constants removes two stdout records. Thus **equal final values are not enough** to conclude substitution preserves behavior.

### 3.3. Formula-based reasoning and invariants

A pure function enables justified step-by-step reasoning:

```java
static long shippingFee(
        long subtotalVnd,
        long freeShippingFromVnd,
        long normalFeeVnd
) {
    return subtotalVnd >= freeShippingFromVnd
            ? 0L
            : normalFeeVnd;
}
```

If inputs satisfy:

```text
subtotalVnd >= 0
freeShippingFromVnd >= 0
normalFeeVnd >= 0
```

we can deduce invariants:

- `shippingFee(...) >= 0`.
- Result belongs solely to `{0, normalFeeVnd}`.
- When `subtotalVnd >= freeShippingFromVnd`, the fee is `0`.
- If `normalFeeVnd` changes while the subtotal already meets the threshold, the result remains `0`.

These are useful statements for writing tests or proving design correctness. A method mixing I/O and mutable state struggles to yield such clean guarantees.

## 4. Reasoning aids refactoring, not automatic business correctness

Suppose there are two ways to sum line items:

```java
static long subtotalLoop(List<Line> lines) {
    long total = 0L;

    for (Line line : lines) {
        total = Math.addExact(
                total,
                Math.multiplyExact(
                        line.unitPriceVnd(),
                        (long) line.quantity()
                )
        );
    }

    return total;
}
```

```java
static long subtotalStream(List<Line> lines) {
    return lines.stream()
            .mapToLong(line -> Math.multiplyExact(
                    line.unitPriceVnd(),
                    (long) line.quantity()
            ))
            .reduce(0L, Math::addExact);
}
```

These snippets illustrate algorithms using `Line`, a value type defined in the complete example below. Given a stable list and lines with non-negative prices and positive quantities, both express the same calculation.

Benefits of purity:

1. We can evaluate the computation via values without worrying about callbacks losing or duplicating transactions.
2. We can refactor a `for` loop into a `Stream` pipeline without preserving side-effect ordering.
3. We can test both implementations against the same datasets.
4. We can verify aggregation rules, provided additions do not overflow and inputs are valid.

Yet **pure does not imply correct**. If the business specifies free shipping when the **post-discount total** reaches the threshold yet the function checks the **pre-discount total**, the function remains pure yet **violates policy**.

Similarly, an overflowing multiplication or wrong rounding rule can be computed completely deterministically. Purity makes bugs easier to isolate; it **does not replace requirements analysis**.

## 5. Second benefit: reuse decoupled from execution environment

A business rule should be reused wherever callers share **the same data meaning and policy**:

- An HTTP API quoting prices for users.
- A batch job generating end-of-day reports.
- A CLI tool for inspecting data.
- A simulated calculation inside a unit test.
- Another background service or application sharing the same domain library.

If the calculation reads `HttpServletRequest`, Spring context, repositories, or system time itself, reuse becomes tightly tied to the runtime environment.

If the signature only takes validated values and returns a result:

```java
Quote quote(Basket basket, ShippingPolicy policy);
```

then the core **does not need to know who calls it**.

### 5.1. Reuse under data contracts

Visualize the entry paths:

```mermaid
flowchart TD
    A["HTTP Controller"] --> B["Prepare Basket and Policy"]
    C["Batch Job"] --> B
    D["CLI / Test"] --> B
    B --> E["Pure core: quote(Basket, Policy)"]
    E --> F["Immutable Quote"]
    F --> G["HTTP JSON"]
    F --> H["Report"]
    F --> I["Assertions"]
```

Three contexts differ in I/O, protocols, and permissions, yet invoke **the exact same calculation rule**. When policy changes, logic is updated in one place and the domain test suite re-runs.

### 5.2. Reuse does not mean abstracting every difference

A design mistake is turning a small rule into an over-generalized framework:

```java
interface UniversalPriceEngine<
        A, B, C, D, E, F, G, H
> {
    // Too many type parameters and unnecessary strategies.
}
```

That is unnecessary to reap the benefits of pure functions. A method with a clear business name taking `Basket` and `ShippingPolicy` is usually far easier to understand than a chain of `Function<Object,Object>`.

**Abstraction level must match actual variation needed.** Use generics, interfaces, or higher-order functions when multiple transformations genuinely share a pattern, not merely to make code look "functional".

## 6. Composing small, meaningful functions

A larger computation is often decomposed into smaller ones:

```text
Basket
  ├── subtotal(Basket) → long
  ├── shippingFee(subtotal, Policy) → long
  └── quote(Basket, Policy) → Quote
```

Suppose:

```java
static long subtotal(Basket basket) { /* ... */ }

static long shippingFee(
        long subtotalVnd,
        ShippingPolicy policy
) { /* ... */ }

static Quote quote(
        Basket basket,
        ShippingPolicy policy
) {
    long base = subtotal(basket);
    long fee = shippingFee(base, policy);
    return new Quote(base, fee, Math.addExact(base, fee));
}
```

This is an illustrative outline; the next section gives a complete Java 17 program.

When each step is pure, we can test individually:

- `subtotal` verifies per-line calculation.
- `shippingFee` verifies the free-shipping threshold.
- `quote` verifies combining the amounts.

There is no need to mock `subtotal` to test `shippingFee`; both functions compute solely with values. Composability lets us **split responsibilities without breaking connected logic**.

### 6.1. Higher-order functions and parameterized rules

Collection-processing rules can be expressed with `Predicate`:

```java
import java.util.List;
import java.util.function.Predicate;

static <T> List<T> select(
        List<T> source,
        Predicate<? super T> rule
) {
    return source.stream().filter(rule).toList();
}
```

Used with a domain data type:

```java
record Product(String sku, long priceVnd) {}

Predicate<Product> affordable =
        product -> product.priceVnd() <= 200_000L;

List<Product> selected = select(products, affordable);
```

This snippet assumes a `products` variable available in the calling scope.

`select` can be considered pure **when the input is not mutated during traversal and the predicate has no side effects**. Passing a callback that writes to a database or increments a shared counter forfeits this benefit.

**Higher-order functions do not automatically guarantee purity.** Purity of a composition depends on the purity of **the components passed in** and data ownership.

## 7. Complete Java 17 example: pure quote rules

This is a self-contained model requiring no Spring, database, or HTTP. Illustrative policy:

- The basket contains at least one line with a valid SKU, non-negative VND unit price, and positive quantity.
- Subtotal equals the sum of `unitPrice × quantity`.
- If subtotal reaches **300,000 VND**, shipping fee is `0`; if lower, fee is **20,000 VND**.
- Quote total equals subtotal plus shipping fee.
- Detect `long` overflow using `Exact` arithmetic.
- Calculation functions do not log, query prices, or mutate the original basket.

Save as `QuoteRulesDemo.java` and run with Java 17+:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class QuoteRulesDemo {

    private QuoteRulesDemo() {}

    // Input value: immutable String + primitives.
    public record Line(
            String sku,
            long unitPriceVnd,
            int quantity
    ) {
        public Line {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    unitPriceVnd < 0L ||
                    quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid order line"
                );
            }
        }
    }

    // Boundary defense so caller's mutable List is not retained.
    public record Basket(List<Line> lines) {
        public Basket {
            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines);

            if (lines.isEmpty()) {
                throw new IllegalArgumentException(
                        "Basket must not be empty"
                );
            }
        }
    }

    // Policy passed explicitly; does not read global config.
    public record ShippingPolicy(
            long freeShippingFromVnd,
            long normalFeeVnd
    ) {
        public ShippingPolicy {
            if (freeShippingFromVnd < 0L ||
                    normalFeeVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid shipping policy"
                );
            }
        }
    }

    public record Quote(
            long subtotalVnd,
            long shippingFeeVnd,
            long totalVnd
    ) {}

    // Pure function from Basket -> long.
    public static long subtotal(Basket basket) {
        Objects.requireNonNull(basket, "basket");

        return basket.lines().stream()
                .mapToLong(line -> Math.multiplyExact(
                        line.unitPriceVnd(),
                        (long) line.quantity()
                ))
                .reduce(0L, Math::addExact);
    }

    // Pure function from (subtotal, policy) -> shipping fee.
    public static long shippingFee(
            long subtotalVnd,
            ShippingPolicy policy
    ) {
        Objects.requireNonNull(policy, "policy");

        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException(
                    "Subtotal must be non-negative"
            );
        }

        return subtotalVnd >= policy.freeShippingFromVnd()
                ? 0L
                : policy.normalFeeVnd();
    }

    // Composing pure computations.
    public static Quote quote(
            Basket basket,
            ShippingPolicy policy
    ) {
        long base = subtotal(basket);
        long fee = shippingFee(base, policy);

        return new Quote(
                base,
                fee,
                Math.addExact(base, fee)
        );
    }

    public static void main(String[] args) {
        ShippingPolicy policy =
                new ShippingPolicy(300_000L, 20_000L);

        Basket basket = new Basket(List.of(
                new Line("BOOK", 100_000L, 2),
                new Line("PEN", 40_000L, 1)
        ));

        Quote first = quote(basket, policy);
        Quote second = quote(basket, policy);

        System.out.println(first);
        // Quote[subtotalVnd=240000,
        //       shippingFeeVnd=20000, totalVnd=260000]

        System.out.println(first.equals(second)); // true

        // Same computation on a new dataset.
        List<Line> extended = new ArrayList<>(basket.lines());
        extended.add(new Line("BAG", 70_000L, 1));

        Quote larger = quote(new Basket(extended), policy);
        System.out.println(larger);
        // Quote[subtotalVnd=310000,
        //       shippingFeeVnd=0, totalVnd=310000]

        // Original Basket unchanged.
        System.out.println(quote(basket, policy).equals(first));
        // true
    }
}
```

### 7.1. Analyzing the values

| Case | Subtotal | Shipping fee | Total |
| --- | ---: | ---: | ---: |
| Two BOOKs, one PEN | 240,000 VND | 20,000 VND | 260,000 VND |
| Add one BAG priced 70,000 VND | 310,000 VND | 0 VND | 310,000 VND |
| Exactly at 300,000 VND threshold | 300,000 VND | 0 VND | 300,000 VND |

These values are determined by line items and policy. The function needs no repository to look up SKUs, no clock read, and sends no notifications.

### 7.2. Why use records and copying?

`Line` and `ShippingPolicy` hold only `String` and primitives, making them easy to treat as immutable values.

`Basket` accepts a `List<Line>` that could originate from a mutable `ArrayList`. The constructor uses `List.copyOf` to decouple **list structure** from the caller. Consequently:

```java
List<QuoteRulesDemo.Line> source = new ArrayList<>();

source.add(new QuoteRulesDemo.Line("A", 100_000L, 1));

QuoteRulesDemo.Basket basket =
        new QuoteRulesDemo.Basket(source);

source.add(new QuoteRulesDemo.Line("B", 20_000L, 1));

System.out.println(basket.lines().size()); // 1
```

If `Line` held a `byte[]` or another mutable object, `List.copyOf` **would not deep-copy** those objects. This is why immutability must be examined at **every level of the data model**.

### 7.3. Limitations of the example model

The model calculates only **subtotal and shipping**. It omits discounts, taxes, exchange rates, time-locked prices, regional fees, or complex rounding.

Real applications must establish trusted price sources, monetary domains, rounding policies, and error handling. `Math.addExact`/`multiplyExact` catch overflow, yet cannot fix bad inputs or incomplete business policies.

A function pure **relative to an example specification** is not automatically a production-ready quoting engine.

## 8. The same function reused across multiple contexts

Suppose the application has ports:

```java
interface Catalog {
    long priceFor(String sku);
}

interface AuditLog {
    void recordQuote(String orderId, QuoteRulesDemo.Quote quote);
}
```

These interfaces are **application-defined APIs**, not built-in Java or Spring components. They represent price-lookup and history-recording effects.

A use case may execute these steps:

```text
HTTP input ───► lookup prices via Catalog
            ──► build immutable Basket
            ──► QuoteRulesDemo.quote(...)
            ──► write AuditLog and return HTTP response

Batch rows ───► lookup prices via Catalog
            ──► build immutable Basket
            ──► QuoteRulesDemo.quote(...)
            ──► save report

Unit test ────► build Basket/Policy directly
            ──► QuoteRulesDemo.quote(...)
            ──► assert
```

**The quote calculation does not change across contexts.** Differences in inputs, protocols, and storage stay in outer adapters.

If one day the in-memory catalog is replaced with JDBC or REST, `quote` needs no knowledge of which database driver is used. If an HTTP controller is replaced with a batch job, the core remains untouched.

### 8.1. Reuse limits business-rule drift

If three places implement three separate fee functions:

```text
HTTP: free when subtotal >= 300000
Batch: free when subtotal > 300000
CLI: free when subtotal >= 250000
```

they will disagree on boundary cases.

Reusing **one function with a clear name and contract** reduces rule drift across flows. Still, sharing a common module also demands version management and API compatibility; it does not automatically guarantee every deployment runs the same code version.

### 8.2. Separating "data ownership" from "resource ownership"

- `Basket` and `ShippingPolicy` are data; calling code can construct and pass them.
- `Catalog` and `AuditLog` are adapters; external components manage connections, transactions, and lifecycles.
- `QuoteRulesDemo.quote` owns no connections, transactions, threads, or files.

This makes pure functions portable while resources are closed where responsibilities are explicit.

## 9. Third benefit: direct testing without booting the whole system

A pure function has **clear inputs and clear outputs**, so unit tests typically consist of:

```text
Arrange: construct immutable data
Act:     call function
Assert:  compare result or expected error
```

No need to boot Spring, connect to a database, fake a clock, or mock an HTTP client if those dependencies **are not in the calculation**.

For `QuoteRulesDemo`, a first test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class QuoteExampleTest {

    @Test
    void quotesSmallBasket() {
        var basket = new QuoteRulesDemo.Basket(List.of(
                new QuoteRulesDemo.Line("BOOK", 100_000L, 2),
                new QuoteRulesDemo.Line("PEN", 40_000L, 1)
        ));

        var policy =
                new QuoteRulesDemo.ShippingPolicy(
                        300_000L, 20_000L
                );

        assertEquals(
                new QuoteRulesDemo.Quote(
                        240_000L, 20_000L, 260_000L
                ),
                QuoteRulesDemo.quote(basket, policy)
        );
    }
}
```

A test expressing policy is far easier to read than one configuring a servlet container and multiple mock services just to verify addition.

### 9.1. Pure code makes tests less order-dependent

With pure functions, case A's result does not depend on whether case B ran before it. We can:

- Run individual tests in isolation.
- Shuffle test execution order.
- Run cases in parallel if the test framework and fixtures support it.
- Generate seeded test datasets.
- Shrink failing inputs and reproduce them on another machine.

The condition is that **tests themselves do not share mutable state**. A test suite sharing a mutable static variable can still be flaky even if the tested method is pure.

### 9.2. Mock-free unit tests do not eliminate integration tests

Pure cores verify only computation. Applications still need tests verifying:

- Catalog or repository queries are accurate.
- JSON/HTTP parsing and responses are valid.
- Configuration policies load properly.
- Transactions and events have proper boundaries.
- I/O failures are classified appropriately.
- Data conversions across layers lose no information.

A practical strategy is **many unit tests for the core**, plus **integration tests at boundaries with real effects**. Never skip integration tests merely because domain functions are pure.

## 10. Testing edge cases and error contracts

Pure functions typically have branches easily tested with boundary data.

With `ShippingPolicy(300_000, 20_000)`:

| Subtotal | Fee result | Why |
| ---: | ---: | --- |
| 0 | 20,000 | Below threshold; `shippingFee` accepts 0 |
| 299,999 | 20,000 | Strictly below threshold |
| 300,000 | 0 | Exact threshold qualifies for free shipping |
| 300,001 | 0 | Above threshold |
| -1 | `IllegalArgumentException` | Negative subtotal rejected |

This is a **decision table** that maps directly to parameterized tests if the project uses JUnit Jupiter.

Example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingPolicyTest {

    private static final QuoteRulesDemo.ShippingPolicy POLICY =
            new QuoteRulesDemo.ShippingPolicy(
                    300_000L, 20_000L
            );

    @ParameterizedTest
    @CsvSource({
            "0, 20000",
            "299999, 20000",
            "300000, 0",
            "300001, 0"
    })
    void shippingMatchesThreshold(
            long subtotal,
            long expectedFee
    ) {
        assertEquals(
                expectedFee,
                QuoteRulesDemo.shippingFee(subtotal, POLICY)
        );
    }
}
```

A pure function can be tested with abundant datasets because each case only needs **values**, not reconstructing complex service state.

### 10.1. Testing exceptions as part of the contract

When `subtotal` uses `long`, overflow must be handled explicitly:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class OverflowTest {

    @Test
    void detectsAmountOverflow() {
        var basket = new QuoteRulesDemo.Basket(List.of(
                new QuoteRulesDemo.Line(
                        "EXPENSIVE",
                        Long.MAX_VALUE,
                        2
                )
        ));

        assertThrows(
                ArithmeticException.class,
                () -> QuoteRulesDemo.subtotal(basket)
        );
    }
}
```

We are not claiming **any exception proves purity**. We are testing an error path determined by **input data and arithmetic**. If an error comes from a database or network, it belongs to a different boundary.

## 11. Testing relations, not just fixed-answer examples

When a pure function obeys clear mathematical or business rules, we can test **relations across multiple runs** (*metamorphic testing*) or generate many inputs to check invariants (*property-based testing*).

Example `subtotal` with valid lines, non-negative amounts, and no overflow:

### 11.1. Permuting lines does not change subtotal

\[
subtotal(permutation(lines))=subtotal(lines)
\]

Condition: calculation only sums line totals, with no order-dependent rules.

```java
import java.util.ArrayList;
import java.util.Collections;

List<QuoteRulesDemo.Line> source = List.of(
        new QuoteRulesDemo.Line("A", 40_000L, 1),
        new QuoteRulesDemo.Line("B", 20_000L, 3)
);

List<QuoteRulesDemo.Line> reversed = new ArrayList<>(source);
Collections.reverse(reversed);

long first = QuoteRulesDemo.subtotal(
        new QuoteRulesDemo.Basket(source)
);

long second = QuoteRulesDemo.subtotal(
        new QuoteRulesDemo.Basket(reversed)
);

// first == second
```

### 11.2. Adding a zero-price line does not change subtotal

```text
subtotal(lines ++ [Line("FREE", 0, 1)])
    = subtotal(lines)
```

Condition: the function calculates **merchandise subtotal** only, without per-line fees or unique-SKU constraints.

### 11.3. Splitting one line into two lines

For `quantity >= 2`:

```text
Line(price, quantity)
  is subtotal-equivalent to
Line(price, quantity - 1) + Line(price, 1)
```

This relation helps catch bugs in quantity multiplication or fixed per-line additions.

### 11.4. Do not apply invalid laws to the whole Quote

For `quote` with threshold-based shipping:

```text
quote(lines ++ lines)
    does NOT necessarily equal 2 * quote(lines)
```

Cause: **shipping applies per basket**, not per line. Doubling the basket can cross the free-shipping threshold. A relation valid for `subtotal` need not hold for `totalVnd`.

**Purity makes rules easy to test, yet does not invent valid rules by itself.** Relations must come from the business contract.

## 12. Complete JUnit 5 suite: testing values, immutability, and relations

The tests below use `QuoteRulesDemo.java` directly. Save in `QuoteRulesDemoTest.java` under test sources with JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import org.junit.jupiter.api.Test;

class QuoteRulesDemoTest {

    private static final QuoteRulesDemo.ShippingPolicy POLICY =
            new QuoteRulesDemo.ShippingPolicy(
                    300_000L, 20_000L
            );

    private static QuoteRulesDemo.Basket basket(
            QuoteRulesDemo.Line... lines
    ) {
        return new QuoteRulesDemo.Basket(List.of(lines));
    }

    @Test
    void givesExpectedQuote() {
        var input = basket(
                new QuoteRulesDemo.Line("BOOK", 100_000L, 2),
                new QuoteRulesDemo.Line("PEN", 40_000L, 1)
        );

        assertEquals(
                new QuoteRulesDemo.Quote(
                        240_000L, 20_000L, 260_000L
                ),
                QuoteRulesDemo.quote(input, POLICY)
        );
    }

    @Test
    void freeShippingIncludesExactThreshold() {
        var input = basket(
                new QuoteRulesDemo.Line("A", 300_000L, 1)
        );

        assertEquals(
                0L,
                QuoteRulesDemo.quote(input, POLICY)
                        .shippingFeeVnd()
        );
    }

    @Test
    void sameValuesProduceSameResult() {
        var input = basket(
                new QuoteRulesDemo.Line("A", 10_000L, 3)
        );

        var first = QuoteRulesDemo.quote(input, POLICY);
        var second = QuoteRulesDemo.quote(input, POLICY);

        assertEquals(first, second);
    }

    @Test
    void basketDefendsAgainstCallerMutations() {
        List<QuoteRulesDemo.Line> mutable = new ArrayList<>();
        mutable.add(new QuoteRulesDemo.Line("A", 50_000L, 1));

        var snapshot = new QuoteRulesDemo.Basket(mutable);
        var before = QuoteRulesDemo.quote(snapshot, POLICY);

        mutable.add(new QuoteRulesDemo.Line("B", 20_000L, 1));

        assertEquals(
                before,
                QuoteRulesDemo.quote(snapshot, POLICY)
        );

        assertEquals(1, snapshot.lines().size());
    }

    @Test
    void reorderingLinesDoesNotChangeSubtotal() {
        List<QuoteRulesDemo.Line> lines = List.of(
                new QuoteRulesDemo.Line("A", 40_000L, 1),
                new QuoteRulesDemo.Line("B", 20_000L, 3),
                new QuoteRulesDemo.Line("C", 5_000L, 2)
        );

        List<QuoteRulesDemo.Line> reversed =
                new ArrayList<>(lines);
        Collections.reverse(reversed);

        assertEquals(
                QuoteRulesDemo.subtotal(
                        new QuoteRulesDemo.Basket(lines)
                ),
                QuoteRulesDemo.subtotal(
                        new QuoteRulesDemo.Basket(reversed)
                )
        );
    }

    @Test
    void addingZeroPriceLineDoesNotChangeQuote() {
        var original = basket(
                new QuoteRulesDemo.Line("A", 100_000L, 2)
        );

        var extended = basket(
                new QuoteRulesDemo.Line("A", 100_000L, 2),
                new QuoteRulesDemo.Line("FREE", 0L, 1)
        );

        assertEquals(
                QuoteRulesDemo.quote(original, POLICY),
                QuoteRulesDemo.quote(extended, POLICY)
        );
    }

    @Test
    void overflowFailsExplicitly() {
        var input = basket(
                new QuoteRulesDemo.Line(
                        "BIG", Long.MAX_VALUE, 2
                )
        );

        assertThrows(
                ArithmeticException.class,
                () -> QuoteRulesDemo.quote(input, POLICY)
        );
    }

    @Test
    void rejectsEmptyBasket() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new QuoteRulesDemo.Basket(List.of())
        );
    }
}
```

These tests illustrate three levels:

- **Example test:** concrete sum `240_000 + 20_000 = 260_000`.
- **Boundary test:** exact threshold gets free shipping; empty basket rejected.
- **Relation test:** reversing line order or adding a zero-price line leaves calculation unchanged per contract.

**Important:** `sameValuesProduceSameResult` only proves two calls in the test return equal values; **it does not by itself prove the function is pure**. Combine with code inspection, data-ownership review, and effect checks.

## 13. Why do pure-function tests uncover and reproduce bugs easily?

In a function without external state, a counterexample can be described as:

```text
Policy = (freeShippingFrom=300000, normalFee=20000)
Basket = [
  Line("A", 299999, 1)
]

Actual = Quote(..., shippingFee=0, ...)
Expected = Quote(..., shippingFee=20000, ...)
```

Only **values** are needed to reproduce it. There is no need to know which records existed in the repository, thread scheduling, or what prior users did.

A test for a system with hidden effects may require:

```text
User session + DB state + cache + time zone
+ request order + feature flags + scheduler timing
```

Separating core and shell **puts hard-to-reproduce integration concerns in proper integration tests**, while calculation logic is exercised frequently by fast, highly repeatable unit tests.

### 13.1. Shrinking counterexamples

If a 1,000-line basket triggers a bug, we can try:

1. Removing half the lines while preserving the failure.
2. Reducing line quantities.
3. Simplifying monetary numbers.
4. Keeping the smallest basket still violating the contract.

This is the idea of **shrinking** in property-based testing. Pure functions help because re-running with shrunk inputs **does not mutate databases or business counters**.

Still, when generating data, preserve preconditions: non-negative prices, positive quantities, non-empty lists, and avoiding overflow if rules apply only in the non-overflowing domain.

## 14. Test doubles have a place, yet do not replace design

For a service that both fetches prices and calculates totals:

```java
class QuoteService {
    Quote quote(String orderId) {
        Order order = repository.load(orderId);
        // ... calculate from stored prices...
        return result;
    }
}
```

The types here merely illustrate a repository-backed use case. To test it, we may need to fake/mock `repository`. That makes sense at an **integration boundary** or **application service**.

Yet if we want to test **fee calculation rules**, tests should not be forced to mock repository calls. Separate:

```java
Quote quote(Basket basket, ShippingPolicy policy);
```

and test the data directly.

### 14.1. Recommended testing structure

| Test scope | Main subject | Need Spring/DB/network? |
| --- | --- | --- |
| Pure core unit tests | `subtotal`, `shippingFee`, `quote` | **No** |
| Application service unit tests | Coordinating adapters and core | Fake/stub ports suffice in many cases |
| Repository integration tests | Queries, mapping, transactions | Usually needs appropriate infrastructure |
| HTTP/component tests | Serialization, validation, error codes | Needs adapter environment or test slice |
| End-to-end tests | Complete application flow | Needs sufficiently representative components |

Do not judge test quality by **mock count** or **configuration lines**. Each test should verify a contract at the right abstraction level.

## 15. Pure functions and memoization: reusing computation results

If a pure function depends solely on input values, **caching results by input key** can preserve value semantics.

Example:

```java
static long square(int n) {
    return (long) n * n;
}
```

A cache:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class SquareMemo {
    private final ConcurrentMap<Integer, Long> cache =
            new ConcurrentHashMap<>();

    long square(int value) {
        return cache.computeIfAbsent(
                value,
                n -> (long) n * n
        );
    }
}
```

By result semantics, `square(5)` is `25` whether computed directly or retrieved from cache. Yet distinguish:

- **Underlying computation `n → n²`** is pure.
- **Cache** has internal mutable state and heap/GC cost; it is result-equivalent only if cache state neither alters value contracts nor leaks.
- If the cache is shared, thread safety and lifecycle still matter.
- If the underlying function reads clocks or databases, caching keeps stale data alive longer; it **never makes the underlying function pure**.

Use memoization when computation is genuinely expensive, inputs have stable keys, and measured benefits outweigh storage costs. Do not add caches to every function merely because it is pure.

### 15.1. Reusing values does not mean every call can be eliminated

Under the value model, pure computations can be recomputed, reordered, or memoized without altering output meaning. Yet real Java has **exceptions, resources, and performance**, so optimizations must preserve the system's observable conditions.

For example, `Math.addExact` can throw on overflow. Reordering operations must preserve equivalent error paths and arithmetic contracts over permitted domains. Never assume all Java numeric expressions obey all algebraic laws of unbounded integers.

## 16. Pure functions and parallel processing

Another major benefit is reducing **contention over shared mutable state**.

With pure transformations:

```java
List<Integer> values = List.of(1, 2, 3, 4, 5);

List<Integer> doubled = values.parallelStream()
        .map(n -> n * 2)
        .toList();

System.out.println(doubled); // [2, 4, 6, 8, 10]
```

Because `map(n -> n * 2)` alters no external variables and the source `List` has encounter order, computing elements across workers does not change **result list values** since `toList()` preserves encounter order.

Conversely:

```java
List<Integer> result = new ArrayList<>();

// Unsafe: multiple callbacks mutate ArrayList.
// values.parallelStream().forEach(
//         n -> result.add(n * 2)
// );
```

This is a side effect on shared mutable state. Results may lose elements, misorder items, or fail due to race conditions.

**Yet purity does not guarantee parallel runs are always faster.** Data size, splitting/merging overhead, worker count, memory, and reduction properties all matter.

### 16.1. Associativity of reduction still matters

`Stream.reduce` requires combining operations meeting specific algebraic conditions for results to be independent of partitioning.

With **non-overflowing** numbers:

```java
long sum = values.parallelStream()
        .mapToLong(Integer::longValue)
        .reduce(0L, Long::sum);
```

Integer addition has identity `0` and associativity under appropriate numeric models. Subtraction or order-sensitive concatenation cannot be dropped in arbitrarily while expecting identical results.

With `double`, different addition orderings can produce slight rounding differences. Hence **pure callbacks are a helpful condition**, not the entire condition for bit-identical parallel reductions.

## 17. Benefits for debugging and maintenance

Isolating pure functions helps pinpoint root causes:

```mermaid
flowchart TD
    A["Wrong quote"] --> B{"Are input prices/pricing policy right?"}
    B -->|No| C["Check adapters, config, data sources"]
    B -->|Yes| D["Re-run pure core with recorded inputs"]
    D --> E{"Does pure core obey contract?"}
    E -->|No| F["Fix rule and add counterexample test"]
    E -->|Yes| G["Check mapping/display and external effects"]
```

When you have reproducible inputs, you do not always need to reconstruct the entire failing environment to fix logic. In bug reports, a **non-sensitive data snapshot** or anonymized values can be saved to replay the issue.

Still, never dump raw user secrets or private pricing into test cases or bug trackers; reproduction data must respect data-protection policies.

### 17.1. Passing dependencies stabilizes tests

A time-based rule:

```java
static boolean stillValid(
        java.time.Instant expiresAt,
        java.time.Instant checkedAt
) {
    return checkedAt.isBefore(expiresAt);
}
```

Tests can build two fixed `Instant`s and test the boundary. If the function calls `Instant.now()` inside, test outcomes depend on execution time and turn flaky near expiration.

Similarly, for testing random choices, **pass generated values or explicit seeds/random models** at boundaries rather than calling `Math.random()` inside business logic.

### 17.2. Regression tests for pure functions are cheap

A bug reproduced via an `(input, expected)` pair can be saved directly as a regression test. When refactoring, tests run directly against those inputs.

The benefit stands out in integration-heavy systems: growing numbers of business rules need not cause an explosion of full-database tests.

In return, **key integration flows** still require separate tests; if HTTP-to-`Basket` mapping is broken, `quote` unit tests will not catch it.

## 18. Trade-offs that must not be ignored

Writing pure functions does not mean every architecture should split into hundreds of tiny methods.

### 18.1. Passing too many parameters

A method with dozens of primitive parameters:

```java
calculate(a, b, c, d, e, f, g, h, i);
```

becomes error-prone to call even with no side effects.

Group **related business concepts** into value types:

```java
record ShippingPolicy(
        long freeShippingFromVnd,
        long normalFeeVnd
) {}
```

Do not turn every parameter group into an elaborate configuration framework; use records when fields genuinely form **a meaningful unit**.

### 18.2. Copying and allocation carry costs

`List.copyOf` and immutable structures simplify ownership, yet can add copying/reference and memory overhead. For huge datasets, consider snapshot strategies, *persistent data structures*, pagination, or streaming.

Never trade correctness for speed by returning a shared mutable list without clearly specifying who may mutate it. Measure and optimize at controlled boundaries.

### 18.3. Not every side effect can be eliminated

Real programs still need:

- Reading files, databases, and APIs.
- Writing data and sending notifications.
- Reading time and random sources.
- Coordinating transactions, threads, and resource cleanup.

The goal is **not "zero I/O in the whole application"**, but **explicit side effects managed at proper boundaries**.

### 18.4. Pure functions can still be partial or non-terminating

A pure recursive function can overflow the call stack. A pure algorithm can have terrible time complexity. A pure calculation can return wrong results due to buggy policy or numeric overflow.

When choosing a design, evaluate independently:

| Criterion | Question |
| --- | --- |
| **Purity** | Are there side effects or hidden inputs? |
| **Correctness** | Does it match the business specification? |
| **Termination** | Does it finish on the given data domain? |
| **Resource usage** | Are time, stack, heap, and I/O acceptable? |
| **Operability** | Are error reporting, logs, traces, retries, and cleanup placed properly? |
| **Security/privacy** | Is data validated and protected at boundaries? |

Pure functions address **value-based reasoning** best and support the other axes without replacing them.

## 19. Common misunderstandings

**"Pure functions are only for making code look neat."** No. The big value is a contract on inputs/outputs and effects that aids understanding, testing, and reuse.

**"A method returning the same value twice is definitely pure."** No. It can still log, mutate shared variables, or read external config.

**"Pure means no loops or local variables allowed."** Not necessarily. Non-leaking local mutation can preserve pure value semantics.

**"Pure functions do not need any immutable data types."** Possible with strict ownership discipline, yet immutable value types make upholding contracts and avoiding aliasing far easier.

**"Java records are deeply immutable by default."** False. Records can contain mutable arrays or lists; inspect constructors, defensive copies, and element types.

**"Writing logic with lambdas makes callbacks pure."** False. Lambdas can call repositories or mutate state.

**"Reuse requires building a huge generic abstraction."** False. Methods with clear domain names are often reusable without custom frameworks.

**"Unit testing the pure core proves the whole system works."** No. Adapters, databases, HTTP protocols, transactions, and mapping still need testing.

**"Testing twice with the same input and output proves no side effects."** No. External state and hidden dependencies must also be examined.

**"Pure functions automatically run safely and faster in parallel."** No. Mutable sources, reduction operators, coordination overhead, and resource limits still apply.

**"Memoization always makes functions faster."** No. Caches have overhead, memory limits, and invalidation policies; measure actual workloads.

**"Pure functions are always business-correct."** No. A wrong formula can still be pure and deterministic.

**"Having `Math.addExact` makes all money math safe."** No. It catches one overflow mode; pricing, rounding, currencies, and error policies are still needed.

**"Doubling the whole basket doubles the Quote total."** Not if the total includes per-basket fees or free-shipping thresholds; apply only metamorphic relations consistent with the contract.

**"Separating core/shell removes all I/O."** No. I/O moves to the shell; it does not disappear.

## 20. Practice exercises

### Exercise 1 — Distinguishing stability and purity

Given:

```java
static final java.util.concurrent.atomic.AtomicInteger calls =
        new java.util.concurrent.atomic.AtomicInteger();

static int a(int x) {
    return x * 2;
}

static int b(int x) {
    calls.incrementAndGet();
    return x * 2;
}
```

Explain why `a(5)` and `b(5)` both return `10` yet only `a` is a pure candidate. Write a test checking that `calls` changes when calling `b`.

### Exercise 2 — Local reasoning

For `shippingFee(subtotal, policy)`, list all data needed to calculate the fee. If `freeShippingFrom = 300_000` changes to `400_000`, why does the result for a `350_000` cart change without inspecting databases or clocks?

### Exercise 3 — Replacing expressions with values

Compute `square(6) + square(8)`. If `square` is pure, explain why calls can be replaced with the two corresponding numbers. Add logging inside `square` and state what behavior is lost upon substitution.

### Exercise 4 — Dividing responsibilities between core and shell

A Spring method reads an order from a repository, checks current prices, computes shipping, and writes logs. Design:

1. An adapter fetching `Basket` and `ShippingPolicy`.
2. A pure function calculating `Quote`.
3. An application service writing logs and returning the response.
4. Logic tests needing no Spring context.

State which dependencies must not appear in the core.

### Exercise 5 — Reusing across three interfaces

A quoting rule is used by a REST API, a batch report, and a CLI. Design how each prepares inputs, calls the same `QuoteRulesDemo.quote`, and formats outputs differently. Explain the risk if all three copy-paste the fee formula.

### Exercise 6 — Immutability of Basket

Create an `ArrayList<Line>`, pass it to `Basket`'s constructor, then append a line to the original list. Does `Basket.lines()` change? Why is `List.copyOf` insufficient if `Line` contains a mutable object inside?

### Exercise 7 — Boundary testing

Write JUnit 5 tests for `ShippingPolicy(300_000, 20_000)` with subtotals:

- `299_999`.
- `300_000`.
- `300_001`.
- `-1`.

Distinguish value-return paths from error paths. Why can testing only with subtotal `500_000` miss a bug using `>` instead of `>=`?

### Exercise 8 — Metamorphic relations

For `subtotal`, pick two relations:

1. Reversing line order leaves total unchanged.
2. Adding a `0`-priced line leaves total unchanged.

Write code building follow-up inputs and using `assertEquals` to compare two runs. State preconditions preventing overflow and side effects.

### Exercise 9 — Invalid relation with shipping fees

Someone proposes: "If you double the line items, the Quote total also doubles." Construct a cart with subtotal under `300_000` that crosses the threshold when doubled, and compute both sides. Explain why the MR holds for `subtotal` yet fails for `quote.totalVnd`.

### Exercise 10 — Pure core and integration flow testing

Unit tests of `quote` pass, yet users still receive wrong fees because the controller misreads `unitPriceVnd` from JSON. Where is the bug? Design an HTTP-boundary test to add, without altering the already-correct pure function.

### Exercise 11 — Local mutation and thread safety

Compare:

```java
long sumA(List<Long> values) {
    long result = 0;
    for (long x : values) result += x;
    return result;
}

long sumB(List<Long> values) {
    sharedCounter.addAndGet(values.size());
    return values.stream().mapToLong(Long::longValue).sum();
}
```

Assume `sharedCounter` is an `AtomicLong` and the input list is stable. Which operation has an observable side effect? Does `AtomicLong`'s thread-safety make the second pure? To guard against overflow, what arithmetic policy should replace `+=` and `sum()`?

### Exercise 12 — Memoization and external data

Should `square(x)` and `loadPriceFromDatabase(sku)` be cached indefinitely the same way? Explain the difference between **immutability of computed values** and **freshness of external data**; propose cache management if product prices can change.

### Exercise 13 — Finding a small counterexample

A buggy `shippingFee` uses `subtotal > threshold` instead of `>=`. Find the smallest business-meaningful input where the two implementations differ, turn it into a regression test, and explain why one test right at the boundary is worth more than hundreds of random cases far from the threshold.

### Exercise 14 — Purity review

A method on a class with only `final` fields calls `Clock.instant()` and returns an immutable `record`. Analyze:

- Can the output depend on time?
- Does `final` guarantee the method is pure?
- Where should clock reading live?
- What test checks time policy without becoming flaky?

### Self-check question

**Why does purity help reasoning, reuse, and testing, yet fail to guarantee the entire application is correct?**

**Because it makes computations depend solely on explicit input values and removes hidden effects from the core.** We can substitute expressions per contract, reuse the same rules across contexts, and test directly with data. However, specifications can be wrong, adapters can pass bad data, infrastructure can fail, and algorithms can still overflow or exhaust resources.

## 21. Summary

**The core benefit of pure functions is not just shorter code or "looking mathematical".** It transforms how we design and maintain software:

1. **Reasoning:** inputs and effects are explicit, so behavior can be explained locally, substitution applies in valid contexts, and invariants can be checked.
2. **Reuse:** the same rules can be called from HTTP, batch, CLI, or tests without coupling to frameworks, clocks, repositories, or specific resources.
3. **Testing:** clear inputs and outputs enable fast tests, bug reproduction with minimal counterexamples, boundary tests, and multi-run relations.

When applying this in real systems, use **immutable data** at boundaries, pass needed values as **parameters**, keep **side effects in the imperative shell**, and introduce abstractions only when genuine reuse demands them. What matters is not eliminating all application state, but **keeping computations easy to understand, prove, and test under a sufficiently clear contract**.
