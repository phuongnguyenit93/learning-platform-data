# Why Do We Need Laws When Designing Generic Transformations?

## Learning Objectives

When writing a function for a concrete data type, we can verify the result with a few examples. However, when designing a **generic** transformation such as `map`, `fold`, `combine`, or `flatMap`, a library does not know in advance what value types, transformation functions, or data structures callers will pass in. **Algebraic laws** describe the properties that every valid implementation must preserve.

After completing this lesson, learners can:

- Distinguish **type signatures** (what an API can do) from **semantic laws** (how an API must behave).
- Explain the **identity**, **associativity**, and **composition** laws with examples.
- Recognize the fundamental laws of **Functor**, **Monad**, and the **Monoid** structure, along with why they matter for data transformations.
- Use laws to reason about refactoring, pipeline fusion, folding, and aggregating data by group.
- Distinguish transformations equivalent in **observable values** from having the same reference, execution timing, or side effects.
- Design example tests for laws and identify easily overlooked assumptions, especially purity, floating-point numbers, and error handling.

## 1. Types Answer "What Is Allowed"; Laws Answer "What Must Be Preserved"

Consider the idea of `map` for a structure holding values: take a transformation function `A → B` and produce a structure holding values of type `B`.

```text
map : (A → B) → F<A> → F<B>
```

Looking at the signature alone, we do not yet know whether `map` preserves the **structure** or **order** of elements. An odd implementation can still have the same signature:

```ts
function badMap<A, B>(
  values: readonly A[],
  f: (value: A) => B,
): B[] {
  return values.map(f).reverse();
}

badMap([1, 2, 3], (x) => x * 10); // [30, 20, 10]
```

`badMap` accepts a function `A → B` and returns `B[]`, but reverses the order after transforming. If a library advertises it as a `map` operation obeying the Functor laws, this implementation is invalid. The **identity** law requires that applying the identity function does not alter the structure's contents:

```text
map(id, [1, 2, 3]) ≈ [1, 2, 3]
badMap(id, [1, 2, 3]) = [3, 2, 1]   -- Violated.
```

The symbol `≈` here means **equivalent under the observable semantics** defined for the API. Two new arrays may have different references in memory yet still contain the same elements in the same order. For APIs where object identity, I/O timing, or other effects are part of the contract, the notion of "observable" must be extended accordingly.

**Laws are part of the behavioral contract**, not merely decorative notes. They enable callers to reason about generic code without knowing its internal implementation.

### 1.1. What Does "Algebraic" Mean Here?

In the context of functional programming, we typically consider a **set of values or a type constructor**, a number of **operations**, and the **equations** they satisfy. For example:

- The string type with string concatenation and the empty string.
- The list type with list concatenation and the empty list.
- The `Option<A>` type with `map` and the laws governing how `map` interacts with the identity function and composition.
- The `Result<E, A>` type with `flatMap` and the laws governing chains of computations that can fail.

The structures above **are not necessarily the same kind of algebra**. For instance, Monoid concerns a binary combining operation and an identity element; Functor concerns lifting a transformation function into a context; Monad describes chaining contextual computations. Each structure has its own laws.

## 2. Three Common Kinds of Laws

### 2.1. Identity Law: Doing Something "Neutral" Does Not Change the Result

A generic transformation often has an operation or value that does not change meaning:

```text
id(x) = x

f(id(x)) = f(x)
id(f(x)) = f(x)
```

For function composition, `id` is the identity function. For string concatenation, `""` is the identity element:

```text
"" + s = s
s + "" = s
```

The identity law allows us to **add or remove a neutral step** without changing program meaning. If `map(id, xs)` drops elements, logs unexpectedly, or reverses order, callers cannot treat it as a neutral transformation.

### 2.2. Associativity Law: Changing Grouping Does Not Change the Result

A binary operation `⊕` is **associative** when:

```text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
```

