# Strategy with Objects and with Parameterized Functions

**Strategy** is a software design approach that allows **swapping an algorithm or processing policy without modifying the main coordinator**. In object-oriented programming (OOP), we typically define an interface and write multiple classes implementing that interface. In a functional programming style, we can pass **a function**—commonly a lambda or method reference in Java—as the strategy. If the algorithm needs additional policies, rates, configuration, or contextual data, those dependencies can be expressed as **parameters of the function**, rather than always being stored inside an object.

The two approaches are **not opposed**: a functional interface in Java is both an **object-oriented interface** and the **target type of a lambda**. The core design question is not “are interfaces or lambdas more modern?”, but rather: **what behavior needs to be substituted, what data must be passed explicitly, what state is retained, and who is responsible for side effects?**

This lesson belongs to the **Object-Oriented Integration** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will connect principles of pure functions, immutable data, higher-order functions, composition, and side-effect control with the Strategy design pattern in Java. The focus is on **Strategy using objects and parameterized functions**, differences in configuration, lifecycles, testing, API evolution, and trade-offs in practice.

Examples use **Java 8 or later**; the first complete example can be placed in a single file `StrategyDemo.java` to run standalone. Subsequent examples reuse the types introduced.

## Learning Objectives

After this lesson, you can:

1. Describe the **Context – Strategy interface – Concrete Strategy** components in the OOP Strategy pattern.
2. Replace a simple Strategy class with a lambda or method reference without **changing the behavioral contract**.
3. Design strategies with explicit parameters of the form `(Input, Config) → Output` or `(Input, Context) → Result`.
4. Distinguish **configuration stored in an object**, **configuration captured by a closure**, and **configuration passed per call**.
5. Choose `Function`, `BiFunction`, `ToLongBiFunction`, or an appropriate **domain functional interface**.
6. Build a **functional core / imperative shell** boundary so computation is easy to test and I/O is isolated.
7. Verify conditions for **purity**, mutable state, error control, concurrency, and composability.
8. Recognize when a class-based Strategy remains better than a lambda or a long, hard-to-read function.

## 1. The Problem: Swapping Discount Calculation Policies

Suppose a sales application needs to calculate the amount due:

\[
\text{amountDue} = \text{subtotal} - \text{discount}.
\]

Discount calculation methods can vary:

- **No discount:** discount amount is 0.
- **Fixed discount:** subtract a configured amount, not exceeding the subtotal.
- **Percentage discount:** computed in basis points (one ten-thousandth), possibly with a minimum threshold and maximum cap.

A quick-to-write but hard-to-extend approach:

```java
long discountCents(Order order, String mode) {
    if ("NONE".equals(mode)) {
        return 0L;
    }
    if ("FIXED".equals(mode)) {
        return Math.min(2_500L, order.subtotalCents());
    }
    if ("RATE".equals(mode)) {
        return Math.multiplyExact(
                order.subtotalCents(), 1_000L
        ) / 10_000L;
    }
    throw new IllegalArgumentException("Unknown mode");
}
```

The illustrative snippet assumes an `Order` class with a `subtotalCents()` method. As policies grow, the coordinator risks turning into a long conditional chain; every algorithm change requires editing this same method.

**Strategy** separates **what needs to be calculated** from **the specific algorithm chosen**:

```text
     Checkout
        |
        | uses a discount calculation strategy
        v
  DiscountStrategy
    /     |      \
   /      |       \
NoDiscount Fixed  Percentage
```

In a functional architecture, we keep the same idea of substituting behavior but can represent the strategy as **a function value**:

```text
checkout(order, rules, selectedDiscountFunction)
                            |
                            v
                  (Order, Rules) -> long
```

Only the **strategy** changes; Checkout's amount validation and final decision do not need to be duplicated per policy.

## 2. OOP Strategy: Objects Implementing an Interface

The classic GoF Strategy form consists of:

1. **Strategy interface** defining the swappable behavior.
2. **Concrete Strategy** implementing different algorithms.
3. **Context** holding or receiving a Strategy and invoking it when needed.

Example:

```java
@FunctionalInterface
interface DiscountStrategy {
    long discountCents(Order order);
}
```

A class holding a fixed discount amount:

```java
final class FixedDiscount implements DiscountStrategy {
    private final long amountCents;

    FixedDiscount(long amountCents) {
        if (amountCents < 0) {
            throw new IllegalArgumentException("Discount cannot be negative");
        }
        this.amountCents = amountCents;
    }

    @Override
    public long discountCents(Order order) {
        return Math.min(amountCents, order.subtotalCents());
    }
}
```

Another class calculating by percentage:

```java
final class PercentageDiscount implements DiscountStrategy {
    private final int basisPoints;

    PercentageDiscount(int basisPoints) {
        if (basisPoints < 0 || basisPoints > 10_000) {
            throw new IllegalArgumentException("Invalid rate");
        }
        this.basisPoints = basisPoints;
    }

    @Override
    public long discountCents(Order order) {
        // Math.multiplyExact reports an error if the product exceeds long range.
        return Math.multiplyExact(
                order.subtotalCents(),
                (long) basisPoints
        ) / 10_000L;
    }
}
```

**Configuration** (`amountCents`, `basisPoints`) resides inside each strategy object as `final` fields. The Context does not need to know the concrete class:

```java
final class Checkout {
    private final DiscountStrategy discountStrategy;

    Checkout(DiscountStrategy discountStrategy) {
        this.discountStrategy = java.util.Objects.requireNonNull(
                discountStrategy
        );
    }

    long amountDueCents(Order order) {
        long discount = discountStrategy.discountCents(order);

        if (discount < 0 || discount > order.subtotalCents()) {
            throw new IllegalArgumentException(
                    "Discount value out of valid range"
            );
        }

        return Math.subtractExact(order.subtotalCents(), discount);
    }
}
```

Note: `Order` should have a non-negative and stable subtotal. Checking inside Checkout acts as a **contract guardrail** even if currently used strategies are valid. It does not remove the need to test each implementation.

### 2.1. Strengths of Object Strategy

