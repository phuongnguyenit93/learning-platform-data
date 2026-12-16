# Distinguishing an API Named `map` from a Lawful Functor

In programming, we frequently encounter a `map` method: mapping each element of an array, changing the value inside an `Option`, transforming data from an asynchronous call, or converting key–value pairs. Despite sharing the name `map`, **not every API named `map` is the mapping operation of a true Functor**. A Functor is not defined by a method name or call syntax; it is defined by the **shape of the mapping operation** and **two laws that must be preserved**.

This lesson belongs to the **Functor** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is to build a way to evaluate an API based on verifiable contracts: *pure functions*, immutable data, higher-order functions, composition, side effects, and the limitations when working with lazy or asynchronous computations. Connections to Monads will be introduced to avoid confusing **transforming values inside a context** with **chaining computations that produce additional contexts**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why having a method named `map` is not enough to conclude that a structure is a Functor.
2. Read the conceptual signature `map: (A -> B) -> F<A> -> F<B>` and identify the context type `F` being preserved.
3. State and apply the **identity law** and the **composition law**.
4. Distinguish lawful examples such as `Array`, `Option`, `Result`, and `Reader` from `map` APIs that reverse order, drop elements, or lose keys.
5. Test the laws with examples and property-based checks, choosing appropriate value comparisons instead of mere reference equality.
6. Determine when optimizing a chain of `map` calls is safe and when side effects, errors, mutation, lazy evaluation, or I/O change behavior.

## 2. An API Named `map` Can Have Many Meanings

TypeScript example:

~~~ts
const doubles = [1, 2, 3].map(n => n * 2);
// [2, 4, 6]

const unique = [1, 1, 2].filter((n, i, xs) =>
  xs.indexOf(n) === i
);
// [1, 2]
~~~

`Array.prototype.map` applies a callback to build a result array. `filter` removes elements based on a predicate. Still, a library **could name a filtering or aggregation operation `map`**; the name itself guarantees no laws. Similarly, the word `map` can also refer to mapping **keys** in `Map<K, V>`, creating a new object, or running a task.

To evaluate an API, ask:

| Question | Significance |
|---|---|
| Does it accept a pure `A -> B` function? | Checks whether the API is a value mapping or requires indices, state, keys, or side effects |
| Does it turn `F<A>` into `F<B>`? | Checks whether it preserves the same context shape `F` |
| Does mapping with the identity function return an equivalent value? | Checks **identity** |
| Is mapping two functions sequentially equivalent to mapping their composition? | Checks **composition** |
| What does "equivalent" include? | Distinguishes content, references, order, side effects, errors, and evaluation timing |

Core point: **the name `map` is an API convention; Functor is an algebraic contract**.

## 3. Conceptual Signature of the Functor Mapping Operation

Suppose `F` is a **type constructor** with one type parameter slot that can vary. For example:

- `F<A> = Array<A>`: the context is a list.
- `F<A> = Option<A>`: the context is presence or absence of a value.
- With a fixed error type `E`, `F<A> = Result<A, E>`: the context is success/failure, mapping over the success side.
- With a fixed environment `R`, `F<A> = Reader<R, A> = (R) -> A`: the context is a computation depending on an environment.

The Functor mapping operation has the form:

\[
\operatorname{map}_F:(A\rightarrow B)\rightarrow F(A)\rightarrow F(B).
\]

Reading left to right: supply a function converting a value of type \(A\) to type \(B\), then apply that conversion **inside context \(F\)** to obtain \(F(B)\). `map` is a **higher-order function** because it takes a function as an argument.

~~~text
          f: A ─────────────► B
             │                │
         lift into F      lift into F
             │                │
             ▼    map_F(f)    ▼
           F<A> ───────────► F<B>
~~~

In TypeScript, there is no direct way to express a higher-kinded type parameter `F<_>` across arbitrary constructors using an ordinary generic. Therefore, in this lesson we use concrete functions such as `mapOption`, `mapResult`, or `mapReader`. A library simulating *higher-kinded types* (HKT) may offer a more abstract interface, yet naming `Functor` in a library type still **does not automatically prove** that an implementation obeys the laws.

