# Functors and Context-Preserving `map`

In *functional programming*, we often work with values **inside a context**: a number that may or may not exist (`Option<number>`), a result that may succeed or fail (`Result<number, Error>`), or multiple values stored in a list (`Array<number>`). We want to **transform the inner value** while still respecting how that context operates.

**Functor** is the name of an abstract structure that provides a **function mapping** operation (*map*) over values inside a context, together with **two consistency laws**: the *identity* law and the *composition* law. Saying "`map` preserves context" helps build intuition for familiar Functors, but it must be understood accurately: **the exact manner of preservation is determined by the structure**; merely having a function named `map` is not enough to conclude that a structure obeys the Functor laws.

This lesson belongs to the **Functor** chapter of the **FUNCTIONAL_PROGRAMMING** module. The concepts connect to **pure functions**, **immutable data**, **higher-order functions**, **composition**, **recursion**, **lazy evaluation**, as well as the distinction between `map` and `flatMap` when studying **Monads**. Examples use TypeScript to clarify the ideas; mathematical notation serves as an abstract model and does not require any specific TypeScript library.

## 1. Seeing the "Value" and the "Context"

Let us start with an ordinary pure function:

```ts
const double = (value: number): number => value * 2;

double(5); // 10
```

When data is placed inside a context, we usually cannot apply a `number → number` function directly to the entire structure:

```ts
const numbers = [2, 5, 8];
// double(numbers); // Type error: number[] is not number.
```

Instead, we need a mechanism to "bring the function inside":

```ts
const doubled = numbers.map(double);
// [4, 10, 16]
```

`map` takes an **element transformation function** and returns the **resulting list**. The general view is:

```text
f:      A ---------------> B

map(f): F<A> -----------> F<B>
        |                   |
        context F           same kind of context F
```

The notation `F<A>` means "a value of type `A` inside context `F`." Here:

- `A` and `B` are the **types of the inner values**.
- `F` is the **way the context is organized**: `Array`, `Option`, `Result` with a fixed error type, `Tree`, etc.
- `map` takes a transformation `A → B` and produces a transformation `F<A> → F<B>`.

**Key distinction:** `map` often **changes the element type** from `A` to `B`, while keeping the **outer kind of context** (`Option` stays `Option`, `Array` stays `Array`). "Preserving" does not mean values, references, or all implementation details must stay identical.

| Context | Before `map` | After `map` | Important property preserved |
| --- | --- | --- | --- |
| List | `[2, 5]` | `["2", "5"]` | Order and number of element positions in a standard list |
| `Option` | `Some(5)` | `Some("5")` | `Some` branch remains `Some` |
| `Option` | `None` | `None` | Missing-value branch remains missing |
| `Result` | `Ok(5)` | `Ok("5")` | Success branch remains success |
| `Result` | `Err("invalid")` | `Err("invalid")` | Error branch and error details are preserved |
| Binary tree | Leaf node containing `5` | Leaf node containing `"5"` | Shape of branches and leaf nodes |

The table above describes **common `map` implementations specifically defined in this lesson**, not an exhaustive mandatory list of every Functor that can exist.

## 2. The Type of `map`: Lifting a Function into a Context

At the model level, the mapping operation can be written as:

\[
\operatorname{map}_F : (A \to B) \to (F(A) \to F(B)).
\]

Some APIs swap the parameter order to `(F<A>, A → B) → F<B>`. The idea is equivalent: **given a transformation on values, obtain a transformation on contextualized values**.

In TypeScript, this can be illustrated with arrays:

```ts
function mapArray<A, B>(
  items: readonly A[],
  transform: (value: A) => B
): B[] {
  return items.map(transform);
}

const countDigits = (n: number): number => String(n).length;

const lengths = mapArray([4, 12, 135], countDigits);
// [1, 2, 3]
```

For this call:

```text
A = number
B = number
F<A> = readonly number[]
F<B> = number[]
```

Or transforming into a different type:

