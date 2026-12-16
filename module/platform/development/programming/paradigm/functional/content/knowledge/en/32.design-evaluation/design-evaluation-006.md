# When to Choose Higher-Order Functions, Strategy Objects, or Loops?

When evaluating a software design, we often face three ways to express the same requirement: passing a **higher-order function** (*HOF*), creating a **Strategy object**, or writing an explicit **loop**. For instance, an application must traverse order lines, pick eligible lines under a policy, and compute a total. We could pass a predicate into a processing function, create a class representing the policy, or write a `for` loop with an `if` condition.

None of these choices is automatically “modern”, “pure”, or “fastest”. Each answers a slightly different question:

- **Higher-order function:** *Which behavior varies and should be passed into the processing step?*
- **Strategy object:** *Which policy has identity, configuration, multiple operations, or a lifecycle that should be modeled?*
- **Loop:** *How should data be traversed, accumulated, exited early, or updated locally?*

More importantly, **the three options are not mutually exclusive**. A higher-order function can contain a loop; a Strategy object can be implemented by a pure function; a loop can call a strategy or callback. Functional programming thinking helps evaluate **value contracts, composability, purity, and side effects** without turning pattern names into goals in themselves.

This lesson belongs to the **Design Evaluation** chapter of the **FUNCTIONAL_PROGRAMMING** module, connecting pure functions, immutable data, higher-order functions, composition, folds, lazy evaluation, and effect management to everyday engineering decisions. Main examples use **Java 8+** so they run on common JDKs; **TypeScript** snippets illustrate the same ideas with functions-as-values and object interfaces. Exercises aim at **justifying choices** rather than merely writing three syntactic variants.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **passing behavior** (HOF/Strategy) from **how data is traversed** (loop/Stream).
2. Explain why a Strategy can be represented as an object or a lambda, and how the two representations differ in trade-offs.
3. Choose HOFs when behavior is small, stable, highly composable, and needs little lifecycle management.
4. Choose Strategy objects when a policy has **domain identity, multiple related operations, configuration, or a usage protocol**.
5. Choose loops for straightforward linear processing, explicit ordering, early exit, step-by-step error checks, or profiled hot paths.
6. Implement the same calculation all three ways while ensuring they are **semantically equivalent**.
7. Distinguish **pure functions**, side-effecting callbacks, stateful strategies, and local accumulator variables.
8. Evaluate readability, extensibility, testability, performance, allocations, debugging, thread safety, and error handling.
9. Spot anti-patterns like overengineering, boolean flags, service locators, hidden state, and parallel streams with side effects.
10. Justify a design decision using **context, criteria, measured data, and accepted limitations**.

## 1. Three Tools Operating on Different Design Axes

### 1.1. Higher-Order Function: Behavior as an Argument

A **higher-order function** is a function that takes another function or returns one. Example:

~~~typescript
function select<T>(
  values: ReadonlyArray<T>,
  accepted: (value: T) => boolean
): T[] {
  return values.filter(accepted);
}

const positive = select([3, -2, 7, 0], n => n > 0);
console.log(positive); // [3, 7]
~~~

`select` knows **how to filter** a collection of elements; the caller decides **what qualifies as selected**. That is *parameterizing behavior*: turning a point of variation into a parameter.

Java expresses this via **`Predicate<T>`**, **`Function<T,R>`**, **`Consumer<T>`**, **`Supplier<T>`**, **`UnaryOperator<T>`**, **`Comparator<T>`**, and primitive functional interfaces such as **`LongPredicate`**.

### 1.2. Strategy Object: An Encapsulated Policy

~~~java
interface EligibilityPolicy {
    boolean accepts(long amountMinor);
    String policyCode();
}

final class MinimumAmountPolicy
        implements EligibilityPolicy {
    private final long minimumMinor;

    MinimumAmountPolicy(long minimumMinor) {
        if (minimumMinor < 0) {
            throw new IllegalArgumentException("Negative minimum");
        }
        this.minimumMinor = minimumMinor;
    }

    @Override
    public boolean accepts(long amountMinor) {
        return amountMinor >= minimumMinor;
    }

    @Override
    public String policyCode() {
        return "MINIMUM_AMOUNT";
    }
}
~~~

A **Strategy** represents a replaceable algorithm or policy. Here, the object holds a validated **`minimumMinor`** and exposes a policy code. When an application needs several related behaviors, the Strategy interface can evolve with explicit attention to compatibility.

**Note:** an object with strategy methods does not imply shared mutable state. If it holds only immutable `final` data and pure behavior, it can be used safely under concurrency. Nor does a Strategy require multiple methods: a single-method interface can be a functional interface implemented by a lambda.

### 1.3. Loop: Expressing the Traversal Explicitly

~~~java
static long sumPositive(long[] amounts) {
    long sum = 0L;
    for (long amount : amounts) {
        if (amount > 0) {
            sum = Math.addExact(sum, amount);
        }
    }
    return sum;
}
~~~

The `for` loop controls the sequence: **read element → check → add → repeat**. It implements a **fold** using a local accumulator. It can be very clear and low-overhead. Since it writes no external state and reads an array not mutated concurrently, the function can be **observationally pure** even though `sum` is updated in the loop body.

### 1.4. Comparing by Essence

| Axis | Higher-order function | Strategy object | Loop |
| --- | --- | --- | --- |
| Core question | Which behavior is passed in? | Which policy is modeled/selected? | How to traverse and accumulate? |
| Abstraction unit | Callback / function | Object with interface and config | Control-flow construct |
| Extension point | Pass different function value | Swap implementation/instance | Edit loop body or invoke callback |
| Combines with the other two? | Yes | Yes | Yes |
| Pure by default? | No | No | No |
| Multi-threaded by default? | No | No | No |
| Must allocate intermediate lists? | No | No | No |
| Supports early exit? | Yes, depending on host function | Yes, depending on calling algorithm | Yes, `break`/`return` |
| Can hold state? | Yes, closure can capture mutable state | Yes, fields can be mutable | Yes, local accumulators or external state |

**First takeaway:** never ask “Strategy or `for` loop?” as if they sat on the same axis. Separate two decisions: **how behavior is selected** and **how data traversal is structured**.

## 2. Tabulate Requirements Before Choosing an Implementation Style

Consider an illustrative problem: a service sums **active** order lines whose line amount is **at least a minimum threshold**.

Business assumptions:

1. Each `Line` has **SKU, quantity, unit price in minor units, and an active flag**.
2. Quantity is a positive integer; unit price and threshold are non-negative.
3. Line amount = **`quantity × unitPriceMinor`**, detecting overflow.
4. Add line amount only if **active** and amount **`>= minimumMinor`**.
5. Result is a **total `long`**, returning `0` for an empty input.
6. If the total overflows `long`, report an error rather than silently wrapping around.
7. Perform no logging, source mutation, or I/O inside the calculation.

Assume **the `Line` collection is a stable snapshot** during computation. If another thread mutates the source concurrently, you cannot assume all three approaches behave deterministically.

### 2.1. Why Lock Down Semantics First?

If one version stops at the first qualifying line while another sums **all** qualifying lines, comparing them is meaningless. Likewise, if a Strategy fetches prices from a database while a loop processes in-memory values, you are comparing **I/O against pure calculation**, not programming styles.

### 2.2. Sample Data and Reference Result

| SKU | Quantity | Unit price | Active | Line amount | Included with threshold 500? |
| --- | ---: | ---: | --- | ---: | --- |
| BOOK | 3 | 100 | Yes | 300 | No |
| BAG | 1 | 700 | Yes | 700 | Yes |
| PEN | 5 | 200 | No | 1,000 | No |
| CUP | 4 | 250 | Yes | 1,000 | Yes |

The expected result is **1,700 minor units**. All three approaches must return that exact value under **the same data and conditions**.

### 2.3. Evaluation Dimensions Beyond Output Values

From the start, also clarify:

- Is the selection rule **a single parameter** or a whole suite of policies?
- Do callers need **policy code, version, or configuration source**?
- How often do policies change: **frequently, at runtime, or only at build time**?
- Must processing stop early, fail fast, or accumulate multiple errors?
- How large is the data, and must results be written externally?
- Are concurrency, caching, or request scopes involved?
- What matters more: **readability**, **policy swappability**, **performance**, or **reproducibility**?

You cannot make a sound decision without identifying what **actually varies** in the system.

## 3. When to Choose Higher-Order Functions

### 3.1. HOFs Excel for Small Points of Variation

Example of a general filter:

~~~java
import java.util.List;
import java.util.function.Predicate;
import java.util.stream.Collectors;

static <T> List<T> choose(
        List<T> values, Predicate<? super T> accepted) {
    return values.stream()
        .filter(accepted)
        .collect(Collectors.toList());
}
~~~

Callers can pass `line -> line.active()`, a threshold check, or another predicate. When **traversal is identical** and only a condition varies, passing a callback is usually clearer than creating five strategy classes of a few lines each.

### 3.2. HOFs Work Well with Composition

~~~java
Predicate<String> hasText =
    text -> text != null && !text.trim().isEmpty();
Predicate<String> isImportant =
    text -> text.startsWith("VIP-");

Predicate<String> eligible =
    hasText.and(isImportant);
~~~

Here `hasText` evaluates first; under Java's `Predicate.and`, if `hasText` is false, `isImportant` is not called. That order protects against null dereferences on `String`. **Do not arbitrarily reorder predicates** when validity or side effects depend on evaluation order.

### 3.3. HOFs Suit `map`/`filter`/`fold` and Small Adapters

Common uses:

- Transforming DTO lists via `Function<T,R>`.
- Filtering via `Predicate<T>`.
- Ordering via `Comparator<T>`.
- Summing primitives via `ToLongFunction<T>` / `LongPredicate`.
- Supplying normalization steps via `UnaryOperator<T>`.
- Registering event callbacks, **while explicitly acknowledging whether callbacks can have side effects**.

