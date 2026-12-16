# Generating Valid Data and Shrinking Failing Cases

In traditional testing, we pick a few examples: a cart with two items, an empty list, quantity equal to 1. Those examples are useful, yet they cannot automatically cover every combination. For **pure functions**, identical inputs always produce identical results, so we can generate many inputs, verify a **property** across all samples, and search for **a smaller case that still triggers the failure**.

Two core capabilities of *property-based testing* are **generation** and **shrinking**. Generating random data while ignoring business invariants usually yields lots of discarded inputs. Shrinking by blindly collapsing every number to 0 can make the data invalid, turning the reported failure into something other than the bug you are looking for. Both generator and shrinker must understand **the true input domain**.

This lesson belongs to the **Testing** chapter of the **FUNCTIONAL_PROGRAMMING** module, connecting to pure functions, immutability, higher-order functions, and algebraic laws. We use Java 17 or newer, including standalone examples using only the JDK and examples using an external property-based testing library. The focus is designing meaningful tests, rather than treating any finite sample count as proof of correctness for all cases.

**Goal:** After this lesson, you will be able to identify valid data domains, write structured generators, choose sufficiently strong properties, shrink while preserving invariants, reproduce bugs via seeds and shrunk counterexamples, and distinguish pure testing from I/O and concurrency testing.

> **Keep in mind from the start:** A useful counterexample must **still belong to the domain over which the property is defined** and **still make that same property fail**. "Smaller" does not automatically mean "better" if the data shrinks into a nonsensical case.

## 1. Example-Based Testing vs. Property-Based Testing

A fixed example test:

~~~java
import java.util.List;

static int sum(List<Integer> xs) {
    int total = 0;
    for (int x : xs) {
        total += x;
    }
    return total;
}

assert sum(List.of(2, 3, 5)) == 10;
~~~

It tests `[2,3,5]` without stating a rule over the whole domain. Property-based testing aims at statements like:

\[
\forall xs,\quad
\operatorname{sum}(xs\mathbin{+\!\!+}[0])=\operatorname{sum}(xs).
\]

The notation \(+\!\!+\) represents **list concatenation**. For integers in the non-overflowing domain, appending `0` must keep the sum unchanged.

A property-based test suite can:

1. Generate hundreds or thousands of valid `xs` values.
2. Apply the same property to each sample.
3. Stop or report when a failing sample is found.
4. Attempt to shrink that sample by dropping elements, reducing magnitudes, or simplifying structure.
5. Record the seed, failing data, and shrunk sample for reproduction.

Property-based testing **complements**, rather than replaces, example-based unit tests. Known regression cases, integration-boundary bugs, and very specific contracts should still have fixed tests.

## 2. Three Components of a Property Run

~~~text
Generator<ValidInput>
        |
        v
    Valid samples
        |
        v
   Property(input)
      /     \
    pass    fail
     |        |
  continue  Failing input
              |
              v
       Shrink candidates
              |
          re-test
              |
              v
   Shrunk counterexample
~~~

| Component | Responsibility |
| --- | --- |
| **Generator** | Describes the input domain and how samples are produced |
| **Property** | Describes what must hold for all values in the domain |
| **Shrinker** | Proposes simpler inputs and retains candidates that still fail |

In many frameworks, generation and shrinking are bundled inside an `Arbitrary<T>` type. Yet **generating validly** and **shrinking validly** are two distinct properties. A generator creating valid data can still be paired with a shrinker that breaks cross-field constraints.

Do not judge test quality solely by trial count. An overly weak property or a generator skewed toward a single case can still pass while bugs remain.

## 3. Valid Domain Depends on the Function Contract

Suppose a cart line must have a non-empty SKU, positive quantity, and non-negative unit price:

~~~java
import java.util.Objects;

record CartLine(String sku, int quantity, long unitCents) {
    CartLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("Empty SKU");
        }
        if (quantity < 1) {
            throw new IllegalArgumentException("Non-positive quantity");
        }
        if (unitCents < 0) {
            throw new IllegalArgumentException("Negative unit price");
        }
    }
}
~~~

Under this contract:

- `new CartLine("A-1", 2, 10_000L)` is valid.
- `new CartLine("", 2, 10_000L)` is invalid.
- `new CartLine("A-1", 0, 10_000L)` is invalid.
- `new CartLine("A-1", 2, -1L)` is invalid.

If a property tests **the pricing formula for valid `CartLine`s**, the generator must construct objects that pass the constructor. If a property tests **validation rejecting non-positive quantities**, the generator must instead produce inputs with `quantity <= 0`.

~~~text
Property A:
  For all valid CartLine: total(line) has the right result.

Property B:
  For all quantity <= 0: constructor rejects creating CartLine.
~~~

The two properties have **two different generation domains**. Do not let a constructor failure from invalid input become a false counterexample for Property A.

### Smart Constructors Help Establish Domains

A `record` with a compact constructor can enforce certain invariants at creation time. More complex domains can also use factories returning `Result<T,E>` instead of throwing exceptions. Once a generator successfully builds a domain type like `PositiveQuantity`, subsequent computations may rely on the invariants that type actually checked.

Even so, a `record` only gives shallow immutability with `final` references. If a record contains a `List<MutableItem>`, elements can still be modified through another reference; use defensive snapshots whenever that affects property determinism.

## 4. Properties Must Be Strong and Independent of the Implementation

A pure function computing a line total:

