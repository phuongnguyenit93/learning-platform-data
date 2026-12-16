# Property-Based Testing and Data Generation for a Custom Type or Transformation

## 1. What Does This Hands-On Practice Solve?

A function can pass a handful of examples yet still violate **general laws** of a data structure. For instance, you write `map` for a container, test `[1,2,3]`, and see the right result—yet the implementation accidentally mutates the original list, drops the last element on edge inputs, or makes results depend on call order. A string normalizer might handle `" Hello "` properly yet fail when applied twice or when locale changes.

This hands-on exercise teaches testing from the opposite direction: **define contracts and algebraic laws first, build the type or transformation, generate a large variety of valid inputs, uncover counterexamples, and shrink counterexamples to fix the code**. It builds a practical bridge connecting pure functions, immutable data, higher-order functions, composition, Functor/Monad, and property-based testing.

This lesson belongs to the **Hands-On Practice** chapter of `FUNCTIONAL_PROGRAMMING`: mastering functional thinking at the language-model level, analyzing purity and side effects, understanding Functor/Monad, and evaluating trade-offs when applying functional style in software. **There are no special extra notes** for this lesson.

**Expected deliverables from this session:**

1. A `Nel<T>` (*Non-Empty List*) type that can never represent an empty list, supporting `map`, `flatMap`, and `concat`.
2. A runnable standalone Java 17 program with example checks and invariant assertions.
3. A property-based test suite using jqwik: generating valid `Nel<Integer>` instances and verifying Functor, Monad, and concatenation laws.
4. A shrink-candidate generator that never produces an empty `Nel`; understanding why frameworks must keep counterexamples inside the valid domain.
5. A custom `normalizeTags` transformation with its own generator and *metamorphic* properties.
6. A counterexample report covering original input, shrunk input, violated law, reproduction steps, and regression test.

**Technical scope:** Java 17 or later; `java.util.List`, `Function`, and `record` are built into the JDK. jqwik is an **external testing library**, not part of the JDK; jqwik code requires configuring matching dependencies with JUnit Platform in a project. No specific repository is needed to follow the lesson.

> **Practice principle:** Do not start by generating thousands of random numbers hoping to stumble onto a bug. Ask: *"What does my type promise?", "Which laws must its operations obey?", "What is the meaningful domain?", "What invariants must even the smallest counterexample preserve?"*

## 2. Lab Map

~~~text
Define type & invariants
          |
          v
 Implement pure operations
          |
          v
  Write laws / properties
          |
          v
  Generate in-domain inputs
          |
          v
   Run across many samples
          |
          +---- PASS ----> increase diversity + mutation checks
          |
          '---> FAIL ----> shrink counterexample
                              |
                              v
                      add regression test
                              |
                              v
                         fix implementation
~~~

At every step, distinguish **value correctness** from **state/effect correctness**. A `map` returning right values while mutating the source list violates the immutability contract; conversely, an internal local loop building an `ArrayList` and freezing it before returning **can still behave as a pure function externally**.

## 3. Domain Choice: What Invariants Does `NonEmptyList<T>` Have?

We build `Nel<T>` with three rules:

- `values` must not be null.
- `values` must not be empty.
- Individual elements must not be null, preventing semantic ambiguity and permitting `List.copyOf`.

This is a **non-empty list**, not a wrapper around arbitrary lists. Because at least one element always exists, operations like `head` yield deterministic values without needing `Optional<T>`, provided every `Nel` is validly constructed.

~~~text
Nel<Integer>([1, 2, 3])     valid
Nel<String>(["A"])          valid
Nel<Integer>([])            invalid
Nel<String>([null])         invalid
~~~

Invariants must be enforced **at object construction**, not only in tests. If the constructor permits `[]`, every `map`/`flatMap` property can fail simply because the type broke its own promise.

### Why Experiment with a Custom Type?

Java's `List<T>` can be empty. With plain `List`, a `head` method constantly faces missing-element cases. `Nel<T>` narrows the domain, turning "always has a first element" into a type-level contract. This teaches:

- **Smart constructor / invariant:** validating data at the boundary.
- **Immutability:** copying input structures to prevent aliasing.
- **Higher-order functions:** `map` accepting functions while preserving structure.
- **Functor laws:** identity and composition.
- **Monad laws:** left identity, right identity, and associativity for `flatMap`.
- **Semigroup:** `concat` is associative, without an empty identity element inside `Nel`.

We test **each category of laws independently**, instead of conflating all properties into a few example tests.

## 4. Define Transformations Before Writing Code

For `Nel<T>` and pure functions that never return null:

| Operation | Meaning | Domain/result |
| --- | --- | --- |
| `Nel.one(x)` | Create a single-element list | `T -> Nel<T>` |
| `map(f)` | Transform each element, keeping order and size | `Nel<T> -> Nel<U>` |
| `flatMap(f)` | Each element produces another `Nel`; concatenate segments in order | `Nel<T> -> Nel<U>` |
| `concat(other)` | Concatenate two non-empty lists | `Nel<T> × Nel<T> -> Nel<T>` |
| `head()` | Get the first element | `Nel<T> -> T` |
| `size()` | Positive element count | `Nel<T> -> int` |

Example:

~~~text
xs = Nel([1, 2])
xs.map(x -> x * 10)
   = Nel([10, 20])

xs.flatMap(x -> Nel([x, x + 1]))
   = Nel([1, 2, 2, 3])

xs.concat(Nel([3]))
   = Nel([1, 2, 3])
~~~

These definitions include **concrete behavioral requirements**, not merely algebraic laws:

- `map` preserves **length** and **order**.
- `flatMap` preserves **the order of sub-segments** returned by the callback.
- `concat` leaves both operands unmodified.
- No operation ever accidentally returns `Nel([])`.
- Callbacks returning null are rejected by contract rather than silently introducing nulls.

Those requirements yield **additional property tests**. Never assume checking Functor/Monad laws alone proves every desired behavior.

## 5. Self-Contained Java 17 Implementation