```ts
const labels = mapArray([3, 7], n => `#${n}`);
// labels: string[]; result ["#3", "#7"]
```

### A Functor Is More Than a `map` Function

In *category theory*, a Functor maps **objects** of a category to objects of a category and maps **morphisms/arrows** appropriately. When translated to functional programming, we usually focus on **types** and **pure functions** between them. A Functor must respect identity and composition.

Therefore, two elements are required when speaking of a programming Functor:

1. **A way to map** a function `A → B` into an operation on `F<A>` and `F<B>`.
2. **Laws** enabling us to prove that the mapping is consistent with identity and composition.

Method names like `map`, `fmap`, `Select`, or others are merely API choices. A method named `map` that breaks the laws is **not** a valid Functor implementation in the sense considered here.

### TypeScript and Limitations in Expressing `F`

The notation `F<A>` in this lesson is conceptual. TypeScript has generics, but **no built-in general higher-kinded type syntax** that lets you write a plain `interface Functor<F>` with `F<A>` for every `F`. Libraries can simulate this via specific type-level encodings; here we write `mapOption`, `mapResult`, and `mapTree` so examples are self-contained and readable without a library.

## 3. Foundational Example: `Option` Preserves Presence or Absence

`Option<T>` models the possibility that a value is **present** or **absent**:

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

const some = <T>(value: T): Option<T> => ({
  tag: "some",
  value
});

const none = <T>(): Option<T> => ({ tag: "none" });
```

Defining the mapping operation:

```ts
function mapOption<A, B>(
  option: Option<A>,
  transform: (value: A) => B
): Option<B> {
  if (option.tag === "none") {
    return { tag: "none" };
  }

  return {
    tag: "some",
    value: transform(option.value)
  };
}
```

Applying it:

```ts
const price = some(125);
const formatted = mapOption(price, value => `${value} đ`);
// { tag: "some", value: "125 đ" }

const missingPrice: Option<number> = none<number>();
const missingFormatted = mapOption(
  missingPrice,
  value => `${value} đ`
);
// { tag: "none" }
```

Two properties are readily observable:

- With `Some(value)`, `mapOption` calls `transform` **once** on that value and returns `Some` containing the result (assuming the callback terminates normally).
- With `None`, there is **no value to transform**, so `mapOption` returns `None`; the callback **is not called**.

```ts
let calls = 0;

const absent = mapOption(none<number>(), n => {
  calls += 1;
  return n * 2;
});

// absent.tag === "none"
// calls === 0
```

The call-counting snippet uses a side effect **solely for observation**. In functional-style design, callbacks passed to `map` should be **pure and terminating** so the laws hold meaningfully with respect to value equivalence.

### What Exactly Does "Preserving Context" Mean Here?

`mapOption` **does not invent a value when missing**, does not turn `None` into `Some`, and does not erase presence when the callback returns a valid value. It only transforms the **content of `Some`**. If the callback has type `A → B`, `mapOption` has type `Option<A> → Option<B>`.

Suppose a product has no selling price:

```ts
const currentPrice: Option<number> = none();
const result = mapOption(currentPrice, n => n * 0.9);
```

`result` remains `None`. `map` itself does not decide a default price. If the business logic wants to apply a default price, it needs **another operation** that expresses that choice:

```ts
function getOrElse<T>(option: Option<T>, fallback: T): T {
  return option.tag === "some" ? option.value : fallback;
}

getOrElse(result, 0); // 0 (fallback policy chosen by the caller)
```

Keeping `None` is a structural decision; choosing `0` is a **business rule** that cannot be implicitly inferred from the Functor laws.

## 4. `Result` Preserves the Success and Error Paths

`Result<T, E>` distinguishes a **success value** from an **explicitly represented error**:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;
```

Holding the error type `E` fixed, we have a mapping operation over the success value:

```ts
function mapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => B
): Result<B, E> {
  if (!result.ok) {
    return { ok: false, error: result.error };
  }

  return {
    ok: true,
    value: transform(result.value)
  };
}
```

Example:

```ts
type ParseError = "EMPTY" | "INVALID";

const good: Result<number, ParseError> = {
  ok: true,
  value: 12
};

const bad: Result<number, ParseError> = {
  ok: false,
  error: "INVALID"
};

mapResult(good, n => n * 2);
// { ok: true, value: 24 }

mapResult(bad, n => n * 2);
// { ok: false, error: "INVALID" }
```

`mapResult` **preserves the error on the `Err` branch**. On `Ok`, it transforms the inner value. Diagram:

```mermaid
flowchart LR
    A["Result<A, E>"] --> B{"Current branch?"}
    B -->|Ok| C["Apply f: A → B"]
    C --> D["Ok(valueB)"]
    B -->|Err| E["Keep error: E"]
    E --> F["Err(error)"]