~~~java
static long lineTotal(CartLine line) {
    return Math.multiplyExact(
            line.unitCents(), (long) line.quantity()
    );
}
~~~

We can check:

\[
\operatorname{lineTotal}(line)\ge 0
\]

on the valid non-overflowing domain, yet **this property is very weak**: a broken function always returning `0` also satisfies it.

An implementation-independent oracle:

~~~java
static long referenceTotal(CartLine line) {
    long result = 0L;
    for (int i = 0; i < line.quantity(); i++) {
        result += line.unitCents();
    }
    return result;
}
~~~

If the generator restricts `quantity <= 50` and `unitCents <= 1_000_000L`, both computations remain safely inside `long`:

~~~java
CartLine line = new CartLine("A-1", 3, 12_000L);
assert lineTotal(line) == referenceTotal(line);
~~~

Other properties:

\[
\operatorname{lineTotal}(p,q_1+q_2)
=\operatorname{lineTotal}(p,q_1)+\operatorname{lineTotal}(p,q_2)
\]

for quantities and sums within allowed bounds.

**An oracle can share the same bug as the implementation** if you merely copy the same formula. Combine multiple independent checks: algebraic properties, outputs from a distinct reference algorithm, fixed boundary values, and domain invariants.

## 5. Generating Valid Data Is Not Enough: Cover Boundaries Too

A generator always emitting `new CartLine("SKU", 1, 0L)` is valid yet barely tests multiplication at all.

| Component | Typical Samples | Boundaries to Test |
| --- | --- | --- |
| Quantity | 2–20 | 1, maximum allowed |
| Unit cents | Common positive values | 0, high value in domain |
| SKU | Short strings | Single char, max valid length |
| Line count | 2–10 | Empty if allowed, one line, many lines |
| Time interval | Two timestamps days apart | Equal endpoints, right at limits |
| Command sequence | Several normal steps | Empty, one step, repeated actions |

You can deliberately allocate some samples to **typical values**, some to **near-boundary values**, and some to **rare yet valid structures**. There is no single optimal ratio for every domain.

If you only generate tiny prices, you will not uncover overflow bugs. Conversely, if pricing requirements do not define overflow handling and the generator emits `Long.MAX_VALUE`, reported failures may stem from **out-of-contract inputs**, not a bug in the unit under test.

To test overflow, write a dedicated property with an explicit domain and expectation: for instance, the computation must throw `ArithmeticException` or return `Err(AMOUNT_OVERFLOW)` instead of wrapping silently.

## 6. Structured Generation with jqwik

A Java library for property-based testing is **jqwik**. The following examples use common APIs from the jqwik 1.x line; running them requires proper library and JUnit Platform configuration in your project. They are not built-in JDK APIs.

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

class CartLineProperties {

    record Line(int quantity, long unitCents) {
        Line {
            if (quantity < 1 || unitCents < 0) {
                throw new IllegalArgumentException("Line out of domain");
            }
        }
    }

    static long actualTotal(Line line) {
        return Math.multiplyExact(
                (long) line.quantity(), line.unitCents()
        );
    }

    @Provide
    Arbitrary<Line> validLines() {
        Arbitrary<Integer> quantities =
                Arbitraries.integers().between(1, 50);

        Arbitrary<Long> prices =
                Arbitraries.longs().between(0L, 1_000_000L);

        return Combinators.combine(quantities, prices)
                .as(Line::new);
    }

    @Property(tries = 200)
    void totalMatchesReference(@ForAll("validLines") Line line) {
        long expected = 0L;
        for (int i = 0; i < line.quantity(); i++) {
            expected += line.unitCents();
        }

        if (expected != actualTotal(line)) {
            throw new AssertionError("Total mismatch");
        }
    }
}
~~~

`@Provide` declares a generator, `@ForAll("validLines")` draws inputs from it, and `@Property` executes many trials.

**Key takeaway:** `Combinators.combine` builds `Line` from two already domain-constrained components. It does not randomly generate an invalid `Line` only to discard it afterward. This lets generators and many shrinking strategies operate on valid components from the beginning.

A library can shrink integers, lists, strings, and values composing an `Arbitrary`; exact ordering and shrinking capability depend on the framework, version, and generator composition. Never assume it always finds the absolute smallest counterexample.

## 7. Generating Data with Cross-Field Constraints

A logical time interval requires:

\[
0\le \mathrm{start}\le\mathrm{end}.
\]

~~~java
record Window(long start, long end) {
    Window {
        if (start < 0 || end < start) {
            throw new IllegalArgumentException("Invalid window");
        }
    }
}
~~~

If `start` and `end` are generated independently, many samples fall outside the domain. Instead generate **`start`** and a **non-negative `duration`**, then compute `end`:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;

static Arbitrary<Window> validWindows() {
    Arbitrary<Long> starts =
            Arbitraries.longs().between(0L, 10_000L);

    Arbitrary<Long> durations =
            Arbitraries.longs().between(0L, 1_000L);

    return Combinators.combine(starts, durations)
            .as((start, duration) ->
                    new Window(start, start + duration));
}
~~~

The bounds here prevent `long` addition overflow while guaranteeing `start <= end`.

In other domains, you can generate `start` first and then generate `end` depending on `start` via `flatMap` on `Arbitrary`. Generating from two independent parameters often makes shrinking easier to reason about, since shrinking either parameter still constructs a valid `Window`.

**A proper generator must respect cross-field relationships**, not just individual field bounds.

## 8. Generating Lists with Uniqueness Invariants