- **Polymorphism:** Checkout depends only on the interface, not implementations.
- **Encapsulated configuration:** the object can validate configuration right in the constructor and be reused.
- **Clear names:** `PercentageDiscount` clearly states its responsibility and is easy to find in the codebase.
- **Dependency injection:** a DI framework can supply strategies alongside related services.
- **Lifecycle:** an object can be configured once and used across many calculations.
- **Contract extension:** a class can contain private helper methods, documentation, metadata, or complex implementations.

### 2.2. Points to Consider

If the behavior is just a small expression, creating a separate class, constructor, and field just to implement a SAM can be quite verbose. Some codebases also create too many abstract classes, making it harder to read the actual behavior.

**Objects can have mutable state.** Using a class does not guarantee that a Strategy is pure or concurrency-safe; a class with a call-counter field or an unsynchronized cache can produce results depending on execution schedule.

## 3. Strategy as a Function: Same Interface, No Separate Class Needed

Because `DiscountStrategy` has exactly **one abstract method** (SAM), it is a **functional interface**. Java can construct a `DiscountStrategy` value from a lambda:

```java
DiscountStrategy noDiscount = order -> 0L;

DiscountStrategy fixed = order ->
        Math.min(2_500L, order.subtotalCents());

Checkout checkout = new Checkout(fixed);
```

No `NoDiscount` or `FixedDiscount` classes are needed for inline cases. The same `Checkout` from section 2 still works:

```java
long due = checkout.amountDueCents(
        new Order(20_000L)
);

// due == 17_500L
```

### 3.1. Why Is This Still OOP?

Java does not have free-standing function types in the same way some purely functional languages represent `T → R`. Lambdas are still type-checked against a **target type** that is a functional interface, and callers still invoke a method like `discountCents(order)`.

In other words:

```text
Java lambda  --->  implementation of a functional interface
                        |
                        v
               Strategy per OOP contract
```

Replacing a class with a lambda changes **how behavior is represented**, not removing object-oriented programming from Java.

### 3.2. Method References for Existing Methods

Suppose a rule is named:

```java
final class DiscountFunctions {
    private DiscountFunctions() {}

    static long none(Order order) {
        return 0L;
    }
}

DiscountStrategy strategy = DiscountFunctions::none;
```

Method references fit well when simply forwarding a call to a method. Lambdas are easier to read when fixed arguments or small computations are needed right at the use site.

### 3.3. Using a Lambda Does Not Guarantee Purity

```java
java.util.concurrent.atomic.AtomicInteger calls =
        new java.util.concurrent.atomic.AtomicInteger();

DiscountStrategy withSideEffect = order -> {
    calls.incrementAndGet();
    return 0L;
};
```

The lambda above mutates external state. Although the type contract is still `DiscountStrategy`, the observable outcome of a call includes incrementing the counter. Instrumentation/logging behavior must be separated if the calculation is to be evaluated as a **pure function**.

## 4. Strategy with **Parameterized Functions**: Passing Configuration in the Call

With object Strategy, the discount rate often sits in an object field. With a **parameterized function**, we can accept both the **order** and the **policy**:

```java
@FunctionalInterface
interface DiscountPolicy {
    long discountCents(Order order, DiscountRules rules);
}
```

Corresponding conceptual signature:

\[
\mathrm{DiscountPolicy}:
(\mathrm{Order},\mathrm{DiscountRules})\longrightarrow\mathrm{long}.
\]

Where `DiscountRules` is **explicit** input data, not hidden state read from a static variable, session, or service locator.

Configuration example:

```java
final class DiscountRules {
    private final int basisPoints;
    private final long minimumSubtotalCents;
    private final long maximumDiscountCents;

    DiscountRules(
            int basisPoints,
            long minimumSubtotalCents,
            long maximumDiscountCents
    ) {
        if (basisPoints < 0 || basisPoints > 10_000
                || minimumSubtotalCents < 0
                || maximumDiscountCents < 0) {
            throw new IllegalArgumentException(
                    "Invalid discount configuration"
            );
        }

        this.basisPoints = basisPoints;
        this.minimumSubtotalCents = minimumSubtotalCents;
        this.maximumDiscountCents = maximumDiscountCents;
    }

    int basisPoints() { return basisPoints; }
    long minimumSubtotalCents() { return minimumSubtotalCents; }
    long maximumDiscountCents() { return maximumDiscountCents; }
}
```

A pure function (within the bounds of the example data types) can compute the discount according to the configuration:

```java
static long percentageWithRules(
        Order order,
        DiscountRules rules
) {
    if (order.subtotalCents() < rules.minimumSubtotalCents()) {
        return 0L;
    }

    long raw = Math.multiplyExact(
            order.subtotalCents(),
            (long) rules.basisPoints()
    ) / 10_000L;

    return Math.min(raw, rules.maximumDiscountCents());
}
```

A `DiscountPolicy` can be a method reference:

```java
DiscountPolicy policy = PricingFunctions::percentageWithRules;

long discount = policy.discountCents(
        new Order(20_000L),
        new DiscountRules(1_000, 10_000L, 5_000L)
);

// discount == 2_000L
```

Here `PricingFunctions` is a hypothetical class containing the `static percentageWithRules` method. Inside another class, you can use a method reference to the class defining that method; what matters is that **the number and types of parameters match the SAM**.

### 4.1. Why Are Configuration Parameters Helpful?

- **Dependencies appear in the signature:** readers know the result depends on `Order` and `DiscountRules`.
- **Data-driven testing:** the same function is tested across many configurations without creating multiple classes.
- **No hidden state retained:** avoids accidentally reading “current promotion level” from an external mutable variable.
- **Per-call policy switching:** callers decide which configuration applies to each order.
- **Easier composition:** a higher-order function can accept or produce other `DiscountPolicy` values.

However, adding everything to a long parameter list can also hurt readability. Group parameters belonging to a stable concept into a **value object** like `DiscountRules`.

### 4.2. Do Not Pass an Untyped “General Context”

```java
// Design anti-pattern:
// long discount(Order order, Map<String,Object> context);
```

An arbitrary `Map<String,Object>` makes it hard for the compiler to check whether `basisPoints` exists, has the right type, and holds a valid value. When inputs have a known structure, a **domain data type with explicit fields** is usually better than an untyped parameter bag.

