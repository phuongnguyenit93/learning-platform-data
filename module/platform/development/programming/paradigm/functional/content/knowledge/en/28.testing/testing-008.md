# Testing Relations Across Runs When Specific Outputs Are Hard to Determine

A familiar test takes the shape: given input `x`, call `f(x)`, and compare with an **expected answer**. Yet for some programs, **knowing the right answer for each input is difficult**: delivery-route optimizers, ranking engines, large-scale data aggregations, complex transformers, or parallel algorithms. Writing `assertEquals(expected, actual)` alone falls short because computing `expected` itself may be harder or costlier than running the system under test.

**Metamorphic testing** addresses part of this challenge by verifying **relations across multiple runs**, instead of requiring exact expected values for every individual run. Starting from an initial input, we construct follow-up inputs via a **justified transformation**, run the program on both, and assert an **output relation required by the contract**.

This lesson belongs to the **Testing** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. Functional programming aligns naturally with this technique because **pure functions**, **immutable data**, **function composition**, **associativity**, and **algebraic laws** supply rich verifiable relations. Even so, distinguish a **genuine contract law** from a convenient guess: a wrong relation yields broken tests, while a right yet overly weak relation lets bugs slip through.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain **the test oracle problem**: when knowing the exact expected output of a single run is hard.
- Formulate a **metamorphic relation (MR)** comprising input preconditions, input transformation, and output constraints.
- Distinguish metamorphic testing from **example-based unit tests**, **property-based testing**, **differential testing**, and **fuzz testing**.
- Select appropriate MRs for pure functions, normalization, sorting, data aggregation, Stream pipelines, and numeric calculations.
- Implement tests in Java 17 and JUnit 5 using **fixed-seed** random generation for reproducible failures.
- Recognize limits of metamorphic laws under `null`, exceptions, overflow, floating point, shared state, or concurrency.
- Design high-value tests: combine MRs with golden examples, invariants, shrunk counterexamples, and avoiding relations satisfied even by broken programs.

## 2. The Test Oracle Problem: How Do We Know the Output Is Right?

A conventional test has three parts:

```text
Input x  →  System Under Test f  →  Actual f(x)
                                      │
                                      ▼
                            Compare to Expected(x)
```

Example of a pure summation function:

```java
static int add(int a, int b) {
    return a + b;
}
```

For `add(2, 3)`, the answer is obviously `5`. Its oracle is cheap and unambiguous:

```java
assertEquals(5, add(2, 3));
```

Now imagine a scheduler routing thousands of orders under hundreds of time, vehicle, and location constraints. Computing "the single optimal schedule" independently for every dataset can be impractical.

This is **the oracle problem**: we lack a simple, independent, trustworthy way to determine complete right outputs for arbitrary inputs.

Four common scenarios:

| Scenario | Why Exact Expectations Are Hard | Testable Relation |
| --- | --- | --- |
| Sorting millions of items | Impractical to hand-write full sorted output | Reordering input does not change output sorted by key |
| Large report totals | Hard to verify every number manually | Splitting input into two halves and summing equals whole sum |
| Text normalizer | Vast character/format combinations | Normalizing twice equals once, **if the spec requires it** |
| Optimization engine | Optimal solution unknown | Renaming meaningless identifiers preserves solution quality |

**Metamorphic testing does not conjure absolute oracles out of thin air.** It replaces the hard question "what is `f(x)` exactly?" with an often simpler question: "how must `f(x)` and `f(T(x))` relate to each other?"

## 3. Structure of a Metamorphic Relation

An MR typically consists of:

1. **Source input (`x`):** initial input.
2. **Input transformation (`T`):** rule producing one or more follow-up inputs from `x`.
3. **Source output:** result `f(x)`.
4. **Follow-up output:** result `f(T(x))`.
5. **Output relation (`R`):** condition that must hold between the outputs.
6. **Precondition (`P`):** domain where the relation is guaranteed to hold.

Notation:

\[
P(x) \Longrightarrow R\bigl(f(x), f(T(x))\bigr)
\]

When outputs must be **equal**:

\[
P(x) \Longrightarrow f(T(x)) = f(x)
\]

Yet the relation need not be equality. For example, with money summation:

\[
f(x \mathbin{+\!\!+} x)=2f(x)
\]

where `++` denotes list concatenation, provided calculations do not overflow and items are priced independently.

Visual illustration:

```mermaid
flowchart TD
    A["Source input x"] --> B["System under test: f(x)"]
    A --> C["Transform T(x)"]
    C --> D["System under test: f(T(x))"]
    B --> E["Check relation R"]
    D --> E
    F["Precondition P(x)"] --> E
    E --> G["Pass or counterexample"]
```

For an MR to be valid, **`T` and `R` must come from the specification, mathematics, or proven business properties**, not guessed from observing a few runs.

## 4. Distinguishing Closely Related Testing Techniques

| Technique | Needs Exact Expected Output Per Input? | Core Idea |
| --- | --- | --- |
| **Example-based unit testing** | Usually yes | `f(2, 3) == 5` |
| **Property-based testing** | Not necessarily | Generate many inputs and verify a general property |
| **Metamorphic testing** | Not needed for individual runs | Create **related runs** and check output relations |
| **Differential testing** | No manual answer if multiple implementations exist | Compare independent implementations on identical inputs |
| **Fuzz testing** | Not necessarily | Feed diverse/malformed inputs to find crashes, invariant breaks, or anomalies |