### What Does "Preserving Context" Mean?

For `Option`, `none` remains `none`; `some(a)` becomes `some(f(a))`. For `Array`, standard mapping preserves the order and slot count of the array, changing each value from type \(A\) to \(B\). For `Reader`, the new function still accepts the same environment \(R\) and transforms only its result.

These are concrete examples. Do not turn "preserving context" into a rigid rule stating that **every** Functor must call the callback once per element, allocate exactly one new object, or keep the same reference. The laws are stated in terms of **equivalence of values in the chosen model**, and the structure of each `F` determines what preserving context means.

## 4. The Two Functor Laws: Identity and Composition

Let \(\operatorname{id}_A(x)=x\), for all \(x\in A\). Let \((g\circ f)(x)=g(f(x))\).

### Law 1 — *Identity*

\[
\operatorname{map}_F(\operatorname{id}_A,\ fa)=fa.
\]

If we map a value in `F<A>` with a function that **does nothing to the value**, the result must be equivalent to `fa`. A `map` that secretly reverses a list, adds a timestamp, or increments an observable counter breaks this law.

### Law 2 — *Composition*

For \(f:A\rightarrow B\) and \(g:B\rightarrow C\):

\[
\operatorname{map}_F(g,\operatorname{map}_F(f,fa))
=\operatorname{map}_F(g\circ f,fa).
\]

That means **two consecutive mappings** must be equivalent to **a single mapping with the composed function**, with respect to the contextual value. In code:

~~~ts
const f = (n: number): number => n + 1;
const g = (n: number): string => "n=" + n;
const xs = [1, 2, 3];

const separate = xs.map(f).map(g);
const fused = xs.map(n => g(f(n)));
// Both have contents ["n=2", "n=3", "n=4"].
~~~

Both laws are written concisely in functional languages like Haskell:

~~~haskell
fmap id = id
fmap (g . f) = fmap g . fmap f
~~~

These are **equations about behavior**, not memory-address comparisons. A method's type can be right while still violating both laws.

## 5. Equality by Value, Not Necessarily Same Reference

In JavaScript, many `map` operations allocate a new object:

~~~ts
const source = [10, 20];
const mapped = source.map(x => x);

console.assert(mapped !== source); // Two arrays with different references.
console.assert(mapped.length === source.length);
console.assert(mapped[0] === source[0]);
console.assert(mapped[1] === source[1]);
~~~

Even though `mapped !== source`, the identity law **still holds by list content**. If you use only `===` to test the laws on arrays, objects, or functions, you may falsely flag a valid implementation.

Common forms of equivalence:

| Context | How equivalence is determined |
|---|---|
| Simple arrays of numbers | Same length, same elements at each position |
| `Option<A>` | Same `none` or `some` branch; for `some`, equivalent inner values |
| `Result<A, E>` | Same error/success branch and equivalent payload |
| `Reader<R, A>` | Produces the same result for every environment input \(R\) (*extensional equivalence*) |
| Streams or I/O tasks | Must clarify whether ordering, errors, timing, logs, and effects count toward equivalence |

Testing on a handful of sample values **does not prove** two `Reader` functions are equal across all environments. For effectful contexts, equivalence of return values alone may not suffice to conclude behavioral equivalence.

## 6. Lawful Example: Option/Maybe

Define `Option<A>` to represent presence or absence of a value:

~~~ts
type Option<A> =
  | { readonly tag: "none" }
  | { readonly tag: "some"; readonly value: A };

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B
): Option<B> {
  return option.tag === "none"
    ? { tag: "none" }
    : { tag: "some", value: f(option.value) };
}

const number: Option<number> = { tag: "some", value: 21 };
const missing: Option<number> = { tag: "none" };

mapOption(number, n => n * 2);
// { tag: "some", value: 42 }

mapOption(missing, n => n * 2);
// { tag: "none" }
~~~

**Identity law explanation:**