## 5. Complete, Runnable Java 8 Example

The following example demonstrates **both Strategy styles in the same program**. Put all code in `StrategyDemo.java` and compile with Java 8 or later. Data uses **cents** (smallest integer currency unit) and rates use **basis points** (`10_000 = 100%`) to avoid using `double` directly for money calculations.

```java
import java.util.Objects;

public final class StrategyDemo {
    private StrategyDemo() {}

    static final class Order {
        private final long subtotalCents;

        Order(long subtotalCents) {
            if (subtotalCents < 0) {
                throw new IllegalArgumentException("Subtotal must be >= 0");
            }
            this.subtotalCents = subtotalCents;
        }

        long subtotalCents() {
            return subtotalCents;
        }
    }

    static final class DiscountRules {
        private final int basisPoints;
        private final long minimumSubtotalCents;
        private final long maximumDiscountCents;

        DiscountRules(int bps, long minCents, long capCents) {
            if (bps < 0 || bps > 10_000
                    || minCents < 0 || capCents < 0) {
                throw new IllegalArgumentException("Invalid rules");
            }
            this.basisPoints = bps;
            this.minimumSubtotalCents = minCents;
            this.maximumDiscountCents = capCents;
        }

        int basisPoints() { return basisPoints; }
        long minimumSubtotalCents() { return minimumSubtotalCents; }
        long maximumDiscountCents() { return maximumDiscountCents; }
    }

    // Approach 1: object-oriented interface, configuration data
    // can be held inside the implementing class.
    @FunctionalInterface
    interface DiscountStrategy {
        long discountCents(Order order);
    }

    static final class FixedDiscount implements DiscountStrategy {
        private final long cents;

        FixedDiscount(long cents) {
            if (cents < 0) {
                throw new IllegalArgumentException("Negative discount");
            }
            this.cents = cents;
        }

        @Override
        public long discountCents(Order order) {
            return Math.min(cents, order.subtotalCents());
        }
    }

    static final class PercentageDiscount implements DiscountStrategy {
        private final int basisPoints;

        PercentageDiscount(int bps) {
            if (bps < 0 || bps > 10_000) {
                throw new IllegalArgumentException("Invalid rate");
            }
            this.basisPoints = bps;
        }

        @Override
        public long discountCents(Order order) {
            return Math.multiplyExact(
                    order.subtotalCents(), (long) basisPoints
            ) / 10_000L;
        }
    }

    // Approach 2: functional interface with explicit data parameters.
    @FunctionalInterface
    interface DiscountPolicy {
        long discountCents(Order order, DiscountRules rules);
    }

    static long percentageWithRules(
            Order order, DiscountRules rules
    ) {
        if (order.subtotalCents() < rules.minimumSubtotalCents()) {
            return 0L;
        }
        long raw = Math.multiplyExact(
                order.subtotalCents(),
                (long) rules.basisPoints()
        ) / 10_000L;
        return Math.min(raw, rules.maximumDiscountCents());
    }

    // Validation at the coordination boundary.
    static long amountDueCents(Order order, long discountCents) {
        Objects.requireNonNull(order, "order");
        if (discountCents < 0
                || discountCents > order.subtotalCents()) {
            throw new IllegalArgumentException("Invalid discount");
        }
        return Math.subtractExact(
                order.subtotalCents(), discountCents
        );
    }

    static long checkoutWithObject(
            Order order, DiscountStrategy strategy
    ) {
        Objects.requireNonNull(strategy, "strategy");
        return amountDueCents(
                order, strategy.discountCents(order)
        );
    }

    static long checkoutWithFunction(
            Order order, DiscountRules rules, DiscountPolicy policy
    ) {
        Objects.requireNonNull(rules, "rules");
        Objects.requireNonNull(policy, "policy");
        return amountDueCents(
                order, policy.discountCents(order, rules)
        );
    }

    // Fix configuration, returning a single-parameter strategy.
    static DiscountStrategy bind(
            DiscountPolicy policy, DiscountRules rules
    ) {
        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(rules, "rules");
        return order -> policy.discountCents(order, rules);
    }

    public static void main(String[] args) {
        Order order = new Order(20_000L);

        DiscountStrategy object = new FixedDiscount(2_500L);
        System.out.println(checkoutWithObject(order, object));
        // 17500

        DiscountStrategy lambda = o ->
                Math.min(2_500L, o.subtotalCents());
        System.out.println(checkoutWithObject(order, lambda));
        // 17500

        DiscountRules rules = new DiscountRules(
                1_000, 10_000L, 5_000L
        );
        DiscountPolicy function = StrategyDemo::percentageWithRules;

        System.out.println(
                checkoutWithFunction(order, rules, function)
        ); // 18000

        DiscountStrategy bound = bind(function, rules);
        System.out.println(checkoutWithObject(order, bound));
        // 18000

        DiscountStrategy percentageObject =
                new PercentageDiscount(1_000);
        System.out.println(
                checkoutWithObject(order, percentageObject)
        ); // 18000
    }
}
```

### 5.1. Same Behavior-Swapping Mechanism, Different Places for Data

| Version | Behavior | Configuration | Invocation |
|---|---|---|---|
| `FixedDiscount` class | Object method | `cents` field validated in constructor | `strategy.discountCents(order)` |
| `DiscountStrategy` lambda | Lambda | Can be a constant or captured value | `strategy.discountCents(order)` |
| Two-parameter `DiscountPolicy` | Function/lambda/method reference | `DiscountRules` passed at each call | `policy.discountCents(order, rules)` |
| `bind(policy,rules)` | Lambda created from two-arg function | Closure holds `rules` | `bound.discountCents(order)` |

All four approaches can be valid. What to choose is **which data is stable for the object's lifecycle**, which data varies **per request**, and what needs to appear in the signature.

### 5.2. Scope of the Monetary Example

The example intentionally uses `Math.multiplyExact` to report overflow on the intermediate product. For very large monetary values, `subtotal × basisPoints` can overflow even if the quotient after dividing by `10_000` would fit in `long`. Real applications may use `BigInteger` or `BigDecimal`, explicit rounding policies, and domain range checks. What matters in this lesson is **Strategy structure and explicitness of parameters**, not a complete currency library.