A cart forbids two lines with the same SKU. Simply calling `uniqueElements()` on a list of `CartLine` does not suffice: two records with the same SKU but different quantities are **not equal** under record `equals`.

Generate distinct IDs first and map them into SKUs:

~~~java
import java.util.List;

@Provide
Arbitrary<List<CartLine>> simpleCarts() {
    return Arbitraries.integers()
            .between(1, 30)
            .list()
            .uniqueElements()
            .ofMinSize(0)
            .ofMaxSize(8)
            .map(ids -> ids.stream()
                    .map(id -> new CartLine(
                            "SKU-" + id, 1, 100L
                    ))
                    .toList());
}
~~~

This example lives inside a test class with the appropriate jqwik imports and access to `CartLine`.

If business rules forbid empty carts, change `ofMinSize(0)` to `ofMinSize(1)`. When shrinking the list, both uniqueness and that minimum size must continue to hold.

## 9. Limitations of Generate-Then-Assume/Filter

A common pattern among newcomers to property-based testing:

~~~text
Generate random start
Generate random end
If start > end then discard sample
If valid then run property
~~~

This *discards* samples violating preconditions. When a high fraction of samples is discarded:

- Generation time is wasted.
- Very little real data enters the property.
- Rare data branches may not be tested enough.
- Shrinking has to wade through many rejected candidates.
- Frameworks may warn or fail due to excessive discards.

`assume` or filters remain helpful when preconditions are hard to express constructively or discard only few samples. Yet for clear constraints like `quantity >= 1`, `start <= end`, or unique SKUs, **generating valid inputs upfront** is usually far easier to control.

A generator for passwords requiring four character classes should proactively combine at least one character from each class rather than generating arbitrary strings and discarding nearly all of them.

## 10. Shrinking Turns Complex Failures into Readable Counterexamples

Consider a deliberately buggy function: it skips the first element of a list before summing.

~~~java
import java.util.List;

static int buggySum(List<Integer> values) {
    return values.stream()
            .skip(1) // BUG: drops the first element.
            .mapToInt(Integer::intValue)
            .sum();
}
~~~

For `[7, 0, -9, 2]`:

~~~text
True sum:  7 + 0 - 9 + 2 = 0
Buggy sum:     0 - 9 + 2 = -7
~~~

A shrinker might try:

~~~text
[7, 0, -9, 2]  -> still fails
[7, 0]         -> still fails
[7]            -> still fails
[1]            -> still fails

[]             -> passes, do not keep
[0]            -> passes, do not keep
~~~

The counterexample `[1]` is crystal clear: the sum should be `1`, yet the implementation returns `0`.

This is merely an **illustrative shrink trace**, not a guarantee that jqwik or any framework traverses that exact sequence.

Shrinkers typically try **deleting chunks**, **deleting single elements**, **simplifying values**, or **replacing complex structures with substructures**. Every candidate must **re-run the property**. A smaller candidate that **no longer fails** is not a useful counterexample.

## 11. Standalone Java 17 Example: Minimal Generator and Shrinker

To understand the mechanics, let us write a complete harness using only the JDK. It generates lists of length 0–8 containing integers in `[-10,10]`, finds the bug in `buggySum`, and shrinks by removing elements or reducing absolute values.

Place the following in `SimpleShrinkDemo.java` to run it yourself:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

public class SimpleShrinkDemo {

    static int buggySum(List<Integer> xs) {
        return xs.stream()
                .skip(1)
                .mapToInt(Integer::intValue)
                .sum();
    }

    static int referenceSum(List<Integer> xs) {
        int result = 0;
        for (int x : xs) {
            result += x;
        }
        return result;
    }

    static boolean property(List<Integer> xs) {
        return buggySum(xs) == referenceSum(xs);
    }

    static List<Integer> generate(Random random) {
        int count = random.nextInt(9);
        ArrayList<Integer> values = new ArrayList<>();

        for (int i = 0; i < count; i++) {
            values.add(random.nextInt(21) - 10);
        }

        return List.copyOf(values);
    }

    static List<List<Integer>> candidates(List<Integer> xs) {
        ArrayList<List<Integer>> all = new ArrayList<>();

        // 1. Remove one element.
        for (int i = 0; i < xs.size(); i++) {
            ArrayList<Integer> next = new ArrayList<>(xs);
            next.remove(i);
            all.add(List.copyOf(next));
        }

        // 2. Reduce absolute magnitude of each element.
        for (int i = 0; i < xs.size(); i++) {
            int value = xs.get(i);
            if (value == 0) {
                continue;
            }

            ArrayList<Integer> next = new ArrayList<>(xs);
            next.set(i, value / 2);
            all.add(List.copyOf(next));

            next = new ArrayList<>(xs);
            next.set(i, Integer.signum(value));
            all.add(List.copyOf(next));
        }

        return all;
    }

    static long complexity(List<Integer> xs) {
        long result = 0L;
        for (int value : xs) {
            result += Math.abs((long) value);
        }
        return result;
    }

    static boolean simpler(
            List<Integer> candidate,
            List<Integer> current
    ) {
        if (candidate.size() != current.size()) {
            return candidate.size() < current.size();
        }
        return complexity(candidate) < complexity(current);
    }

    static List<Integer> shrink(List<Integer> failing) {
        if (property(failing)) {
            throw new IllegalArgumentException(
                    "Initial input does not fail");
        }

        List<Integer> current = failing;

        while (true) {
            List<Integer> nextFailing = null;

            for (List<Integer> candidate : candidates(current)) {
                if (simpler(candidate, current)
                        && !property(candidate)) {
                    nextFailing = candidate;
                    break;
                }
            }

            if (nextFailing == null) {
                return current;
            }

            current = nextFailing;
        }
    }

