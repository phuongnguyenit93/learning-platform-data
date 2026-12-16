# Testing Identity, Composition, and Associativity Laws

A function can **pass every manual example test** yet still violate its algebraic contract. For example, a three-value reduction might produce the right result when evaluated left-to-right, yet fail when the system splits data to run in parallel. Or a `map` method may appear fine with simple callbacks, yet alter element order or drop items when two callbacks are chained in sequence.

Therefore, in functional programming, we do not merely test "input A produces output B"; we also test **relations that hold across a broad class of inputs**. Relations like **identity**, **composition**, and **associativity** verify the contract of transformations and aggregations.

This lesson belongs to the **Testing** chapter of the **FUNCTIONAL_PROGRAMMING** module. Its content aligns with understanding pure functions, immutability, higher-order functions, composition, recursion/lazy evaluation, reasoning about side effects, and Functor/Monad concepts. We implement law tests in Java and JUnit 5, introduce **property-based testing**, distinguish laws that share names but have different meanings, and analyze cases where laws **must not be applied unconditionally**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. State the **identity** and **composition** laws for a `map` operation designed as a Functor.
2. State **associativity** for a binary combining operation and distinguish it from **commutativity**.
3. Explain the left/right identity element of a **Monoid**, distinct from the identity function in Functor laws.
4. State and test the three Monad laws: **left identity, right identity, and associativity** of `flatMap`.
5. Write unit tests and property-based tests verifying **relations between computations**, not just single concrete examples.
6. Choose generation domains, generators, boundary cases, and **shrinking** strategies for counterexamples.
7. Select appropriate equivalence checks using `equals` or a suitable semantic relation.
8. Find counterexamples for non-associative operators, side-effecting mappers, and callbacks mishandling `null`.
9. Apply these laws to `List`, `Optional`, `Function`, `Stream`, `reduce`, and collectors.
10. Recognize boundaries: algebraic laws do not automatically prove business correctness, performance, or I/O safety.

## 2. From Example-Based Testing to Law-Based Testing

An example test typically checks a single input/output pair:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ExampleTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(7, 3 + 4);
    }
}
```

This test is useful, yet says nothing about **other inputs** and does not test general properties of addition.

Instead, a **property** can state:

\[
\forall a,b,c \in D:\ (a \oplus b)\oplus c = a\oplus(b\oplus c)
\]

if operator \(\oplus\) is associative over domain \(D\).

We can test many controlled triples `a, b, c` and require both groupings to yield **equivalent** results.

This is not a full mathematical proof: the program checks only finitely many cases. Still, it uncovers counterexamples that typical manual tests miss.

### Complementary Testing Methods

| Method | Strength | Limitation |
| --- | --- | --- |
| Example-based testing | Easy to read, tied to business specs | Easily misses input domain corners |
| Law-based testing | Verifies general structural contracts | Must state right laws and equivalence relations |
| Property-based testing | Explores many inputs to find counterexamples | Depends on generator, oracle, and shrink quality |
| Integration testing | Exercises side effects, DB, SDKs, concurrency | Hard to replace with pure algebraic laws |
| Formal proof | Proves properties on a defined model | Effort-intensive and requires model-code alignment |

A strong project combines these methods rather than expecting any single one to replace all others.

## 3. Map of Laws to Distinguish

The terms "identity," "composition," and "associativity" appear across **several distinct structures**.

| Subject Under Test | Law | Statement |
| --- | --- | --- |
| Functor `map` | Identity | `map(id, fa) ≡ fa` |
| Functor `map` | Composition | `map(g, map(f, fa)) ≡ map(g ∘ f, fa)` |
| Function composition | Identity | `id ∘ f ≡ f ≡ f ∘ id` |
| Function composition | Associativity | `(h ∘ g) ∘ f ≡ h ∘ (g ∘ f)` |
| Semigroup binary op | Associativity | `(a ⊕ b) ⊕ c ≡ a ⊕ (b ⊕ c)` |
| Monoid | Identity | `e ⊕ a ≡ a ≡ a ⊕ e` |
| Monad `flatMap` | Left identity | `pure(a).flatMap(f) ≡ f(a)` |
| Monad `flatMap` | Right identity | `ma.flatMap(pure) ≡ ma` |
| Monad `flatMap` | Associativity | `ma.flatMap(f).flatMap(g) ≡ ma.flatMap(x -> f(x).flatMap(g))` |

The symbol \(\equiv\) means **equivalent under the contract being tested**. Sometimes `equals` works; other times equivalence compares observable outcomes in a controlled environment.

**Do not conflate:** "Functor identity law" is not "additive identity element," even though both use the word *identity*. "Functor composition law" is not "associativity of addition," even though both involve combining things.

## 4. The Functor Identity Law

A data type with a lawful Functor `map` must preserve structure and meaning when mapped with the **identity function**:

\[
map(id, F(a)) \equiv F(a)
\]

Identity function:

\[
id(x)=x.
\]

In Java:

```java
import java.util.function.Function;

Function<String, String> identity = Function.identity();
System.out.println(identity.apply("FP")); // FP
```

### Example with `List`

```java
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

List<Integer> source = List.of(1, 2, 3);

List<Integer> mapped = source.stream()
    .map(Function.identity())
    .collect(Collectors.toList());

System.out.println(mapped.equals(source)); // true
```

Here `map` preserves all values and encounter order of the source `List`.

**What to assert** is usually *value equality*, not *same object reference*:

```java
// Not a requirement of the Functor law:
// assertSame(source, mapped);
```

An implementation may allocate a new collection while obeying the law. Conversely, returning the same reference is insufficient if a mutable object was altered unintentionally.

### Example with `Optional`

```java
import java.util.Optional;
import java.util.function.Function;

Optional<String> present = Optional.of("Java");
Optional<String> absent = Optional.empty();

System.out.println(
    present.map(Function.identity()).equals(present)
); // true

System.out.println(
    absent.map(Function.identity()).equals(absent)
); // true
```

Test **both present and empty branches**. Testing only present `Optional`s can miss a bug in the empty branch.

## 5. Testing the Identity Law with JUnit 5

A test can cover empty, single-element, multi-element, and negative cases:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class FunctorIdentityTest {
    @Test
    void listMappingIdentityKeepsValuesAndOrder() {
        List<List<Integer>> cases = List.of(
            List.of(),
            List.of(0),
            List.of(-1, 1, 2),
            List.of(3, 3, 3)
        );

        for (List<Integer> values : cases) {
            List<Integer> result = values.stream()
                .map(Function.identity())
                .collect(Collectors.toList());

            assertEquals(values, result);
        }
    }
}
```