Associativity is about **parenthesization**, not reordering operands. For example, string concatenation:

```text
("ab" + "c") + "d" = "abcd"
"ab" + ("c" + "d") = "abcd"
```

However, string concatenation is **not commutative**:

```text
"ab" + "cd" ≠ "cd" + "ab"
```

When a combining operation is associative, a system can group elements into chunks while preserving the original order. This is especially useful for `fold`, batch processing, and tree-based computation.

### 2.3. Composition Law: Fusing Steps Is Allowed When Meaning Is Preserved

For pure functions `f` and `g`, we typically want:

```text
map(g, map(f, xs)) ≈ map(x => g(f(x)), xs)
```

The left-hand side transforms in two passes, while the right-hand side composes the two functions into one pass. The law gives us justification to view them as **two ways of expressing the same transformation**; it does not by itself guarantee that one form is faster in every runtime.

For functions:

```text
compose(f, compose(g, h)) ≈ compose(compose(f, g), h)
compose(id, f) ≈ f
compose(f, id) ≈ f
```

Function composition is associative in the pure-function model. We can rearrange parentheses when reading or building pipelines while preserving meaning.

## 3. Why Do Purity and Substitutability Matter?

**Referential transparency** is the ability to replace an expression with its value without changing the observable meaning of the program in the appropriate context. Pure functions and immutable data make algebraic reasoning reliable.

Pure-function example:

```ts
const double = (n: number): number => n * 2;
const plusOne = (n: number): number => n + 1;

const first = [1, 2, 3].map(double).map(plusOne);
const second = [1, 2, 3].map((n) => plusOne(double(n)));

// first and second have the same element values: [3, 5, 7].
```

In this case, both versions transform each element `n` into `2n + 1`, preserving order. If `double` or `plusOne` relied on external state, the equivalence relation would need to be reconsidered.

Counterexample with side effects:

```ts
let log: string[] = [];

function recordDouble(n: number): number {
  log.push("double:" + n);
  return n * 2;
}

function recordIncrement(n: number): number {
  log.push("increment:" + n);
  return n + 1;
}

log = [];
[1, 2].map(recordDouble).map(recordIncrement);
// log = ["double:1", "double:2", "increment:2", "increment:4"]

log = [];
[1, 2].map((n) => recordIncrement(recordDouble(n)));
// log = ["double:1", "increment:2", "double:2", "increment:4"]
```

The two pipelines return the **same value array** `[3, 5]`, but the log order differs. If the log is behavior the system cares about, the two programs are **not equivalent in observable behavior**.

This leads to the principle:

> Use laws to refactor safely when the laws' preconditions are met; explicitly state which effects are observable and which assumptions are being relied upon.

In JavaScript/TypeScript, even array `map` has runtime details such as sparse arrays, getters, Proxies, or callbacks receiving `index` and `array` arguments. When stating Functor algebraic laws for lists, we are speaking of the **model of list values and pure functions**; applying them to concrete JavaScript code requires accounting for these emergent details.

## 4. Monoid: An Associative Combining Operation and an Identity Element

A **Monoid** consists of a set of values (or value type) `M`, an operation `combine: (M, M) → M`, and an element `empty: M` satisfying:

```text
Associativity law:
combine(combine(a, b), c) = combine(a, combine(b, c))

Left identity law:
combine(empty, a) = a

Right identity law:
combine(a, empty) = a
```

Think of `empty` as the result of "not having aggregated any elements yet," and `combine` as the way to merge two partial results.

A few examples:

| Value type | Combining operation | Identity element | Notes |
| --- | --- | --- | --- |
| String | String concatenation | `""` | Preserves order; not commutative |
| List | List concatenation | `[]` | Compared by contents, not by reference |
| Boolean | `&&` | `true` | Without side effects |
| Boolean | `||` | `false` | Without side effects |
| Mathematical integers | Addition | `0` | Associative in the integer domain |
| Mathematical integers | Multiplication | `1` | Associative in the integer domain |