- For `none`, `mapOption(none, id)` returns `none`.
- For `some(a)`, `mapOption(some(a), id)` returns `some(id(a)) = some(a)`.

**Composition law explanation:**

- For `none`, both sides are `none` without calling `f` or `g`.
- For `some(a)`, two mappings produce `some(g(f(a)))`; mapping the composed function also produces `some(g(f(a)))`.

In a pure model with total functions `f` and `g`, both laws hold for **every value** of `Option`. This is a **case-analysis proof**, not merely a test run.

Notably, `mapOption` **does not call the callback on `none`**, yet it is still a lawful Functor. Thus, there is no rule requiring a callback to run for a nonexistent value.

## 7. Lawful Example: Array/List

For ordinary arrays in JavaScript:

~~~ts
const values = [2, 4, 6];
const id = <T>(value: T): T => value;

const idMapped = values.map(id);
// [2, 4, 6]

const twiceThenLabel = values
  .map(n => n * 2)
  .map(n => "#" + n);

const fused = values.map(n => "#" + (n * 2));
// Both contain ["#4", "#8", "#12"].
~~~

In the list model, composition holds because the \(i\)-th element on both sides is \(g(f(x_i))\), and elements keep their order. Identity holds because the \(i\)-th element remains \(x_i\).

In JavaScript, notice the distinction between the **pure List model** and the full API of `Array.prototype.map`:

~~~ts
const indexed = ["a", "b"].map((value, index) =>
  index + ":" + value
);
// ["0:a", "1:b"]
~~~

The actual callback of `Array.prototype.map` can also receive the **index** and the **source array**. The basic `Functor` signature mentions only `A -> B`. We can treat `Array.prototype.map` as a Functor mapping when the callback depends solely on the **element value** and is pure. When the callback reads the index, reads the source array, or mutates them, the transformation carries extra information/behavior beyond the simple Functor signature; laws must then be verified under the exact interface the application uses.

*Sparse arrays* in JavaScript have empty slots that `map` skips; they require an explicit equivalence model if included in testing. Examples in this lesson use dense, finite arrays and total callbacks to focus on the two laws.

## 8. Lawful Example: Result/Either on the Success Side

A `Result<A, E>` type carries a success value or an error:

~~~ts
type Result<A, E> =
  | { readonly tag: "ok"; readonly value: A }
  | { readonly tag: "error"; readonly error: E };

function mapResult<A, B, E>(
  result: Result<A, E>,
  f: (value: A) => B
): Result<B, E> {
  return result.tag === "error"
    ? { tag: "error", error: result.error }
    : { tag: "ok", value: f(result.value) };
}

const ok: Result<number, string> =
  { tag: "ok", value: 12 };
const failed: Result<number, string> =
  { tag: "error", error: "MISSING_DATA" };

mapResult(ok, n => "ID-" + n);
// { tag: "ok", value: "ID-12" }

mapResult(failed, n => "ID-" + n);
// { tag: "error", error: "MISSING_DATA" }
~~~

Here, `E` is **held fixed** and only the success type changes from `A` to `B`. `mapResult` satisfies the Functor laws by the same two-case reasoning as `Option`.

This does not mean a `Result` may have only one kind of `map`. Many libraries also provide `mapError` to transform the error side; each operation has its own contract. If a `map` API turns an error into a success or drops error details even when given the identity callback, the identity law is violated.

## 9. A Lawful Yet Easily Overlooked Example: Reader

A function that depends on an environment can also carry Functor structure. Set:

\[
\operatorname{Reader}(R,A)=R\rightarrow A.
\]

If we have a computation taking environment `R` to produce `A`, we can turn the result `A` into `B` by **function composition**:

~~~ts
type Reader<R, A> = (env: R) => A;

function mapReader<R, A, B>(
  source: Reader<R, A>,
  f: (value: A) => B
): Reader<R, B> {
  return env => f(source(env));
}

type Config = { readonly discountRate: number };

const getRate: Reader<Config, number> =
  config => config.discountRate;