With `Optional`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Optional;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

class OptionalIdentityTest {
    @Test
    void identityHoldsForEmptyAndPresent() {
        List<Optional<Integer>> cases = List.of(
            Optional.empty(),
            Optional.of(0),
            Optional.of(-10),
            Optional.of(99)
        );

        for (Optional<Integer> value : cases) {
            assertEquals(
                value,
                value.map(Function.identity())
            );
        }
    }
}
```

These are **representative example tests for a law**, not yet automated property-based input generation. Still, stating the **relation** makes the test easy to scale up.

## 6. The Functor Composition Law

Given two pure, well-typed functions:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C.
\]

The composition law states:

\[
map(g,map(f,fa))\equiv map(g\circ f,fa).
\]

That is, mapping two functions sequentially must be equivalent to mapping **one composed function**.

In Java, `f.andThen(g)` means **apply `f` then `g`**:

```java
import java.util.function.Function;

Function<Integer, Integer> f = n -> n * 2;
Function<Integer, String> g = n -> "ID-" + n;

Function<Integer, String> combined = f.andThen(g);

System.out.println(combined.apply(3)); // ID-6
```

### `List` Example

```java
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

List<Integer> source = List.of(1, 2, 3);

Function<Integer, Integer> f = n -> n * 2;
Function<Integer, String> g = n -> "n=" + n;

List<String> left = source.stream()
    .map(f)
    .map(g)
    .collect(Collectors.toList());

List<String> right = source.stream()
    .map(f.andThen(g))
    .collect(Collectors.toList());

System.out.println(left.equals(right)); // true
```

The collection `source` can spawn **two independent Streams**. Never run two terminal operations on **the same consumed `Stream` object**.

### `Optional` Example

```java
import java.util.Optional;
import java.util.function.Function;

Optional<Integer> source = Optional.of(5);

Function<Integer, Integer> plusOne = n -> n + 1;
Function<Integer, String> label = n -> "value=" + n;

Optional<String> left = source.map(plusOne).map(label);
Optional<String> right = source.map(plusOne.andThen(label));

System.out.println(left.equals(right)); // true
```

On an empty `Optional`, both paths return empty when the mapped functions are properly defined.

## 7. Conditions for Testing Composition Properly

Functor laws are formulated for **valid functions within the structure under study**. In Java, not every callback taking `T` and returning `U` satisfies the desired assumptions.

Clarify these questions:

- Does the function have **side effects**?
- Can the function return `null`?
- Can the function throw exceptions on some inputs?
- Does it read a clock, RNG, mutable cache, or global variable?
- Does it depend on call order?
- Does equivalence compare **final values**, **ordering**, or also **effect traces**?

### Critical Counterexample: `Optional.map` with `null` Results

Java's `Optional.map` converts a `null` mapper result into `Optional.empty()`. Therefore, if an intermediate function returns `null` while the next function **turns `null` into a value**, the two compositions need not match.

```java
import java.util.Optional;
import java.util.function.Function;

Function<String, String> f = text -> null;
Function<String, String> g = text ->
    text == null ? "fallback" : text.toUpperCase();

Optional<String> source = Optional.of("A");

Optional<String> left = source.map(f).map(g);
Optional<String> right = source.map(f.andThen(g));

System.out.println(left);  // Optional.empty
System.out.println(right); // Optional[fallback]
```

This does not mean "ignore the law" arbitrarily; it proves **you must state the domain of permitted functions**. In normal functional usage of `Optional`, transformation callbacks **must not return `null`**; absence should be modeled explicitly via `Optional` per contract.

If an application needs to treat `null` as a meaningful value, `Optional` is not a null-holding container and requires another model.

### Side Effects Also Complicate Equivalence

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger calls = new AtomicInteger();

Function<Integer, Integer> f = n -> {
    calls.incrementAndGet();
    return n + 1;
};
```

If tests only compare the output `List`, an effectful callback can cause tests to **miss differences in observable behavior**. Algebraic laws for pure functions do not guarantee equivalent I/O traces, timing, or multithreaded interactions.

## 8. Testing Composition Across Function Shapes

Testing only `n -> n+1` and `n -> n*2` may be too narrow. Choose functions spanning different types:

| Shape | Example | What to Watch |
| --- | --- | --- |
| `int → int` | `n -> n + 1` | Overflow if domain is unbounded |
| `int → boolean` | `n -> n % 2 == 0` | Avoid dropping data unintentionally |
| `int → String` | `n -> "x=" + n` | Result type changes |
| `String → String` | `String::trim` | Whitespace and empty strings |
| `String → int` | `String::length` | Unicode/code units vs. displayed characters |
| `T → Record` | Value constructor | Check record invariants |
| `T → Optional<U>` | Potentially absent lookup | `map` yields nested Optional; `flatMap` may be needed |

JUnit example checking multiple lists and functions with differing output types:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class FunctorCompositionTest {
    @Test
    void mappingInTwoStepsEqualsComposedMapping() {
        Function<Integer, Integer> f = n -> n * 2;
        Function<Integer, String> g = n -> "v=" + n;

        List<List<Integer>> cases = List.of(
            List.of(),
            List.of(-3),
            List.of(0, 1, 2),
            List.of(5, 5, 6)
        );

        for (List<Integer> values : cases) {
            List<String> sequential = values.stream()
                .map(f)
                .map(g)
                .collect(Collectors.toList());

            List<String> composed = values.stream()
                .map(f.andThen(g))
                .collect(Collectors.toList());

            assertEquals(sequential, composed);
        }
    }
}
```

In this example, numbers are small so multiplication does not overflow. If a generator spans the full `int` domain, Java arithmetic still defines wraparound modulo results, while **business arithmetic** may disallow overflow; separate those two contracts.

## 9. Identity Functions and Associativity of Function Composition

A function `f:A→B` with matching identity functions satisfies:

\[
id_B\circ f=f=f\circ id_A.
\]

For three compatible functions:

\[
(h\circ g)\circ f=h\circ(g\circ f).
\]

This is **associativity of function composition**, not associativity of addition or `flatMap`.

```java
import java.util.function.Function;

Function<Integer, Integer> f = n -> n + 1;
Function<Integer, String> g = n -> "n=" + n;
Function<String, Integer> h = String::length;

Function<Integer, Integer> left =
    f.andThen(g).andThen(h);

Function<Integer, Integer> right =
    f.andThen(g.andThen(h));

