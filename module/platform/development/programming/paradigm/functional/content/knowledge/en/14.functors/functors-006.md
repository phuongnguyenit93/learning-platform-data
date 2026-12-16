# Nested Functors and Transforming Across Multiple Context Layers

## 1. When a Value Sits Inside Multiple Wrappers

In Functional Programming, a **Functor** expresses the ability to apply a transformation function to values **inside a context** while preserving the shape of that context. For an array, `map` transforms each element; for an optional value, `map` transforms only when a value is present; for a failable result, `map` transforms only the success branch.

When building real applications, data is often nested several layers deep:

- `Array<Option<A>>`: there is a list of slots, where each individual slot may have no value.
- `Option<Array<A>>`: the entire list may be absent; if present, the inner elements are `A`.
- `Result<Option<A>, E>`: the operation may fail; even if it succeeds, a value may still not be found.
- `Promise<Result<Array<A>, E>>`: data arrives asynchronously, may carry a business error, and holds a list.

The task is to turn a value `A` into `B` using a pure function `f: A → B` while **preserving all those enclosing wrappers**:

```text
A  ─────────── f ───────────> B

G<A> ────── mapG(f) ────────> G<B>

F<G<A>> ── mapF(mapG(f)) ──> F<G<B>>
```

In `F<G<A>>`, `mapF` traverses the **outer** layer, and then `mapG` traverses the **inner** layer. If there are three or four layers, we lift the function layer by layer until we reach the `A` value.

This is knowledge about **language models**: what a context structure says about data, when callbacks run, and what is preserved. Examples use TypeScript with custom `Option`/`Result` types. TypeScript/JavaScript does not include these two types as built-in language constructs.

### Lesson Objectives

After this lesson, you should be able to explain and practice mapping across two or more layers; distinguish wrapper ordering; use the two Functor laws to reason about composition; recognize when `map` is insufficient and `flatMap`, `sequence`, or `traverse` is needed; and avoid introducing side effects, mutable state, or false assumptions about lazy evaluation into transformations.

## 2. Review of the Functor Laws and the Meaning of `map`

Conceptually, a Functor `F` provides a mapping operation:

```text
mapF : (A → B) → F<A> → F<B>
```

Simple example with arrays:

```ts
const pricesVnd: ReadonlyArray<number> = [100_000, 200_000];

const labels = pricesVnd.map((n) => String(n) + " VND");
// ["100000 VND", "200000 VND"]
```

The array remains an array, keeping the exact same slot count and element order. The function passed to `map` determines the **new contents**; the Functor determines **how to traverse the structure**.

Simply having a method named `map` is not enough to qualify as a true Functor. Two laws must be preserved under an appropriate equivalence relation.

### Identity Law

```text
mapF(id, fa) = fa

where id(x) = x.
```

Mapping with the identity function does not alter the meaning of the structure.

### Composition Law

Given `f: A → B` and `g: B → C`:

```text
mapF(g, mapF(f, fa)) = mapF(g ∘ f, fa)

(g ∘ f)(x) = g(f(x))
```

Two consecutive mappings are equivalent to one mapping with the composed function, **keeping the order `f` first, then `g`**.

```ts
const xs = [1, 2, 3];
const plusOne = (n: number) => n + 1;
const doubled = (n: number) => n * 2;

const left = xs.map(plusOne).map(doubled);
const right = xs.map((n) => doubled(plusOne(n)));
// Both: [4, 6, 8].
```

The composition law does **not** state that `xs.map(f).map(g)` equals `xs.map(g).map(f)`. Two pure functions still may not commute.

These laws are understood primarily for **pure, well-typed** transformations and by observing **semantic values**. In JavaScript, two arrays with equal contents can have different references, so `Object.is` cannot be used to verify the identity law for every `map` implementation.

## 3. Creating the `Option` Functor Alongside Arrays

`Option<T>` expresses a value of type `T` that may be **present** (`some`) or **absent** (`none`):

```ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const none: Option<never> = { kind: "none" };

function some<T>(value: T): Option<T> {
  return { kind: "some", value };
}

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return option.kind === "some"
    ? some(f(option.value))
    : none;
}
```

Trying it out:

```ts
mapOption(some(4), (n) => n * 2);           // some(8)
mapOption(none as Option<number>, (n) => n * 2); // none
```

With `none`, the callback does not run and the missing-data state is preserved. With `some`, the callback runs once on the inner data.

Defining a matching helper for arrays:

```ts
function mapArray<A, B>(
  values: ReadonlyArray<A>,
  f: (value: A) => B,
): ReadonlyArray<B> {
  return values.map(f);
}
```

The two contexts behave differently:

| Functor | Number of inner values | How `map` behaves |
| --- | --- | --- |
| `Array<A>` | Zero, one, or many elements | Runs callback on each element in order |
| `Option<A>` | Zero or exactly one | Runs callback only on the `some` branch |

From here an important question arises: **if every element of an array is itself an Option, which callback must run first?**

## 4. `Array<Option<A>>`: A List of Possibly Missing Values

Suppose a system records three measurements, where the second run failed to capture a number:

```ts
const measurements: ReadonlyArray<Option<number>> = [
  some(10),
  none,
  some(20),
];
```

We want to double the present values while keeping the missing slot in place.

A single ordinary `map` only extracts `Option<number>`; the callback does not receive `number` directly. We need **map inside map**:

```ts
const result = measurements.map((option) =>
  mapOption(option, (n) => n * 2),
);

// [some(20), none, some(40)]
```

Step-by-step:

1. `measurements.map` iterates over elements of the outer array.
2. At each position, `mapOption` checks whether it is `some` or `none`.
3. Only numeric values inside `some` are doubled.
4. The resulting array still has three slots; the second slot remains `none`.

Type flow:

```text
ReadonlyArray<Option<number>>
    │  mapArray
    ▼
Option<number>
    │  mapOption(n => n * 2)
    ▼
Option<number>
    │
    ▼
ReadonlyArray<Option<number>>
```

This approach fits when **a missing position is itself business information**: daily measurement history, survey form fields, student result lists, or report rows.

### Creating a Helper for a Fixed Wrapper Stack

```ts
function mapArrayOption<A, B>(
  items: ReadonlyArray<Option<A>>,
  f: (value: A) => B,
): ReadonlyArray<Option<B>> {
  return mapArray(items, (item) => mapOption(item, f));
}

const labels = mapArrayOption(
  measurements,
  (n) => String(n) + " units",
);
// [some("10 units"), none, some("20 units")]
```

`mapArrayOption` is the mapping operation of the **composed Functor** `Array ∘ Option`. It transforms `Array<Option<A>>` into `Array<Option<B>>` without silently dropping any layer.

## 5. `Option<Array<A>>`: The Entire List May Not Exist

Reversing the order of the two layers changes the data's semantics:

```ts
const maybeList: Option<ReadonlyArray<number>> =
  some([10, 20]);

const doubledList = mapOption(
  maybeList,
  (values) => values.map((n) => n * 2),
);
// some([20, 40])
```

Here:

1. `mapOption` traverses the **outermost Option**.
2. Only when the Option is `some` does the callback receive the array and call `Array.map`.
3. If the Option is `none`, no array is traversed.

```ts
const listNotAvailable: Option<ReadonlyArray<number>> = none;

const stillUnavailable = mapOption(
  listNotAvailable,
  (values) => values.map((n) => n * 2),
);
// none
```

Helper for this context:

```ts
function mapOptionArray<A, B>(
  value: Option<ReadonlyArray<A>>,
  f: (item: A) => B,
): Option<ReadonlyArray<B>> {
  return mapOption(value, (items) => mapArray(items, f));
}
```

Three situations to distinguish:

```ts
const noList: Option<ReadonlyArray<number>> = none;
const emptyList: Option<ReadonlyArray<number>> = some([]);
const someList: Option<ReadonlyArray<number>> = some([1, 2]);
```

| State | Possible chosen meaning |
| --- | --- |
| `none` | The entire list does not exist or is unavailable yet |
| `some([])` | The list exists, and it is empty |
| `some([1,2])` | The list exists with two elements |

**`Array<Option<A>>` is not equivalent to `Option<Array<A>>`.** The former allows individual slots to be missing; the latter only states whether the **entire list** is present or absent. You cannot use `map` to automatically swap the two layers without deciding what a missing element means.

