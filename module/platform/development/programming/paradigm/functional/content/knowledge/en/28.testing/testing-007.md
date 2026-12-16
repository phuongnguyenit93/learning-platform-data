# Testing Functor, Applicative, or Monad Laws for Custom Types

A data type with a `map` method is not automatically a **lawful Functor**. Nor does having `flatMap` guarantee a class satisfies what callers expect of a **Monad**. Those methods must obey **algebraic laws** so transformations and compositions can be substituted, re-associated, and reused without altering meaning.

For a container or result type you build yourself—such as `Maybe<T>`, `Box<T>`, or a custom result type—testing individual examples like `map(2, x -> x + 1) == 3` **is not enough**. An implementation can pass simple examples yet break when empty, when chaining multiple transforms, when applying wrapped functions, or when hiding side effects.

For instance, given a value `m`, these two expressions must be equivalent if `map` obeys the **Functor composition law**:

```java
m.map(f).map(g);
m.map(f.andThen(g));
```

For Monad, the equivalence runs deeper:

```java
m.flatMap(f).flatMap(g);
m.flatMap(x -> f.apply(x).flatMap(g));
```

If they produce different outputs under valid conditions, your custom type may **break laws** and become unsafe for familiar algebraic refactoring.

This lesson belongs to the **Testing** chapter of the **FUNCTIONAL_PROGRAMMING** module. We apply thinking around **pure functions, immutable data, composition, Functor/Applicative/Monad, and side-effect management** to design law tests for custom types. Examples use Java 8 as the baseline; tooling sections distinguish **dependency-free runnable examples** from **unit/property-based tests** requiring extra dependencies. Java lacks direct higher-kinded types (HKT), so these tests target **concrete types**, rather than assuming generic `F<A>` abstraction syntax available in some other FP languages.

**Destination:** implement a small `Maybe<T>`, test **2 Functor laws, 4 Applicative laws, and 3 Monad laws**, check coherence across APIs, inspect deliberately unlawful counterexamples, and understand the limits of comparing results with `equals`.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the differences between **example-based testing**, **law-based testing**, and **formal proof**.
2. State and interpret **identity and composition** for Functor.
3. State **identity, homomorphism, interchange, and composition** for Applicative.
4. State **left identity, right identity, and associativity** for Monad.
5. Design `pure`/`of`, `map`, `ap`, and `flatMap` on a custom type without losing context when empty.
6. Build a test matrix covering `None` and `Some`, selecting pure functions, boundary values, and empty branches.
7. Check **coherence** among `map`, `ap`, and `flatMap` when a type provides all three.
8. Avoid comparing object identity or `Function` references instead of **value semantics**.
9. Design property generators and **shrinking** without mistaking many runs for proof.
10. Analyze why `null`, exceptions, state mutation, logging, I/O, or ordering constraints can mislead law tests.
11. Apply the same methodology to types like `Writer`, `Validation`, or `Result`, and recognize where differing models imply differing laws.

## 1. Example-Based Testing Does Not Replace Law-Based Testing

Example-based tests ask what one specific input yields:

```java
Maybe<Integer> value = Maybe.pure(5);

Maybe<Integer> actual =
    value.map(n -> n + 1);

// Expect actual == Some(6).
```

Law-based tests ask whether **a relation holds for all valid inputs**:

```text
map(identity, m) == m
```

where `m` is any valid `Maybe<T>` and `identity` returns its input unchanged.

This is not just a naming distinction; it is a difference in **contract scope**.

| Testing Approach | Question | Strength | Limitation |
| --- | --- | --- | --- |
| Example-based | On `Some(5)`, what does `map(+1)` yield? | Easy to read, fast diagnosis | Can miss branches and interactions |
| Law-based | Does `map(id)` preserve meaning for every `m`? | Catches structural abstraction bugs | Must pick right domain and equivalence |
| Property-based | Can we generate many `m`, `f`, `g` to find counterexamples? | Covers far more combinations | Generated samples remain finite |
| Formal proof | Does the law hold for all inputs in the defined model? | Strong guarantees under assumptions | Requires exact modeling and proof effort |

The best approach **combines them**: clear examples state concrete expectations, laws test structural consistency, property-based testing broadens coverage, and reviews/proofs guard critical contracts.

## 2. Having `map` Does Not Automatically Make a Functor

A Java method signature:

```java
<R> Maybe<R> map(Function<? super T, ? extends R> f);
```

only says you can transform `Maybe<T>` into `Maybe<R>` using `f`. The signature **does not guarantee**:

- `map(identity)` preserves the value.
- Mapping two functions sequentially matches mapping their composition.
- Callbacks are not invoked multiple times arbitrarily.
- `Some`/`None` context is never lost.
- External state is neither read nor mutated.

That is why **Functor** encompasses both **operations** and **laws**.

Similarly:

```java
Maybe<B> ap(Maybe<Function<A, B>> ff, Maybe<A> fa);
Maybe<R> flatMap(Function<T, Maybe<R>> f);
```

can compile cleanly without having right Applicative or Monad semantics. Algebraic laws define **the composition guarantees** API users rely upon.

### Why Does This Matter for Refactoring?

If the laws hold, you can rewrite:

```java
m.map(f).map(g)
```

as:

```java
m.map(f.andThen(g))
```

while preserving all permitted observable semantics of the abstraction. If `map` secretly logs, calls functions twice, counts transformations, or drops elements, seemingly harmless rewrites change program behavior.

## 3. Four Concepts to Prepare Before Testing

**Context type:** `F<A>` in FP notation is a structure holding or wrapping values of type `A`. Concrete Java examples are `Maybe<A>`, `List<A>`, and `Optional<A>`; Java **lacks native HKT syntax** to declare a type parameter `F` and write `F<A>` generically.

**Pure function:** `f : A -> B` always produces the same result for identical inputs with no externally observable side effects. That lets us compare expressions composed in different ways.

**Pure unit:** `pure(a)` lifts a value `a` into the context without adding extra unwanted effects. For `Maybe`, we use `Some(a)`.

**Equivalence:** `≃` means two results are **observationally equivalent under the type's contract**. It **does not require the same object under `==`**.

Examples:

```text
Some(5) ≃ Some(5)
None    ≃ None
Some(5) ≄ Some(6)
```

For `Maybe<T>`, a well-designed `equals` tests equivalence of value-holding results. For `State<S,A>` wrapping functions, **run on representative states** and compare both output value and new state; never compare lambdas with `==`.

## 4. The Two Functor Laws

Let `m : F<A>`, `f : A -> B`, `g : B -> C`.

### 4.1. Identity

\[
map(id, m) \simeq m
\]

Interpretation: mapping the *identity* function through the context **must alter neither the value nor observable structure**.

In Java:

```java
Maybe<Integer> mapped =
    m.map(Function.identity());

assertEquivalent(mapped, m);
```

If `m = Some(4)`, `mapped = Some(4)`; if `m = None`, `mapped = None`.

An implementation that accidentally turns values into `None` fails this law immediately on `Some`.

### 4.2. Composition

\[
map(g, map(f,m))
\simeq
map(g \circ f, m)
\]

In Java, `f.andThen(g)` applies `f` first, then `g`:

```java
Maybe<Integer> lhs = m
    .map(f)
    .map(g);

Maybe<Integer> rhs =
    m.map(f.andThen(g));

assertEquivalent(lhs, rhs);
```

Set `f(x) = x + 1`, `g(x) = x * 2`:

```text
Some(3).map(f).map(g)      = Some(8)
Some(3).map(f.andThen(g))  = Some(8)

None.map(f).map(g)         = None
None.map(f.andThen(g))     = None
```

**Do not test only `Some`:** the `None` branch could be mishandled—invoking `f` despite absence, fabricating `Some(default)`, or throwing exceptions.

## 5. Applicative Adds Applying Functions Inside a Context

Functor transforms `F<A>` using an ordinary function `A -> B`. **Applicative** allows **the function itself to live inside the context**:

```text
pure : A -> F<A>
ap   : F<(A -> B)> × F<A> -> F<B>
```

A concrete `Maybe` can express this as:

```java
static <A, B> Maybe<B> ap(
    Maybe<Function<A, B>> function,
    Maybe<A> argument
);
```

Examples:

```text
ap(Some(x -> x + 1), Some(3)) = Some(4)
ap(None, Some(3))             = None
ap(Some(x -> x + 1), None)    = None
ap(None, None)                = None
```

For Applicative, verify not only those four cases, but also **the four standard laws** below. In the formulas, `<*>` denotes `ap`, and `pure` lifts a value into the context.

## 6. Applicative — Identity Law

\[
pure(id) <*> v \simeq v
\]

Meaning: lifting the identity function into the context and applying it to `v` leaves `v` unchanged.

Java:

```java
Function<Integer, Integer> id =
    Function.identity();

Maybe<Integer> lhs =
    Maybe.ap(Maybe.pure(id), v);

assertEquivalent(lhs, v);
```