    public static void main(String[] args) {
        long seed = 20261207L;
        Random random = new Random(seed);

        for (int trial = 0; trial < 10_000; trial++) {
            List<Integer> input = generate(random);

            if (!property(input)) {
                List<Integer> reduced = shrink(input);

                System.out.println("seed=" + seed);
                System.out.println("trial=" + trial);
                System.out.println("original=" + input);
                System.out.println("reduced=" + reduced);
                System.out.println(
                        "expected=" + referenceSum(reduced)
                                + ", actual=" + buggySum(reduced)
                );
                return;
            }
        }

        System.out.println("No bug found");
    }
}
~~~

This is an **educational harness**, not a replacement for jqwik. It has intentional limitations:

- Supports only `List<Integer>` over a small range.
- Generates candidates only by single-element deletion and numeric shrinking.
- Picks the first failing candidate (*greedy shrinking*).
- Does not measure coverage or classify cases automatically.
- Cannot automatically shrink records, trees, or stateful command sequences.
- Can stop at a **local minimum** for its candidate set; it does not prove a global minimum.

Even so, it clarifies the core principle: **the generator supplies valid inputs, the property decides pass/fail, and the shrinker accepts only simpler inputs that still fail**.

## 12. Defining "Simpler" So Shrinking Terminates

In the example, `simpler` prioritizes:

1. Lists with **fewer elements**.
2. Given equal length, a **smaller sum of absolute values**.

That is a strict decreasing order over a finite domain. Accepting only strictly simpler candidates guarantees the shrink loop cannot cycle between equally complex samples.

Yet "smaller" has no single universal definition:

- A shorter list containing larger numbers.
- A longer list whose numbers are all near 0.
- A string with fewer characters containing complex Unicode characters.
- A tree with fewer nodes yet greater depth.
- A shorter command sequence that is harder to understand.

A framework may use **type-specific priority orders** or heuristics. In reports, refer to it as a "shrunk counterexample" rather than claiming "the absolute minimal input."

## 13. Shrinkers for Valid Data Must Preserve Invariants

If `CartLine`'s quantity must be positive, shrinking `20` toward `10`, `5`, `1` is valid; shrinking to `0` causes the constructor to fail immediately instead of testing the pricing property.

~~~java
import java.util.List;
import java.util.stream.Stream;

static List<CartLine> shrinkQuantity(CartLine line) {
    int quantity = line.quantity();

    if (quantity == 1) {
        return List.of();
    }

    return Stream.of(1, Math.max(1, quantity / 2))
            .distinct()
            .filter(candidate -> candidate < quantity)
            .map(candidate -> new CartLine(
                    line.sku(), candidate, line.unitCents()
            ))
            .toList();
}
~~~

For `Window(start,end)`, shrinking both fields independently can produce `start > end`. One way to propose valid candidates:

~~~java
import java.util.List;
import java.util.stream.Stream;

static List<Window> shrinkWindow(Window window) {
    long duration = window.end() - window.start();

    return Stream.of(
            new Window(window.start(), window.start()),
            new Window(0, duration),
            new Window(0, 0)
    )
            .filter(candidate -> !candidate.equals(window))
            .distinct()
            .toList();
}
~~~

All these candidates preserve `0 <= start <= end` within the bounded numeric range. **A real shrinker must also re-run the property** and retain only candidates that still trigger the failure.

If a cart requires unique SKUs, **removing lines** preserves uniqueness, whereas modifying SKUs arbitrarily might create duplicates. If a password needs four character classes, deleting all special characters to shorten the string breaks the password contract.

## 14. Shrinking Lists, Strings, Trees, and Sum Types

For structured data, shrinking should generally **simplify structure first**, then simplify inner values. For example:

~~~text
[100, 0, 20, 0, -5, 1]
      |
      +-- drop half    -> [100, 0, 20]
      +-- drop block   -> [100, -5, 1]
      +-- drop element -> [100, 20, 0, -5, 1]
      '-- reduce num   -> [50, 0, 20, 0, -5, 1]
~~~

**Every candidate must be re-tested.** If dropping the first half makes the property pass, that candidate is no longer a counterexample. A good shrinker tries multiple chunk sizes, prioritizes simpler candidates, and then shrinks surviving elements.

| Type | Commonly Useful Shrink Moves | Must Preserve |
| --- | --- | --- |
| Positive number | Move toward 1 | Never 0 or negative |
| Non-negative number | Move toward 0 | Never negative |
| Non-empty string | Delete slices, simplify characters | Length bounds and allowed alphabet |
| Valid email string | Shorten local part and domain | Still matches target format |
| List | Delete slices, drop items, shrink items | Size bounds, order, uniqueness if required |
| Map | Drop entries, shrink values | Key uniqueness, key–value constraints |
| Tree | Replace with subtree, reduce depth | Structural validity |
| Sealed ADT | Shrink variant payload | Variant tag and domain contract |
| Command sequence | Delete slices, shrink arguments | State-transition preconditions |

If a property tests element order, **do not sort the list to shrink it**: doing so can alter the meaning. If a property tests a set, order may not matter, yet data equality invariants must still hold.

### Unicode Can Make String Shrinking Trickier Than Expected