## 6. Do Not Arbitrarily Swap Context Layer Order

Consider a form with three fields where the second field is empty:

```ts
const fields: ReadonlyArray<Option<string>> = [
  some("name"),
  none,
  some("email"),
];
```

`Array<Option<string>>` preserves all three positions. To turn it into `Option<ReadonlyArray<string>>`, we must choose **a policy**:

- If any field is missing, treat the whole form as invalid: return `none`.
- If missing fields are dropped: return an array with `"name"` and `"email"`, losing the second position.
- If defaults are filled in: return a three-element array, introducing a business decision.
- If explainable errors must be kept: use `Result` with error details instead of `Option.none`.

There is no single default answer. Type names make the choice explicit:

| Type | What is preserved? |
| --- | --- |
| `Array<Option<A>>` | Positions and presence/absence of each position |
| `Option<Array<A>>` | Presence/absence of the entire array; inner array if present |
| `Array<Result<A,E>>` | Individual result or error for each element |
| `Result<Array<A>,E>` | Overall success/error of the whole operation |

In theory, turning `F<G<A>>` into `G<F<A>>` is a form of **context transposition**; the `sequence` operation can perform this **when the structures support it**, under specific laws and policies. Two standalone `map` calls are not enough.

## 7. `Result<Option<A>, E>`: Success-Yet-Not-Found Still Differs from Error

`Result<A,E>` describes a computation that succeeds with `A` or fails with `E`. Let us define a simple version:

```ts
type Result<T, E> =
  | Readonly<{ kind: "ok"; value: T }>
  | Readonly<{ kind: "err"; error: E }>;

function ok<T>(value: T): Result<T, never> {
  return { kind: "ok", value };
}

function err<E>(error: E): Result<never, E> {
  return { kind: "err", error };
}

function mapResult<A, B, E>(
  value: Result<A, E>,
  f: (a: A) => B,
): Result<B, E> {
  return value.kind === "ok"
    ? { kind: "ok", value: f(value.value) }
    : value;
}
```

A product ID lookup query can have three outcomes:

```ts
type LookupError = "forbidden" | "unavailable";

const found: Result<Option<number>, LookupError> =
  ok(some(7));

const missing: Result<Option<number>, LookupError> =
  ok(none);

const failed: Result<Option<number>, LookupError> =
  err("forbidden");
```

Converting the ID into a label by stepping through both layers:

```ts
function labelLookup(
  result: Result<Option<number>, LookupError>,
): Result<Option<string>, LookupError> {
  return mapResult(result, (optionalId) =>
    mapOption(optionalId, (id) => "ID-" + id),
  );
}

labelLookup(found);   // ok(some("ID-7"))
labelLookup(missing); // ok(none)
labelLookup(failed);  // err("forbidden")
```

Distinguish **`ok(none)` from `err(...)`**: a query that succeeded yet found no record is a different state from an access-permission error or network failure. `mapResult` preserves errors; `mapOption` preserves absence.

### Swapping the Order: `Option<Result<A,E>>`

`Option<Result<A,E>>` means something else: there may **not be a result to inspect yet**; if there is one, that result succeeded or failed.

```ts
const notAttempted: Option<Result<number, LookupError>> =
  none;

const triedButFailed: Option<Result<number, LookupError>> =
  some(err("forbidden"));

const succeeded: Option<Result<number, LookupError>> =
  some(ok(10));

const mapped = mapOption(
  succeeded,
  (r) => mapResult(r, (n) => n * 2),
);
// some(ok(20))
```

If business logic distinguishes "query not yet run" from "ran and found nothing," the layering of Option and Result must be chosen to match the **actual states to represent**.

## 8. `Promise<Result<A,E>>`: Asynchronous Results with Their Own Error Layer

In JavaScript, `Promise` has a `then` method to transform the value when the Promise fulfills. We can use it to illustrate lifting a **synchronous function** over an asynchronous layer:

```ts
function mapPromise<A, B>(
  promise: Promise<A>,
  f: (value: A) => B,
): Promise<B> {
  return promise.then(f);
}
```

Transforming across Promise and Result:

```ts
const apiResult: Promise<Result<number, LookupError>> =
  Promise.resolve(ok(200));

const labeledApiResult: Promise<Result<string, LookupError>> =
  mapPromise(apiResult, (result) =>
    mapResult(result, (code) => "HTTP-" + code),
  );

// await labeledApiResult -> ok("HTTP-200")
```

If the inside is `err("unavailable")`, the `mapResult` callback does not run and the error is preserved. However, if the **Promise rejects**, `then`'s fulfillment callback does not run either and the new Promise remains rejected; `mapResult` **does not catch Promise rejections**.

```text
Promise.resolve(err("forbidden"))
  -> Promise fulfilled with a business-error Result

Promise.reject(Error("network"))
  -> Promise rejected; there is no Result to map yet
```

Applications must normalize network errors, decoding errors, business errors, and retries at the I/O boundary. `Promise<Result<A,E>>` usually requires clear rules specifying which error branch is managed at which layer.

**Semantic note:** `Promise` does not imply lazy evaluation. A Promise-returning function may start I/O as soon as it is called; `then` only waits and transforms the result. If the callback returns a thenable or a new Promise, JavaScript automatically assimilates the result per `then` mechanics; this detail differs from a general pure `map`. Functor laws for Promise should be understood under an appropriate observational model and with pure synchronous callbacks, rather than requiring identical Promise references or identical microtask scheduling.

## 9. Traversing Four Layers: `Promise<Result<Array<Option<A>>,E>>`

Suppose a service returns a list of orders; the request can fail, and some slots contain no order. Goal: render a summary string for each valid order.

```text
Promise<
  Result<
    ReadonlyArray<
      Option<Order>
    >,
    LookupError
  >
>
```

Pure business function:

```ts
type Order = Readonly<{
  id: string;
  amountVnd: number;
}>;

type OrderView = Readonly<{
  label: string;
  amountLabel: string;
}>;

function toOrderView(order: Order): OrderView {
  return {
    label: "Order " + order.id,
    amountLabel: String(order.amountVnd) + " VND",
  };
}
```

Lifting it through the four layers in order **Promise → Result → Array → Option**:

```ts
type LoadedOrders =
  Promise<Result<ReadonlyArray<Option<Order>>, LookupError>>;

type LoadedViews =
  Promise<Result<ReadonlyArray<Option<OrderView>>, LookupError>>;

function mapLoadedOrders(source: LoadedOrders): LoadedViews {
  return mapPromise(source, (result) =>
    mapResult(result, (items) =>
      mapArray(items, (option) =>
        mapOption(option, toOrderView),
      ),
    ),
  );
}
```

Using sample data:

```ts
const loaded: LoadedOrders = Promise.resolve(
  ok([
    some({ id: "A1", amountVnd: 200_000 }),
    none,
    some({ id: "B2", amountVnd: 80_000 }),
  ]),
);

const transformed = await mapLoadedOrders(loaded);

// ok([
//   some({ label: "Order A1", amountLabel: "200000 VND" }),
//   none,
//   some({ label: "Order B2", amountLabel: "80000 VND" }),
// ])
```

The four layers retain their exact meanings:

1. **Promise:** the result arrives asynchronously.
2. **Result:** business errors stay errors.
3. **Array:** all three slots stay in order.
4. **Option:** missing slots remain `none`.

`toOrderView` runs **only twice** for the two `some` values. If Result is an error, it does not run; if the Promise rejects, `then`'s callback does not run either.

You can name the entire transformation—like `mapLoadedOrders`—so calling business code stays readable. Having multiple nested callbacks reflects the **actual depth of the data type**; before trying to make them vanish, check whether any layer is genuinely unnecessary in the domain.

## 10. Why Does Composing Two Functors Still Obey the Laws?

Suppose `F` and `G` are both lawful Functors on appropriate types. Define:

```text
H<A> = F<G<A>>

mapH(f) = mapF(mapG(f))
```

We can explain `H`'s two laws from the laws of `F` and `G`.

### 10.1. Identity Law

```text
mapH(id, value)
  = mapF(mapG(id), value)
  = mapF(id, value)          [identity of G]
  = value                    [identity of F]
```

Hence, mapping the identity function through two layers **does not alter the semantic value of the nested data**.