## 6. Three Places to Put Configuration: Fields, Closures, and Parameters

This is the largest practical difference among ways of representing Strategy.

### 6.1. Configuration Stored in an Object Field

```java
DiscountStrategy strategy = new PercentageDiscount(1_000);
```

The constructor takes the rate and stores it in a `final` field. Each time `discountCents(order)` runs, the strategy uses the configured rate.

Suitable when:

- A strategy object is created **once** and used across many calls.
- Configuration has its own lifecycle and needs constructor validation.
- The class has multiple helper methods or related metadata.

### 6.2. Configuration Captured by a Closure

```java
int basisPoints = 1_000;

DiscountStrategy strategy = order ->
        Math.multiplyExact(
                order.subtotalCents(), (long) basisPoints
        ) / 10_000L;
```

The local variable `basisPoints` captured by the lambda must be `final` or **effectively final**. It is not reassigned within the scope of the enclosing method.

No concrete class is needed here, yet **configuration still exists**: the lambda references the captured value. Do not confuse “no explicitly declared field” with “a function has no dependencies.”

### 6.3. Configuration Passed Explicitly

```java
DiscountPolicy policy = (order, rules) -> {
    long raw = Math.multiplyExact(
            order.subtotalCents(),
            (long) rules.basisPoints()
    ) / 10_000L;
    return Math.min(raw, rules.maximumDiscountCents());
};
```

At the call site, `rules` is part of the **computation's input**. This is easy to reason about when configuration varies per customer, promotion, or region.

### 6.4. Configuration Changing Later: Intentional Difference

```java
final class MutableSettings {
    volatile int basisPoints = 1_000;
}

MutableSettings settings = new MutableSettings();

DiscountStrategy dynamic = order ->
        Math.multiplyExact(
                order.subtotalCents(),
                (long) settings.basisPoints
        ) / 10_000L;

settings.basisPoints = 2_000;
```

The lambda captures **the reference `settings`**, not an immutable copy of every field inside it. Subsequent calls can see the new rate. If results depend on changing state, this lambda is **not pure** with respect to the single `Order` input.

Conversely, passing an immutable `DiscountRules` into `DiscountPolicy` for each calculation clarifies the **configuration version used for the order**. To guarantee consistency within a single request, the orchestration boundary should snapshot/read the configuration once, then pass the same value to computation steps.

### 6.5. Comparison Table

| Criterion | Object holding field | Lambda capture | Function taking configuration |
|---|---|---|---|
| Where data lives | Inside Strategy object | Closure scope | Call parameter |
| Varies per request | Must create/swap object or read varying state | Must create new lambda or capture mutable | Pass corresponding rules |
| Dependencies visible in SAM signature | Not necessarily | Not necessarily | **Yes** |
| Configuration validation | Constructor | When creating closure or inside lambda | Value object constructor / call boundary |
| Testing multiple configs | Create multiple instances | Create multiple closures | Call same function with different data |
| Purity | Achievable | Achievable | Dependencies easier to see, though not guaranteed |

**Adding more parameters is not always better.** When a rate is a stable characteristic of a named strategy, a `final` field can express intent better than forcing every caller to keep passing the same value.

## 7. Partial Application: From a Two-Parameter Function to a One-Parameter Strategy

Suppose we have a function:

\[
f : (Order,Rules) \rightarrow Money.
\]

If `rules` is already known, we want a function taking only `Order`:

\[
g(order)=f(order,rules).
\]

In Java, a lambda can be used to **fix one argument**:

```java
static DiscountStrategy configure(
        DiscountPolicy policy,
        DiscountRules rules
) {
    return order -> policy.discountCents(order, rules);
}
```

This is **partial application**: creating a new function from a multi-parameter function by supplying some arguments in advance. It relates to currying, yet simply using a lambda does **not** fully transform every multi-parameter function into a chain of single-parameter functions.

Usage example:

```java
DiscountRules holiday = new DiscountRules(
        1_500, 25_000L, 7_000L
);

DiscountPolicy percentage = StrategyDemo::percentageWithRules;

DiscountStrategy holidayStrategy = configure(
        percentage, holiday
);

long discount = holidayStrategy.discountCents(
        new Order(40_000L)
);

// discount == 6_000L
```

`holidayStrategy` is built from a two-parameter function yet can be passed into legacy APIs expecting only `DiscountStrategy`. This is a **practical bridge between OOP design and parameterized functions**.

### 7.1. Important Condition on Captured Data

If `rules` is an **immutable value object**, fixing configuration can produce a strategy with stable behavior. If `rules` contains a mutable list or allows updates via setters, later calls can still differ from earlier ones. Reference capture **does not equal a deep snapshot**.

## 8. Choosing Standard Interfaces vs. Domain Functional Interfaces?

Java can express a two-parameter strategy using standard interfaces:

```java
import java.util.function.BiFunction;
import java.util.function.ToLongBiFunction;

BiFunction<Order, DiscountRules, Long> boxed =
        (order, rules) -> 0L;

ToLongBiFunction<Order, DiscountRules> primitive =
        (order, rules) -> 0L;

long amount = primitive.applyAsLong(
        new Order(20_000L),
        new DiscountRules(1_000, 0L, 5_000L)
);
```

`BiFunction<Order,DiscountRules,Long>` uses `Long` so it incurs boxing/unboxing; `ToLongBiFunction<Order,DiscountRules>` returns `long` directly. For a small technical transformation, these may be **good enough**.

However, the signature:

```java
long checkout(
        Order order,
        DiscountRules rules,
        ToLongBiFunction<Order, DiscountRules> f
);
```

does not state whether `f` is a **discount**, **shipping fee**, or **tax**. A domain interface:

```java
@FunctionalInterface
interface DiscountPolicy {
    long discountCents(Order order, DiscountRules rules);
}
```

helps prevent callers from accidentally passing a **strategy variable of another domain type** and gives a place to document units, value ranges, calculation laws, and errors.