const describeRate = mapReader(
  getRate,
  rate => Math.round(rate * 100) + "%"
);

describeRate({ discountRate: 0.15 }); // "15%"
~~~

**Identity law:** `mapReader(source, id)` returns `env => id(source(env))`, which yields the same result as `source(env)` for every environment.

**Composition law:** mapping `f` then `g` returns `env => g(f(source(env)))`; mapping `g ∘ f` does the exact same.

The two produced functions may be distinct function objects under `===`; the laws evaluate **behavior on inputs**. If `source` reads mutable external variables or `f` has side effects, pure reasoning may no longer apply directly.

### Can a Functor Never Call the Mapping Function?

Yes. Consider a `Constant<C, A>` structure that actually stores only `C`, while type parameter `A` does not appear in runtime data:

~~~ts
type Constant<C, A> = {
  readonly value: C;
  // Optional type tag, never assigned a value at runtime.
  readonly __phantom?: A;
};

function mapConstant<C, A, B>(
  box: Constant<C, A>,
  _f: (a: A) => B
): Constant<C, B> {
  return { value: box.value };
}
~~~

`mapConstant` never needs to call `_f` because **there is no `A` value inside to transform**. The `__phantom` field serves only to introduce type parameter `A` into the TypeScript definition; in this Constant model, it is always absent at runtime, not optional data that may be populated. Identity and composition still hold with respect to value `C`. This example shows that **"does it actually invoke the callback?" is neither a necessary nor sufficient criterion for a Functor**; one must inspect the structure and verify the laws.

## 10. Counterexample 1: A `map` That Silently Reverses the List

Consider an API that appears to have the signature of `map`:

~~~ts
function mapReversed<A, B>(
  items: readonly A[],
  f: (a: A) => B
): B[] {
  return items.map(f).reverse();
}

const values = [1, 2, 3];
const identity = <T>(x: T): T => x;

mapReversed(values, identity); // [3, 2, 1]
// Whereas values is [1, 2, 3].
~~~

The input is an array, the output is an array, and the callback has type `A -> B`. However, the identity law requires `mapReversed(xs, id)` to match `xs` in content; here the order changed. Therefore **this API is not a lawful Functor map for the standard list context**.

On the other hand, `reverse` itself is not wrong: it is a valid transformation when called **explicitly**. The problem is hiding an extra structural transformation behind the name `map`, and then claiming the API obeys the Functor laws.

### Another Variant: Deduplicating Inside `map`

~~~ts
function mapAndDeduplicate<A, B>(
  items: readonly A[],
  f: (a: A) => B
): B[] {
  return [...new Set(items.map(f))];
}

mapAndDeduplicate([1, 1, 2], identity);
// [1, 2] differs from the original list [1, 1, 2].
~~~

**Deduplication** is useful in applications, yet you cannot invoke the list Functor identity law to justify it. If you want a `Set` structure, you must define equivalence and the laws for **Set** from the start; do not switch models midway while still calling it List `map`.

## 11. Counterexample 2: `mapKeys` Loses Data on Key Collisions

The word `map` in `Map<K, V>` can cause confusion: mapping **values** while keeping keys unchanged generally forms a Functor in type parameter `V`. Conversely, mapping **keys** can cause collisions: two distinct keys become the same key, and one value gets overwritten.

~~~ts
function mapKeys<K, L, V>(
  input: ReadonlyMap<K, V>,
  f: (key: K) => L
): Map<L, V> {
  const out = new Map<L, V>();
  for (const [key, value] of input) {
    out.set(f(key), value);
  }
  return out;
}

const original = new Map<number, string>([
  [1, "A"],
  [2, "B"],
  [3, "C"]
]);

const f = (key: number): string =>
  key === 2 ? "y" : "x";
const g = (_key: string): string => "z";

const twice = mapKeys(mapKeys(original, f), g);
const once = mapKeys(original, key => g(f(key)));

console.log(twice.get("z")); // "B"
console.log(once.get("z"));  // "C"
~~~

**Why?**

