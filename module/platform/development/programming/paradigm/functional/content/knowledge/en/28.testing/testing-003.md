# Property-Based Testing

In traditional testing, we usually pick a few inputs and write expected outputs: `sum(2, 3) == 5`, `reverse([1, 2]) == [2, 1]`. Those examples are useful, yet they cannot represent every empty list, boundary value, Unicode string, duplicate collection, or input combination the test author never thought of.

**Property-based testing (PBT)** changes the question. Instead of only asking "given data A, is the answer B?", we state **a law that must hold across an entire input domain**, then generate many cases to hunt for a **counterexample**. When a counterexample is found, an appropriate tool can **shrink the failing input** to make debugging easier.

This mindset fits **functional programming** particularly well: pure functions are easy to invoke repeatedly with generated inputs, immutable data prevents tests from interfering with one another, and laws such as **identity, associativity, composition, Functor, and Monad** provide properties far deeper than a handful of isolated examples.

This lesson belongs to the **Testing** chapter of the **FUNCTIONAL_PROGRAMMING** module, linking PBT to reasoning about side effects, data immutability, higher-order functions, composition, and software design trade-offs in Java.

> **Language:** Examples use Java 17 or newer. Some snippets illustrate the **jqwik** PBT library alongside JUnit; these demonstrate syntax and test design and do not require running external tools inside this lesson. Specific versions and configurations should follow your project's build setup. Code blocks reusing class names are intended as standalone examples.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **example-based testing** from **property-based testing**, and know when to combine both.
2. Turn a rule into a quantified property ("for all valid inputs") and identify **preconditions, invariants, and postconditions**.
3. Recognize common property forms: **round-trip**, **idempotence**, **involution**, **metamorphic**, **differential/model**, and **algebraic laws**.
4. Design **generators** covering normal values, boundary values, nested structures, and intentionally invalid data.
5. Understand **seed/replay**, **shrinking**, trial counts, data distributions, discarded cases, and the limits of randomized testing.
6. Write PBT in Java using both a simple JDK generation harness and an example based on **jqwik**.
7. Test laws of reductions, `map`, `flatMap`, immutable models, and pure functions.
8. Avoid **weak properties**, **tests that mirror the implementation under test**, **false overflow assumptions**, **effectful tests**, and **concurrency flakiness**.

## 2. The Essence of a Property

A property typically takes the form:

\[
\forall x \in D,\quad P(x)
\]

where:

- \(D\): the specified **valid input domain**.
- \(P(x)\): a predicate about the program's output and behavior.
- The generator attempts to produce many \(x \in D\) to **refute** the predicate with a counterexample.

For instance, with list reversal `reverse`:

\[
\forall xs \in \operatorname{List}(T),\quad
\operatorname{reverse}(\operatorname{reverse}(xs))=xs.
\]

We do not need to know which numbers are inside a randomly generated list; we only need to know that **reversing twice** must restore the original order.

### What Can PBT Do and What Can It Not Do?

| Capabilities | Limitations |
|---|---|
| Tests many inputs and combinations beyond hand-picked examples | Cannot exhaustively traverse infinite inputs |
| Finds counterexamples for false properties | Finite tests do not prove a property holds for all values |
| Shrinks many counterexamples into readable inputs | Does not guarantee the smallest possible counterexample by every metric |
| Uses seeds to replay many failing cases | Cannot reliably replay multithreaded schedules or external environments |
| Exposes mismatches between spec and implementation | Ineffective if the property is stated wrongly or is too weak |

**PBT does not replace formal proof.** It is a systematic way to search for counterexamples, and works best alongside mathematical reasoning, example-based tests, integration tests, and code review.

## 3. From Example-Based Testing to Property-Based Testing

Suppose we have a list-reversal function:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

static <T> List<T> reversed(List<T> source) {
    List<T> result = new ArrayList<>(source);
    Collections.reverse(result);
    return result;
}
~~~

**Example-based testing**:

~~~java
assert reversed(List.of(1, 2, 3))
    .equals(List.of(3, 2, 1));

assert reversed(List.of()).isEmpty();
~~~

**General property**:

~~~java
static <T> void verifyDoubleReverse(List<T> input) {
    List<T> actual = reversed(reversed(input));
    assert actual.equals(input);
}
~~~

`verifyDoubleReverse` is not yet a full PBT suite: it is **a predicate callable with any list**. When paired with a generator, the test runner invokes it across many different lists.

For `reversed` above, we can also check:

~~~java
static <T> void verifyReverseProperties(List<T> input) {
    List<T> result = reversed(input);

    assert result.size() == input.size();
    assert reversed(result).equals(input);
    assert input.isEmpty()
        || java.util.Objects.equals(
            result.get(0),
            input.get(input.size() - 1)
        );
}
~~~

Each assertion guards a different characteristic: **length**, **reversing is self-inverse**, and **swapping first and last positions**.

## 4. Turning Business Requirements into Testable Properties

First, do not write generators yet. Clearly write down:

1. **Function under test:** what does it accept, return, and what state does it change?
2. **Valid domain:** which values must be accepted, and which rejected?
3. **Invariants:** what remains unchanged after the operation?
4. **Input–output relations:** what properties hold without knowing the exact output each time?
5. **Important observations:** values, order, exceptions, side effects, timing, or resources?

Example specification of `normalizeName`:

~~~java
static String normalizeName(String input) {
    return input.trim().toLowerCase(java.util.Locale.ROOT);
}
~~~

Testable properties:

- **Idempotence:** normalizing twice yields the same result as once.
- **No leading/trailing whitespace per `trim`:** result equals its own `trim()` version.
- **Non-null:** if input is non-null, output is non-null.
- **Determinism under fixed environment:** same input yields the same result.

~~~java
static void verifyNormalize(String s) {
    String once = normalizeName(s);
    String twice = normalizeName(once);

    assert once.equals(twice);
    assert once.equals(once.trim());
}
~~~

**Caution:** `String.trim()` does not define the same whitespace set as `strip()`. Do not write a property asserting "all Unicode whitespace disappears" if the implementation only uses `trim`.

## 5. A Weak Property Can Give False Passes

Consider a function sorting a list of numbers:

~~~java
static List<Integer> sortAscending(List<Integer> source) {
    List<Integer> result = new ArrayList<>(source);
    result.sort(Integer::compareTo);
    return result;
}
~~~