Test both `v = Some(4)` and `v = None`.

**Typical bug:** `ap` forgets to check the empty argument branch or substitutes a default value, causing `pure(id) <*> None` to stop returning `None`.

## 7. Applicative — Homomorphism Law

\[
pure(f) <*> pure(x)
\simeq
pure(f(x))
\]

Meaning: lifting both function and argument purely and applying inside the context must match computing `f(x)` first and lifting the result.

Java:

```java
Function<Integer, Integer> f = n -> n * 3;
int x = 4;

Maybe<Integer> lhs =
    Maybe.ap(Maybe.pure(f), Maybe.pure(x));

Maybe<Integer> rhs =
    Maybe.pure(f.apply(x));

assertEquivalent(lhs, rhs); // Some(12) ≃ Some(12)
```

This law is especially useful for catching `ap` adding hidden transforms, ignoring the function, swapping arguments, or mishandling `pure`.

**Assumption:** `f` is pure, valid in the chosen domain, and never returns `null` if `pure` forbids `null`.

## 8. Applicative — Interchange Law

\[
u <*> pure(y)
\simeq
pure(\lambda f . f(y)) <*> u
\]

Here `u : F<(A -> B)>` and `y : A`.

Left-hand side: apply the function inside `u` to pure value `y`.

Right-hand side: lift **"apply a function to `y`"** into the context, then apply it to `u`.

Java:

```java
Maybe<Function<Integer, Integer>> u =
    Maybe.pure(n -> n + 5);

int y = 3;

Maybe<Integer> lhs =
    Maybe.ap(u, Maybe.pure(y));

Function<Function<Integer, Integer>, Integer> applyToY =
    f -> f.apply(y);

Maybe<Integer> rhs =
    Maybe.ap(Maybe.pure(applyToY), u);

assertEquivalent(lhs, rhs); // Some(8)
```

Also test `u = None`. Both sides must return `None`.

**Why does it look strange?** The right-hand side flips roles: a **higher-order function** (`Function<Function<A,B>,B>`) is lifted into the context and applied to `u`, which holds a function. This checks **argument ordering and type consistency** in `ap`.

## 9. Applicative — Composition Law

\[
pure((\circ)) <*> u <*> v <*> w
\simeq
u <*> (v <*> w)
\]

Choose types:

```text
u : F<(B -> C)>
v : F<(A -> B)>
w : F<A>
```

`(\circ)` composes two functions: `f ∘ g` means `f(g(x))`.

Meaning: you can apply `v` to `w` and pass the result into `u`, or **lift function composition** into the context and apply sequentially. Both must be equivalent.

A Java version for `Integer -> Integer` functions:

```java
Function<
    Function<Integer, Integer>,
    Function<
        Function<Integer, Integer>,
        Function<Integer, Integer>
    >
> compose = f -> g -> x -> f.apply(g.apply(x));

Maybe<Function<Integer, Integer>> u =
    Maybe.pure(x -> x + 3);

Maybe<Function<Integer, Integer>> v =
    Maybe.pure(x -> x * 2);

Maybe<Integer> w = Maybe.pure(5);

Maybe<Integer> lhs = Maybe.ap(
    Maybe.ap(
        Maybe.ap(Maybe.pure(compose), u),
        v
    ),
    w
);

Maybe<Integer> rhs =
    Maybe.ap(u, Maybe.ap(v, w));

assertEquivalent(lhs, rhs); // Some(13)
```

In a complete test suite, also test empty `u`, `v`, or `w`. This law frequently catches `ap` **combining context metadata out of order** or non-associatively.

**Notation note:** `pure((∘))` is **curried** function composition: it takes one function, then a second function, and returns their composition. Java requires nested `Function` types to express the same idea.

## 10. Monad and Computations Depending on Prior Steps

A Monad provides:

```text
pure    : A -> M<A>
flatMap : M<A> × (A -> M<B>) -> M<B>
```

`flatMap` differs from `map` in that the callback **itself returns a result inside the context**.

With `Maybe`:

```java
Maybe<Integer> value = Maybe.pure(6);

Maybe<Integer> result =
    value.flatMap(n ->
        n % 2 == 0
            ? Maybe.pure(n / 2)
            : Maybe.none()
    );
```

This is useful when a step **can fail with `None`** and the next step runs only when the prior step succeeded.

The three Monad laws specify how **lifting values** and **chaining dependent steps** interact.

## 11. Monad — Left Identity

\[
pure(a) \mathbin{>>=} f \simeq f(a)
\]

`>>=` denotes `flatMap`/`bind`.

Java:

```java
int a = 6;

Function<Integer, Maybe<Integer>> f =
    n -> n % 2 == 0
        ? Maybe.pure(n / 2)
        : Maybe.none();

Maybe<Integer> lhs =
    Maybe.pure(a).flatMap(f);

Maybe<Integer> rhs =
    f.apply(a);

assertEquivalent(lhs, rhs);
```

Meaning: lifting a pure value into the context and immediately calling `flatMap(f)` must introduce no extra effects or alter the result compared to calling `f` directly.

Test different `a` values covering both `Some` and `None` returns from `f(a)`.

## 12. Monad — Right Identity

\[
m \mathbin{>>=} pure \simeq m
\]

Java:

```java
Maybe<Integer> lhs =
    m.flatMap(Maybe::pure);

Maybe<Integer> rhs = m;

assertEquivalent(lhs, rhs);
```

This law must hold for both `m = Some(x)` and `m = None`.

For instance, a `flatMap` implementation **always returning `None`**, even when the callback returns `Some`, fails on `Some(x)`.

**Do not confuse right identity with reference equality.** Two `Some(5)` objects with different identities remain value-equivalent.

## 13. Monad — Associativity

\[
(m \mathbin{>>=} f) \mathbin{>>=} g
\simeq
m \mathbin{>>=} (\lambda x . f(x) \mathbin{>>=} g)
\]

Java:

```java
Function<Integer, Maybe<Integer>> f =
    n -> n > 0
        ? Maybe.pure(n + 1)
        : Maybe.none();

Function<Integer, Maybe<Integer>> g =
    n -> n % 2 == 0
        ? Maybe.pure(n * 3)
        : Maybe.none();

Maybe<Integer> lhs =
    m.flatMap(f).flatMap(g);

Maybe<Integer> rhs =
    m.flatMap(n -> f.apply(n).flatMap(g));

assertEquivalent(lhs, rhs);
```

Cover:

- `m = None`.
- `m = Some` yet `f` returns `None`.
- `f` returns `Some` yet `g` returns `None`.
- Both `f` and `g` return `Some`.

**This is not** a law for swapping `f` and `g`. Associativity governs **how binds are grouped**, while keeping `f` before `g`.

## 14. Coherence: Operations Must Be Consistent with Each Other

A custom type might implement `map`, `ap`, and `flatMap` separately; each group of laws might pass individually while risking **semantic inconsistency across the APIs**.

For a standard Monad, we expect:

\[
m.map(f)
\simeq
m.flatMap(x \to pure(f(x)))
\]

For compatible Applicative and Functor:

\[
m.map(f)
\simeq
pure(f) <*> m
\]

When `ap` is derived from `flatMap`:

\[
u <*> v
\simeq
u.flatMap(f \to v.map(f))
\]

In Java:

```java
Maybe<Integer> mapped = m.map(f);

Maybe<Integer> viaBind =
    m.flatMap(x -> Maybe.pure(f.apply(x)));

Maybe<Integer> viaAp =
    Maybe.ap(Maybe.pure(f), m);

assertEquivalent(mapped, viaBind);
assertEquivalent(mapped, viaAp);
```

And with a wrapped function:

```java
Maybe<Function<Integer,Integer>> u = ...;
Maybe<Integer> v = ...;

Maybe<Integer> directAp =
    Maybe.ap(u, v);

Maybe<Integer> viaFlatMap =
    u.flatMap(f -> v.map(f));

assertEquivalent(directAp, viaFlatMap);
```

**Important:** coherence is an **instance-compatibility check**. Not every Functor needs to be a Monad; do not force a standalone Functor to implement APIs absent from its design.

## 15. Assumptions Needed for Law Statements to Hold Meaningfully

When testing laws, explicitly state **the domain** over which type and callbacks operate:

- **No nulls:** If `pure` forbids `null`, generate only values and functions honoring that contract.
- **Pure callbacks:** Do not read clocks, randomness, mutable globals, or perform I/O.
- **Total callbacks on generated inputs:** Do not throw arbitrary exceptions inside the valid test domain.
- **Value equality:** Never use `==` to compare result objects.
- **Full context coverage:** Exercise `None`, `Some`, multiple branches, errors, logs, state, or nested items if present.
- **No mutation during tests:** Mutable inputs can cause identical expressions to differ over time.
- **Separate laws from side-effect observation policies:** If callbacks do I/O, call counts and ordering matter, whereas standard FP laws are stated over **pure functions**.