1. After `f`, key `x` stands for both original keys 1 and 3. The map keeps insertion order `x` then `y`, with values `"C"` and `"B"` respectively.
2. After `g`, both keys become `z`; the final write overwrites with `"B"`.
3. When using `g ∘ f` directly on the original map, the three entries are visited in order 1, 2, 3; the final value at `z` is `"C"`.

Both sides of the composition law **differ**, even though the key-mapping function has an input/output type that looks like `map`. This is a powerful counterexample because **the identity law with the identity key function can still pass**, yet **composition fails** upon key collisions.

This does not mean *no* operation on `Map` can be a Functor. For example, keeping keys fixed and mapping only **values** via `mapValues` obeys both laws.

~~~ts
function mapValues<K, A, B>(
  input: ReadonlyMap<K, A>,
  f: (value: A) => B
): Map<K, B> {
  const out = new Map<K, B>();
  for (const [key, value] of input) {
    out.set(key, f(value));
  }
  return out;
}
~~~

With pure callbacks, keys are preserved and each value is transformed independently, so both laws hold on the map's contents. Always specify **which type parameter** is being mapped.

## 12. Side Effects Can Break the Laws Even When Values Look Right

Suppose a library implements `map` as follows:

~~~ts
const events: string[] = [];

function mapWithTracking<A, B>(
  items: readonly A[],
  f: (value: A) => B
): B[] {
  events.push("mapped");
  return items.map(f);
}

const source = [1, 2];
const id = (n: number): number => n;

mapWithTracking(source, id);
// Result array is [1, 2], yet events gained "mapped".
~~~

By **array content**, the identity law appears to hold. By **observable behavior of the whole program**, `mapWithTracking(source, id)` is not equivalent to using `source` alone: an extra event was recorded. When composing two `mapWithTracking` calls, two events are recorded; the composed mapping records only one event. Thus composition also fails to preserve behavior if events are included in the equivalence model.

Similarly, if callbacks log, update counters, make network calls, read the clock, or throw errors, turning two `map` calls into one can alter the **order**, **count**, and **timing** of side effects.

~~~ts
const trace: string[] = [];
const f = (n: number): number => {
  trace.push("f" + n);
  return n + 1;
};
const g = (n: number): number => {
  trace.push("g" + n);
  return n * 2;
};

const first = [1, 2].map(f).map(g);
// trace = ["f1", "f2", "g2", "g3"]

trace.length = 0;
const second = [1, 2].map(n => g(f(n)));
// trace = ["f1", "g2", "f2", "g3"]
// first and second both contain [4, 6].
~~~

This is an important example of **referential transparency**: with pure functions, we can replace an expression with its result or an equivalent expression without changing behavior. With side effects, comparing only final values can hide differences. Therefore, using Functor laws to **optimize or refactor** typically assumes pure, total callbacks, or a strictly specified effect model.

## 13. Laziness, Asynchrony, and APIs Named `map`

APIs over lazy sources can apply `map` **when the caller requests elements**, rather than when creating the pipeline:

~~~ts
function* mapLazy<A, B>(
  source: Iterable<A>,
  f: (value: A) => B
): Generator<B> {
  for (const value of source) {
    yield f(value);
  }
}

const lazy = mapLazy([1, 2, 3], n => n * 2);
// The loop inside the generator body has not run yet.
console.log(lazy.next().value); // 2
~~~

At the level of the **generated sequence of values**, this generator mapping can satisfy identity/composition for pure sources and callbacks under an appropriate comparison. Yet to declare an entire streaming API a reliable Functor, you must also clarify:

- Is the stream a **one-shot iterator**, or can it create a fresh iterator on each traversal?
- On `break` or cancellation, does it signal source closure and release resources?
- If a callback throws or causes side effects, do execution order and timing change under composition?
- For infinite sources, comparing "the entire result" can only be interpreted via finite observations, prefix equivalence, or a more suitable semantics.

### Is `Promise.then` a Functor `map`?