HOFs do not require Streams. A function taking a callback can use a plain loop and invoke the callback at the exact step needed.

### 3.4. Strengths and Risks

| Strengths | Risks or limits |
| --- | --- |
| Minimal ceremony for single-operation variations | Complex lambdas become unnamed logic blocks |
| Easy to pass and compose | Closures can silently capture mutable state |
| Simple unit testing with function values | No built-in identity/metadata for auditing |
| Separates shared algorithm from specific rule | APIs taking many callbacks get confusing and easy to misorder |
| Can leverage primitive functional interfaces | Boxing/callback overhead depends on data and JVM |
| Supports encapsulating pure transformations | Accepting a callback never proves the callback is pure |

### 3.5. Name Behaviors Instead of Building Unreadable Lambda Chains

~~~java
// Clearer when named to explain intent:
LongPredicate qualifiesForPromotion =
    amount -> amount >= minimumMinor;

long total = amounts.stream()
    .mapToLong(Long::longValue)
    .filter(qualifiesForPromotion)
    .sum();
~~~

This snippet assumes **`amounts: List<Long>`** and **`minimumMinor`** are already declared. If data can overflow `long`, default `sum()` silently wraps; the full problem below uses **`Math.addExact`** consistently per business requirement.

A thirty-line lambda mutating external variables, catching multiple exceptions, and making HTTP calls **does not become good code** through lambda syntax. When behavior carries multiple responsibilities, extract a named function, a decision data type, or a Strategy object with a clear contract.

## 4. When to Choose Strategy Objects

The **Strategy pattern** organizes a family of interchangeable algorithms or policies behind a common contract. In OO, a Strategy object typically bundles **an interface, implementations, and configuration data** needed for that behavior.

### 4.1. When a Behavior Has Domain Identity and Internal Rules

~~~java
interface ShippingPolicy {
    String policyId();
    boolean supports(String destination);
    long quoteMinor(long weightGrams);
}
~~~

This is an **illustrative contract**, not a complete implementation. A `ShippingPolicy` spans several related duties: identifying the policy, checking supported regions, and quoting by weight. That is more than an anonymous predicate.

When reports, audits, or versioned configs must store **`policyId`**, Strategy objects express those concepts more clearly than bare lambdas.

### 4.2. Strategies Can Be Immutable

~~~java
interface DiscountRule {
    String id();
    long discountMinor(long subtotalMinor);
}

final class PercentageDiscount implements DiscountRule {
    private final String id;
    private final int percent;

    PercentageDiscount(String id, int percent) {
        if (id == null || id.trim().isEmpty() ||
            percent < 0 || percent > 100) {
            throw new IllegalArgumentException(
                "Invalid discount rule"
            );
        }
        this.id = id;
        this.percent = percent;
    }

    public String id() {
        return id;
    }

    public long discountMinor(long subtotalMinor) {
        if (subtotalMinor < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        long product = Math.multiplyExact(subtotalMinor, percent);
        return product / 100L; // Round down for non-negative amounts.
    }
}
~~~

`PercentageDiscount` holds two `private final` fields. Given the same amount and policy, its calculation can be **deterministic and side-effect-free**. OO Strategy and functional thinking **do not conflict**.

In real currency systems, explicitly specify rounding, currency, overflow, and negative amounts. Never assume every discount rule is simple percentage multiplication.

### 4.3. When Strategy Objects Usually Make Sense

- **Multiple related operations belong to the same policy:** validate, compute, explain, or supply metadata.
- Need **immutable configuration and one-time invariant validation** in the constructor.
- Policies have **names, IDs, or versions** for configuration, storage, analytics, and auditing.
- Multiple implementations use distinct algorithms selected at the **composition root / DI container**.
- Tests need to **swap implementations** with fakes, recognizing that fakes do not make production code pure.
- Explicit contracts govern **thread safety, lifecycle, and resource ownership**.
- The language or ecosystem favors **interface-based APIs** agreed upon by the team.

### 4.4. When Strategy Becomes Overengineering

If the requirement is merely passing a simple tax rate into one operation, this structure is excessive:

~~~text
TaxStrategy
  -> AbstractTaxStrategy
     -> BaseTaxStrategy
        -> NormalTaxStrategy
           -> TaxStrategyFactory
              -> TaxStrategyRegistry
~~~

Half a dozen abstraction layers make reading a multiplication harder. **Do not measure design quality by counting interfaces or patterns.** Demand concrete justification: real policy variants, metadata, lifecycles, or domain complexity large enough to justify the structural overhead.

### 4.5. Watch Out for Stateful Strategies

~~~java
final class CountingPolicy {
    private int calls = 0;

    boolean accepts(long amount) {
        calls++;
        return amount > 0;
    }

    int calls() { return calls; }
}
~~~

`accepts` is no longer pure relative to object state; across multiple threads, `calls++` also introduces a **data race** if the instance is shared. For metrics, it is usually cleaner to push logging/metrics to the **effectful shell**. If internal state is truly required, declare ownership, lifecycle, and synchronization explicitly.

### 4.6. Strategy Objects and Policy Snapshots

A Strategy can hold **`policyVersion`, `minimumMinor`, and `currency`** as immutable data. Yet if every `accepts` call queries a **remote feature flag** or database, behavior changes with the environment:

~~~java
// Effectful sketch only:
// boolean accepts(Order order) {
//     return externalPolicyService.isEligible(order);
// }
~~~

Constructor injection clarifies dependencies, **without guaranteeing purity**. For reproducible decisions, the shell can fetch the policy once, construct an **immutable `PolicySnapshot`**, and pass it to the pure core or wrap only the snapshot inside a Strategy.

## 5. When to Choose Loops

### 5.1. Loops Do Not Mean Bad Design

A straightforward conditional sum is often clearest as a `for` loop:

~~~java
static long sumEligible(long[] amounts, long threshold) {
    if (threshold < 0) {
        throw new IllegalArgumentException("Negative threshold");
    }
    long total = 0L;
    for (long amount : amounts) {
        if (amount >= threshold && amount >= 0) {
            total = Math.addExact(total, amount);
        }
    }
    return total;
}
~~~

`total` is **mutable local state** that never escapes. Provided `amounts` is not mutated mid-call and no I/O occurs, identical inputs yield identical values or errors. Purity is judged by **observable behavior**, not by counting `for` keywords.

### 5.2. Cases Where Loops Bring Clarity

- **Step order matters** and readers need to trace each step directly.
- **`return`/`break`** when finding the first qualifying element.
- Multiple **accumulators** with explicit invariants or error conditions.
- Small **state machines** updating local variables per element.
- Position-aware validation returning the **first failing `Result`**.
- Primitive/array data where profiling identifies a **hot loop** needing optimization.
- Teams find a short loop easier to follow than deeply nested Stream/lambda chains.

### 5.3. Early Return and Short-Circuiting

~~~java
static int firstNegativeIndex(int[] values) {
    for (int i = 0; i < values.length; i++) {
        if (values[i] < 0) {
            return i;
        }
    }
    return -1;
}
~~~

Loops can exit after inspecting a few elements. Streams also offer short-circuiting terminals like **`findFirst`, `anyMatch`, and `allMatch`**, so **short-circuiting is not exclusive to `for`**. Still, when tracking indices alongside sequential decisions, a loop can read much more naturally.

### 5.4. Multiple Accumulators in a Single Pass

~~~java
static final class Stats {
    final int count;
    final long sum;

    Stats(int count, long sum) {
        this.count = count;
        this.sum = sum;
    }
}

static Stats positiveStats(int[] values) {
    int count = 0;
    long sum = 0L;
    for (int n : values) {
        if (n > 0) {
            count = Math.addExact(count, 1);
            sum = Math.addExact(sum, (long) n);
        }
    }
    return new Stats(count, sum);
}
~~~

This performs a single pass and returns a fresh result object. You could implement a **custom collector** or fold, yet if the collector is far more complex than a 10-line loop and parallelism is unneeded, **a loop is a well-grounded design choice**.

### 5.5. When Loops Become Problematic

~~~java
// Risk of sharing state across requests:
// static long sharedTotal;
// for (Line line : lines) {
//     sharedTotal += line.amountMinor();
// }
~~~

A loop mutating **static/global state** creates side effects, races, and poor testability. Likewise, making network calls per iteration creates N+1 latency issues. The flaw is not loop syntax, but **side-effect boundaries and algorithmic structure**.

### 5.6. Wrong Access Patterns Can Ruin Loop Complexity

~~~java
// On LinkedList, get(i) is typically O(n):
// for (int i = 0; i < linkedList.size(); i++) {
//     process(linkedList.get(i));
// }
~~~

On a `LinkedList`, calling `get(i)` inside a loop degrades to **O(n²)**, whereas enhanced `for`/Iterator or `stream()` traverses linearly. Never conclude Streams are inherently faster than `for` based on a benchmark using indexed access on a linked list.

## 6. Three Tools Can Cooperate Instead of Competing

### 6.1. Higher-Order Function Implemented with a Loop

~~~java
import java.util.List;
import java.util.function.Predicate;

static <T> long countMatching(
        List<T> values, Predicate<? super T> accepted) {
    long count = 0L;
    for (T value : values) {
        if (accepted.test(value)) {
            count = Math.addExact(count, 1L);
        }
    }
    return count;
}
~~~

It is an **HOF** because `countMatching` accepts `Predicate`. It uses a **loop** to execute the traversal. Both coexist naturally inside one function.

### 6.2. Single-Method Strategy Interface Implemented via Lambda

~~~java
@FunctionalInterface
interface RateRule {
    long apply(long amountMinor);
}

RateRule tenPercent =
    amount -> Math.multiplyExact(amount, 10L) / 100L;
~~~

This is simultaneously a **Strategy** (passing an interchangeable rule) and a **functional interface expressed as a lambda**. When IDs, versions, or multiple related methods become necessary, an object with explicit fields and methods becomes more helpful.

### 6.3. Loop Invoking a Strategy

~~~java
static long sumDiscounts(
        List<Long> amounts, RateRule rule) {
    long total = 0L;
    for (long amount : amounts) {
        total = Math.addExact(
            total, rule.apply(amount)
        );
    }
    return total;
}
~~~

This assumes `amounts` contains no nulls and values satisfy the chosen rule's domain. The loop handles traversal while the Strategy/HOF supplies the per-element calculation.

### 6.4. A Design Without Forcing “Pick One of Three”

~~~mermaid
flowchart LR
    A["Caller chooses rule"] --> B["Predicate / Strategy"]
    B --> C["Traversal algorithm"]
    C --> D["for / Stream / Iterator"]
    D --> E["Result"]
~~~

The best choice is usually: **keep domain transformations in pure functions, parameterize only genuine points of variation, and pick the simplest traversal satisfying requirements**. Multi-step workflows can combine paradigms without blurring boundaries.

## 7. Complete Java 8 Program: Three Approaches, One Contract

To compare fairly, let us build three ways to compute **the sum of active line amounts meeting a threshold**. All three take identical data, use `long` integers, and guard against overflow. This code is a **standalone runnable example** requiring no libraries beyond JDK 8.

Place the source in **`ThreeDesignsDemo.java`** in your own practice project if you wish to run it. In this lesson, we only produce Markdown documentation without creating extra source files or executing programs.

### 7.1. Immutable Data Model and Policy Contract

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.LongPredicate;

public final class ThreeDesignsDemo {
    private ThreeDesignsDemo() {}