A common pitfall is passing a function `f` returning `null`, letting `map(f)` turn `null` into `None` while `map(f.andThen(g))` lets `g(null)` recover a value. For a custom type **forbidding nulls**, that is **an out-of-domain input for law testing**, not a reason to weaken the type's contract.

Below, `Maybe.pure` **rejects `null`**, `map` rejects `null` results, and `flatMap` requires callbacks to return a **non-null `Maybe`**. That keeps the tested domain clean and prevents mixing multiple absence conventions.

## 16. Summary Table of the Nine Core Laws

| Group | Law | Brief Statement |
| --- | --- | --- |
| Functor | Identity | `map(id, m) ≃ m` |
| Functor | Composition | `map(g, map(f,m)) ≃ map(g∘f, m)` |
| Applicative | Identity | `pure(id) <*> v ≃ v` |
| Applicative | Homomorphism | `pure(f) <*> pure(x) ≃ pure(f(x))` |
| Applicative | Interchange | `u <*> pure(y) ≃ pure(f -> f(y)) <*> u` |
| Applicative | Composition | `pure(compose) <*> u <*> v <*> w ≃ u <*> (v <*> w)` |
| Monad | Left identity | `pure(a).flatMap(f) ≃ f(a)` |
| Monad | Right identity | `m.flatMap(pure) ≃ m` |
| Monad | Associativity | `m.flatMap(f).flatMap(g) ≃ m.flatMap(x -> f(x).flatMap(g))` |

In Java, standardize **argument order** for `ap`: this lesson places **the wrapped function first** and the wrapped argument second. Some libraries use names like `apply`, `ap`, or reverse the parameters; adjust notation accordingly **without altering the underlying laws**.

## 17. Designing a Custom `Maybe<T>` Type in Java 8

We choose a two-state model:

```text
Maybe<T>
   ├── None
   └── Some(T), where T != null
```

The custom type exposes four operations:

```java
static <T> Maybe<T> pure(T value);
<R> Maybe<R> map(Function<? super T, ? extends R> f);
static <A, B> Maybe<B> ap(
    Maybe<Function<A,B>> function,
    Maybe<A> argument
);
<R> Maybe<R> flatMap(
    Function<? super T, ? extends Maybe<R>> f
);
```

**Note:** This is an illustrative API, not a full replacement for `java.util.Optional`. We intentionally avoid building an HKT encoding `F<T>` because Java 8 lacks native HKT syntax. To test `Writer<T>`, `Result<T,E>`, or `State<S,T>`, express the laws directly in each type's semantics rather than inventing complex base layers just to carry the name "Monad."

### Why Start with `Maybe`?

With a two-branch `None`/`Some` type, you can directly check:

- Mappers **do not run** when value is absent.
- `map` preserves presence when present.
- `ap` handles both **missing function** and **missing argument**.
- `flatMap` chains computations that can return `None`.
- `pure`, `map`, `ap`, and `flatMap` results can all **be compared using an intentional `equals`**.

`Maybe` is simple enough to inspect every law clearly while still exercising failure/absence paths.

## 18. Complete Java 8 Program: Implementing and Testing All Nine Laws

Save the following into `MaybeLawDemo.java`, then compile and run with Java 8+:

```text
javac MaybeLawDemo.java
java MaybeLawDemo
```