Below is a complete JDK-only program. Put the contents in `NonEmptyListLab.java` during your practice; you can run `javac NonEmptyListLab.java` and `java NonEmptyListLab` on JDK 17+. (These commands are learner instructions; they were not executed while authoring this text.)

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public final class NonEmptyListLab {
    private NonEmptyListLab() {}

    public record Nel<T>(List<T> values) {
        public Nel {
            Objects.requireNonNull(values, "values");
            if (values.isEmpty()) {
                throw new IllegalArgumentException(
                        "Nel must contain at least one element");
            }

            // Prevent caller mutation of source list; reject null elements.
            values = List.copyOf(values);
        }

        public static <T> Nel<T> one(T value) {
            return new Nel<>(
                    List.of(Objects.requireNonNull(value))
            );
        }

        public T head() {
            return values.get(0);
        }

        public int size() {
            return values.size();
        }

        public <U> Nel<U> map(
                Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");

            List<U> mapped = new ArrayList<>(values.size());
            for (T value : values) {
                mapped.add(Objects.requireNonNull(
                        mapper.apply(value),
                        "mapper must not return null"
                ));
            }
            return new Nel<>(mapped);
        }

        public <U> Nel<U> flatMap(
                Function<? super T, ? extends Nel<U>> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");

            List<U> flattened = new ArrayList<>();
            for (T value : values) {
                Nel<U> part = Objects.requireNonNull(
                        mapper.apply(value),
                        "flatMap mapper must not return null"
                );
                flattened.addAll(part.values());
            }
            return new Nel<>(flattened);
        }

        public Nel<T> concat(Nel<T> other) {
            Objects.requireNonNull(other, "other");

            List<T> joined = new ArrayList<>(
                    values.size() + other.values.size()
            );
            joined.addAll(values);
            joined.addAll(other.values);
            return new Nel<>(joined);
        }
    }

    // Test helpers must be pure and well-defined on the domain.
    public static Nel<Integer> expand(int x) {
        return new Nel<>(List.of(x, x + 1));
    }

    public static Nel<Integer> doubleOnly(int x) {
        return Nel.one(x * 2);
    }

    static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    public static void main(String[] args) {
        Nel<Integer> xs = new Nel<>(List.of(1, 2, 3));

        check(xs.head() == 1, "head");
        check(xs.size() == 3, "size");
        check(xs.map(x -> x * 2).equals(
                new Nel<>(List.of(2, 4, 6))), "map");

        check(xs.flatMap(NonEmptyListLab::expand).equals(
                new Nel<>(List.of(1, 2, 2, 3, 3, 4))),
                "flatMap preserves order");

        check(xs.concat(Nel.one(4)).equals(
                new Nel<>(List.of(1, 2, 3, 4))),
                "concat");

        check(xs.map(Function.identity()).equals(xs),
                "map identity");

        check(xs.flatMap(Nel::one).equals(xs),
                "flatMap right identity");

        // No aliasing from source list.
        List<Integer> mutable = new ArrayList<>(
                List.of(10, 20));
        Nel<Integer> snapshot = new Nel<>(mutable);
        mutable.add(30);
        check(snapshot.equals(
                new Nel<>(List.of(10, 20))),
                "constructor must create snapshot");

        boolean rejectedEmpty = false;
        try {
            new Nel<Integer>(List.of());
        } catch (IllegalArgumentException expected) {
            rejectedEmpty = true;
        }
        check(rejectedEmpty, "must reject empty list");

        System.out.println("PASS: initial example checks");
    }
}
~~~

### Explaining Design Choices in the Code

- `public record Nel<T>` derives `equals`/`hashCode` from `values`: results compare by **list contents**, not object identity.
- The compact constructor copies with `List.copyOf`: if the caller mutates the source list afterward, `Nel` keeps its original snapshot.
- `map` populates a local list and freezes it through the constructor; the receiver is never mutated.
- `flatMap` requires callbacks to return non-empty `Nel<U>`; concatenating non-empty segments guarantees a non-empty result.
- `concat` returns a new object without mutating either operand's `values`.
- `one(x)` lifts a single value into the container, enabling stating Monad laws.
- `expand` and `doubleOnly` are kept within small integers to prevent `int` overflow; our generator will bound values accordingly.

**Note on deep immutability:** `List.copyOf` freezes the **list structure**, not mutable elements inside it. This lesson tests `Nel<Integer>`, whose `Integer` elements are immutable. If `T` were `StringBuilder` or a stateful object, callers could still mutate element state, preventing pure reasoning across arbitrary operations on `Nel<T>`.

## 6. Design Laws Before Picking Generators

### 6.1. Functor Identity

Mapping the identity function must leave the value unchanged:

\[
\forall xs:\operatorname{Nel}(T),\quad
xs.\operatorname{map}(\mathrm{id})=xs.
\]

In Java:

~~~java
Nel<Integer> xs = new Nel<>(List.of(1, 2, 3));

boolean holds = xs.map(
        java.util.function.Function.identity()
).equals(xs);
~~~

### 6.2. Functor Composition

For two pure functions `f: T -> U` and `g: U -> V`:

\[
xs.\operatorname{map}(f).\operatorname{map}(g)
=
xs.\operatorname{map}(g\circ f).
\]

In Java, `f.andThen(g)` means "apply `f` then `g`":

~~~java
import java.util.function.Function;

Function<Integer, Integer> f = x -> x + 1;
Function<Integer, Integer> g = x -> x * 2;

var left = xs.map(f).map(g);
var right = xs.map(f.andThen(g));

check(left.equals(right), "Functor composition");
~~~

**Assumptions:** callbacks are pure, defined everywhere on the generated domain, and never return null. If `f` reads a clock, `g` uses stateful randomness, or arithmetic overflows when the property assumes non-overflowing integer math, the test measures issues outside container laws.

### 6.3. Monad Left Identity

\[
\operatorname{one}(x).\operatorname{flatMap}(f)=f(x).
\]

~~~java
int x = 5;

var left = Nel.one(x).flatMap(
        NonEmptyListLab::expand);
var right = NonEmptyListLab.expand(x);

check(left.equals(right), "Monad left identity");
~~~

### 6.4. Monad Right Identity

\[
xs.\operatorname{flatMap}(\operatorname{one})=xs.
\]

~~~java
check(xs.flatMap(Nel::one).equals(xs),
        "Monad right identity");
~~~

### 6.5. Monad Associativity

\[
(xs.\operatorname{flatMap}(f)).\operatorname{flatMap}(g)
=
xs.\operatorname{flatMap}(x\mapsto f(x).\operatorname{flatMap}(g)).
\]

~~~java
var left = xs.flatMap(NonEmptyListLab::expand)
        .flatMap(NonEmptyListLab::doubleOnly);

var right = xs.flatMap(x ->
        NonEmptyListLab.expand(x)
                .flatMap(NonEmptyListLab::doubleOnly));

check(left.equals(right), "Monad associativity");
~~~

This law does not permit callbacks to mutate arbitrary state. Monad laws describe **value-composition behavior** when callbacks obey the purity contract.

### 6.6. Associativity of `concat`

\[
(a\mathbin{+\!\!+}b)\mathbin{+\!\!+}c
=
a\mathbin{+\!\!+}(b\mathbin{+\!\!+}c).
\]

~~~java
Nel<Integer> a = Nel.one(1);
Nel<Integer> b = new Nel<>(List.of(2, 3));
Nel<Integer> c = Nel.one(4);

check(a.concat(b).concat(c)
        .equals(a.concat(b.concat(c))),
        "concat associativity");
~~~

`Nel` with `concat` forms a **semigroup** (associative combine), yet has no **empty identity element** inside `Nel`. Thus do not call `Nel` a monoid under concatenation unless a valid in-domain identity exists.

## 7. Abstract Laws Do Not Replace Detailed Operation Specifications

An implementation can pass abstract laws while still violating product requirements. Add direct properties covering **content, size, and immutability**:

| Property | Why it is needed |
| --- | --- |
| `xs.size() >= 1` | Cannot construct an empty Nel |
| `xs.map(f).size() == xs.size()` | `map` must not add or drop elements |
| Element `i` after `map` equals `f(xs[i])` | Verifies exact positions and values |
| `xs.head() == xs.values().get(0)` | `head` matches definition |
| `a.concat(b).size() == a.size() + b.size()` | Concatenation keeps all segments |
| `xs.flatMap(Nel::one).equals(xs)` | Lifting and flattening leaves list intact |
| Two runs with same input/pure callback give same output | Determinism |
| Receiver remains unchanged after `map`/`flatMap` | No observable mutation |

Example checking that **`map` truly applies the function to every element**:

~~~java
Nel<Integer> xs = new Nel<>(List.of(-2, 0, 3));
Nel<Integer> ys = xs.map(x -> x + 10);

for (int i = 0; i < xs.size(); i++) {
    check(ys.values().get(i)
            == xs.values().get(i) + 10,
            "map preserves element at index " + i);
}
~~~

**Never claim a finite suite of properties proves an implementation universally bug-free.** It verifies only the stated laws and tested domains. Designing **strong, independent, meaningful properties** beats running a weak property millions of times.