These techniques **combine well**. A property-based test can generate thousands of source inputs, construct follow-ups for each, and verify an MR. A differential test can also apply MRs to check whether two implementations react identically to input transformations.

**What defines metamorphic testing is not just "using randomness."** Its essence is **the relation across executions**. Generating random inputs and merely asserting "no exception thrown" is not an MR in the core sense.

## 5. Opening Example: Sorting and Input Permutations

Suppose a program sorts a list of integers in ascending order:

```java
import java.util.List;

static List<Integer> sortAscending(List<Integer> input) {
    return input.stream().sorted().toList();
}
```

For long lists, writing expected outputs by hand is tedious. Yet a clear rule holds:

> **Permuting the input must not change the ascending sorted list**, provided all elements are retained and sorting criteria stay fixed.

Example:

```java
List<Integer> source = List.of(7, 2, 7, -1);
List<Integer> followUp = List.of(7, -1, 2, 7);

System.out.println(sortAscending(source));
// [-1, 2, 7, 7]

System.out.println(sortAscending(followUp));
// [-1, 2, 7, 7]
```

We do not need to know the sorted list beforehand; we simply assert:

```java
assertEquals(
        sortAscending(source),
        sortAscending(followUp)
);
```

### 5.1. Stating the MR Precisely

- **P:** input is a finite list of non-null `Integer`s; comparison defines a consistent ordering.
- **T:** produce a permutation of **all** elements, adding/removing none and preserving multiplicities.
- **R:** both output lists match under `List.equals`.

A transformation like "delete all duplicates" **violates the premise**. Removing duplicates changes element counts, making an equality assertion a false MR.

### 5.2. Why Are Other Checks Still Needed?

A broken function always returning an empty list:

```java
static List<Integer> brokenSort(List<Integer> input) {
    return List.of();
}
```

still satisfies:

```text
brokenSort(x) == brokenSort(permutation(x))
```

because both are empty. Thus **MRs do not prove full correctness**. Supplement with invariants and a few golden examples:

- Output must have **the same element count** as input.
- Output must be **non-decreasing** under the comparator.
- Each value's multiplicity in output must equal its multiplicity in input.
- Several small cases with known expected outputs.

Metamorphic testing finds bugs through relations, without replacing all other oracles.

## 6. Another Example: Normalization as an Idempotent Operation

If the spec requires running a normalizer multiple times to leave the first normalized output unchanged, we have **idempotence**:

\[
N(N(x))=N(x)
\]

Suppose search-keyword normalization covers ASCII letters, digits, and whitespace:

```java
import java.util.Locale;

static String normalize(String raw) {
    return raw.strip().toLowerCase(Locale.ROOT);
}
```

Example:

```java
String source = "  Functional Programming  ";

String once = normalize(source);
String twice = normalize(once);

System.out.println(once);  // functional programming
System.out.println(twice); // functional programming
```

MR:

- **P:** input string is non-null and within the character domain supported by the normalization spec.
- **T:** `T(x) = normalize(x)`.
- **R:** `normalize(T(x)) == normalize(x)`.

For operations like appending timestamps, signing with a nonce, or bumping revisions, idempotence is **not** desired. Never apply this rule just because a method is named `normalize` or `transform`.

### 6.1. Another Transformation: Adding Boundary Whitespace

If normalization intentionally strips leading and trailing spaces:

\[
N(\text{"  "} + x + \text{"  "})=N(x)
\]

```java
String source = "HELLO";
String modified = "  " + source + "  ";

assertEquals(normalize(source), normalize(modified));
```

This relation catches different defects from idempotence: a function forgetting `strip()` stays idempotent yet fails invariance under padding whitespace.

**Lesson:** Design multiple MRs that are **independent in the fault classes they detect**, rather than variants of one weak relation.

## 7. Commonly Useful Relation Families

| Relation Family | Input Transformation | Expected Relation | Required Preconditions |
| --- | --- | --- | --- |
| **Permutation invariance** | Reorder elements | `f(permute(x)) = f(x)` | Problem is order-independent |
| **Idempotence** | Feed output back as input | `f(f(x)) = f(x)` | `f` is genuinely a normalization/projection |
| **Split then merge** | Partition data into `a`, `b` | `f(a ++ b) = combine(f(a), f(b))` | Valid combiner exists without losing context |
| **Input duplication** | `x → x ++ x` | `sum(x ++ x) = 2 sum(x)` | Linear aggregation, no overflow |
| **Semantic-neutral renaming** | Rename auxiliary IDs consistently | Outputs rename correspondingly | IDs do not govern tie-breaks or priority |
| **Monotonicity** | Increase an input quantity | Output does not decrease | Function and policy are genuinely monotonic |
| **Round-trip** | Encode then decode | `decode(encode(x)) = x` | Domain supported without information loss |
| **Composition / expression equivalence** | Rewrite pipeline with equivalent expression | Equal results | Pure steps, valid algebraic laws |
| **Sequential / parallel equivalence** | Switch `stream()` to `parallelStream()` | Equal result values | Non-interfering functions, lawful combiner |
| **Irrelevant data addition** | Add items excluded by filter | Query result stays unchanged | Added items truly do not affect target |

**No relation holds for every problem.** Adding items to a cart might decrease **total payable** if threshold discounts trigger. Adding records can alter rankings under a `top-K` cutoff. Selecting MRs is **specification analysis**, not copying a universal law list.

## 8. Split-and-Merge Relations: Roots in Associativity

For a `sum` over lists of integers small enough not to overflow:

\[
sum(a \mathbin{+\!\!+} b) = sum(a)+sum(b)
\]