`Promise.then` accepts a callback and returns a new promise, so it looks like `map`. When the callback returns a plain value, it can be used to transform a fulfilled value. However, `then` also **assimilates/flattens** values that are promises or thenables:

~~~ts
const source = Promise.resolve(3);

const transformed = source.then(n => n + 1);
// Promise<number>

const asyncTransformed = source.then(async n => n + 1);
// Still Promise<number>, not Promise<Promise<number>>.
~~~

Therefore, `then` is an API whose semantics of **chaining async computations** is closer to `bind/flatMap` than a pure generic `map`, especially when the callback returns another context. Both success paths, error paths, and evaluation timing must be examined before attributing Functor laws to an async method. Not every method taking a callback satisfies `(A -> B) -> F<A> -> F<B>` for all types \(B\).

## 14. Do Not Confuse `map` with `flatMap` or `fold`

With `Option`, if the callback itself returns `Option<B>`, `mapOption` produces a **nested context**:

\[
\operatorname{map}_F:(A\to F(B))\to F(A)\to F(F(B)).
\]

~~~ts
function parsePositive(raw: string): Option<number> {
  const n = Number(raw);
  return Number.isFinite(n) && n > 0
    ? { tag: "some", value: n }
    : { tag: "none" };
}

const raw: Option<string> =
  { tag: "some", value: "12" };

const nested = mapOption(raw, parsePositive);
// { tag: "some", value: { tag: "some", value: 12 } }
~~~

When you want **no nested `Option` layers**, use `flatMap`:

~~~ts
function flatMapOption<A, B>(
  option: Option<A>,
  f: (value: A) => Option<B>
): Option<B> {
  return option.tag === "none"
    ? { tag: "none" }
    : f(option.value);
}

const flat = flatMapOption(raw, parsePositive);
// { tag: "some", value: 12 }
~~~

**Functor** describes lifting pure functions into a context; **Monad** adds structure for chaining context-producing computations under its own laws. Meanwhile, `fold` usually **reduces/aggregates** multiple elements into a single value using an accumulator and a combining operation.

~~~ts
const prices = [10, 20, 30];

const labeled = prices.map(n => "Price: " + n);
// ["Price: 10", "Price: 20", "Price: 30"]

const total = prices.reduce((sum, n) => sum + n, 0);
// 60
~~~

Do not equate `map`, `flatMap`, and `fold` simply because they are all higher-order functions accepting callbacks.

## 15. How Do the Two Laws Help Transform Programs?

In a pure pipeline:

~~~ts
const orders = [
  { id: "A", amount: 100 },
  { id: "B", amount: 200 }
] as const;

const formatAmount = (n: number): string =>
  n.toFixed(0) + " VND";
const addPrefix = (s: string): string =>
  "Amount: " + s;

const twoMaps = orders
  .map(order => formatAmount(order.amount))
  .map(addPrefix);

const oneMap = orders.map(order =>
  addPrefix(formatAmount(order.amount))
);
// Both arrays have the same contents.
~~~

This optimization is commonly called **map fusion**. It can reduce traversal passes and intermediate arrays while preserving results under the list Functor's composition law.

However, four preconditions must be checked in real applications:

1. **Pure callbacks:** no reliance on logs, state, call counts, I/O, or timing.
2. **Valid types and domains:** `f` always produces a `B` value that `g` can handle, without silently throwing on relevant cases.
3. **Same context:** using the same `map` of the same Functor, with no filtering, sorting, or key deletion between passes.
4. **Observation model:** do we only need to preserve the final value, or also log order, memory, cancellation, errors, and timing?

In some lazy or streaming APIs, map fusion also affects source read counts, iterator allocations, and resource lifetimes. Algebraic laws speak about **equality in the chosen model**; they do not replace runtime side-effect and performance analysis.

## 16. Designing a Verifiable `map` API

If you are building a new library or data model, follow this sequence:

1. **Define context `F`.** Does it hold elements, represent possibly missing results, represent environment-dependent computations, or hold only metadata?
2. **Specify which type slot is mapped.** For `Result<A, E>`, it is `A`; for `Map<K, V>`, it may be `V`; never use the name `map` to conceal changing keys or altering data shape.
3. **Write the signature `(A -> B) -> F<A> -> F<B>`.** Check whether the callback needs the index, mutates the source, or performs I/O. If so, consider a separate API with a broader contract.
4. **Define equivalence.** Compare elements by content, error branches, function behavior, or external events? Do not treat `===` on objects as the universal standard.
5. **Check identity across all variants.** Not just the happy path, but also empty, error, and boundary inputs.
6. **Check composition with diverse pairs of `f` and `g`.** An API can pass identity yet still fail composition (e.g., key mapping causing collisions).
7. **Audit mutation and side effects.** An implementation may produce the right array while simultaneously mutating its source or external state.
8. **Specify laziness/cancellation if applicable.** Streaming APIs must define pass counts, iterator ownership, and resource-release paths.

### Quick Decision Table

| API or implementation | Can it be considered a Functor `map`? | Reason |
|---|---|---|
| `Array.map(f)` with pure value-only callback | Yes, under the list model | Keeps elements by position, satisfies identity and composition |
| `mapOption(f)` as in section 6 | Yes | Preserves `none`/`some` branches, transforms value inside `some` |
| `mapResult(f)` on the `ok` side | Yes | Preserves error branch, transforms success result |
| `mapReader(f)` | Yes | Composes with the result of an environment function |
| `mapConstant(f)` | Yes | Structure holds no value of type `A`; both laws still hold |
| `mapReversed(f)` | No, for ordinary Lists | Violates identity |
| `mapAndDeduplicate(f)` | No, for ordinary Lists | Violates identity when duplicates exist |
| `mapKeys(f)` overwriting collisions | No, in general | Counterexamples violate composition |
| `mapWithTracking(f)` | No, under effectful equivalence | Changes event count when laws are applied |
| A `map` API whose callback adds index or I/O | Inconclusive | Must redefine signature and equivalence model |

## 17. Testing Both Laws: Don't Test Just One Example

TypeScript's type system does not enforce the two laws automatically. For `Option<number>`, we can construct test cases and compare by **value**:

~~~ts
function equalOption<A>(
  left: Option<A>,
  right: Option<A>,
  equalValue: (a: A, b: A) => boolean
): boolean {
  if (left.tag !== right.tag) return false;
  if (left.tag === "none") return true;
  return right.tag === "some"
    && equalValue(left.value, right.value);
}

const samples: readonly Option<number>[] = [
  { tag: "none" },
  { tag: "some", value: -2 },
  { tag: "some", value: 0 },
  { tag: "some", value: 7 }
];

const identity = (n: number): number => n;
const f = (n: number): number => n + 10;
const g = (n: number): string => "value=" + n;

for (const sample of samples) {
  const byIdentity = mapOption(sample, identity);
  console.assert(
    equalOption(byIdentity, sample, (a, b) => a === b)
  );

  const sequential = mapOption(mapOption(sample, f), g);
  const composed = mapOption(sample, n => g(f(n)));
  console.assert(
    equalOption(sequential, composed, (a, b) => a === b)
  );
}
~~~

This is a sample check; in production environments, **property-based testing** can generate many values of `F<A>`, pick diverse pairs of pure functions `f, g`, and shrink failing cases. Do not restrict tests to positive numbers: test empty lists, error branches, key collisions, nested data, and varying input/output types.

### Testing Must Cover Three Layers

| Layer | What to test |
|---|---|
| Type contract | `map` accepts `A -> B` and yields `F<B>` with fixed context |
| Algebraic laws | Identity and composition under the chosen equivalence |
| Runtime behavior | Mutation, exceptions, I/O, lazy evaluation, cancellation, callback order, and performance |

A test that checks only array contents may miss logging; a test using only `===` may fail spuriously because a new array was allocated. **Test suites must match the actual contract**.

## 18. Self-Check Exercises

**Exercise 1 — Signature.** An API accepts `(A -> B)` and `Option<A>`, returning `Option<B>`. From the signature alone, is that enough to confirm it is a Functor `map`? Name the two laws that still must be checked.