    static final class Line {
        private final String sku;
        private final int quantity;
        private final long unitPriceMinor;
        private final boolean active;

        Line(String sku, int quantity,
             long unitPriceMinor, boolean active) {
            if (sku == null || sku.trim().isEmpty()) {
                throw new IllegalArgumentException("Empty SKU");
            }
            if (quantity <= 0 || unitPriceMinor < 0L) {
                throw new IllegalArgumentException(
                    "Invalid quantity/price"
                );
            }
            this.sku = sku;
            this.quantity = quantity;
            this.unitPriceMinor = unitPriceMinor;
            this.active = active;
        }

        boolean isActive() {
            return active;
        }

        long amountMinor() {
            return Math.multiplyExact(
                (long) quantity, unitPriceMinor
            );
        }
    }

    interface AmountPolicy {
        boolean accepts(long amountMinor);
        String id();
    }

    static final class MinimumAmountPolicy
            implements AmountPolicy {
        private final long minimumMinor;

        MinimumAmountPolicy(long minimumMinor) {
            requireMinimum(minimumMinor);
            this.minimumMinor = minimumMinor;
        }

        @Override
        public boolean accepts(long amountMinor) {
            return amountMinor >= minimumMinor;
        }

        @Override
        public String id() {
            return "MINIMUM_AMOUNT";
        }
    }

    static void requireMinimum(long minimumMinor) {
        if (minimumMinor < 0L) {
            throw new IllegalArgumentException(
                "Minimum cannot be negative"
            );
        }
    }

    // Approach 1: concrete rule and traversal together in loop.
    static long byLoop(
            List<Line> lines, long minimumMinor) {
        Objects.requireNonNull(lines, "lines");
        requireMinimum(minimumMinor);
        long total = 0L;
        for (Line line : lines) {
            if (line.isActive()) {
                long amount = line.amountMinor();
                if (amount >= minimumMinor) {
                    total = Math.addExact(total, amount);
                }
            }
        }
        return total;
    }

    // Approach 2: selection behavior passed via LongPredicate.
    static long byHigherOrder(
            List<Line> lines, LongPredicate accepts) {
        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(accepts, "accepts");
        return lines.stream()
            .filter(Line::isActive)
            .mapToLong(Line::amountMinor)
            .filter(accepts)
            .reduce(0L, Math::addExact);
    }

    // Approach 3: selection behavior encapsulated in Strategy.
    static long byStrategy(
            List<Line> lines, AmountPolicy policy) {
        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(policy, "policy");
        long total = 0L;
        for (Line line : lines) {
            if (line.isActive()) {
                long amount = line.amountMinor();
                if (policy.accepts(amount)) {
                    total = Math.addExact(total, amount);
                }
            }
        }
        return total;
    }

    static void checkEqual(
            List<Line> lines, long minimumMinor,
            long expected) {
        requireMinimum(minimumMinor);
        LongPredicate accepted =
            amount -> amount >= minimumMinor;
        AmountPolicy strategy =
            new MinimumAmountPolicy(minimumMinor);

        long a = byLoop(lines, minimumMinor);
        long b = byHigherOrder(lines, accepted);
        long c = byStrategy(lines, strategy);

        if (a != expected ||
            b != expected ||
            c != expected) {
            throw new AssertionError(
                "Results not equivalent: " +
                    a + ", " + b + ", " + c
            );
        }
    }

    public static void main(String[] args) {
        List<Line> lines =
            Collections.unmodifiableList(Arrays.asList(
                new Line("BOOK", 3, 100L, true),
                new Line("BAG", 1, 700L, true),
                new Line("PEN", 5, 200L, false),
                new Line("CUP", 4, 250L, true)
            ));

        checkEqual(lines, 500L, 1700L);
        checkEqual(lines, 0L, 2000L);
        checkEqual(lines, 1001L, 0L);
        checkEqual(Collections.<Line>emptyList(), 500L, 0L);

        // Same data and threshold produce identical outcome.
        AmountPolicy policy = new MinimumAmountPolicy(500L);
        if (!"MINIMUM_AMOUNT".equals(policy.id())) {
            throw new AssertionError("Wrong policy ID");
        }

        System.out.println("PASS: 3 implementations agree");
        System.out.println(byLoop(lines, 500L)); // 1700
    }
}
~~~

### 7.2. What Is Equivalent?

Given **validly constructed** data, non-negative threshold policy, and compliant callbacks, all three versions:

- Inspect only **active** lines.
- Compute each active line's amount with `Math.multiplyExact`.
- Sum only amounts meeting **`>= minimumMinor`**.
- Return `0` on an empty list or when no lines qualify.
- Use `Math.addExact` to detect total overflow.
- Mutate neither `Line` nor `List`.

**What is not equivalent** is API flexibility and abstraction cost: `byLoop` takes a threshold, `byHigherOrder` takes a `LongPredicate`, and `byStrategy` takes an `AmountPolicy` with an ID. The latter two **allow behavior extension**, whereas `byLoop` directly states one specific rule.

### 7.3. Why Use `LongPredicate`?

`LongPredicate` operates on **primitive `long`**; using `Predicate<Long>` introduces boxing/unboxing paths and obscures allocation overhead. If real callbacks must inspect full `Order`/`Line` objects, `Predicate<Line>` may fit better.

### 7.4. Why Does HOF Use Stream While Strategy Uses `for`?

This code illustrates **three idioms producing the same business outcome**, not a **controlled microbenchmark isolating callback overhead vs. Stream overhead**. `byHigherOrder` includes Stream traversal cost, whereas `byStrategy` uses `for` and an interface call.

To compare only **behavior passing**, keep the identical loop in both and swap just the check:

~~~java
// HOF:   if (accepted.test(amount)) { ... }
// Object: if (policy.accepts(amount)) { ... }
~~~

To compare only **Stream vs. `for`**, keep the exact same rule and data structure, eliminating differences in amount computations, boxing, sorting, or collecting. Never run a mixed benchmark and attribute the entire difference to Strategy or HOF.

### 7.5. Purity Still Depends on the Callback

In `byHigherOrder`, a `LongPredicate` could read the clock or mutate a counter. Similarly, an `AmountPolicy` could be stateful or hit the network. **Accepting an interface or function does not prove the whole call is pure.**

Our examples pass callbacks/strategies that compare only **immutable `long`s and thresholds**, so the chain is observationally pure over unmutated inputs. Thus, choosing among the three is a choice of **behavior representation and traversal**, not a naive shortcut for labeling code pure or impure.

## 8. TypeScript: Comparing the Same Problem Across Three Forms

TypeScript treats functions as first-class values; Strategies can still be objects implementing interfaces. `Readonly` signals intent not to mutate data, though it is enforced mainly at compile time.

### 8.1. Data Model Within Safe Integers

~~~typescript
type Line = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
  active: boolean;
}>;

function amountMinor(line: Line): number {
  const result = line.quantity * line.unitPriceMinor;
  if (!Number.isSafeInteger(result) || result < 0) {
    throw new Error("Amount outside safe integer range");
  }
  return result;
}

function addExact(a: number, b: number): number {
  const result = a + b;
  if (!Number.isSafeInteger(result)) {
    throw new Error("Safe integer overflow");
  }
  return result;
}

function requireInput(
  lines: ReadonlyArray<Line>,
  minimumMinor: number
): void {
  if (!Number.isSafeInteger(minimumMinor) ||
      minimumMinor < 0) {
    throw new Error("Invalid minimum");
  }
  for (const line of lines) {
    if (!line.sku.trim() ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceMinor) ||
        line.unitPriceMinor < 0) {
      throw new Error("Invalid line");
    }
  }
}
~~~

This stays within JavaScript's **safe integer** domain. It does not replace a full `Money` library defining currency, rounding, and arbitrary-precision arithmetic for larger financial amounts.

### 8.2. Loop Version

~~~typescript
function totalByLoop(
  lines: ReadonlyArray<Line>,
  minimumMinor: number
): number {
  requireInput(lines, minimumMinor);
  let total = 0;
  for (const line of lines) {
    if (line.active) {
      const amount = amountMinor(line);
      if (amount >= minimumMinor) {
        total = addExact(total, amount);
      }
    }
  }
  return total;
}
~~~