This relates **one run on all data** to **two runs on subsets**.

```java
import java.util.List;
import java.util.stream.Stream;

static long sumAll(List<Long> values) {
    return values.stream()
            .reduce(0L, Math::addExact);
}

List<Long> left = List.of(2L, 5L);
List<Long> right = List.of(7L, 11L);

List<Long> together = Stream.concat(
        left.stream(), right.stream()
).toList();

assertEquals(
        sumAll(together),
        Math.addExact(sumAll(left), sumAll(right))
);
```

Because addition has identity `0` and is associative in the non-overflow domain, we can sum parts and combine.

### 8.1. This Relation Does Not Apply to Every `reduce`

For subtraction:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Subtraction with `reduce` is not an associative combiner suitable for arbitrary split-and-merge reasoning. If execution splits across parallel workers, differing groupings yield differing answers.

With floating-point numbers, real-number associativity **does not automatically give bit-for-bit `double` associativity** due to rounding. Every MR must state **the numeric domain and comparison relation**.

### 8.2. Split/Merge Relations Help Verify Paginated or Sharded Systems

A paged reporting service might calculate:

```text
report(allRows)  ≟  merge(report(page1), report(page2), ...)
```

This holds only if `report` merges lawfully. If a report computes **the median**, averaging page medians does not yield the global median. If a report computes **top-K**, merging must retain enough candidates and apply consistent tie-breaking.

Never assume "split then add" works merely because an application uses `Stream` or `reduce`.

## 9. Business Example: Computing Cart Subtotal

We build a pure Java 17 function used throughout testing.

Illustrative policy:

- Each line has non-negative `unitPriceVnd` and positive `quantity`.
- Total = sum of `unitPriceVnd × quantity` across lines.
- No discounts, shipping fees, or cart-wide rounding.
- If multiplication or addition overflows `long`, `Math.multiplyExact`/`Math.addExact` throws.

Save as `CartTotals.java`:

```java
import java.util.List;
import java.util.Objects;

public final class CartTotals {

    private CartTotals() {}

    public record Line(long unitPriceVnd, int quantity) {
        public Line {
            if (unitPriceVnd < 0L || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid price or quantity"
                );
            }
        }
    }

    public static long subtotal(List<Line> source) {
        Objects.requireNonNull(source, "source");

        // Snapshot container; Line is an immutable record.
        List<Line> lines = List.copyOf(source);

        return lines.stream()
                .mapToLong(line -> Math.multiplyExact(
                        line.unitPriceVnd(),
                        line.quantity()
                ))
                .reduce(0L, Math::addExact);
    }
}
```

Example usage:

```java
List<CartTotals.Line> cart = List.of(
        new CartTotals.Line(100_000, 2),
        new CartTotals.Line(40_000, 1)
);

System.out.println(CartTotals.subtotal(cart)); // 240000
```

For this function, we can define multiple MRs.

### 9.1. MR1 — Permuting Line Items Leaves Subtotal Unchanged

```text
subtotal(cart) = subtotal(reverse(cart))
```

Because summation does not depend on line order, reversing leaves the amount unchanged within the valid domain.

### 9.2. MR2 — Splitting One Line into Two Preserves Subtotal

A line `Line(price, quantity)` with `quantity >= 2` can be split into:

```text
Line(price, quantity - 1)
Line(price, 1)
```

Both lines still total `price × quantity`. We verify:

\[
subtotal([Line(p,q)]) =
subtotal([Line(p,q-1), Line(p,1)])
\]

for `p ≥ 0`, `q ≥ 2`, with no multiplication/addition overflow.

This relation catches more than calling the function twice on the same input: it probes **per-line calculation defects**, such as accidentally adding a surcharge to every line.

### 9.3. MR3 — Duplicating the Entire Cart Doubles the Subtotal

```text
subtotal(cart ++ cart) = 2 × subtotal(cart)
```

Additional precondition: the doubled value fits in `long`. This relation would be **false** if `subtotal` included a fixed per-cart fee; hence it applies only to `subtotal` as specified above, not blindly to `checkoutTotal`.

### 9.4. MR4 — Adding a Zero-Priced Line Does Not Change Subtotal

```text
subtotal(cart ++ [Line(0, 1)]) = subtotal(cart)
```

This catches mistakenly adding **a per-line fee**, and holds only for a merchandise subtotal with no per-line flat surcharge.

## 10. Java 17 / JUnit 5 Tests: Cart Subtotal Metamorphic Relations

The JUnit Jupiter suite below tests all four MRs. Save as `CartTotalsMetamorphicTest.java` alongside `CartTotals.java` with JUnit 5 configured.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import org.junit.jupiter.api.Test;

class CartTotalsMetamorphicTest {

    @Test
    void reorderingLinesDoesNotChangeSubtotal() {
        List<CartTotals.Line> source = List.of(
                new CartTotals.Line(100_000, 2),
                new CartTotals.Line(40_000, 1),
                new CartTotals.Line(15_000, 3)
        );

        List<CartTotals.Line> reversed = new ArrayList<>(source);
        Collections.reverse(reversed);

        long original = CartTotals.subtotal(source);
        long transformed = CartTotals.subtotal(reversed);

        assertEquals(original, transformed);
    }

    @Test
    void splittingOneLinePreservesSubtotal() {
        List<CartTotals.Line> original = List.of(
                new CartTotals.Line(50_000, 3)
        );

        List<CartTotals.Line> split = List.of(
                new CartTotals.Line(50_000, 2),
                new CartTotals.Line(50_000, 1)
        );

        assertEquals(
                CartTotals.subtotal(original),
                CartTotals.subtotal(split)
        );
    }