## 8. Comparing Three Testing Approaches

| Kind | Example | Strengths / limitations |
| --- | --- | --- |
| Example-based | `Nel([1,2]).map(x*2) == Nel([2,4])` | Easy to read, covers only one case |
| Property-based | For all valid `Nel`, `map(id)==id` | Explores diverse inputs, finds counterexamples |
| Mutation testing | Deliberately modify `map` to drop/add elements and verify tests fail | Measures test bug-detection power; does not prove zero bugs |

A complete lab combines all three: **clear examples, general laws, and mutation checks proving tests catch real implementation bugs**.

## 9. Generators Must Produce Valid `Nel` Instances by Construction

Generating an arbitrary `List<Integer>` can yield an empty list. Passing that to the `Nel` constructor throws an exception—which is a **generator bug**, not a counterexample against `map`'s laws.

Generating validly in-domain:

~~~text
integerGenerator:      [-50..50]
list(integerGenerator): length [1..12]
        |
        v
new Nel<>(list)      <-- always has at least one element
        |
        v
property test
~~~

Key principles:

- **Min size = 1**, instead of generating size 0+ and discarding empty lists with `assume`.
- Bound integers tightly so `x+1`, `x*2`, and compositions never overflow `int`.
- Vary list sizes rather than generating mostly singletons.
- Include negatives, zero, positives, and boundary numbers.
- Avoid nullable elements since `Nel` rejects nulls by contract.
- Preserve structural invariants during shrinking.

Generators match the property under test: if testing that the constructor rejects empty lists, **intentionally generate empty lists**, keeping constructor-validation tests separate from Functor-law tests.

## 10. jqwik: Writing Property Tests for `Nel<T>`

Place the code below in `NelProperties.java` in the test source set. It assumes `NonEmptyListLab.java` and `NelProperties.java` share the same package (e.g., default package for practice) and the project configures jqwik 1.x on JUnit Platform. No claim is made about any version being the latest to understand the syntax.

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.List;
import java.util.function.Function;

class NelProperties {

    enum Operation {
        IDENTITY,
        ADD_ONE,
        DOUBLE,
        NEGATE;

        int apply(int x) {
            return switch (this) {
                case IDENTITY -> x;
                case ADD_ONE -> x + 1;
                case DOUBLE -> x * 2;
                case NEGATE -> -x;
            };
        }
    }

    @Provide
    Arbitrary<NonEmptyListLab.Nel<Integer>> validNels() {
        return Arbitraries.integers()
                .between(-50, 50)
                .list()
                .ofMinSize(1)
                .ofMaxSize(12)
                .map(NonEmptyListLab.Nel::new);
    }

    @Provide
    Arbitrary<Integer> smallIntegers() {
        return Arbitraries.integers().between(-50, 50);
    }

    @Provide
    Arbitrary<Operation> operations() {
        return Arbitraries.of(Operation.values());
    }

    private static void check(boolean ok, String law) {
        if (!ok) {
            throw new AssertionError("Law failed: " + law);
        }
    }

    @Property(tries = 250)
    void mapIdentity(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs
    ) {
        var actual = xs.map(Function.identity());
        check(actual.equals(xs), "Functor identity");
    }

    @Property(tries = 250)
    void mapComposition(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs,
            @ForAll("operations") Operation first,
            @ForAll("operations") Operation second
    ) {
        Function<Integer, Integer> f = first::apply;
        Function<Integer, Integer> g = second::apply;

        var left = xs.map(f).map(g);
        var right = xs.map(f.andThen(g));

        check(left.equals(right), "Functor composition");
    }

    @Property(tries = 250)
    void mapPreservesLength(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs
    ) {
        check(xs.map(x -> x + 5).size() == xs.size(),
                "map preserves length");
    }

    @Property(tries = 250)
    void mapTransformsEachElement(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs
    ) {
        var mapped = xs.map(x -> x + 7);

        for (int i = 0; i < xs.size(); i++) {
            check(mapped.values().get(i)
                    == xs.values().get(i) + 7,
                    "map exact at each index");
        }
    }

    @Property(tries = 250)
    void monadLeftIdentity(
            @ForAll("smallIntegers") int x
    ) {
        var left = NonEmptyListLab.Nel.one(x)
                .flatMap(NonEmptyListLab::expand);

        check(left.equals(NonEmptyListLab.expand(x)),
                "Monad left identity");
    }

    @Property(tries = 250)
    void monadRightIdentity(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs
    ) {
        check(xs.flatMap(NonEmptyListLab.Nel::one)
                .equals(xs), "Monad right identity");
    }

    @Property(tries = 250)
    void monadAssociativity(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs
    ) {
        var left = xs.flatMap(NonEmptyListLab::expand)
                .flatMap(NonEmptyListLab::doubleOnly);

        var right = xs.flatMap(x ->
                NonEmptyListLab.expand(x)
                        .flatMap(NonEmptyListLab::doubleOnly));

        check(left.equals(right), "Monad associativity");
    }

    @Property(tries = 250)
    void concatAssociativity(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> a,
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> b,
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> c
    ) {
        var left = a.concat(b).concat(c);
        var right = a.concat(b.concat(c));

        check(left.equals(right), "concat associativity");
    }

    @Property(tries = 250)
    void concatenationLength(
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> a,
            @ForAll("validNels") NonEmptyListLab.Nel<Integer> b
    ) {
        check(a.concat(b).size() == a.size() + b.size(),
                "concat preserves total size");
    }
}
~~~

### Notes on the Generator

- `Arbitraries.integers().between(-50,50)` creates a bounded numeric domain.
- `list().ofMinSize(1).ofMaxSize(12)` **constructs valid structure** upfront.
- `map(Nel::new)` instantiates the custom value object, still checked by its constructor.
- `operations()` provides a **finite family of functions**. Generating distinct callbacks exercises varied compositions rather than one hard-coded pair `f`/`g`.
- `Operation.apply` never throws or reads external state on the chosen domain.
- Projects can raise `tries`, though 250 samples do not constitute proof over all `Nel`s.

**On jqwik shrinking:** shrinking effectiveness and candidate order depend on how an `Arbitrary` is constructed and the library version. Specifying a minimum-size list arbitrary lets the framework stay within valid sizes, yet **never assume a framework guarantees finding a globally minimal counterexample**. For complex custom generators, verify that invariants hold during shrinking too.

## 11. Testing the Generator Itself and the Valid Domain

Before trusting a property test, verify that **generated samples stay in-domain**. If a generator accidentally builds `Nel([])`, a constructor exception does not prove `map` or `flatMap` broken; it proves the generator violated invariants.

Add this method to `NelProperties` from section 10:

~~~java
@Property(tries = 250)
void generatorRespectsInvariant(
        @ForAll("validNels") NonEmptyListLab.Nel<Integer> xs
) {
    check(xs.size() >= 1, "Nel must not be empty");
    check(xs.size() <= 12, "Length exceeded generator bound");

    for (Integer value : xs.values()) {
        check(value != null, "No null elements");
        check(value >= -50 && value <= 50,
                "Integer outside generator bounds");
    }
}
~~~

Testing that the constructor **rejects empty inputs** is a separate case:

~~~java
boolean rejected = false;
try {
    new NonEmptyListLab.Nel<Integer>(List.of());
} catch (IllegalArgumentException expected) {
    rejected = true;
}
if (!rejected) {
    throw new AssertionError("Nel must reject []");
}
~~~

Generators for **Functor/Monad laws** emit only valid `Nel` instances; tests for **constructor validation** intentionally supply `null`, empty lists, or lists containing nulls. Mixing those two goals yields meaningless failure reports.