### 8.1. Do Not Create New Types Just to Rename `apply`

If a custom interface is merely:

```java
@FunctionalInterface
interface MyBiFunction<A, B, R> {
    R call(A a, B b);
}
```

without domain meaning, it merely duplicates `BiFunction`. Create a custom interface when **the name or contract genuinely adds information**.

### 8.2. Avoid Overloading Two SAMs with the Same Shape

```java
@FunctionalInterface
interface TaxPolicy {
    long taxCents(Order order, DiscountRules rules);
}

void use(DiscountPolicy discount) {}
void use(TaxPolicy tax) {}

// Can be ambiguous at call sites:
// use((order, rules) -> 0L);
```

Both SAMs have the same parameter count and types and the same return type. An inline lambda does not always let the compiler pick an overload. The API is easier to use with **two distinct method names**, such as `useDiscountPolicy` and `useTaxPolicy`, or when callers declare a variable with an explicit target type first.

## 9. Choose the Strategy at the Boundary, Not Repeating Conditionals in the Core

A good design **selects the policy upfront** and passes it into where calculation happens:

```java
enum DiscountMode {
    NONE, FIXED, RATE
}

static DiscountStrategy choose(
        DiscountMode mode,
        long fixedCents,
        int basisPoints
) {
    switch (mode) {
        case NONE:
            return order -> 0L;
        case FIXED:
            return new FixedDiscount(fixedCents);
        case RATE:
            return new PercentageDiscount(basisPoints);
        default:
            throw new IllegalArgumentException("Unknown discount mode");
    }
}
```

The `choose` function above is an illustrative snippet in the same scope as the defined `DiscountStrategy`, `FixedDiscount`, and `PercentageDiscount` types. Applications can switch at the **strategy-selection boundary**; what matters is not scattering the same switch across every pricing, reporting, or order-processing step.

### 9.1. Why Shouldn't Every `if` and `switch` Be Eliminated?

In OOP and FP alike, choosing among states must still be expressed somewhere. Strategy helps **isolate the selection point** and makes the rest depend only on the behavioral contract.

If there are only two modes and they rarely change, a clear `if` is sometimes simpler than a complex Strategy system. Design patterns should solve **real variation**, not be applied just to hide conditional statements.

### 9.2. Read External Configuration Exactly Once

Suppose rates live in a config server or database. A sensible processing flow:

```text
HTTP request
     |
     v
Read Order + Policy Config data
     |
     v
Validate -> build immutable value objects
     |
     v
Select DiscountPolicy / DiscountStrategy
     |
     v
Calculate amount in pure core
     |
     v
Persist result / call payment (I/O boundary)
```

Reading policy from the environment is a **side effect**, so place it near the boundary. Calculations written as functions receiving explicit data will be easy to reproduce in tests and audits.

## 10. Functional Core, Imperative Shell, and Dependency Injection

**Functional core / imperative shell** is a fitting organization when integrating OOP and FP:

- **Functional core:** contains computations that take values and return values, mutate no external data, and do not self-fetch time or read the network.
- **Imperative shell:** manages I/O, transactions, retries, logging, reading configuration, and calling business functions.

A service can hold an injected policy:

```java
final class PricingService {
    private final DiscountPolicy policy;

    PricingService(DiscountPolicy policy) {
        this.policy = java.util.Objects.requireNonNull(policy);
    }

    long amountDue(Order order, DiscountRules rules) {
        long discount = policy.discountCents(order, rules);
        return StrategyDemo.amountDueCents(order, discount);
    }
}
```

The coordination layer handles wiring:

```java
DiscountPolicy policy = StrategyDemo::percentageWithRules;
PricingService service = new PricingService(policy);

Order order = new Order(20_000L);
DiscountRules rules = new DiscountRules(
        1_000, 10_000L, 5_000L
);

long due = service.amountDue(order, rules); // 18_000
```

`PricingService` is an **object-oriented object** holding a **function value**. This is an example of the two approaches working together:

- Use a class to represent the **role of an application component**.
- Use a function to represent the **data transformation algorithm**.
- Use a value object to represent **business configuration**.

### 10.1. DI Does Not Require a Large Container

In the example, the dependency is passed via the constructor. That is already **dependency injection**. A DI framework can help manage lifecycles, but it is not needed to apply this principle. For a small tool or readable module, passing arguments in constructors/methods can be clearer than complex annotation setups.

### 10.2. Purity Depends on the Implementation

`PricingService` accepts any `DiscountPolicy`. Nothing stops a caller from passing:

```java
DiscountPolicy unstable = (order, rules) ->
        System.currentTimeMillis() % 100L;
```

This function depends on the clock and is impure with respect to `(order,rules)`. **A functional interface only checks type shape**, not purity, determinism, concurrency safety, or business rules. If those properties matter, establish appropriate contracts, reviews, and tests.

## 11. Composing Multiple Strategies: When Are There Clear Laws?

Because functions are values, they can be **accepted, selected, and composed**. However, composition is not simply summing the results of two policies.

Suppose the requirement is: “pick the larger discount between two policies,” not stack two discounts. We can build a higher-order function:

```java
static DiscountPolicy bestOf(
        DiscountPolicy first,
        DiscountPolicy second
) {
    java.util.Objects.requireNonNull(first);
    java.util.Objects.requireNonNull(second);

    return (order, rules) -> Math.max(
            first.discountCents(order, rules),
            second.discountCents(order, rules)
    );
}
```

Usage:

```java
DiscountPolicy noDiscount = (order, rules) -> 0L;

DiscountPolicy fixedDiscount = (order, rules) ->
        Math.min(1_500L, order.subtotalCents());

DiscountPolicy percentage =
        StrategyDemo::percentageWithRules;

DiscountPolicy best = bestOf(fixedDiscount, percentage);

long discount = best.discountCents(
        new Order(20_000L),
        new DiscountRules(1_000, 0L, 5_000L)
);

// discount == 2_000L
```

### 11.1. Laws When Strategies Are Pure and Valid

For functions returning non-negative discount amounts with pure behavior, `bestOf` applies `max` over the results:

\[
\begin{aligned}
\max(\max(a,b),c) &= \max(a,\max(b,c)),\\
\max(a,b) &= \max(b,a),\\
\max(a,a) &= a.
\end{aligned}
\]

Hence choosing the larger is associative, commutative, and idempotent in terms of **result values**. A strategy returning `0` is the identity element on the domain of **non-negative discounts**:

\[
\max(a,0)=a \quad\text{when }a\ge0.
\]

Those laws are **not enough** to refactor unconditionally if each Strategy reads time, calls APIs, or mutates state: changing call order or count can alter observable behavior, even if the final value happens to be the same.

### 11.2. Do Not Arbitrarily “Combine” Two Discounts by Addition

```java
DiscountPolicy dangerousStack = (order, rules) ->
        first.discountCents(order, rules)
        + second.discountCents(order, rules);
```

This snippet illustrates the idea, where `first` and `second` are two policies in scope. Adding two discounts risks:

- The sum can **exceed the order subtotal**.
- `long` addition can overflow.
- Business rules may forbid stacking two promotions.
- Some policies calculate percentages on the **amount after the first discount**, not on the original subtotal.

Therefore, before defining composition, establish **business semantics**, ordering, cap rules, and errors. Do not default to a familiar operator just because functions compose easily.

### 11.3. “Strategy” and “Pipeline” Are Not Exactly the Same

A Strategy is usually **one interchangeable algorithm choice**. A pipeline is a **sequence of steps executed in order**. A higher-order function can use a Strategy inside a pipeline, but there is no reason every pipeline must be wrapped as a Strategy, or every Strategy structured as a sequence of steps.

## 12. Error Handling: Distinguish Missing Data, Rejection, and Technical Failures

A pricing Strategy can fail in several ways:

1. **Invalid input data**: negative subtotal, out-of-range rate.
2. **Discount not applicable**: discount is 0, yet the calculation is valid.
3. **Calculation failure**: multiplication exceeds `long` range.
4. **Technical failure** if the Strategy interacts with the environment: network failure, unreadable configuration.

These cases **must not be conflated**:

```java
// Semantically wrong if every error becomes discount 0:
DiscountPolicy hideErrors = (order, rules) -> {
    try {
        return StrategyDemo.percentageWithRules(order, rules);
    } catch (RuntimeException ex) {
        return 0L;
    }
};
```

Here a 0 discount can be misinterpreted as “ineligible,” when in fact a calculation error occurred. Where money matters, masking errors can produce inconsistent pricing and make investigation difficult.

### 12.1. `Optional` When a Strategy May Return No Value

If a strategy means “find a suggested price if available,” a type like:

```java
@FunctionalInterface
interface OptionalQuotePolicy {
    java.util.Optional<Long> quoteCents(
            Order order, DiscountRules rules
    );
}
```

can fit when **having no quote** is a normal case. Yet `Optional.empty()` does not explain **why**; if you need to distinguish missing data, ineligibility, and infrastructure failures, use an error-carrying result type like `Result<Quote,QuoteError>` or a specific business result object.

### 12.2. Checked Exceptions from an I/O Strategy

```java
@FunctionalInterface
interface RemoteQuoteStrategy {
    long quoteCents(Order order)
            throws java.io.IOException;
}
```

This is still a valid SAM and works with compatible lambdas or method references. However, standard `Function<Order,Long>` **does not declare `IOException`**, so the two interfaces cannot be swapped arbitrarily.

When a Strategy calls an external system, be explicit about retries, timeouts, cancellation, and idempotency. Do not call an I/O-dependent function a pure function just because it is passed as a lambda.

## 13. State, Lifecycles, and Concurrency Safety

### 13.1. Object Strategy Can Hold State

```java
final class CountingDiscount implements DiscountStrategy {
    private int calls;

    @Override
    public long discountCents(Order order) {
        calls++;
        return 0L;
    }

    int calls() { return calls; }
}
```

`CountingDiscount` is unsafe when multiple threads update `calls` without synchronization. Even in single-threaded use, the strategy's observable behavior depends on call count. If counting is an operational requirement, separate the counter from the calculation or design a dedicated instrumentation wrapper.

### 13.2. Closures Can Also Capture Mutable State

```java
java.util.List<String> audit = new java.util.ArrayList<>();

DiscountStrategy auditStrategy = order -> {
    audit.add("discount requested");
    return 0L;
};
```

The variable `audit` may be *effectively final*, yet the `ArrayList` object remains mutable. Do not infer that because “lambdas only capture final variables,” all data they use is immutable. In a concurrent context, the example above can also cause races.

### 13.3. Parameterized Functions Are Not Automatically Pure Either

```java
DiscountPolicy mutateAndCalculate = (order, rules) -> {
    sharedCounter.incrementAndGet(); // Hypothetical external state.
    return 0L;
};
```

Explicitly passing `rules` does not prevent a callback from reading a hidden service or mutating a `static` field. To achieve a pure core, follow a **design rule**: data dependencies pass through parameters or captured value objects, while I/O lives at the boundary.

### 13.4. Both Stateless Objects and Fixed Closures Can Be Shared

A class instance containing only `final` fields pointing to immutable data, or a closure capturing immutable values, **can** be safely reused across threads, provided called helpers satisfy corresponding contracts. Do not pick lambdas just for thread safety, or avoid classes assuming objects always hold mutable state.

## 14. Testing: One Contract Across Representations

One benefit of Strategy is **testing coordination independently of algorithms**, while testing each algorithm separately.

### 14.1. Testing an Object Strategy

```java
Order order = new Order(20_000L);
DiscountStrategy fixed = new FixedDiscount(2_500L);

long due = StrategyDemo.checkoutWithObject(order, fixed);

if (due != 17_500L) {
    throw new AssertionError("Wrong fixed discount");
}
```

### 14.2. Testing a Parameterized Function with Data

```java
DiscountPolicy policy = StrategyDemo::percentageWithRules;

DiscountRules rules = new DiscountRules(
        1_000, 10_000L, 5_000L
);

long due = StrategyDemo.checkoutWithFunction(
        new Order(20_000L), rules, policy
);

if (due != 18_000L) {
    throw new AssertionError("Wrong percentage discount");
}
```