```

This is useful for separating **error handling** from **success-value transformation**. For instance, validation can return `Err("INVALID")`; subsequent `map` steps will not run their callbacks once an error is present.

**Do not misunderstand:** a callback passed to `mapResult` can still throw an exception if written that way; the `Result` type **does not automatically catch exceptions**. If `transform` itself can fail and return another `Result`, using `map` alone produces a **nested context**. That is why we will distinguish `map` from `flatMap` later.

## 5. `Array.map` Preserves the List Structure by Position

Arrays are the most familiar Functor in JavaScript/TypeScript: `map` visits existing element positions and computes the corresponding result elements.

```ts
const numbers = [1, 2, 3, 4];

const isEven = (n: number): boolean => n % 2 === 0;
const flags = numbers.map(isEven);
// [false, true, false, true]
```

We changed the **inner value type** from `number` to `boolean`; the array remains an array, elements stay in the **same order**, and the number of positions remains equal.

Compare with two other higher-order functions:

```ts
const data = [1, 2, 3, 4];

data.map(n => n * 10);               // [10, 20, 30, 40]
data.filter(n => n % 2 === 0);       // [2, 4]
data.flatMap(n => [n, n + 100]);     // [1, 101, 2, 102, 3, 103]
```

- `map` transforms **each element** inside the array context by a one-to-one rule.
- `filter` can **remove** elements, so the count may change.
- `flatMap` can **expand/merge** inner arrays, so the count may change.

`filter` and `flatMap` are both very useful, but they are **not the `map` operation of the array Functor** under consideration.

**JavaScript detail to know:** for a *sparse array* with empty slots (*holes*), `Array.prototype.map` skips the callback at empty slots and preserves corresponding holes in the result. `map` also returns a new array; in terms of reference identity, the result is not the original array object.

```ts
const original = [1, 2];
const copied = original.map(x => x);

copied !== original; // true: they are two different array objects.
```

Hence the Functor laws are read according to **appropriate observable value/structural equivalence**, rather than requiring two JavaScript objects to share `===`/`Object.is` identity.

## 6. `Tree.map` and the Idea of Preserving Tree Shape

A recursive data type illustrates structural intuition even more clearly than arrays. Consider a binary tree with branch nodes and leaf nodes:

```ts
type Tree<T> =
  | Readonly<{ tag: "leaf"; value: T }>
  | Readonly<{
      tag: "branch";
      left: Tree<T>;
      right: Tree<T>;
    }>;

function mapTree<A, B>(
  tree: Tree<A>,
  transform: (value: A) => B
): Tree<B> {
  if (tree.tag === "leaf") {
    return {
      tag: "leaf",
      value: transform(tree.value)
    };
  }

  return {
    tag: "branch",
    left: mapTree(tree.left, transform),
    right: mapTree(tree.right, transform)
  };
}
```

A sample tree:

```ts
const tree: Tree<number> = {
  tag: "branch",
  left: { tag: "leaf", value: 3 },
  right: {
    tag: "branch",
    left: { tag: "leaf", value: 5 },
    right: { tag: "leaf", value: 8 }
  }
};

const mappedTree = mapTree(tree, n => `#${n}`);

// mappedTree has leaves "#3", "#5", "#8".
// The number of branches, leaf positions, and how branches connect match tree.
```

Illustration:

```mermaid
flowchart LR
    subgraph A["Before map"]
      A0["Branch"] --> A1["Leaf: 3"]
      A0 --> A2["Branch"]
      A2 --> A3["Leaf: 5"]
      A2 --> A4["Leaf: 8"]
    end
    subgraph B["After map"]
      B0["Branch"] --> B1["Leaf: #3"]
      B0 --> B2["Branch"]
      B2 --> B3["Leaf: #5"]
      B2 --> B4["Leaf: #8"]
    end
```

Here `mapTree` preserves the **branch/leaf shape**, changing only the contents of the leaves. This is an intuitive illustration of how `map` transforms "inner values" without altering the enclosing structure.

**Practical trade-off:** the recursive example highlights the mathematical definition, but for very deep trees, JavaScript has call-stack limits. Production implementations may need iterative traversal strategies, structural sharing, and allocation profiling.

## 7. The Two Functor Laws: Core Conditions for `map`

A Functor does not merely have `map`; it must satisfy the **identity law** and the **composition law** for appropriate functions. These two properties allow us to reason consistently about pipeline composition.

In the formulas below, `≈` means **structural/observational equivalence under the model under consideration**. In TypeScript examples, we primarily compare pure immutable values and normal results, without requiring two newly created structures to have the same reference identity.

### 7.1. The *Identity Law*

Mapping with the identity function must not change the value under the chosen notion of equivalence:

\[
\operatorname{map}_F(\operatorname{id})(u) \approx u
\]

where:

\[
\operatorname{id}(x) = x
\]

Example:

```ts
const identity = <T,>(value: T): T => value;