**Warning when using `number` in JavaScript:** floating-point addition is not always associative due to intermediate rounding; `NaN`, infinities, or numeric overflow must also be considered. Do not extrapolate directly from laws on mathematical integers to all values of type `number`.

### 4.1. Why Does Monoid Help Build a Generic `fold`?

With a Monoid, we can fold a list according to a uniform rule:

```ts
type Monoid<A> = Readonly<{
  empty: A;
  combine: (left: A, right: A) => A;
}>;

function foldMonoid<A>(
  items: readonly A[],
  monoid: Monoid<A>,
): A {
  return items.reduce(
    (acc, item) => monoid.combine(acc, item),
    monoid.empty,
  );
}

const textMonoid: Monoid<string> = {
  empty: "",
  combine: (a, b) => a + b,
};

foldMonoid(["Learn ", "functional ", "programming"], textMonoid);
// "Learn functional programming"

foldMonoid([], textMonoid); // ""
```

The `empty` value defines the result when there are no elements. Associativity enables reasoning about how operations are grouped, while not needing to know the details of `A` allows `foldMonoid` to work across many data types.

**The `Monoid<A>` signature cannot verify the laws by itself.** An object having both `empty` and `combine` properties can still violate associativity or identity. Correctness depends on the designer supplying a **law-abiding instance**.

### 4.2. Counterexample: "Average of Two Numbers" Is Not Associative

Suppose we want to compute a data average using the operation:

```ts
const meanOfTwo = (a: number, b: number): number => (a + b) / 2;

meanOfTwo(meanOfTwo(10, 20), 30); // 22.5
meanOfTwo(10, meanOfTwo(20, 30)); // 17.5
```

Different groupings yield different results. Therefore, `meanOfTwo` cannot be used as a Monoid combining operation to compute the average of a set of values across arbitrary groups.

Instead, combine **two sufficient statistics**: the sum and the element count.

```ts
type Stats = Readonly<{
  total: number;
  count: number;
}>;

const statsMonoid: Monoid<Stats> = {
  empty: { total: 0, count: 0 },
  combine: (a, b) => ({
    total: a.total + b.total,
    count: a.count + b.count,
  }),
};

const asStats = (n: number): Stats => ({ total: n, count: 1 });

const aggregate = [10, 20, 30]
  .map(asStats)
  .reduce(statsMonoid.combine, statsMonoid.empty);

const average = (s: Stats): number | null =>
  s.count === 0 ? null : s.total / s.count;

// aggregate = { total: 60, count: 3 }
average(aggregate); // 20
```

At the level of mathematical integers or within an addition range free of rounding error, combining pairs `(total, count)` satisfies the Monoid laws. Only after merging is `total / count` divided. With floating-point numbers, regrouping addition can still introduce rounding differences; if high precision is required, an appropriate representation and algorithm must be chosen.

## 5. Functor: `map` Must Respect Two Laws

A **Functor** describes a type context `F<A>` together with the ability to lift a function `A → B` into a transformation `F<A> → F<B>`, preserving the structure/context's meaning without arbitrarily altering it.

The two fundamental Functor laws:

```text
1. Identity:
   map(id, fa) ≈ fa

2. Composition:
   map(g, map(f, fa)) ≈ map(x => g(f(x)), fa)
```

The identity law ensures that **not changing the values** does not change the structural meaning. The composition law ensures that **chaining two value transformations** does not depend on how we split them into `map` steps.

### 5.1. Example of a Law-Abiding `Option`

The `Option<A>` type represents **having a value** (`some`) or **having no value** (`none`) without using `null` as an unexpected result:

```ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> => ({ tag: "some", value });

const none: Option<never> = { tag: "none" };

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return option.tag === "some"
    ? some(f(option.value))
    : none;
}

const id = <A>(value: A): A => value;
const square = (n: number): number => n * n;
const toLabel = (n: number): string => "Value: " + n;

// Identity: contents remain unchanged.
mapOption(some(3), id);   // { tag: "some", value: 3 }
mapOption(none, id);      // { tag: "none" }

// Composition: both ways of transforming have the same meaning.
mapOption(mapOption(some(3), square), toLabel);
// { tag: "some", value: "Value: 9" }

mapOption(some(3), (n) => toLabel(square(n)));
// { tag: "some", value: "Value: 9" }
```

For `none`, both transformations preserve the "no value" context. For `some(x)`, the transformation acts on `x` and wraps the result back into `some`. An implementation of `mapOption` that arbitrarily turns `some` into `none` in some cases might still type-check, but would break the laws.

### 5.2. Why Are Functor Laws Needed When Building Generic APIs?

Suppose a library defines a function that lifts a computation into any type supporting `map`. Callers expect pipelines like the following to have the same result by contract:

```text
F<A> -- map(f) --> F<B> -- map(g) --> F<C>

  equivalent to

F<A> ---------- map(g ∘ f) --------> F<C>
```

This law gives a sound basis for **extracting functions**, **fusing transformation steps**, or **reorganizing pipelines**. Without the law, the same type interface could be interpreted in unexpected ways; every generic transformation would have to inspect the details of each instance.

The Functor laws do **not** dictate whether data is evaluated eagerly or lazily. A context may compute values immediately or describe a computation to be executed when a consumer demands it. Evaluation strategy and side-effect management must be designed and documented separately.

## 6. Monad: Laws for Chaining Contextual Computations

When a step can fail or return a new context, `map` is often insufficient to chain steps directly.

For example:

```text
parseNumber : string → Result<number>
validate   : number → Result<number>
```

If we use `map` to lift `validate` onto a `Result<number>`, we end up with a nested context `Result<Result<number>>`. An operation like `flatMap` (also called `bind` or `chain`) lets us sequence steps and **flatten exactly one layer of context**.

With `of` (putting a pure value into the context) and `flatMap`, the three fundamental Monad laws are:

```text
1. Left identity:
   flatMap(of(a), f) ≈ f(a)

2. Right identity:
   flatMap(ma, of) ≈ ma

3. Associativity:
   flatMap(flatMap(ma, f), g)
   ≈ flatMap(ma, x => flatMap(f(x), g))
```

Here `f : A → M<B>` and `g : B → M<C>`. The associativity law concerns **how chaining steps are grouped**, not allowing `f` and `g` to be arbitrarily reordered.

### 6.1. Building `Result` with `flatMap`

```ts
type Result<A, E> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

const ok = <A, E = string>(value: A): Result<A, E> =>
  ({ tag: "ok", value });

const err = <E, A = never>(error: E): Result<A, E> =>
  ({ tag: "err", error });

function flatMapResult<A, B, E>(
  input: Result<A, E>,
  next: (value: A) => Result<B, E>,
): Result<B, E> {
  return input.tag === "ok"
    ? next(input.value)
    : input;
}

function parsePositiveInt(raw: string): Result<number, string> {
  if (!/^[0-9]+$/.test(raw)) {
    return err("Must be a non-negative digit string");
  }
  const n = Number(raw);
  if (!Number.isSafeInteger(n) || n === 0) {
    return err("Must be a safe positive integer");
  }
  return ok(n);
}

function requirePort(n: number): Result<number, string> {
  return n <= 65535
    ? ok(n)
    : err("Port must be in range 1..65535");
}

const parsed = parsePositiveInt("8080");
const checked = flatMapResult(parsed, requirePort);
// checked = { tag: "ok", value: 8080 }

const invalid = flatMapResult(
  parsePositiveInt("99999"),
  requirePort,
);
// invalid = { tag: "err", error: "Port must be in range 1..65535" }
```

If the input is `err`, `flatMapResult` preserves the error without calling `next`. If the input is `ok`, the next function decides whether to continue succeeding or fail. Each computation operates on explicit values, enabling independent testing.