In Java, `String.length()` counts **UTF-16 code units**, not visible *grapheme clusters*. Slicing a string at an arbitrary index can split a surrogate pair in half. Properties testing Unicode normalization need generators/shrinkers that respect character units and specified normalization; never assume every Java `String` substring is a valid text string in the domain.

### Sum Types with `sealed interface`

~~~java
sealed interface PaymentMethod
        permits CardPayment, BankTransfer {}

record CardPayment(String token)
        implements PaymentMethod {}

record BankTransfer(String account)
        implements PaymentMethod {}
~~~

If a bug occurs only with `CardPayment`, shrinking `token` to a shorter **still-valid** string is useful. Switching to `BankTransfer` might no longer exercise the same business case. The variant type is **part of the input data**, not merely decorative labeling.

## 15. Shrinking Stateful Operation Sequences

A pure reducer might accept a sequence of commands:

~~~text
InitialCart
  -> Add("A", 2)
  -> Add("B", 1)
  -> ChangeQuantity("A", 3)
  -> Remove("B")
  -> Checkout
~~~

We can generate and test properties:

- Total quantity is non-negative.
- Each SKU has at most one line.
- Rejected commands leave the snapshot unchanged.
- Replaying the same command sequence on the same initial state yields equivalent results.
- Updates never mutate previous snapshots.

Yet a shrink move **deleting `Add("A",2)`** can violate `ChangeQuantity("A",3)`'s precondition if changes are allowed only on existing items. You cannot keep calling the shrunk sequence a "valid sequence" without re-validating.

Two strategies exist:

**Generate only valid sequences.** The generator tracks the evolving state and selects only commands satisfying preconditions. The shrinker deletes or shortens slices and then **replays to validate**, keeping only in-domain candidates.

**Intentionally generate invalid commands.** The property requires the reducer to return the right `Result` or `Rejected` state without corrupting state. Here a sequence containing invalid commands **may be the exact counterexample to keep**, because the test is verifying error handling.

Do not mix the two strategies. Tests verifying state transitions on **valid sequences** and tests verifying **resilience to invalid commands** have different input domains.

### Shrinking Must Preserve Causal Dependencies

Beyond validity rules, later commands may depend on previously generated IDs, permissions, balances, or snapshot versions. A shrinker can:

1. Delete a slice.
2. Replay from the initial state.
3. If a step loses its precondition, **discard the candidate** or regenerate subsequent steps using a state-aware generator.
4. Retain only candidates that still cause the property to fail.

This mechanism is harder than shrinking numeric lists, yet the resulting counterexamples are invaluable: a 200-command scenario can shrink down to just a few commands exposing the real bug.

## 16. Algebraic Laws Are Strong Property Sources for Pure Functions

Functional programming provides many laws well suited to property-based testing.

### 16.1. Identity Law of `map`

For a list `xs`:

\[
\operatorname{map}(\mathrm{id}, xs)=xs.
\]

~~~java
import java.util.List;

List<Integer> mapped = values.stream()
        .map(x -> x)
        .toList();

assert mapped.equals(values);
~~~

Here `values` comes from a valid list generator. If the source is mutated concurrently during the test, the comparison no longer compares against the same effective input.

### 16.2. Composition Law

For two pure functions `f`, `g`:

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=
\operatorname{map}(g\circ f,xs).
\]

~~~java
import java.util.function.Function;

Function<Integer, Integer> f = n -> n + 1;
Function<Integer, Integer> g = n -> n * 2;

var left = values.stream()
        .map(f)
        .map(g)
        .toList();

var right = values.stream()
        .map(f.andThen(g))
        .toList();

assert left.equals(right);
~~~

Because both pipelines open **fresh Streams from the same `List`**, the comparison obeys the single-use rule. If functions perform I/O or read clocks, results can depend on call order or frequency rather than values.

### 16.3. Laws with `Optional`

~~~java
import java.util.Optional;
import java.util.function.Function;

Optional<Integer> x = Optional.of(3);
Function<Integer, Integer> f = n -> n + 1;
Function<Integer, Integer> g = n -> n * 2;

assert x.map(Function.identity()).equals(x);

assert x.map(f)
        .map(g)
        .equals(x.map(f.andThen(g)));
~~~

An `Optional<Integer>` generator should produce **both empty and present `Optional`s**. Always generating `Optional.of(1)` skips the empty path.

### 16.4. Fold Laws

With a combining operation having an **identity** and **associativity**, different groupings yield the same result. For `long` addition in the non-overflowing domain:

\[
(a+b)+c=a+(b+c).
\]

By contrast, subtraction and division are not associative operations with two-sided identities suitable for parallel `reduce`. With `double`, addition **is not always bit-exact associative due to rounding**. Properties must reflect Java's actual arithmetic model, never blindly transferring idealized math laws to every numeric type.

Functor/Monad laws can also become properties once `map`, `flatMap`, and result equality are explicitly defined. Never see a `sealed Result<T>` type and assume its implementation obeys laws without testing.

## 17. Metamorphic Testing: Checking Relations Without a Simple Oracle

Sometimes computing exact answers is hard or expensive, yet we know **a relation that must hold between two runs**. That is *metamorphic testing*.

Example of a list-normalizing function:

~~~java
import java.util.List;

static List<Integer> distinctSorted(List<Integer> values) {
    return values.stream()
            .distinct()
            .sorted()
            .toList();
}
~~~

Properties:

**Idempotence:**

\[
f(f(xs))=f(xs).
\]