const values = [2, 4, 6];

values.map(identity); // [2, 4, 6]
mapOption(some(5), identity); // Some(5)
mapOption(none<number>(), identity); // None
```

**Why is this law needed?** If passing every value through a do-nothing function changes nothing, the context must not spontaneously switch to another state. For example, a "mischievous" `mapOption` that turns `None` into `Some(defaultValue)` violates this law on `None`.

### 7.2. The *Composition Law*

Mapping with a composed function must be equivalent to mapping step by step:

\[
\operatorname{map}_F(g \circ f)(u)
\approx
\operatorname{map}_F(g)(\operatorname{map}_F(f)(u))
\]

Where:

\[
(g \circ f)(x) = g(f(x))
\]

Example:

```ts
const plusOne = (n: number): number => n + 1;
const square = (n: number): number => n * n;

const data = [1, 2, 3];

const separately = data
  .map(plusOne)
  .map(square);
// [4, 9, 16]

const combined = data
  .map(n => square(plusOne(n)));
// [4, 9, 16]
```

Both strategies yield the same **value** result because `plusOne` and `square` are pure functions that terminate normally on the example domain.

For `Option`:

```ts
const start = some(2);

const twoMaps = mapOption(
  mapOption(start, plusOne),
  square
);

const oneMap = mapOption(
  start,
  n => square(plusOne(n))
);

// Both results are Some(9).
```

For `None`, both sides yield `None`, and the callbacks are not executed.

### When Should We Be Cautious About the Laws?

In JavaScript, a callback can produce side effects:

```ts
const trace: string[] = [];

const f = (n: number) => {
  trace.push(`f(${n})`);
  return n + 1;
};

const g = (n: number) => {
  trace.push(`g(${n})`);
  return n * 2;
};

// [1, 2].map(f).map(g)
// Log: f(1), f(2), g(2), g(3).

// [1, 2].map(n => g(f(n)))
// Log: f(1), g(2), f(2), g(3).
```

The two expressions can produce the **same list of numbers**, yet **different log orders**. If side effects are an important observable behavior, the transformation "fuse two `map` calls into one" no longer preserves full behavior.

Therefore, when applying the Functor laws to prove properties or optimize pipelines:

- Prefer callbacks that are **pure** and **defined/terminating** on the inputs considered.
- Define the right notion of **equivalence** (values, structure, effect semantics) instead of only comparing references with `===`.
- Do not take the name `map` as proof. The laws must be examined from the **concrete definition** and runtime assumptions.

## 8. Counterexample: A `map` Operation That Violates the Laws

Suppose we define a custom `Box<T>` type:

```ts
type Box<T> = Readonly<{ value: T }>;
```

An expected, valid `map`:

```ts
function mapBox<A, B>(
  box: Box<A>,
  f: (value: A) => B
): Box<B> {
  return { value: f(box.value) };
}
```

It satisfies both laws on values, assuming the component functions are pure and terminating.

However, an implementation that "adds unrequested behavior" for `Option<number>` is wrong:

```ts
// COUNTEREXAMPLE ONLY: not a valid Option map.
function badMapOption(
  option: Option<number>,
  f: (n: number) => number
): Option<number> {
  if (option.tag === "none") {
    return { tag: "some", value: 0 };
  }

  return { tag: "some", value: f(option.value) };
}
```

Testing with the identity function:

```ts
const original: Option<number> = none<number>();
const afterIdentity = badMapOption(original, n => n);

// original:      None
// afterIdentity: Some(0) -- violates the identity law.
```

The problem is not producing `0` in itself, but **mutating the context** when asked only to apply the identity function to the content. Such a function may be useful for supplying a default value, yet it needs a **different name and contract** (such as `getOrElse`, `orElse`, or `recover`).

A common example that fails the composition law is a `map` implementation that **calls the callback inconsistently multiple times** or depends on external state. To verify accurately, counterexample functions and inputs must be provided, just as `None` was tested above.

## 9. Two Layers of Context: Mapping Twice Still Preserves Each Layer

Contexts can be nested:

```text
Option<Array<number>>
```

This means there **may be a list of numbers**, or **no list**. A single `mapOption` only traverses the **`Option` layer**; inside remains an array.

```ts
const maybeNumbers: Option<readonly number[]> =
  some([1, 2, 3]);