Vary `rules` to check:

- **Below threshold:** `new Order(5_000L)` with min `10_000L` must give zero discount.
- **Cap limit:** large subtotal and low cap must not exceed cap.
- **Rate boundaries:** 0 and `10_000` basis points.
- **Rounding:** integer division result per chosen policy.
- **Overflow:** `Math.multiplyExact` reports an error when the product is unrepresentable.

### 14.3. Injecting a Fake Strategy to Test Coordination

```java
DiscountPolicy alwaysFiveHundred =
        (order, rules) -> 500L;

long due = StrategyDemo.checkoutWithFunction(
        new Order(2_000L),
        new DiscountRules(0, 0L, 0L),
        alwaysFiveHundred
);

if (due != 1_500L) {
    throw new AssertionError("Wrong checkout");
}
```

The fake here needs no class and no mock framework. It tests the **Checkout contract**: accepting a valid discount and subtracting it from the subtotal. To test that Checkout rejects strategies returning negative numbers or amounts exceeding the subtotal, simply pass the corresponding lambdas.

### 14.4. Testing Guardrails at the Context

```java
boolean rejected = false;

try {
    StrategyDemo.checkoutWithObject(
            new Order(1_000L),
            order -> 2_000L
    );
} catch (IllegalArgumentException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError("Did not reject excessive discount");
}
```

Key point: the Context should not assume every implementation is flawless. **Output checks at the boundary** make the system contract stronger as implementations grow.

### 14.5. Property Laws for a Pure Strategy

Beyond example cases, we can state properties to test:

\[
0 \le \operatorname{discount}(o,r) \le \operatorname{subtotal}(o).
\]

With fixed valid rates and a side-effect-free policy:

\[
\operatorname{discount}(o,r)
=\operatorname{discount}(o,r)
\]

for the same input pair and arithmetic rules. This expresses **determinism** of results with respect to inputs, not a test of “comparing a function to itself” under single execution. Property-based testing can generate many `Order` and `DiscountRules` values to check invariants, combined with reasoning about overflow and rounding.

## 15. When Is a Strategy Class Better Than a Lambda?

Do not confuse “functions are values” with “all Strategy classes are redundant.”

A concrete class is usually more suitable when:

- **Configuration has many fields** and the constructor needs complex invariant validation.
- The implementation involves **multiple helper methods** or a long algorithm worthy of a name.
- A **role with a clear lifecycle** is needed, holding an intentionally designed cache, resource, or metadata.
- A DI framework must manage dependencies, scopes, or lifecycles.
- The strategy needs **multiple related behaviors**, and forcing everything into a single SAM no longer fits the model.
- A stable extension point is needed across modules/teams.

Conversely, lambdas/parameterized functions are usually more suitable when:

- Behavior is a **short calculation**, clear and easy to test inline.
- You want to create a strategy via **partial application** from a general function.
- You need to pass policies as arguments to higher-order functions **without creating many small classes**.
- Configuration data varies per request and should be **passed explicitly**.
- A pipeline or workflow only needs a simple callback per step.

### 15.1. If a Strategy Has Multiple Behaviors, Do Not Force a Fake SAM

Suppose a shipping plugin must:

1. Check shipping availability.
2. Calculate fees.
3. Schedule pickup.
4. Cancel pickup on failure.

This is no longer obviously a single `Order → Money` behavior. A **multi-method object interface** or a group of interfaces expresses this better. Scheduling and cancellation usually involve I/O and lifecycle contracts and should not be stuffed into one big lambda just to preserve a “functional” appearance.

### 15.2. Avoid Building a “Strategy System” for a Simple Check

If the program only needs:

```java
boolean qualifies(Order order) {
    return order.subtotalCents() >= 10_000L;
}
```

with no need to swap policies, creating multiple interfaces, factories, and registries can make the program **harder to read**. Apply Strategy only when behavior genuinely has **multiple variants** or needs flexible injection.

## 16. Common OOP–FP Integration Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Creating a class for every one-line lambda | Many tiny classes adding no meaning | Keep lambdas for short behavior |
| Stuffing large logic into a long lambda | Hard to read, hard to test | Extract named method or Strategy class |
| Forcing every callback to use `Function<Object,Object>` | Loses domain type information | Use specialized SAM or properly typed generics |
| Using mutable global config across Strategies | Results depend on timing and environment | Pass configuration/value objects per request |
| Holding mutable references and calling it “immutable Strategy” | Captured data/fields still change | Defensive copies and immutability contracts |
| Swapping class for lambda and claiming “pure” | Side effects may remain | Separate I/O and check dependencies |
| Combining policies by arbitrary addition | Exceeds cap, overflows, breaks rules | Define explicit composition semantics |
| Overloading multiple SAMs of identical shape | Ambiguous lambda call sites | Use distinct method names per responsibility |
| Swallowing exceptions in Strategy and returning 0 | Hides calculation errors as “no discount” | Use structured error policies |
| Testing only implementations and not the Context | Buggy Strategy can break whole system | Validate outputs at Checkout boundary |

## 17. Decision Process in Real Design

A development team can use the following process:

1. **Identify points of variation:** which algorithms truly need swapping by config, user, or environment?
2. **Write the input/output contract:** monetary units, missing values, valid ranges, exceptions, and side effects.
3. **Model configuration data:** object field, fixed closure, or explicit parameter; consider lifecycles.
4. **Choose Strategy shape:** a named SAM or multiple related behaviors? Should standard `Function`/`BiFunction` be used?
5. **Define the Context:** coordinator selecting/invoking the strategy without knowing algorithm details.
6. **Isolate I/O:** read config, send payments, and persist results outside the pure calculation core where appropriate.
7. **Design composition:** do we need “best of,” “sequential,” “stacked,” or “fallback”? Define specific laws.
8. **Test:** test all implementations, the Context, boundary data, config changes, and concurrent cases.
9. **Evaluate costs:** class count, readability, allocations, boxing, and DI framework needs; optimize based on measurements.
10. **Keep APIs stable:** avoid adding new abstract methods to an interface already used as a SAM, as it breaks existing lambdas.