    @Test
    void duplicatingCartDoublesSubtotalWithinSafeRange() {
        List<CartTotals.Line> source = List.of(
                new CartTotals.Line(100_000, 2),
                new CartTotals.Line(40_000, 1)
        );

        List<CartTotals.Line> duplicated = new ArrayList<>(source);
        duplicated.addAll(source);

        assertEquals(
                Math.multiplyExact(2L, CartTotals.subtotal(source)),
                CartTotals.subtotal(duplicated)
        );
    }

    @Test
    void addingZeroPricedLineDoesNotChangeSubtotal() {
        List<CartTotals.Line> source = List.of(
                new CartTotals.Line(25_000, 2)
        );

        List<CartTotals.Line> withZero = new ArrayList<>(source);
        withZero.add(new CartTotals.Line(0, 1));

        assertEquals(
                CartTotals.subtotal(source),
                CartTotals.subtotal(withZero)
        );
    }
}
```

**Why are these tests metamorphic?** Each builds a **follow-up input** from `source` by a rule, runs **the same system under test** on both inputs, and verifies the relation between their outputs—without hand-computing every output.

Even so, keep at least one golden example:

```java
@Test
void knownSmallCartHasCorrectSubtotal() {
    assertEquals(
            240_000L,
            CartTotals.subtotal(List.of(
                    new CartTotals.Line(100_000L, 2),
                    new CartTotals.Line(40_000L, 1)
            ))
    );
}
```

A function always returning `0` would pass all four MRs; the golden example catches that immediately.

## 11. How Do Metamorphic Testing and Property-Based Testing Combine?

Instead of one fixed cart, **generate many valid small carts** and apply the same MR to each, forming a **pair** of source and follow-up inputs.

Using Java 17 without extra property-based libraries:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;

import org.junit.jupiter.api.Test;

class GeneratedCartMetamorphicTest {

    @Test
    void generatedCartsKeepSubtotalWhenReordered() {
        long seed = 20_261_207L;
        Random random = new Random(seed);

        for (int caseIndex = 0; caseIndex < 300; caseIndex++) {
            int size = 1 + random.nextInt(15);

            List<CartTotals.Line> source = new ArrayList<>();

            for (int i = 0; i < size; i++) {
                long price = random.nextInt(100_000);
                int quantity = 1 + random.nextInt(10);

                source.add(new CartTotals.Line(price, quantity));
            }

            List<CartTotals.Line> reversed =
                    new ArrayList<>(source);
            Collections.reverse(reversed);

            assertEquals(
                    CartTotals.subtotal(source),
                    CartTotals.subtotal(reversed),
                    "seed=" + seed + ", case=" + caseIndex
            );
        }
    }
}
```

Good design properties here:

- **Fixed seed:** on failure, replay the exact generated sequence.
- **Bounded domain:** `price < 100_000`, `quantity ≤ 10`, max 15 lines, so totals never overflow `long`.
- **Independent transformation:** reversing the list never uses system outputs to "construct expectations."
- **Contextual error message:** prints case index and seed for reproduction.

Still, one fixed seed explores **only a finite dataset**. In CI pipelines, you can run multiple recorded seeds and archive seeds from newly uncovered failures. When using a PBT framework like jqwik, you gain built-in generators, shrinking, and counterexample reports—though such a framework is **not mandatory** to practice metamorphic testing.

### 11.1. Small Counterexamples Matter More Than High Random Volume

A failure on 300 lines is much harder to diagnose than one on 2 lines. When a counterexample appears, **shrink** it:

1. Remove lines that do not affect the failure.
2. Reduce quantities and prices to simple numbers.
3. Simplify the input transformation.
4. Keep a reproducible **small source input + follow-up input + observed outputs**.

For instance, if a bug triggers only with two equal-priced lines, `[(10,1), (10,1)]` has far more diagnostic clarity than a 100-item list.

Ensure shrinking preserves **MR preconditions**. Unchecked shrinking can step outside the domain, turning the "failure" into a test bug rather than a system bug.

## 12. MRs for Sorting: Combining Multiple Independent Relations

To show how multiple relations reinforce each other, consider sorting non-null integers:

```java
import java.util.List;

static List<Integer> sortValues(List<Integer> input) {
    return input.stream().sorted().toList();
}
```

Check three properties:

**(1) Invariance under permutation**

```java
assertEquals(
        sortValues(source),
        sortValues(reversedSource)
);
```

**(2) Idempotence**

```java
assertEquals(
        sortValues(source),
        sortValues(sortValues(source))
);
```

**(3) Output invariant**

```java
List<Integer> output = sortValues(source);

for (int i = 1; i < output.size(); i++) {
    if (output.get(i - 1) > output.get(i)) {
        throw new AssertionError("Result is not sorted");
    }
}
```

Add an invariant for **multiplicity preservation**:

```java
import java.util.HashMap;
import java.util.Map;

static Map<Integer, Long> frequencies(List<Integer> values) {
    Map<Integer, Long> counts = new HashMap<>();

    for (Integer value : values) {
        counts.merge(value, 1L, Long::sum);
    }

    return counts;
}

assertEquals(frequencies(source), frequencies(output));
```

These snippets assume placement inside a test class with `source` and `reversedSource` prepared. `frequencies` acts as a **component oracle** without re-implementing sorting, catching dropped or duplicated items.