**Duplicating the input does not change the result set:**

\[
f(xs\mathbin{+\!\!+}xs)=f(xs).
\]

**The output is sorted ascending with no duplicate values.**

Checking only idempotence is too weak: a buggy function **always returning an empty list** still passes. Hence combine multiple independent properties, expected examples, and checks that outputs reflect input elements.

Metamorphic testing is especially helpful during optimization: compare a computation before/after refactoring, sequential vs. parallel pipelines, or a filter under two **semantically equivalent** input transformations.

## 18. Testing Out-of-Domain Data Is Its Own Problem

Both generators for valid data and generators for **intentionally invalid** data matter.

Suppose you want to verify every non-positive quantity is rejected:

~~~java
static boolean rejectsNonPositiveQuantity(int quantity) {
    if (quantity > 0) {
        throw new IllegalArgumentException(
                "Only test non-positive quantities"
        );
    }

    try {
        new CartLine("SKU", quantity, 100L);
        return false;
    } catch (IllegalArgumentException expected) {
        return true;
    }
}
~~~

This property should be driven by a generator emitting **`quantity <= 0`**, including `0`, `-1`, and negative numbers far from the boundary. It verifies the constructor contract, **not** pricing calculations on a valid `CartLine`.

Invalid input classes should be categorized explicitly:

- Missing required fields.
- `null` in disallowed fields.
- Malformed strings.
- Out-of-range numbers.
- Broken cross-field constraints.
- Structurally valid data rejected by business policy.
- Time- or permission-dependent states no longer valid.

When shrinking invalid data, also preserve **the failure condition being tested**. If a property targets a "bad escape character" error, shrinking the entire string to empty might hit a different validation branch and produce a less informative counterexample.

## 19. Seed, Replay, and Regression Tests

When a framework finds a bug, a helpful failure report may look like:

~~~text
Property : sumMatchesReference
Seed     : 20261207
Trial    : 184
Original : [7, 0, -9, 2]
Shrunk   : [1]
Expected : 1
Actual   : 0
~~~

This is an **illustrative log**, not measured output from a tool run in this lesson.

Record:

1. Property name and where it is defined.
2. Seed or replay token supported by the framework.
3. Initial failing input and its shrunk version.
4. Generator bounds and distribution.
5. Relevant JDK, framework versions, and configuration when needed.
6. Fake clocks, config, locale, or time zone if they affect results.
7. Assertions, expected/actual values, and meaningful stack traces.

**Seeds do not guarantee identical replay across every library version.** If generators, shrinking strategies, or schedules change, the same seed can produce a different sample stream. After fixing a bug, **add a fixed regression test using the shrunk input itself**:

~~~java
// Regression: bug dropping first element occurred previously.
assert fixedSum(List.of(1)) == 1;
~~~

In the snippet above, `fixedSum` represents the corrected function defined in the codebase. Fixed regression tests remain valuable even when generators later evolve.

## 20. Distinguishing Property Failures from Environment or Out-of-Domain Errors

A naive shrinker treats any exception as a "property failure." That is dangerous.

~~~text
PASS             : Property holds on valid input.
PROPERTY_FAILURE : Valid input, assertion failed.
INVALID_INPUT    : Input violated precondition.
INFRA_FAILURE    : Test runner, I/O, timeout, or environment error.
~~~

Suppose a property verifies "non-negative total" on valid `CartLine`s. If quantity shrinks from `1` to `0` and the constructor throws `IllegalArgumentException`, that is **not the same counterexample**. Never keep that candidate and report "the smallest bug is `quantity=0`."

Preserve:

- The data domain over which the property is defined.
- The same failure category or meaningful error condition.
- Reproducibility of the error on the same input.
- Stable or controlled environmental conditions.

Sometimes a property intentionally verifies that the constructor **must** throw when `quantity=0`. In that case, the exception is **expected behavior**, not a test-harness error. Context determines classification.

### What If the Bug Vanishes on Re-Run?

Check for:

- Real system clocks or unseeded randomness outside the generator.
- Static mutable state and shared caches.
- Parallel test runs interfering with one another.
- Unspecified `Map`/`Set` iteration orders.
- Network timeouts or database connections.
- Floating-point aggregation ordering.
- Dependencies on thread counts or scheduling.

Shrinking a flaky failure can make the framework test the same candidate and see it pass one moment and fail the next. **Purity and deterministic inputs** dramatically reduce this problem.

## 21. Do Not Use Pure Properties to Replace Side-Effect Testing

Pure functions can easily run thousands of times in a loop. Yet if a property sends real emails or calls a live payment gateway, each run causes **a new external side effect**:

~~~java
// Anti-example, do not run against real services:
//
// @Property
// void paymentProperty(@ForAll Payment request) {
//     paymentGateway.charge(request);
// }
~~~

Risks include duplicate charges, financial loss, rate limits, shared-state pollution, and inability to reset state for accurate shrinking.

A better strategy:

~~~text
Generator<ValidRequest>
           |
           v
Pure decide(snapshot, request)
           |
           v
Properties on Decision / Plan / invariants
           |
           v
Unit test orchestrator with fake ports
           |
           v
Controlled integration tests for real I/O
~~~

Property-based testing of the pure core **does not prove** transactions prevent lost updates, retries work properly, or emails are sent only once. Concurrency needs dedicated tests: multiple tasks, interleaved schedules, conflicts, isolation, and durable state.

