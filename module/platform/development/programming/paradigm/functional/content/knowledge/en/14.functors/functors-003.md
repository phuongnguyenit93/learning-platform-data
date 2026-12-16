# The Identity Law and the Composition Law

In **Functional Programming**, a **Functor** is a model that allows applying a transformation function to values inside a context. For an array, the context is multiple elements; for `Option`, the context is "a value that may or may not be present." We often see an operation named `map` or `fmap`, yet **a data type having a `map` method is not necessarily a true Functor**.

A Functor is characterized by **two algebraic laws**: the **identity law** and the **composition law**. They ensure that the mapping operation does not alter the meaning of the context on its own, while respecting how functions compose. Understanding these two laws helps us use pure functions, immutable data, function composition, and pipeline refactoring while still being able to reason about results.

## Learning Objectives

After this lesson, you will be able to:

1. State the conceptual signature of `map` and explain the meaning of `F<A>`.
2. State, demonstrate with simple cases, and check **identity** and **composition**.
3. Apply both laws to arrays and the `Option` type.
4. Spot a mapper that violates the laws even when its name and type look plausible.
5. Explain when replacing two `map` calls with a single composed `map` is safe.

## 1. Problem Statement: Functors Map Functions into Contexts

Suppose `A` and `B` are data types and `f: A \rightarrow B` is a transformation function. The notation `F<A>` describes holding, wrapping, or organizing values of type `A` under a context `F`. The mapping operation has the conceptual signature:

\[
\operatorname{map}:(A\rightarrow B)\rightarrow F<A>\rightarrow F<B>.
\]

Interpretation: given a function `A → B` and a value in context `F<A>`, we obtain a result in `F<B>`. In TypeScript, concrete signatures can look like:

```ts
// An array of numbers is transformed into an array of strings.
const labels: string[] = [1, 2, 3]
  .map(n => "Number " + n);
// ["Number 1", "Number 2", "Number 3"]

// General shape (not direct TypeScript syntax):
// map: (A -> B, F<A>) -> F<B>
```

The function `n => "Number " + n` only knows about **a single element**. The `map` method handles traversing the array's elements. If we replace the array with `Option<A>`, then `map`'s job is handling the presence or absence of a value.

Not every Functor is a physical "box" holding data. In category theory, a Functor maps both **objects** and **morphisms**, preserving identity and composition. In functional programming, we usually approach it via a `map` operation of the appropriate type shape that **must satisfy both laws**.

## 2. The Identity Law

The identity function returns whatever value it receives:

\[
\mathrm{id}(x)=x.
\]

The Functor identity law:

\[
\boxed{\operatorname{map}(\mathrm{id},fa)\equiv fa}
\]

for all `fa : F<A>`. In Haskell, this is often written `fmap id = id`.

**Meaning:** mapping a function that does not change values must leave **the meaning of the data in the context unchanged**. A mapper must not silently drop elements, duplicate elements, reverse order, or turn a missing-data state into a present state while mapping `id`.

### 2.1. Example with Arrays

```ts
const identity = <T>(value: T): T => value;

const original = [4, 7, 9];
const mapped = original.map(identity);

// mapped contains [4, 7, 9].
console.log(mapped === original); // false
```

The comparison `mapped === original` returns `false` because `Array.prototype.map` returns **a different array object**. The identity law speaks about **semantic equivalence**, such as having the same length and the same elements in the same order, rather than requiring reference identity.

For *dense arrays* of numbers, we can compare them as follows:

```ts
function sameNumbers(
  a: readonly number[],
  b: readonly number[]
): boolean {
  return a.length === b.length &&
    a.every((value, index) => Object.is(value, b[index]));
}

console.log(sameNumbers(original, mapped)); // true
```

The function `sameNumbers` is used here for **dense arrays of numbers**. Sparse arrays, nested structures, or data with custom comparison rules require an appropriate equivalence relation.

### 2.2. Why Is This Law Useful?

Suppose a pipeline has a `.map(identity)` step. If the mapper obeys the identity law, we can remove that step while **preserving the semantic value** of the result.

```text
map(identity, values)  ≡  values
```

This law makes transformations easy to simplify and lets us reason about composed functions without tracing every loop inside the structure.

## 3. The Composition Law

Given:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C.
\]

The composition of two functions, written `g\circ f`, means running `f` **first**, then running `g`:

\[
(g\circ f)(x)=g(f(x)).
\]

The composition law:

\[
\boxed{\operatorname{map}(g,\operatorname{map}(f,fa))
\equiv
\operatorname{map}(g\circ f,fa)}.
\]

In Haskell:

```haskell
fmap (g . f) = fmap g . fmap f
```

**Meaning:** mapping `f` over a context and then mapping `g` must be equivalent to composing `g` and `f` first and then mapping once.