for (int x : new int[]{-10, 0, 1, 100}) {
    if (!left.apply(x).equals(right.apply(x))) {
        throw new AssertionError("Composition differs");
    }
}
```

By types, `f.andThen(g).andThen(h)` runs `f`, then `g`, then `h`. Call grouping differs while **execution order stays preserved**.

Even if functions have effects, execution traces often preserve order under this grouping, yet pure laws should still be tested with side-effect-free functions to avoid depending on external environment, state, and exceptions.

## 10. Associativity of Binary Combining Operators

A binary operation `combine` over set \(S\) is associative if:

\[
combine(combine(a,b),c)=combine(a,combine(b,c))
\]

for all \(a,b,c\) in \(S\).

Important: **associativity does not require commutativity**.

- **Associative:** parentheses can move without reordering `a,b,c`.
- **Commutative:** operands `a,b` can swap order.

String concatenation example:

```java
String a = "A";
String b = "B";
String c = "C";

String left = (a + b) + c;
String right = a + (b + c);

System.out.println(left.equals(right)); // true

System.out.println(a + b); // AB
System.out.println(b + a); // BA
```

String concatenation is **associative** yet in general **not commutative**.

### Counterexample: Subtraction Is Not Associative

```java
int a = 10;
int b = 5;
int c = 2;

int left = (a - b) - c; // 3
int right = a - (b - c); // 7

System.out.println(left == right); // false
```

Never use subtraction as the combiner of a parallel `reduce` if the contract requires matching sequential semantics and no alternative model guarantees equivalence.

## 11. Semigroup and Monoid: Associativity Plus an Identity Element

A **Semigroup** consists of a set and a closed, associative combining operation.

A **Monoid** is a Semigroup with an additional **identity element** \(e\):

\[
combine(e,a)=a=combine(a,e).
\]

Examples:

| Values | Combining Operation | Identity Element |
| --- | --- | --- |
| Integers under addition (appropriate domain) | `a+b` | `0` |
| Integers under multiplication (appropriate domain) | `a*b` | `1` |
| Strings | `a+b` | `""` |
| Lists | Ordered list concatenation | Empty list |
| Sets | Set union | Empty set |
| Booleans | `a && b` | `true` |
| Booleans | `a &#124;&#124; b` | `false` |

Note: this table describes **algebra over a chosen domain**. Infinite mathematical integers differ from finite `int`/`long`; although Java's wrapping addition is associative modulo \(2^{32}\), results can **violate exact-total business rules**.

### Both Left and Right Identity Matter

```java
int identity = 0;
int a = 42;

System.out.println(identity + a == a); // true
System.out.println(a + identity == a); // true
```

Do not test only `combine(e,a)`. An asymmetric implementation might work on the left yet fail on the right.

## 12. Laws of List Concatenation

Suppose we need to concatenate two lists in order and return an unmodifiable result:

```java
import java.util.ArrayList;
import java.util.List;

static <T> List<T> concat(List<T> a, List<T> b) {
    ArrayList<T> result =
        new ArrayList<>(a.size() + b.size());
    result.addAll(a);
    result.addAll(b);
    return List.copyOf(result);
}
```

`concat` is pure within the domain of **defined immutable Lists and elements**, mutating neither `a` nor `b`. It returns a new list.

Testing the three laws:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class ListMonoidTest {
    @Test
    void listConcatenationHasAssociativityAndIdentity() {
        List<Integer> a = List.of(1, 2);
        List<Integer> b = List.of(3);
        List<Integer> c = List.of(4, 5);
        List<Integer> empty = List.of();

        assertEquals(
            concat(concat(a, b), c),
            concat(a, concat(b, c))
        );

        assertEquals(a, concat(empty, a));
        assertEquals(a, concat(a, empty));
    }
}
```

Note that `List.copyOf` rejects `null` elements, so this example's domain **excludes lists containing `null`**. If you want a Monoid over nullable `List<T>`, use another implementation and define an appropriate immutability contract.

### Test Order, Not Just Size

A buggy implementation could return `[3,1,2]` from `[1,2]` and `[3]`. It has the right element count yet **breaks ordered concatenation semantics**. Use `List.equals` (which checks order) rather than checking only size.

## 13. Sharing the Name "Identity" Does Not Mean One Same Law

Consider three statements:

1. **Functor identity:** `map(Function.identity(), fa) ≡ fa`.
2. **Monoid identity:** `combine(e,a) ≡ a ≡ combine(a,e)`.
3. **Monad right identity:** `ma.flatMap(x -> Optional.of(x)) ≡ ma`.

All three express "leaving meaning unchanged," yet operate on **three different operations**.

You cannot use `List.stream().map(Function.identity())` passing to conclude a `reduce` combiner has the right identity. Conversely, testing `reduce(0,Integer::sum)` does not prove the container's `map` obeys Functor laws.

### Test Laws at Their Corresponding Abstraction Layer

- Container with `map` → test identity and composition.
- Type with `combine` → test associativity.
- Type with `combine` and `empty` → also test left/right identity.
- Type with `pure`/`flatMap` → test left/right identity and bind associativity.
- Function with `andThen`/`compose` → test function composition laws.

Naming tests clearly by structure prevents missing laws or picking the wrong oracle.

## 14. Three Monad Laws with `Optional`

`Optional<T>` provides `map` and `flatMap`. Within a **null-free domain with pure functions returning valid `Optional`s**, we can verify the three Monad laws by value semantics.

Let `pure(x)=Optional.of(x)` for `x != null`.

### Left Identity Law

\[
pure(a).flatMap(f)\equiv f(a).
\]

```java
import java.util.Optional;
import java.util.function.Function;

Function<Integer, Optional<Integer>> f = n ->
    n >= 0 ? Optional.of(n * 2) : Optional.empty();

int a = 5;

Optional<Integer> left =
    Optional.of(a).flatMap(f);

Optional<Integer> right = f.apply(a);

System.out.println(left.equals(right)); // true
```

Test both cases where `f(a)` returns a value and where `f(a)` returns empty.

### Right Identity Law

\[
ma.flatMap(pure)\equiv ma.
\]

```java
Optional<Integer> present = Optional.of(10);
Optional<Integer> empty = Optional.empty();

System.out.println(
    present.flatMap(Optional::of).equals(present)
); // true

System.out.println(
    empty.flatMap(Optional::of).equals(empty)
); // true
```

### Monad Associativity Law

\[
ma.flatMap(f).flatMap(g)
\equiv
ma.flatMap(x\rightarrow f(x).flatMap(g)).
\]

```java
import java.util.Optional;
import java.util.function.Function;

Function<Integer, Optional<Integer>> f = n ->
    n >= 0 ? Optional.of(n * 2) : Optional.empty();

Function<Integer, Optional<String>> g = n ->
    n % 3 == 0
        ? Optional.of("m=" + n)
        : Optional.empty();