The property that **the result is sorted ascending** is necessary:

~~~java
static boolean isNonDecreasing(List<Integer> values) {
    for (int i = 1; i < values.size(); i++) {
        if (values.get(i - 1) > values.get(i)) {
            return false;
        }
    }
    return true;
}
~~~

Yet checking only `isNonDecreasing(sortAscending(xs))` is **not enough**. A buggy implementation always returning an empty list still satisfies "the output list is sorted."

We must add a **multiset preservation** rule, meaning every value appears the same number of times:

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

static Map<Integer, Long> frequencies(List<Integer> values) {
    Map<Integer, Long> result = new HashMap<>();
    for (int value : values) {
        result.merge(value, 1L, Long::sum);
    }
    return result;
}

static void verifySort(List<Integer> input) {
    List<Integer> output = sortAscending(input);

    assert isNonDecreasing(output);
    assert frequencies(output).equals(frequencies(input));
}
~~~

Combining both laws catches more bugs:

- "Sorted while dropping elements" violates frequencies.
- "Kept all elements without sorting" violates order.
- "Dropped duplicates" violates frequencies even though output is increasing.

### Key Lesson

A plausible-looking property may **not be strong enough to distinguish a right implementation from a wrong one**. Try inventing a deliberately broken function that still passes your test; if you can, add an independent law.

## 6. Common Families of Properties

| Property Type | General Form | Example |
|---|---|---|
| **Invariant** | \(I(f(x))\) | Sorted list always stays ordered |
| **Round-trip** | \(decode(encode(x))=x\) | Encode then decode |
| **Idempotence** | \(f(f(x))=f(x)\) | Data normalization |
| **Involution** | \(f(f(x))=x\) | Reversing a list twice |
| **Metamorphic** | \(f(g(x))=h(f(x))\) | Adding an element changes the sum predictably |
| **Model/reference** | \(impl(x)=model(x)\) | Optimized implementation vs. simple trusted model |
| **Algebraic** | Identity/associativity laws | Combining in a `Collector` |
| **Input non-mutation** | \(input_{after}=input_{before}\) | Read-only collection function |
| **Error conditions** | Inputs violating invariants are rejected | Value object constructors |

Not every function has a neat algebraic law. For functions with complex business rules, you may combine **reasonably strong properties**, **decision tables**, **example tests**, and an **independent model**.

## 7. Generators Are Part of the Specification

A property typically states:

\[
\forall x\in D:\ P(x).
\]

In practice, frameworks only test a **finite sample** produced by generators. Therefore, test quality depends heavily on **generator distribution**.

A good generator should:

- Generate only **valid inputs** when testing laws valid solely on the valid domain.
- Have a separate generator for **invalid inputs** when testing validation.
- Have a high probability of producing **boundary values**: empty, single-element, duplicates, extreme numbers.
- Cover **data shapes**: long/short lists, nested lists, Unicode strings, special values.
- Allow **replay** via a seed or saved sample info.
- Support **shrinking** or construct easily shrinkable structures.

### Generators Are Not Just "Picking Random Numbers"

When testing price-tier classification, a generator producing only numbers from `100` to `200` will rarely catch bugs at `0`, negative numbers, or `Long.MAX_VALUE`. If validation requires non-empty lists, a generator producing mostly empty lists fails to exercise inner logic.

**Specify the domain and distribution before picking a trial count.** Ten thousand examples from an overly narrow range can be worth less than a few hundred well-designed examples.

## 8. Boundary Values Must Be Generated Intentionally

For Java integers, noteworthy cases include:

- `0`, `1`, `-1`.
- `Integer.MIN_VALUE` and `Integer.MAX_VALUE`.
- Values on either side of business thresholds.
- Values causing addition/multiplication **overflow**.

Example of an easy-to-get-wrong property:

~~~java
static void wrongProperty(int x) {
    assert Math.abs(x) >= 0;
}
~~~

When `x == Integer.MIN_VALUE`, `Math.abs(x)` remains `Integer.MIN_VALUE` because there is no corresponding positive `int`. That property is **false across the full `int` domain**.

Two proper ways to address this:

**A. Restrict the domain:** state the property only for \(x \ne \text{Integer.MIN\_VALUE}\).

~~~java
static void propertyForRestrictedDomain(int x) {
    if (x == Integer.MIN_VALUE) {
        return; // Merely an example of domain restriction.
    }
    assert Math.abs(x) >= 0;
}
~~~

**B. Change the numeric type or contract:** widen to `long` before taking the absolute value of an `int`.

~~~java
static void propertyUsingLong(int x) {
    long magnitude = Math.abs((long) x);
    assert magnitude >= 0L;
}
~~~

When using a framework, build a **domain-accurate generator** instead of returning early from thousands of discarded cases. Properties must match **language semantics**, not merely idealized mathematical integers.

## 9. Minimal Generation Harness in Plain Java

We can write a seeded generation loop ourselves to understand how PBT works:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;

public class PropertyHarness {
    static List<Integer> reversed(List<Integer> input) {
        List<Integer> copy = new ArrayList<>(input);
        java.util.Collections.reverse(copy);
        return copy;
    }