```text
F<A> -- map(f) --> F<B> -- map(g) --> F<C>
  |                                   ^
  |                                   |
  +------------- map(g ∘ f) ----------+

Both transformation paths produce equivalent results.
```

### 3.1. Arithmetic Example

```ts
const addTwo = (n: number): number => n + 2;
const double = (n: number): number => n * 2;

const xs = [1, 3, 5];
const twoSteps = xs.map(addTwo).map(double);
const oneStep = xs.map(n => double(addTwo(n)));

// Both contain [6, 10, 14].
```

The order remains **add 2 then multiply by 2**. The composition law **does not allow swapping** the two functions:

```ts
double(addTwo(1)); // 6
addTwo(double(1)); // 4
```

Composition and commutativity are two different concepts. A Functor preserves composition; the law never claims `g(f(x)) = f(g(x))`.

### 3.2. An Application: Map Fusion

In a data pipeline, replacing:

```ts
const oldResult = xs.map(addTwo).map(double);
```

with:

```ts
const newResult = xs.map(n => double(addTwo(n)));
```

can avoid allocating an intermediate array. This is an example of **map fusion**: merging two mapping steps into a single mapping using function composition.

The condition to check is **whether the transformation functions are pure**. With callbacks that produce side effects, the two forms can differ in execution order:

```ts
const f = (n: number) => {
  console.log("f(" + n + ")");
  return n + 1;
};

const g = (n: number) => {
  console.log("g(" + n + ")");
  return n * 2;
};

const data = [1, 2];

// data.map(f).map(g):
// f(1), f(2), g(2), g(3)

// data.map(n => g(f(n))):
// f(1), g(2), f(2), g(3)
```

The two array results may hold the same values, yet **the log order differs**. Therefore, when using Functor laws to substitute program expressions, we must clarify what "observational equivalence" means, especially with side effects, errors, and mutable state.

## 4. Building the `Option` Functor Ourselves

To avoid depending solely on arrays, we model an `Option<A>` data type with **two cases**: a present value `some` or an absent value `none`.

```ts
type Option<A> =
  | Readonly<{ kind: "none" }>
  | Readonly<{ kind: "some"; value: A }>;

const none = <A>(): Option<A> => ({ kind: "none" });

const some = <A>(value: A): Option<A> => ({
  kind: "some",
  value
});

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B
): Option<B> {
  if (option.kind === "none") {
    return none<B>();
  }

  return some(f(option.value));
}
```

Key point: if the input is `none`, the mapper returns `none` **without calling `f`**. If it has `some(value)`, the mapper transforms only the inner value while preserving the `some` branch.

### 4.1. Identity Law on `Option`

```ts
const id = <T>(x: T): T => x;

const withScore: Option<number> = some(8);
const withoutScore: Option<number> = none<number>();

const mappedScore = mapOption(withScore, id);
const mappedNone = mapOption(withoutScore, id);

// mappedScore = { kind: "some", value: 8 }
// mappedNone = { kind: "none" }
```

Case-by-case explanation:

- For `some(x)`: `mapOption(some(x), id) = some(id(x)) = some(x)`.
- For `none`: `mapOption(none, id) = none`.

This is **reasoning over the entire structure** of `Option`, because the type has only these two forms.

### 4.2. Composition Law on `Option`

```ts
const toLabel = (score: number): string => score + "/10";
const highlight = (label: string): string => "[" + label + "]";

const nestedMaps = mapOption(
  mapOption(withScore, toLabel),
  highlight
);
const composedMap = mapOption(
  withScore,
  score => highlight(toLabel(score))
);

// Both: { kind: "some", value: "[8/10]" }.

const absentNested = mapOption(
  mapOption(withoutScore, toLabel),
  highlight
);
const absentComposed = mapOption(
  withoutScore,
  score => highlight(toLabel(score))
);

// Both: { kind: "none" }.
```

In the `some(x)` case, both paths produce `some(g(f(x)))`. In the `none` case, both paths produce `none` without calling the callbacks. Thus, for pure functions, we have a complete explanation of why `mapOption` satisfies the composition law.

This model also aligns with **immutable data**: rather than mutating the existing `Option` value, it constructs a new result representing the transformation. Having callbacks know only about type `A` or `B` decouples pure computation from context-handling mechanics.

## 5. Counterexample: Having `map` Yet Breaking the Laws

Not every function with a matching signature is a valid Functor mapping. Consider a mapper that always reverses the array after transforming it:

```ts
function mapAndReverse<A, B>(
  values: readonly A[],
  transform: (value: A) => B
): B[] {
  return values.map(transform).reverse();
}

const source = [1, 2, 3];
const changed = mapAndReverse(source, n => n);

// changed = [3, 2, 1], different from source = [1, 2, 3].
```