### 8.3. Higher-Order Function Version

~~~typescript
type AmountPredicate = (amountMinor: number) => boolean;

function totalByHigherOrder(
  lines: ReadonlyArray<Line>,
  accepted: AmountPredicate
): number {
  // Takes a callback and uses reduce to accumulate.
  return lines
    .filter(line => line.active)
    .map(amountMinor)
    .filter(accepted)
    .reduce(addExact, 0);
}

const threshold = 500;
const predicate: AmountPredicate =
  amount => amount >= threshold;
~~~

In JavaScript, **`Array.filter`/`map` allocate intermediate arrays**. Unlike Java's lazy Stream pipeline that fuses stateless steps, chaining `Array.filter`/`map` in this example performs multiple passes and allocations. Never transfer performance assumptions between **Java Streams** and **JavaScript Array methods** without accounting for runtime semantics.

### 8.4. Strategy Object Version

~~~typescript
interface AmountStrategy {
  readonly id: string;
  accepts(amountMinor: number): boolean;
}

class MinimumAmountStrategy implements AmountStrategy {
  readonly id = "MINIMUM_AMOUNT";

  constructor(readonly minimumMinor: number) {
    if (!Number.isSafeInteger(minimumMinor) ||
        minimumMinor < 0) {
      throw new Error("Invalid minimum");
    }
  }

  accepts(amountMinor: number): boolean {
    return amountMinor >= this.minimumMinor;
  }
}

function totalByStrategy(
  lines: ReadonlyArray<Line>,
  strategy: AmountStrategy
): number {
  let total = 0;
  for (const line of lines) {
    if (line.active) {
      const amount = amountMinor(line);
      if (strategy.accepts(amount)) {
        total = addExact(total, amount);
      }
    }
  }
  return total;
}
~~~

### 8.5. Verifying Equivalence

~~~typescript
const lines: ReadonlyArray<Line> = [
  { sku: "BOOK", quantity: 3, unitPriceMinor: 100, active: true },
  { sku: "BAG", quantity: 1, unitPriceMinor: 700, active: true },
  { sku: "PEN", quantity: 5, unitPriceMinor: 200, active: false },
  { sku: "CUP", quantity: 4, unitPriceMinor: 250, active: true }
];

requireInput(lines, 500);
const a = totalByLoop(lines, 500);
const b = totalByHigherOrder(lines, predicate);
const c = totalByStrategy(
  lines, new MinimumAmountStrategy(500)
);
if (a !== 1700 || b !== a || c !== a) {
  throw new Error("Three implementations disagree");
}
console.log("PASS:", a, b, c);
~~~

### 8.6. Practical Boundary Caveat

`totalByHigherOrder` and `totalByStrategy` assume `Line` inputs were validated at the boundary; the example invokes `requireInput` before comparing. If receiving external JSON, validate at the API/decoder boundary before entering the core. TypeScript's `Readonly` **does not validate** runtime payloads, and callbacks or strategies can still introduce side effects if written that way.

## 9. Situational Decision Matrix

Instead of picking by syntactic taste, examine the **primary problem**. These guidelines are not rigid laws; when criteria conflict, prefer the simplest option satisfying all hard constraints.

| Situation | Usually appropriate choice | Main reason | What to watch out for |
| --- | --- | --- | --- |
| Filtering a list with a caller-supplied condition | HOF taking `Predicate` | Small single variation, composable | Callbacks must not mutate external state |
| Swapping string normalization in a pipeline | HOF taking `Function` | Single compact behavior | Nulls, locale, exceptions |
| Shipping quotes with multiple algorithms & metadata | Strategy object | Named policy, config, multiple ops | Avoid overly deep class hierarchies |
| Selecting a policy by config/DI at startup | Strategy object or HOF registry | Rule selected at composition root | Do not read config inside core per call |
| Summing a small primitive array | Loop or primitive Stream | Simple algorithm | Do not rely on flawed microbenchmarks |
| Stopping on the first invalid element | `for`/Iterator or `findFirst` | Short-circuits and reports exact index | Preserve encounter order if needed |
| Checking sequential invariants step by step | Loop + `Result` | Clear fail-fast and local state | Never mutate input data |
| Mapping objects with a simple rule | `map`/`Function` or loop | Both clear depending on ecosystem | Output object allocations |
| Varying pricing formulas per market | Strategy with immutable policy data | Easy to log policy ID/version and test variants | Config freshness, cache keys |
| Per-request parameterized policy | HOF closure or Strategy instance | Dependencies stay explicit | Closure/instance must hold no shared state |
| Consistent multi-operation provider protocol | Strategy object | Cohesive group of operations | Resource lifecycle, thread safety |
| Computing count/sum/max in a single pass | Loop or collector with accumulator | Clear control over accumulation | Invariants and overflow |
| Multi-step stateless mapping in Java | Stream pipeline + HOF | Lazy fusion, expressive intent | Stateful ops and short-circuiting |
| Ultra-light pass over millions of elements | Loop / primitive Stream; measure both | Locality and overhead may matter | JIT, GC, hardware |
| Reading from DB/network | Shell/adapter first; pick core after | I/O dominates; needs retry/timeout | Avoid confusing style with performance |
| Single case with no variants | Concrete function or loop | YAGNI; avoid unnecessary interfaces | Keep refactorable if real variants emerge |

### 9.1. Classify Using Three Questions

1. **Does a behavior actually vary?** If not, write a concrete function or loop. If yes, consider HOF or Strategy.
2. **Does that behavior carry identity, multiple operations, lifecycle, or configuration?** If yes, a Strategy object expresses the domain better. For a small single variation, an HOF is usually enough.
3. **Is data traversal complex or performance-sensitive?** If yes, design traversal separately with the right loop/iterator/Stream. Never confuse traversal choices with policy representation choices.

### 9.2. Two Kinds of “Change” Are Not the Same

**Policy changes** mean moving from `amount >= 500` to customer-tier conditions. That is **behavior abstraction**.

**Data source changes** mean moving from `List` to a database cursor/stream. That is **data access and traversal**; it does not necessarily require a new policy Strategy.

Good design pinpoints what varies so you abstract **only along that axis**, instead of building a generic framework covering every hypothetical change.

## 10. Extensibility, Readability, and Abstraction Overhead

### 10.1. Cognitive Load Is Also a Cost

Suppose a team has just two threshold policies, each a single boolean check. Named callbacks suffice:

~~~java
LongPredicate eligibleForStandard =
    amount -> amount >= 500L;
LongPredicate eligibleForPremium =
    amount -> amount >= 1000L;
~~~

If readers must open seven classes, trace a Factory/Registry, and land on a one-line comparison, the complexity is unjustified.

Conversely, if a policy bundles **eligibility, formula, explanation, and `policyVersion`**, an object keeps cohesive concepts together and avoids callers accidentally swapping four separate callbacks.

### 10.2. APIs with Many Callbacks Become Unwieldy

~~~java
// Anti-pattern illustrating an overloaded API:
// process(
//   orders,
//   eligibilityPredicate,
//   pricingFunction,
//   taxFunction,
//   discountFunction,
//   formattingFunction,
//   auditConsumer,
//   failureConsumer
// );
~~~

When callbacks always belong to one coherent policy, bundle them into a **typed policy object** or an **immutable decision Context containing only data**. Never pass a catch-all `ApplicationContext` holding DB, logger, HTTP client, clock, and secrets; that is a hidden service locator.

### 10.3. Strategy Interfaces Have Contract Evolution Costs

Adding an abstract method to an interface with 25 implementations can force updates across all 25 classes. That is a real maintenance cost.

**Interface segregation** mitigates this: split contracts by usage rather than building monolithic Strategies. Use multi-method interfaces when the methods genuinely form **one unified protocol**, and plan backward compatibility deliberately.

### 10.4. Domain Naming Does Not Force Classes

In TypeScript, a **data object + pure functions** can represent a policy:

~~~typescript
type TaxPolicy = Readonly<{
  id: string;
  basisPoints: number;
}>;

function taxMinor(
  subtotalMinor: number,
  policy: TaxPolicy
): number {
  return Math.floor(
    subtotalMinor * policy.basisPoints / 10000
  );
}
~~~

This snippet illustrates semantics without range/overflow validation. It shows that **policy IDs and configuration** do not mandate OO classes. Separating **policy-as-data** from **calculation-as-function** eases serialization, caching, and auditing. Pick Strategy objects when bundling behavior and operations outperforms data + functions.

### 10.5. Good Names Usually Beat Heavy Abstractions

Compare:

~~~text
processWithCustomHandler(...)

vs.

sumActiveLinesAboveMinimum(...)
~~~

The second immediately tells readers the **business semantics**, even when implemented with a loop. Never introduce an abstraction that hides a short, stable calculation.

## 11. Correctness, Error Handling, and Purity Are Independent Axes

### 11.1. Higher-Order Functions Are Not Automatically Pure

~~~java
java.util.concurrent.atomic.AtomicInteger count =
    new java.util.concurrent.atomic.AtomicInteger();

LongPredicate accepted = amount -> {
    count.incrementAndGet();
    return amount >= 500L;
};
~~~

This callback has a **counting side effect**. `AtomicInteger` makes increments thread-safe, not pure. If a terminal operation skips callbacks or runs in parallel, treating callback execution counts as a business contract is dangerous.

### 11.2. Strategy Objects Are Not Automatically Stateful

An object with `final` fields whose methods compute strictly from inputs can be observationally pure if its fields hold immutable data. Conversely, a Strategy calling a database inside its method performs I/O regardless of clean constructor injection.

**Object** is not synonymous with **side effects**; **function** is not synonymous with **purity**.

### 11.3. Loops Are Not Automatically Impure