    static List<Integer> randomList(
        SplittableRandom random
    ) {
        int size = random.nextInt(0, 51);
        List<Integer> result = new ArrayList<>();
        for (int i = 0; i < size; i++) {
            result.add(random.nextInt(-100, 101));
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        long seed = 20261207L;
        SplittableRandom random = new SplittableRandom(seed);

        for (int trial = 0; trial < 1_000; trial++) {
            List<Integer> input = randomList(random);
            List<Integer> result = reversed(reversed(input));

            if (!result.equals(input)) {
                throw new AssertionError(
                    "seed=" + seed
                    + ", trial=" + trial
                    + ", input=" + input
                );
            }
        }
    }
}
~~~

Key points:

1. `SplittableRandom(seed)` produces a reproducible pseudo-random sequence when code and execution conditions remain consistent.
2. The test loops across **many different inputs**, not just one hand-chosen case.
3. On failure, it prints **seed, trial number, and failing input** so there is a replay path.
4. This sample **lacks shrinking**, has a simplistic distribution, and lacks coverage reporting.

This helps build intuition. For real projects, using a PBT framework with generator composition, shrinking, and counterexample reporting saves effort.

## 10. Example with jqwik: A Repeatable Property

**jqwik** is a property-based testing library for the JVM that integrates with the JUnit Platform. Typical syntax example:

~~~java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.constraints.IntRange;

import static org.junit.jupiter.api.Assertions.assertTrue;

class AbsProperties {
    @Property(tries = 300)
    void magnitudeOfSmallIntIsNonNegative(
        @ForAll @IntRange(min = -10_000, max = 10_000) int value
    ) {
        assertTrue(Math.abs(value) >= 0);
    }
}
~~~

Here the generator **bounds the domain** to exclude `Integer.MIN_VALUE`; the property holds on the declared domain. `@Property(tries = 300)` requests multiple trials via the framework, though not necessarily 300 guaranteed distinct values.

### Testing the Full Domain with a Better Property

~~~java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

import static org.junit.jupiter.api.Assertions.assertTrue;

class FullIntMagnitudeProperties {
    @Property(tries = 500)
    void magnitudeInLongIsNonNegative(@ForAll int value) {
        assertTrue(Math.abs((long) value) >= 0L);
    }
}
~~~

To specifically **target** `Integer.MIN_VALUE`, add an explicit boundary test or weighted generator; do not wait for it to appear by chance from a massive uniform distribution.

**Configuration:** The project must add jqwik and required JUnit components to test configuration, then run via JUnit Platform. Signatures and annotations must match the chosen library version; there is no need to write a custom random runner to replace the framework.

## 11. Generating Lists and Checking the Reversal Law

With jqwik, you can declare a generator returning `List<Integer>`:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReverseProperties {
    static List<Integer> reverse(List<Integer> input) {
        List<Integer> copy = new ArrayList<>(input);
        Collections.reverse(copy);
        return copy;
    }

    @Property(tries = 500)
    void reverseTwiceRestoresInput(@ForAll List<Integer> input) {
        assertEquals(input, reverse(reverse(input)));
    }
}
~~~

This is an **involution** property. Because the test only requires the relation after two reversals, the generator can vary sizes and contents freely.

However, double-reversal **is not enough to prove reversal is right**: a function that **does nothing** also satisfies `f(f(xs))=xs`. Also verify the positional relation:

~~~java
static void verifyPositionLaw(List<Integer> input) {
    List<Integer> result = ReverseProperties.reverse(input);
    int size = input.size();

    for (int i = 0; i < size; i++) {
        assert java.util.Objects.equals(
            input.get(i),
            result.get(size - 1 - i)
        );
    }
}
~~~

**Do not rely on just one pretty law.** Combining independent laws reduces the chance that a buggy implementation satisfies the property by coincidence.

## 12. Named Generators and Explicit Domains

Instead of letting the framework infer every input, we can define a named generator:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

import static org.junit.jupiter.api.Assertions.assertTrue;

class PositiveEvenProperties {
    @Provide
    Arbitrary<Integer> positiveEvens() {
        return Arbitraries.integers()
            .between(1, 10_000)
            .filter(n -> n % 2 == 0);
    }

    @Property
    void generatedValuesSatisfyDomain(
        @ForAll("positiveEvens") int value
    ) {
        assertTrue(value > 0);
        assertTrue(value % 2 == 0);
    }
}
~~~

This clearly states the domain, yet using `filter` in a generator can cause **many discarded samples** if the condition is rare. For even numbers, it is usually better to generate \(k\) and map \(2k\):

~~~java
@Provide
Arbitrary<Integer> positiveEvensWithoutRejecting() {
    return Arbitraries.integers()
        .between(1, 5_000)
        .map(k -> k * 2);
}
~~~

Since `k` is bounded, multiplying by `2` cannot overflow. Generators that **construct valid data directly from the start** typically achieve higher valid-sample rates and more predictable shrinking than generators that discard heavily.

## 13. Preconditions: Do Not Discard Nearly All Data

Suppose a property only makes sense for non-empty lists:

\[
\forall xs,\quad |xs|>0\Rightarrow \min(xs)\le\max(xs).
\]

One way to test this is **constraining the generator's domain** to produce only lists with at least one element. With jqwik:

~~~java
import java.util.List;
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

import static org.junit.jupiter.api.Assertions.assertTrue;

class MinMaxProperties {
    @Provide
    Arbitrary<List<Integer>> nonEmptyLists() {
        return Arbitraries.integers()
            .between(-100, 100)
            .list()
            .ofMinSize(1)
            .ofMaxSize(50);
    }