### Why Generate Valid Inputs Directly Instead of Filtering?

When needing lists of length at least 1, use `.ofMinSize(1)`. Generating lengths `0..N` and filtering `!isEmpty` wastes discarded samples and can force the shrinker through out-of-domain candidates. For constrained relationships like `start <= end`, generate `start` and `duration >= 0`, then compute `end = start + duration` without overflow; the principle is **generate by construction**.

## 12. Designing a Shrinker That Emits Only Valid `Nel` Candidates

When a property fails on `Nel([17,-4,0,9])`, we want to shrink toward `Nel([0])` or another failing singleton. Yet it must **never** yield `Nel([])`: that breaks the type contract and is no longer a valid property input.

Basic shrink moves:

1. **Shrink structure:** remove an element only when at least two elements remain.
2. **Shrink magnitude:** move `int` values closer to 0.
3. **Avoid emitting the input itself:** skip redundant checks.
4. **Stay deterministic:** given identical input, produce the exact same candidate sequence.

Illustration of a function that **proposes candidates**, before checking which candidates still fail:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

static List<NonEmptyListLab.Nel<Integer>> shrinkCandidates(
        NonEmptyListLab.Nel<Integer> input
) {
    List<Integer> values = input.values();
    Set<NonEmptyListLab.Nel<Integer>> candidates =
            new LinkedHashSet<>();

    if (values.size() > 1) {
        for (int i = 0; i < values.size(); i++) {
            List<Integer> copy = new ArrayList<>(values);
            copy.remove(i);
            candidates.add(
                    new NonEmptyListLab.Nel<>(copy));
        }
    }

    for (int i = 0; i < values.size(); i++) {
        int value = values.get(i);
        if (value == 0) {
            continue;
        }

        List<Integer> half = new ArrayList<>(values);
        half.set(i, value / 2);
        candidates.add(
                new NonEmptyListLab.Nel<>(half));

        List<Integer> zero = new ArrayList<>(values);
        zero.set(i, 0);
        candidates.add(
                new NonEmptyListLab.Nel<>(zero));
    }

    candidates.remove(input);
    return List.copyOf(candidates);
}
~~~

This is a **static method** intended to sit inside `NelShrinkingDemo` in section 13; imports are used there as well.

Invariants to verify for every candidate:

- `candidate.size() >= 1`.
- Contains no `null`.
- Never mutates `input`.
- Never returns `input` itself as a candidate.
- Complexity strictly decreases under the shrinker's ordering metric.
- When accepting a candidate as the new counterexample, **the property must still fail**.

The sole element in `Nel([100])` cannot be deleted, yet 100 can shrink to 50, 1, or 0. Conversely, `Nel([0,1])` can drop one element to become a singleton.

**Framework note:** writing `shrinkCandidates` above **does not automatically hook into jqwik**. jqwik uses shrinking tied to `Arbitrary`; deep customization requires that version's specific APIs. Here we build it manually to examine invariant preservation, not to claim replacement of library shrinkers.

## 13. Proving Tests Catch Bugs Using an Intentionally Broken `map`

Suppose a developer invokes the mapper **twice on each element**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

// INTENTIONALLY BROKEN, for mutation testing:
static NonEmptyListLab.Nel<Integer> badMapTwice(
        NonEmptyListLab.Nel<Integer> xs,
        Function<Integer, Integer> f
) {
    List<Integer> output = new ArrayList<>();

    for (int value : xs.values()) {
        output.add(f.apply(f.apply(value))); // BUG.
    }

    return new NonEmptyListLab.Nel<>(output);
}
~~~

This **passes the identity law** for `id` because `id(id(x)) = x`. That demonstrates why **one satisfied law cannot protect every rule**.

However, the composition law catches the defect. Pick:

\[
f(x)=x+1,\qquad g(x)=2x.
\]

With `xs = Nel([0])`:

~~~text
badMapTwice(badMapTwice([0], f), g)
  f(f(0)) = 2
  g(g(2)) = 8
  => Nel([8])

badMapTwice([0], f.andThen(g))
  h(x) = 2(x+1)
  h(h(0)) = h(2) = 6
  => Nel([6])

Nel([8]) != Nel([6])
~~~

This is a **tiny counterexample**: one element equal to 0. To find it automatically starting from a longer list, add a failure predicate and a greedy shrink loop.

~~~java
import java.util.function.Function;

static boolean compositionFails(
        NonEmptyListLab.Nel<Integer> xs
) {
    Function<Integer, Integer> f = x -> x + 1;
    Function<Integer, Integer> g = x -> x * 2;

    var left = badMapTwice(
            badMapTwice(xs, f), g);

    var right = badMapTwice(
            xs, f.andThen(g));

    return !left.equals(right);
}

static long magnitude(
        NonEmptyListLab.Nel<Integer> xs
) {
    long result = 0L;
    for (int value : xs.values()) {
        result += Math.abs((long) value);
    }
    return result;
}

static boolean simpler(
        NonEmptyListLab.Nel<Integer> a,
        NonEmptyListLab.Nel<Integer> b
) {
    if (a.size() != b.size()) {
        return a.size() < b.size();
    }
    return magnitude(a) < magnitude(b);
}

static NonEmptyListLab.Nel<Integer> shrinkFailure(
        NonEmptyListLab.Nel<Integer> original
) {
    if (!compositionFails(original)) {
        throw new IllegalArgumentException(
                "Original input does not trigger failure");
    }

    var current = original;

    while (true) {
        NonEmptyListLab.Nel<Integer> next = null;

        for (var candidate : shrinkCandidates(current)) {
            if (simpler(candidate, current)
                    && compositionFails(candidate)) {
                next = candidate;
                break;
            }
        }

        if (next == null) {
            return current;
        }

        current = next;
    }
}
~~~

These static helpers and imports belong together inside `NelShrinkingDemo`; method bodies are plain Java 17. Example invocation:

~~~java
var original = new NonEmptyListLab.Nel<>(
        List.of(17, -4, 0, 9)
);
var minimal = shrinkFailure(original);

System.out.println("Before: " + original);
System.out.println("After:  " + minimal);
~~~

**What is guaranteed:** each iteration accepts only a **strictly simpler** candidate under the ordering "fewer elements first, then smaller sum of absolute values", so on this finite practice domain shrinking always terminates without cycling. At every step, the candidate must still violate the composition law.

**What is not guaranteed:** this is *greedy local shrinking*, not a global minimal-counterexample solver. It does not drop multi-element blocks at once, explore every reduction path, or handle non-determinism from side effects or concurrency.

### Packaging into a Runnable Class

`shrinkCandidates`, `badMapTwice`, `compositionFails`, `magnitude`, `simpler`, and `shrinkFailure` in sections 12–13 are `static` methods. To compile as a file, place them **inside**:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Function;

public final class NelShrinkingDemo {
    private NelShrinkingDemo() {}

    // Copy the static methods from sections 12–13 here.

    public static void main(String[] args) {
        var xs = new NonEmptyListLab.Nel<>(
                List.of(17, -4, 0, 9)
        );

        System.out.println(shrinkFailure(xs));
    }
}
~~~

This skeleton shows **where the provided helpers belong**, rather than compiling standalone before you copy the helpers in. `NonEmptyListLab.java` from section 5 must reside in the same package.

## 14. Mutation Testing: Checking Test-Suite Detection Power

A test suite must not only pass on the right implementation; it must **fail when a meaningful contract invariant is deliberately broken**.