### 12.1. When a Comparator Checks Only Part of an Object

Suppose `Order(id, amount)` is sorted **only by `amount`**. Two orders with equal `amount` may keep their relative input order due to sort stability; permuting the input can leave the full `Order` list **different** while still valid.

Thus the MR "permute input → strictly equal output lists" **does not hold** if the contract permits multiple orderings among tied elements.

Fix this in one of two ways:

- **Add a tie-breaker:** compare by `amount` then `id` if business rules require a total order.
- **Relax the relation:** compare only the `amount` sequence and multiplicities, or compare sets/multisets per contract.

Never modify tests to force the implementation to satisfy guarantees the spec never promised.

## 13. MRs with the Stream API and Function Composition

In functional style, many transformations yield useful laws.

### 13.1. `map` Distributes Over List Concatenation

For pure `f` and ordered sources:

\[
map(f,\ a \mathbin{+\!\!+} b)
=
map(f,a) \mathbin{+\!\!+} map(f,b)
\]

Example:

```java
import java.util.List;
import java.util.stream.Stream;

List<Integer> left = List.of(1, 2);
List<Integer> right = List.of(3, 4);

List<Integer> together = Stream.concat(
        left.stream(), right.stream()
).map(n -> n * n).toList();

List<Integer> separately = Stream.concat(
        left.stream().map(n -> n * n),
        right.stream().map(n -> n * n)
).toList();

assertEquals(together, separately); // [1, 4, 9, 16]
```

Both forms agree when the mapper depends solely on each element. If the mapper increments a shared counter or reads mutable state across callbacks, this relation breaks.

### 13.2. `filter` Distributes Over Concatenation

For a pure predicate `p`:

\[
filter(p,\ a \mathbin{+\!\!+} b)
=
filter(p,a) \mathbin{+\!\!+} filter(p,b)
\]

```java
List<Integer> combined = Stream.concat(
        left.stream(), right.stream()
).filter(n -> n % 2 == 0).toList();

List<Integer> separated = Stream.concat(
        left.stream().filter(n -> n % 2 == 0),
        right.stream().filter(n -> n % 2 == 0)
).toList();

assertEquals(combined, separated); // [2, 4]
```

If a predicate depends on **absolute element position** or counts calls, splitting data alters filtering conditions. Never apply this MR to a stateful filter.

### 13.3. Sequential vs. Parallel `map`/`filter`

With an ordered `List` source and stateless, non-interfering callbacks:

```java
List<Integer> source = List.of(1, 2, 3, 4, 5, 6);

List<Integer> sequential = source.stream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * 10)
        .toList();

List<Integer> parallel = source.parallelStream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * 10)
        .toList();

assertEquals(sequential, parallel);
```

This MR works well when migrating a **pure** pipeline to parallel execution. `toList()` preserves the ordered source's encounter order. **Callback execution order** may still vary and must not appear in expectations.

If you change the terminal operation to a `forEach` appending into a shared `ArrayList`, this relation breaks immediately. `parallelStream` does not fix race conditions.

## 14. Functor and Monad Laws and Their Limits in Java

For structures supporting `map` and `flatMap`, algebraic laws such as identity, composition, left identity, right identity, and associativity serve as strong relations.

Example with `Optional<T>`:

```java
import java.util.Optional;
import java.util.function.Function;

Optional<String> value = Optional.of("FP");

assertEquals(
        value,
        value.map(Function.identity())
);

assertEquals(
        value,
        value.flatMap(Optional::of)
);
```

When `A → Optional<B>` functions are valid and pure, `flatMap` associativity reads:

```text
m.flatMap(f).flatMap(g)
    =
m.flatMap(x -> f(x).flatMap(g))
```

However, **do not apply these laws mechanically to arbitrary Java functions that might return `null`**.

### 14.1. Counterexample of `Optional.map` with `null`

`Optional.map` converts a **`null` mapper result** into `Optional.empty()`. Meanwhile, `Function.andThen` passes `null` from `f` directly into `g`:

```java
Function<String, String> f = text -> null;
Function<String, String> g = text ->
        text == null ? "RECOVERED" : text;

Optional<String> source = Optional.of("A");

Optional<String> left = source.map(f).map(g);
Optional<String> right = source.map(f.andThen(g));

System.out.println(left);  // Optional.empty
System.out.println(right); // Optional[RECOVERED]
```

Hence:

```text
m.map(f).map(g) == m.map(f.andThen(g))
```

**does not hold for all Java `Function`s**. When deriving metamorphic tests from Functor laws, constrain the function domain to satisfy the contract—such as **no `null` returns**, no side effects, and no unmodeled exceptions.

**A false MR causes tests to fail on right implementations.** Justifying premises matters more than copying an equation from a textbook.

### 14.2. Immutability Laws Do Not Mean Reference Identity

Two `Optional`s or lists can be equal in content while being **two distinct objects**. For value tests, prefer `equals`/`assertEquals` over `==` unless the contract explicitly demands identity.

If outputs wrap mutable objects, `equals` results can even change over time; snapshot immutably before comparing or use value types with clear invariants.

## 15. Monotonicity: Strong Yet Easily Misapplied

A common relation:

> Moving an input in one direction never moves the output in the opposite direction.

Formally:

\[
x' \ge x \Longrightarrow f(x') \ge f(x)
\]

For instance, if `calculateBasePrice(quantity)` computes `unitPrice × quantity` with non-negative price and no discounts:

```java
static long basePrice(long unitPrice, int quantity) {
    if (unitPrice < 0 || quantity < 0) {
        throw new IllegalArgumentException();
    }

    return Math.multiplyExact(unitPrice, quantity);
}
```

With `unitPrice ≥ 0` and no overflow:

```java
long before = basePrice(100L, 3);
long after = basePrice(100L, 4);

assertTrue(after >= before);
```

Yet in real quoting systems:

- Tiered discounts can cause **total payable** to drop as quantity rises.
- Flat shipping fees can drop to zero past a threshold.
- Line-level vs. order-level rounding can change monotonicity.
- Taxes, rebates, promo codes, or free gifts can break naive monotonicity.

State precisely **which output** is tested. Pre-promo `subtotal` may be monotonic while `finalPayable` is not.

## 16. Floating-Point Numbers and Approximate Relations

For mathematical real numbers, addition is associative:

\[
(a+b)+c=a+(b+c)
\]

Yet `double` uses finite floating-point arithmetic, where rounding can cause groupings to diverge:

```java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

double left = (a + b) + c;
double right = a + (b + c);

System.out.println(left);  // 1.0
System.out.println(right); // 0.0
```

Never write an MR demanding **bit-for-bit equality** across differently grouped `double` sums.

An approximate relation can use:

\[
|actual-expected| \le \epsilon_{\mathrm{abs}}
       + \epsilon_{\mathrm{rel}}\cdot \max(|actual|,|expected|)
\]

**Choosing epsilon must be justified by the arithmetic spec and domain**; an overly wide tolerance masks real bugs.

Handle special cases explicitly:

- `NaN`: comparisons and tolerances follow special rules.
- `Infinity` and overflow.
- Values near `0`, where relative error fails.
- Large multi-term sums sensitive to ordering and catastrophic cancellation.

When **exact currency** is required, integer minor units or `BigDecimal` with explicit scale/rounding rules fits far better than relaxing tolerances on `double`.

## 17. Randomness, Time, and Concurrency: What Relations Can You Test?

A program reading clocks, drawing random numbers, or reading mutating external data **is no longer pure in its visible parameters**.

Example:

```java
static String makeReference(String prefix) {
    return prefix + "-" + System.currentTimeMillis();
}
```

You cannot expect two calls with the same `prefix` to match. An MR `f(x) = f(x)` across runs holds only when **all state affecting the output** is controlled.

### 17.1. Turn Non-Deterministic Sources into Dependencies

A functional approach lifts external state into parameters:

```java
import java.time.Instant;

static String referenceAt(
        String prefix,
        Instant timestamp
) {
    return prefix + "-" + timestamp.toEpochMilli();
}
```

Now we can test:

```java
Instant fixed = Instant.parse("2026-12-07T00:00:00Z");

assertEquals(
        referenceAt("INV", fixed),
        referenceAt("INV", fixed)
);
```

For IDs using a random generator, you can inject a seeded `Random`/`RandomGenerator` at the test boundary, remembering that **a mutable generator** advances state across calls. To test a pure relation, pass the seed and instantiate a fresh generator per run, or compute deterministically from seed.

### 17.2. Parallel Results Can Match Even When Schedules Differ

If `source.parallelStream().map(pureFn).toList()` reads an ordered source, output preserves logical order and can be compared against the sequential pipeline.

**Do not** assert thread counts, log order, or callback timestamps, since none belong to the pipeline's value contract.

In async workflows with timeouts, repeated runs may finish before or after deadlines depending on system load. To test these, **control completion points** via `CompletableFuture`, `CountDownLatch`, or a test clock rather than assuming consistent scheduler timing.

### 17.3. Relations You Should Not Assume

- **"Parallel is always faster than sequential."** Not a correctness law; depends on data size and coordination overhead.
- **"Reordering input never changes any Stream output."** False with `findFirst`, `limit`, ordered concatenation, or encounter-order semantics.
- **"Two calls with identical inputs always give identical outputs."** False if the API validly depends on time, randomness, inventory state, or external services; control those dependencies.
- **"A timeout guarantees side effects did not happen."** False; caller-side timeout does not automatically abort background work.

## 18. Seven-Step Guide to Designing a Trustworthy Metamorphic Test

A practical seven-step process:

### Step 1 — Identify the Function and Output Type

Name the system under test. Is it:

- A pure function `List<Order> → Summary`?
- A sorter `List<Product> → List<Product>`?
- A database lookup API that can return empty?
- An optimizer that may return any of several valid solutions?

Is the output a number, list, map, candidate set, or error status? This determines whether the relation compares **equality**, **monotonicity**, **set preservation**, or **renaming equivalence**.

### Step 2 — Find Meaning-Preserving Input Transformations

Examples:

- Reorder lines if business logic ignores order.
- Split one line item into two preserving total quantity.
- Pad boundary whitespace if normalization allows it.
- Bijectively rename meaningless identifiers.
- Add rows excluded by a filter.
- Split data into chunks compatible with a merge operation.

Never choose a transformation that violates preconditions. For business data, duplicate SKUs or negative quantities can invalidate the follow-up input.

### Step 3 — State the Output Relation in Words First

Example:

> Reordering valid cart lines leaves **subtotal VND unchanged**.

Or:

> Increasing `quantity` from `q` to `q + 1` in the non-overflow range **increases subtotal by exactly `unitPriceVnd`**.

Stating the rule in plain words lets reviewers verify business accuracy. If the team disagrees on the relation, **do not encode it as a test yet**.

### Step 4 — Document Preconditions Explicitly

An MR must state:

- Is `null` allowed?
- Can elements repeat?
- Does output depend on input order?
- Are overflow, rounding, or time-dependent rules involved?
- Does the SUT perform side effects?
- Under concurrency, is the input snapshot stable?

Preconditions are not excuses after a test fails; they are **part of the contract before running**.

### Step 5 — Build the Follow-Up Input Without Mutating Source

Prefer copies or immutable value types:

```java
List<Integer> source = List.of(3, 1, 2);

List<Integer> followUp = new ArrayList<>(source);
Collections.reverse(followUp);
```

Mutating `source` directly before the second call risks corrupting comparisons via **aliasing** or retroactively altering mutable data referenced by the first output.

### Step 6 — Run the SUT at Least Twice and Verify the Relation

```java
long first = CartTotals.subtotal(source);
long second = CartTotals.subtotal(followUp);

assertEquals(first, second);
```

This is a sketch: in the real example `source`/`followUp` must be `List<CartTotals.Line>`. If the relation is not equality, express the exact formula in code.

### Step 7 — Save Counterexamples and Diagnose

On failure, record:

- Seed or test case ID.
- Source input and follow-up input.
- Both outputs.
- Expected relation and exact violation.
- System/data-format version if relevant.

Then shrink the counterexample, check preconditions, and classify whether the defect lies in **the implementation**, **the specification**, or **the metamorphic relation**.

## 19. Choosing Strong Relations: Avoiding Vacuous Green Tests

A weak MR easily passes broken code. Example:

```java
static int alwaysZero(List<Integer> input) {
    return 0;
}
```

The relations:

```text
f(reverse(x)) = f(x)
f(x ++ x) = 2*f(x)
f(x ++ [0]) = f(x)
```

all pass on `alwaysZero`. To catch this bug, add:

- **Golden cases:** known values like `sum([2,3]) = 5`.
- **Output invariants:** with positive and non-negative inputs, totals must relate properly to elements.
- **Non-trivial shift relations:** `sum(x ++ [k]) = sum(x) + k` for `k > 0` without overflow.
- **Independent implementation:** compare against a simple, slow, trusted implementation on small inputs.
- **Mutation testing:** inject faults like `+` → `-` to see whether the MR suite catches them.

### 19.1. How Does a Differential-Output MR Help?

You can check:

```text
f(append(x, k)) = f(x) + k
```

for known `k`, testing **the delta** without knowing `f(x)`. This relation catches `alwaysZero` whenever `k != 0`.

Still, you must justify that **appending `k` contributes exactly `k`**. If the new item triggers shipping fees, tiered discounts, or capacity caps, that relation fails.

### 19.2. Mutation Testing Evaluates MR Strength

Suppose the implementation is mutated by:

- Replacing `Math.addExact` with subtraction.
- Dropping the last element.
- Doubling quantities.
- Adding a flat per-line fee.

Different relations catch different mutations. If a faulty mutant survives all tests, improve **relation diversity**, not merely input volume.

## 20. MR Selection Guide by Functional Programming Problem Type

| Problem / Function Type | Candidate MRs | Pitfalls |
| --- | --- | --- |
| Normalization `String → String` | Idempotence; adding equivalent formatting variants | Unicode, locale, `null`, lossy rules |
| Sorting `List<T> → List<T>` | Input permutation; idempotence; frequency preservation | Comparator ties, stability, `null` |
| Filtering | Adding items guaranteed to fail predicate | Stateful predicates, `limit`/`findFirst`, order |
| Sum / Count | Split-merge; doubling; adding 0 elements | Overflow, floating point, group fees |
| `map` composition | Distributing over concatenation | Null returns, exceptions, side effects |
| `Optional.flatMap` | Identity/associativity on valid domain | Null-returning mappers or stateful callbacks |
| `groupingBy` reports | Permuting source preserves counts/sums | Map key/list order unguaranteed |
| Pure parallel pipelines | Value equivalence with sequential | Encounter order, stateful callbacks, float reduce |
| Graph / shortest path | Bijective vertex renaming → renamed result | ID tie-breaking, edge direction, weights |
| Optimizer | Adding constraints → feasible set no larger | Not every objective metric shifts monotonically |
| I/O APIs | State contracts, idempotency, retries | External mutations; timeouts are not outcomes |
| Async systems | Outcome invariant across valid execution schedules | Races, cancellation, resources, nondeterminism |

For graphs, optimization, and async APIs, rows in this table are **analytical prompts**, not copy-paste tests. Write MRs only after specifications and preconditions are clear.

## 21. Common Misconceptions

**"Metamorphic testing means running the same function twice with the same input."** No. You need a **meaningful transformation or relation** across runs, not blind repetition.

**"Since no expected value is needed, tests can't be wrong."** No. An MR itself is a relational oracle; it can be stated wrongly or too weakly.

**"One passing MR means the implementation is completely right."** No. Constant functions can pass several simple MRs.

**"Just generate tons of random inputs."** No. Strong relations, valid domains, and reproducibility on failure matter just as much.

**"Permuting input never changes output."** False whenever business rules depend on order like `findFirst`, `limit`, tie stability, or input sequence numbering.

**"Splitting a list and merging always matches processing the full list."** False for medians, top-K without enough candidates, non-associative operations, or global calculations.

**"Every Stream operation is pure."** No. Mappers and predicates can mutate shared state, perform I/O, or read clocks.

**"Using `parallelStream` must log in the same order."** No. When encounter order matters, compare **result values**, not callback log order.