~~~java
static long countAbove(long[] values, long bound) {
    long count = 0L;
    for (long v : values) {
        if (v > bound) {
            count++;
        }
    }
    return count;
}
~~~

Mutating `count` is **local** and unobservable externally aside from the return value. Practical FP often uses mutable structures **inside an owned scope** for performance, as long as external immutability holds.

### 11.4. Error-Handling Strategies Differ Behaviorally

Validation can:

- **Fail fast:** stop at first failure; loops with early return or `Result.flatMap` fit.
- **Accumulate errors:** check all items and collect errors; Applicative `Validation` or accumulating loops fit.
- **Throw exceptions:** fits programmer errors or broken invariants, though not always user input errors.
- **Return `Result`/`Either`:** models expected failures as data, composing without exceptions.

Picking HOF vs. Strategy does not dictate error strategy; the operation's contract does. If **accumulating all errors** is required, never swap in fail-fast and call the two equivalent.

### 11.5. Keep Side Effects at Appropriate Boundaries

~~~text
Imperative shell:
  load data from repository
  read config / policy snapshot
  capture timestamp / authenticated actor
       |
       v
Pure core:
  HOF / pure Strategy / local loop
       |
       v
  Decision / Result
       |
       v
Shell:
  persist DB, publish events, handle retries, audit
~~~

This does not forbid using loops to orchestrate I/O. It simply separates **reproducible decisions** from **effect execution** for clearer testing and error control.

### 11.6. Representation Choice Cannot Compensate for a Bad Algorithm

A nested Stream scanning all customers per Order runs in `O(n × m)`. Rewriting it as nested `for` loops **does not fix the complexity**. Indexing a `Map` by customer ID brings it to `O(n + m)` expected time with good hashing.

Before debating syntax, inspect **algorithmic complexity, data structures, and domain needs**.

## 12. Performance: Measure Equivalent Algorithms, Not Labels

### 12.1. Real Sources of Overhead

| Factor | Potential impact |
| --- | --- |
| Stream/pipeline setup | Constant overhead on tiny datasets |
| Callback/function dispatch | JIT inlining, branches, polymorphism |
| Boxing and unboxing | Allocations, object layout, GC |
| Captured mutable state | Contention, hard to parallelize or test |
| Virtual dispatch via interface | Call-site optimization, megamorphic dispatch |
| List materialization | Result memory and extra passes |
| `sorted`/`distinct`/`groupingBy` | Stateful ops, hashing/sorting/merging |
| Data locality | Cache behavior of `int[]` vs. `List<Object>` |
| Parallel tasks | Split/merge, scheduling, memory bandwidth |
| Database/network calls | Latency, timeouts, external bottlenecks |

**There is no fixed speed ranking** like “`for` > Strategy > HOF”. JVM JIT compilation, inlining, escape analysis, and hardware vary across versions, sizes, code shapes, and workloads.

### 12.2. Benchmarks Must Hold the Algorithm Constant

To isolate **HOF callback vs. Strategy**, use two identical loops on identical data, swapping only the predicate call:

~~~java
// A:
// if (predicate.test(amount)) sum = Math.addExact(sum, amount);
//
// B:
// if (strategy.accepts(amount)) sum = Math.addExact(sum, amount);
~~~

To isolate **traversal**, keep the same rule and numeric types:

~~~java
// For:
// for (...) { if (eligible) sum = Math.addExact(sum, amount); }
//
// Java primitive Stream:
// values.stream().mapToLong(...)
//     .filter(eligible).reduce(0L, Math::addExact);
~~~

If one version sorts, collects, or allocates DTOs while the other does not, you are measuring two different algorithms.

### 12.3. Choose Representative Workloads

Experiments should vary:

- **`N`:** 10, 100, 10,000, 1,000,000 elements and realistic production sizes.
- **Selectivity:** 1%, 50%, 99% matching.
- **Distribution:** random, clustered, uniform, skewed, duplicates.
- **Source type:** `int[]`, `long[]`, `ArrayList<Line>`, `LinkedList`, or batched cursors.
- **Callback cost:** single comparison, heavy CPU math, or I/O.
- **Implementations per call site:** monomorphic vs. polymorphic/megamorphic.
- **Concurrency:** single run vs. concurrent CPU/heap pressure.

Small arrays behave differently from millions of elements. **Never extrapolate a fixed-size test to all workloads.**

### 12.4. Use JMH Instead of One `System.nanoTime`

For JVM micro-costs, **JMH** manages warm-up, measurement iterations, forks, state scoping, and dead-code elimination. A single manual `System.nanoTime` measurement gets skewed by JIT cold start, GC, class loading, CPU scheduling, or dead-code elimination.

Small illustrative structure (requires **separate JMH dependency**, does not compile with plain JDK):

~~~java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Warmup;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3)
@Measurement(iterations = 5)
@Fork(2)
public class DesignChoiceBenchmark {
    // Realistic data should be built in @Setup,
    // not allocated inside @Benchmark.
    private final long[] values = {100, 700, 1000, 300};

    @Benchmark
    public long directLoop() {
        long total = 0L;
        for (long value : values) {
            if (value >= 500L) {
                total = Math.addExact(total, value);
            }
        }
        return total;
    }
}
~~~

This snippet **only illustrates benchmark structure**, not a full three-way comparison; a four-element array does not represent large workloads. Real experiments add matching HOF/Strategy methods, `@Param` for size/selectivity, `@Setup` data generation, and allocation/GC profiling where needed.

### 12.5. Performance Measurement Does Not Mean Choosing Unreadable Code

If the gap sits within measurement noise or saves negligible time in a DB-bound request, pick the clearer version. If profiling shows a true CPU hotspot impacting SLAs or costs, a well-tested loop with local variables is completely justified.

### 12.6. Java Streams and JavaScript Array Methods Differ

In Java, many `Stream` intermediate operations are **lazy** and fused per element without allocating intermediate lists after every `map`/`filter`. In JavaScript, **`Array.prototype.map`/`filter` allocate new arrays at each step**. Base performance reasoning on the actual runtime, APIs, and data, never shared method names.

## 13. Testability and Observability Are Part of Design

### 13.1. Verify Functional Correctness Before Timing

For section 7's example, all these cases must pass:

| Input | Threshold | Expected result | Purpose |
| --- | ---: | ---: | --- |
| Empty list | 500 | 0 | Addition identity |
| BOOK=300, BAG=700, PEN inactive=1000, CUP=1000 | 500 | 1700 | Active and threshold filters |
| Same data | 0 | 2000 | Select all active lines |
| Same data | 1001 | 0 | No line qualifies |
| Active line with amount = 500 | 500 | 500 | Inclusive boundary |
| Inactive line with amount = 9999 | 500 | 0 | Exclude inactive lines |
| Negative quantity | 500 | Validation error | Protect invariants |
| Quantity × price exceeds `long` | 500 | Overflow error | Avoid silent wrap |
| Sum across lines exceeds `long` | 500 | Overflow error | Arithmetic contract |

Before optimizing or altering APIs, **all three versions must produce equivalent results** across all cases above, or document deliberate contract differences.

### 13.2. Test Strategies by Contract, Not Just Concrete Classes

A Strategy can have many implementations. Rather than testing each class with ad-hoc inputs, write **contract tests**:

- For threshold N, `accepts(x)` is false when `x < N`.
- `accepts(N)` is true.
- `accepts(x)` is true when `x > N` within valid numeric bounds.
- Repeated calls with immutable configuration yield identical results.
- `policyId` is accurate and stable for auditing.
- For multi-method strategies, `validate`/`quote`/`explain` **agree consistently**.

Adding new policies without running contract tests increases class count without increasing design quality.

### 13.3. HOFs Need Tests for Pathological Callbacks

Functions accepting callbacks can receive:

- Predicates always returning `true` or always `false`.
- Predicates throwing exceptions.
- Side-effecting predicates.
- Very slow predicates.
- Null-unsafe predicates if sources can hold nulls.

APIs must state **whether caller or callee is responsible** for safe, valid callbacks. If callbacks can throw expected business errors, consider returning `Result` instead of catching `Throwable` and masking failures.

### 13.4. Test Without Leaking Side Effects

An in-core aggregation loop can be tested purely with in-memory data. If real callbacks or Strategies perform HTTP calls, pure-core tests get coupled to the network. Put **gateways in the shell** and pass **validated data snapshots** into the calculation.

Do not equate “I can mock this interface” with “the whole service is pure”. Unit tests with fakes verify orchestration against simulated effects, while integration tests verify real adapters.

### 13.5. Property-Based Tests for Aggregation Functions

For non-negative, non-overflowing amounts, verify:

1. Empty set yields `0`.
2. Increasing threshold **never increases** the sum for fixed data, policy, and calculation.
3. Reordering lines preserves the sum under non-overflowing integer addition.
4. Adding an inactive line preserves the sum.
5. Adding a qualifying active line increases the sum by exactly that line's amount (absent overflow).
6. All three implementations agree on the result.

These properties are **conditional**: they assume non-negative amounts, valid arithmetic, and pure callbacks/Strategies. Never apply them blindly to floating-point rounding or stateful callbacks.

### 13.6. Testing Configuration Changes

When policies load from files or remote services, test two layers:

- **Core:** two distinct immutable `PolicySnapshot`s produce expected distinct decisions.
- **Shell:** config loader builds valid snapshots, handles missing/malformed data, resolves versions accurately, and isolates policies across requests.

Creating a new Strategy class does not substitute for managing **policy versions, effective timestamps, and cache invalidation**.

## 14. Real-World Scenarios: Criteria Matter More Than Patterns

### 14.1. Sorting by Caller-Chosen Criteria

~~~java
List<String> names = Arrays.asList(
    "An", "Binh", "Ha"
);

names.sort(
    java.util.Comparator.comparingInt(String::length)
);
~~~