The program **depends on neither JUnit nor external FP libraries**. It implements `Maybe<T>`, verifies all nine laws over a matrix of pure values and functions, and checks coherence across operations.

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public final class MaybeLawDemo {

    // A custom zero-or-one type. Some(null) is forbidden.
    static final class Maybe<T> {
        private final boolean present;
        private final T value;

        private Maybe(boolean present, T value) {
            this.present = present;
            this.value = value;
        }

        static <T> Maybe<T> pure(T value) {
            return new Maybe<>(
                true,
                Objects.requireNonNull(value, "Some(null) is invalid")
            );
        }

        static <T> Maybe<T> none() {
            return new Maybe<>(false, null);
        }

        <R> Maybe<R> map(
            Function<? super T, ? extends R> f
        ) {
            Objects.requireNonNull(f, "mapper");
            return present
                ? Maybe.pure(f.apply(value))
                : Maybe.none();
        }

        <R> Maybe<R> flatMap(
            Function<? super T, ? extends Maybe<R>> f
        ) {
            Objects.requireNonNull(f, "binder");
            return present
                ? Objects.requireNonNull(
                    f.apply(value), "binder returned null"
                )
                : Maybe.none();
        }

        static <A, B> Maybe<B> ap(
            Maybe<Function<A, B>> mf,
            Maybe<A> ma
        ) {
            Objects.requireNonNull(mf, "function context");
            Objects.requireNonNull(ma, "argument context");

            if (!mf.present || !ma.present) {
                return Maybe.none();
            }
            return Maybe.pure(
                mf.value.apply(ma.value)
            );
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Maybe)) return false;

            Maybe<?> other = (Maybe<?>) obj;
            return present == other.present
                && (!present || Objects.equals(value, other.value));
        }

        @Override
        public int hashCode() {
            return present
                ? 31 + Objects.hashCode(value)
                : 0;
        }

        @Override
        public String toString() {
            return present
                ? "Some(" + value + ")"
                : "None";
        }
    }

    // Compare by value, not == on object references.
    private static int checks = 0;

    static void law(
        String name,
        Object left,
        Object right
    ) {
        if (!Objects.equals(left, right)) {
            throw new AssertionError(
                name
                    + " FAILED"
                    + "\nleft : " + left
                    + "\nright: " + right
            );
        }
        checks++;
    }

    // Curried composition:
    // (B -> C) -> (A -> B) -> (A -> C)
    // Here A = B = C = Integer for simplicity of testing.
    static Function<
        Function<Integer, Integer>,
        Function<
            Function<Integer, Integer>,
            Function<Integer, Integer>
        >
    > composeInts() {
        return f -> g -> x -> f.apply(g.apply(x));
    }

    static void functorLaws(
        List<Maybe<Integer>> values,
        List<Function<Integer, Integer>> functions
    ) {
        for (Maybe<Integer> m : values) {
            // F1. Identity.
            law(
                "Functor identity on " + m,
                m.map(Function.identity()),
                m
            );

            // F2. Composition.
            for (Function<Integer, Integer> f : functions) {
                for (Function<Integer, Integer> g : functions) {
                    law(
                        "Functor composition on " + m,
                        m.map(f).map(g),
                        m.map(f.andThen(g))
                    );
                }
            }
        }
    }

    static void applicativeLaws(
        List<Maybe<Integer>> values,
        List<Integer> raw,
        List<Function<Integer, Integer>> functions,
        List<Maybe<Function<Integer, Integer>>> wrappedFns
    ) {
        Function<Integer, Integer> id =
            Function.identity();

        // A1. Identity: pure(id) <*> v == v.
        for (Maybe<Integer> v : values) {
            law(
                "Applicative identity on " + v,
                Maybe.ap(Maybe.pure(id), v),
                v
            );
        }

        // A2. Homomorphism.
        for (int x : raw) {
            for (Function<Integer, Integer> f : functions) {
                law(
                    "Applicative homomorphism",
                    Maybe.ap(
                        Maybe.pure(f),
                        Maybe.pure(x)
                    ),
                    Maybe.pure(f.apply(x))
                );
            }
        }

        // A3. Interchange.
        for (
            Maybe<Function<Integer, Integer>> u :
            wrappedFns
        ) {
            for (int y : raw) {
                Function<Function<Integer, Integer>, Integer>
                    applyToY = f -> f.apply(y);

                law(
                    "Applicative interchange",
                    Maybe.ap(u, Maybe.pure(y)),
                    Maybe.ap(
                        Maybe.pure(applyToY),
                        u
                    )
                );
            }
        }

        // A4. Composition.
        Maybe<Function<
            Function<Integer, Integer>,
            Function<
                Function<Integer, Integer>,
                Function<Integer, Integer>
            >
        >> liftedCompose = Maybe.pure(composeInts());

        for (
            Maybe<Function<Integer, Integer>> u :
            wrappedFns
        ) {
            for (
                Maybe<Function<Integer, Integer>> v :
                wrappedFns
            ) {
                for (Maybe<Integer> w : values) {
                    Maybe<
                        Function<
                            Function<Integer, Integer>,
                            Function<Integer, Integer>
                        >
                    > first = Maybe.ap(liftedCompose, u);

                    Maybe<Function<Integer, Integer>>
                        second = Maybe.ap(first, v);

                    Maybe<Integer> lhs = Maybe.ap(second, w);
                    Maybe<Integer> rhs =
                        Maybe.ap(u, Maybe.ap(v, w));

                    law(
                        "Applicative composition",
                        lhs,
                        rhs
                    );
                }
            }
        }
    }

    static void monadLaws(
        List<Maybe<Integer>> values,
        List<Integer> raw,
        List<Function<Integer, Maybe<Integer>>> binds
    ) {
        // M1. Left identity.
        for (int a : raw) {
            for (
                Function<Integer, Maybe<Integer>> f :
                binds
            ) {
                law(
                    "Monad left identity",
                    Maybe.pure(a).flatMap(f),
                    f.apply(a)
                );
            }
        }

        // M2. Right identity.
        for (Maybe<Integer> m : values) {
            law(
                "Monad right identity",
                m.flatMap(Maybe::pure),
                m
            );
        }

        // M3. Associativity.
        for (Maybe<Integer> m : values) {
            for (
                Function<Integer, Maybe<Integer>> f :
                binds
            ) {
                for (
                    Function<Integer, Maybe<Integer>> g :
                    binds
                ) {
                    law(
                        "Monad associativity",
                        m.flatMap(f).flatMap(g),
                        m.flatMap(x ->
                            f.apply(x).flatMap(g)
                        )
                    );
                }
            }
        }
    }

    static void coherenceLaws(
        List<Maybe<Integer>> values,
        List<Function<Integer, Integer>> functions,
        List<Maybe<Function<Integer, Integer>>> wrappedFns
    ) {
        for (Maybe<Integer> m : values) {
            for (Function<Integer, Integer> f : functions) {
                Maybe<Integer> mapped = m.map(f);

                law(
                    "map vs flatMap/pure",
                    mapped,
                    m.flatMap(x ->
                        Maybe.pure(f.apply(x))
                    )
                );

                law(
                    "map vs pure/ap",
                    mapped,
                    Maybe.ap(Maybe.pure(f), m)
                );
            }
        }

        for (
            Maybe<Function<Integer, Integer>> mf :
            wrappedFns
        ) {
            for (Maybe<Integer> ma : values) {
                law(
                    "ap vs flatMap/map",
                    Maybe.ap(mf, ma),
                    mf.flatMap(f -> ma.map(f))
                );
            }
        }
    }

    static void emptyDoesNotRunCallbacks() {
        final int[] calls = {0};

        Maybe.<Integer>none().map(x -> {
            calls[0]++;
            return x + 1;
        });

        Maybe.<Integer>none().flatMap(x -> {
            calls[0]++;
            return Maybe.pure(x + 1);
        });

        if (calls[0] != 0) {
            throw new AssertionError(
                "None unexpectedly executed a callback"
            );
        }
        checks++;
    }

    public static void main(String[] args) {
        List<Integer> raw =
            Arrays.asList(-5, -1, 0, 1, 2, 5);

        List<Maybe<Integer>> values = Arrays.asList(
            Maybe.<Integer>none(),
            Maybe.pure(-5),
            Maybe.pure(0),
            Maybe.pure(1),
            Maybe.pure(2),
            Maybe.pure(5)
        );

        Function<Integer, Integer> addTwo = x -> x + 2;
        Function<Integer, Integer> triple = x -> x * 3;
        Function<Integer, Integer> square = x -> x * x;

        List<Function<Integer, Integer>> functions =
            Arrays.asList(addTwo, triple, square);

        List<Maybe<Function<Integer, Integer>>> wrappedFns =
            Arrays.asList(
                Maybe.<Function<Integer, Integer>>none(),
                Maybe.pure(addTwo),
                Maybe.pure(triple),
                Maybe.pure(square)
            );

        List<Function<Integer, Maybe<Integer>>> binds =
            Arrays.asList(
                x -> Maybe.pure(x + 1),
                x -> x % 2 == 0
                    ? Maybe.pure(x / 2)
                    : Maybe.none(),
                x -> x > 0
                    ? Maybe.pure(x * 2)
                    : Maybe.none(),
                x -> Maybe.<Integer>none()
            );

        functorLaws(values, functions);
        applicativeLaws(
            values, raw, functions, wrappedFns
        );
        monadLaws(values, raw, binds);
        coherenceLaws(values, functions, wrappedFns);
        emptyDoesNotRunCallbacks();

        System.out.println(
            "PASS " + checks + " law/coherence checks"
        );
    }
}
```

### Why Does This Check So Many Cases?

The program tests:

- `None` and multiple `Some`s, including negative numbers, `0`, and positive numbers.
- Identity and three pure functions for composition.
- Applicative functions in both **empty** and **present** states.
- Monadic binders returning `Some` or `None` depending on input.
- Distinct combinations of `f`, `g`, `m` for associativity.
- Coherence across `map`, `ap`, and `flatMap`.

The test harness keeps `checks` and a callback-counting `int[]` **outside** `Maybe`'s implementation. That is local test-harness state in a sequential runner, **not turning `Maybe` into an effectful type**. Inside the laws themselves, only pure callbacks are used.

**Do not mistake runnable examples for universal proof.** The program tests a **finite set** of values and functions. It is very effective at exposing implementation defects, yet does not prove laws for all types `T` and all valid functions.

## 19. What Does a Strong Test Matrix Include?

For `Maybe`, three groups of test inputs are especially important.

### 19.1. Context States

| Context | Purpose |
| --- | --- |
| `None` | Catch evaluating callbacks when data is absent |
| `Some(0)` | Catch logic confusing `0` with absence |
| `Some(-1)` | Filtering branches or conditional functions |
| `Some(1)` | Small, easy-to-reason-about case |
| `Some(valid max)` | Numeric domain boundary |
| `Some(value object)` | Check equality and immutability |

### 19.2. Pure Functions Used

| Function | Role in Tests |
| --- | --- |
| `identity` | Verify context preservation |
| `x -> x + 1` | Simple value transform |
| `x -> x * 3` | Verify composition |
| `x -> -x` | Sign flip |
| `x -> x % 2 == 0 ? Some(x/2) : None` | Exercise short-circuiting path |
| `x -> None` | Verify binders returning absence |
| `x -> Some(x)` | Verify right identity |
| `x -> Some(x + 1)` | Verify present result |

### 19.3. State Combinations

Important transitions:

```text
Some -> map -> Some
None -> map -> None
Some -> flatMap -> Some
Some -> flatMap -> None
None -> flatMap -> None

Some(function) <*> Some(value) -> Some(result)
None           <*> Some(value) -> None
Some(function) <*> None        -> None
None           <*> None        -> None
```

Testing only `Some` with `x -> x + 1` **misses most risks** of an optional-value context.

## 20. Why Should You Not Compare Two `Function`s with `equals`?

A common testing mistake:

```java
Function<Integer, Integer> f = x -> x + 1;
Function<Integer, Integer> g = x -> x + 1;

// Do not assume f.equals(g) is true.
```

Two lambdas **can produce identical outputs for every `Integer`** while being distinct objects; the `Function` interface has no contract for **mathematical function equality**.

In Applicative Composition, intermediate expressions may return **`Maybe<Function<...>>`**. Do not compare those intermediate wrapped functions using `equals` to assert the law.

Solution shown in the complete program:

```java
Maybe<Function<Integer, Integer>> step =
    Maybe.ap(liftedSomething, wrappedFunction);

// Apply the function further to representative inputs,
// then compare the final observable result:
Maybe<Integer> observed =
    Maybe.ap(step, Maybe.pure(5));
```

`liftedSomething` and `wrappedFunction` represent placeholders of the matching types.

### Extensional Equality

Two functions are **behaviorally equivalent** if they yield identical outputs on all valid inputs. In finite testing, you can **sample across representative inputs**, without concluding absolute equality over infinitely many inputs.

For `State<S,A>`, apply the same principle: run both computations on representative states and compare **the `(value, newState)` pairs**, not function object references.

## 21. Custom `equals` Is Part of the Law-Testing Contract

An implementation can always allocate fresh objects:

```java
Maybe<Integer> a = Maybe.pure(5);
Maybe<Integer> b = Maybe.pure(5);
```

If `a == b` is `false`, that **does not mean** a law failed.

In the sample program, `equals` checks:

- Whether `present` flags match.
- When present, compares contents with `Objects.equals`.
- Treats two `None`s as equal.
- Keeps `hashCode` consistent with `equals`.

However, if `Some` wraps an object whose `equals` uses **identity** even though business logic cares about content, law tests can report false failures. Conversely, if `equals` intentionally **ignores an important field** (such as recorded logs or totals), laws can **pass falsely** even when two results are not observationally equivalent.

**Decide upfront "what is observable" for the abstraction,** then build matching test comparisons. For `Writer<T>`, never compare `T` alone while ignoring logs. For `State`, never compare `A` while ignoring the new state.

## 22. Property-Based Testing: Generating Inputs to Find Counterexamples

Law testing pairs naturally with **property-based testing**: instead of hand-picking only `None`, `Some(1)`, and `Some(5)`, the suite generates many cases and reports a **counterexample** whenever a law fails.

Conceptual form:

```text
forAll(maybeValues, pureFunctions)
    assert m.map(identity) ≃ m
    assert m.map(f).map(g) ≃ m.map(f.andThen(g))
