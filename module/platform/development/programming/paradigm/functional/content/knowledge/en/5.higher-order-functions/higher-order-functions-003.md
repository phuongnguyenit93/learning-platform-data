# Passing Behavior via Parameters Instead of Fixed Conditional Branches

An order-processing method often starts very simply: if the customer is in the regular tier, calculate one price; if a member, apply a discount rate; if a partner, use another policy. After several business changes, the method can accumulate a long `if/else` or `switch` chain, and multiple places must be edited whenever a new rule appears.

**Higher-order functions** offer an alternative design: **passing calculation behavior as a parameter**. Instead of forcing one function to know every policy type, we separate the **stable workflow** from the **varying rules**. In Java, behavior is represented using lambdas, method references, or objects implementing a *functional interface*.

For example, `quote(cart, discountRule, shippingRule)` can calculate a quote using **a fixed algorithm** while accepting **two flexible policies**. One call can use a 10% discount and free shipping starting at 300,000 VND; another call can use no discount and flat-rate shipping. The calculation core does not need branches listing every customer tier.

This lesson sits in the **Higher-Order Functions** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. It continues the concepts of pure functions, immutable data, function composition, and reasoning about side effects. The objective is to understand **when passing behavior helps, when it merely complicates code, and how to test callback contracts**.

Examples use **Java 17**. Standard APIs such as `Function`, `Predicate`, `Supplier`, `Consumer`, `Comparator`, and custom domain functional interfaces are presented from basics through a complete quoting program.

## 1. Learning Objectives

After this lesson, you can:

- Explain **higher-order functions** and distinguish **passing configuration values** from **passing behavior**.
- Refactor a fixed `if/else` or `switch` branch chain into a callback-accepting function when justified in practice.
- Choose the right `Function<T,R>`, `Predicate<T>`, `Supplier<T>`, `Consumer<T>`, `UnaryOperator<T>`, `BinaryOperator<T>`, or domain-specific interface.
- Pass lambdas, method references, and strategy objects for the same behavioral parameter.
- Understand how `Function.andThen`/`compose` and `Predicate.and`/`or`/`negate` compose rules.
- Evaluate the **purity** of a higher-order function based on the **callbacks actually passed in**, not just its signature.
- Spot traps like **closures capturing mutable references**, hidden side effects, eager fallbacks, and rules depending on external state.
- Design domain-specific interfaces when `Function<Object,Object>` obscures business meaning.
- Test the **stable workflow**, **individual policies**, and the **coordination point between policies**.
- Know when **higher-order functions are unnecessary**: closed branch sets, a short condition, or variants that do not actually exist yet.

## 2. Starting from a Fixed Conditional Branch

Suppose a system has discount modes:

```java
enum DiscountMode {
    NONE,
    MEMBER,
    PARTNER
}

static long discountedSubtotal(
        long subtotalVnd,
        DiscountMode mode
) {
    return switch (mode) {
        case NONE -> subtotalVnd;
        case MEMBER -> subtotalVnd - subtotalVnd / 10;
        case PARTNER -> subtotalVnd - subtotalVnd / 5;
    };
}
```

Current rules:

| Mode | Discount | Total after discount for 200,000 VND |
| --- | ---: | ---: |
| `NONE` | 0% | 200,000 |
| `MEMBER` | 10% | 180,000 |
| `PARTNER` | 20% | 160,000 |

The code is short, readable, and **not automatically wrong**. In fact, if the system strictly allows only three approved modes, a `switch` over an enum can be a good choice.

Problems arise when:

- Every sub-program maintains a different `switch` over the same policies.
- Modes grow continuously by campaign, region, or customer.
- One mode applies only when item quantity exceeds a threshold.
- Combinations appear, such as "member discount + regional shipping fee."
- Unit tests for a general algorithm have to traverse many unrelated branches.

At that point, we want **an algorithm that does not have to know all mode names**.

### 2.1. Adding Branches Is Not Just Adding One Case

A real use case might look like:

```java
// Sketch of a design prone to bloating.
if (customerType == MEMBER) {
    // 10% off
} else if (customerType == PARTNER) {
    // 20% off
} else if (customerType == VIP && holiday) {
    // date-based discount
} else if (customerType == WHOLESALE && quantity >= 10) {
    // volume-based discount
}
```

If shipping fees also have their own branches, the number of execution paths to reason about grows with **policy combinations**. Passing behavior separates **two axes of variation**: discount and shipping, instead of forcing one method to enumerate every combination.

Do not put holiday checks or customer permissions inside a lambda that **reads hidden environment state**. Date/time, region, and customer tier values should be resolved and passed explicitly at the boundary to construct a policy with a deterministic contract.

## 3. What Really Is a Higher-Order Function?

A function is **higher-order** when it:

1. **Accepts one or more functions/behaviors as parameters**, or
2. **Returns a function/behavior for later use**.

Example accepting a function:

```java
import java.util.function.LongUnaryOperator;

static long applyRule(
        long amountVnd,
        LongUnaryOperator rule
) {
    return rule.applyAsLong(amountVnd);
}
```

Invocation:

```java
long unchanged = applyRule(200_000L, x -> x);
long tenPercentOff = applyRule(
        200_000L,
        x -> x - x / 10
);

System.out.println(unchanged);     // 200000
System.out.println(tenPercentOff); // 180000
```

`applyRule` does not know the names `NONE` or `MEMBER`. It receives an **amount-transforming behavior** and invokes it.

Example returning a function:

```java
static LongUnaryOperator percentageDiscount(
        int percent
) {
    if (percent < 0 || percent > 100) {
        throw new IllegalArgumentException(
                "Discount must be between 0 and 100"
        );
    }

    return amount -> {
        if (amount < 0L) {
            throw new IllegalArgumentException(
                    "Amount must not be negative"
            );
        }

        // Illustrative calculation with overflow check.
        java.math.BigInteger discount =
                java.math.BigInteger.valueOf(amount)
                        .multiply(java.math.BigInteger.valueOf(percent))
                        .divide(java.math.BigInteger.valueOf(100));

        long discountVnd = discount.longValueExact();
        return Math.subtractExact(amount, discountVnd);
    };
}
```

Usage:

```java
LongUnaryOperator memberDiscount = percentageDiscount(10);

System.out.println(
        memberDiscount.applyAsLong(200_000L)
); // 180000
```

`percentageDiscount(10)` **creates a behavior with a fixed rate**. `percent` is *captured* by the lambda.

### 3.1. Passing a Function vs. Passing a Value

Two signatures:

```java
long calculate(long amountVnd, int discountPercent);
```

and:

```java
long calculate(
        long amountVnd,
        LongUnaryOperator pricingRule
);
```

address two different levels of variation.

- **Passing a value** fits when every variant uses the **same formula**, differing only in parameters such as percentage rate.
- **Passing behavior** fits when there are **different formulas or decision rules**: percentage off, fixed amount off, volume discount, conditional free shipping, or partner-specific policies.

**Do not promote a number into a callback if only a number is needed.** Passing behavior is useful when the **algorithm of that step itself varies**.

## 4. Diagram: Keep the Workflow, Swap the Policy

```mermaid
flowchart TD
    A["Immutable Basket"] --> B["Calculate subtotal"]
    B --> C["Invoke passed DiscountRule"]
    C --> D["Validate discount range"]
    D --> E["After-discount amount"]
    E --> F["Invoke passed ShippingRule"]
    F --> G["Validate fee"]
    G --> H["Immutable Quote"]
    I["No discount"] -. "Substitute behavior" .-> C
    J["Percentage discount"] -. "Substitute behavior" .-> C
    K["Free above threshold"] -. "Substitute behavior" .-> F
    L["Flat shipping fee"] -. "Substitute behavior" .-> F
```

Benefits:

- The **common processing path** is written only once.
- Different policies can be tested independently.
- Unchanging code does not have to know the name of every variant.
- Deciding which policy applies happens **outside the calculation function**, where customer/config data and permissions live.

Still, the final outcome depends on **whether callbacks actually obey the contract**. If a callback queries a database or mutates a global variable, the higher-order function is no longer a pure computation over its passed values alone.

## 5. Standard Functional Interfaces in Java

Java uses interfaces with **one abstract method** as target types for lambdas and method references. `@FunctionalInterface` lets the compiler verify that intent.