**A good outcome** is that callers can swap strategies with an object or function appropriately, clearly see which data affects the calculation, and never need to edit the coordinator whenever a new pricing method is added.

## 18. Self-Check Exercises

**Question 1.** In GoF Strategy, what are the roles of Context, Strategy interface, and Concrete Strategy? Relate them to the Checkout example.

**Question 2.** Given `DiscountStrategy` with SAM `long discountCents(Order)`, write a no-discount lambda and a lambda for a fixed 1,000-cent discount not exceeding subtotal.

**Question 3.** If a `PercentageDiscount` class has a `final` `basisPoints` field, where does configuration live? Compare this with a lambda capturing a local variable and with `DiscountPolicy.discountCents(order,rules)`.

**Question 4.** Write a functional interface named `TaxCalculator` taking `Order` and `TaxRules` and returning `long`. Why can a dedicated type name be more readable than `BiFunction<Order,TaxRules,Long>`?

**Question 5.** Explain why `configure(policy,rules)` going from a two-parameter function to a one-parameter function is **partial application**. What happens if `rules` holds mutable state?

**Question 6.** Given subtotal 20,000 cents, rate 10% (1,000 bps), threshold 10,000, cap 5,000. Calculate the discount and amount due.

**Question 7.** Why does `Order` using a `long` subtotal not automatically guarantee all monetary calculations are accurate? Name two things that need control.

**Question 8.** A lambda reads `System.currentTimeMillis()` to decide the discount percentage. Can it be called a pure function just because it is assigned to a functional interface?

**Question 9.** When should you keep a Strategy class instead of using a lambda? State at least three situations.

**Question 10.** Two interfaces `DiscountPolicy` and `TaxPolicy` both have signature `(Order,Rules) → long`. Why can two overloads named `use(...)` be ambiguous with an inline lambda?

**Question 11.** To choose the larger discount between two policies, write a higher-order function `bestOf`. What laws does this composition satisfy when policies are pure and results are non-negative?

**Question 12.** Why should you not default to adding two discounts together and subtracting from subtotal? What business or arithmetic errors can occur?

**Question 13.** A Context is passed a Strategy returning `-100` or `subtotal + 1`. Which layer should check and how should it react?

**Question 14.** To test Checkout independently of real discount calculations, is a complex mock class required? Provide a fake using a lambda.

**Question 15.** A service must make a network call to fetch rates before calculating. Describe how to split **functional core** and **imperative shell**.

**Question 16.** If a Strategy calculates fees, sends an HTTP request, and handles retries, what are the drawbacks of forcing all of it into a `Function<Order,Long>`? Propose a clearer organization.

<details>
<summary>Suggested Answers</summary>

1. Context (`Checkout`) orchestrates and invokes the contract; Strategy interface (`DiscountStrategy`) describes the discount operation; Concrete Strategies (`FixedDiscount`, `PercentageDiscount`) implement the algorithms. Context does not need to know concrete classes.
2. `DiscountStrategy none = order -> 0L;` and `DiscountStrategy fixed = order -> Math.min(1_000L, order.subtotalCents());`.
3. The object holds it in a `final` field. A lambda captures values/references from outer scope; a parameterized function receives `rules` on each call. All three differ in lifecycle and observability of changes.
4. `@FunctionalInterface interface TaxCalculator { long taxCents(Order order, TaxRules rules); }`. The domain type makes clear this is **tax calculation**, not an arbitrary number function, and can carry unit/error contracts.
5. Partial application fixes `rules` to produce a new function taking only `order`. If `rules` is mutable, the closure can still observe later modifications, failing to guarantee an immutable snapshot.
6. Discount `20_000 × 1_000 / 10_000 = 2_000` cents, within cap; amount due `18_000` cents.
7. `long` can overflow in intermediate multiplications and integer division rounds per a single policy; overflow and rounding/domain range rules must be checked.
8. No. It depends on external time and can return different results for the same input; a functional interface only checks the signature.
9. Examples: multi-field config with complex validation; long implementation with helpers; lifecycle/resource management; DI framework; interface needing multiple related methods.
10. Both SAMs share the same shape, so an untyped lambda can match either. Use separate method names or variables with explicit target types.
11. `return (o,r) -> Math.max(a.discountCents(o,r), b.discountCents(o,r));`. By value on non-negative discounts, max is associative, commutative, idempotent, with 0 as identity.
12. Can exceed subtotal, cause overflow, violate non-stacking rules, or miscalculate the base for applying rates and caps.
13. Context/Checkout should reject results outside `0..subtotal` with an explicit error, instead of silently accepting negative discounts or negative amounts due.
14. No. `DiscountPolicy fake = (o,r) -> 500L;` suffices to test Checkout for valid inputs; also test fakes returning out-of-range values.
15. Shell reads rates over the network and handles errors/timeouts; creates immutable `DiscountRules`; core takes `Order`, `rules`, and Strategy to calculate without network calls; shell persists results or triggers payment.
16. A single callback hides multiple responsibilities and fails to specify I/O, errors, retries, and idempotency contracts. Split into a pure `QuoteCalculator` and a separate network service interface, orchestrated by a service.

</details>

## Key Takeaways

- **Strategy in OOP** uses objects implementing an interface; **Strategy in functional style** uses lambdas, method references, or parameterized functions to vary behavior.
- In Java, both approaches **can share the same functional interface**: classes and lambdas are both valid implementations of a SAM contract.
- **Configuration data** can live in a field, closure, or per-call parameter; choose based on lifecycle, transparency, and testing needs—not syntactic preference.
- **Partial application** binds function parameters to create a new Strategy, serving as a practical bridge between parameterized functions and single-parameter OOP APIs.
- **Functional core / imperative shell** integrates OOP with pure functions: services orchestrate I/O, while calculation rules accept explicit data and return testable results.
- **No syntax automatically guarantees purity, immutability, or thread safety.** Always inspect captured state, mutable fields, exceptions, composition laws, and side-effect boundaries.
- **Choose the form that serves readability and contracts**: classes for strategies with lifecycles or large logic; lambdas for short behavior; parameterized functions for explicit data dependencies.