```

In Java, libraries like jqwik or QuickTheories can be used if external dependencies are permitted. **You do not need a specific library to apply the mindset**: looping over data generated from a fixed seed is already valuable.

Example of **input-generated testing in plain Java 8**:

```java
import java.util.Random;
import java.util.function.Function;

Random random = new Random(20261207L);
Function<Integer, Integer> f = x -> x + 1;
Function<Integer, Integer> g = x -> x * 2;

for (int i = 0; i < 10_000; i++) {
    Maybe<Integer> m = random.nextBoolean()
        ? Maybe.none()
        : Maybe.pure(random.nextInt(2001) - 1000);

    Maybe<Integer> lhs =
        m.map(f).map(g);

    Maybe<Integer> rhs =
        m.map(f.andThen(g));

    if (!lhs.equals(rhs)) {
        throw new AssertionError(
            "Functor composition failed for " + m
        );
    }
}
```

This snippet assumes `Maybe<T>` from the full program in accessible scope.

**Why a fixed seed?** So on failure you can replay the exact generated sequence. In real property-based frameworks, record or display the seed and counterexample for reproduction.

### Do Not Generate Only Uniformly Random Numbers

Many bugs trigger only on:

- `None`.
- Values `0` or `1`.
- Negative numbers.
- Large numbers near domain bounds.
- Empty strings or Unicode strings.
- Empty or single-element lists.
- Functions conditionally returning `None`.
- Logs or contexts with large structures.

Combine **generators** with **intentionally selected boundary cases**.

## 23. Shrinking: Finding the Smallest Useful Counterexample

If a law fails on a big case:

```text
Some(982381) with complex f, g
```

we want to simplify it to an easier-to-read case like:

```text
Some(0) with simple f, g
```

**Shrinking** reduces data complexity while keeping the failure:

1. Numeric values move toward `0`, `1`, `-1`.
2. Lists shorten or reduce distinct elements.
3. `Some(x)` tries reducing to `None` if it still fails.
4. Strings shorten.
5. Test functions are selected from a small named pool.

Property-testing frameworks often support shrinking automatically by type or generator. For custom types, you may need to define suitable shrink rules.

**Constraint:** shrinking must preserve **valid-data invariants**. If `NonEmptyList<T>` forbids empty lists, shrinking to `[]` and claiming a law failed produces an **out-of-domain** counterexample.

## 24. Testing Mutation Bugs Inside Seemingly Immutable Contexts

A `Box<List<T>>` can have a `final` field, yet if the inner `List` is mutable, methods can depend on mutation history.

Example:

```java
final class Box<T> {
    final T value;

    Box(T value) {
        this.value = value;
    }
}
```

`final` fixes the reference, not making `value` deeply immutable.

If a test runs:

```java
List<Integer> shared = new ArrayList<>();
shared.add(1);

Box<List<Integer>> box = new Box<>(shared);

shared.add(2);
```

then `box.value` observes `[1,2]` as well.

If a custom type's `map`/`flatMap` **mutates input objects**, both sides of a law can interact through shared data, letting a test **pass by coincidence** or fail depending on **evaluation order between left and right sides**.

### Guidelines When Testing Types Involving Mutable State

- Use immutable data or independent snapshots when testing value laws.
- Never run `lhs` and then pass **the same mutated object** to compute `rhs`.
- If mutation is part of the type's semantics (like `State`), include state in **the observable outcome** and supply identical fresh initial states to both sides.
- Avoid callbacks with external mutation when testing FP laws stated over pure functions.

**This does not mean implementations cannot use local mutable accumulators.** Purely local mutation that never leaks can be a valid implementation detail as long as observable laws hold.

## 25. Injecting Deliberate Bugs to Test Your Test Suite

One way to evaluate a test suite is injecting intentional defects and checking whether the suite catches them.

Suppose `BrokenMaybe` writes:

```java
<R> BrokenMaybe<R> map(Function<T, R> f) {
    // WRONG: always drops value, even when Some.
    return BrokenMaybe.none();
}
```

With `Some(5)`:

```text
Some(5).map(identity) = None
Some(5)               = Some(5)
```

**Functor identity fails.** Ordinary example tests might have missed it if they only checked `None`, whereas the identity law on `Some` catches it immediately.

Another bug:

```java
<R> Maybe<R> flatMap(
    Function<? super T, ? extends Maybe<R>> f
) {
    // WRONG: ignores callback, always returns None.
    return Maybe.none();
}
```

With `m = Some(3)`:

```text
m.flatMap(pure) = None
m               = Some(3)
```

**Monad right identity fails.**

### A Subtler Bug: Individual Laws Pass Yet APIs Are Incoherent

Suppose `map` and `flatMap` are implemented properly, while `ap` is wrong:

```java
// Illustrative pseudocode: ignores ma and always returns None.
static <A, B> Maybe<B> badAp(
    Maybe<Function<A, B>> mf,
    Maybe<A> ma
) {
    return Maybe.none();
}
```

Then **Applicative identity** fails on `Some`, and coherence `pure(f) <*> m ≃ m.map(f)` fails too.

If a bug appears only in **rare cases** (e.g., only when `m = None`, or when `flatMap(f)` returns `None`), your test suite must produce those branches; throwing more random integers into `Some` helps far less than **covering context structure**.

## 26. Second Type: `Writer<T>` with Value and Log

`Maybe` has two states and straightforward comparisons. For `Writer<T>`, the context is not "present/absent" but **a value paired with a log**.

Model:

```text
Writer<T> = (T, Log)
```

`pure(a)` lifts `a` with an **empty log**.

`flatMap` must concatenate logs from prior and subsequent steps. Choosing a `List<String>` log:

```text
Writer(a, ["source"])
    .flatMap(a -> Writer(b, ["f"]))
    .flatMap(b -> Writer(c, ["g"]))

=> Writer(c, ["source", "f", "g"])
```

Why check the log? If you check only the final value `c`, an implementation **dropping `"source"`** still passes tests, even though that severely breaks `Writer` semantics.

### A Runnable Java 8 Implementation

Save into `WriterLawDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public final class WriterLawDemo {
    static final class Writer<T> {
        final T value;
        final List<String> log;

        private Writer(T value, List<String> entries) {
            this.value = Objects.requireNonNull(value);
            this.log = Collections.unmodifiableList(
                new ArrayList<>(entries)
            );
        }

        static <T> Writer<T> pure(T value) {
            return new Writer<>(
                value,
                Collections.<String>emptyList()
            );
        }

        static <T> Writer<T> noted(
            T value,
            String note
        ) {
            return new Writer<>(
                value,
                Collections.singletonList(note)
            );
        }

        <R> Writer<R> map(
            Function<? super T, ? extends R> f
        ) {
            return new Writer<>(
                f.apply(value),
                log
            );
        }

        <R> Writer<R> flatMap(
            Function<? super T, ? extends Writer<R>> f
        ) {
            Writer<R> next = Objects.requireNonNull(
                f.apply(value)
            );

            List<String> combined =
                new ArrayList<>(log);
            combined.addAll(next.log);

            return new Writer<>(next.value, combined);
        }

        static <A, B> Writer<B> ap(
            Writer<Function<A, B>> wf,
            Writer<A> wa
        ) {
            List<String> combined =
                new ArrayList<>(wf.log);
            combined.addAll(wa.log);

            return new Writer<>(
                wf.value.apply(wa.value),
                combined
            );
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Writer)) return false;

            Writer<?> other = (Writer<?>) obj;
            return Objects.equals(value, other.value)
                && Objects.equals(log, other.log);
        }

        @Override
        public int hashCode() {
            return Objects.hash(value, log);
        }

        @Override
        public String toString() {
            return "Writer(" + value + ", " + log + ")";
        }
    }

    static void same(
        Writer<?> left,
        Writer<?> right,
        String lawName
    ) {
        if (!left.equals(right)) {
            throw new AssertionError(
                lawName + "\n" + left + "\n" + right
            );
        }
    }

    public static void main(String[] args) {
        Writer<Integer> m = Writer.noted(
            2, "source"
        );

        Function<Integer, Writer<Integer>> f =
            x -> Writer.noted(x + 1, "f");

        Function<Integer, Writer<Integer>> g =
            x -> Writer.noted(x * 2, "g");

        same(
            Writer.pure(2).flatMap(f),
            f.apply(2),
            "Monad left identity"
        );

        same(
            m.flatMap(Writer::pure),
            m,
            "Monad right identity"
        );

        same(
            m.flatMap(f).flatMap(g),
            m.flatMap(x -> f.apply(x).flatMap(g)),
            "Monad associativity"
        );

        Function<Integer, Integer> addOne = x -> x + 1;

        same(
            m.map(Function.identity()),
            m,
            "Functor identity"
        );

        same(
            m.map(addOne).map(x -> x * 2),
            m.map(addOne.andThen(x -> x * 2)),
            "Functor composition"
        );

        Writer<Function<Integer, Integer>> wrappedFunction =
            Writer.noted(
                (Function<Integer, Integer>) (x -> x + 3),
                "function"
            );

        Writer<Integer> argument =
            Writer.noted(5, "argument");

        same(
            Writer.ap(wrappedFunction, argument),
            wrappedFunction.flatMap(h ->
                argument.map(h)
            ),
            "Applicative / Monad coherence"
        );

        Writer<Integer> observed =
            m.flatMap(f).flatMap(g);

        if (!observed.log.equals(
                Arrays.asList("source", "f", "g")
            )) {
            throw new AssertionError("Lost or reordered logs");
        }

        System.out.println("PASS Writer example");
    }
}
```

This is a **sample test set**, not all nine laws for `Writer`. To verify `Writer` is a lawful Applicative as well, add the four Applicative laws checking both values and logs, analogous to the `Maybe` suite.

### Constraints Making `Writer` Lawful

- Empty log is the **identity** of concatenation.
- List concatenation `A ++ B` is **associative**.
- Log concatenation order aligns with function-application order.
- `map` **preserves the log**.
- `flatMap` **concatenates** the prior step's log with the next step's log.
- `ap` concatenates **the function context's log first**, followed by the argument context's log in this definition.
- Equality observes **both value and log**.

In particular, if `flatMap` **drops `m`'s log**, right identity fails:

```text
m = Writer(2, ["source"])