Optional<Integer> ma = Optional.of(6);

Optional<String> left = ma.flatMap(f).flatMap(g);

Optional<String> right = ma.flatMap(
    x -> f.apply(x).flatMap(g)
);

System.out.println(left.equals(right)); // true
```

Associativity **does not** say `f` and `g` can swap order. `f` runs before `g` on both sides; only **the grouping of binds** changes.

## 15. Monad Tests Must Cover Empty Branches

A test using only `Optional.of(6)` is insufficient. Include:

- `Optional.empty()`.
- An `a` where `f(a)` returns empty.
- An `a` where `f(a)` is present yet `g` returns empty.
- An `a` where both `f` and `g` return present values.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.Optional;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

class OptionalMonadLawsTest {
    private static final Function<Integer, Optional<Integer>> F =
        n -> n >= 0 ? Optional.of(n * 2) : Optional.empty();

    private static final Function<Integer, Optional<String>> G =
        n -> n % 3 == 0
            ? Optional.of("v=" + n)
            : Optional.empty();

    @Test
    void leftAndRightIdentity() {
        for (int n : new int[]{-2, 0, 1, 3, 6}) {
            assertEquals(
                F.apply(n),
                Optional.of(n).flatMap(F)
            );
        }

        for (Optional<Integer> ma : List.of(
                Optional.<Integer>empty(),
                Optional.of(-2),
                Optional.of(0),
                Optional.of(6))) {
            assertEquals(ma, ma.flatMap(Optional::of));
        }
    }

    @Test
    void bindAssociativity() {
        for (Optional<Integer> ma : List.of(
                Optional.<Integer>empty(),
                Optional.of(-2),
                Optional.of(1),
                Optional.of(3),
                Optional.of(6))) {
            Optional<String> left = ma.flatMap(F).flatMap(G);
            Optional<String> right = ma.flatMap(
                n -> F.apply(n).flatMap(G)
            );
            assertEquals(left, right);
        }
    }
}
```

These `Function`s never return `null` and use no external state; `Optional.of` is called only with boxed non-null `Integer`s. This is a proper contract domain for law checking.

## 16. Why Monad Laws Do Not Prove Full Correctness

A type can **satisfy all three Monad laws** while its business functions remain buggy. For instance, `parseAge` could return `-100` on invalid input; if it consistently returns `Optional.of(-100)`, `flatMap` pipelines can still satisfy Monad laws.

Additional checks needed:

- Domain invariants (non-negative age, non-negative price, valid ID).
- Semantics of `Optional.empty()`.
- Data-dependent ordering of transformations.
- Infrastructure failures vs. absence.
- Runtime effects, retries, or cancellation.
- Round-tripping if serialization/deserialization exists.
- Performance and resource limits.

Algebraic laws verify **consistency of the composition interface**, not application-specific domain rules.

## 17. Choosing Equivalence Relations: `equals` Is Not Always Enough

In the tests above, `List.equals` and `Optional.equals` fit because they compare **required values and structure**. For other types, define clearly what counts as equal.

| Data Type | Usually Appropriate Relation | Things to Watch |
| --- | --- | --- |
| `List<String>` | `List.equals` | Order-sensitive |
| `Optional<T>` | `Optional.equals` | Depends on `T.equals` |
| `Set<T>` | `Set.equals` | Ignores iteration order |
| `Map<K,V>` | `Map.equals` | Ignores entry order |
| Record with immutable components | Generated `equals` | Mutable components can break stability |
| `BigDecimal` | `equals` or `compareTo==0` | `1.0` and `1.00` differ in scale |
| `double` | Domain-based error analysis | No universal exact equality across transforms |
| `Function<A,B>` | Compare outputs across test inputs | No general semantic `equals` for functions |
| `Stream<T>` | Collect/consume into values | Single-use; may wrap effectful sources |

### `BigDecimal.equals` vs. `compareTo`

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.equals(b));        // false
System.out.println(a.compareTo(b) == 0); // true
```

If your law concerns **numeric value**, `compareTo==0` may fit. If scale is part of the domain contract, only `equals` reflects it fully.

Do not use `compareTo` to **mask a scale-normalization bug** if the application requires exact scale preservation.

### Comparing Functions by Behavior

`Function.identity()` might return the same reference or different lambda instances. Do not test:

```java
// Not a valid composition test:
// assertSame(Function.identity(), Function.identity());
```

Instead, apply functions to many valid inputs and compare **outputs**. That checks finite samples rather than proving two functions equal for all inputs.

## 18. Property-Based Testing: Generating Data to Test Laws

**Property-based testing** expresses a property that must hold for **many inputs**, then uses generators to produce cases. On failure, frameworks can attempt **counterexample shrinking** to find a simpler case.

Instead of writing separate tests for `[1,2]`, `[]`, `[-3,0,5]`, we can verify:

\[
\forall xs \in List<Integer>:
map(id,xs)=xs.
\]

And for two pure functions `f`, `g`:

\[
\forall xs:
map(g,map(f,xs))=map(g\circ f,xs).
\]

### Example Using jqwik

`jqwik` is an **external library outside Java SE** integrating with JUnit Platform. To run it, projects need compatible dependencies and test engine setup. The snippet below uses standard jqwik APIs:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

class FunctorLawProperties {
    @Provide
    Arbitrary<List<Integer>> numberLists() {
        return Arbitraries.integers()
            .between(-1000, 1000)
            .list()
            .ofMaxSize(50);
    }

    @Property(tries = 200)
    void listIdentity(
            @ForAll("numberLists") List<Integer> xs) {
        List<Integer> result = xs.stream()
            .map(Function.identity())
            .collect(Collectors.toList());

        assertEquals(xs, result);
    }

    @Property(tries = 200)
    void listComposition(
            @ForAll("numberLists") List<Integer> xs) {
        Function<Integer, Integer> f = n -> n * 2;
        Function<Integer, String> g = n -> "x=" + n;

        List<String> left = xs.stream()
            .map(f)
            .map(g)
            .collect(Collectors.toList());

        List<String> right = xs.stream()
            .map(f.andThen(g))
            .collect(Collectors.toList());

        assertEquals(left, right);
    }
}
```

Here the generator builds lists up to 50 elements with integers in `[-1000,1000]` to bound the domain and keep counterexamples readable. Callbacks return no nulls and depend on no external state.

### Property-Based Tests Do Not Replace Oracles

Frameworks generate lots of data, yet **do not know which laws are true**. Authors must state valid laws, choose input domains, and pick proper comparisons. A false property fails against valid implementations; an overly weak property passes against broken ones.

## 19. Generating Valid Data Matters More Than Generating Volume