| Interface | Core operation | When to use |
| --- | --- | --- |
| `Function<T,R>` | `R apply(T value)` | Transform from type `T` to `R` |
| `UnaryOperator<T>` | `T apply(T value)` | Transform keeping the same type |
| `BiFunction<T,U,R>` | `R apply(T,U)` | Rule needing two inputs |
| `BinaryOperator<T>` | `T apply(T,T)` | Combines two values of the same type |
| `Predicate<T>` | `boolean test(T)` | Condition check |
| `BiPredicate<T,U>` | `boolean test(T,U)` | Condition over two inputs |
| `Supplier<T>` | `T get()` | Supplies a value when invoked |
| `Consumer<T>` | `void accept(T)` | Performs an action, usually in the shell |
| `Comparator<T>` | `int compare(T,T)` | Ordering rule |
| `LongUnaryOperator` | `long applyAsLong(long)` | `long` transformation without boxing |
| `LongPredicate` | `boolean test(long)` | Condition on `long` |
| `LongBinaryOperator` | `long applyAsLong(long,long)` | Combining operation on `long` |

The interfaces in the table belong to `java.util.function`, except `Comparator` in `java.util`.

### 5.1. Choose by Intent, Not Just Types

If you are writing:

```java
Function<Order, Boolean> canShip;
```

then `Predicate<Order> canShip` is usually more self-descriptive. It clearly expresses a **true/false question** and provides `and`, `or`, `negate`.

If you are writing:

```java
Function<String, String> normalizeSku;
```

then `UnaryOperator<String>` can fit nicely since input and output share the same type.

If you are writing:

```java
Function<Long, Long> discount;
```

and the logic deals with large `long` volumes on a hot path, `LongUnaryOperator` can avoid boxing. However, **do not sacrifice domain naming solely for micro-optimization**.

### 5.2. Standard Interfaces Do Not Carry Invariants Automatically

`LongUnaryOperator` allows returning a negative number or a number greater than the input, even when the app calls it a "discount." Therefore, the calling layer must:

- Validate results against monetary rules.
- Or use a dedicated domain interface with clear documentation/invariants.
- Or use a value type like `MoneyVnd` if the domain is complex enough.

In the complete example, we define **`DiscountRule`** and **`ShippingRule`** so names are unambiguous.

## 6. `Function<T,R>`: Passing a Transformation

A generic example:

```java
import java.util.List;
import java.util.function.Function;

static <T,R> List<R> transformAll(
        List<T> source,
        Function<? super T, ? extends R> mapper
) {
    return source.stream()
            .map(mapper)
            .toList();
}
```

Used with different behaviors:

```java
List<String> codes = List.of("book", "pen");

List<String> normalized = transformAll(
        codes,
        code -> code.toUpperCase(java.util.Locale.ROOT)
);

List<Integer> lengths = transformAll(
        codes,
        String::length
);
```

`transformAll` is a higher-order function because it **takes `mapper`**, while `mapper` decides how data changes. There is no need to write two methods `uppercaseAll` and `lengthsOfAll` just for two transformations.

**However:** Java Streams already have `map`. If a helper merely forwards without adding invariants, domain naming, or real shared handling, call `source.stream().map(mapper).toList()` directly. Learning higher-order functions does not mean wrapping every built-in API.

### 6.1. Generic Type Bounds

The signature:

```java
Function<? super T, ? extends R>
```

accepts a mapper that handles a **supertype of `T`** and returns a **subtype of `R`**. This makes APIs flexible when generics are genuinely needed.

If a function only handles `CartLine`, a domain-named signature is usually easier to read:

```java
List<PricedLine> priceLines(
        List<CartLine> lines,
        PriceRule priceRule
);
```

Do not over-generalize into piles of type parameters and lose currency units, error conditions, or business meaning.

## 7. `Predicate<T>`: Passing a Decision Rule

A filter does not need to hardcode every selection condition in advance:

```java
import java.util.List;
import java.util.function.Predicate;

static <T> List<T> select(
        List<T> source,
        Predicate<? super T> condition
) {
    return source.stream()
            .filter(condition)
            .toList();
}
```

Usage:

```java
record Item(String sku, long priceVnd) {}

List<Item> items = List.of(
        new Item("BOOK", 100_000L),
        new Item("PEN", 40_000L),
        new Item("BAG", 300_000L)
);

Predicate<Item> affordable =
        item -> item.priceVnd() <= 100_000L;

Predicate<Item> notPen =
        item -> !item.sku().equals("PEN");

List<Item> selected = select(
        items,
        affordable.and(notPen)
);

// Only BOOK remains.
```

Here **list traversal** does not change; the **selection rule** is passed in. Building the result list with `Stream.toList()` also does not mutate `items`.

### 7.1. Combining Rules with `and`, `or`, and `negate`

```java
Predicate<Item> cheap =
        item -> item.priceVnd() < 150_000L;

Predicate<Item> isBook =
        item -> item.sku().equals("BOOK");

Predicate<Item> cheapBook =
        cheap.and(isBook);

Predicate<Item> cheapOrBook =
        cheap.or(isBook);

Predicate<Item> expensive =
        cheap.negate();
```

- `and`: both conditions are true.
- `or`: at least one condition is true.
- `negate`: negates the result.

Combinators are especially meaningful when predicates are **pure**. We can reason via Boolean algebra without worrying about whether callbacks logged or mutated state.

### 7.2. Short-Circuiting Is Part of the Contract

`Predicate.and` and `Predicate.or` evaluate with **short-circuiting**:

- `a.and(b)` calls `b` only when `a` returns `true`.
- `a.or(b)` calls `b` only when `a` returns `false`.

Example:

```java
Predicate<String> notNull =
        java.util.Objects::nonNull;

Predicate<String> nonBlank =
        text -> !text.isBlank();

Predicate<String> valid =
        notNull.and(nonBlank);

System.out.println(valid.test(null));  // false
System.out.println(valid.test("   ")); // false
System.out.println(valid.test("ok"));  // true
```

Reversing the order to `nonBlank.and(notNull)` allows `nonBlank` to be called with `null` and throw `NullPointerException`. **Composition order can affect runtime behavior in Java**, even when Boolean expressions appear equivalent in abstract logic.

If a predicate has side effects, short-circuiting also changes how many times the effect runs. Hence, when counting or mandatory auditing is required, do not put it inside a predicate.

## 8. `Comparator<T>`: Passing Sorting Behavior

A sorting function does not need to hardcode its criteria:

```java
import java.util.Comparator;
import java.util.List;

record Product(
        String sku,
        long unitPriceVnd,
        int stock
) {}

List<Product> products = List.of(
        new Product("BOOK", 100_000L, 12),
        new Product("PEN", 40_000L, 50),
        new Product("BAG", 200_000L, 5)
);

List<Product> byPrice = products.stream()
        .sorted(Comparator.comparingLong(Product::unitPriceVnd))
        .toList();

List<Product> byStockDescending = products.stream()
        .sorted(Comparator.comparingInt(Product::stock).reversed())
        .toList();
```

In both cases, the **traversal/sorting algorithm** is not rewritten; only the `Comparator` changes.

Criteria can be chained:

```java
Comparator<Product> byPriceThenSku =
        Comparator.comparingLong(Product::unitPriceVnd)
                .thenComparing(Product::sku);
```

Requirements for a comparator to behave correctly:

- Must obey the comparison contract, especially **antisymmetry**, **transitivity**, and consistency for equal data.
- Must not read mutable values changing mid-sort.
- Must not construct comparators via subtraction that can overflow, such as `(a,b) -> (int)(a.price() - b.price())`.

**A comparator is a form of policy passing**, yet because the JDK already offers a strong API, `Comparator` is usually preferred over inventing a `SortingPolicy` interface that adds no extra meaning.

## 9. `Supplier<T>`: Passing Value-Supplying Behavior

`Supplier<T>` represents a computation that can be invoked later:

```java
import java.util.Optional;
import java.util.function.Supplier;

static String displayName(
        Optional<String> nickname,
        Supplier<String> fallback
) {
    return nickname.orElseGet(fallback);
}
```

If `nickname` has a value, the supplier **is not called**:

```java
String name = displayName(
        Optional.of("Minh"),
        () -> "Anonymous"
);
```

If `nickname` is empty, the supplier is invoked to produce the fallback:

```java
String name = displayName(
        Optional.empty(),
        () -> "Anonymous"
);
```

This is a higher-order function in the sense of **accepting value-supplying behavior**, rather than computing a fixed fallback inside the body.

### 9.1. `orElse` and `orElseGet` Are Not Equivalent for Expensive Fallbacks

```java
String first = nickname.orElse(expensiveFallback());
String second = nickname.orElseGet(
        () -> expensiveFallback()
);
```

With `orElse`, the expression `expensiveFallback()` is evaluated by Java **before calling** `orElse`, even when `nickname` is present. With `orElseGet`, the supplier runs only when empty.