m.flatMap(pure) = Writer(2, [])
m               = Writer(2, ["source"])
```

A test comparing only `value == 2` **misses the bug**.

## 27. Why Must Context Combination Be Associative?

In `Writer`, the log forms a **Monoid**:

```text
identity: []
combine : ++ (list concatenation)
```

Laws:

\[
[] ++ x = x = x ++ []
\]

\[
(x ++ y) ++ z = x ++ (y ++ z)
\]

This is why Monad associativity can hold for `Writer`: regardless of grouping steps left or right, **the final log matches in both content and order**.

If a custom type uses a **non-associative** combiner, such as subtraction on a log counter:

```text
combine(a, b) = a - b
```

then:

```text
(10 - 4) - 2 = 4
10 - (4 - 2) = 8
```

Regrouping steps changes the result—signaling that **the underlying context algebra** must be fixed rather than tweaking an assertion.

### What Log Cases Should `Writer` Tests Cover?

| Log Data | What It Checks |
| --- | --- |
| `[]` | Identity |
| `["a"]` | Single entry |
| `["a","b"]` | Element order |
| `["a","a"]` | Preserving duplicates when log has sequence semantics |
| Logs in steps `f`, `g` | Associativity and composition order |
| Logs in function and argument contexts | Applicative composition and coherence |
| Disjoint log segments | No dropped or duplicated entries |

If the log were `Set<String>` or unseparated string concatenation, **observable semantics differ**. Never apply list-concatenation laws blindly to structures with different contracts.

## 28. Error-Accumulating Applicative vs. Fail-Fast Monad: Do Not Mix Policies

A `Validation<T>` type might contain:

```text
Valid(T)
Invalid(List<ValidationIssue>)
```

There are two ways to handle multiple checks:

**Applicative accumulation:** if both name and email checks fail, we may want to **accumulate both errors**.

```text
validateName  = Invalid(["NAME_REQUIRED"])
validateEmail = Invalid(["EMAIL_INVALID"])

map2(validateName, validateEmail, combine)
    = Invalid(["NAME_REQUIRED", "EMAIL_INVALID"])
```

**Monad short-circuit:** a normal `flatMap` pipeline **stops at the first error**:

```text
validateName.flatMap(name -> validateEmail.map(...))
    = Invalid(["NAME_REQUIRED"])
```

These are two distinct error-reporting policies.

If you define `ap` to accumulate errors **yet** `flatMap` to fail fast, coherence:

```text
ap(u, v) ≃ u.flatMap(f -> v.map(f))
```

**can fail** when both `u` and `v` are errors.

That **does not mean either design is useless**. It means you should not claim one API provides **a mutually coherent Applicative–Monad pair** when the two operations intentionally follow **different composition policies**. Many FP libraries separate **error-accumulating `Validation` Applicative** from **fail-fast `Result`/`Either` Monad** as distinct types or instances with distinct contracts.

### How Should You Test Them?

1. If the type provides only an error-accumulating Applicative, test **the four Applicative laws** and error-concatenation semantics.
2. If the type provides only a fail-fast Monad, test **the three Monad laws** with the right error behavior.
3. If a type claims both instances are **coherent**, test coherence explicitly, including when both function and argument are errors.
4. Compare **error lists** according to defined semantics: does order matter? Are duplicate errors preserved?

This demonstrates how **laws can catch design conflicts**, not just loop implementation bugs.

## 29. `State<S,A>`: Observations Must Include Both Value and New State

A `State` type in FP can be viewed as:

```text
State<S, A> = S -> (A, S)
```

It wraps **a computation accepting an initial state** and returning:

1. A result of type `A`.
2. A new state `S`.

For example, reading the current counter and incrementing:

```text
next(10) = (10, 11)
next(11) = (11, 12)
```

Testing `State` merely by calling `equals` on two lambdas:

```java
state1.equals(state2)
```

generally does not reflect **behavioral equivalence**.

How to test:

```text
for each s in testStates:
    left  = lhs.run(s)
    right = rhs.run(s)

    assert left.value    == right.value
    assert left.newState == right.newState
```

For mutable states, ensure each side receives **an identical copy of the initial state**.

### Key Cases

- Initial states `0`, `1`, negative if permitted by domain.
- Chained steps incrementing/decrementing state.
- Monad left/right identity laws across representative states.
- Associativity from the same initial state.
- Matching both value **and** final state.

**Message:** law comparison depends on **the type's semantics**, not merely method names `map`/`flatMap`.

## 30. Side Effects in Callbacks Can Mislead Law Interpretation

A callback holding a shared counter:

```java
AtomicInteger calls = new AtomicInteger();

Function<Integer, Integer> f = x -> {
    calls.incrementAndGet();
    return x + 1;
};
```

is a `Function`, yet **not pure** regarding side effects: call count is observable state.

When testing:

```java
Maybe<Integer> left = m.map(f).map(g);
Maybe<Integer> right = m.map(f.andThen(g));
```

both sides **mutate `calls`** during the test, and running the left side first alters the environment seen by the right side.

Distinguish:

- **Algebraic laws** assume pure callbacks.
- **Callback contracts** of a type may specify pragmatic rules, such as "for `Some`, mapper is called exactly once."
- **Testing call counts** is a separate category from checking result-value laws.
- **Do not use observable external side effects** as the primary oracle for Functor/Monad laws unless that effect **is explicitly modeled in the type's semantics** (like logs in `Writer`).

A type might return **the same value** yet invoke the mapper twice, causing extra cost or unintended I/O. That remains a serious defect. Hence alongside law tests, write **operational contract tests for short-circuiting and execution counts** per library guarantees.

### `None` Must Not Invoke Callbacks

The complete program checks:

```java
Maybe.<Integer>none().map(x -> {
    calls[0]++;
    return x + 1;
});
```

This tests **skipping callbacks when empty**, not one of the nine standard laws. It remains essential for catching operational bugs that a value-only law suite could miss.

## 31. `null`, Exceptions, and Computation Domains

In Java, a `Function<A,B>` can return `null`, throw exceptions, or loop forever. Generic signatures **guarantee neither totality nor purity**.

When `Maybe.pure(null)` is forbidden, laws must be tested over the domain:

```text
Values:
  a != null

Functions f, g:
  never return null when given a value
  never throw exceptions on generated inputs
  never depend on shared mutable state
```

An unusual test:

```java
Function<String, String> f = s -> null;
Function<String, String> g =
    s -> s == null ? "fallback" : s;
```

If `map` converts `null` results into `None`, you could observe:

```text
Some("x").map(f).map(g) = None