**"Floating-point numbers satisfy exact associativity like mathematical reals."** No. Account for rounding and justified tolerances.

**"Not throwing exceptions proves the result is right."** No. That is a very weak property; wrong numbers can be returned without crashing.

**"Property-based testing and metamorphic testing are identical."** Not quite. PBT is a framework/style for expressing, generating, and checking properties; MT is a class of multi-run relational properties, and the two complement each other.

**"Functor laws apply to every Java callback."** No. Null returns, exceptions, and side effects break law preconditions.

**"A failure guarantees the SUT is buggy."** No. Verify **preconditions and the MR definition** before blaming the SUT.

## 22. Practice Exercises

### Exercise 1 — Identify Source, Transformation, and Relation

Given `sortAscending(List<Integer>)`, write out all three components:

1. Source input.
2. Transformation creating follow-up input.
3. Output relation that must hold.

Then give a broken implementation that still passes that relation, and propose another invariant to catch it.

**Hint:** Reverse the input and assert equal sorted outputs. An always-empty function passes, so check element counts/frequencies too.

### Exercise 2 — Cart Subtotal Relations

Write MRs for `CartTotals.subtotal` when:

- Reordering lines.
- Splitting a line with `q ≥ 2` into two lines summing to `q`.
- Adding a zero-priced line.
- Duplicating the entire cart.

State **non-overflow domain bounds** and explain why duplication need not hold for a `totalAfterShipping` function with a flat per-cart shipping fee.

### Exercise 3 — Testing Normalization

For `normalize(text)` specified as `strip` followed by ASCII lowercase, write two MRs:

1. `normalize(normalize(text)) == normalize(text)`.
2. `normalize(" " + text + " ") == normalize(text)`.

Which relation does an implementation that only lowercases without stripping still satisfy? Which relation catches the missing `strip`?

### Exercise 4 — Multiset Preservation When Sorting

Write `frequencies` returning `Map<Integer, Long>` for input and output lists. Why is frequency comparison better than `Set` comparison when duplicates exist? Give a bug that `Set` comparison misses.

### Exercise 5 — Counterexample with `Optional`

Evaluate:

```java
Function<String, String> f = x -> null;
Function<String, String> g =
        x -> x == null ? "RECOVERED" : x;

Optional<String> m = Optional.of("A");
```

Compare `m.map(f).map(g)` with `m.map(f.andThen(g))`. Explain why Functor composition cannot be applied unconditionally as an MR to arbitrary Java `Function`s.

### Exercise 6 — Non-Bit-Associative `double` Sums

Use `double a = 1e16`, `b = -1e16`, `c = 1` to compute both addition groupings. Why can strict `assertEquals(left, right)` fail for financial or scientific computations? Propose a tolerance criterion **grounded in domain requirements**, not an arbitrary constant.

### Exercise 7 — Source Permutations and `groupingBy`

A pipeline builds `Map<String, Long>` via `groupingBy(Category::code, counting())`. If the source list is permuted, what must stay unchanged? Should you compare raw `Map.toString()` without `TreeMap`? Distinguish map value equality from key iteration order.

### Exercise 8 — Comparing Parallel vs. Sequential

Given a `List<Integer>` and pure `Predicate`, write two identical pipelines—one with `stream()`, one with `parallelStream()`, ending in `toList()`. Why can both outputs be compared with `assertEquals`? If you switch the terminal operation to `forEach` appending into an external `ArrayList`, which assumption breaks?

### Exercise 9 — Fix a Broken MR

A team proposes: "Increasing an item's quantity in the cart by 1 always increases **post-promo total payable** by exactly its unit price." Give a free-shipping or discount policy counterexample. Then rewrite the MR for **pre-discount subtotal** in the non-overflow domain.

### Exercise 10 — Mini-Project: Multi-Page Reporting Tool

A service takes transactions, filters `PAID` status, and sums totals by category. Design:

1. An MR where reordering transactions leaves category totals unchanged.
2. An MR where adding `PENDING` transactions leaves the `PAID` report unchanged.
3. An MR splitting input into two pages and merging per-key totals to match a single-pass report.
4. Tests for empty input, single item, duplicate transaction IDs, and malformed data.
5. Seed persistence and counterexample shrinking.

For duplicate transaction IDs, state **the business rule**: sum every record or deduplicate by ID? The two policies yield different MRs.

### Self-Check Question

**Without knowing exact answers for individual runs, can metamorphic testing prove a function is right for all inputs?**

**No.** It provides valuable relational oracles to expose bugs and check contract consistency. For high confidence, combine precondition-sound MRs with golden examples, output invariants, boundary tests, error tests, and—when appropriate—an independent reference implementation.

## 23. Summary

**Metamorphic testing verifies relations across executions when exact single-run outputs are hard to determine.** A good test states **source input**, **input transformation**, **output relation**, and **applicable domain**. You do not have to know `f(x)` upfront, yet you must know which relation the specification requires.

In functional programming, properties like **idempotence**, **permutation invariance**, **associativity**, **distributivity over concatenation**, **identities**, and **composition of pure functions** offer rich MRs. They also reveal why **mutable state, side effects, `null`, overflow, floating point, and parallel schedules** demand care: breaking premises invalidates mathematical laws under real Java semantics.

Combine **strong relations**, **small golden examples**, **seeded generated data**, **shrunk counterexamples**, and **error-boundary tests**. Testing then stops asking only "did this run match a hardcoded number?" and starts asking a sharper question: **"when inputs change in business-permitted ways, does the system still preserve every required relation?"**