### 6.2. Reading the Three Monad Laws Through Practical Scenarios

- **Left identity:** wrapping a value in `ok` and then applying step `f` must match calling `f` directly with that value. The initial wrapper must not inject extra behavior.
- **Right identity:** appending a step that "just re-wraps with `ok`" must not alter the result, including in the error case.
- **Associativity:** chaining `parse`, `validate`, `transform` by "grouping the first two steps" or "grouping the last two steps" must preserve the same success/error flow.

If a `flatMap` instance arbitrarily drops errors, mutates inputs, logs differently depending on grouping, or repeats an already-executed step, law-based refactorings may no longer be safe.

**Not every API with a method named `flatMap` is automatically a Monad.** One must identify `of`, specify how `flatMap` behaves, and prove or test the laws. In models with effects (I/O, asynchrony, state), the notion of equivalence must account for how effects are represented and observed; comparing only the final value is not enough.

## 7. Laws Make Optimizations and Refactorings Justifiable

Laws are useful because they allow a developer or tool to transform expression structure while still knowing **what must be preserved**.

| Transformation | Idea | Conditions to check |
| --- | --- | --- |
| `map(id, xs)` to `xs` | Remove a no-op step | Identity law; no observable effects to preserve |
| `map(g, map(f, xs))` to `map(g ∘ f, xs)` | Fuse two `map` passes | Composition law, pure functions, and matching API semantics |
| `filter(p).filter(q)` to `filter(x => p(x) && q(x))` | Combine filter conditions | Pure predicates depending only on the element; check short-circuiting and iterator behavior |
| `fold` under different groupings | Aggregate by chunk or tree | Associative combine; identity seed; preserve order if not commutative |
| Re-parenthesizing `flatMap` chains | Reorganize a contextual pipeline | Monad associativity law |

Take filtering as an example:

```ts
const numbers = [1, 2, 3, 4, 5, 6];

const positive = (n: number): boolean => n > 0;
const even = (n: number): boolean => n % 2 === 0;

const twoPasses = numbers.filter(positive).filter(even);
const onePass = numbers.filter((n) => positive(n) && even(n));

// Both twoPasses and onePass are [2, 4, 6].
```

For pure predicates that depend only on the element value, fusing is sound and typically avoids creating an intermediate array. However, if a callback reads `index`, writes logs, or depends on positions in the **filtered array** of the second step, the two versions can behave differently. This illustrates that **laws only have power when contracts and assumptions are stated explicitly**.

### 7.1. Laws Do Not Mean "Reorder Arbitrarily"

Associativity allows changing **parenthesization** but does not automatically allow changing order:

```text
(a ⊕ b) ⊕ c  =  a ⊕ (b ⊕ c)      -- Associativity

a ⊕ b        =  b ⊕ a            -- Commutativity (a different law)
```

For instance, grouped string concatenation still produces `"abc"` if the order `a`, `b`, `c` is preserved. Switching to `"bac"` changes the result. A distributed aggregator that executes in arbitrary order must rely on **additional properties** or an order-preserving mechanism rather than invoking associativity alone.

## 8. Lawful Equivalence Does Not Necessarily Mean "Identical" at Runtime

To apply laws accurately, we must be explicit about what we are observing.

### 8.1. Value Equality Does Not Imply Reference Equality

```ts
const original = [1, 2, 3];
const mapped = original.map((x) => x);

original === mapped; // false: two array objects with different references.

// Yet both contain [1, 2, 3] in the same order.
```

A Functor law for lists typically speaks about **logical contents and structure**, not requiring the runtime to reuse the exact old object. If an API requires stable references for caching or UI optimization, that is an **additional contract** beyond the value-level laws.

### 8.2. Floating-Point Numbers Can Violate Mathematical Laws

```ts
const a = 1e16;
const b = -1e16;
const c = 1;

(a + b) + c; // 1
a + (b + c); // 0
```