Some("x").map(f.andThen(g)) = Some("fallback")
```

This discrepancy comes from **`null`-handling policy**. With this lesson's `Maybe`, `map(f)` **throws `NullPointerException`** because `Some(null)` is forbidden; null-returning callbacks lie outside the stated law domain.

**Do not try to "fix tests" by treating all exceptions as equivalent.** If a type promises to capture failures via `Result` or `Try`, specify which exceptions are caught, how errors are stored, and how error equality works. If it does not catch exceptions, treat exceptions as **an error contract** separate from the nine laws on valid domains.

### Business Absence vs. Invalid Callback Errors

A `Maybe.none()` returned by `flatMap` represents **expected absence**, modeled by the type. A callback throwing `NullPointerException` due to a bug is not automatically a valid `None`.

Keeping this boundary prevents tests from encouraging implementations that **swallow every bug as absence**.

## 32. Using a Unit Test Framework: JUnit Jupiter Example

When a project has JUnit Jupiter configured, assertions can be organized as standalone tests. The example below assumes placement in **the same package** as `MaybeLawDemo` from Section 18 (nested classes in that demo are package-private).

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.function.Function;

class MaybeLawsTest {

    @Test
    void functorIdentityWithPresent() {
        MaybeLawDemo.Maybe<Integer> m =
            MaybeLawDemo.Maybe.pure(7);

        assertEquals(
            m,
            m.map(Function.identity())
        );
    }

    @Test
    void functorIdentityWithNone() {
        MaybeLawDemo.Maybe<Integer> m =
            MaybeLawDemo.Maybe.none();

        assertEquals(
            m,
            m.map(Function.identity())
        );
    }

    @Test
    void monadRightIdentity() {
        MaybeLawDemo.Maybe<Integer> m =
            MaybeLawDemo.Maybe.pure(11);

        assertEquals(
            m,
            m.flatMap(MaybeLawDemo.Maybe::pure)
        );
    }
}
```

**Note:** These three tests illustrate translating checks to JUnit; **they do not replace the full nine-law suite**. To use property-based testing with JUnit, add a suitable library/generator and configure your build. This lesson does not modify build files or fetch dependencies.

You can structure tests by name:

```text
FunctorLaws
  identity
  composition

ApplicativeLaws
  identity
  homomorphism
  interchange
  composition

MonadLaws
  leftIdentity
  rightIdentity
  associativity

Coherence
  mapViaFlatMap
  mapViaAp
  apViaFlatMap

OperationalContract
  noneSkipsCallbacks
  rejectsNull
  preservesContextMetadata
```

Each failing test should print **law name, input, chosen functions, left-hand side, right-hand side, and seed** if using random generators.

## 33. Does Parallel Testing Automatically Strengthen Law Verification?

Not automatically. **The nine laws** describe computational structure, whereas parallel execution involves thread safety, ordering, memory visibility, and runtime schedules.

If a custom type stores a shared mutable `List` inside `flatMap`, a sequential law suite may **miss the race condition**. Conversely, a parallel test can fail due to a stateful callback even when the implementation obeys **the pure-function domain** of the laws.

Therefore, keep **two independent test groups**:

- **Law tests:** pure values and callbacks, observable comparisons, varied operation groupings.
- **Concurrency tests:** verify thread-safety and concurrency contracts if the type claims to support them, using proper race-detection tools, stress tests, and invariant checks.

Never treat a few thousand error-free `parallelStream()` runs as proof of race freedom. If a type does not promise thread-safety, never use law tests to claim it is thread-safe.

### How Does FP Thinking Help?

Using immutable values, pure functions, and isolated accumulators **reduces shared mutable state**, making designs easier to parallelize safely. Yet those properties still require verification across **all relevant data and effects**, not just inspecting a `map` signature.

## 34. Test Plan for a New Type Before Publishing Its API

When building a custom type with `map`, `ap`, or `flatMap`, start from **semantic modeling**, not copying method names from a library.

### Step 1 — Write Down Valid States

For example:

```text
Maybe<T>:
  None | Some(non-null T)

Writer<T>:
  (T, ordered log)

Result<T,E>:
  Ok(T) | Err(E)

State<S,T>:
  S -> (T,S)
```

If the type carries metadata, effects, or state, **specify what is observable** in the output. An `equals` checking only a convenient subset of fields can let a law suite pass even when the contract is broken.

### Step 2 — Publish the Operation Set

Do not force every type to support all three abstractions:

```text
Functor:
  map

Applicative:
  pure, ap

Monad:
  pure, flatMap
```

If a type exposes multiple abstractions, state **the committed coherence guarantees**. If `ap` accumulates all errors while `flatMap` fails fast, never claim both belong to one coherent instance without clarifying the policy.

### Step 3 — Lock Down the Domain and Callback Rules

Example:

```text
Some(null): forbidden
Callbacks: non-null, never return null
Law callbacks: pure, terminating on test domain
Equality: compares value and context metadata
```

If a type supports `null`, exceptions, or lazy effects by special policy, restate the laws and observational equivalence for **those exact semantics**.

### Step 4 — Write Minimal Yet Structured Tests

- `None` or empty/error states.
- `Some` or success states.
- Identity function.
- Two non-trivial functions `f`, `g`.
- Function `f` returning an empty context.
- Function and argument contexts for Applicative.
- Context metadata/logs if present.
- Coherence if `map`, `ap`, and `flatMap` are declared compatible.

### Step 5 — Expand Coverage

Vary value types (`Integer`, `String`, value objects), generate data, include boundary values, shrinking, and property-based tests.

A composition changing intermediate types:

```java
Function<Integer, String> f =
    n -> "N=" + n;

Function<String, Integer> g =
    String::length;

Maybe<Integer> m = Maybe.pure(12);

Maybe<Integer> lhs =
    m.map(f).map(g);

Maybe<Integer> rhs =
    m.map(f.andThen(g));

// Both yield Some(4).
```

This snippet assumes access to the lesson's `Maybe` class. It exercises **an intermediate `String` type**, rather than testing only `Integer -> Integer -> Integer`.

### Step 6 — Ensure the Suite Catches Injected Bugs

Intentionally break the implementation on a temporary branch:

- `map` returns `None` for all inputs.
- `flatMap` drops old logs.
- `ap` returns `None` when argument is `Some`.
- `flatMap` invokes the callback twice.
- `ap` swaps log concatenation order.

The laws or operational contract tests **must fail** in the corresponding scenarios. If not, strengthen inputs or observations rather than assuming green tests mean bug-free code.

### Step 7 — Separate Testing Conclusions from Design Conclusions

A finite **PASS** from a law suite means only that the implementation passed the chosen cases. It does not prove:

- Every caller callback is pure.
- Every element object is immutable.
- Generic functions share identical semantics.
- The type is automatically thread-safe or serializable.
- Performance beats standard library types.
- Future refactors preserve all out-of-contract side effects.

Pair law suites with invariant tests, error API tests, concurrency tests where supported, code reviews, and contract documentation.

## 35. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "Having a `map` method makes it a Functor." | Must satisfy identity and composition over valid domains. |
| "Having `flatMap` makes it a Monad." | Needs `pure`, all three Monad laws, and valid semantics. |
| "Compiling cleanly with generics proves the laws." | Types check signatures, not semantic laws. |
| "Functor has only an identity law." | It has both identity and composition. |
| "Applicative only needs `Some(f) <*> Some(x)`." | Needs all four laws plus empty/error states. |
| "Monad associativity means `f` and `g` can swap." | No; it regroups binds **without changing step order**. |
| "Every law can be checked with `==`." | No; use value/observational equivalence. |
| "Two lambdas with the same body are `equals`." | Java `Function` does not provide extensional equality. |
| "Checking `Writer`'s value alone suffices." | Must check both log and log order if in the contract. |
| "Testing `Some(1)` alone suffices." | Need `None`, multiple types, and boundary values. |
| "One PASS proves the law for all inputs." | Finite testing is not universal proof. |
| "More random property samples are always enough." | Need intentional generators and boundary cases. |
| "Shrinking may produce invalid inputs." | Counterexamples must stay inside the defined domain. |
| "`null` passes cleanly through every `map` by default." | Depends on contract; this lesson's `Maybe` forbids `Some(null)`. |
| "Side-effecting callbacks test laws like pure ones." | Respect law preconditions; effects alter observations. |
| "If `map` and `flatMap` pass separately, `ap` is coherent." | No; explicitly test `map`/`ap`/`flatMap` coherence. |
| "Error-accumulating Applicative always matches fail-fast Monad." | Not automatically; document policies or separate types/instances. |
| "A passing parallel test proves thread-safety." | No; lawfulness and concurrency are separate contracts. |
| "`final` guarantees nested elements are immutable." | `final` does not freeze a mutable `List` or object. |
| "All-green tests suffice to publish a library." | Also need contracts, edge cases, reviews, and risk-appropriate tests. |

## 36. Practice Exercises with Solutions

### Exercise 1. Identifying Functor Laws

Given `m = Some(7)`, `f(x) = x + 2`, and `g(x) = 3x`, write both sides of Functor composition and compute the result.

**Solution:**

```text
Left side:
  Some(7).map(f).map(g)
  = Some(9).map(g)
  = Some(27)

Right side:
  Some(7).map(f.andThen(g))
  = Some(g(f(7)))
  = Some(27)
```

Both sides are equivalent.

### Exercise 2. Why Test `None`?

A `map` implementation handles `Some(x)` properly, yet on `None` returns `Some(0)`. Which law catches this?

**Solution:** **Functor identity**. `None.map(identity)` must return `None`, not `Some(0)`. Functor composition may catch some bugs too, yet identity gives the most direct counterexample.