```ts
const nested: ReadonlyArray<Option<number>> = [
  some(3),
  none,
  some(7),
];

const identityMapped = mapArrayOption(nested, (x) => x);
// Equivalent in content to [some(3), none, some(7)].
```

Array references or `some` wrapper objects may differ because `map` creates new structures; that does not violate the law when comparing by **semantic value**.

### 10.2. Composition Law

Given `f: A → B` and `g: B → C`:

```text
mapH(g, mapH(f, value))
      =
mapH(g ∘ f, value)
```

The reason is that each layer preserves function composition. With an array of Options:

```ts
const f = (n: number) => n + 2;
const g = (n: number) => n * 3;

const separate = mapArrayOption(
  mapArrayOption(nested, f),
  g,
);

const combined = mapArrayOption(
  nested,
  (n) => g(f(n)),
);

// Both: [some(15), none, some(27)].
```

This is the basis for fusing pipelines with multiple `map` passes when callbacks are pure. It preserves the **order `f` first, `g` second**; it does not prove that `f` and `g` commute.

### 10.3. One Pass Instead of Two

```ts
const twoPasses = nested
  .map((item) => mapOption(item, (n) => n + 1))
  .map((item) => mapOption(item, (n) => n * 2));

const onePass = nested.map((item) =>
  mapOption(item, (n) => (n + 1) * 2),
);
```

Both are equivalent in output data if the transformations are pure. `onePass` traverses the outer array once instead of twice; whether to fuse depends on data size, code clarity, and performance measurements. With side-effectful callbacks, fusing can change the **order of side effects across elements**: two `map` passes complete all `f` calls before all `g` calls, whereas one pass calls `f` then `g` for each element.

## 11. Distinguishing `map`, `flatMap`, `sequence`, and `traverse`

These are four operations easily confused when encountering nested types:

| Operation | Idea | Result shape |
| --- | --- | --- |
| `map` | Transform content, keep context | `F<A> → F<B>` |
| `flatMap`/`bind` | Chain a step returning the same context type, removing the extra layer | `F<A> → F<B>` from `A → F<B>` |
| `sequence` | Swap two context layers under allowed laws | `F<G<A>> → G<F<A>>` when supported |
| `traverse` | Transform each element into a contextual result and collect them | `F<A> → G<F<B>>` when supported |

Not every pair of Functors allows swapping layers via `sequence`; this operation requires **additional algebraic structure** such as Applicative/Traversable and a specific semantics.

### 11.1. `flatMap` Unwraps a Same-Kind Context Layer

Suppose a function transforms a number into an Option:

```ts
function safeHalf(n: number): Option<number> {
  return n % 2 === 0 ? some(n / 2) : none;
}

const mapped = mapOption(some(8), safeHalf);
// some(some(4)): has two Option layers.
```

If we want a result with only one Option layer:

```ts
function flatMapOption<A, B>(
  value: Option<A>,
  f: (item: A) => Option<B>,
): Option<B> {
  return value.kind === "some" ? f(value.value) : none;
}

flatMapOption(some(8), safeHalf); // some(4)
flatMapOption(some(7), safeHalf); // none
```

`flatMapOption` unwraps the Option layer created by the callback. It **does not turn** `Array<Option<A>>` into `Option<Array<A>>`.

### 11.2. `sequence`: All Elements Must Be Present

A sensible policy for a list of optional values is: **return the whole list only if all values are present**.

```ts
function sequenceOptionArray<A>(
  items: ReadonlyArray<Option<A>>,
): Option<ReadonlyArray<A>> {
  const values: A[] = [];

  for (const item of items) {
    if (item.kind === "none") return none;
    values.push(item.value);
  }

  return some(values);
}
```

Results:

```ts
sequenceOptionArray([some(1), some(2)]);
// some([1, 2])

sequenceOptionArray([some(1), none, some(3)]);
// none

sequenceOptionArray([]);
// some([]): no element violates the condition.
```

This converts `Array<Option<A>> → Option<Array<A>>` under the policy **"upon seeing one `none`, the entire result is `none`."** If you want to drop missing elements, that is a different operation whose result is normally `Array<A>`. If you want to keep missing positions, keep `Array<Option<A>>`.