Applying the identity function does not preserve order in the array:

\[
\operatorname{mapAndReverse}(\mathrm{id},[1,2,3])
=[3,2,1]\not\equiv[1,2,3].
\]

Thus `mapAndReverse` **violates the identity law**. In an ordered array context, changing element order alters the meaning of the data.

### 5.1. Passing Identity Does Not Guarantee Passing Composition

A mapper can return the right result when given `id` yet fail on other functions. To see this, consider a function that intentionally applies the callback **twice**:

```ts
// Illustrated on number -> number only; not a general polymorphic fmap.
function mapTwice(
  values: readonly number[],
  transform: (n: number) => number
): number[] {
  return values.map(n => transform(transform(n)));
}

const idNumber = (n: number): number => n;
const plusOne = (n: number): number => n + 1;
const timesTwo = (n: number): number => n * 2;

mapTwice([1], idNumber); // [1]

const left = mapTwice(
  mapTwice([1], plusOne),
  timesTwo
); // [12]

const right = mapTwice(
  [1],
  n => timesTwo(plusOne(n))
); // [10]
```

The left side proceeds `1 → 2 → 3 → 6 → 12`; the right side proceeds `1 → 2 → 4 → 5 → 10`. Hence the two sides of the composition law are **not equivalent**.

At the same time, `mapTwice` accepts only `number → number` and therefore does not satisfy the polymorphic signature `map: (A → B) → F<A> → F<B>`; this example is used to isolate and illustrate the role of **checking composition**. Testing `map(id, x)` alone is not sufficient.

### 5.2. "Preserving Structure" Is the Intuition; the Two Laws Are the Criterion

For `Array`, preserving context usually means not removing, adding, or reordering elements. For `Option`, preserving context means not fabricating `some` out of `none`. However, **not every Functor is a container in the ordinary sense**; "preserving shape" is a helpful intuition, while the identity and composition laws are the exact criteria.

## 6. The `≡` Symbol: Equivalence in What Sense?

The two laws use `≡` instead of `===` because **reference identity** does not always express semantic equivalence.

```ts
const a = [10, 20];
const b = a.map(x => x);

console.log(a === b); // false: two different objects.
console.log(a.length === b.length); // true
console.log(a[0] === b[0]); // true
console.log(a[1] === b[1]); // true
```

For number arrays, we can compare lengths and positional values. For `Option<number>`, we compare both the `kind` tag and the value inside `some`. For sets, we usually compare members regardless of iteration order.

In real systems, comparison conditions also depend on:

- **Data types:** sparse arrays, nested objects, `NaN`, `-0`, immutable vs. mutable objects.
- **Side effects:** logging, reading the clock, mutating variables, network access, or database writes.
- **Evaluation strategy:** callbacks may run at different times when fusing two `map` passes into one, or when switching eager for lazy.
- **Numeric domain:** floating-point operations can encounter rounding differences or edge cases; laws must be evaluated under actual semantics.

In functional programming, **pure functions** and immutable data enable value comparison to reflect program behavior accurately. A change that keeps the same result array while changing the order of network requests is **not automatically** a whole-system equivalence transformation.

## 7. Testing the Two Functor Laws

In essence, a law is a statement quantified over **all** appropriate values and functions. Testing a handful of cases helps catch bugs; a finite set of cases does not constitute a general proof. Nevertheless, law testing is very useful when developing a library that provides `map`.

### 7.1. Testing Arrays

Using `sameNumbers` defined in section 2:

```ts
const examples: readonly (readonly number[])[] = [
  [],
  [0],
  [1, 2, 3],
  [-4, 0, 7]
];

const idNumber = (n: number): number => n;
const f = (n: number): number => n + 2;
const g = (n: number): number => n * 3;

for (const xs of examples) {
  if (!sameNumbers(xs.map(idNumber), xs)) {
    throw new Error("Identity law violation");
  }

  const separate = xs.map(f).map(g);
  const composed = xs.map(n => g(f(n)));
  if (!sameNumbers(separate, composed)) {
    throw new Error("Composition law violation");
  }
}
```

The test snippet above covers only the listed arrays and functions. With **property-based testing**, a test suite can generate many more arrays, edge values, and pure transformation functions. Results still must be interpreted within the bounds of the tested cases.

### 7.2. Testing `Option`

Using the `Option` type and `mapOption` from section 4:

```ts
function sameOptionNumber(
  a: Option<number>,
  b: Option<number>
): boolean {
  if (a.kind !== b.kind) return false;
  if (a.kind === "none") return true;
  return b.kind === "some" && Object.is(a.value, b.value);
}

const options: readonly Option<number>[] = [
  none<number>(),
  some(0),
  some(4),
  some(-3)
];

const idNumber = (n: number): number => n;
const plusOne = (n: number): number => n + 1;
const square = (n: number): number => n * n;

for (const option of options) {
  if (!sameOptionNumber(mapOption(option, idNumber), option)) {
    throw new Error("Option identity violation");
  }

  const separate = mapOption(
    mapOption(option, plusOne),
    square
  );
  const composed = mapOption(
    option,
    n => square(plusOne(n))
  );

  if (!sameOptionNumber(separate, composed)) {
    throw new Error("Option composition violation");
  }
}
```

For `Option`, a stronger argument than finite testing is **two-case analysis**:

| State | Identity | Composition |
|---|---|---|
| `none` | `map(none,id)=none` | Both sides are `none` |
| `some(x)` | `some(id(x))=some(x)` | Both sides are `some(g(f(x)))` |

Because `Option` has only these two structural variants, case-by-case reasoning explains why both laws are preserved for pure functions on valid domains.

## 8. Applying the Laws in Software Design

If you are building a structure with `map`, ask these questions:

1. **What does context `F` represent?** An ordered list, a possibly missing value, or another kind of structure?
2. **What does the mapper do to the value and the context?** Does it arbitrarily add, drop, alter metadata, or reorder elements?
3. **Does `map(id, value) ≡ value` always hold?** If not, the identity law has been violated.
4. **Does `map(g, map(f, value)) ≡ map(g ∘ f, value)` always hold?** If not, the composition law has been violated.
5. **Are functions `f` and `g` pure?** If not, side effects must be considered before optimizing via the laws.
6. **Is input data kept immutable and can results be compared semantically?** TypeScript's `Readonly` only enforces type-check constraints and does not freeze objects at runtime.

A lawful Functor gives users the ability to reason using general equations rather than knowing every internal implementation detail. This supports function composition, computation over data structures, and building predictable APIs.

### 8.1. Do Not Confuse `map` with `flatMap`

A Functor applies a function of shape `A → B` inside a context. If the function itself returns **a new context** (`A → Option<B>`), ordinary mapping produces a nested context:

```ts
const safeInverse = (n: number): Option<number> =>
  n === 0 ? none<number>() : some(1 / n);

const nested = mapOption(some(5), safeInverse);
// { kind: "some",
//   value: { kind: "some", value: 0.2 } }
```

To combine and flatten two context layers, we usually need `flatMap`/`chain`, associated with **Monad** concepts. This is a next step in functional programming thinking, not a replacement for the two Functor laws examined here.

## 9. Self-Check Exercises

**Question 1.** Write the two Functor laws using `map` notation and explain why `numbers.map(id) === numbers` can be `false` even when the identity law holds.

**Question 2.** Given `f(x)=x+3` and `g(x)=x*2`, compute `[1,2].map(f).map(g)` and write an equivalent expression using a single `map` call.

**Question 3.** Why does a mapper that always reverses a list after applying a function fail to satisfy the Functor laws on ordered arrays?

**Question 4.** For `none<number>()`, what must happen when calling `mapOption(none<number>(), x => x+1)`?

**Question 5.** In an application that writes logs, how can replacing two `map` passes with one composed `map` pass change observable behavior?

**Question 6.** A data type passes the check `map(id, fa) ≡ fa`. Is that enough to prove it is a lawful Functor? Why or why not?

<details>
<summary>Suggested Answers</summary>

1. Identity: `map(id, fa) ≡ fa`; composition: `map(g, map(f, fa)) ≡ map(g ∘ f, fa)`. Two arrays can be equivalent in content even with different object references.
2. `[8,10]`. Written as `[1,2].map(x => g(f(x)))`.
3. Because `map(id,[1,2,3])` becomes `[3,2,1]`, violating identity.
4. The result remains `none` and the callback is not called.
5. Two passes run `f` completely first and then run `g`; one composed pass runs `f` then `g` per element. Log or side-effect ordering changes.
6. Not enough. Composition must also be checked. `mapTwice` in section 5 gives a counterexample that satisfies identity yet fails composition.

</details>

## Key Takeaways

- **Functor** provides a way to map a function into a context and must obey the corresponding algebraic laws.
- **Identity law:** `map(id, fa) ≡ fa` — mapping the identity function does not alter the meaning of data in the context.
- **Composition law:** `map(g, map(f, fa)) ≡ map(g ∘ f, fa)` — mapping twice is equivalent to mapping once with the composed function.
- The two laws form the basis for reasoning about and refactoring **pure pipelines**; handling side effects, result comparisons, and runtime constraints still requires explicit control.
- Having a method named `map` or a matching type signature **does not automatically guarantee** a structure is a lawful Functor.