A quality generator reflects **the data type's contract**, rather than throwing random bytes at functions.

For `ProductSnapshot`, constructors might require:

- Non-empty ID.
- Non-negative price.
- Non-null item list.
- Non-null timestamp.
- Specific unit or precision bounds.

If a property randomly generates invariant-violating objects, tests may just exercise constructor exceptions without **ever reaching the operation under test**.

### Ways to Build Generators

1. **Construct valid structures directly** via constructors/factories.
2. Draw values from published domains.
3. Include boundary cases: empty, single-element, duplicates, negative/positive, min/max allowed values.
4. Generate rare combinations: many identical elements or lists where most elements get filtered out.
5. Bound sizes so tests stay fast without exhausting memory.
6. Add separate properties for invalid inputs if the API must reject them.

### Do Not Generate Only "Nice" Inputs

If you only generate small positive numbers, non-associativity of subtraction might still show, or subtle overflow bugs stay hidden. With strings, generating only empty strings lets order-swapping concatenation bugs slip through.

You need **diverse data** plus **deliberate boundary counterexamples**. Random generation cannot substitute for understanding the algebra under test.

## 20. Shrinking: From Hard-to-Read Failures to Small Counterexamples

Suppose an associativity property for subtraction fails on three large numbers:

```text
a = -737182
b = 497131
c = 830992
```

If the framework supports shrinking, it tries simpler triples until arriving at a short, clear counterexample:

```text
a = 0
b = 0
c = 1

(0 - 0) - 1 = -1
0 - (0 - 1) = 1
```

A tiny counterexample reveals the bug is **not an arithmetic limit**, but subtraction itself being non-associative.

### Shrinking Is Not Magic

- Each library and generator has its own shrinking strategy.
- Domain objects must preserve **input invariants** while shrinking.
- Shrinking concurrent schedules or I/O traces requires more complex models than numeric lists.
- If a property flakes due to clocks, unseeded randomness, or races, frameworks may fail to reproduce the error.

Good failure reports preserve **seed**, shrunk input, environment versions, and replay instructions. In property-testing frameworks, seed configuration and replay syntax depend on the specific API and version; check tool documentation rather than guessing.

## 21. Using JUnit 5 to Simulate Properties Without External Libraries

If a project does not yet use jqwik, you can write **deterministically seeded** loops in JUnit 5. They lack automatic shrinking, yet remain valuable.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Random;
import org.junit.jupiter.api.Test;

class AssociativityRandomizedTest {
    @Test
    void integerAdditionIsAssociativeInJavaIntArithmetic() {
        Random random = new Random(20261207L);

        for (int trial = 0; trial < 10_000; trial++) {
            int a = random.nextInt();
            int b = random.nextInt();
            int c = random.nextInt();

            int left = (a + b) + c;
            int right = a + (b + c);

            assertEquals(
                left, right,
                "Trial " + trial + ": " + a + "," + b + "," + c
            );
        }
    }
}
```

### Why Is `int` Addition Still Associative?

In Java, signed 32-bit `int` addition wraps on overflow, corresponding to addition modulo \(2^{32}\). Modular addition is associative, so both groupings yield **the exact same bit pattern**, even past signed bounds.

Yet that **does not mean the total is right for business**. Revenue exceeding `Integer.MAX_VALUE` is wrong even though modular addition satisfies associativity.

### Report Enough Context on Failure

The test above puts inputs into the assertion message. In real projects, also record seed, Java version, inputs, and violated operation, then add **a small regression test** for that concrete counterexample.

Avoid unseeded randomized tests in CI: irreproducible failures erode trust in the test suite.

## 22. Testing Associativity of Aggregation Operators

Define a combining operator:

```java
import java.util.function.BinaryOperator;

BinaryOperator<String> join = String::concat;
```

Test associativity across multiple inputs:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.function.BinaryOperator;
import org.junit.jupiter.api.Test;

class StringAssociativityTest {
    @Test
    void concatenationIsAssociative() {
        BinaryOperator<String> op = String::concat;
        List<String> cases = List.of(
            "", "A", "BB", " ", "A B", "🙂"
        );

        for (String a : cases) {
            for (String b : cases) {
                for (String c : cases) {
                    assertEquals(
                        op.apply(op.apply(a, b), c),
                        op.apply(a, op.apply(b, c))
                    );
                }
            }
        }
    }
}
```

This tests **the entire finite Cartesian product** of `cases`, which works well when a small input set is carefully chosen to represent data classes.

### String Concatenation Is Associative, Not Commutative

Do not add a false property:

```java
// Not a law of String.concat:
// assertEquals(a.concat(b), b.concat(a));
```

Demanding commutativity causes the test to fail on `"A"` and `"B"` even though the implementation is right.

## 23. Floating-Point Numbers: Counterexample to Associative Addition

`double` uses IEEE 754, rounding after each addition step. Therefore, associativity **does not hold strictly**.

```java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

double left = (a + b) + c;
double right = a + (b + c);

System.out.println(left);  // 1.0
System.out.println(right); // 0.0
```

Grouping additions differently produces different answers. This is a **real counterexample**, not a flaw in the test.

### Do Not Use `epsilon` Arbitrarily to Mask Bugs

`assertEquals(expected, actual, delta)` suits **numerical error testing** when domain and error bounds are justified. Yet "approximately equal" with a fixed tolerance:

- May not be transitive (`a` near `b` and `b` near `c` does not imply `a` near `c`).
- Can fail on very large or very small magnitudes.
- Does not handle `NaN`, infinity, or catastrophic cancellation automatically.
- Does not turn floating-point addition into a mathematically exact Monoid.

If an API requires an exact associative combiner, **do not assume `double` addition qualifies**. For exact decimals, consider `BigDecimal`/`BigInteger` or domain integer minor units.

### Ordering of Parallel Sums

A parallel `Stream` can group additions into different reduction trees. With `double`, least-significant bits can vary across grouping schedules. Design precision and reproducibility rules to match application needs.

## 24. Multiplication, Overflow, and Valid Domains

In Java integer arithmetic:

- `int` and `long` addition/multiplication wrap at their bit widths.
- Modular operations remain associative over bit patterns.
- Yet computed values may no longer represent valid "money," "quantity," or "exact product."

Example:

```java
int max = Integer.MAX_VALUE;
int wrapped = max + 1;

System.out.println(wrapped); // -2147483648
```

If an API must **forbid overflow**, testing only "associativity" is not enough. Add overflow guards:

```java
long exact = Math.addExact(1_500_000_000L, 1_500_000_000L);
System.out.println(exact); // 3000000000
```