`Comparator` is simultaneously an **ordering Strategy** and a **functional interface** built via HOFs. When only comparison criteria vary, passing a clear `Comparator` beats building a complex `SortingStrategy` factory/registry.

For locale-sensitive collation, pass an explicit `Locale` or `Collator` with clear lifecycle rules; never depend silently on the **default locale**, and never share a thread-unsafe mutable `Collator` across threads.

### 14.2. Multi-Operation Protocols: Compression Codecs

Suppose multiple formats require **encode, decode, contentType, and version**:

~~~java
interface Codec<T> {
    String contentType();
    byte[] encode(T value);
    T decode(byte[] bytes);
}
~~~

A multi-method `Codec` object is cleaner than passing four loose callbacks. All methods share **one contract**: `decode(encode(value))` restores equivalent data within the stated domain. `contentType` and version metadata help storage/APIs choose codecs.

This fits **Strategy objects** well, though `encode`/`decode` can throw, depend on charsets/library versions, and allocate `byte[]`, so never label them effect-free by default.

### 14.3. Data Validation and Accumulating Errors

Suppose imported rows can fail in several places and you want to **report all errors**; a clear loop fits well:

~~~java
static List<String> checkNonNegative(long[] values) {
    List<String> errors = new java.util.ArrayList<>();
    for (int i = 0; i < values.length; i++) {
        if (values[i] < 0L) {
            errors.add("value[" + i + "] negative");
        }
    }
    return errors;
}
~~~

The function uses a local mutable `List` without mutating inputs or external state. It returns clear error data that is easy to test. You could also use `IntStream.range` or Applicative `Validation`; pick whichever is **easiest to read and obeys the contract**.

If only **the first error** is required, exit early:

~~~java
static String firstNegativeError(long[] values) {
    for (int i = 0; i < values.length; i++) {
        if (values[i] < 0L) {
            return "value[" + i + "] negative";
        }
    }
    return null; // No error, per this API's convention.
}
~~~

These two functions have **different semantics**; never benchmark them against each other and claim one is universally better.

### 14.4. Multi-Policy Pricing Core

When discount rules vary across marketing campaigns:

- **Single transformation:** pass a named `Function<Quote,Quote>` if trivial.
- **Multi-rule policy:** Strategy object or policy-as-data + pure functions.
- **Sequential policy stack:** `List<Policy>` with a loop or fold; explicitly specify application order and rejection handling.
- **Remote discount config:** load snapshots in the shell before entering the core.

Never hide database calls inside per-rule callbacks if reproducible deterministic quoting is required.

### 14.5. Parsers and State Machines

A character-by-character parser tracking quote/escape states is often clearest as **`for` + `switch` + local accumulator**, returning an immutable AST. HOF-based parser combinators shine when composing rich grammars.

Choose based on **grammar complexity, extensibility, error diagnostics, and performance**, not “parser combinators are FP so always better”.

### 14.6. Algorithms Owning Lifecycle-Managed Resources

An image-processing strategy might own **buffer pools, loaded models, or native handles**. Here a Strategy object with an explicit **open/close/lifecycle contract** is natural, and clearly belongs to the **effectful** region, not the pure core.

Passing a lone callback without closing contracts makes resource management fragile. Conversely, transforming pixels on a caller-supplied buffer without owning resources works cleanly with HOFs or local pure loops.

### 14.7. HTTP Retries Are Not Just a Predicate

A retry policy needs **maxAttempts, delay/backoff, timeout, retryable error classes, and idempotency**. A validated config object with decision methods makes sense:

~~~java
interface RetryPolicy {
    boolean shouldRetry(int attempt, String errorCode);
    long delayMillis(int attempt);
}
~~~

Yet **sleeping, scheduling, issuing HTTP calls, and executing retries** remain side effects in the orchestrator. Policy decisions can be pure functions over inputs while execution is effectful. Never retry payment charges without idempotency and reconciliation.

### 14.8. Large Batch Processing and Memory Bandwidth

Summing tens of millions of `long[]` entries can saturate memory bandwidth. Loops and primitive `LongStream`s are both worth benchmarking; allocating a Strategy object per element differs completely from **creating one immutable Strategy and reusing it**.

Distinguish **per-operation cost** from **per-element cost**. Allocating a policy object **once per request** is negligible over millions of elements; allocating inside the inner loop per element can hurt substantially.

### 14.9. Per-Request Tenant Policies

A multi-tenant system selects policies per tenant:

~~~text
Shell:
  tenant = authenticatedContext.tenantId
  policySnapshot = config.loadValidatedPolicy(tenant)

Core:
  result = evaluate(order, policySnapshot)
~~~

**Passing the policy snapshot** into the core keeps each request consistent while HOFs/Strategy objects structure calculations. Never trust client-supplied `tenantId`/roles without boundary authentication.

### 14.10. UIs with Many User Actions

UI event handlers commonly use **callbacks/HOFs** for `onClick`/`onChange`. A **state machine** or data reducer fits better when actions follow state-transition rules, rather than instantiating a new Strategy class per button.

Loops remain useful for rendering lists or batch updates; not every UI variation warrants its own class.

## 15. How to Refactor a Bloated Loop

Start from heavily branched code:

~~~java
// Pseudocode illustrating the problem:
// for (OrderLine line : lines) {
//     if (market.equals("VN")) { ... }
//     else if (market.equals("US")) { ... }
//     else if (market.equals("JP")) { ... }
//     // Each branch calculates discount and tax differently.
// }
~~~

Do not automatically replace this with a Strategy hierarchy before discovering **what actually varies**.

### Step 1 — Freeze the Business Contract

Define inputs (`Line`, `Market`, `RateSnapshot`, `Currency`), outputs (`PriceBreakdown`), rounding, and overflow. Write baseline tests across markets and boundary cases before introducing abstractions.

### Step 2 — Extract a Named Pure Calculation

~~~java
// Sketch:
// PriceBreakdown quoteLine(
//   OrderLine line, PricingPolicy policy
// );
~~~

If markets differ only in tax and discount rates, a **policy data object** may suffice without multiple Strategy classes.

### Step 3 — Identify the True Point of Variation

If all markets share one formula with different rates, pass **rates or immutable policy data**.

If each market has distinct algorithms spanning several related operations, Strategy objects clarify each implementation. If only a tiny predicate differs, an HOF is leaner.

### Step 4 — Keep Traversal Independent

~~~java
// Sketch:
// for (OrderLine line : lines) {
//     PriceBreakdown detail = policy.quote(line);
//     accumulator.add(detail);
// }
~~~

The `for` loop stays, and **there is nothing wrong with it** if it is the clearest traversal. This step separates **varying rules** from **traversal mechanics** without forcing both to change simultaneously.

### Step 5 — Enforce I/O Boundaries

Config loaders, FX APIs, user identity, and databases belong in the shell. The core receives only validated `Line`/`PolicySnapshot` values. If a Strategy method makes HTTP calls, move data loading outside.

### Step 6 — Profile Hotspots Only When Justified

Benchmark identical inputs and outputs via JMH or production load tests. If HOF/Strategy dispatch is truly a bottleneck, optimize there; if DB latency dominates, never sacrifice readability for a few CPU instructions.

### Step 7 — Document Why You Chose It

A concise ADR (*Architecture Decision Record*) can capture:

| Field | Question |
| --- | --- |
| Context | Which policy variants exist today? |
| Decision | Chose HOF, Strategy object, loop, or which combination? |
| Alternatives | Which options were evaluated? |
| Rationale | Why does this option satisfy constraints best? |
| Consequences | What test, interface, or performance costs follow? |
| Evidence | Which tests, benchmarks, prod metrics, or domain rules back it? |

Recording **rationale** beats writing “team prefers functional style” or “Strategy is a standard pattern”.

## 16. Common Pitfalls and Anti-Patterns to Avoid

### 16.1. “Functional Programming Forbids `for` Loops”

False. Functions can use local accumulators and loops with zero observable side effects. Purity concerns **inputs, outputs, and observable behavior**, not whether `for` appears in the source.

### 16.2. “Using Lambdas Guarantees Purity”

False. Lambdas can increment `AtomicInteger`, read clocks, call HTTP, or touch mutable singletons. Inspect **effects of the callback and everything it calls**, not arrow syntax.

### 16.3. “Adding Strategy Classes Automatically Follows Open/Closed”

Not necessarily. A hierarchy of dozens of one-line classes costs more to read and modify than a named `Predicate`. OCP does not mean creating interfaces for every imaginable future tweak.

### 16.4. “Loops Are Always Fastest”

Unsupported in general. Over equivalent algorithms, Java Streams can be JIT-inlined, while a poorly written indexed loop on a `LinkedList` or multi-pass loop can run slower. Benchmark specific inputs, JDKs, and workloads.

### 16.5. “HOFs and Strategies Cannot Be Combined”

False. Functional interfaces are implemented by lambdas; Strategy objects can hold function values; loops can invoke both. Never turn **orthogonal concepts** into rival camps.

### 16.6. Wrapping a Tiny Expression in a Giant Factory/Registry

~~~text
Caller
 -> StrategyFactory
 -> StrategyRegistry
 -> StrategyProvider
 -> ConcretePredicate
 -> amount >= threshold
~~~

Without runtime selection, metadata, or lifecycle needs, this is **premature abstraction**. Start with concrete functions and refactor when genuine variants emerge.

### 16.7. Passing Eight Confusingly Ordered Callbacks

~~~text
process(items, filter1, filter2, map1, map2,
        onError, onSuccess, audit, metrics)
~~~

Each callback may be valid individually, yet the overall API is error-prone, obscures effects, and invites argument swaps. Consider a **named policy object**, named pipeline stages, or separating orchestration from pure calculations.

### 16.8. Putting Database Clients Inside Core Strategies

A Strategy whose `quote()` method calls a remote API still performs I/O. For reproducible pricing, have the shell load rate/policy snapshots and pass values in. Never treat constructor injection as **proof of purity**.