If the fallback performs I/O, deferring saves resources, yet **does not turn the overall expression into a pure function**. It only controls **when an effect may occur**.

### 9.2. `Supplier` Does Not Mean Memoized

```java
Supplier<Long> clock =
        System::currentTimeMillis;

long a = clock.get();
long b = clock.get();
```

Each `get()` call can return a different value. `Supplier` does not guarantee:

- Running only once.
- Value caching.
- Stable results.
- Absence of side effects.
- Safety when called concurrently by multiple threads.

If you need a stable timestamp snapshot for a use case, read the clock in the shell **once** and pass the `Instant` value into the core.

## 10. `Consumer<T>`: Effectful Behavior Needs Proper Placement

`Consumer<T>` represents an operation returning `void`:

```java
import java.util.function.Consumer;

static void forEachQuote(
        List<Quote> quotes,
        Consumer<? super Quote> action
) {
    for (Quote quote : quotes) {
        action.accept(quote);
    }
}
```

This snippet is a sketch where `Quote` is an application-defined business type. You might pass `quote -> printer.print(quote)` or `quote -> audit.record(quote)`.

**Important note:** `Consumer` typically has side effects. Therefore, a function accepting and calling a `Consumer` **must not be assumed pure**. Passing behavior merely makes **the effect a named dependency**; it does not eliminate the effect.

Instead of embedding I/O inside a mapper:

```java
// Discouraged when send is a business effect.
items.stream()
        .map(item -> {
            notificationService.send(item);
            return normalize(item);
        })
        .toList();
```

separate them:

```java
List<NotificationCommand> commands =
        buildCommands(items); // Core builds commands as values.

for (NotificationCommand command : commands) {
    notificationGateway.send(command); // Shell executes them.
}
```

This is a sketch with application-defined types/functions. The shell must still manage **errors, retries, idempotency, ordering, and transactions**, rather than relying on invocation counts of a lazy `Stream.map` to execute mandatory actions.

## 11. Passing Behavior via Domain-Specific Interfaces

A discount rule has richer business semantics than a generic `LongUnaryOperator`. We can define:

```java
@FunctionalInterface
interface DiscountRule {
    long discountVnd(long subtotalVnd);
}
```

And:

```java
@FunctionalInterface
interface ShippingRule {
    long feeVnd(long afterDiscountVnd, long units);
}
```

These two interfaces:

- Clearly name the intent **return discount amount** and **return fee amount**, instead of returning "an arbitrary `long`."
- Specify the **VND unit**.
- Allow lambdas, method references, or concrete classes.
- Help a team discuss contracts verifying discounts never exceed subtotal and fees are non-negative.

### 11.1. Why Not Always Use `BiFunction<Long,Long,Long>`?

A signature like:

```java
BiFunction<Long, Long, Long> shipping;
```

does not communicate that the first parameter is **after-discount amount**, the second is **unit count**, and the result is **shipping fee**. Moreover, primitive `long` gets boxed inside generic interfaces.

For short local logic, `BiFunction` can suffice. For widely used APIs, domain interfaces make **units and parameter order** much clearer.

### 11.2. Interfaces Do Not Prevent Bad Callbacks

Even with `DiscountRule`:

```java
AtomicInteger calls = new AtomicInteger();

DiscountRule impure = subtotal -> {
    calls.incrementAndGet();
    return subtotal / 10L;
};
```

An interface type does not guarantee a pure callback. Code reviews, tests, and architectural boundaries must still verify:

- Does it read a hidden clock/database/config?
- Does it mutate shared state?
- Does it return a discount within the valid range?
- Does it depend on call count or ordering?

When an algorithm's contract requires pure callbacks, **state that requirement explicitly**.

## 12. Complete Java 17 Program: Quoting with Swappable Policies

Problem:

1. A basket contains SKU, unit price in VND, and quantity.
2. Compute **subtotal** by summing `unitPrice × quantity`.
3. Invoke a passed `DiscountRule` to compute the **discount amount**.
4. Verify `0 <= discount <= subtotal`.
5. Compute **after-discount** amount.
6. Invoke `ShippingRule` with after-discount amount and total units.
7. Verify shipping fee is non-negative.
8. Return an immutable `Quote`, without logging or querying external data.

Two illustrative policies:

- **Member:** 10% off using integer division (truncating to whole VND).
- **Free shipping from 300,000 VND** based on the **after-discount** amount; otherwise charge 30,000 VND.

For a basket with two BOOKs at 100,000 VND and one PEN at 40,000 VND:

```text
Subtotal:        2 × 100000 + 1 × 40000 = 240000
Discount (10%):  240000 / 10             = 24000
After discount:  240000 - 24000          = 216000
Shipping:        216000 < 300000         = 30000
Quote total:     216000 + 30000          = 246000
```

### 12.1. Standalone Source Code

Save the following program as `HigherOrderPricingDemo.java` and run with **Java 17 or higher**.

```java
import java.util.List;
import java.util.Objects;

public final class HigherOrderPricingDemo {

    private HigherOrderPricingDemo() {}

    // Validated input data, carrying no I/O.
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
                        "Invalid line"
                );
            }
        }

        public long amountVnd() {
            return Math.multiplyExact(
                    unitPriceVnd, (long) quantity
            );
        }
    }

    // Copy container so caller's mutable source
    // cannot alter the created basket structure.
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

    public record Quote(
            long subtotalVnd,
            long discountVnd,
            long shippingVnd,
            long totalVnd
    ) {}

    // Callback 1: provides DISCOUNT AMOUNT, not
    // the final amount after discount.
    @FunctionalInterface
    public interface DiscountRule {
        long discountVnd(long subtotalVnd);
    }

    // Callback 2: shipping fee based on AFTER-DISCOUNT
    // amount and total units.
    @FunctionalInterface
    public interface ShippingRule {
        long feeVnd(long afterDiscountVnd, long units);
    }

    // HOF: stable algorithm, two behaviors
    // passed in that must obey the contract.
    public static Quote quote(
            Basket basket,
            DiscountRule discountRule,
            ShippingRule shippingRule
    ) {
        Objects.requireNonNull(basket, "basket");
        Objects.requireNonNull(
                discountRule, "discountRule"
        );
        Objects.requireNonNull(
                shippingRule, "shippingRule"
        );

        long subtotal = 0L;
        long units = 0L;

        for (Line line : basket.lines()) {
            subtotal = Math.addExact(
                    subtotal,
                    line.amountVnd()
            );

            units = Math.addExact(
                    units,
                    (long) line.quantity()
            );
        }

        long discount =
                discountRule.discountVnd(subtotal);

        if (discount < 0L || discount > subtotal) {
            throw new IllegalArgumentException(
                    "Discount exceeds allowed range"
            );
        }

        long afterDiscount = Math.subtractExact(
                subtotal, discount
        );

        long shipping =
                shippingRule.feeVnd(afterDiscount, units);

        if (shipping < 0L) {
            throw new IllegalArgumentException(
                    "Shipping fee must not be negative"
            );
        }

        long total = Math.addExact(
                afterDiscount, shipping
        );

        return new Quote(
                subtotal,
                discount,
                shipping,
                total
        );
    }

    // A named policy, passable via method reference.
    public static long tenPercentDiscount(
            long subtotalVnd
    ) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException(
                    "Negative subtotal"
            );
        }
        // Policy rounds down in VND.
        return subtotalVnd / 10L;
    }

    // Factory returning a configured behavior.
    public static ShippingRule freeFrom(
            long thresholdVnd,
            long standardFeeVnd
    ) {
        if (thresholdVnd < 0L ||
                standardFeeVnd < 0L) {
            throw new IllegalArgumentException(
                    "Invalid shipping settings"
            );
        }

        // Captures two immutable primitive VALUES.
        return (afterDiscount, units) ->
                afterDiscount >= thresholdVnd
                        ? 0L
                        : standardFeeVnd;
    }

    public static void main(String[] args) {
        Basket basket = new Basket(List.of(
                new Line("BOOK", 100_000L, 2),
                new Line("PEN", 40_000L, 1)
        ));

        DiscountRule member =
                HigherOrderPricingDemo::tenPercentDiscount;

        DiscountRule noDiscount =
                subtotal -> 0L;

        ShippingRule shipping =
                freeFrom(300_000L, 30_000L);

        Quote memberQuote = quote(
                basket, member, shipping
        );

        Quote regularQuote = quote(
                basket, noDiscount, shipping
        );

        System.out.println(memberQuote);
        // Quote[subtotalVnd=240000,
        // discountVnd=24000,
        // shippingVnd=30000, totalVnd=246000]

        System.out.println(regularQuote);
        // Quote[subtotalVnd=240000,
        // discountVnd=0,
        // shippingVnd=30000, totalVnd=270000]

        Basket biggerBasket = new Basket(List.of(
                new Line("BOOK", 100_000L, 3),
                new Line("PEN", 40_000L, 1)
        ));

        Quote bigMemberQuote = quote(
                biggerBasket, member, shipping
        );

        System.out.println(bigMemberQuote);
        // Quote[subtotalVnd=340000,
        // discountVnd=34000,
        // shippingVnd=0, totalVnd=306000]

        // Another shipping behavior WITHOUT
        // modifying quote().
        ShippingRule fixedShipping =
                (afterDiscount, units) -> 15_000L;

        Quote fixedFeeQuote = quote(
                basket, member, fixedShipping
        );

        System.out.println(fixedFeeQuote.totalVnd());
        // 231000
    }
}
```