| Deliberate mutation | Property likely to catch it |
| --- | --- |
| `map` drops last element | Size preservation; per-element oracle |
| `map` reverses order | Identity or index-based oracle |
| `map` calls callback twice | Composition with non-commuting functions |
| `map` deduplicates elements | Size; inputs with repeated elements |
| `flatMap` drops a sub-segment | Right identity; length/order checks |
| `flatMap` reverses segment concatenation | Right identity; composition/associativity |
| `concat` discards right operand | Size and direct example checks |
| `concat` interleaves two lists | Order checks; may break associativity |
| Constructor retains caller's mutable `List` | Defensive-copying test |
| Shrinker emits empty list | Candidate invariant check |

Some mutations can **survive** even when abstract laws pass. For example, testing only `map` identity fails to catch double-application bugs. Combining **algebraic laws, spec properties, and concrete examples** is stronger than any single group alone.

Never delete a valid property just to turn tests green. If a contract-breaking mutation slips past your suite, strengthen the generator/oracle or add the missing property.

## 15. Generate Functions Too, Not Just Data

Generating thousands of `xs` while always testing `f=id` and `g=id` leaves composition tests weak. Draw pure functions from a **finite transformation family**:

~~~text
IDENTITY : x -> x
ADD_ONE  : x -> x + 1
DOUBLE   : x -> x * 2
NEGATE   : x -> -x
~~~

That is why `NelProperties` in section 10 defines `operations()` and draws two independent `Operation` values. Pairing `ADD_ONE` and `DOUBLE` catches many ordering and repeated-application bugs.

Generated callbacks must:

1. Read no global state, clock, RNG, or I/O.
2. Never mutate input values.
3. Never return `null` when `Nel` forbids null.
4. Terminate on every in-domain input.
5. Not throw exceptions or overflow outside the property's scope.

To test callbacks that **deliberately throw or return null**, write a **separate error-contract test group**; never use invalid callbacks to claim Functor/Monad laws fail when those laws assume total functions over the domain.

## 16. Choosing Generator Distributions That Catch Bugs

Even a generator yielding strictly valid `Nel` instances performs poorly if it emits mostly singletons containing 0. Helpful sample categories include:

| Input category | Why needed |
| --- | --- |
| Singletons | Verify `head`, base cases, single-element shrinking |
| Two-element lists | Catch order reversal or dropped-element bugs |
| Lists near max size | Exercise `flatMap` concatenating multiple segments |
| Zero values | Catch special bugs around neutral arithmetic values |
| Mixed negatives/positives | Expose sign-handling bugs in callbacks |
| Repeated identical elements | Catch accidental `distinct` mutations |
| Symmetric data | Expose weak properties on cases that mask order swaps |
| Boundary values -50, 50 | Ensure domain endpoints are exercised |

A fixed test catching "map accidentally deduplicated":

~~~java
var repeated = new NonEmptyListLab.Nel<>(
        List.of(1, 1, 1)
);

var mapped = repeated.map(x -> x + 10);

if (!mapped.equals(
        new NonEmptyListLab.Nel<>(
                List.of(11, 11, 11)))) {
    throw new AssertionError(
            "map must not deduplicate elements");
}
~~~

If sample statistics show a generator rarely hits duplicates, add explicit examples or a duplicate-rich generator rather than blindly cranking up `tries`. Property-based libraries often provide **sample classification/statistics collection**; use the library's version-appropriate mechanism instead of guessing coverage from trial counts.

### Purity Aids Reproducibility

With immutable `Nel<Integer>` and pure callbacks, identical inputs and callbacks yield identical outputs. When a property "flaps", inspect first:

- Shared mutable state.
- Clocks, random generators, or config read implicitly.
- Parallel test runners mutating shared collections.
- Side effects inside mappers.
- Input mutation after construction.

Not every flaky failure stems from a bug in the data type; test harnesses and environments can introduce non-determinism too.

## 17. Second Lab: Build Your Own Data Transformation

In everyday practice, not every problem calls for defining a custom Functor/Monad. A familiar operation like **normalizing search tags** can also be tested rigorously with strong properties.

Define:

\[
N:\operatorname{List(String)}
\rightarrow\operatorname{List(String)}.
\]

**Contract of `normalizeTags` in this exercise:**

1. Trim leading/trailing whitespace via `String.strip()`.
2. Lowercase using `Locale.ROOT`.
3. Drop empty strings after stripping.
4. Deduplicate normalized tags, **keeping the first occurrence**.
5. Preserve relative order of retained tags.
6. Do not mutate the source list.
7. Return a list unmodifiable through the API.
8. Input list and all elements must be non-null; this defines the **valid domain**.

Example:

~~~text
[" Java ", "java", "FP", "", " fp ", "Stream"]
                  |
                  v
           ["java", "fp", "stream"]
~~~

Explicitly passing `Locale.ROOT` avoids reading the process default locale—a **hidden dependency** commonly overlooked in normalization code. Still, `String.toLowerCase(Locale.ROOT)` is not full Unicode normalization or language-aware case folding for every script; treat it as the **chosen contract** for this lab.

## 18. Implementing `normalizeTags` in Java 17

Save as `TagNormalization.java`:

~~~java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class TagNormalization {
    private TagNormalization() {}

    public static List<String> normalize(
            List<String> rawTags
    ) {
        Objects.requireNonNull(rawTags, "rawTags");

        return rawTags.stream()
                .map(tag -> Objects.requireNonNull(
                        tag, "tag"))
                .map(String::strip)
                .map(tag -> tag.toLowerCase(Locale.ROOT))
                .filter(tag -> !tag.isEmpty())
                .distinct()
                .toList();
    }

    public static void main(String[] args) {
        List<String> input = List.of(
                " Java ", "java", "FP",
                "", " fp ", "Stream"
        );

        System.out.println(normalize(input));
        // [java, fp, stream]
    }
}
~~~

Because the stream starts from an ordered `List`, `distinct()` keeps the first occurrence of each tag. Java 17's `Stream.toList()` returns an API-unmodifiable list without mutating the source list.

**Reasoning assumptions:** `String` is immutable; callers do not concurrently mutate `rawTags` while the stream executes; runtime Java/Unicode rules remain constant. If byte-for-byte identical behavior across runtime upgrades is required, specify both the algorithm and Unicode version. This lab restricts generated inputs to ASCII tags to verify the stated rules cleanly.

## 19. Laws for the Normalization Transformation

We can construct a suite of properties without needing to precompute entire expected lists.

### Idempotence

Normalizing twice equals normalizing once:

\[
N(N(xs))=N(xs).
\]

### Output Invariant

Every element in `N(xs)` is:

- Non-empty.
- Free of leading/trailing whitespace per `strip`.
- Lowercased under `Locale.ROOT`.
- Unique (no duplicate tags).
- Total count does not exceed source length.

### Combining Relation (*Metamorphic Relation*)

Concatenating two lists and normalizing equals normalizing each separately, concatenating, and normalizing again:

\[
N(xs\mathbin{+\!\!+}ys)=
N(N(xs)\mathbin{+\!\!+}N(ys)).
\]

**Never** assert `N(xs ++ ys) == N(xs) ++ N(ys)`, because the two lists can share tags that must be deduplicated **after** joining.

### Order Preservation and Concrete Oracle

When a tag appears multiple times, `normalize` retains **the first appearance in order**. That strong requirement calls for an explicit example test or an independent loop oracle:

~~~java
List<String> sample = List.of(
        " Java ", "java", " FP ", "fp", "A"
);

List<String> expected = List.of(
        "java", "fp", "a"
);