### Exercise 3. Functor vs. Monad

A `lookup` function has signature:

```text
String -> Maybe<User>
```

Given `id` of type `Maybe<String>`, should you use `map` or `flatMap` to obtain `Maybe<User>`?

**Solution:** Use `flatMap(lookup)`. `map(lookup)` yields `Maybe<Maybe<User>>`; `flatMap` flattens a step that itself returns a context.

### Exercise 4. Applicative Identity

For `v = None` and `v = Some(3)`, what does `pure(identity) <*> v` return?

**Solution:** `None` and `Some(3)` respectively. The Identity law requires leaving the context unchanged.

### Exercise 5. Applicative Homomorphism

Given `f(x) = x * 4`, `x = 5`, compare:

```text
pure(f) <*> pure(5)
pure(f(5))
```

**Solution:** Both yield `Some(20)` for `Maybe`.

### Exercise 6. Applicative Interchange

Given `u = Some(x -> x - 1)` and `y = 10`, what do both sides of interchange return?

**Solution:**

```text
u <*> pure(10)               = Some(9)
pure(f -> f(10)) <*> u       = Some(9)
```

If `u = None`, both return `None`.

### Exercise 7. Applicative Composition

Given:

```text
u = Some(x -> x + 10)
v = Some(x -> x * 2)
w = Some(3)
```

Compute `u <*> (v <*> w)`.

**Solution:**

```text
v <*> w = Some(6)
u <*> Some(6) = Some(16)
```

The left side `pure(compose) <*> u <*> v <*> w` must also equal `Some(16)`.

### Exercise 8. Monad Left Identity

Given `a = 7`, `f(x) = x even ? Some(x/2) : None`.

**Solution:**

```text
pure(7).flatMap(f) = None
f(7)               = None
```

If `a = 8`, both yield `Some(4)`.

### Exercise 9. Monad Right Identity

A `flatMap` implementation always returns `None`. Find a counterexample.

**Solution:** Pick `m = Some(1)`:

```text
m.flatMap(pure) = None
m               = Some(1)
```

Violates Monad right identity.

### Exercise 10. Monad Associativity

Given `f(x) = Some(x + 1)` and `g(x) = x even ? Some(x * 2) : None`, with `m = Some(3)`, what do both sides return?

**Solution:**

```text
m.flatMap(f).flatMap(g)
  = Some(3).flatMap(f).flatMap(g)
  = Some(4).flatMap(g)
  = Some(8)

m.flatMap(x -> f(x).flatMap(g))
  = Some(8)
```

Both sides are equivalent.

### Exercise 11. Coherence Between `map` and `flatMap`

Rewrite:

```java
m.map(f);
```

using `flatMap` and `pure`.

**Solution:**

```java
m.flatMap(x -> Maybe.pure(f.apply(x)));
```

Conditions: `Maybe.pure` accepts `f`'s output, `f` is pure, and both APIs belong to a coherent instance.

### Exercise 12. Why Is `==` Wrong?

```java
Maybe<Integer> a = Maybe.pure(2);
Maybe<Integer> b = Maybe.pure(2);
```

**Solution:** Two instances can have different object references; laws are stated over **value semantics**. Use a lawful `equals` or observational equivalence.

### Exercise 13. `Writer` Keeps Value Yet Loses Log

A `Writer` implementation gives:

```text
m = Writer(3, ["source"])
m.flatMap(pure) = Writer(3, [])
```

Which law fails?

**Solution:** Monad right identity. Comparing **both value and log**, the two results are not equivalent.

### Exercise 14. Comparing Two Functions

Two lambdas have distinct instances yet both return `x + 1`. Should you use `f.equals(g)` to confirm equivalence?

**Solution:** No. Java does not define mathematical equality on lambdas. Apply both across representative inputs to check **observable behavior**, or analyze/prove formally when stronger guarantees are required.

### Exercise 15. Why Might `Validation` Be Incoherent?

`ap` accumulates both input errors while `flatMap` stops at the first error. Why can `ap(u,v)` differ from `u.flatMap(f -> v.map(f))`?

**Solution:** When both contexts contain errors, `ap` returns a list of **two errors** whereas fail-fast `flatMap` returns **one error**. Those are two distinct policies, so they do not form a single coherent Applicative–Monad instance by default.

### Exercise 16. Distinguishing Laws from Side-Effect Testing

A `map` returns the right values yet calls the mapper twice. Do the nine laws over pure functions necessarily catch this?

**Solution:** Not necessarily. With a pure callback, calling it twice can still yield the same value. Add **operational contract tests** verifying callback invocation counts and absence of unwanted I/O. Do not equate lawfulness with performance or side-effect guarantees.

### Exercise 17. Choosing Property-Based Inputs

When testing `Maybe.flatMap`, should you generate only `Some(n)` with `n` from `1` to `1000`?

**Solution:** No. Include `None`, `Some(0)`, negative/boundary values, binders returning `Some`, binders returning `None`, and combinations of `f` and `g` exercising every branch. Purely random numbers can miss structural defects.

### Exercise 18. When Must You Compare the New State?

Two `State<S,A>` computations return the same `A` yet different `newState`. Can they be treated as equivalent?

**Solution:** Not if the new state is part of the abstraction's observable semantics. Tests must start from **the same initial state** and compare both `A` and `newState`.

### Exercise 19. Testing Laws Across Different Types

Given `f : Integer -> String` and `g : String -> Integer`, why is testing Functor composition like this valuable?

**Solution:** It exercises **changing intermediate types**, catching generic, casting, or context-preservation bugs that `Integer -> Integer -> Integer` tests might miss.

### Exercise 20. Does Passing Mean Proven?

A test suite runs 100,000 random inputs and all PASS. Can you claim the laws hold for all possible values?

**Solution:** No. It provides stronger empirical evidence than small suites, yet remains a finite sample. Inspect generators, laws, preconditions, and equality, and use formal proof when requirements demand it.

## 37. Checklist Before Declaring a Custom Type "Lawful"

1. **What context does the type model?** `None`/`Some`, logs, errors, state, lists, async?
2. **Are valid states documented?** Is `null` allowed? Which invariants are enforced?
3. **Are the right operations built?** `map`, `pure`, `ap`, `flatMap` matching the contract?
4. **Are both Functor laws tested?** Identity and composition.
5. **Are all four Applicative laws tested?** Identity, homomorphism, interchange, composition.
6. **Are all three Monad laws tested?** Left identity, right identity, associativity.
7. **Is coherence tested?** `map` vs. `pure/ap`, `map` vs. `flatMap/pure`, `ap` vs. `flatMap/map`.
8. **Are laws restricted to valid domains?** Pure callbacks, no out-of-contract `null`s, terminating?
9. **Does equality capture every key observation?** Value, log, error, new state, order?
10. **Have you avoided misusing `==` and `Function.equals`?**
11. **Are both empty and present contexts tested?** Not just one `Some(1)` example.
12. **Are functions returning empty contexts tested?** Are short-circuit paths right?
13. **Are `f` and `g` with differing intermediate types tested?** Not just `Integer -> Integer`.
14. **Are multi-function laws exercised?** Applicative composition and Monad associativity.
15. **Are callbacks skipped when empty tested?** That is an operational contract check.
16. **Are constructors and null violations tested?** Prevent `Some(null)` or `null`-returning `flatMap` from breaking invariants.
17. **Is mutable data shared?** Use snapshots or compare on fresh identical initial states.
18. **Are context-combining laws checked?** Log/error accumulation needs identity/associativity when required by design.
19. **Are differing-policy instances separated?** Distinguish accumulating Validation from fail-fast Monad.
20. **Do property-based generators and shrinking respect invariants?**
21. **On failure, do tests print input, law, and seed?** Unreproducible counterexamples are hard to fix.
22. **Have mutation/negative tests verified the suite catches bugs?**
23. **Are law tests separated from side-effect, performance, and concurrency tests?**
24. **Are conclusion limits stated clearly?** Technical PASS is not proof of the entire semantic contract.
25. **Is a custom type justified?** If standard library types suffice with no special semantics, prefer existing types over extra abstractions.

**Conclusion:** Testing whether a custom type obeys **Functor, Applicative, or Monad** requires few external frameworks, yet demands **exact law statements, clear callback domains, well-defined observational equivalence, and thorough boundary-context coverage**. Functor requires identity and composition; Applicative requires identity, homomorphism, interchange, and composition; Monad requires left identity, right identity, and associativity. When a type offers multiple APIs, also check **coherence** so individually sound methods do not clash when composed. The `Maybe` and `Writer` programs in this lesson show these laws can be tested directly in Java 8, while property-based testing expands input coverage and shrinks counterexamples. Ultimately, **algebraic laws, side-effect safety, concurrency control, and performance are complementary contracts that cannot substitute for one another**.