### 16.9. Capturing Mutable State Breaks Stability

~~~java
java.util.concurrent.atomic.AtomicLong limit =
    new java.util.concurrent.atomic.AtomicLong(500L);
LongPredicate accepted =
    amount -> amount >= limit.get();
~~~

Two calls with the same amount and predicate object can diverge if `limit` changes mid-run. To process a batch consistently, read `limit` **once** and capture an immutable `long`. `AtomicLong` prevents torn reads/writes on a single field, not **inconsistent batch snapshots**.

### 16.10. Using `parallelStream` with a Shared Accumulator

~~~java
long[] total = {0L};
// Wrong in parallel due to race:
// amounts.parallelStream().forEach(x -> total[0] += x);
~~~

Use proper lawful reductions or isolated local accumulators with valid combiners. If side-effect order matters, do not slap on `parallel()` hoping for a free speedup.

### 16.11. Confusing Fail-Fast with Accumulate-All-Errors

A fail-fast loop stops early and may run faster simply because it **does less work**. Both have different contracts; confirm with product/domain before changing either when measuring speed.

### 16.12. Passing an “Everything” Context Object

A function taking an `ApplicationContext` containing DB, HTTP, clock, secrets, and logger has **one signature parameter** yet huge hidden coupling. Pass **specific data** or explicitly scoped capabilities when I/O is actually needed.

### 16.13. Making Every Strategy Stateful to Track Metrics

Mixing policy logic with metric counters hinders reuse, caching, parallelism, and unit testing. Use an effectful decorator or record metrics in orchestration; keep policy objects immutable and easy to reason about.

### 16.14. Polluting Benchmarks with Data Setup or Console Output

Allocating a million `Line` objects inside the HOF benchmark but outside the loop benchmark renders comparisons **unfair**. Printing `System.out` inside an inner loop drowns traversal costs. Prepare fixtures in setup and consume outputs via benchmark blackholes/returns.

### 16.15. Ignoring Overflow and Monetary Units

One version sums `int` while another sums `long`; one rounds mid-loop while another rounds at the end; one uses USD while another uses minor units. **You cannot compare speed when semantics differ.**

### 16.16. Assuming Every Callback Runs Exactly Once

Libraries may run lazily, short-circuit, retry, run concurrently, or optimize stages away. If a callback must execute exactly once, putting that side effect in `map`/`filter` is buggy. **Separate effects from transformations** and verify framework execution contracts.

### 16.17. Overlooking Nulls and Untrusted External Data

Java `Predicate`/Strategy does not automatically check nulls; TypeScript interfaces do not validate raw JSON. Use **decoders/validators at boundaries** to guard the pure core. When nulls are permitted, publish explicit null policies.

### 16.18. Optimizing Single-Request Latency While Hurting System Throughput

A `parallelStream` can cut single-request latency in isolation while saturating the common fork-join pool under concurrent load. Evaluate **p95/p99 latency, throughput, allocations, CPU, and resource contention**, not just single-call timing.

## 17. Practice Exercises: Justified Design Choices

Each answer should cover **(a) input/output spec, (b) choice or combination, (c) risks, (d) testing approach**. Multiple valid answers exist; the solutions afterward offer reference reasoning rather than a single rigid syntax.

### Exercise 1 — Classify the Tool

A function takes `Predicate<Line>` and runs a `for` loop internally to filter items. Is that an HOF, Strategy, or loop? Must it be only one?

### Exercise 2 — Small Filter Choice

An API filters `Customer` by **`points >= minimum`**. There are two rule variants, each a single boolean expression. Do you pick `Predicate<Customer>`, separate Strategy classes, or `if` inside concrete functions? What would change your mind?

### Exercise 3 — Shipping Policies

A system integrates three carriers. Each provides **`quote`, `validateAddress`, `supportsCountry`, `carrierId`**, and its own config version. Choose among multi-callback HOFs, Strategy objects, or a large `switch`. Explain.

### Exercise 4 — Multi-Value Accumulator

Given an `int[]` of thousands of items, compute **count, sum, and maximum** of positive numbers in one pass. Choose among `for`, `Stream`, or a custom collector and explain costs and invariants.

### Exercise 5 — Explaining Purity

A function uses a `for` loop summing into a local `long sum`, modifies no inputs/external variables, and does no I/O. Can it be pure? What condition on mutable inputs is required?

### Exercise 6 — Side-Effecting Lambda

A `Predicate` increments an `AtomicInteger` on every invocation and returns `amount >= 500`. Is it pure? What does `AtomicInteger` solve, and what does it fail to solve?

### Exercise 7 — Single-Method Interface

An interface has a single abstract method `calculate(long)` annotated with `@FunctionalInterface`. Can it be implemented as a lambda? Does that make it an HOF or a Strategy?

### Exercise 8 — Predicate Order

Given `Predicate<String> hasText` checking null/blank and `startsWithVIP` calling `startsWith`. Why is `hasText.and(startsWithVIP)` safer than `startsWithVIP.and(hasText)` on nulls?

### Exercise 9 — Fair Comparison

A benchmark compares a `for` loop over `int[]` against `Stream<Integer>` over a `List<Integer>` constructed inside each iteration. Can the difference be blamed on HOF overhead? Design a fair benchmark.

### Exercise 10 — Runtime Policy

Each tenant's tax rate comes from a remote config service and can change. If each line re-reads config, what happens? How would you use policy snapshots, lambda closures, or Strategy objects to keep a single request consistent?

### Exercise 11 — First Error vs. All Errors

A CSV importer must return **every error** across malformed rows so users can fix them in one pass. Does a fail-fast `for` loop suffice? How do HOF/`Validation` or accumulating loops help?

### Exercise 12 — Premature Strategy

In an app with one fixed rate multiplication and zero real variants, a developer writes 12 classes and a Factory to select strategies. How would you review it?

### Exercise 13 — Strategy Holding a Counter

A singleton Strategy has an `int calls` field incremented via `calls++` inside `accepts`. What risks arise under concurrent requests? How should metrics be separated?

### Exercise 14 — Retry Policy

A system needs backoff rules, max attempts, and error classification. Would you model it with a `Supplier<Long>` or a Strategy object? Who actually sleeps, retries HTTP, and decides to stop?

### Exercise 15 — Traversal Choice on `LinkedList`

An indexed `for` loop traverses a `LinkedList` calling `get(i)`. Why might switching to `Stream` run faster? Would an enhanced `for-each` loop fix the weakness too?

### Exercise 16 — HOF and Closure

A closure captures an `AtomicLong threshold`; the threshold changes mid-stream. Can the run be treated as a consistent snapshot? Redesign for consistent input data.

### Exercise 17 — Stacking Multiple Policies

An order applies **discount, tax, and shipping**; order changes final price. If using three `Function<Money,Money>` chained with `compose`/`andThen`, what must be specified? When are Strategy objects or policy-as-data better?

### Exercise 18 — Spotting `O(n²)`

For each `Order`, code runs `customers.stream().filter(...)` to find its `Customer`. Does switching to nested `for` improve complexity? Which algorithmic fix should come first?

### Exercise 19 — Separating Effects

A Strategy `quote(Order)` calls an exchange-rate HTTP API, reads `Clock.systemUTC`, writes audit logs, then calculates totals. Propose how to split functional core and imperative shell.

### Exercise 20 — Choosing for Small Workloads

Requests have 20 `OrderLine`s doing simple integer additions, while 95% of latency sits in DB/network calls. Should you rewrite every `Stream` into `for` assuming `for` is faster? What data is needed to decide?

### Exercise 21 — Stateful Parser

Write a parser scanning characters with states **`insideQuote`, `escaped`, `index`, `errors`**. Do you prefer a loop or HOF chains? When are parser combinators worth trying?

### Exercise 22 — Runtime Policy Toggling

A system enables/disables three promotions by market, tenant, and effective timestamp. Propose a data/policy/version model and where config is loaded. Must you create 3 Strategy classes?

### Exercise 23 — Sum Function Properties

With non-negative `Line` amounts and no overflow, write at least four properties for thresholded summation to property-test all three implementations.

### Exercise 24 — Making a Design Decision

Suppose a large rating module has 10 carriers, multiple operations, multi-tenancy, versioned policies, DB inputs, and strict p99 latency SLAs. Write a concise decision covering **primary choice, I/O boundaries, immutable data, traversal, testing, and benchmarking**, rather than simply saying “use Strategy”.

## 18. Suggested Answers and Reasoning

**Exercise 1.** The function is **simultaneously an HOF and loop-based**: HOF because it accepts `Predicate`; loop as its traversal implementation. If `Predicate` embodies a strategic rule interface, it also implements Strategy broadly. Do not force a single label.

**Exercise 2.** Named `Predicate<Customer>` is usually compact and composable:

~~~java
java.util.function.Predicate<Customer> qualifies =
    customer -> customer.getPoints() >= minimum;
~~~

This sketch assumes `Customer`/`minimum` from the app. If used in only one place with no variants yet, a concrete method with a direct `if` works too. Once the rule gains ID/version, multiple calculations, and audit needs, **Strategy objects or policy-as-data** fit better.

**Exercise 3.** Strategy objects fit well because each carrier groups **multiple cohesive operations**, `carrierId` metadata, and config versioning. Design `ShippingPolicy` with `supportsCountry`, `validateAddress`, `quote`, and `id`. Keep secrets/gateways out of the pure core; outer adapters handle network and lifecycle.

**Exercise 4.** A `for` loop with local count/sum/max accumulators is crisp and returns an immutable `Stats`. Specify empty-positive behavior (e.g., `OptionalInt` max). A custom collector works if composition/parallelism is needed, but requires correct supplier/accumulator/combiner contracts, overflow guards, and tests. **Multiple accumulators do not automatically require Strategy.**