**Exercise 2 — Identity.** Given:

~~~ts
function mapSorted(
  values: readonly number[],
  f: (n: number) => number
): number[] {
  return values.map(f).sort((a, b) => a - b);
}
~~~

Find an input and a function `f` for which the identity law fails.

**Exercise 3 — Analyzing Option.** Why is `mapOption({ tag: "none" }, f)` allowed not to call `f`? Explain identity and composition for this branch.

**Exercise 4 — Composition Lost on Key Changes.** Use the data from section 11 to explain why `mapKeys(mapKeys(original, f), g)` differs from `mapKeys(original, x => g(f(x)))`.

**Exercise 5 — Purity.** For `[1, 2].map(f).map(g)` and `[1, 2].map(x => g(f(x)))`, if each callback writes a log line, are the results and log orders the same?

**Exercise 6 — Reader.** Implement `mapReader(reader, f)` and prove via equational reasoning that both laws hold for all `env` when `reader` and `f` are pure.

**Exercise 7 — `map` or `flatMap`?** Given `Option<string>` and `parsePositive: string -> Option<number>`, why does `mapOption` produce `Option<Option<number>>` whereas `flatMapOption` produces `Option<number>`?

**Exercise 8 — API Design.** A library provides `map` on lists that automatically drops any `null` results. Give a counterexample violating identity. Propose a clearer API name and how to use it if both mapping and filtering are genuinely needed.

### Suggested Answers

1. **Not enough**. The signature describes only the shape of the operation; you must verify `map(id, fa) ≡ fa` and `map(g, map(f, fa)) ≡ map(g ∘ f, fa)`.
2. Pick `values = [3, 1, 2]` and `f = n => n`. The result `mapSorted(values, f)` is `[1, 2, 3]`, differing in order from the input.
3. The `none` branch contains no `A` to pass to the callback; mapping with any function still yields `none`. Thus both sides of identity and composition equal `none`.
4. Because `f` maps both keys 1 and 3 to `x`; merging the collision loses order and value information. Applying `g` afterward leaves `"B"` as the final value; applying the composed function in one pass leaves `"C"` as the final value. Composition fails.
5. The result contents can be the same, yet the log order differs: two map passes run all `f` then all `g`, whereas one map pass runs `f` then `g` for each element.
6. `mapReader(reader, id)(env) = id(reader(env)) = reader(env)`. For composition, `mapReader(mapReader(reader, f), g)(env) = g(f(reader(env))) = mapReader(reader, g ∘ f)(env)`.
7. `map` only replaces the value inside the `some` layer; `parsePositive` already returns another `Option`, so two layers appear. `flatMap` replaces the value without wrapping it in an extra context layer.
8. Pick `[null, 1]` and the identity function; the result becomes `[1]`, violating identity. You can name it `filterMap`/`mapNotNull` with an explicit contract, or use `map` followed by `filter` in two separate steps.

## 19. Takeaways for Using Functors in Software Design

- **An API named `map` is not automatically a Functor.** What must be evaluated is the transformation signature `F<A> -> F<B>` and the two laws: **identity** and **composition**.
- **The laws are stated in terms of value semantics.** New arrays/functions can differ in reference from old ones and still be equivalent; a side-effectful API can return the right value yet differ in behavior.
- **Know what you are mapping over.** `Result` typically maps the success side; `Map<K, V>` maps values more safely than keys when key collisions discard data.
- **The laws enable composition and optimization.** In a pure environment, two `map` calls can be fused into one `map` with the composed function; when I/O, mutation, errors, or lazy evaluation are present, runtime behavior must also be analyzed.
- **Functors differ from Monads and folds.** `map` transforms values inside a context, `flatMap` chains context-producing computations, and `fold` accumulates results.
- **The type system catches many mistakes, yet does not prove algebraic laws automatically.** Designing APIs with clear contracts, testing the laws under the right equivalence model, and auditing side effects are how Functors are applied effectively in practical programming.