Advanced techniques can generate **concurrent operation schedules** and check linearizability or final invariants. Shrinking such schedules must preserve causal dependencies and preconditions, which is harder than shrinking lists of numbers.

## 22. Coverage Matters More Than Raw `tries` Count

Suppose a generator runs 10,000 times, yet 99.9% of generated inputs are single-line carts. It can still miss bugs involving multiple SKUs or interactions between discounts and shipping fees.

Track at least:

- Samples actually tested, not just samples generated.
- Discard rate (*discard*).
- Distribution of list lengths or tree depths.
- Frequency of boundary values.
- Frequency of triggered business branches.
- Counts of `Optional.empty` vs. present samples.
- Execution time of property runs and shrinking.

Example buckets to observe:

~~~text
size = 0
size = 1
size = 2..5
size = 6..20
size > 20

quantity = 1
quantity = 2..10
quantity = 11..maximum
~~~

Many libraries support classification and statistics on generated inputs. Inspect those reports rather than just seeing "Property passed."

**A finite number of trials is not a formal proof** over an infinite domain. It is an automated counterexample search complementing example tests, static analysis, and algebraic proofs where needed.

## 23. Shrinking and Bugs That Cannot Shrink to Tiny Data

Not every bug has a tiny counterexample by size.

| Bug Type | Why Shrinking Can Be Hard |
| --- | --- |
| Overflow | Values that are too small no longer overflow |
| Performance bug | Triggers only with millions of items |
| Race condition | Deleting an operation destroys the contention schedule |
| Unicode normalization | Deleting one character breaks the triggering sequence |
| Protocol parser | Shortening the payload causes earlier rejection |
| Domain command sequence | Dropping setup breaks preconditions of later commands |
| Cache/buffer threshold | Triggers only above a specific size boundary |

The solution is not always forcing toward `[]` or `0`; sometimes you must **preserve a special region** like `quantity > 10_000`, an overflow threshold, or two concurrent operations. A shrinker can aim for **the smallest boundary that still fails** rather than the absolute minimum value.

For instance, if a bug appears whenever `n >= 1024`, the counterexample `1024` is more helpful than `1`, even though it is not the smallest integer.

## 24. Trade-Offs in Property Design

| Decision | Benefit | Trade-Off |
| --- | --- | --- |
| Generate validly via constructor | Few discards, clear domain | More complex generators for multi-level constraints |
| Increase `tries` | Higher chance of hitting rare inputs | More CPU/time, cannot compensate for weak properties |
| Bias toward boundaries | Easier to catch overflow, off-by-one | May reduce proportion of typical mid-range samples |
| Aggressive shrinking | Readable counterexamples | More property re-executions |
| Invariant-preserving shrinking | Failures stay business-meaningful | Requires custom logic for complex structures |
| Save seed | Convenient replay in matching setup | Not strictly stable across framework upgrades |
| Save shrunk input | Durable, clear regression test | Needs updating if domain contract changes |
| Use independent oracle | Low risk of sharing same bug | Must maintain reference calculation |
| Test algebraic laws | Broad coverage without concrete answers | Out-of-domain laws create false failures |
| Isolate I/O from core | Fast, side-effect-free tests | Still requires integration/concurrency tests |

A good property usually needs generators, oracles, and shrinking that are **just good enough** for the domain, without building a complex internal DSL or framework.

## 25. Adoption Workflow in a Java Project

1. **Document the function contract:** valid values, preconditions, cross-field constraints, and error cases.
2. **Pick strong properties:** algebraic laws, invariants, or independent oracles.
3. **Build generators from primitives,** bounding data to prevent unintended overflow or timeouts.
4. **Compose generators structurally** matching records, lists, maps, ADTs, or command sequences.
5. **Intentionally include boundaries** in distributions instead of generating only average values.
6. **Ensure shrinking preserves contracts,** especially for positive numbers, unique SKUs, time intervals, and stateful sequences.
7. **Classify failures:** wrong property, out-of-domain input, expected exception, or infrastructure failure.
8. **Save seed, post-shrink counterexample, and environment details** sufficient for replay.
9. **Add fixed regression tests** for real bugs uncovered.
10. **Monitor coverage and discards,** tuning generators if skewed.
11. **Keep business logic pure inside the generation loop,** testing I/O at controlled boundaries.
12. **Measure test cost** in CI: fast smoke suite, deeper PBT suite, and separate load/integration suites when needed.

This workflow expands tested scenarios without sacrificing explainability when a test fails.

## 26. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| "PBT is just random number generation." | It requires domain-aware generators, clear properties, and shrinking. |
| "Valid generators just need high trial counts." | They must respect invariants and cover diverse distributions. |
| "Using `assume` to discard most samples is fine." | Wasteful and harms shrinking and coverage. |
| "Shrinking always drives numbers to 0." | That can break domains; positive numbers should shrink toward 1. |
| "Shrinkers always find the global smallest counterexample." | They use heuristics and can stop at local minima. |
| "A constructor exception is the same failure as wrong math." | Shrinking may have broken a precondition rather than triggering the original property. |
| "10,000 trials prove the code is bug-free." | No, they only test a finite generated sample. |
| "A seed replays identically across all versions." | Also save concrete shrunk inputs and generator/framework configuration. |
| "A non-negative total property suffices to test totals." | A function always returning 0 passes; write stronger properties. |
| "Unique records automatically ensure unique SKUs." | Record equality compares all fields, unlike SKU-only uniqueness. |
| "Empty `Optional` means an error." | It can represent valid absence; represent errors explicitly. |
| "Shrinking two timestamps independently stays valid." | It can break `start <= end`. |
| "Pure properties catch database race conditions." | No; concurrency and transactions need dedicated tests. |
| "Shrinkers fix bugs." | They only simplify failing inputs; developers must still fix the implementation. |
| "You can charge real money or send emails 1,000 times in a property." | Isolate side effects from pure property testing. |