The snippet mutates a local array, without mutating input data or affecting anything externally. For valid inputs, the function produces a deterministic result. That is an example of **controlled local mutation** to avoid unnecessary accumulator copies.

### 11.3. `traverse`: Transform and Collect Context Together

Instead of already having `Array<Option<A>>`, suppose we have `Array<string>` and a function parsing each string into `Option<number>`:

```ts
function parsePositiveInt(text: string): Option<number> {
  const n = Number(text);
  return Number.isSafeInteger(n) && n > 0 ? some(n) : none;
}
```

Ordinary `map` produces a list of Options:

```ts
const parsedEach = ["12", "7", "bad"].map(parsePositiveInt);
// [some(12), some(7), none]
```

`traverse` produces a single **Option of the resulting list**:

```ts
function traverseOptionArray<A, B>(
  items: ReadonlyArray<A>,
  f: (item: A) => Option<B>,
): Option<ReadonlyArray<B>> {
  const result: B[] = [];

  for (const item of items) {
    const mapped = f(item);
    if (mapped.kind === "none") return none;
    result.push(mapped.value);
  }

  return some(result);
}

traverseOptionArray(["12", "7"], parsePositiveInt);
// some([12, 7])

traverseOptionArray(["12", "bad"], parsePositiveInt);
// none
```

With pure, terminating callbacks, the result is equivalent to `sequenceOptionArray(items.map(f))`. However, `items.map(f)` executes `f` for **every element** before `sequence` runs; `traverseOptionArray` can short-circuit early upon encountering `none`. If `f` has side effects or does not terminate, the two versions can differ in timing and invocation count; do not apply algebraic laws mechanically to impure callbacks.

## 12. Nested `Result`: Per-Element Errors vs. Whole-Operation Errors

`Array<Result<A,E>>` lets **each row** have its own error; `Result<Array<A>,E>` represents **the whole process** succeeding or failing. A `sequence` operation can convert between the two under a fail-fast policy:

```ts
function sequenceResultArray<A, E>(
  rows: ReadonlyArray<Result<A, E>>,
): Result<ReadonlyArray<A>, E> {
  const values: A[] = [];

  for (const row of rows) {
    if (row.kind === "err") return row;
    values.push(row.value);
  }

  return ok(values);
}

const rows: ReadonlyArray<Result<number, string>> = [
  ok(10),
  err("row-2-invalid"),
  ok(30),
];

sequenceResultArray(rows);
// err("row-2-invalid")
```

The **first error in list order** is retained; successful rows are not returned once an error is seen. If business requirements demand **collecting all errors** so the user can fix them in one pass, you need an accumulator or an **error-accumulating** result type; fail-fast `sequenceResultArray` does not meet that requirement.

Because list order determines the first error, reordering checks can change which error is shown. Functor laws do not permit arbitrarily shuffling validation checks or side effects.

## 13. Immutability, Performance, and Lazy Evaluation

### 13.1. `map` Does Not Guarantee Pure Functions

```ts
let calls = 0;

const source: ReadonlyArray<Option<number>> = [
  none,
  some(2),
  some(5),
];

const observed = mapArrayOption(source, (n) => {
  calls += 1;
  return n * 10;
});

// calls === 2
```

This snippet reveals how many times the callback ran, yet the transformation function **mutates an external variable** and is therefore impure. For pure, terminating functions, fusing `map` operations is justified by the Functor laws; for functions with logging/I/O/state, changing pipeline structure can alter invocation counts and effect ordering.

### 13.2. `Readonly` Does Not Mean Deep Immutability

```ts
type Person = Readonly<{
  name: string;
  tags: ReadonlyArray<string>;
}>;

const persons: ReadonlyArray<Option<Person>> = [
  some({ name: "Lan", tags: ["admin"] }),
];

const renamed = mapArrayOption(
  persons,
  (person): Person => ({
    ...person,
    name: person.name.toUpperCase(),
  }),
);
```

`map` creates a new array and a new `some` wrapper, yet spreading `{ ...person }` copies only one level; `tags` can still share references with the old data. `Readonly` only assists TypeScript compile-time checking and does not freeze objects at runtime. If other mutable references exist in the system, appropriate snapshots and write ownership must be designed.