**Exercise 5.** It is observationally pure provided the input array is not mutated concurrently and no external I/O occurs. A local `sum` variable does not make it impure. If another thread mutates the array or I/O happens, enforce ownership/snapshots or move boundaries.

**Exercise 6.** Impure because the callback mutates the counter; `AtomicInteger` makes increments atomic across threads without removing the side effect. It does not make invocation count reliable under lazy/short-circuiting pipelines or retries, nor guarantee determinism if conditions read external mutable state.

**Exercise 7.** Yes. Functional interfaces can be implemented by lambdas:

~~~java
@FunctionalInterface
interface Calculator {
    long calculate(long amount);
}

Calculator doubleAmount =
    x -> Math.multiplyExact(x, 2L);
~~~

It represents **behavior abstraction** of a single-method Strategy. Functions accepting `Calculator` are HOFs. Whether `Calculator` makes call sites HOFs depends on APIs taking/returning function values, not the annotation alone.

**Exercise 8.** Java's `Predicate.and` short-circuits and evaluates **`hasText` first**. If `text` is null, `hasText` returns false and `startsWithVIP` never runs. Reversing them calls `startsWith` on null, throwing `NullPointerException`. When composing predicates, **order can matter**.

**Exercise 9.** No. Differences include **`int[]` vs. `List<Integer>` layout**, boxing, list allocation inside the benchmark, and traversal. To isolate Java Stream overhead, compare `for` and `Arrays.stream(int[])` on the **same `int[]`** with the same algorithm. To compare `Predicate` vs. Strategy, keep the same loop and swap only the call, measuring via JMH after warm-up.

**Exercise 10.** Reading config per line lets one request observe **multiple tax versions**. The shell authenticates the tenant, fetches a versioned/effective policy snapshot, and passes it to the pure core. Either a lambda capturing the resolved primitive rate or a Strategy holding an immutable rate works; choose based on IDs, operation count, and config needs.

**Exercise 11.** Fail-fast `for` **does not satisfy** reporting all errors. Use a `for` loop appending to a local `List<ValidationError>`, or an Applicative `Validation` model combining independent checks. Never throw early and abort if the contract demands all errors.

**Exercise 12.** Recommend simplifying to a concrete calculation function; if only a rate varies, pass the rate or immutable policy data. Document real variants before introducing Strategy hierarchies. Without runtime selection/metadata/lifecycle needs, 12 classes and a factory add overhead with no clear gain.

**Exercise 13.** `calls++` on a shared singleton is non-atomic: lost increments, data races, order-dependent tests, and wrong metrics. Move metrics to an adapter/decorator or shell with thread-safe contracts; policy decisions need not know counters. Using `AtomicInteger` keeps side effects and risks contention.

**Exercise 14.** A Strategy holding **`maxAttempts`/backoff/error policy** and related methods reads better than a lone `Supplier<Long>` returning delays. The shell/orchestrator owns **sleeping/scheduling, HTTP retries, timeouts, cancellation, idempotency, and stopping**. The Strategy itself can remain pure when computing `shouldRetry`/delay from inputs.

**Exercise 15.** `LinkedList.get(i)` is `O(n)` per lookup, making indexed loops `O(n²)`. `Stream` or **`for-each`/Iterator** walks links sequentially in `O(n)`. The speedup comes from **data access complexity**, not “Streams are inherently faster than `for`”.

**Exercise 16.** No. Reading an advancing `AtomicLong` lets different items see different thresholds. Read **`long thresholdSnapshot = threshold.get()`** once before iterating, capturing the immutable primitive in the `Predicate`. For request-wide consistency, capture snapshots at the boundary and record policy versions if audited.

**Exercise 17.** Specify **currency units, application order, rounding, overflow, eligibility rules, and failure cases**. `compose`/`andThen` encodes ordering without enforcing domain rules. If the three steps form a **policy with metadata and multiple ops**, Strategy objects or policy-as-data + pure functions keep the whole policy cohesive. Never reorder tax and discount arbitrarily.

**Exercise 18.** Both nested `Stream` and nested `for` are `O(n × m)` when scanning all customers per order. Build `Map<CustomerId, Customer>` once for `O(n + m)` expected time with good hashing; trade memory for the `Map` and define duplicate-key rules. **Algorithm/data-structure fixes** beat syntax tweaks.

**Exercise 19.** Shell fetches `ExchangeRateSnapshot` over HTTP with timeout/retry, reads one `Instant` from `Clock`, resolves validated policy, and records controlled audit logs. Core takes `Order`, `RateSnapshot`, timestamp, and `PricingPolicy`, returning `Quote` or `Result`. Any Strategy inside should use immutable snapshots without live network calls for reproducible pricing.

**Exercise 20.** Do not rewrite all Streams to `for` without an identified hotspot. When DB/network takes 95% of request time, shaving a fraction off the remaining 5% barely moves end-to-end latency. Profile end-to-end, check allocations/GC, and microbenchmark only if traversal matters. Prefer clear, accurate, testable code when differences are negligible.

**Exercise 21.** A loop managing **explicit local state** is often easier to debug when handling escapes, quotes, error offsets, and sequential rules. Parser combinators/HOFs pay off for large grammars, rule composition, controlled backtracking, rich diagnostics, or reusable sub-parsers. Evaluate complexity, performance, and real grammar tests.

**Exercise 22.** Shell fetches policy snapshots for authenticated market/tenant and effective timestamp, attaches ID/version, and passes immutable `PolicyData` or immutable Strategy into the core. **Three separate classes are unnecessary** if promotions differ only in parameters; one data structure and pure evaluator suffice. Use Strategy objects only when promotions have distinct algorithms/protocols.

**Exercise 23.** For valid non-negative, non-overflowing data:

1. Empty list yields `0`.
2. Adding an inactive line leaves total unchanged.
3. Increasing threshold never increases total.
4. Permuting `Line`s leaves total unchanged.
5. Adding a qualifying active line increases total by its exact amount.
6. All three implementations return identical outcomes under identical policies.

These hold conditionally for pure callbacks/strategies and stable sources; never claim commutativity if rounding, state, or side effects exist.

**Exercise 24.** A reasoned decision could state:

> Use a **`ShippingPolicy` interface** per carrier because each bundles multiple cohesive operations, `carrierId`, `policyVersion`, and immutable config; keep network clients out of pure pricing rules. The shell loads order/tenant/policy snapshots from DB/gateways, checks authorization, and validates inputs. The core takes immutable `Order` and policy, using a clear `for` loop to aggregate lines and invoke pure policy methods without forcing Streams everywhere. Run contract tests across all carriers, unit tests on values and rounding, and integration tests on gateways/DB/timeouts; benchmark hot paths with JMH and load-test p99 under realistic concurrency. Optimize or switch traversal only if profiling identifies a real bottleneck.

What matters is **covering boundaries and verification evidence**. Saying “Strategy is always best because it is extensible” without addressing data, I/O, versions, and p99 leaves the design unsolved.

## 19. Summary: Choose by What Varies and What Constrains You

### 19.1. Project Decision Flow

~~~mermaid
flowchart TD
    A["Operation / rule to design"] --> B{"Does behavior vary?"}
    B -->|"No or rarely"| C["Concrete function / clear loop"]
    B -->|"Yes"| D{"Single small operation?"}
    D -->|"Yes"| E["HOF: Predicate / Function / Comparator"]
    D -->|"No"| F["Strategy object or Policy-as-data"]
    C --> G{"Complex traversal or hotspot?"}
    E --> G
    F --> G
    G -->|"Yes"| H["Pick for / Iterator / Stream by semantics"]
    G -->|"Not yet"| I["Prioritize clarity and testability"]
    H --> J["Correctness tests + JMH / load tests if needed"]
    I --> J
    J --> K["Document trade-offs and review"]
~~~

### 19.2. Code Review Checklist

| Question | What to verify |
| --- | --- |
| Are there genuine policy/algorithm variants? | Avoid abstractions with zero variants |
| Where does variation live? | Behavior vs. data traversal |
| Does one callback express the rule cleanly? | If yes, HOF stays simple |
| Does the policy have ID/version/multiple methods? | Strategy or policy-as-data may pay off |
| Is a loop juggling too many duties? | Extract pure rules and keep traversal clear |
| Are side effects hidden in callbacks/Strategies? | Move I/O to boundaries |
| Are inputs immutable snapshots and validated? | Enables determinism and thread safety |
| Fail-fast or accumulate errors? | Set semantics before syntax |
| Are there stateful ops or early exits? | Do not swap algorithms casually |
| Is mutable state shared concurrently? | Audit races, ownership, and lifecycle |
| Do tests verify equivalence across variants? | Preserve business semantics |
| Was real performance measured? | Never claim speed without evidence |
| Is abstraction cost justified? | Readability, change cost, debugging, onboarding |

### 19.3. Remember Three Short Questions

- **HOF:** “Do I simply need to pass a varying behavior?”
- **Strategy object:** “Do I need to model a policy with identity, configuration, or multiple related operations?”
- **Loop:** “How should I express traversal and local accumulation so it stays accurate, clear, and fast enough?”

All three can simultaneously get a **yes** in one system — for instance, a `for` loop calling a Strategy implemented as a functional interface, or an HOF implemented with a loop internally.

### 19.4. Conclusion

**Higher-order functions, Strategy objects, and loops are not three maturity levels of software design.** HOFs shine for small, composable variations; Strategy objects shine when policies carry domain identity, config, and multiple operations; loops shine when traversal, early exit, or sequential accumulation read best directly. All three combine smoothly without violating functional programming principles.

Good design still demands **accurate business rules, clear data, bounded side effects, explicit error contracts, reproducible tests, and measurement-driven performance decisions**. Introduce just enough abstraction to clarify **what actually varies**, then pick the simplest implementation that protects those invariants.