if (!TagNormalization.normalize(sample).equals(expected)) {
    throw new AssertionError(
            "Normalization violated specification");
}
~~~

An implementation **always returning an empty list** still satisfies idempotence, no-blanks, uniqueness, and some concatenation relations. The `sample -> expected` test catches such trivial bugs—which is why we never rely solely on abstract laws.

## 20. Generating Tags and Testing with jqwik

Start with a generator drawing from a small vocabulary containing **empty strings, whitespace, uppercase, lowercase, and post-normalization duplicates**.

Place in `TagNormalizationProperties.java` in the test source set:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.stream.Stream;

class TagNormalizationProperties {

    @Provide
    Arbitrary<List<String>> tags() {
        return Arbitraries.of(
                "", " ", "A", " a ",
                "B", "b", " C ", "c",
                "FP", " fp ", "-", " -- "
        )
                .list()
                .ofMinSize(0)
                .ofMaxSize(20);
    }

    private static void check(boolean condition, String law) {
        if (!condition) {
            throw new AssertionError(
                    "Property failed: " + law);
        }
    }

    @Property(tries = 250)
    void idempotence(
            @ForAll("tags") List<String> xs
    ) {
        List<String> once = TagNormalization.normalize(xs);
        List<String> twice = TagNormalization.normalize(once);

        check(once.equals(twice), "idempotence");
    }

    @Property(tries = 250)
    void normalizedOutput(
            @ForAll("tags") List<String> xs
    ) {
        List<String> out = TagNormalization.normalize(xs);

        for (String tag : out) {
            check(!tag.isEmpty(), "no empty tags");
            check(tag.equals(tag.strip()), "stripped");
            check(tag.equals(
                    tag.toLowerCase(Locale.ROOT)),
                    "lowercased");
        }

        Set<String> unique = new HashSet<>(out);
        check(unique.size() == out.size(),
                "no duplicates");
        check(out.size() <= xs.size(),
                "no invented tags");
    }

    @Property(tries = 250)
    void concatenationRelation(
            @ForAll("tags") List<String> xs,
            @ForAll("tags") List<String> ys
    ) {
        List<String> joined = Stream.concat(
                xs.stream(), ys.stream()
        ).toList();

        List<String> parts = Stream.concat(
                TagNormalization.normalize(xs).stream(),
                TagNormalization.normalize(ys).stream()
        ).toList();

        check(
                TagNormalization.normalize(joined)
                        .equals(TagNormalization.normalize(parts)),
                "normalize + concat"
        );
    }
}
~~~

### What This Generator Tests and Does Not Test

The compact vocabulary increases chances of generating:

- Empty and whitespace-only strings.
- The same tag appearing repeatedly.
- One tag formatted in differing cases or padding.
- Empty lists and multi-element lists.

It does **not** deeply exercise Unicode cases such as combining marks, surrogate pairs, or locale-specific case folding. If those are product requirements, build a **dedicated Unicode generator and specification** instead of extrapolating from ASCII tests.

For `TagNormalization`, an empty list **is a valid input** (unlike `Nel`), so `ofMinSize(0)` is deliberate. Shrinking can reduce length all the way to 0, retaining a candidate only when the property **still fails**.

## 21. Shrinking Transformations: Preserving the Failure Condition

Suppose a buggy implementation deduplicates **before** lowercasing:

~~~java
import java.util.List;
import java.util.Locale;

static List<String> wrongNormalize(List<String> tags) {
    return tags.stream()
            .distinct() // Bug: "A" and "a" still differ here.
            .map(String::strip)
            .map(s -> s.toLowerCase(Locale.ROOT))
            .filter(s -> !s.isEmpty())
            .toList();
}
~~~

Given:

~~~text
Input          : ["A", "a"]
Expected       : ["a"]
WrongNormalize : ["a", "a"]
~~~

Shrinking must preserve at least **two elements that differ before normalization yet collide afterward**. Dropping down to `["A"]` makes the bug disappear, so it is no longer a counterexample.

This shows why **"shorter sample" does not automatically mean "counterexample"**. Never accept a candidate solely because it shrunk in size; always rerun the property.

A strong property catching the bug:

~~~java
List<String> input = List.of("A", "a");
List<String> result = wrongNormalize(input);

if (new java.util.HashSet<>(result).size()
        == result.size()) {
    throw new AssertionError(
            "Intentionally broken example no longer fails");
}

// Correct: tests on the real implementation must assert
// Set.size == result.size to verify uniqueness.
~~~

Never ship `wrongNormalize` in production; it is purely an **illustrative mutation**. When parsers or normalizers handle sensitive user data, ensure shrunk counterexamples logged in test reports do not leak raw secrets unintentionally.

## 22. Seeds, Replay, and Regression Tests

A property-based testing framework might report:

~~~text
Property:  mapComposition
Seed:      <seed reported by the chosen framework>
Original:  Nel([17, -4, 0, 9])
Reduced:   Nel([0])
Left:      Nel([8])
Right:     Nel([6])
~~~

This is an **illustrative report template**, not actual captured output from a specific jqwik version. Upon finding a bug:

1. Record **property name, seed/replay info, framework version, generator parameters**.
2. Save the **original input** if helpful for context.
3. Save the **shrunk input** along with actual/expected or both sides of the law.
4. Confirm the failure reproduces reliably on the shrunk sample alone.
5. Fix the implementation; keep the property unchanged if the law is right.
6. Add a **pinned regression test** from the shrunk sample.
7. Re-run the entire property and example test suites.

Regression example from `badMapTwice`, after fixing `Nel.map`:

~~~java
import java.util.List;
import java.util.function.Function;

var xs = new NonEmptyListLab.Nel<>(List.of(0));
Function<Integer, Integer> f = x -> x + 1;
Function<Integer, Integer> g = x -> x * 2;

var left = xs.map(f).map(g);
var right = xs.map(f.andThen(g));

if (!left.equals(right)) {
    throw new AssertionError(
            "Regression: map composition on Nel([0])");
}
~~~

**Seeds do not replace pinned regression inputs.** Across library upgrades, generator tweaks, shrink changes, or test reordering, the same seed can generate different inputs. A pinned test on `Nel([0])` permanently guards the known bug, while generators continue hunting for new ones.

## 23. What Can You Practice Without a PBT Library?

If jqwik is not yet configured, `NonEmptyListLab.java` from section 5 already runs initial example checks. You can also write a **`Random(seed)` harness** to generate many inputs.

Save in `SeededNelChecks.java`, in the same package as `NonEmptyListLab`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.function.Function;

public final class SeededNelChecks {
    private SeededNelChecks() {}

    static NonEmptyListLab.Nel<Integer> generate(
            Random random
    ) {
        int size = 1 + random.nextInt(12);
        List<Integer> values = new ArrayList<>();

        for (int i = 0; i < size; i++) {
            values.add(random.nextInt(101) - 50);
        }

        return new NonEmptyListLab.Nel<>(values);
    }

    static void checkLaws(
            NonEmptyListLab.Nel<Integer> xs
    ) {
        Function<Integer, Integer> f = x -> x + 1;
        Function<Integer, Integer> g = x -> x * 2;

        if (!xs.map(Function.identity()).equals(xs)) {
            throw new AssertionError("map identity");
        }

        if (!xs.map(f).map(g)
                .equals(xs.map(f.andThen(g)))) {
            throw new AssertionError("map composition");
        }

        if (!xs.flatMap(NonEmptyListLab.Nel::one)
                .equals(xs)) {
            throw new AssertionError(
                    "flatMap right identity");
        }

        if (!xs.flatMap(NonEmptyListLab::expand)
                .flatMap(NonEmptyListLab::doubleOnly)
                .equals(xs.flatMap(x ->
                        NonEmptyListLab.expand(x)
                                .flatMap(
                                        NonEmptyListLab::doubleOnly)))) {
            throw new AssertionError(
                    "flatMap associativity");
        }
    }