const mapped = mapOption(
  maybeNumbers,
  numbers => numbers.map(n => n * 10)
);

// Some([10, 20, 30])
```

If there is no list:

```ts
const missingNumbers: Option<readonly number[]> =
  none<readonly number[]>();

const mappedMissing = mapOption(
  missingNumbers,
  numbers => numbers.map(n => n * 10)
);

// None
```

`mapOption` preserves the **presence/absence** of the outer layer, while `Array.map` preserves the **list structure** of the inner layer. Two layers of `map` compose intentionally because each layer knows how to interpret its own context.

### `map` Does Not Automatically Remove a Context Layer

Consider a callback returning `Option<B>`:

```ts
const parseNonEmpty = (text: string): Option<string> =>
  text.trim().length === 0
    ? none<string>()
    : some(text.trim());

const nested = mapOption(
  some("  hi  "),
  parseNonEmpty
);
// nested: Option<Option<string>>
// Some(Some("hi"))
```

This is a valid result of `map`: we pass the value through the callback, without **merging** the two `Option` layers.

To chain steps that *can each fail to produce a value*, we typically use **`flatMap`/`bind`** instead of `map`. An example:

```ts
function flatMapOption<A, B>(
  option: Option<A>,
  f: (value: A) => Option<B>
): Option<B> {
  return option.tag === "some"
    ? f(option.value)
    : none<B>();
}

flatMapOption(some("  hi  "), parseNonEmpty);
// Some("hi"), not Some(Some("hi")).

flatMapOption(some("   "), parseNonEmpty);
// None
```

`flatMapOption` is an introductory example of how **Monads** support composing contextual computations, though naming a function `flatMap` is not enough to prove a structure is a Monad; the corresponding laws must be checked.

| Question | `map` | `Option`-style `flatMap` |
| --- | --- | --- |
| Callback type | `A → B` | `A → Option<B>` |
| Result type | `Option<B>` | `Option<B>` |
| If callback returns `Option<B>` | `Option<Option<B>>` | Flattened result `Option<B>` |
| When input is `None` | Keeps `None` | Keeps `None` |
| Purpose | Transform the inner value | Chain computations that may lack a result |

In the "Result type" row for `map`, `B` is the **actual return type** of the callback. If the callback returns `Option<C>`, setting `B = Option<C>` yields `Option<Option<C>>`.

## 10. A Functor Can Be an Environment-Dependent Context: `Reader`

Not every context looks like a physical container box. Given an environment type `Env`, we can view `Reader<Env, A>` as **a function from an environment to a value `A`**:

```ts
type Reader<Env, A> = (env: Env) => A;
```

Holding `Env` fixed, `mapReader` transforms the **result produced by the Reader**:

```ts
function mapReader<Env, A, B>(
  reader: Reader<Env, A>,
  f: (value: A) => B
): Reader<Env, B> {
  return env => f(reader(env));
}
```

Example:

```ts
type Config = Readonly<{ minAge: number }>;

const getMinAge: Reader<Config, number> =
  config => config.minAge;

const showMinAge = mapReader(
  getMinAge,
  age => `Minimum age: ${age}`
);

showMinAge({ minAge: 18 });
// "Minimum age: 18"
```

Here the preserved context is **"requiring the `Config` environment."** `map` does not strip the Reader's dependency on its environment; it **composes function `f` after `reader`**.

Assuming pure functions, identity and composition mappings are both valid:

```text
mapReader(reader, identity) ~ reader

mapReader(mapReader(reader, f), g)
  ~ mapReader(reader, x => g(f(x)))