`Math.addExact` throws only when the result **overflows the target type**; `long` is wider than `int` yet still finite. For larger values, use `BigInteger`.

### Associativity Does Not Permit Violating Domain Semantics

If `combine` adds monetary amounts whose inputs carry **two different currencies**, addition is invalid even though `long` arithmetic succeeds. Pair mathematical tests with **domain invariants** on units, precision, and conversion timing.

## 25. `reduce`: Why Do Identity and Associativity Matter?

`Stream.reduce` aggregates elements using an operator. The form:

```java
T result = stream.reduce(identity, accumulator);
```

uses `identity` as an initial value and relies on combiner properties for valid evaluation, particularly in parallel pipelines.

By contract, `identity` must be **an identity element** of `accumulator`:

\[
accumulator(identity, x)=x.
\]

`accumulator` must be associative so elements can be grouped arbitrarily without altering semantic results.

Valid example:

```java
import java.util.List;

int total = List.of(1, 2, 3, 4)
    .parallelStream()
    .reduce(0, Integer::sum);

System.out.println(total); // 10
```

### Wrong Identity Yields Different Results When Partitioned

```java
import java.util.List;

int sequential = List.of(1, 2, 3, 4)
    .stream()
    .reduce(10, Integer::sum);

int parallel = List.of(1, 2, 3, 4)
    .parallelStream()
    .reduce(10, Integer::sum);
```

`10` **is not an additive identity**. In a parallel pipeline, `identity` can be seeded into multiple partitions, making `parallel` differ from `sequential`. Do not assert one specific value from `parallel` because partitioning can vary; verify `identity=0` by law first.

### Non-Associative Accumulator

```java
// Invalid associativity for parallel reduce:
int result = List.of(10, 5, 2).parallelStream()
    .reduce(0, (a, b) -> a - b);
```

Subtraction is non-associative, and `0` is not a **two-sided identity** of subtraction. Hence there is no stable parallel reduction contract matching sequential subtraction.

## 26. Testing `reduce` via Partition Splitting

One technique checks **splitting data into two segments and combining results** when `combine` forms a suitable Monoid:

\[
fold(xs ++ ys)=combine(fold(xs),fold(ys)).
\]

For non-overflowing `long` sums:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.stream.LongStream;
import org.junit.jupiter.api.Test;

class FoldPartitionTest {
    @Test
    void sumOfPartsMatchesSumOfWhole() {
        long[] values = {2L, 4L, 6L, 8L, 10L};

        for (int cut = 0; cut <= values.length; cut++) {
            long whole = LongStream.of(values).sum();
            long left = LongStream
                .range(0, cut)
                .map(i -> values[(int) i])
                .sum();
            long right = LongStream
                .range(cut, values.length)
                .map(i -> values[(int) i])
                .sum();

            assertEquals(whole, left + right);
        }
    }
}
```

The example intentionally uses small numbers. For large data where exact precision matters, add overflow checks or use arbitrary-precision types.

### Order Still Matters

With string concatenation, you can split into **two contiguous segments** and compute `fold(left) + fold(right)`. Yet you cannot swap the two segments unless the operation is **commutative**.

Testing parallel algorithms requires separating **regrouping** from **reordering**.

## 27. `Collector`: Testing Supplier, Accumulator, and Combiner Laws

A `Collector<T,A,R>` typically provides:

- `supplier`: creates an accumulation state `A`.
- `accumulator`: folds an element `T` into `A`.
- `combiner`: merges two accumulation states.
- `finisher`: transforms final `A` into `R`.

When a `Stream` splits data in parallel, `combiner` must merge states identically to sequential accumulation, obeying ordering and characteristics contracts.

### Counting and Summing Accumulator Example

```java
final class Totals {
    long count;
    long sum;

    void accept(int value) {
        count++;
        sum += value;
    }

    Totals combine(Totals other) {
        count += other.count;
        sum += other.sum;
        return this;
    }
}
```

`Totals.combine` performs **intentional mutation** on the accumulator, permitted inside `Collector` under ownership/state rules. This **differs from** a pure binary function `combine(a,b)` over immutable values.

### Testing Before, After, and Split Values

A collector testing strategy:

1. Compute the result on the full source via sequential `Stream`.
2. Split the source into multiple partitions.
3. Accumulate each partition into an **independent accumulator**.
4. Merge them with the collector's `combiner`.
5. Compare **post-finisher** values against the sequential result.
6. Vary partition boundaries and include empty partitions.
7. If the collector is `UNORDERED`, compare order-independently only when the contract allows.

You cannot assume `A` implements semantic `equals`. If the accumulator is a `StringBuilder` or mutable holder, compare **finished results** rather than accumulator references.

### Common Pitfall with Mutable `reduce`

```java
// Avoid using a shared mutable StringBuilder as identity
// in Stream.reduce while appending and returning it:
//
// .reduce(new StringBuilder(),
//         (sb, s) -> sb.append(s),
//         (left, right) -> left.append(right))
```

This risks violating identity and associativity requirements in `reduce`, especially in parallel. Using `collect(StringBuilder::new, StringBuilder::append, StringBuilder::append)` or a properly designed collector fits better because it supplies **isolated local state per accumulation**.

## 28. Pure Functions, Side Effects, and Property Stability

Property-based testing works best on **input-determined functions**.

A callback:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger(0);

java.util.function.Function<Integer, Integer> f =
    n -> n + counter.incrementAndGet();
```

is not pure: the same `n` produces different outputs depending on call count. Using `f` in a composition law test lets both sides **interfere via shared state**, causing discrepancies unrelated to Functor structure.

### Controlling Environmental Dependencies

- **Clock:** pass an explicit `Instant` or fixed `Clock`.
- **Random:** use deterministic seeds or pass sampled values as input.
- **I/O:** fake/mock at ports; test pure logic separately.
- **Database:** test transaction semantics via integration tests.
- **Threads:** use controlled coordination and synchronization; never rely on fixed thread scheduling.
- **Locale/Time zone:** pass `Locale`/`ZoneId` explicitly or fix them in tests.
- **Caches/state:** initialize fresh state per test without accidental sharing.

Distinguish **laws valid for pure values** from **effectful runtime behavior**. A library may implement `map` cleanly for values while a network callback fails intermittently between calls—signaling the need to isolate effects.

## 29. Immutable Data and Aliasing in Tests

Immutability prevents tests from mutating silently after setup:

```java
import java.util.List;

List<String> values = List.of("A", "B");
```

Yet `List.copyOf` **does not deep-copy elements**. If a property compares two lists containing mutable beans and a transformation mutates a bean, both lists may point to the mutated bean—allowing `assertEquals` to pass suspiciously.