    @Property
    void minDoesNotExceedMax(
        @ForAll("nonEmptyLists") List<Integer> xs
    ) {
        int min = xs.stream().mapToInt(Integer::intValue)
            .min().orElseThrow();
        int max = xs.stream().mapToInt(Integer::intValue)
            .max().orElseThrow();

        assertTrue(min <= max);
    }
}
~~~

If you use a generator producing many empty lists and then check `if (xs.isEmpty()) return;`, the number of useful runs can be very low. A test reporting **300 invocations** might not have checked 300 genuine in-domain inputs.

**Count the data actually tested.** PBT frameworks typically provide mechanisms to report discards, collect statistics, or formalize preconditions; use them instead of hiding filters inside the test body.

## 14. Shrinking: From Complex Failure to Small Counterexample

Suppose a buggy implementation drops duplicate elements:

~~~java
static List<Integer> wrongSort(List<Integer> values) {
    return values.stream()
        .distinct()   // BUG: sorting must not delete duplicate elements.
        .sorted()
        .toList();
}
~~~

A generator might discover the bug on a long input:

~~~text
[7, -2, 7, 0, 9, -2, 3, 9, 5, 1, ...]
~~~

If the property requires multiset preservation, we only need a tiny counterexample:

~~~text
[1, 1]
~~~

`wrongSort([1,1]) == [1]`: the lost element is immediately obvious.

**Shrinking** is the process of finding a simpler input that **still makes the property fail**:

- Reducing list length.
- Reducing numeric magnitudes.
- Removing unnecessary components.
- Simplifying trees, strings, or nested structures.

Not every tool uses the same shrinking strategy, and the final counterexample is not guaranteed to be mathematically minimal. What matters is that it is **easy to read, reproducible, and preserves the bug**.

### Do Not Break Domain Constraints While Shrinking

If a property requires end date not before start date, the shrinker must preserve the domain or the tool must filter out invalid candidates. A counterexample violating **preconditions** does not prove the implementation is wrong inside the promised domain.

Generators and shrinkers should be designed **alongside domain invariants**, especially for complex types.

## 15. Seed, Replay, and Counterexample Records

A failing PBT run should produce enough information to replay:

~~~text
Property: sortedResultPreservesFrequency
Seed: 20261207
Case: 184
Input: [1, 1]
Expected law: same multiset as input
Actual: [1]
~~~

Seeds help when:

- The generator is a reproducible pseudo-random generator.
- Size/distribution configuration, test code, and environment match.
- No external side effects or uncontrolled multithreaded scheduling alter the outcome.

If a test stores only the seed without storing **the shrunk input** or generator version, reproducing later can be difficult when the generator changes. For critical bugs, preserve **the minimal counterexample as a fixed example-based regression test**.

### Replay Does Not Mean the Bug Is Gone Forever

Fixing `[1,1]` to pass is necessary, yet insufficient. After fixing, rerun the property across many other inputs to look for new bugs. A fix addressing only the saved counterexample might still fail on nearby cases.

## 16. Purity Makes PBT More Reliable

A **pure function** with immutable inputs:

- Does not depend on test execution order.
- Needs no database cleanup or rollback between trials.
- Can be invoked repeatedly with identical data to verify determinism.
- Makes input generation and counterexample shrinking straightforward.

~~~java
record DiscountPolicy(int percent) {
    DiscountPolicy {
        if (percent < 0 || percent > 100) {
            throw new IllegalArgumentException("invalid percent");
        }
    }
}

static long discountedCents(long cents, DiscountPolicy policy) {
    if (cents < 0) {
        throw new IllegalArgumentException("negative cents");
    }
    long saved = Math.multiplyExact(cents, policy.percent()) / 100;
    return cents - saved;
}
~~~

On the domain `cents >= 0` without overflowing `Math.multiplyExact`, we have:

\[
0\le\operatorname{discounted}(c,p)\le c.
\]

~~~java
static void verifyDiscount(long cents, DiscountPolicy policy) {
    long result = discountedCents(cents, policy);
    assert result >= 0L;
    assert result <= cents;
}
~~~

**You must bound the domain or change numeric types.** If the generator emits `Long.MAX_VALUE` with `percent=100`, multiplication overflows and throws `ArithmeticException`. Decide whether that is **a contract bug**, **a case to handle**, or **out-of-domain data** before writing the property.

PBT exposes real design questions, rather than merely increasing call counts on a function.

## 17. Data Immutability and the "Input Unchanged" Property

A functional-style data transformation API usually promises **not to mutate parameters**:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<Integer> positiveSorted(List<Integer> input) {
    List<Integer> copy = new ArrayList<>(input);
    copy.removeIf(value -> value <= 0);
    copy.sort(Integer::compareTo);
    return List.copyOf(copy);
}
~~~

To check that promise:

~~~java
static void verifyDoesNotMutate(List<Integer> input) {
    List<Integer> before = new ArrayList<>(input);

    positiveSorted(input);

    assert input.equals(before);
}
~~~

However, if `input` holds **nested mutable objects**, `new ArrayList<>(input)` copies only element references. A function mutating a property of each element can leave the list holding "the same elements" while **element state has changed**.

**Shallow immutability differs from deep immutability.** Generators of nested objects and suitable snapshot comparisons verify the right contract level.

## 18. Fold Laws: Identity and Associativity

For a combinable structure, we usually require:

\[
\forall a,\quad e\otimes a=a\otimes e=a
\]

\[
\forall a,b,c,\quad
(a\otimes b)\otimes c=a\otimes(b\otimes c).
\]

Example with `BigInteger` addition:

~~~java
import java.math.BigInteger;

static void verifyBigIntegerMonoid(
    BigInteger a,
    BigInteger b,
    BigInteger c
) {
    BigInteger zero = BigInteger.ZERO;

    assert zero.add(a).equals(a);
    assert a.add(zero).equals(a);
    assert a.add(b).add(c).equals(a.add(b.add(c)));
}
~~~

These laws are commonly used to verify that a `reduce` or `Collector` can combine parallel branches safely.

### Do Not Treat Subtraction as Associative

~~~java
int a = 10, b = 3, c = 2;

assert (a - b) - c != a - (b - c);
~~~

With `reduce(identity, accumulator)` in a parallel `Stream`, a non-associative combiner can yield results that depend on the reduction tree. PBT can detect disagreements across partitions, while **the root cause** is explained by algebraic laws.

### State Tolerances for Floating-Point Numbers

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;   // 1.0
double right = a + (b + c);  // 0.0
~~~

`double` addition is not exact-associative due to rounding. If a property demands bit-for-bit equality across every triple of `double`s, **the property is wrong**, not Java. Design acceptable tolerances, more exact numeric models, or domain bounds.

## 19. Functor Laws of `map`

In functional programming, a lawful Functor `map` has two main properties:

**Identity:**

\[
\operatorname{map}(\operatorname{id},xs)=xs.
\]

**Composition:**

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=\operatorname{map}(g\circ f,xs).
\]

With Java `List`:

~~~java
import java.util.List;
import java.util.function.Function;

static void verifyMapLaws(List<Integer> xs) {
    Function<Integer, Integer> f = x -> x + 1;
    Function<Integer, String> g = x -> "N=" + x;

    List<Integer> mappedIdentity = xs.stream()
        .map(Function.identity())
        .toList();
    assert mappedIdentity.equals(xs);

    List<String> twoMaps = xs.stream()
        .map(f)
        .map(g)
        .toList();

    List<String> composed = xs.stream()
        .map(f.andThen(g))
        .toList();

    assert twoMaps.equals(composed);
}
~~~

With stable inputs and pure functions, both pipelines produce identical values and order. Never put `System.out.println` or mutations inside `f`/`g` and claim the laws preserve all **observable effects**: Functor laws concern pure mappings, not arbitrary side-effect ordering.

**Additional note:** in `f`, `int` addition can overflow yet remains a deterministic transformation under Java semantics, and both forms perform the same element-wise transformation.

## 20. Monad Laws of `Optional.flatMap`

Java `Optional<T>` illustrates chaining potentially absent computations. With non-null-returning functions and valid values, check three laws:

**Left identity:**

\[
\operatorname{Optional.of}(x).\operatorname{flatMap}(f)=f(x).
\]

**Right identity:**