```

Model-wise, this is an important example: **Functor is broader than the concept of a "container."** A context can be a computation awaiting an input environment, or other models defined by types and laws.

## 11. Distinguishing `map`, `filter`, `reduce`, `flatMap`, and `mapError`

Higher-order functions all accept functions as parameters, yet they play **different roles**.

| Operation | Meaning | Typical behavior |
| --- | --- | --- |
| `map` | Change the value inside the context | `Some(5)` → `Some("5")` |
| `filter` | Keep or drop values by predicate | `[1, 2, 3]` → `[2]` |
| `reduce` | Combine multiple elements into an accumulated result | `[1, 2, 3]` → `6` |
| `flatMap`/`bind` | Chain a context-returning step and flatten nested contexts | `Some("5")` + parse → `Some(5)` |
| `mapError`/`mapLeft` | Map over the **error branch**, instead of the success branch | `Err("bad")` → `Err({ code: "bad" })` |
| `getOrElse` | Extract the content or supply a default value | `None` → `0` |

In `Result`, we can design `mapError` for the error branch:

```ts
function mapError<T, E1, E2>(
  result: Result<T, E1>,
  f: (error: E1) => E2
): Result<T, E2> {
  return result.ok
    ? { ok: true, value: result.value }
    : { ok: false, error: f(result.error) };
}
```

This is a valid mapping over the **error type parameter** while holding the success value type fixed. It differs from `mapResult` defined earlier, which keeps the error type fixed and transforms the **`Ok` value**.

This idea leads to richer concepts like **bifunctors**, where we can map over two type parameters. However, for understanding this lesson, it is enough to clearly identify **which part of the context is chosen as the target of `map`**.

## 12. Purity, Side Effects, Immutability, and Evaluation Strategy

Functor is a concept modeling mapping; it **does not guarantee** that every callback a user passes is pure. In TypeScript:

```ts
let counter = 0;

const incrementWithEffect = (n: number): number => {
  counter += 1;
  return n + 1;
};

const outcome = [1, 2].map(incrementWithEffect);
// outcome = [2, 3], counter = 2
```

The output may be correct, yet the observable outcome of the **whole program** includes modifying `counter`. Consequently, composition laws are reliable only in a model whose assumptions/conditions are compatible with effects.

### Immutability Aids Reasoning

With immutable data, mapping does not mutate input data:

```ts
type Product = Readonly<{
  id: string;
  price: number;
}>;

const products: readonly Product[] = [
  { id: "A", price: 100 },
  { id: "B", price: 200 }
];

const saleProducts = products.map(product => ({
  ...product,
  price: product.price * 0.9
}));

// products still holds prices 100 and 200 under the transformation's logic.
// saleProducts holds prices 90 and 180.
```

Here the callback creates **new values** without modifying `product`. `readonly` provides a TypeScript type-level constraint, not runtime object freezing. Functor mapping rules do not replace the responsibility to control shared data.

### Eager and Lazy Do Not Change the Core Definition

`Array.prototype.map` in JavaScript processes the array **immediately when called** (eager). A `map` implemented over an `Iterable`/generator may run the callback only when elements are **requested** (lazy):

```ts
function* mapLazy<A, B>(
  source: Iterable<A>,
  transform: (value: A) => B
): Generator<B> {
  for (const value of source) {
    yield transform(value);
  }
}

const pending = mapLazy([1, 2, 3], n => n * 2);
// The generator body has not executed yet.

const iterator = pending[Symbol.iterator]();
iterator.next(); // { value: 2, done: false }
```

Both express the idea of mapping elements within a context, yet they **differ in evaluation strategy** and **repeatability** of the data. A single-use generator may not be equivalent to a re-iterable array; when stating Functor laws for a specific stream type, one must properly define **observational semantics and stream consumption**.

Laziness, memoization, and effects can interact in complex ways. Therefore, do not equate "Functor" with "lazy," "asynchronous," "side-effect-free," or "automatically faster."

## 13. Real-World Scenario: Normalizing Possibly Absent Data

Suppose a profile page receives display name data from the system. The name field may be absent; if present, whitespace must be trimmed and the first character capitalized for the UI. We want to **transform the data without deciding the policy for the missing field**.

```ts
type Profile = Readonly<{
  userId: string;
  displayName: Option<string>;
}>;

const normalizeName = (raw: string): string => {
  const trimmed = raw.trim();

  if (trimmed.length === 0) return trimmed;

  return trimmed.charAt(0).toLocaleUpperCase("vi-VN") +
    trimmed.slice(1);
};

const mapProfileName = (profile: Profile): Profile => ({
  ...profile,
  displayName: mapOption(
    profile.displayName,
    normalizeName
  )
});

const profile: Profile = {
  userId: "u-7",
  displayName: some("  an  ")
};