### Risk of "Both Wrong Together" Due to Aliasing

```java
// Intentional pseudocode:
//
// List<MutableBean> source = ...
// List<MutableBean> expected = source;   // Alias only.
// mutate(source);
// assertEquals(expected, source);        // Passes even though source changed.
```

A solid oracle must not **share mutable state that the implementation can modify**. Construct expectations from independent values, sufficiently deep snapshots, or a pure reference function.

### Do Not Treat Returned Collection Iteration Order as an Absolute Oracle

A `HashMap` may iterate in a different order after structural changes; laws on map values should use `Map.equals` when order is not in the contract. If order is required, use an ordered collection type/strategy and test it explicitly.

## 30. Testing Laws on `Stream`: Different from Stored Containers

Java `Stream` is a **lazy**, **single-use** pipeline. To compare two expressions:

```java
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

List<Integer> source = List.of(1, 2, 3);

List<Integer> left = source.stream()
    .map(Function.identity())
    .collect(Collectors.toList());

List<Integer> right = source;

System.out.println(left.equals(right)); // true
```

If you store a `Stream` in a variable and call `collect` on the left-hand side, never reuse **that same `Stream`** on the right-hand side:

```java
// Wrong:
// Stream<Integer> once = source.stream();
// List<Integer> left = once.map(...).collect(...);
// List<Integer> right = once.collect(...); // Already consumed.
```

Create **two independent Streams from a replayable source** or use a `Supplier` providing fresh test sources.

### Streams from Files or Single-Pass Sources

`Files.lines` holds OS resources and reads external data that could change between reads. When testing pure laws, prefer stable `List`/array inputs; for real sources, write separate integration tests for I/O, resource closing, and read errors.

### Optimizations Can Alter Callback Traces

Some terminal operations skip unnecessary traversal. Do not treat `peek` log counts as an algebraic Stream law, and never place mandatory side effects inside `map` assuming every element will execute.

## 31. Property Testing for Effects Needs Observable Relations

Systems with side effects are **not untestable by properties**. We just need to define **what is observed**:

- Read APIs: final value and error types are observable.
- Write APIs: DB state, emitted event counts, or messages are observable.
- Async: completion, cancellation, exception chains, and required ordering are observable.
- Retries: idempotency keys and actual external impact counts are observable.
- Caches: returned data, versions, and invalidation timestamps are observable.

For example, a pure business function creating an `UpdateCommand` can satisfy composition laws, while the command-executing adapter still needs integration tests proving **it does not send duplicate commands** across timeouts.

Do not substitute a `List.map` property for transaction tests. Different contract layers require **different oracles**.

## 32. Mutation Testing and Fault-Detection Power of Laws

A plausible-looking property can still be too weak. Testing only:

```java
assertEquals(1 + 2, 3);
```

misses many defects in a general implementation.

**Mutation testing** deliberately edits an operator in code (such as `+` to `-`, or swapping two arguments) to see whether tests catch the fault. It is a **complement**, not the same thing as property-based testing.

A strong law suite catches mutants like:

- `map` dropping the last element.
- `map` reversing output order.
- `map` applying the callback twice.
- `combine` swapping parameter order.
- `reduce` using the wrong identity.
- `flatMap` mishandling empty branches.
- `Collector.combiner` returning only the left accumulator.

Yet if a mutant still satisfies algebraic laws while breaking business rules, write dedicated domain tests. For example, a broken addition "always returning 0" satisfies **associativity** on some domains, so you must also check identity and concrete examples to avoid overly weak properties.

## 33. Common Mistakes When Writing Property Tests

| Test Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Generating only one value or empty lists | Property holds trivially | Diversify lengths and domains |
| Testing identity but skipping composition | Misses broken chained mappings | Test both Functor laws |
| Testing associativity without identity | `reduce` may still use wrong identity | Test both left and right identity |
| Assuming subtraction is associative | Test fails on valid code | State valid algebra only |
| Using `==` on newly created objects | Confuses reference identity with value | Use `equals` or observable semantics |
| Using `equals` on two functions | Does not compare behavior | Apply across valid inputs |
| Using `Optional.map` with nullable callbacks | Breaks standard composition assumptions | Constrain mappers or handle null explicitly |
| Skipping `Optional.empty()` | Leaves empty branch untested | Generate both present and empty |
| Omitting seed on randomized tests | Failures hard to reproduce | Use deterministic seeds, save counterexamples |
| Generating invalid domain objects | Tests only hit constructor exceptions | Build invariant-respecting generators |
| Using same mutable object as expected | Both sides mutate together | Use independent snapshots/oracles |
| Testing only small `int`s and claiming no overflow | Fails on large values outside tested range | Explicitly test overflow and numeric bounds |
| Assuming `double` addition is exact-associative | Rounding errors look like arbitrary bugs | Adjust math model, precision, or contract |
| Comparing `List`s as `Set`s | Loses order and duplicate info | Use type-appropriate equivalence |
| Reusing a consumed `Stream` | Stream already closed/consumed | Open fresh `Stream`s |
| Running properties with uncontrolled clocks/races | Flaky, unshrinkable failures | Isolate environmental dependencies |
| Testing `parallel` expecting arbitrary fixed order | Violates `UNORDERED` contract | Assert contract-required semantics only |
| Treating laws as all business requirements | Code can still fail domain rules | Test domains, validation, and effects separately |
| Generating unbounded data | Slow, timeouts, OOM | Bound sizes and categorize suites |
| Tweaking failing inputs just to pass | Wastes chance to fix root cause | Analyze counterexamples and add regressions |

## 34. Practical Workflow for Testing Laws

A concise yet rigorous workflow:

1. **Identify the structure:** Functor, Semigroup, Monoid, Monad, function composition, or collector.
2. **Write laws in math/language-neutral notation:** avoid copying code directly.
3. **Specify valid input domains:** null rules, overflow, empty lists, pure vs. effectful callbacks, units.
4. **Pick equivalence relations:** `equals`, ordered element equality, `BigDecimal` numeric value, or effect observation.
5. **Write boundary example tests:** empty, single-element, negative/positive, reversed order, mappers returning empty.
6. **Write generators:** produce diverse valid input tuples with bounded sizes.
7. **Run property-based tests:** configure appropriate trial counts, record seeds or replay data.
8. **Analyze counterexamples:** shrink and separate wrong properties from wrong implementations.
9. **Fix root causes:** non-associative combiners, wrong identities, aliasing, nulls, effectful callbacks.
10. **Add regressions:** lock minimal counterexamples into unit tests.
11. **Test business correctness independently:** validation, versions, transactions, numeric precision, I/O.
12. **Measure test cost:** keep quick CI suites fast and run deeper suites appropriately.