    public static void main(String[] args) {
        long seed = 20261207L;
        Random random = new Random(seed);

        for (int trial = 0; trial < 1000; trial++) {
            var xs = generate(random);

            try {
                checkLaws(xs);
            } catch (AssertionError failure) {
                throw new AssertionError(
                        "seed=" + seed
                                + ", trial=" + trial
                                + ", xs=" + xs,
                        failure
                );
            }
        }

        System.out.println("PASS: 1000 generated samples");
    }
}
~~~

Limitations of this simple harness:

- It **does not shrink automatically**; when failing, invoke the shrink helpers from sections 12–13 or minimize manually.
- The generator draws a simple uniform distribution and does not report category statistics.
- Callback functions are fixed rather than varied like in `NelProperties`.
- Seeds replay **the exact sequence** only when generation algorithm, version, and call order remain unchanged; they do not replace pinned regression tests.
- 1,000 samples are finite and do not prove the entire domain.

Building a small harness first builds intuition for property testing **before relying on frameworks**. In tool-equipped projects, jqwik eliminates harness boilerplate and supplies dedicated generation, shrinking, and reporting.

## 24. When Tests Fail Even Though the Container Code Is Right

When a property fails, `Nel.map` is not always at fault. Inspect **the law statement and domain preconditions** as well.

### 24.1. Callbacks with Side Effects

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger calls = new AtomicInteger();

Function<Integer, Integer> stateful = x ->
        x + calls.incrementAndGet();
~~~

Testing `map` composition with `stateful` can fail because call counts differ, even when `map` works flawlessly on **pure callbacks**. Functor/Monad laws in this lab apply to pure functions over the domain.

A counting callback **can be useful** as a test fixture verifying `map` invokes its mapper once per element, yet that is an **execution/call-count test**, not a valid precondition for pure algebraic laws.

### 24.2. Functions with Narrower Domains

~~~java
Function<Integer, Integer> reciprocal =
        x -> 100 / x;
~~~

If the generator emits `x=0`, the callback throws `ArithmeticException`. That is an **out-of-domain call** to `reciprocal`, not proof that `Nel.map` is broken. Either exclude 0 from the generator or write a dedicated test checking how `map` propagates exceptions.

### 24.3. Nulls and Mutable Nested Structures

`Nel` forbids null; mappers returning null are rejected. Do not expect `map` laws to hold for contract-breaking callbacks. For `Nel<List<Integer>>`, only the outer list held by the record is copied; inner items remain mutable—deep immutability is required to reason safely over the whole object graph.

### 24.4. Arithmetic Overflow

`x+1` and `x*2` on `int` carry Java's 32-bit wraparound semantics. If a property relies on **non-overflowing integer math**, bound generated inputs or use `Math.addExact`/`Math.multiplyExact` and test overflow as its own contract.

**Never weaken a sound law to mask an overly broad generator or invalid callback.** Refine the domain explicitly and test each concern cleanly.

## 25. Extending Practice to Result/Either or State

`Nel` introduces Functor/Monad in a simple container. In real applications, consider a **sum type** for errors and values:

~~~java
sealed interface Outcome<T, E>
        permits Success, Failure {}

record Success<T, E>(T value)
        implements Outcome<T, E> {}

record Failure<T, E>(E error)
        implements Outcome<T, E> {}
~~~

An extension lab defines `map` and `flatMap` on `Outcome` and checks:

- `map(identity, outcome) == outcome`.
- `map(g, map(f, outcome)) == map(g∘f, outcome)`.
- For `Failure`, `map` and `flatMap` must **preserve the error** without invoking success callbacks.
- Monad laws hold for `success(x)` and fallible computations under the defined semantics.
- Generators must produce **both Success and Failure**, not only the happy path.
- Shrinkers must keep error payloads within valid diagnostic domains without dropping crucial error codes.

When choosing **`State<S,A>`** to model pure state transitions, properties must check **both the value and the final state**, not only the returned value. When modeling side effects, comparing only `value` can miss state-transition bugs.

For any type, the first step is always **writing the contract and equality criteria** before generating data.

## 26. Trade-offs Between Property Laws and Concrete Business Examples

Criteria to weigh when picking a testing strategy:

| Question | Favor property laws when | Favor concrete examples when |
| --- | --- | --- |
| Clear algebraic structure? | Map/flatMap/concat, fold, normalization | Calculations governed by a few enumerated rules |
| Many inputs follow uniform rules? | Generate broad domains, check invariants | Hard legal boundaries or fixed contracts |
| Lack a full reference oracle? | Metamorphic relations, composition laws | Golden outputs for representative samples |
| Need compact bug explanations? | Counterexample shrinking | Known small regression inputs |
| Complex side effects present? | Verify pure core decisions | Integration tests for I/O and transactions |
| Measuring bug detection? | Multiple independent laws + diverse generators | Targeted mutation cases and hand-picked oracles |

Property-based testing has real costs:

- Writing domain-accurate generators.
- Designing shrinkers for tricky structures.
- Formulating sufficiently strong laws.
- Managing test-suite execution time.
- Ensuring test reproducibility.

Do not invent an elaborate custom DSL for every tiny helper. For simple logic, a handful of example tests plus one idempotence property may be the right investment.

## 27. Staged Practice Roadmap

### Stage A — Build the Type and Basic Checks

- Create `NonEmptyListLab.java`.
- Test creating `Nel` with an empty list, and with a mutable list modified afterward.
- Test `map`, `flatMap`, and `concat` on concrete examples.
- Confirm `Nel` outputs are non-empty and sources remain unchanged.

**Pass criterion:** the program prints `PASS` and invalid inputs are rejected per contract.

### Stage B — Write and Execute Laws

- Write Functor identity and composition checks.
- Write Monad left/right identity and associativity checks.
- Write `concat` associativity.
- Add size-preservation and per-element mapping properties.

**Pass criterion:** laws are clearly named, compared by value equality, and use zero side-effecting callbacks.

### Stage C — Generate Diverse Valid Values

- Implement `validNels()` with min size 1.
- Bound numbers to stay clear of unrelated overflow.
- Sample varied pure transformations, not only identity.
- Verify generation hits singletons, longer lists, and repeated elements.

**Pass criterion:** the generator never emits invariant-breaking values, and properties pass across diverse samples.

### Stage D — Find and Shrink Failures

- Swap valid `map` for `badMapTwice` in an isolated test.
- Observe identity passing while composition fails.
- Run `shrinkCandidates` and `shrinkFailure` to minimize down to a singleton.
- Record both sides of the law, input, and root cause.
- Fix the implementation and add a pinned regression test.

**Pass criterion:** learners can explain why `Nel([0])` is a valid counterexample whereas `Nel([])` is invalid.

### Stage E — Apply to a Data Transformation

- Write `TagNormalization.normalize`.
- Check golden example, idempotence, no blanks, uniqueness, and concatenation relation.
- Deliberately test `wrongNormalize` to observe failure on `["A","a"]`.
- Expand generators to complex inputs once explicit specs exist.

**Pass criterion:** catches both duplicate-case bugs and trivial always-empty implementations without confusing weak laws for full specifications.

## 28. Self-Assessment Rubric