const normalized = mapProfileName(profile);
// normalized.displayName = Some("An")
// profile.displayName is still Some("  an  ").
```

If `displayName` is `None`, the result remains `None`. The decision to display **"Not provided"** is placed at the UI step:

```ts
const label = getOrElse(
  normalized.displayName,
  "Not provided"
);
// "An"
```

Separating concerns this way preserves the **missing-data semantics** in the business layer, while the UI retains control over presentation. If a blank string should be treated as invalid, that requires a validation check returning `Option`/`Result` and composed via `flatMap`, rather than hiding it inside a `map` that intentionally turns `Some` into `None`.

### Flow Diagram

```mermaid
flowchart TD
    A["Profile.displayName: Option<string>"] --> B{"Some or None?"}
    B -->|Some| C["mapOption(normalizeName)"]
    C --> D["Some(normalized name)"]
    B -->|None| E["None: preserve absence"]
    D --> F["getOrElse at display time"]
    E --> F
    F --> G["UI string"]
```

This separation enables testing with **`Some("  an  ")`**, **`Some("")`**, and **`None`**. With `Some("")`, `mapOption` still returns `Some("")`; the empty-string policy is a separate requirement that must be explicitly specified.

## 14. How to Test Both Laws with Examples and Property-Based Testing

With `Option`, we can test both laws on sample values:

```ts
const id = <T,>(x: T): T => x;
const f = (n: number) => n + 3;
const g = (n: number) => `value=${n}`;

const inputs: readonly Option<number>[] = [
  none<number>(),
  some(0),
  some(2),
  some(-5)
];

const sameOption = <T>(
  left: Option<T>,
  right: Option<T>
): boolean => {
  if (left.tag !== right.tag) return false;

  return left.tag === "none" ||
    (
      right.tag === "some" &&
      Object.is(left.value, right.value)
    );
};

for (const input of inputs) {
  // Identity law.
  if (!sameOption(mapOption(input, id), input)) {
    throw new Error("Identity violation");
  }

  // Composition law.
  const separate = mapOption(
    mapOption(input, f),
    g
  );

  const composed = mapOption(
    input,
    n => g(f(n))
  );

  if (!sameOption(separate, composed)) {
    throw new Error("Composition violation");
  }
}
```

This snippet uses **a sample dataset** and an equality comparison suited to the example (inner values are numbers/strings). This is an **intuition check**, not a mathematical proof for all types, functions, or values.

When building a library, **property-based testing** can be used with appropriate value and function generators. Keep in mind:

- The comparison system must match the **equivalence meaning** of the data. `===` on two new objects or arrays does not reflect structural equality.
- Test functions should be **pure**, have clear input domains, and terminate for the tested cases.
- Testing covers only generated cases; a full proof requires reasoning from the **definition of `map`** and the laws.
- An implementation using getters, mutable objects, exceptions, or I/O may require a different effect model than the pure numeric examples in this lesson.

## 15. Common Misconceptions

| Claim | Verdict |
| --- | --- |
| "Functor is another name for a list." | **False.** `Array` is one example; `Option`, `Result`, `Tree`, and `Reader` can also have Functor mappings. |
| "Anything with a method named `map` is a Functor." | **False.** It needs the proper mapping structure and both the identity and composition laws. |
| "`map` always keeps the entire object unchanged." | **False.** `map` typically creates a new structure and can change inner types and values. |
| "`map` fills in a default value for `None`." | **False for standard `Option.map`.** `None` is preserved as `None`. |
| "`map` handles all errors inside callbacks." | **False.** A throwing callback can make the whole mapping throw; `map` itself is not an exception handler. |
| "Functor laws use `===` to compare arrays." | **False.** Two arrays with the same elements but different references can be structurally equal. |
| "Fusing two `map` calls is always safe even if callbacks log." | **False if effect order is observed.** Two pipelines may change the call order. |
| "`map` and `flatMap` are two names for the same thing." | **False.** `flatMap` combines steps that introduce an additional context layer. |
| "Functors must be eager." | **False.** Evaluation timing depends on the implementation and structure semantics. |
| "Functors have nothing to do with pure functions." | **Inaccurate.** The two laws are normally reasoned about with pure functions and appropriate observational equivalence. |

## 16. Self-Check Exercises

### Exercise 1 — Identifying the Context

Given:

```ts
const values = [1, 2, 3];
const output = values.map(n => String(n));
```

Identify `F`, `A`, and `B` in the notation `F<A> → F<B>`.

**Answer:** `F = Array`, `A = number`, `B = string`. The input is `Array<number>`, and the output is `Array<string>`.

### Exercise 2 — Predicting `Option.map`

What are the results of the following two computations?

```ts
mapOption(some(4), n => n * n);
mapOption(none<number>(), n => n * n);
```

**Answer:** `Some(16)` and `None`. For `None`, the callback does not run.

### Exercise 3 — Checking the Identity Law

A `Maybe<T>` type has a `map` method that returns `Some(f(value))` when a value is present, but automatically returns `Some(default)` when absent. Is it an `Option` Functor under the two variants described above?

**Answer:** No. Applying the identity function to `None` yields `Some(default)`, violating identity. Filling in a default value should have a different contract.

### Exercise 4 — Proving Composition for `Option`

Consider:

\[
mapOption(mapOption(Some(x), f), g)
\]

and:

\[
mapOption(Some(x), g\circ f).
\]

What do both sides produce if `f` and `g` are pure and terminating?

**Answer:** The first side yields `Some(g(f(x)))`; the second side also yields `Some(g(f(x)))`. For `None`, both sides are `None`. Since `Option` is defined with only these two variants, this reasoning covers all structural cases under the stated assumptions.

### Exercise 5 — Distinguishing `map` and `flatMap`

Given:

```ts
const parseId = (text: string): Option<number> => {
  const n = Number(text);
  return Number.isSafeInteger(n) && n > 0
    ? some(n)
    : none<number>();
};
```

Predict the type and value of:

```ts
const a = mapOption(some("42"), parseId);
const b = flatMapOption(some("42"), parseId);
```

**Answer:** `a` has type `Option<Option<number>>` and value `Some(Some(42))`; `b` has type `Option<number>` and value `Some(42)`. If the input is `Some("abc")`, `a` is `Some(None)`, whereas `b` is `None`.

### Exercise 6 — Reasoning About `Reader.map`

Given:

```ts
type Env = Readonly<{ locale: string }>;