Both expressions have the same terms but different groupings. JavaScript `Number` uses floating-point arithmetic with rounding; addition does not satisfy exact associativity across its entire domain.

If using an additive Monoid to batch monetary data, one must consider the **monetary representation type** (safe integers, `BigInt`, or exact decimals), domain bounds, and rounding rules. For sums with acceptable error, a **tolerance** may be specified for comparisons; that tolerance must be a business decision, not a substitute for proving an exact law.

### 8.3. Laziness, Errors, and Termination

An eager pipeline may evaluate all elements when constructing an array; a lazy pipeline may compute only when a consumer demands elements. Therefore, even when pure functions produce the same values if they run to completion, the two implementations can differ in **when errors are thrown, memory usage, number of elements consumed, and whether they terminate**.

For example, fusing `map` across two lazy sources may preserve the Functor laws for **values observed on demand**, yet which computations ran and when they ran must still be interpreted according to the specific lazy semantics. Laws do not eliminate the need for resource management or side-effect handling.

## 9. Designing and Verifying Laws for a New API

Suppose you are building a `Box<A>` library with a `map` method. To let users rely on it as a Functor:

1. **Define the notion of equivalence.** Are two `Box` instances considered equivalent by inner value, order, errors, or identity?
2. **State the type contract.** `map` takes `A → B` and returns `Box<B>`; if `flatMap` exists, specify what kind of context it flattens.
3. **Write the laws as equations.** For Functor: identity and composition. For Monoid: associativity and two-sided identity. For Monad: the three `flatMap` laws.
4. **State the assumptions.** Must passed-in functions be pure? Can they mutate shared state? Can inputs fail to terminate or throw exceptions?
5. **Test edge cases.** Empty values, single elements, multiple elements, errors, nested data, large numbers, `NaN`, or special values if the API supports them.
6. **Use generative testing when appropriate.** Property-based test suites generate many representative inputs and functions, helping uncover counterexamples without replacing a proof for all values.
7. **Document the laws in the API docs.** Maintainers need to know which optimizations/refactorings are allowed and under what conditions.

### 9.1. A Test Illustrating the Functor Laws

Self-contained example assuming `Option`, `mapOption`, and `id` as defined in section 5:

```ts
import assert from "node:assert/strict";

const inputs: Option<number>[] = [
  none,
  some(0),
  some(1),
  some(-2),
  some(100),
];

const f = (n: number): number => n * 2;
const g = (n: number): number => n + 3;

for (const input of inputs) {
  // Identity: map(id) is structurally and content-equivalent.
  assert.deepStrictEqual(mapOption(input, id), input);

  // Composition: map(g) after map(f) matches map(g ∘ f).
  const sequential = mapOption(mapOption(input, f), g);
  const combined = mapOption(input, (n) => g(f(n)));
  assert.deepStrictEqual(sequential, combined);
}
```

These are **example tests** for a few cases, not a formal proof. To exercise more inputs, property-based testing can be used with generators for `Option<A>` and suitable sets of pure functions. For laws over infinite domains, finite testing only helps detect violations; a definition-based proof still provides complementary assurance.

### 9.2. Sketching a Proof of the Functor Laws for `Option`

There are only two cases:

- If `option = none`, every call `mapOption(none, f)` returns `none`. Both identity and composition hold because both sides evaluate to `none`.
- If `option = some(x)`, `mapOption(some(x), id) = some(id(x)) = some(x)`. For composition, the left-hand side is `some(g(f(x)))` and the right-hand side is also `some(g(f(x)))`.

Because these two cases cover every `Option` by definition, the laws hold for **pure functions** under structural equivalence of values. This brief proof shows the benefit of having clearly defined data structures and functions without hidden state.

## 10. Laws Support API Design, Not Replace Business Meaning