## 27. Practice Exercises

**Exercise 1 — From example to law.** Given `sum([2,3,5]) == 10`, propose two properties for summation and bound the generator to avoid out-of-scope overflow.

**Exercise 2 — Valid domain.** Define `CartLine(sku, quantity, unitCents)` with non-empty SKU, positive quantity, and non-negative price. Write a structured generator that avoids discarding most samples.

**Exercise 3 — Oracle strength.** Why is `lineTotal(line) >= 0` insufficient? Write an independent oracle or linearity relation in quantity.

**Exercise 4 — Time intervals.** Design a generator for `Window(start,end)` satisfying `0 <= start <= end` via `start` and `duration`, avoiding overflow on addition.

**Exercise 5 — SKU uniqueness.** Why does `uniqueElements()` on `CartLine` fail to guarantee distinct SKUs? Design a generator starting from a list of distinct IDs.

**Exercise 6 — Shrinking positive numbers.** For `quantity=20`, list shrink candidates preserving positivity. Why is `0` invalid for a total-calculation property on validated lines?

**Exercise 7 — Minimal counterexample.** `buggySum` skips the first element. From `[7,0,-9,2]`, find a single-element counterexample and explain the root cause.

**Exercise 8 — Out-of-domain shrinking.** A shrinker constructs `new CartLine("SKU",0,100)` and the constructor throws. Why must that not be reported as a counterexample to the pricing property?

**Exercise 9 — Command sequences.** A reducer allows `ChangeQuantity` only after `AddItem`. During shrinking, what problem occurs if an initial `AddItem` is deleted? Propose post-shrink validation.

**Exercise 10 — `map` identity.** Write properties for `map(identity, xs)=xs` and composition with two pure functions over randomly generated lists.

**Exercise 11 — Metamorphic properties.** For `distinctSorted`, propose two properties requiring no exact knowledge of the output list. Why can an always-empty function still pass weak laws?

**Exercise 12 — Seeds.** After a property catches a bug and logs the seed, why should you still add a fixed regression test from the shrunk counterexample?

**Exercise 13 — Invalid inputs.** Generate `quantity <= 0` to test the constructor. What is the expected property? Why is this generator unsuitable for testing valid line totals?

**Exercise 14 — Coverage.** A generator creates single-line carts 99% of the time. What bugs can slip past? Propose classification labels by line count.

**Exercise 15 — Floating point.** Why should you avoid testing bit-for-bit associativity of `double` addition across all values? Propose domain restrictions or suitable comparison criteria.

**Exercise 16 — Side effects.** If a property calls real `paymentGateway.charge` 1,000 times, what risks arise? Separate pure decision testing from infrastructure testing.

**Exercise 17 — Smaller by what metric?** Compare counterexamples `[100]` and `[1,1,1]`. Which is smaller by length? Which is simpler by absolute magnitude? Why must shrinking define a priority order?

**Exercise 18 — Full design.** Pick a pure function in your project, define its domain, write a generator, state two independent properties, design invariant-preserving shrinking, and describe how to record a regression test.

### Reference Hints

1. `sum(xs ++ [0]) = sum(xs)`, `sum(xs ++ ys)=sum(xs)+sum(ys)` within the non-overflow domain.
2. Generate quantity from 1 to a cap, non-negative price, SKU from an allowed charset, and build via constructor.
3. A function always returning 0 is non-negative; use a repeated-addition oracle or linearity law.
4. Generate `start >= 0`, `duration >= 0`, bound their sum against overflow, and set `end=start+duration`.
5. Record equality compares all fields; enforce SKU uniqueness when generating IDs.
6. E.g., 10, 5, 1; avoid 0 as out-of-domain.
7. `[1]` or `[-1]` clearly exposes the `skip(1)` bug.
8. Validation failure differs from pricing failure; shrinking broke a precondition.
9. Replay the sequence after deletion or regenerate subsequent commands against the updated state.
10. Use `Function.identity()` and `f.andThen(g)`; keep callbacks pure.
11. Idempotence and input duplication; weak laws fail to reject always-empty implementations.
12. Seed behavior can change across generator/framework updates; save concrete failing data.
13. The constructor must reject non-positive quantities; that domain differs from valid total calculations.
14. Multi-SKU bugs, ordering, discounts, or cross-line interactions are easily missed.
15. Floating-point addition rounds per grouping; bound the domain or choose an appropriate numeric comparison policy.
16. Use fakes/sandboxes and purify decisions; test integration with controlled call counts and states.
17. `[100]` is shorter by length; `[1,1,1]` has smaller elements by magnitude, depending on sum vs. max metrics.
18. Document generator, oracle, shrink invariants, seed, and shrunk regression input.

---

**Takeaway:** **Generating valid data** means producing many samples inside the contract domain, including structures and boundary values likely to reveal bugs. **Shrinking** means finding simpler inputs that **remain valid and fail the same property**. With pure functions, this process is reproducible and highly effective when paired with algebraic laws, independent oracles, seeds, and fixed regression tests. Yet many samples never replace formal proof, and pure-core property tests never replace testing I/O, transactions, or concurrency.