const locale: Reader<Env, string> =
  env => env.locale;

const upper = mapReader(locale, text => text.toUpperCase());
```

State the type of `upper` and why it still requires `Env`.

**Answer:** `upper` has type `Reader<Env, string>`, i.e., `(env: Env) => string`. `mapReader` only changes the result returned by `locale(env)`, so the **dependency on the input environment** is preserved.

### Exercise 7 — Effects and Composition

If callbacks `f` and `g` both write logs, do the two expressions below always produce the same log sequence?

```ts
items.map(f).map(g);
items.map(x => g(f(x)));
```

**Answer:** No. On standard JavaScript arrays, the first expression calls `f` for all elements first and then calls `g`; the second interleaves `f` and `g` per element. The composition law applies under an appropriate equivalence for **pure functions** and does not guarantee invariance of arbitrary side-effect ordering.

## 17. Checklist When Applying Functors in Software Design

Before deciding to use `map`, ask yourself:

1. **What is the context `F`?** `Array`, `Option`, `Result`, `Tree`, `Reader`, or another kind?
2. **What is the inner value?** Does the callback have type `A → B` matching the value to transform?
3. **How is the structure preserved?** Does `None` stay `None`, errors stay errors, lists keep positions, trees keep shape, or Readers keep their environment?
4. **Is the callback pure?** If there is logging, I/O, or state mutation, will fusing two `map` calls alter what is observed?
5. **Do both laws hold?** Does mapping `identity` preserve meaning? Is mapping `f` then `g` equivalent to mapping `g ∘ f`?
6. **Does the callback return another context?** If it returns `Option<B>` or `Result<B, E>`, do you need `map` to keep them nested or `flatMap` to chain steps?
7. **Are there business boundaries?** Supplying defaults, error recovery, filtering, or validation are operations that should be stated explicitly rather than implicitly delegated to `map`.
8. **What are the practical costs?** Eager arrays allocate intermediates; deep trees consume stack space; lazy streams carry evaluation-timing and single-pass constraints.

**Key takeaway:** Functors give us a way to **lift a function from ordinary values to values in a context** so that identity and composition remain consistent. `Option.map`, `Result.map`, `Array.map`, `Tree.map`, and `Reader.map` illustrate different ways of preserving the characteristics of a context while transforming its contents. Understanding the two Functor laws helps you read, compose, and reuse transformations systematically—while knowing when you need `flatMap`, error handling, or a dedicated business operation.