An API can be **law-abiding yet still solve the wrong problem**. For example, string concatenation obeys the Monoid laws, yet using it to concatenate fields containing sensitive information into logs can still be wrong from a business perspective. Similarly, a statistical model using `(total, count)` allows mathematically safe group merging, yet still requires rules for data filtering, missing data, and arithmetic bounds.

Conversely, a transformation that intentionally **does not satisfy a certain law** can still be useful; the key is **not labeling it as a law-abiding structure it does not satisfy**. A `reverseMap` function can be provided explicitly as a "transform then reverse" operation rather than substituting for standard `map`.

For language-level functional programming models, it helps to remember three layers of responsibility:

- **Types:** guarantee input/output shapes and expressible calls.
- **Laws:** guarantee transformations and combinations preserve promised semantic relationships.
- **Business and environment requirements:** determine data validity, side-effect boundaries, numeric precision, performance, and resources.

When all three layers are clear, generic libraries are easier to use, implementation changes are easier to verify, and readers have a sound basis for reasoning without executing every case.

## 11. Self-Check Questions and Exercises

**Exercise 1 — Signatures and laws.** Why does `badMap` at the beginning still have type `(A[], A → B) → B[]` yet cannot be considered a law-abiding `map` for lists? Explicitly state the violated law and the smallest counterexample you can find.

**Exercise 2 — Associative or commutative?** For string concatenation `+`, check:

```text
(a + b) + c = a + (b + c)

a + b = b + a
```

Which equation holds for all strings? Which fails? How does that affect aggregating data across multiple machines?

**Exercise 3 — Monoid for reporting.** Create a `Monoid` for `Stats` containing `total` and `count`. Compute the average of `[4, 6, 8, 10]` from the aggregated result and explain why averages should not be merged by averaging two group means while ignoring group sizes.

**Exercise 4 — Functor.** For `Option` in section 5, briefly prove the two Functor laws by analyzing `none` and `some(x)` separately.

**Exercise 5 — Monad.** For `Result` in section 6, explain why:

```text
flatMapResult(err("broken"), f)
```

must preserve the error to maintain the computation-chaining contract. Pick one of the three Monad laws and verify it specifically on an `err` value.

**Exercise 6 — Side effects.** Both `map(f).map(g)` and `map(g ∘ f)` return the same array. If both `f` and `g` write logs, why is that still insufficient to claim the two programs are observationally equivalent?

**Exercise 7 — Floating-point.** Evaluate `(1e16 + -1e16) + 1` and `1e16 + (-1e16 + 1)` in JavaScript. What do the results say about changing parentheses when aggregating data by group?

### Suggested Answers

- **Exercise 1:** `badMap([1, 2], id) = [2, 1]`, which differs from `[1, 2]`; violates the identity law.
- **Exercise 2:** String concatenation is associative but not commutative. Grouping can change, while input order must be preserved.
- **Exercise 3:** Combine via `{total: a.total+b.total, count: a.count+b.count}` with seed `{total: 0, count: 0}`; total `28`, element count `4`, average `7`.
- **Exercise 4:** `none` stays unchanged; `some(x)` pushes `id` or `g ∘ f` inside exactly as defined.
- **Exercise 5:** On `err`, `flatMapResult` does not invoke `f`, so the right identity law returns the same error.
- **Exercise 6:** The interleaving order of logs differs; final values do not capture all observable side effects.
- **Exercise 7:** Results are `1` and `0` respectively; floating-point is not strictly associative across its entire domain.

## Conclusion

**Algebraic laws are semantic contracts that enable generic transformations to be reasoned about and composed reliably.** Type signatures only describe how to call operations; the identity, composition, and associativity laws describe relationships that must hold when restructuring expressions. Functor and Monad use these laws to standardize transformations and contextual chaining; Monoid enables aggregating data with an associative operation and an identity element. When applying them to software, always clarify the notion of equivalence, purity, numeric bounds, and side effects before relying on laws to refactor or optimize.