| Criterion | Meets expectations if |
| --- | --- |
| **Data domain** | `Nel` invariant is explicit; constructor rejects empty/null lists |
| **Immutability** | Source never mutated; defensive-copying test included |
| **Functor laws** | Identity + composition tested across varied inputs/callbacks |
| **Monad laws** | Left/right identity + associativity stated and verified |
| **`concat` operation** | Distinguishes associativity from having an empty identity |
| **Generator** | Builds valid values directly with diverse lengths/numbers |
| **Shrinker** | Every candidate remains non-empty and must still fail the property |
| **Detection power** | Catches double-mapping and order-reversal mutations |
| **Normalizer** | Idempotence, output invariants, ordering, and golden example checked |
| **Reproducibility** | Records seed (if random), shrunk input, and pinned regression test |
| **Report** | Clearly states law, input, expected vs actual sides, and root cause |
| **Effect boundary** | No clock/random/global reads inside law-tested functions |

Evaluate work by **clarity of contracts and counterexamples**, not line counts or trial counts. A small generator catching real bugs beats 10,000 redundant samples.

## 29. Applied Exercises

**Exercise 1 — Type invariant.** Why is `Nel([])` invalid? Which methods of `Nel` rely on that invariant?

**Exercise 2 — Defensive copy.** Construct a `Nel` from an `ArrayList`, then append to the original list. Why must `Nel` stay unchanged? Does `List.copyOf` perform a deep copy?

**Exercise 3 — `map` identity.** On `Nel([-1,0,1])`, test `map(identity)==xs`. Why can this test miss a double-application mapper bug?

**Exercise 4 — `map` composition.** Pick `f(x)=x+1` and `g(x)=2x`. Verify both sides across multiple `Nel` values; explain what `f.andThen(g)` expresses.

**Exercise 5 — `map` length.** Write a property ensuring `map` preserves element count, including lists with duplicate numbers.

**Exercise 6 — `map` oracle.** For every valid index `i`, assert the `i`-th element after `map(f)` equals `f` applied to the `i`-th source element.

**Exercise 7 — Left identity.** Test `Nel.one(x).flatMap(expand)==expand(x)` across small integers.

**Exercise 8 — Right identity.** Why does `xs.flatMap(Nel::one)==xs` hold? What broken implementation would fail it?

**Exercise 9 — Associativity.** Write both sides of Monad associativity using `expand` and `doubleOnly`. Why do we need matched domains and pure callbacks?

**Exercise 10 — Semigroup.** Demonstrate via example that `concat` is associative. Does `Nel([])` exist as an identity? Why or why not?

**Exercise 11 — Generator.** Write a jqwik `Arbitrary` generating `Nel<Integer>` of lengths 1..12 and values -50..50. Why avoid generating empty lists and filtering?

**Exercise 12 — Generating callbacks.** Propose four pure functions for testing composition and explain which pair easily exposes order bugs.

**Exercise 13 — Double-mapping bug.** Compute both composition sides for `badMapTwice(Nel([0]))` with `f=x+1` and `g=2x`. Why does identity still pass?

**Exercise 14 — Shrinking.** From `Nel([17,-4,0,9])`, propose three valid shrink candidates. Why is `Nel([])` forbidden?

**Exercise 15 — Simplicity metric.** Compare `Nel([100])` and `Nel([1])` by length and sum of absolute values. Define a tie-breaking order for a shrinker.

**Exercise 16 — Normalizer.** Compute `normalizeTags([" Java ","java"," FP ","fp"])` by contract. May it sort alphabetically?

**Exercise 17 — Idempotence.** Write `N(N(xs))==N(xs)`. Why does a broken function always returning `[]` still pass it?

**Exercise 18 — Concatenation relation.** Write `N(xs++ys)==N(N(xs)++N(ys))`. Why can the outer `N` on the right-hand side not be dropped?

**Exercise 19 — Normalization bug.** `wrongNormalize` calls `distinct` before lowercasing. Find a two-element counterexample and name a property that catches it.

**Exercise 20 — Regression report.** Write a bug report with property name, seed, original input, shrunk input, both sides of the law, fix, and regression test. Why do seeds not replace pinned tests?

### Reference Hints

1. The non-empty invariant guarantees `head` has an element and `flatMap` always joins non-empty segments.
2. Snapshot the list at construction; `List.copyOf` copies structure shallowly, not deep-copying mutable elements.
3. `id(id(x))=x`, so double-mapping passes identity.
4. `f.andThen(g)` applies `f` then `g`; both sides match when `map` behaves correctly.
5. `xs.map(f).size()==xs.size()`; `distinct` must not be used.
6. Loop over indices of the source list and compare against the mapped output.
7. `one` produces a singleton, so `flatMap(f)` returns `f(x)` directly.
8. Concatenating singletons in order reconstructs the list; reversing or dropping segments breaks it.
9. Both sides flatten the same sub-lists under different groupings.
10. List concatenation is associative; the empty list does not belong to `Nel`, so no empty identity exists inside the domain.
11. `list().ofMinSize(1).ofMaxSize(12).map(Nel::new)` avoids high discard rates and out-of-domain shrinking.
12. `id`, `+1`, `*2`, `negate`; `+1` and `*2` do not commute, making them useful for catching ordering bugs.
13. Left gives `Nel([8])`, right gives `Nel([6])`; identity stays unchanged even when applied twice.
14. Examples: `Nel([-4,0,9])`, `Nel([17,0,9])`, `Nel([17,-4,0])`, or halved/zeroed element values; never delete the last item.
15. Both have size 1, yet `[1]` has smaller magnitude.
16. `["java","fp"]`; sorting would violate keeping first-appearance order.
17. Because `N([])==[]`, an always-empty stub satisfies weak laws; golden examples are required.
18. Two halves can share tags, requiring post-join normalization to deduplicate across halves.
19. `["A","a"]` yields `["a","a"]`, violating uniqueness.
20. Pin the shrunk input as a durable regression test; seeds can change meaning across library/generator updates.

## 30. Summary and Further Directions

This hands-on practice built a complete workflow:

~~~text
Type contract
    -> Structural laws
    -> In-domain generator
    -> Diverse properties
    -> Counterexample
    -> Invariant-preserving shrinking
    -> Regression test
    -> Fix and re-verify
~~~

Through `NonEmptyListLab`, you approached Functor/Monad laws not by memorizing formulas, but through **a self-written Java type** and concrete samples. Through `TagNormalization`, you saw how everyday business transformations can also carry **idempotence, output invariants, and metamorphic relations**, while abstract laws must be paired with strong oracles/examples to catch trivial degenerate stubs.

Possible extensions:

- Build `Result<T,E>` with `map`/`flatMap` and verify error-branch preservation.
- Generate non-empty binary trees, verify recursive `map` laws, and shrink while preserving tree invariants.
- Generate command sequences for a pure reducer; shrink without violating state-machine preconditions.
- Test broader numeric function families with explicit overflow boundaries.
- Add sample-classification stats to count singletons/duplicate lists and measure which mutations are caught.
- Measure runtime scaling as `tries` and input lengths grow to pick sensible CI budgets.

**Remember:** In functional programming, laws are useful only when we know **how operations are defined and what the valid domain is**. Build generators that produce **structurally valid values by construction**, pick properties strong enough to catch real defects, and shrink toward an input that is **simpler yet still in-domain and still triggers the same failure**. With pure callbacks and immutable data, failures become reproducible; when side effects, hidden state, or out-of-domain callbacks intrude, the test assumptions themselves must be re-examined. No finite sample count replaces formal proof, yet solid laws paired with pinned regression tests make refactoring, composition, and extending software far more reliable.