### 12.2. Why Is `quote` a Higher-Order Function?

`quote` accepts **two parameters callable like functions**:

```java
DiscountRule discountRule
ShippingRule shippingRule
```

It does not know customer tier names, which shipping method is active, or current campaigns. It knows only the **contract**:

```text
discountRule(subtotal) -> amountDiscount
shippingRule(afterDiscount, units) -> shippingFee
```

When adding a new policy:

```java
DiscountRule twentyPercent =
        subtotal -> subtotal / 5L;
```

you do not modify `quote`. The call site decides which policies to pair together.

### 12.3. Why Can the Quoting Calculation Be Pure?

Under the example's contract:

- `Basket` defensively copies the list; `Line` holds only `String` and primitives.
- `quote` does not write data or access the environment.
- `tenPercentDiscount` computes solely from `subtotal`.
- `freeFrom` captures two primitive values and does not read clocks or global config.
- `Quote` holds only primitive values and is immutable.

Therefore, given the **same basket and two pure callbacks obeying the contract**, results have the same value.

**Important condition:** `quote` could be called with an **impure** callback—for instance, one reading a dynamic exchange rate or incrementing a counter. Thus you must never claim unconditionally that "`quote` is always pure regardless of which callbacks are passed."

### 12.4. Defensive Copying and Ownership

`Basket` uses `List.copyOf` to produce an unmodifiable list detached from the caller and to reject `null` elements. Since `Line` is an immutable value type, no mutable aliases exist inside elements.

However, if the caller modifies the original list **concurrently while constructing `Basket`**, `List.copyOf` does not automatically guarantee an atomic snapshot. Shared mutable inputs must have ownership or synchronization managed before building value models.

### 12.5. Monetary Meaning and Overflow

- Addition and multiplication use `Math.addExact`/`Math.multiplyExact` to detect overflow.
- The demo's 10% policy uses integer `long` division, corresponding to **truncating down to whole VND**.
- After-discount amount can be `0`, never negative per invariant.
- Shipping fee can push the `long` total over limit, so `Math.addExact` is still used.
- The example does not yet handle taxes, stacked discounts, multiple currencies, catalog reconciliation, or complex rounding rules.

Pure logic can still be **business-wrong** if it checks free shipping against pre-discount subtotal when requirements specify after-discount. Therefore, contracts must clarify **policy application order**.

## 13. Multiple Ways to Pass the Same Behavior

With `DiscountRule`:

### 13.1. Lambda

```java
DiscountRule noDiscount =
        subtotal -> 0L;
```

Use when the behavior is short and clear inline.

### 13.2. Method Reference

```java
DiscountRule member =
        HigherOrderPricingDemo::tenPercentDiscount;
```

Use when the behavior already has a **well-named method**, helping tests, stack traces, and reuse.

### 13.3. A Strategy Class

```java
final class FixedAmountDiscount
        implements HigherOrderPricingDemo.DiscountRule {

    private final long amountVnd;

    FixedAmountDiscount(long amountVnd) {
        if (amountVnd < 0L) {
            throw new IllegalArgumentException(
                    "Negative discount"
            );
        }

        this.amountVnd = amountVnd;
    }

    @Override
    public long discountVnd(long subtotalVnd) {
        return Math.min(subtotalVnd, amountVnd);
    }
}
```

Usage:

```java
DiscountRule voucher = new FixedAmountDiscount(25_000L);
```

A named class fits when a policy:

- Has multiple validated configuration fields.
- Is reused in many places.
- Needs dedicated documentation/contract.
- Has variants supplied by dependency injection.

**Strategy objects and higher-order functions are not opposites.** Java passes functional interface objects as parameters; lambdas and classes are simply ways to implement behavior.

### 13.4. Function Factory

```java
ShippingRule threshold =
        HigherOrderPricingDemo.freeFrom(
                300_000L, 30_000L
        );
```

The factory is a higher-order function because it **returns behavior**. Configuration values are validated once before the callback is reused many times.

## 14. Composing Behavior Instead of Adding New Branches

Suppose SKU normalization has two steps:

```java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> strip =
        String::strip;

Function<String, String> uppercase =
        s -> s.toUpperCase(Locale.ROOT);

Function<String, String> normalize =
        strip.andThen(uppercase);

System.out.println(normalize.apply(" book ")); // BOOK
```

`andThen` allows chaining transformations:

\[
(g \circ f)(x)=g(f(x))
\]

Above, `normalize = uppercase ∘ strip`.

### 14.1. `andThen` Differs from `compose` in Order

```java
Function<String, String> first =
        strip.andThen(uppercase);

Function<String, String> second =
        uppercase.compose(strip);
```

Both execute `strip` then `uppercase`. However:

```java
Function<String, String> wrongOrder =
        uppercase.andThen(strip);
```

with certain transformations, reversing order can change results. Never assume functions commute.

### 14.2. Components Must Match Types

If:

```java
Function<String, Integer> length =
        String::length;

Function<Integer, Boolean> even =
        n -> n % 2 == 0;
```

then:

```java
Function<String, Boolean> evenLength =
        length.andThen(even);
```

One transformation produces `Integer` and the next accepts `Integer`, so composition is valid.

Not every callback composes via `Function.andThen`; for instance, `Predicate<T>` has dedicated Boolean combinators, while `Consumer<T>` has `andThen` to run two actions sequentially.

### 14.3. Composition Laws Are Easy to Reason About Only with Pure Callbacks

If `f` and `g` are pure functions over their input domain and **do not alter the environment**, we can check:

```text
identity.andThen(f)  ~ f
f.andThen(identity)  ~ f
f.andThen(g).andThen(h) ~ f.andThen(g.andThen(h))
```

Here `~` denotes **value equivalence over the valid domain**. In real Java, exceptions, mutable objects, and side effects can make observable behavior differ. Performance measurements or stack-trace tests also need not match when extra callback layers exist.

Use **algebraic laws to guide design**, without automatically assuming every refactor preserves every observable behavior of an arbitrary program.

## 15. Callbacks Can Depend on Contextual Data

A volume-based discount behavior may need **more than one input**:

```java
@FunctionalInterface
interface DiscountByUnits {
    long discountVnd(long subtotalVnd, long units);
}
```

In this case, do not force quantity into a global variable just to keep a single-parameter signature:

```java
// Discouraged sketch:
DiscountRule impure =
        subtotal -> currentCart.totalUnits() >= 10
                ? subtotal / 10
                : 0;
```

If `currentCart` can change, the same `subtotal` can yield different results. Furthermore, readers cannot see the unit-count dependency in the signature.

Two reasonable solutions:

1. **Extend the callback to accept the required data.**
2. **Build a policy from a configuration snapshot** if the condition does not change during the callback's lifetime.

Example:

```java
DiscountByUnits bulkDiscount =
        (subtotal, units) ->
                units >= 10L ? subtotal / 10L : 0L;
```

This is a pure callback over two values. If the app needs date, region, or customer type, consider an immutable `PricingContext` instead of adding too many loose primitive parameters.

### 15.1. Do Not Capture a Whole Mutable Object Just Because Lambdas Allow It

```java
final class MutablePolicy {
    int discountPercent;
}

MutablePolicy policy = new MutablePolicy();
policy.discountPercent = 10;

DiscountRule captured = subtotal ->
        subtotal * policy.discountPercent / 100L;

policy.discountPercent = 30;

// captured now uses 30%, even though 'captured' was never reassigned.
```

The variable `policy` is an *effectively final* reference, yet **the object it points to remains mutable**. Java only forbids lambdas from capturing a local variable that is illegally reassigned; it does not make **the object's internal state** immutable.

If the policy must stay fixed:

```java
int percentSnapshot = policy.discountPercent;

DiscountRule stable =
        subtotal -> java.math.BigInteger
                .valueOf(subtotal)
                .multiply(java.math.BigInteger.valueOf(percentSnapshot))
                .divide(java.math.BigInteger.valueOf(100))
                .longValueExact();
```

This illustrates capturing a primitive value. Validate `percentSnapshot` in `[0,100]` and non-negative `subtotal` per domain rules before production use.

## 16. Choosing Between Passing Configuration and Passing Strategy

A decision table:

| Problem | Usually clear API | Reason |
| --- | --- | --- |
| Discount at a single percentage rate | `discount(amount, percent)` | Formula does not change |
| Selecting multiple discount formulas | `discount(amount, DiscountRule)` | The algorithm itself changes |
| Filtering a list by condition | `filter(source, Predicate)` | Selection rule is behavior |
| Multi-key sorting | `sorted(Comparator)` | JDK already has the abstraction |
| Computing fallback when absent | `orElseGet(Supplier)` | Defers a calculation |
| Sending notification after processing | `Consumer`/`NotificationPort` in shell | This is an effect, not a pure mapper |
| Branching across three fixed types | `switch(enum)` | Closed case set, easy to audit |
| Multiple business states needing exhaustiveness | `sealed interface` + `switch/if` | Variant types can matter more than callbacks |
| Single variant with no extension plan | Direct calculation | Avoid premature abstraction |

**Higher-order functions are a tool for separating variation, not a ban on `if`.**

### 16.1. When a `switch` Is Better

If the system must guarantee only three audited payment methods exist, enums and `switch` can:

- Make auditing every case straightforward.
- Prevent callers from supplying arbitrary algorithms.
- Let the compiler assist with exhaustiveness checks.
- Keep security/financial policies centralized in one place.

Switching to `Function<Payment,Boolean>` just for "open for extension" can **lose control over who is allowed to alter behavior**.

A practical compromise is to **select a strategy from an approved list at the boundary**, then pass that strategy into the core.

## 17. Turning a `switch` into a Controlled Strategy

For example, keeping an enum as the **policy-selection input**:

```java
enum MemberTier {
    REGULAR,
    SILVER,
    GOLD
}

static HigherOrderPricingDemo.DiscountRule ruleFor(
        MemberTier tier
) {
    return switch (tier) {
        case REGULAR -> subtotal -> 0L;
        case SILVER -> subtotal -> subtotal / 20L;
        case GOLD -> subtotal -> subtotal / 10L;
    };
}
```

Then:

```java
Quote result = HigherOrderPricingDemo.quote(
        basket,
        ruleFor(tier),
        shippingRule
);
```

This is a sketch where `Quote`, `basket`, `tier`, and `shippingRule` are types/values from the main example.

**What improved?**

- `switch` lives only at the **behavior selection point**.
- `quote` does not need member-tier branches.
- Easy to test `ruleFor` per tier and test `quote` with stub callbacks.

**What did not disappear?** The system still needs a trustworthy way to know the valid tier. If tier encodes authorization/privileges, never trust a client-supplied value directly.

### 17.1. Strategy Registry

A registry can map approved policy names to strategies:

```java
Map<MemberTier, DiscountRule> rules = Map.of(
        MemberTier.REGULAR, subtotal -> 0L,
        MemberTier.SILVER, subtotal -> subtotal / 20L,
        MemberTier.GOLD, subtotal -> subtotal / 10L
);
```

Using `rules.get(tier)` must handle missing keys explicitly; never treat `null` as a valid policy.

Especially note: **never accept arbitrary Java code or expressions from users and execute them as lambdas**. A strategy is **executable code inside the application**; choose from a prebuilt/vetted set rather than treating it as harmless text data.

## 18. Callbacks Are Dependencies: Purity Is Conditional

A higher-order function can have a very clean body:

```java
static long apply(
        long amount,
        LongUnaryOperator rule
) {
    return rule.applyAsLong(amount);
}
```

Yet if the caller passes:

```java
AtomicInteger calls = new AtomicInteger();

LongUnaryOperator withSideEffect = amount -> {
    calls.incrementAndGet();
    return amount / 10L;
};
```

then every call to `apply` also causes an effect through the callback.

This has three consequences:

1. **The HOF's purity depends on the callback** if the HOF actually invokes it.
2. **Never rely on callback invocation count for side business logic** unless the public contract guarantees it.
3. **Optimizations such as memoization/parallelism/retries** are effect-safe only when policies and callback invocation patterns are designed accordingly.

### 18.1. Do Not Put I/O in a Callback Just to Avoid a Data Parameter

Discouraged example:

```java
DiscountRule fromDatabase = subtotal -> {
    int percent = repository.currentDiscountPercent();
    return subtotal * percent / 100L;
};
```

This is a sketch with an application-provided `repository`. The quoting core now silently depends on the database and lookup timing. If the system retries or reruns a test, results can change with external state.

Better:

```java
int percent = repository.currentDiscountPercent();
DiscountRule rule = validatedPercentageRule(percent);

Quote quote = HigherOrderPricingDemo.quote(
        basket, rule, shippingRule
);
```

This snippet is a sketch: `validatedPercentageRule` is application-defined and must validate the rate and prevent overflow. **Fetch external data in the shell, construct pure behavior from snapshots.**

## 19. Error Contracts and Validating Callback Results

A caller-supplied callback can return an invalid discount:

```java
DiscountRule invalid =
        subtotal -> subtotal + 1L;
```

If `quote` blindly trusts the result, after-discount total becomes negative, producing corrupt data.

That is why the main example checks:

```java
if (discount < 0L || discount > subtotal) {
    throw new IllegalArgumentException(...);
}
```

Likewise, a `ShippingRule` could return a negative fee. The core is responsible for **protecting result-value invariants**, even when the caller provided the strategy.

### 19.1. Callbacks Can Throw Exceptions

```java
DiscountRule failing =
        subtotal -> {
            throw new IllegalStateException(
                    "Rule not configured"
            );
        };
```

The HOF invoking the callback will encounter that exception. Decide:

- Should the exception propagate?
- Should it be translated into a named business error type?
- Should any prior effects be rolled back?
- Should it retry?

In a **pure core**, generally avoid `catch (Exception)` returning `0` or a default discount, as that can disguise configuration bugs as fake successes.

### 19.2. Checked Exceptions in Standard Functional Interfaces

JDK's `Function.apply`, `Predicate.test`, and `Supplier.get` do not declare checked exceptions. If a callback needs `IOException`, handle it at the boundary or define a dedicated interface declaring `throws` where appropriate.

Do not turn every network read failure into `Optional.empty()` just to squeeze into `Function<T,R>`. That erases the distinction between **not found** and **infrastructure failure**.

## 20. Composing Multiple Discount Policies: Needs Clear Rules

A common desire is combining two discounts in sequence:

```java
DiscountRule first =
        subtotal -> subtotal / 10L;

DiscountRule second =
        subtotal -> subtotal / 20L;
```

You **cannot** simply add two callbacks and assume it is business-correct by default. Several meanings exist:

- Sum two discounts computed on the **original subtotal**.
- Apply sequentially: 10% off, then 5% off the **remaining amount**.
- Pick only the **largest discount**.
- Cap total discount by a threshold or voucher limit.

"10% + 5%" and "10% then 5%" give different numbers:

```text
Subtotal 100000

Sum on original subtotal:
  10000 + 5000 = 15000  → 85000 remaining

Applied sequentially:
  10000 off → 90000 remaining
  further 4500 off → 85500 remaining
```

Only when the **business contract explicitly defines** how discounts combine should you build a higher-order discount composer.

### 20.1. A Composer with a Clear Name and Bounds Checks

```java
static DiscountRule maxOf(
        DiscountRule a,
        DiscountRule b
) {
    Objects.requireNonNull(a, "a");
    Objects.requireNonNull(b, "b");

    return subtotal -> {
        long left = a.discountVnd(subtotal);
        long right = b.discountVnd(subtotal);

        if (left < 0 || left > subtotal ||
                right < 0 || right > subtotal) {
            throw new IllegalArgumentException(
                    "Invalid discount result"
            );
        }

        return Math.max(left, right);
    };
}
```

This snippet uses `DiscountRule` and `Objects` from the main example. It returns **a new behavior** that runs both policies and selects the larger discount.

Not every scenario should invoke both callbacks. If callbacks have side effects or I/O cost, this composer behaves differently from a short-circuiting mechanism. When pure policies are required, calling both is easier to reason about.

## 21. Testing a HOF in Two Layers

Two kinds of tests are needed:

1. **Workflow tests**: given policies with deterministic outputs, the function computes subtotal, validates, and applies discount, fee, and total properly.
2. **Policy tests**: given specific inputs, each callback returns the right discount/fee and does not depend on hidden state.

### 21.1. Workflow Tests Do Not Need Every Tier

Because `quote` accepts `DiscountRule`, we can test it with a simple callback:

```java
DiscountRule fixed = subtotal -> 10_000L;
```

With a 200,000 VND basket, we know the exact discount. There is no need to construct a VIP user or holiday config just to test subtraction.

### 21.2. Independent Policy Tests

```java
assertEquals(
        24_000L,
        HigherOrderPricingDemo.tenPercentDiscount(
                240_000L
        )
);
```

For `ShippingRule` built by `freeFrom(300_000, 30_000)`, check exact boundaries:

```text
afterDiscount = 299999 → fee = 30000
afterDiscount = 300000 → fee = 0
afterDiscount = 300001 → fee = 0
```

This separation yields smaller counterexamples and helps distinguish bugs in a **policy formula** from bugs in the **policy-application workflow**.

## 22. Complete JUnit 5 Test Suite

Place `HigherOrderPricingDemo.java` in main sources and the following code in `HigherOrderPricingDemoTest.java` under test sources with JUnit Jupiter.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class HigherOrderPricingDemoTest {

    private static HigherOrderPricingDemo.Basket smallBasket() {
        return new HigherOrderPricingDemo.Basket(List.of(
                new HigherOrderPricingDemo.Line(
                        "BOOK", 100_000L, 2
                ),
                new HigherOrderPricingDemo.Line(
                        "PEN", 40_000L, 1
                )
        ));
    }

    private static final HigherOrderPricingDemo.ShippingRule
            STANDARD_SHIPPING =
                    HigherOrderPricingDemo.freeFrom(
                            300_000L, 30_000L
                    );

    @Test
    void memberDiscountAndShippingAreApplied() {
        var quote = HigherOrderPricingDemo.quote(
                smallBasket(),
                HigherOrderPricingDemo::tenPercentDiscount,
                STANDARD_SHIPPING
        );

        assertEquals(
                new HigherOrderPricingDemo.Quote(
                        240_000L, 24_000L,
                        30_000L, 246_000L
                ),
                quote
        );
    }

    @Test
    void differentPolicyChangesResultNotAlgorithm() {
        var member = HigherOrderPricingDemo.quote(
                smallBasket(),
                HigherOrderPricingDemo::tenPercentDiscount,
                STANDARD_SHIPPING
        );

        var regular = HigherOrderPricingDemo.quote(
                smallBasket(),
                subtotal -> 0L,
                STANDARD_SHIPPING
        );

        assertEquals(246_000L, member.totalVnd());
        assertEquals(270_000L, regular.totalVnd());
    }

    @Test
    void shippingUsesAmountAfterDiscount() {
        var basket = new HigherOrderPricingDemo.Basket(
                List.of(
                        new HigherOrderPricingDemo.Line(
                                "BAG", 100_000L, 3
                        )
                )
        );

        // Subtotal reaches 300000, but after discount only 270000 remains.
        var quote = HigherOrderPricingDemo.quote(
                basket,
                HigherOrderPricingDemo::tenPercentDiscount,
                STANDARD_SHIPPING
        );

        assertEquals(300_000L, quote.subtotalVnd());
        assertEquals(30_000L, quote.discountVnd());
        assertEquals(30_000L, quote.shippingVnd());
        assertEquals(300_000L, quote.totalVnd());
    }

    @Test
    void freeShippingIncludesExactThreshold() {
        var policy =
                HigherOrderPricingDemo.freeFrom(
                        300_000L, 30_000L
                );

        assertEquals(30_000L, policy.feeVnd(299_999L, 1L));
        assertEquals(0L, policy.feeVnd(300_000L, 1L));
        assertEquals(0L, policy.feeVnd(300_001L, 1L));
    }

    @Test
    void policiesAreReplaceableByLambdas() {
        HigherOrderPricingDemo.DiscountRule fixed =
                subtotal -> 10_000L;

        HigherOrderPricingDemo.ShippingRule flatFee =
                (afterDiscount, units) -> 5_000L;

        var quote = HigherOrderPricingDemo.quote(
                smallBasket(),
                fixed,
                flatFee
        );

        assertEquals(
                new HigherOrderPricingDemo.Quote(
                        240_000L, 10_000L,
                        5_000L, 235_000L
                ),
                quote
        );
    }

    @Test
    void invalidDiscountIsRejected() {
        var basket = smallBasket();

        assertThrows(
                IllegalArgumentException.class,
                () -> HigherOrderPricingDemo.quote(
                        basket,
                        subtotal -> subtotal + 1L,
                        STANDARD_SHIPPING
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> HigherOrderPricingDemo.quote(
                        basket,
                        subtotal -> -1L,
                        STANDARD_SHIPPING
                )
        );
    }

    @Test
    void negativeShippingIsRejected() {
        assertThrows(
                IllegalArgumentException.class,
                () -> HigherOrderPricingDemo.quote(
                        smallBasket(),
                        subtotal -> 0L,
                        (afterDiscount, units) -> -1L
                )
        );
    }

    @Test
    void basketCopiesMutableInputContainer() {
        List<HigherOrderPricingDemo.Line> source =
                new ArrayList<>();

        source.add(new HigherOrderPricingDemo.Line(
                "BOOK", 100_000L, 2
        ));

        var basket =
                new HigherOrderPricingDemo.Basket(source);

        var before = HigherOrderPricingDemo.quote(
                basket,
                subtotal -> 0L,
                STANDARD_SHIPPING
        );

        source.add(new HigherOrderPricingDemo.Line(
                "PEN", 40_000L, 1
        ));

        var after = HigherOrderPricingDemo.quote(
                basket,
                subtotal -> 0L,
                STANDARD_SHIPPING
        );

        assertEquals(before, after);
        assertEquals(1, basket.lines().size());
    }

    @Test
    void multiplicationOverflowIsNotSilenced() {
        var basket = new HigherOrderPricingDemo.Basket(
                List.of(
                        new HigherOrderPricingDemo.Line(
                                "BIG", Long.MAX_VALUE, 2
                        )
                )
        );

        assertThrows(
                ArithmeticException.class,
                () -> HigherOrderPricingDemo.quote(
                        basket,
                        subtotal -> 0L,
                        STANDARD_SHIPPING
                )
        );
    }

    @Test
    void sameInputAndPurePoliciesGiveSameQuote() {
        var basket = smallBasket();

        var first = HigherOrderPricingDemo.quote(
                basket,
                HigherOrderPricingDemo::tenPercentDiscount,
                STANDARD_SHIPPING
        );

        var second = HigherOrderPricingDemo.quote(
                basket,
                HigherOrderPricingDemo::tenPercentDiscount,
                STANDARD_SHIPPING
        );

        assertEquals(first, second);
    }
}
```

### 22.1. What Does This Test Suite Cover?

- **Fixed workflow:** same basket and pure policies produce the same quote.
- **Substitutability:** swapping discount or shipping does not modify `quote`.
- **Business ordering:** free shipping is evaluated on **after-discount**.
- **Boundaries:** exactly 300,000 VND receives free shipping.
- **Invariants:** callbacks cannot return a discount above subtotal or a negative fee.
- **Ownership:** the source list cannot mutate an already created `Basket`.
- **Arithmetic:** overflow errors are caught rather than returning silent wrong results.

### 22.2. What Is Not Proven Yet?

Tests do not automatically guarantee:

- Every external callback is pure.
- Every discount matches user entitlements.
- Catalog or policies loaded from the database are fresh.
- Callbacks hold no secret mutable dependencies.
- Runtime latency and heap usage satisfy production scale.
- Side-effect ordering is right if logging or notifications are added to callbacks later.

Combine **API design, code review, and integration tests at boundaries**.

## 23. Property Testing of Policies

Beyond fixed input-output examples, a policy can have **general laws**:

For a 10% discount and non-negative subtotal:

\[
0 \leq discount(s) \leq s
\]

For free shipping starting at threshold `T`:

\[
s \geq T \Rightarrow shipping(s)=0
\]

When ignoring unit count:

\[
shipping(s,units)=shipping(s,otherUnits)
\]

The last law **holds only for the demo's policy**, not for a policy charging by weight or package count. Therefore, always state **premises and domains of applicability**.

A test generating many values:

```java
@Test
void tenPercentDiscountStaysInRange() {
    for (long subtotal = 0L;
         subtotal <= 100_000L;
         subtotal += 997L) {

        long discount =
                HigherOrderPricingDemo.tenPercentDiscount(
                        subtotal
                );

        assertTrue(discount >= 0L);
        assertTrue(discount <= subtotal);
    }
}
```

This illustrates property-thinking, not a proof over **every** `long`. For property-based testing with shrinking and diverse generated inputs, a suitable framework can be used, though this lesson requires no extra dependencies.

### 23.1. Purity Supports Testing Multiple Policies Independently

When there are three discounts and two shipping rules, we can test:

- Each discount across multiple subtotals.
- Each shipping rule across thresholds.
- Several key combinations inside `quote`.

There is no need to copy-paste the whole quoting algorithm for **6 combinations** just to test. Common logic is tested once at the contract level, while each policy is tested individually against its spec.

## 24. Controlling Policies from User Requests

Passing behavior does not mean letting end users send arbitrary source code to the server.

A valid boundary:

```text
HTTP request
    ↓
Authenticate and authorize
    ↓
Load granted tier/policy from trusted source
    ↓
ruleFor(approvedTier)
    ↓
quote(basket, approvedDiscount, approvedShipping)
    ↓
Persist result / respond
```

**Choosing a callback is a privileged decision.** If a client chooses a "100% discount" strategy without server authorization, the system has turned an authorization flaw into a very flexible API.

For revenue or critical entitlements:

- Only select rules from an approved set.
- Validate configuration data when creating policies.
- Validate result values inside the core.
- Track the policy version used if quotes require audit/replay.
- Do not embed odd I/O inside a rule just to make callbacks "flexible."

### 24.1. Policy Snapshots and Reproducibility

If policies change over time, a quote may need:

```text
QuoteInput:
    pricedBasketSnapshot
    approvedDiscountVersion
    approvedShippingVersion
    evaluatedAt
```

This is a conceptual structure. To reproduce an old quote, calling `ruleFor(currentTier)` is insufficient if today's policy differs from the policy back then. Store the **pinned policy values or policy version ID**, depending on architecture.

HOFs only help decouple behavior from pipelines; they do not automatically solve auditing, versioning, or external persistence.

## 25. Performance and Resources

Passing a lambda can introduce an indirect call, yet the JVM can optimize many cases via the JIT. **Do not guess that lambdas are slower than `if` or faster than strategy classes in every application.**

Factors that usually matter much more:

- Real cost of policies, especially I/O or queries.
- Frequency of allocating new closures inside loops.
- Whether computations incur boxing/unboxing.
- Number of passes over a collection.
- Whether calculations create oversized snapshots.
- Whether parallel streams add more overhead than actual work.
- Whether immutable configured policies should be cached.

### 25.1. Primitive Functional Interfaces Reduce Boxing

`Function<Long,Long>` works with `Long` objects at the generic level, whereas `LongUnaryOperator` works with primitive `long`. In very hot calculation paths, this can affect allocation/overhead, though it should be measured on real workloads.

If the application needs a domain type `MoneyVnd` to protect currency units and invariants, **do not discard domain types just to save one boxing without performance evidence**.

### 25.2. Do Not Build Policies with Hidden State to Save Allocations

A developer might choose a singleton `DiscountRule` holding a mutable `currentPercent` field. When multiple requests run concurrently, the callback applies inconsistent policies.

Far better is **immutable policy configuration** and creating/selecting the appropriate strategy at the boundary. Measure allocations before optimizing. **Correctness and reasonability** are requirements, not negligible overhead.

## 26. Common Misconceptions

**"A higher-order function is a function with many parameters."** No. It takes/returns **functions or callable behaviors**, regardless of parameter count.

**"Passing an enum is passing behavior."** An enum is **selection data**; behavior can still be hardcoded inside a `switch`. Passing `DiscountRule` passes a callable calculation.

**"Every `switch` is a code smell."** No. Closed variant sets and exhaustive checking requirements can fit better than open strategies.

**"Even when passing just `int percent`, you should use `Function`."** Not if there is a single unchanging formula. Simple data is usually clearer.

**"Java lambdas automatically guarantee purity."** No. A lambda can read the clock, write to a DB, mutate `AtomicInteger`, or capture mutable objects.

**"A functional interface with `@FunctionalInterface` has no side effects."** No. The annotation only checks the SAM abstract method count, not purity.

**"`Predicate.and` always invokes both predicates."** No. It short-circuits based on the first predicate's result.

**"`Supplier` is always lazy and cached after the first call."** No. `Supplier.get` runs when the caller calls it and can recompute every time; the API using the supplier decides **when** to call it.

**"`orElse(expensive())` only calls `expensive` when empty."** No. The argument is evaluated beforehand; use `orElseGet` to defer.

**"`Consumer` is a pure mapper."** No. `Consumer` represents a `void` action, typically used at effect boundaries.

**"Using `Function<Object,Object>` maximizes flexibility so it is always better."** No. It erases units, input/output types, and invariants.

**"A lambda capturing an effectively final variable means the inner object is immutable."** False. Not reassigning a reference does not stop setters or collection mutations.

**"Adding policies to `quote` makes `quote` automatically pure."** Not if a passed policy has side effects or hidden dependencies.

**"You can skip all validation because the caller provided the callback."** No. The core must still protect discount and fee invariants.

**"Two discounts can be composed via `andThen` without thinking about order."** No. You must distinguish discount amounts from remaining amounts, stacking/combining rules, and rounding.

**"A method reference is always easier to understand than a lambda."** No. If the method name is vague or logic depends on receiver state, a method reference can also be hard to trace.

**"The Strategy pattern and HOFs are mutually exclusive models."** No. In Java, a strategy can be represented by a functional interface and passed like a function.

**"Passing a policy from a client means the client gets to choose promotions."** No. Boundaries must enforce authorization, configuration sources, and which policies are accepted.

**"Pure functions never need error handling."** No. Even pure calculations must validate domains and overflow.

**"More callbacks always mean better reuse."** No. Abstraction only pays off when it removes real duplication and clarifies contracts.

## 27. Refactoring Workflow from Fixed Branches to Passing Behavior

### Step 1 — Identify the Unchanging Parts

Write out the shared steps:

```text
Validate basket
→ calculate subtotal
→ calculate discount
→ calculate after-discount
→ calculate shipping
→ build Quote
```

Do not turn every line into its own callback if it is not a variation point.

### Step 2 — Identify What Truly Varies

Build a table:

| Step | Real variation | Worth a callback? |
| --- | --- | --- |
| Calculate subtotal | Shared formula | Usually no |
| Discount | No discount, 10%, voucher | Yes |
| Shipping fee | Flat rate, free by threshold | Yes |
| Validate discount range | Shared contract | No |
| Validate non-negative fee | Shared contract | No |
| Write audit log | Effect needing orchestration | In shell, not discount callback |

This prevents "dependency-injecting every operator."

### Step 3 — Name and Sign Callbacks

```java
long discountVnd(long subtotalVnd);
long feeVnd(long afterDiscountVnd, long units);
```

Names must clarify **units and timing**. Avoid `apply(x)` if readers cannot tell whether `x` is pre- or post-discount subtotal.

### Step 4 — Write Characterization Tests for Old Behavior

Before refactoring `switch`, capture current outcomes and boundary cases:

- No discount.
- Discounts per tier.
- Exact threshold total.
- Below/above threshold total.
- Empty basket.
- Overflow values.
- Catalog error not turned into absence.

If old behavior has a bug, decide whether to **fix intentionally** or **preserve for a separate refactor**, avoiding changing both behavior and structure accidentally in one step.

### Step 5 — Convert One Branch to a Strategy

For instance, from:

```java
switch (mode) { ... }
```

to:

```java
DiscountRule selected = ruleFor(mode);
```

Keep the small `switch` at the policy selection point; there is no need to erase it completely.

### Step 6 — Separate External Data Sources from Policies

If a rule needs a percentage from a database, read it once at the boundary, validate it, and construct a rule from the **snapshot value**. Do not embed repositories/clocks inside pricing callbacks.

### Step 7 — Verify Invariants and Error Paths

Ensure callbacks cannot return negative discounts, discounts exceeding subtotal, or negative fees. If a callback fails, do not convert an infrastructure error into a valid default discount.

### Step 8 — Evaluate Clarity and Cost

After refactoring, can a reader explain:

- Where the rule is chosen?
- Which rule is used?
- Where the basket and policy are validated?
- When side effects occur?
- Whether `quote` can be unit-tested without spinning up a database?

If the answers are clearer and behavior did not shift unintentionally, passing behavior added real value.

## 28. Practice Exercises

### Exercise 1 — Identifying Higher-Order Functions

Given the signatures:

```java
long apply(long amount, LongUnaryOperator rule);
long discount(long amount, int percent);
Predicate<String> nonBlankRule();
long sum(long a, long b);
```

Which function is higher-order because it **accepts** behavior? Which is higher-order because it **returns** behavior? Explain why `discount(amount, percent)` is not a HOF merely because it has two parameters.

### Exercise 2 — Refactoring a Discount `switch`

From `DiscountMode.NONE/MEMBER/PARTNER`, write `ruleFor` returning `DiscountRule` for 0%, 10%, and 20%. Write tests comparing old and new discounts across valid subtotals, especially 0, 1, and 200,000 VND.

### Exercise 3 — Passing Configuration or Behavior?

A feature only supports shipping fee `baseFee + distanceKm × rate`, where only `rate` varies. Do you pick a `rate` parameter or `ShippingRule`? If tomorrow a partner charges by weight instead of distance, what changes in that choice?

### Exercise 4 — Composing Predicates

Create a product list and select items where:

1. Price does not exceed 100,000 VND.
2. SKU is non-empty.
3. Stock is available.

Write separate `Predicate<Product>` instances and combine them with `and`. Write a test with a product missing an SKU and explain evaluation order if one predicate can throw on `null`.

### Exercise 5 — `Comparator` as Strategy

From a `Product` list, write two comparators: ascending price and descending stock. Add `thenComparing(Product::sku)` to break ties. Explain why a comparator must not read mutable stock that could change during sorting.

### Exercise 6 — `Supplier` Fallback

Write:

```java
String chooseName(
        Optional<String> nickname,
        Supplier<String> fallback
);
```

Use `orElseGet`. Create an `AtomicInteger` to verify `fallback` is not called when `nickname` is present and called once when empty **in this implementation**. Why should you not assume every `Supplier` is memoized?

### Exercise 7 — Choosing the Right Interface

For the following cases, pick a JDK interface or a domain interface:

- Convert `String` to `Integer`.
- Check valid SKU.
- Combine two monetary amounts.
- Sort invoices.
- Send notification.
- Compute discount given subtotal and units.

Explain when to use generic `Function` and when a domain-named interface is needed.

### Exercise 8 — Calculating a Quote with No Discount

Use `HigherOrderPricingDemo.quote` with `subtotal -> 0L` and `freeFrom(300_000L, 30_000L)`. Predict the quote for a basket of two BOOKs and one PEN. Write a JUnit test checking the entire record.

### Exercise 9 — Swapping Only One Policy

Keep `Basket` and the member `DiscountRule` unchanged; swap `ShippingRule` from threshold free shipping to a flat fee of 15,000 VND. Verify `subtotal` and `discount` stay unchanged while only `shipping` and `total` change.

### Exercise 10 — Protecting Invariants

Create `DiscountRule` returning:

1. `-1L`.
2. `subtotal + 1L`.
3. `0L`.
4. `subtotal`.

Predict which cases are rejected and which succeed. Write a test for `shippingRule` returning `-1L`. Why should checks not be omitted from the core?

### Exercise 11 — Volume-Based Discount Policy

Write an interface `DiscountByUnits` taking `subtotal` and `units`. Create a rule giving 10% off when `units` is 10 or more. Explain why capturing a shared `MutableCart` could make results non-deterministic on explicit inputs.

### Exercise 12 — Closure and Snapshot

Create a `MutablePolicy` holding `discountPercent`. Create a lambda capturing that object, mutate `percent`, and invoke again. Compare with a lambda capturing `int percentSnapshot`. Analyze what Java guarantees via *effectively final* and what it does not guarantee.

### Exercise 13 — Chained Function Composition

Create three functions:

```java
Function<String,String> trim;
Function<String,String> uppercase;
Function<String,Integer> length;
```

Compose into `Function<String,Integer>` in the order `trim → uppercase → length`. Write it once with `andThen` and once with `compose`. Test with whitespace-padded inputs.

### Exercise 14 — Condition Ordering

Create `notNull` and `notBlank`, combining them with `and`. Why is `notNull.and(notBlank)` safe for `null`, whereas `notBlank.and(notNull)` can throw an exception? Derive the condition under which predicate order can be changed without altering behavior.

### Exercise 15 — When to Keep `switch`?

A system permits only three legally mandated document types. A proposal suggests converting to a client-supplied `Function<Document,Boolean>`. Critique this in terms of security, exhaustive cases, auditing, and policy authority. Propose combining **an enum choosing a rule at the boundary** with **internal callbacks** if needed.

### Exercise 16 — Side-Effecting Callbacks

Pass a `DiscountRule` that increments an `AtomicInteger` on each invocation. Is the quoting function still pure with respect to its value parameters? What risks arise with caching, retries, or parallel execution? Rewrite as a snapshot-based policy with no external state.

### Exercise 17 — Combining Two Discounts

Given subtotal 100,000 VND, calculate:

- 10% off plus 5% off both on the original subtotal.
- 10% off, then 5% off the remaining amount.
- The larger of the two discounts.

Name separate functions for each policy and write tests. Why can't you name a single generic `combineDiscounts` without specifying the combination rule?

### Exercise 18 — Finding a Post-Refactor Bug

A new version of `quote` evaluates free shipping on **pre-discount** subtotal, whereas the old version used the **after-discount** amount. Pick a basket whose subtotal hits the threshold with a non-zero discount to write a regression test catching the difference.

### Exercise 19 — Two-Tier Test Design

Pick three `DiscountRule` and two `ShippingRule` implementations. Build a matrix: which tests check each policy in isolation, which check the `quote` workflow, and which require integration tests because policies load from a database. The goal is avoiding copy-pasting the whole algorithm for every combination.

### Exercise 20 — Evaluating Generic APIs

Compare:

```java
long quote(
        Object input,
        Function<Object,Object> discount,
        Function<Object,Object> shipping
);
```

with:

```java
Quote quote(
        Basket basket,
        DiscountRule discount,
        ShippingRule shipping
);
```

Explain the benefits of domain types for parameter ordering, currency units, readability, testing, and validation. When is a generic abstraction genuinely useful?

### Exercise 21 — Date-Based Policy

A discount is valid only before `expiresAt`. Design it to **read `Instant.now()` in the shell** and pass `Instant checkedAt` into a pure function or build a policy from a time snapshot. Write a test right on the expiration boundary without using `sleep`.

### Exercise 22 — Retry-Safe Design

A HOF takes a callback that may be re-invoked due to CAS retries, such as `AtomicReference.updateAndGet`. Why must the callback not send emails or charge money? Design returning a **command describing the effect** from the computation and executing it at an idempotent boundary.

### Exercise 23 — Real Refactoring Plan

Pick a method with `if/else` across multiple discount types. Write a plan:

1. Identify shared steps.
2. List genuinely varying parts.
3. Write characterization tests.
4. Name callbacks meaningfully.
5. Move one branch to a strategy.
6. Separate I/O from rules.
7. Verify error handling and policy selection authority.
8. Evaluate the code after changes.

Do not merely count lines removed; explain how **adding a new valid policy** can be done without modifying the shared algorithm.

### Self-Check Question

**Should all `if/else` statements be replaced with `Function` or `Predicate` to achieve "functional programming"?**

**No.** HOFs fit when a stable workflow genuinely needs to accept **behavioral variants** and callers are permitted to select those variants. Closed branch sets, short conditions, or formulas differing only in configuration values may be expressed more clearly with `if`, `switch`, or plain data parameters. What matters are **semantics, effect boundaries, correctness, and maintenance cost**, not how many lambdas appear.

## 29. Summary

**Passing behavior via parameters** lets a function keep its shared algorithm while receiving varying rules from outside:

1. **Separate the stable part from the varying part.** `quote` calculates subtotal, enforces invariants, and builds the result; `DiscountRule` and `ShippingRule` supply swappable formulas.
2. **Use tools suited to the contract.** `Function`, `Predicate`, `Comparator`, `Supplier`, and `Consumer` carry distinct meanings; when units or domain rules matter, define a clearly named functional interface.
3. **Keep passed behavior easy to reason about.** Prefer pure policies from immutable data; do not capture mutable objects or embed databases/clocks/notifications inside callbacks.
4. **Protect results and boundaries.** Callbacks can be wrong; the core must validate discounts/fees, while the shell handles rule selection, authorization, I/O, errors, and auditing.
5. **Do not abstract blindly.** `switch` remains great when variants are closed or require exhaustive control; passing a number remains great when only configuration differs.

The value of higher-order functions lies in **making a rule swappable without making the entire flow harder to understand or test**. When boundaries are chosen well, behavior becomes a named, contracted component that can be composed and verified independently.