### 13.3. Each Layer Has Its Own Evaluation Timing

- `Array.map` in JavaScript typically runs callbacks synchronously when called.
- `mapOption` runs callbacks only on `some`.
- `mapResult` runs callbacks only on `ok`.
- `Promise.then` waits for fulfillment; the request may already have started beforehand.
- A generator/iterator can yield elements on demand, yet **does not automatically memoize previously yielded elements**.

Thus nesting Functors does not itself dictate eager or lazy evaluation. Putting a function that reads the current time or mutable state inside a callback can make results depend on when evaluation is forced. When you need to reason about outputs, use pure functions and pass external dependencies as explicit inputs.

### 13.4. Choosing the Right Level of Abstraction

Two `map` passes over a large array can allocate two intermediate arrays; fusing pure transformations into one pass can reduce temporary memory and traversal count. Yet an abstract helper for four layers `F<G<H<I<A>>>>` can also make code hard to read if the team does not use it regularly. Prefer naming transformations by **business meaning**, benchmarking performance on representative data, and keeping abstractions right-sized.

## 14. Real-World Application: Displaying Orders with Missing Slots

Suppose a UI needs to display orders fetched from an API; the API can fail, while some slots contain no order data.

The result type might be:

```text
Promise<Result<ReadonlyArray<Option<Order>>, LoadError>>
```

Designing along clear boundaries:

1. **I/O layer** fetches data and manages timeouts, requests, retries, and normalizing failures into a unified contract.
2. **Validation layer** checks external data before treating it as a valid `Order`.
3. **Pure business core** defines `toOrderView` along with mapping helpers over the corresponding contexts.
4. **Presentation layer** distinguishes a failed request, an empty list, a missing slot, and a valid order.

As a result, data is transformed without hiding errors or losing list positions. If the context stack grows too deep for practical needs, it can be replaced with a domain-specific state type, such as `Loading | LoadFailed | LoadedRows`. Decisions about type shapes should serve how the product handles state, rather than maximizing the number of Functor layers.

Connecting to **functional core, imperative shell**: the pure core maps contents; the outer shell handles I/O and side effects. Having `Promise`, `Result`, and `Option` helps distinguish context kinds, yet does not automatically ensure the application handles transactions, retries, or network failures properly.

## 15. Common Confusions

### Confusion 1 — Outer `map` Already Processes the Innermost Value

`measurements.map((x) => x)` still returns `Array<Option<number>>`. To multiply the inner numbers, you must go through `mapOption`.

### Confusion 2 — Swapping Context Layers Changes Nothing

`Array<Option<A>>` preserves absence **per slot**; `Option<Array<A>>` preserves absence **for the entire list**. The two types are not freely interchangeable.

### Confusion 3 — `flatMap` Always Solves Every Kind of Nesting

`flatMapOption` chains steps that return `Option` and removes one `Option` layer; it does not turn an array of Options into an Option of an array. `sequence` and `traverse` solve those other problems.

### Confusion 4 — Dropping Errors in `Result` Is a Valid `map`

`mapResult` preserves the `err` branch. If you want to turn an error into a default value, you need a recovery step with an **explicit name and business policy**; never erase error details implicitly.

### Confusion 5 — `Promise<Result<A,E>>` Has Only One Kind of Error

A Promise can reject, whereas a Result can be `err`. They need to be categorized at the application boundary.

### Confusion 6 — Writing `map` Automatically Makes a Program Pure and Immutable

A callback can still mutate external variables or inner objects. `ReadonlyArray` and `Readonly` assist only type checking; runtime purity and immutability depend on actual program behavior.

## 16. Practice Exercises

### Exercise 1 — Transforming Through `Array<Option<number>>`

```ts
const scores: ReadonlyArray<Option<number>> = [
  some(6),
  none,
  some(9),
];
```

Requirement: multiply scores by `10` while preserving missing slots. Expected result: `[some(60), none, some(90)]`.

Hint:

```ts
const scaled = scores.map((opt) =>
  mapOption(opt, (n) => n * 10),
);
```

Explain why `scores.map((n: number) => n * 10)` does not match the input type.

### Exercise 2 — Missing List vs. Empty List

Given:

```ts
const a: Option<ReadonlyArray<number>> = none;
const b: Option<ReadonlyArray<number>> = some([]);
```

Use `mapOptionArray` to double each element. Predict both results, then explain why `none` and `some([])` should not be conflated.

### Exercise 3 — Successful Result with No Data

```ts
const x: Result<Option<number>, string> = ok(some(5));
const y: Result<Option<number>, string> = ok(none);
const z: Result<Option<number>, string> = err("offline");
```

Apply `(n) => n + 1` through both layers. Expected results: `ok(some(6))`, `ok(none)`, `err("offline")`.

### Exercise 4 — Converting `Array<Option<A>>` to `Option<Array<A>>`

Predict the results of:

```ts
sequenceOptionArray([some(1), some(2)]);
sequenceOptionArray([some(1), none, some(3)]);
sequenceOptionArray([]);
```

Answer: `some([1,2])`, `none`, `some([])`. Why does `some([])` make sense under the "all elements present" policy?

### Exercise 5 — Choosing the Right Transformation

| Input and desired output | Appropriate tool |
| --- | --- |
| `Option<number> → Option<string>` with `number → string` | `mapOption` |
| `Option<Option<number>> → Option<number>` | `flatMap` or join |
| `Array<Option<number>> → Option<Array<number>>` | `sequence` |
| `Array<string> → Option<Array<number>>` via Option-returning parser | `traverse` |
| `Promise<Result<Order,E>> → Promise<Result<View,E>>` | `mapPromise` combined with `mapResult` |

### Exercise 6 — Checking the Composed Functor Laws

Given `nested = [some(3), none, some(7)]`, `f(n) = n + 2`, and `g(n) = n * 3`, prove:

```text
mapArrayOption(mapArrayOption(nested, f), g)
    =
mapArrayOption(nested, x => g(f(x)))
```

Both sides must evaluate to `[some(15), none, some(27)]`. The formal reason is the composition law of both Array and Option, not merely that these three sample values happen to match.

### Exercise 7 — Data Import Architecture

A CSV import application wants to **display all validation errors** across 1,000 rows, writing data only when every row is valid.

Would you keep `Array<Result<Row, ValidationError>>` during validation or convert immediately to `Result<Array<Row>, ValidationError>`? If you used the lesson's fail-fast `sequenceResultArray`, which errors would be omitted? Propose how to accumulate errors with row numbers, identifying which parts are pure functions and which require I/O access.

### Self-Assessment Questions

1. How do you lift `f: A → B` into `F<G<A>> → F<G<B>>`?
2. How do the identity laws of `F` and `G` prove the identity law of the composed Functor?
3. Does the composition law allow swapping the order of `f` and `g`?
4. Why cannot `Option<Array<A>>` directly represent "the second position is missing"?
5. How does `Result<Option<A>,E>` differ from `Option<Result<A,E>>` in business states?
6. Why does a Promise rejection not automatically become `Result.err` when calling `mapResult`?
7. How do `flatMap` and `sequence` solve two different kinds of nesting?
8. Why does `sequenceOptionArray([])` return `some([])` under the chosen policy?
9. In what situation does `traverseOptionArray` short-circuit early and differ from `array.map(f)` followed by `sequence` in callback call count?
10. Under what condition can two `map` passes across multiple layers be fused while preserving semantics?

## 17. Master the Wrapper Layers Before Optimizing the Pipeline

The core formula:

```text
f                   : A → B
mapG(f)             : G<A> → G<B>
mapF(mapG(f))       : F<G<A>> → F<G<B>>
```

With more layers, continue **mapping through the outer layer, then the inner layer** until reaching the exact value type to transform. When the layers are lawful Functors and the transformation function is pure, the composed structure still preserves the identity and composition laws.

Yet **layer order is also data meaning**. A list of missing values differs from a possibly nonexistent list; a per-row error differs from a request-wide error; an asynchronous value differs from a ready value. `map` transforms while preserving context; `flatMap` removes one same-kind context layer when chaining steps; `sequence`/`traverse` transpose and collect contexts according to explicit policies.

Understanding these distinctions helps apply Functional Programming in software design: keeping data immutable, never hiding errors or losing information, controlling side effects at boundaries, and selecting higher-order functions whose contracts match the business domain.