\[
m.\operatorname{flatMap}(\operatorname{Optional::of})=m.
\]

**Associativity:**

\[
m.\operatorname{flatMap}(f).\operatorname{flatMap}(g)
=m.\operatorname{flatMap}(x\mapsto f(x).\operatorname{flatMap}(g)).
\]

~~~java
import java.util.Optional;
import java.util.function.Function;

static void verifyOptionalLaws(int value, boolean present) {
    Function<Integer, Optional<Integer>> positive =
        x -> x > 0 ? Optional.of(x) : Optional.empty();

    Function<Integer, Optional<String>> label =
        x -> Optional.of("N=" + x);

    Optional<Integer> m = present
        ? Optional.of(value)
        : Optional.empty();

    assert Optional.of(value).flatMap(positive)
        .equals(positive.apply(value));

    assert m.flatMap(Optional::of).equals(m);

    Optional<String> left = m.flatMap(positive).flatMap(label);
    Optional<String> right = m.flatMap(
        x -> positive.apply(x).flatMap(label)
    );

    assert left.equals(right);
}
~~~

Generate both **`present=true`**, **`present=false`**, **positive numbers**, and **non-positive numbers**. If a generator always yields `Optional.empty()`, associativity tests traverse very few important branches. This clearly demonstrates how **generator distribution affects law-testing quality**.

## 21. Collector: Testing Across Multiple Partitions

A correct collector must produce semantically equivalent results when:

- Accumulating the entire source in one pass.
- Splitting into two parts, accumulating separately, and combining.
- Splitting into three parts and merging via different trees.

Simple example of an integer-counting and summing accumulator:

~~~java
import java.math.BigInteger;

record Stats(long count, BigInteger sum) {}

final class StatsBox {
    long count;
    BigInteger sum = BigInteger.ZERO;

    void add(long value) {
        count = Math.addExact(count, 1L);
        sum = sum.add(BigInteger.valueOf(value));
    }

    StatsBox combine(StatsBox other) {
        count = Math.addExact(count, other.count);
        sum = sum.add(other.sum);
        return this;
    }

    Stats finish() {
        return new Stats(count, sum);
    }
}
~~~

A property can compare every split point:

~~~java
import java.util.List;

static StatsBox fold(List<Long> values) {
    StatsBox box = new StatsBox();
    for (long value : values) {
        box.add(value);
    }
    return box;
}

static void verifySplits(List<Long> xs) {
    Stats expected = fold(xs).finish();

    for (int cut = 0; cut <= xs.size(); cut++) {
        Stats actual = fold(xs.subList(0, cut))
            .combine(fold(xs.subList(cut, xs.size())))
            .finish();

        assert actual.equals(expected);
    }
}
~~~

Run on empty data, single elements, duplicates, negative values, and `Long.MIN_VALUE`/`Long.MAX_VALUE`. Because the sum uses `BigInteger`, results never overflow across different summation groupings.

**Crucial:** `combine` **mutates the left container**. Each check must call `fold(...)` to create **independent containers**; reusing an accumulator from a previous check contaminates data and can cause false test conclusions.

### Counterexample of a Broken Collector

~~~java
// WRONG: drops the entire right side.
StatsBox wrongCombine(StatsBox left, StatsBox right) {
    return left;
}
~~~

A sequential pipeline may still pass because the combiner is never invoked. The **split-and-combine** property catches the bug even if `parallelStream()` happens not to split in a way that exposes it.

## 22. Metamorphic Testing: When Absolute Answers Are Unknown

We do not always have an **oracle** knowing the exact output for every random input. Metamorphic testing checks **relations between two related executions**.

Example of counting elements satisfying predicate `p`:

\[
\operatorname{count}_p(xs\mathbin{+\!\!+}ys)
=\operatorname{count}_p(xs)+\operatorname{count}_p(ys).
\]

~~~java
import java.util.ArrayList;
import java.util.List;

static long countEven(List<Integer> xs) {
    return xs.stream()
        .filter(x -> x % 2 == 0)
        .count();
}

static void verifyConcatenation(
    List<Integer> first,
    List<Integer> second
) {
    List<Integer> joined = new ArrayList<>(first);
    joined.addAll(second);

    assert countEven(joined)
        == countEven(first) + countEven(second);
}
~~~

You do not need to know exactly how many even numbers are in the two generated lists—only that **splitting and adding** holds over the domain.

Another relation: **appending an even number** increases the even count by exactly one:

~~~java
static void verifyAppendingEven(List<Integer> xs, int n) {
    int even = n * 2; // Always even under Java int semantics.
    List<Integer> joined = new ArrayList<>(xs);
    joined.add(even);

    assert countEven(joined) == countEven(xs) + 1;
}
~~~

**Metamorphic properties must be justified from the specification**, not guessed from a few runs. When floating-point arithmetic, ordering, or side effects are involved, changing inputs can alter observations not captured by the simple relation.

## 23. Round-Trip: Encode/Decode and Non-Invertible Cases

For a serialize/parse pair with a matching contract:

\[
decode(encode(x)) = x.
\]

~~~java
record Pair(int left, int right) {}

static String encode(Pair value) {
    return value.left() + ":" + value.right();
}

static Pair decode(String encoded) {
    String[] parts = encoded.split(":", -1);
    if (parts.length != 2) {
        throw new IllegalArgumentException("invalid pair");
    }
    return new Pair(
        Integer.parseInt(parts[0]),
        Integer.parseInt(parts[1])
    );
}

static void verifyRoundTrip(Pair input) {
    assert decode(encode(input)).equals(input);
}
~~~

Generators should produce `Pair` with arbitrary `int` values; this encoding uses a separator absent from integer representations, so component boundaries are unambiguous.

**The reverse direction** `encode(decode(text)) == text` **does not hold for every parser-valid string** if the parser accepts multiple representations of the same number:

~~~text
decode("01:2") = Pair(1,2)
encode(Pair(1,2)) = "1:2"
~~~

In that case, the right property is **canonicalization**:

\[
encode(decode(encode(x)))=encode(x).
\]

**Do not demand reverse text-level round-tripping** when two representations carry the same meaning. Clarify whether you are comparing **domain values** or **raw byte/text strings**.

## 24. Model-Based Testing for State Machines

Stateful components like queues, stacks, or sessions are hard to express with a single input–output property.

We can build a **simple reference model** and generate an entire sequence of operations:

~~~java
sealed interface QueueCommand permits Put, Take {}
record Put(int value) implements QueueCommand {}
record Take() implements QueueCommand {}
~~~

Given a generated command list, a reference model can use `ArrayList`:

- `Put(x)` appends `x` to the end.
- `Take()` removes and returns the head if non-empty.
- Always assert **returned element**, **size**, and **remaining order**.

The real implementation might use `ArrayDeque`. After each command, compare the implementation's observable state with the model.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;

static void verifyQueueCommands(List<QueueCommand> commands) {
    ArrayDeque<Integer> actual = new ArrayDeque<>();
    List<Integer> reference = new ArrayList<>();

    for (QueueCommand command : commands) {
        if (command instanceof Put put) {
            actual.addLast(put.value());
            reference.add(put.value());
        } else if (command instanceof Take) {
            Integer expected = reference.isEmpty()
                ? null
                : reference.remove(0);
            Integer observed = actual.pollFirst();
            assert java.util.Objects.equals(expected, observed);
        }

        assert actual.size() == reference.size();
        assert new ArrayList<>(actual).equals(reference);
    }
}
~~~

In this example, all operations execute **sequentially**; it is a model-based test of **logical state**, not a linearizability proof for a concurrent queue. For concurrent structures, you need overlapping-operation schedule models and appropriate analysis tools.

### Shrinking Command Sequences

A 100-command counterexample is hard to read. A shrinker can attempt:

- Deleting commands unrelated to the failure.
- Reducing values inside `Put`.
- Shortening the sequence to the smallest scenario that still breaks the implementation.

As a result, a failure at step 73 can shrink into a clear sequence like `Put(1), Take(), Take()`.

## 25. Invalid States and Validation Testing

Properties are not only for valid inputs. Maintain **a dedicated invalid domain** to verify proper rejection.

~~~java
record Percentage(int value) {
    Percentage {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException(
                "percent outside [0,100]"
            );
        }
    }
}
~~~

Properties:

~~~java
static void verifyPercentage(int raw) {
    if (raw >= 0 && raw <= 100) {
        assert new Percentage(raw).value() == raw;
    } else {
        boolean rejected = false;
        try {
            new Percentage(raw);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        assert rejected;
    }
}
~~~

To improve efficiency:

- A **`validPercent`** generator producing `0..100`.
- An **`invalidPercent`** generator producing `Integer.MIN_VALUE..-1` and `101..Integer.MAX_VALUE`.
- Dedicated checks for boundary values **`-1, 0, 100, 101`**.

Do not force one property to cover all scenarios if splitting into **two clear-contract domains** improves readability and shrinking.

## 26. Do Not Build Properties Using the Implementation Under Test

A test can look powerful while actually being a **tautology**:

~~~java
static void badProperty(List<Integer> input) {
    assert sortAscending(input).equals(sortAscending(input));
}
~~~

Both sides call the same function with the same input; if the function is deterministically wrong, the test still passes.

A subtler trap: writing an "independent oracle" by copying the implementation's flawed algorithm and merely renaming variables. Both can share **the exact same bug**.

Prefer:

- Laws derived from **the specification** or mathematics.
- A **simpler, easier-to-verify model** than the implementation.
- Multiple independent properties protecting the same result.
- **Mutation testing** to check whether injected defects fail the tests.
- Regression tests for discovered counterexamples.

**Strength check question:** "Can I intentionally write a broken implementation that still passes all these tests?"

## 27. Mutation Testing: Measuring Property Sensitivity

Mutation testing alters the implementation with small intentional faults, such as:

- Changing `>` to `>=` in a filter condition.
- Skipping a field update in an accumulator.
- Using `limit(n-1)` instead of `limit(n)`.
- Changing `+` to `-` in a reduction.
- Dropping duplicates via `distinct` before `sorted`.

If these mutations still pass the entire test suite, possibly:

1. The property is too weak.
2. The generator fails to hit the faulty condition.
3. The test loop silently discards crucial cases.
4. The mutation is semantically equivalent within the specified scope.

Do not treat the mutation kill rate as absolute proof of quality; some mutants are **equivalent**, and many critical system bugs involve I/O, concurrency, or invariants not captured by small syntactic edits.

## 28. Concurrency and Test Determinism

PBT applies naturally to pure functions, whereas **concurrency** adds another axis of variation: **execution schedules**.

A thread-safe function can return the same final value while logging in a different order:

~~~java
List<Integer> result = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(n -> n * 2)
    .toList();

assert result.equals(List.of(2, 4, 6, 8));
~~~

We can verify **the output values**. We should not assert "the mapper always runs in order 1,2,3,4" in a parallel pipeline; the API makes no such promise.

### Seeds Do Not Control the Scheduler

Recording a seed replays **generated data**, yet cannot guarantee replaying:

- Which thread runs first.
- Data race outcomes.
- Completion order of I/O requests.
- External shared resource state.

For concurrent structures, add stress tests, invariant checks, barriers/latches, or multi-schedule testing tools. Some algorithms are deterministic in **values** yet non-deterministic in **side-effect order**.

### Do Not Use Sleep to "Fix" Flakiness

`Thread.sleep(...)` does not establish required happens-before relationships. Instead of "sleeping until workers likely finish," use proper synchronization primitives and completion contracts like `join`, `Future.get`, or latches where appropriate.

## 29. Side Effects: Making PBT Safe and Sustainable

If every test trial writes to a database, sends an email, or hits a real API, PBT can:

- Trigger unwanted real-world effects.
- Hit rate limits, timeouts, and flakiness.
- Become impossible to shrink because each trial mutates external state.
- Depend on prior test runs.

A clean design using **functional core / imperative shell**:

~~~java
record Order(long cents, boolean approved) {}
record PaymentCommand(long cents) {}

static java.util.Optional<PaymentCommand> planPayment(
    Order order
) {
    return order.approved() && order.cents() >= 0
        ? java.util.Optional.of(
            new PaymentCommand(order.cents())
        )
        : java.util.Optional.empty();
}
~~~

Test properties of **the pure core**:

- No `PaymentCommand` when `approved=false`.
- A payment command exists when `approved=true` and `cents>=0`.
- When present, the command amount equals the order amount.

Then test the real **command-executing** adapter separately via isolated integration tests.

Do not run PBT by sending thousands of real payment charges just to verify a boolean condition. **Separating effects from calculation lets you test more cases safely.**

## 30. Input Distribution, Labeling, and Coverage

A property can pass thousands of times while missing an important branch. For example, an ASCII-only string generator misses Unicode behavior; a list generator producing only lengths 10–20 misses empty-list bugs.

Design explicit groups:

| Group | Examples |
|---|---|
| Empty | `List.of()`, `""`, `Optional.empty()` |
| Minimal | One element, two duplicate elements |
| Boundaries | `0`, `-1`, min/max, just below/above thresholds |
| Duplicates | `[1,1]`, duplicate Map keys |
| Large size | Long lists, very long strings |
| Nested | Lists inside records, deep/shallow trees |
| Internationalization | Unicode, Vietnamese diacritics, multi-code-unit characters |
| Business branches | Valid, rejected, missing data, service error |

Frameworks often support labeling/statistics or generator composition to inspect **the distribution of tested samples**. Read those reports instead of merely watching "Property passed."

### Number of Trials Is Not Number of Distinct Cases

If a generator frequently emits `0`, 500 trials might only exercise a handful of distinct inputs. Raising the trial count cannot substitute for fixing **the generator and properties**.

## 31. When a Property Contradicts the Specification

A failure can have three causes:

1. **The implementation is wrong.**
2. **The property is stated wrongly** or lacks preconditions.
3. **The generator produces out-of-domain data** or shrinks into invalid data.

Common math pitfall:

~~~java
// "x + y is always >= x" is FALSE
// when y is negative, and can also be FALSE due to int overflow.
~~~

Before changing production code, ask:

- Does the property hold on Java's `int` domain, not just on \(\mathbb N\)?
- Are there valid exceptions or expected error types?
- Is there environmental state not yet passed as parameters?
- Are encounter order, comparators, rounding, or locales unspecified?

**A good counterexample is a tool for clarifying specifications.** It does not always mean changing the implementation to fit the property.

## 32. Workflow from Requirements to a Maintainable PBT Suite

~~~mermaid
flowchart TD
    A["Read requirements and data domain"] --> B["Write invariants/laws in plain words"]
    B --> C["Identify preconditions and boundary values"]
    C --> D["Choose domain-accurate generators"]
    D --> E["Write properties + illustrative examples"]
    E --> F["Run many cases and save seed"]
    F --> G{"Counterexample?"}
    G -- "Yes" --> H["Shrink, verify spec, fix bug"]
    H --> I["Save regression test"]
    I --> F
    G -- "No" --> J["Evaluate coverage and weak laws"]
    J --> K["Add boundary/metamorphic/model checks"]
    K --> L["Keep property in regression suite"]
~~~

An effective cycle:

1. Write **at least one example test** to explain the feature's intent.
2. Write **general laws** as independent of the implementation as possible.
3. Generate both **boundary values and normal distributions**.
4. Inspect **the shrunk counterexample**, not just the stack trace.
5. If the issue is a wrong spec, **fix the spec** and generator first.
6. If the issue is a code bug, **fix the root cause** and save a regression test.
7. Re-run and verify the property catches injected faults.

## 33. Myths and Anti-Patterns

| Myth | Reality |
|---|---|
| "PBT generates randomly so it can't be reproduced" | Seeds and shrunk counterexamples enable replay under matching environments |
| "Green property means valid for all inputs" | Finite tests give evidence, not universal proof |
| "Running 10,000 samples beats any generator" | Domain/distribution and strong laws matter just as much as trial count |
| "Double reversal proves `reverse` is right" | The identity function also passes; add positional laws |
| "Sorted output is enough to test sort" | Returning an empty list also passes; verify multiset preservation |
| "Every property needs a concrete expected value" | Metamorphic/round-trip/algebraic properties check relations across runs |
| "Every Java `int` acts like a mathematical integer" | Overflow, `MIN_VALUE`, and rounding must be specified |
| "Shrinkers always find the global smallest counterexample" | They find simpler inputs heuristically without guaranteeing global minimality |
| "No need to save failing inputs because the seed suffices" | Generators/libraries evolve; save concrete counterexamples |
| "PBT is only for stateless functions" | Model-based PBT generates command sequences for stateful systems |
| "Hitting real services thousands of times makes stronger tests" | Side effects create danger and flakiness; isolate the pure core |
| "Random seeds replay race conditions" | CPU schedulers and I/O are not controlled by a data seed |
| "Filtering out most inputs still yields high coverage" | Many trials may never test meaningful scenarios |
| "Using the implementation as expected is independent" | It risks testing a tautology or repeating the same bug |
| "One property per rule is enough" | Multiple independent properties guard different facets |

## 34. Practice Exercises

**Exercise 1 — Identifying properties.** Contrast `sum(2,3)==5` and `sum(xs ++ ys)==sum(xs)+sum(ys)`. Why must the second test specify the numeric domain?

**Exercise 2 — Reversing lists.** Write two properties for `reverse`. Construct a buggy implementation that still passes `reverse(reverse(xs))==xs`.

**Exercise 3 — Sorting.** Why is `isSorted(sort(xs))` insufficient? Write another property preserving each value's occurrence count.

**Exercise 4 — `Integer.MIN_VALUE`.** Find a counterexample for `Math.abs(x)>=0`. Fix the property to hold across the entire Java `int` domain.

**Exercise 5 — Idempotence.** Write a property for a name-normalizing function `normalize`. What must be decided regarding Unicode, locale, and whitespace?

**Exercise 6 — Generating lists.** Design an integer-list generator covering empty, single-element, duplicates, negatives, boundaries, and long lists. Why is sampling uniformly around length 20 inadequate?

**Exercise 7 — Preconditions.** You need to test `min(xs)<=max(xs)`. Write a generator producing only non-empty lists instead of discarding many runs.

**Exercise 8 — Seed.** A PBT fails with a fixed seed. What additional details should be recorded so someone else can reproduce it even after the generator evolves?

**Exercise 9 — Shrinking.** For a sorting implementation that drops duplicates, propose a tiny counterexample and explain why it is better than a 100-element list.

**Exercise 10 — Pure functions.** Write a property verifying a list-transforming function **does not mutate its input**. Why is a shallow snapshot insufficient for mutable element objects?

**Exercise 11 — Monoid.** Write the identity and associativity laws for `BigInteger` addition. Show why subtraction is unsuitable for parallel `reduce`.

**Exercise 12 — Functor.** Write both `map` laws for `List`. What properties should `f`/`g` have so you can reason about the results?

**Exercise 13 — `Optional` Monad.** Check left/right identity and associativity of `Optional.flatMap`. Which branches must the generator produce so tests are not too weak?

**Exercise 14 — Collector.** Why can a counting collector with combiner `(left,right)->left` still pass sequentially? Write a property splitting the list at every cut point.

**Exercise 15 — Metamorphic.** Write a relation for counting even numbers when concatenating two lists, without computing expected counts via a separate algorithm.

**Exercise 16 — Round-trip.** For integer-pair encode/decode, why can `encode(decode("01:2"))=="01:2"` fail even when the parser works properly?

**Exercise 17 — Model-based.** Design a generator of `Push(x)`/`Pop()` command sequences for a stack; describe the model and properties to check after every command.

**Exercise 18 — Validation.** Generate data for `Percentage(0..100)`: separate valid and invalid domains, and add boundary tests `-1,0,100,101`.

**Exercise 19 — Weak property.** Give a buggy implementation that still passes `f(f(x))==x`. Add an independent property that exposes the bug.

**Exercise 20 — Concurrency.** Why does a random seed not guarantee reproducing the same data race? What mechanisms are needed beyond PBT?

### Suggested Answers

1. The first is a single example; the second is a decomposition law over two lists. `int` has overflow under Java's contract while `double` has rounding, so types and semantics must be stated.
2. `reverse(reverse(xs))==xs` and `reverse(xs)[i]==xs[size-1-i]`. `identity(xs)` passes the first law yet fails the positional law on asymmetric lists.
3. A function always returning `[]` is still "sorted." Check `frequency(sort(xs))==frequency(xs)`.
4. `Integer.MIN_VALUE`. Use `Math.abs((long)x)>=0L`, or restrict the domain excluding `MIN_VALUE`.
5. `normalize(normalize(s))==normalize(s)`. Specify `trim`/`strip`, locale, Unicode normalization, and null handling per contract.
6. Combine generators for empty lists, singletons, duplicates, extreme integers, and varying sizes. Concentrating around length 20 misses size-boundary bugs.
7. Use `Arbitraries.integers().list().ofMinSize(1)` with an appropriate max size, or generate a head plus a tail.
8. Seed, shrunk input, test/generator version, size settings, relevant environment/JDK details, and a description of the failing property.
9. `[1,1]` turned into `[1]`. It isolates the dropped-duplicate bug with minimal noise.
10. Copy input before calling and compare afterward; for mutable elements, snapshot nested properties rather than just copying a list of references.
11. `0+a=a+0=a` and `(a+b)+c=a+(b+c)`. Subtraction is non-associative and `0-a!=a`.
12. Identity and composition. Functions should be pure, non-interfering, and independent of mutable state or callback counts.
13. `Optional.of(x).flatMap(f)==f(x)`, `m.flatMap(Optional::of)==m`, and both `flatMap` groupings equal. Generate `Some`/`None` and inputs causing mappers to return both `Some` and `None`.
14. Sequential streams may never call the combiner. Check `fold(left).combine(fold(right))` against `fold(full)` at every cut using fresh accumulators for each half.
15. `countEven(xs++ys)==countEven(xs)+countEven(ys)`, within reasonable lengths to avoid counter overflow.
16. The parser may accept multiple representations of the same value while the encoder canonicalizes to `"1:2"`. Check round-trip at the **value** level or via canonicalization.
17. Generate Push/Pop sequences with a `List` model; after each step compare Pop value, size, and order. Shrink command sequences to find a minimal failing trace.
18. Generate `0..100` and `<0`/`>100` separately; valid inputs construct successfully, invalid inputs throw `IllegalArgumentException`.
19. The identity function passes involution. Add positional relations for `reverse` or business-appropriate output laws.
20. A seed controls only the generator, not CPU/I/O scheduling. Use stress tests, barriers/latches, invariant checks, concurrency testing tools, and proper synchronization.

## 35. Checklist for Building a Trustworthy Property-Based Test Suite

1. **Specification:** Is the property derived from requirements rather than accidentally mirroring implementation code?
2. **Domain:** Are valid, invalid, `null`, empty, and boundary inputs defined?
3. **Independence:** Do multiple laws verify the result from different angles?
4. **Strength:** Could an obviously broken implementation pass the property?
5. **Generators:** Do they cover diverse sizes and structural shapes?
6. **Distribution:** Are boundary values generated intentionally rather than hoping random sampling hits them?
7. **Preconditions:** Are too many samples discarded, or can shrinking produce out-of-domain data?
8. **Shrinking:** Are counterexamples simplified while preserving invariants?
9. **Reproducibility:** Are seeds, concrete inputs, and regression tests saved for discovered bugs?
10. **Arithmetic:** Are `int`/`long` overflow, `double` rounding, precision, and comparators defined?
11. **Purity:** Does the test depend on global state, wall-clock time, unseeded randomness, or real I/O?
12. **Deep immutability:** Are input snapshots sufficient to detect nested object mutation?
13. **Algebraic laws:** Are identity, associativity, commutativity, `map`/`flatMap` checked with accurate semantics?
14. **Models:** Is there a simple reference model or metamorphic relation when exact outputs are hard to compute?
15. **State:** For stateful systems, are command sequences generated and shrunk?
16. **Concurrency:** Are deterministic values separated from scheduling, and are races tested with dedicated tools?
17. **Error behavior:** Do tests check appropriate exceptions/`Result`s instead of treating all errors as empty data?
18. **Coverage:** Do you inspect sample distributions rather than just trial counts and green status?
19. **Maintainability:** Are properties concise, contract-aligned, and decoupled from implementation details?
20. **Limits:** Is PBT understood as a counterexample-finding method rather than an absolute proof?

**Summary:** Property-based testing starts with a **meaningful law**, using generators to search for law-breaking inputs, seeds to replay, and shrinking to simplify counterexamples. Its effectiveness depends on **accurate specs, clear data domains, balanced distributions, and strong properties**—not merely trial counts. In functional programming, immutable data, `map`, `flatMap`, fold laws, and purity form a natural foundation for PBT. Combining PBT with example tests, integration tests, algebraic reasoning, and dedicated concurrency tests uncovers deep bugs while keeping the test suite explainable and maintainable.