## 35. Practice Exercises

### Exercise 1 — List Identity Law

Given:

```java
List<Integer> xs = List.of(1, 2, 3);
List<Integer> result = xs.stream()
    .map(java.util.function.Function.identity())
    .collect(java.util.stream.Collectors.toList());
```

Must `result == xs` be true to conclude `map` satisfies identity?

**Answer:** No. The law requires equivalence of value, structure, and list order. `result.equals(xs)` is appropriate; the two lists may be distinct objects.

### Exercise 2 — Two Composition Paths

Given `f(n)=n+2` and `g(n)="v="+n`, write both `Stream.map` expressions corresponding to the composition law.

**Answer:** `xs.stream().map(f).map(g)` and `xs.stream().map(f.andThen(g))`, collecting into Lists to compare results from **two fresh Streams**.

### Exercise 3 — Associativity of Subtraction

With `a=10`, `b=5`, `c=2`, compute both subtraction groupings and conclude.

**Answer:** `(10-5)-2=3`, whereas `10-(5-2)=7`. Subtraction is not associative and is unsuitable as a `reduce` combiner requiring associativity.

### Exercise 4 — Is String Concatenation Commutative?

Does `(a+b)+c=a+(b+c)` imply `a+b=b+a` for strings?

**Answer:** No. Associativity does not imply commutativity. `"A"+"B"` differs from `"B"+"A"`.

### Exercise 5 — List Monoid

For ordered list concatenation, what is the identity element? How many sides must be tested?

**Answer:** The empty list. Test both `concat(empty,xs)==xs` and `concat(xs,empty)==xs` using `List` equality.

### Exercise 6 — Monad Left Identity

Given `f(x)` returning `Optional.empty()` when `x<0` and `Optional.of(x*2)` otherwise, state the left identity law.

**Answer:** `Optional.of(x).flatMap(f)` equals `f(x)` for all valid `x`. Test both negative and non-negative values.

### Exercise 7 — Monad Associativity

Given `Optional<Integer> ma` and functions `f: Integer→Optional<Integer>`, `g: Integer→Optional<String>`, which two expressions must be compared?

**Answer:** `ma.flatMap(f).flatMap(g)` and `ma.flatMap(x -> f.apply(x).flatMap(g))`. Both groupings keep `f` before `g`.

### Exercise 8 — `Optional` with `null` Results

Why can `source.map(f).map(g)` and `source.map(f.andThen(g))` differ when `f` returns `null` and `g` handles `null`?

**Answer:** `Optional.map(f)` converts `null` to empty, so `g` does not run in the split form. The composed form invokes `g(f(x))` before `Optional.map` observes the result, allowing `g` to return a value. Constrain callbacks or choose a different null model.

### Exercise 9 — Wrong Identity in Parallel `reduce`

Why does `reduce(10, Integer::sum)` lack a correct-sum guarantee in a parallel stream?

**Answer:** `10` is not an additive identity; `identity` can be applied across multiple partitions. Use `0` and an associative combiner.

### Exercise 10 — `int` Overflow

Does wrapping Java `int` addition remain bit-associative? Is that enough for accurate monetary totals?

**Answer:** It remains associative in 32-bit modular arithmetic, yet can yield negative sums or wrong monetary amounts. Check numeric ranges and use non-overflowing types/algorithms per contract.

### Exercise 11 — Is `double` Associative?

Given `a=1e16`, `b=-1e16`, `c=1.0`, what do the two groupings yield?

**Answer:** `(a+b)+c` gives `1.0`, while `a+(b+c)` gives `0.0` in Java `double` arithmetic. Do not claim `double` addition is bit-exact associative.

### Exercise 12 — Generator Emitting Invalid Data

A property checks associativity of combining `Price`, yet the generator emits negative prices and the constructor throws. Where is the mistake?

**Answer:** The generator violates the valid domain, so the property never tests combining. Generate valid `Price`s, and write separate tests for invalid-input validation.

### Exercise 13 — Shrinking a Counterexample

An associativity property for subtraction fails on three large numbers. Why shrink toward a triple like `(0,0,1)`?

**Answer:** A tiny counterexample makes clear the flaw is subtraction's non-associativity rather than overflow or random interaction, and makes a clean regression test.

### Exercise 14 — Single-Use `Stream`

Why can you not reuse the same `Stream` variable to test the second side of composition after calling `collect` on the first?

**Answer:** The `Stream` is already consumed; open two independent Streams from a replayable source or use a supplier creating fresh sources.

### Exercise 15 — Mutable Oracles

Why can `expected = actual` followed by an in-place mutating transformation yield a false green test?

**Answer:** `expected` is merely an alias to the same object as `actual`; both mutate identically. Use independent expectations or immutable snapshots.

### Exercise 16 — `Collector` Laws

A custom collector's combiner returns only the left accumulator and ignores the right. Sequential tests may still pass. What test catches this reliably?

**Answer:** Accumulate over multiple partitions, merge with the combiner, and compare against the sequential oracle; test varied groupings, empty partitions, and parallel runs where appropriate.

### Exercise 17 — Pure or Effectful?

A mapper `f(x)` calls an API to fetch live prices. Should it be used to test Functor laws as a stable pure function?

**Answer:** No if the API changes or can fail with I/O errors outside inputs. Fetch data at the boundary, test pure functions on snapshots, and test the API under a separate integration contract.

## 36. Summary

**Testing identity, composition, and associativity laws** shifts focus from isolated examples to **general behavioral contracts**:

- For **Functor**, `map(id, fa)≡fa` and `map(g,map(f,fa))≡map(g∘f,fa)`.
- For **function composition**, identity and regrouping must leave results unchanged for valid functions.
- For **Semigroup/Monoid**, combining must be **associative**, and a Monoid additionally requires a **left/right identity**.
- For **Monad**, `flatMap` must satisfy left identity, right identity, and associativity.
- For **`Stream.reduce`** and **`Collector`**, these laws explain why splitting and merging data works safely, especially under parallel execution.

In Java, carefully specify **domains** and **equivalence**: `Optional.map` handles `null` specially, `Stream` is single-use and lazy, `int` wraps modulo \(2^{32}\), `double` is not strictly associative, callbacks can hold side effects, and mutable objects can corrupt oracles.

Unit tests in JUnit 5 verify key cases; property-based testing scales coverage via generators and shrinking to small counterexamples. Yet **algebraic laws do not replace business, transaction, concurrency, or infrastructure error testing**. Combined properly, they build a strong foundation for functional software: easy to reason about, safe to compose, free of hidden state dependencies, and able to catch structural defects before they spread.
