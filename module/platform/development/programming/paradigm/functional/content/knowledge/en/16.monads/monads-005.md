# Distinguishing `map`, `flatMap`, and `flatten` by Data Type

## Learning Objectives

In **Functional Programming**, a transformation often does not take a plain value of type `A` directly, but takes a value placed inside a **context** such as `Option<A>` (present or absent data), `Result<A, E>` (success or error), `A[]` (multiple values), or `Promise<A>` (asynchronous result). When the transformation function itself also returns a context, we must clearly distinguish **`map`**, **`flatMap`**, and **`flatten`** to preserve the right types and semantics.

After this lesson, learners will be able to:

- Read the input/output types of the three operations and predict the number of context layers created or removed.
- Explain why `map` with a function `A → F<B>` can produce `F<F<B>>`, whereas `flatMap` yields `F<B>`.
- Write and use the three operations on `Option`, `Result`, and lists, and recognize how JavaScript's `Promise` differs.
- Distinguish **flattening one layer of the same context** from trying to merge two different context types.
- Understand the relationship between Functor, Monad, `pure`, the Monad laws, and composability.
- Choose the right operation for problems that may lack data, may fail, return multiple values, or need to perform I/O; explain trade-offs regarding side effects, ordering, and lazy evaluation.

## 1. The Problem: When a Function's Result Is Also Wrapped

Suppose we have a value `some("42")` and a function that converts a string into a number, except the function can fail. Then the signature of the transformation is no longer `string → number`, but:

```text
parseNumber : string → Option<number>
```

If we use `map` to run `parseNumber` on `Option<string>`:

```text
Option<string>
    -- map(parseNumber) -->
Option<Option<number>>
```

Why are there two `Option` layers? Because `map`'s job is to **preserve the existing context layer** and place the callback's return value inside it. The callback already returned an `Option<number>`, so the result takes the form `Option<Option<number>>`.

If we want to keep processing the number and only need to know "is there a number or not?", we usually want one layer:

```text
Option<string>
    -- flatMap(parseNumber) -->
Option<number>
```

Or we can split that into two steps:

```text
Option<string>
    -- map(parseNumber) -->
Option<Option<number>>
    -- flatten -->
Option<number>
```

The three operations address three different purposes:

- **`map`:** transforms a value **inside** a context, keeping one outer context layer.
- **`flatten`** (also called `join`): removes **one layer** when two layers of the same context type are nested.
- **`flatMap`** (also called `bind` or `chain`): applies a context-producing function, then flattens one layer; typically expresses a **contextual computation step dependent on the previous result**.

Not every nested layer is something that should be removed. For example, `Option<Option<A>>` can carry its own business meaning: **no configuration**, **configuration exists but field is left blank**, and **has a value** are three distinct states. Only use `flatten` when the contract genuinely intends to merge those states.

## 2. Look at the Signatures Before Looking at the Code

The symbol `F` represents a context structure; `A`, `B` are value types. In typical Monad types, the three conceptual signatures are:

```text
map     : (A → B)   → F<A>    → F<B>

flatten :              F<F<A>> → F<A>

flatMap : (A → F<B>) → F<A>    → F<B>
```

Conceptually, if `F` supports appropriate `map` and `flatten`:

```text
flatMap(f, fa) = flatten(map(f, fa))
flatten(ffa)   = flatMap(id, ffa)
```

where `id(x) = x`. These equations require matching types and structural semantics; they do not imply that every API with similar names is a lawful Monad.

| Operation | Typical callback/input | Result | Identifying sign |
| --- | --- | --- | --- |
| `map` | `A → B` and `F<A>` | `F<B>` | Callback returns a **plain value** |
| `map` with context-producing callback | `A → F<B>` and `F<A>` | `F<F<B>>` | **Two layers** appear |
| `flatten` | `F<F<A>>` | `F<A>` | Already have **two layers of the same context** |
| `flatMap` | `A → F<B>` and `F<A>` | `F<B>` | Callback **creates a context itself**; want to chain steps |

Illustrative diagram in terms of type shapes:

```mermaid
flowchart TD
    A["F&lt;A&gt;"] -->|"map: A → B"| B["F&lt;B&gt;"]
    A -->|"map: A → F&lt;B&gt;"| C["F&lt;F&lt;B&gt;&gt;"]
    C -->|"flatten"| B
    A -->|"flatMap: A → F&lt;B&gt;"| B
```

**Note on TypeScript:** this is a general notation. TypeScript cannot directly express an arbitrary higher-kinded type parameter `F<_>` as simply as Haskell. In practice, we define specialized functions such as `mapOption`, `flatMapResult`, or `Array.prototype.flatMap`; some FP libraries provide mechanisms to simulate Higher-Kinded Types.

## 3. `Option`: `map` Preserves State, `flatMap` Chains Potentially Absent Steps

`Option<A>` is a type explicitly indicating that a value `A` **may exist** (`some`) or **be absent** (`none`). We use the same definition for the following examples:

```ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> =>
  ({ tag: "some", value });

const none: Option<never> = { tag: "none" };

function mapOption<A, B>(
  input: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return input.tag === "some"
    ? some(f(input.value))
    : none;
}

function flattenOption<A>(
  nested: Option<Option<A>>,
): Option<A> {
  return nested.tag === "some" ? nested.value : none;
}

function flatMapOption<A, B>(
  input: Option<A>,
  f: (value: A) => Option<B>,
): Option<B> {
  return flattenOption(mapOption(input, f));
}
```

These operations apply three rules:

- `mapOption(some(x), f) = some(f(x))`; `mapOption(none, f) = none`.
- `flattenOption(some(some(x))) = some(x)`; `flattenOption(some(none)) = none`; `flattenOption(none) = none`.
- `flatMapOption(some(x), f) = f(x)`; `flatMapOption(none, f) = none`.

### 3.1. Ordinary Transformation: Use `map`

```ts
const maybePrice: Option<number> = some(100_000);

const formatted = mapOption(
  maybePrice,
  (vnd) => vnd.toLocaleString("vi-VN") + " đ",
);

// Option<string> = some("100.000 đ")

const missingPrice: Option<number> = none;
mapOption(missingPrice, (vnd) => vnd * 2); // none
```

The callback `number → string` **does not itself return an Option**. `map` expresses formatting an already-present value without altering the presence/absence context itself.

### 3.2. Function That May Not Return a Number: Use `flatMap`

```ts
function parsePositiveInt(raw: string): Option<number> {
  if (!/^[0-9]+$/.test(raw)) return none;
  const value = Number(raw);
  return Number.isSafeInteger(value) && value > 0
    ? some(value)
    : none;
}

const raw: Option<string> = some("42");

const nested: Option<Option<number>> =
  mapOption(raw, parsePositiveInt);
// some(some(42))

const parsed: Option<number> =
  flatMapOption(raw, parsePositiveInt);
// some(42)

const alsoParsed: Option<number> =
  flattenOption(mapOption(raw, parsePositiveInt));
// some(42)
```

The three results are related by:

```text
mapOption(some("42"), parsePositiveInt)
= some(some(42))

flattenOption(some(some(42)))
= some(42)

flatMapOption(some("42"), parsePositiveInt)
= some(42)
```

If the input is `some("-1")`, `parsePositiveInt` returns `none`. Then:

```ts
mapOption(some("-1"), parsePositiveInt);
// some(none)

flatMapOption(some("-1"), parsePositiveInt);
// none

flatMapOption(none as Option<string>, parsePositiveInt);
// none: the callback is not called.
```

**Semantic difference:** `some(none)` can mean "the outer object existed, but the inner validation failed," whereas `none` means "no result at the current level." `flatten` intentionally collapses these two cases into a single `none`.

### 3.3. Why Does `flatMap` Help Chain Multiple Steps?

```ts
const ensureEven = (n: number): Option<number> =>
  n % 2 === 0 ? some(n) : none;

const halfIfEven = (raw: string): Option<number> =>
  flatMapOption(
    parsePositiveInt(raw),
    (value) => flatMapOption(ensureEven(value), (n) => some(n / 2)),
  );

halfIfEven("42"); // some(21)
halfIfEven("43"); // none
halfIfEven("abc"); // none
```

The data-dependency order is clear: we must **parse the string into a number** before **checking evenness**, and only then **divide by two**. Steps returning `Option` are chained with `flatMap`. The final step that only computes `n / 2` and cannot fail can use `map` more concisely:

```ts
const halfIfEvenSimpler = (raw: string): Option<number> =>
  flatMapOption(
    parsePositiveInt(raw),
    (n) => mapOption(ensureEven(n), (even) => even / 2),
  );
```

This is the practical rule: **use `map` for a pure step returning `B`; use `flatMap` for a contextual step returning `F<B>`**.

## 4. `Result`: Preserving Errors on `map`, Chaining Fallible Computations on `flatMap`

When we need to know **why** something failed, we use `Result<A, E>`. In this example, `E` is the error type and is held fixed across a computation chain.

```ts
type Result<A, E> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

const ok = <A, E = string>(value: A): Result<A, E> =>
  ({ tag: "ok", value });

const err = <E, A = never>(error: E): Result<A, E> =>
  ({ tag: "err", error });

function mapResult<A, B, E>(
  input: Result<A, E>,
  f: (value: A) => B,
): Result<B, E> {
  return input.tag === "ok"
    ? ok<B, E>(f(input.value))
    : input;
}

function flattenResult<A, E>(
  nested: Result<Result<A, E>, E>,
): Result<A, E> {
  return nested.tag === "ok"
    ? nested.value
    : nested;
}

function flatMapResult<A, B, E>(
  input: Result<A, E>,
  f: (value: A) => Result<B, E>,
): Result<B, E> {
  return flattenResult(mapResult(input, f));
}
```

Compared to `Option`, `Result` has a branch carrying **error information**. Flattening neither deletes nor turns errors into dummy values; it preserves the error of the encountered branch.

### 4.1. Example: From Configuration String to Server Port

```ts
const parsePort = (text: string): Result<number, string> => {
  if (!/^[0-9]+$/.test(text)) return err("Cổng phải là chuỗi chữ số");
  const value = Number(text);
  if (!Number.isSafeInteger(value)) return err("Số vượt phạm vi an toàn");
  return ok(value);
};

const requireValidPort = (value: number): Result<number, string> =>
  value >= 1 && value <= 65535
    ? ok(value)
    : err("Cổng phải nằm trong khoảng 1..65535");

const toAddress = (port: number): string =>
  "127.0.0.1:" + port;

function readAddress(text: string): Result<string, string> {
  return mapResult(
    flatMapResult(parsePort(text), requireValidPort),
    toAddress,
  );
}

readAddress("8080");  // ok("127.0.0.1:8080")
readAddress("80000"); // err("Cổng phải nằm trong khoảng 1..65535")
readAddress("abc");   // err("Cổng phải là chuỗi chữ số")
```

Here:

- `parsePort` returns `Result<number, string>`.
- `requireValidPort` takes `number` and again returns `Result<number, string>`: needs `flatMapResult`.
- `toAddress` takes `number` and returns a plain `string`: only needs `mapResult`.

If we wrote `mapResult(parsePort(text), requireValidPort)`, we would get `Result<Result<number, string>, string>`, adding a layer `readAddress` does not want to handle.

### 4.2. Two Layers of `Result` Containing Errors in Two Positions

```text
ok(ok(8080))                → flatten → ok(8080)
ok(err("Cổng sai"))         → flatten → err("Cổng sai")
err("Lỗi đọc cấu hình")     → flatten → err("Lỗi đọc cấu hình")
```

With the type `Result<Result<A, E>, E>`, both the outer error and inner error belong to **the same type `E`**. If the outer layer uses `NetworkError` and the inner layer uses `ValidationError`, then the type is `Result<Result<A, ValidationError>, NetworkError>`; one cannot assume a `flattenResult` like the one above will type-check or fit business logic. We need to **convert both error types** into a common type (or use an API supporting error unions and corresponding rules) before merging.

### 4.3. `Result` Does Not Automatically Catch Every Exception

`mapResult` and `flatMapResult` here only operate on **`ok`/`err` values**. If a callback throws an exception, the exception still escapes the function. Converting exceptions into `err` requires catching at an appropriate boundary:

```ts
function decodeJson(raw: string): Result<unknown, string> {
  try {
    return ok(JSON.parse(raw));
  } catch {
    return err("JSON không hợp lệ");
  }
}
```

Errors represented as data and runtime exceptions are two separate mechanisms. Distinguishing them avoids assuming that using a Monad automatically makes all side effects disappear.

## 5. `Array`: `map` Keeps Each Position, `flatMap` Produces Many or Zero Elements

`Array` also has `map` and `flatMap`, but its context is **multiple ordered elements**. A callback `A → B[]` can produce multiple results from one input.

```ts
const phrases = ["xin chào", "học hàm"];

const nestedWords = phrases.map((s) => s.split(" "));
// [["xin", "chào"], ["học", "hàm"]]

const words = phrases.flatMap((s) => s.split(" "));
// ["xin", "chào", "học", "hàm"]

const alsoWords = phrases.map((s) => s.split(" ")).flat(1);
// ["xin", "chào", "học", "hàm"]
```

Conceptual signatures:

```text
map      : (A → B)   → List<A>       → List<B>
flatten  :              List<List<A>> → List<A>
flatMap  : (A → List<B>) → List<A>   → List<B>
```

JavaScript's `Array.prototype.flatMap` is conceptually equivalent to `map` followed by `flat(1)` under pure usage and ordinary arrays. **Flattening one layer** means arrays nested at the first level are concatenated into the result array, not flattening every depth.

### 5.1. Counting Layers: `flat(1)` Differs from `flat(Infinity)`

```ts
const deep = [[[1]], [[2, 3]]];

deep.flat(1);        // [[1], [2, 3]]
deep.flat(2);        // [1, 2, 3]
deep.flat(Infinity); // [1, 2, 3]
```

In Monad design, `flatten : F<F<A>> → F<A>` strips **one** layer of `F`. Therefore, `flat(Infinity)` is not the general definition of `flatten`: it can strip multiple layers and lose structural distinctions the problem still needs to preserve.

### 5.2. `Array.flatMap` Is Not Identical to `Option` `flatMap`

```ts
const values = [1, 2, 3];

const pairs = values.flatMap((n) => [n, n * 10]);
// [1, 10, 2, 20, 3, 30]

const evens = values.flatMap((n) =>
  n % 2 === 0 ? [n] : [],
);
// [2]
```

With lists, `flatMap` can:

- Return `[]` to drop an element.
- Return `[x]` to keep one element.
- Return `[x, y, ...]` to generate multiple elements.

This is **list semantics**, unlike `Option`, which only has zero or one value. They share the name `flatMap`, yet each type `F` determines the meaning of context chaining.

### 5.3. Note on JavaScript's Practical API

`Array.flatMap` has specific runtime behavior: the callback is invoked on indices that have elements in the source array, and when the callback result is an **array**, the API flattens by one level; non-array return values from the callback are kept as a single element. For example:

```ts
[1, 2].flatMap((n) => n * 2); // [2, 4]
```

The snippet above is valid in JavaScript, even though the function type `A → List<B>` in the pure Monad model normally describes a callback returning a **list**. Sparse arrays, getters, Proxies, and callbacks with side effects can make applying formal laws require care; do not mechanically equate runtime semantics with the pure list model.

## 6. `Promise`: `map` and `flatMap` Are Not Separated into Two Distinct Methods

JavaScript's `Promise` represents an asynchronous result that can fulfill or reject. The key API is `then`:

```ts
const numberTask: Promise<number> = Promise.resolve(21);

const mapped: Promise<string> =
  numberTask.then((n) => String(n * 2));
// Fulfills with "42".
```

The callback `number → string` is used like a **value transformation**. But if the callback returns another Promise, `then` **automatically assimilates/unwraps** that Promise or thenable:

```ts
const chained: Promise<number> =
  numberTask.then((n) => Promise.resolve(n * 2));
// Fulfills with 42, not keeping Promise<Promise<number>>.
```

This behavior is close to `flatMap`: the callback returns a new asynchronous task and its result is chained into the outer Promise.

### 6.1. Why Is There No Ordinary `flatten(Promise<Promise<A>>)`?

Suppose a Promise is resolved with another Promise. Under JavaScript semantics, the outer Promise **adopts the outcome state** of the inner Promise. Therefore, in ordinary runtime execution, you cannot stably hold a value that is "a Promise fulfilled with a Promise as a normal value" the way `some(some(x))` or `[[x]]` can hold two layers.

```ts
const inner = Promise.resolve(10);
const outer = Promise.resolve(inner);

// Result is Promise<number> per Promise assimilation semantics.
outer.then((n) => n + 5); // Promise fulfills with 15.
```

TypeScript also uses the `Awaited<T>` type mechanism to model Promise/thenable resolution. The Monad concept of `flatten` remains useful for understanding **task-chaining semantics**, yet a separate `flattenPromise` operation like `flattenOption` is usually unnecessary in JavaScript APIs.

### 6.2. `Promise` Is Not Inherently Lazy

```ts
function fetchName(id: string): Promise<string> {
  return fetch("/api/users/" + encodeURIComponent(id))
    .then((response) => {
      if (!response.ok) throw new Error("HTTP " + response.status);
      return response.json() as Promise<{ name: string }>;
    })
    .then((data) => data.name);
}

// const pending = fetchName("u-1");
// The call above starts the work upon function invocation, even without await.
```

Using `then` to chain tasks does not guarantee deferring when work **begins**. If you need to define a task that can be started on demand, you can represent it as a function `() => Promise<A>` and design `map`/`flatMap` operations for that `Task` type.

```ts
type Task<A> = () => Promise<A>;

function mapTask<A, B>(
  task: Task<A>,
  f: (value: A) => B,
): Task<B> {
  return () => task().then(f);
}

function flatMapTask<A, B>(
  task: Task<A>,
  f: (value: A) => Task<B>,
): Task<B> {
  return () => task().then((a) => f(a)());
}
```

With `mapTask`, the transformation function returns `B`. With `flatMapTask`, it returns a **task producing `B`**, and the second task only starts after the first task provides `A`. Each call to a Task can launch new work; caching, retries, cancellation, or guaranteeing single execution are additional policies.

**Note:** `then` both assimilates Promises and turns callback exceptions into rejected Promises. Hence `then` should not be treated as a pure `map` that never flattens in all cases.

## 7. Two Different Contexts Cannot Be Arbitrarily Flattened

Looking at `Option<Result<A, E>>` or `Result<Option<A>, E>`, we also see two layers. However, these are **two different structural types**.

```text
Option<Result<A, E>>   -- Option outside, Result inside
Result<Option<A>, E>   -- Result outside, Option inside
```

There is no `flatten : F<F<A>> → F<A>` operation that automatically resolves this, because the two layers do not share the same `F`.

Example:

```ts
const optionalResult: Option<Result<number, string>> =
  some(ok(42));

const resultOptional: Result<Option<number>, string> =
  ok(some(42));

// flattenOption(optionalResult) -- Type error:
// the inner element of Option is Result, not Option.

// flattenResult(resultOptional) -- Type error:
// the inner element of Result is Option, not Result.
```

To "strip one layer," you must first decide the **business rule**: should `none` become an error, or should `err` become missing data? There is no uniform answer across all applications.

For instance, we can convert `Option<Result<A, E>>` into `Result<A, E>` by explicitly defining missing data as an error:

```ts
function requirePresent<A, E>(
  input: Option<Result<A, E>>,
  onMissing: () => E,
): Result<A, E> {
  if (input.tag === "none") return err(onMissing());
  return input.value;
}

requirePresent(
  optionalResult,
  () => "Không có dữ liệu",
); // ok(42)

requirePresent(
  none as Option<Result<number, string>>,
  () => "Không có dữ liệu",
); // err("Không có dữ liệu")
```

The `requirePresent` function is an **intentional context-conversion rule**, not a generic `flatten`. Operations like `traverse` and `sequence` in FP libraries allow **swapping the order of two context layers** under certain conditions, yet they also require clear definitions of effects and execution order.

### 7.1. When Should Two Layers Be Preserved?

```text
none                  -- No lookup result received yet
some(err("Không hợp lệ")) -- Looked up, but validation failed
some(ok(42))           -- Looked up and obtained a valid result
```

If these three states carry distinct meanings, `Option<Result<A,E>>` is a reasonable representation. Using a conversion that forces all failures into `none` loses error details. FP thinking does not demand eliminating every nested structure; the goal is to **model meaning accurately and clearly**.

## 8. Relationship Between Functor, Applicative, Monad, and Composition Laws

`map` is the central operation of **Functor**. Monad adds a way to **chain context-producing computations** with `flatMap`, along with an operation lifting values into context commonly called `pure`/`of`/`return`.

```text
Functor:
  map     : (A → B) → F<A> → F<B>

Applicative:
  pure    : A → F<A>
  ap      : F<(A → B)> → F<A> → F<B>

Monad:
  pure    : A → F<A>
  flatMap : (A → F<B>) → F<A> → F<B>
```

The operations must be **compatible** with each other under the type's semantics. A Monad is not just "having `flatMap`"; a valid implementation must also satisfy the laws.

### 8.1. The Three Monad Laws

Let `m : F<A>`, `f : A → F<B>`, and `g : B → F<C>`. The three laws are:

**Left identity:**

```text
flatMap(pure(a), f) ≈ f(a)
```

Lifting a pure value into context and chaining with `f` must be equivalent to calling `f` directly.

**Right identity:**

```text
flatMap(m, pure) ≈ m
```

Chaining a step that merely "re-wraps" must not alter the meaning of the computation.

**Associativity:**

```text
flatMap(flatMap(m, f), g)
≈ flatMap(m, x => flatMap(f(x), g))
```

Changing how two chained steps are **grouped** does not change meaning, though you **may not arbitrarily swap the order** of `f` and `g`.

With `Option`:

```ts
const pureOption = some;

const f = (x: number): Option<number> =>
  x > 0 ? some(x + 1) : none;

const g = (x: number): Option<string> =>
  x % 2 === 0 ? some("Số chẵn: " + x) : none;

const start: Option<number> = some(3);

const left = flatMapOption(
  flatMapOption(start, f),
  g,
);

const right = flatMapOption(
  start,
  (x) => flatMapOption(f(x), g),
);

// Both sides are equivalent: some("Số chẵn: 4").
```

The `none` cases are also consistent: when a value is missing, the computation chain does not call subsequent dependent steps.

### 8.2. From `flatMap` to `map` and `flatten`

If `flatMap` and `pure` are lawful, we can express:

```text
map(f, m)     = flatMap(m, x => pure(f(x)))
flatten(mm)   = flatMap(mm, id)
flatMap(m, f) = flatten(map(f, m))
```

These are type-level relationships enabling reasoning across the three operations. In practice, many libraries choose `flatMap` as the primitive operation and build `map` and `flatten` on top of it, or vice versa. The essential point is that **those definitions must be consistent with the laws**, not merely share similar signatures.

Functor/Monad laws do not automatically guarantee purity of JavaScript callbacks or dictate exception/I/O handling. When introducing side effects into a program, the notion of observable equivalence must account for those side effects as well.

## 9. How to Choose an Operation by Problem

| Need | Function type | Suitable operation | Illustrative result |
| --- | --- | --- | --- |
| Convert currency unit inside `Option<number>` | `number → string` | `mapOption` | `Option<string>` |
| Parse a potentially invalid string from `Option<string>` | `string → Option<number>` | `flatMapOption` | `Option<number>` |
| Already have `Option<Option<A>>` and want to merge absence levels | No new callback | `flattenOption` | `Option<A>` |
| Validate a number inside `Result<number,E>` | `number → Result<number,E>` | `flatMapResult` | `Result<number,E>` |
| Format an already valid result | `A → string` | `mapResult` | `Result<string,E>` |
| Turn each sentence into a word list | `string → string[]` | `Array.flatMap` | `string[]` |
| Concatenate existing arrays | `A[][]` | `Array.flat(1)` | `A[]` |
| Chain asynchronous operations depending on earlier result | `A → Promise<B>` | `Promise.then` | `Promise<B>` |
| Need to combine Option and Result | Two different context types | Convert/traverse/sequence per explicit contract | Depends on business rules |

### 9.1. Example: Decide by Signature, Not by Function Name

Suppose you write an ordering workflow:

```ts
type Order = Readonly<{
  items: readonly number[];
  coupon?: string;
}>;

const subtotal = (order: Order): number =>
  order.items.reduce((sum, price) => sum + price, 0);

const eligibleDiscount = (sum: number): Option<number> =>
  sum >= 100_000 ? some(10_000) : none;

const input: Option<Order> = some({
  items: [70_000, 50_000],
  coupon: "WELCOME",
});

// subtotal: Order → number → map.
const maybeSubtotal: Option<number> =
  mapOption(input, subtotal);

// eligibleDiscount: number → Option<number> → flatMap.
const maybeDiscount: Option<number> =
  flatMapOption(maybeSubtotal, eligibleDiscount);

// If using map only:
const nestedDiscount: Option<Option<number>> =
  mapOption(maybeSubtotal, eligibleDiscount);

// maybeSubtotal = some(120000)
// maybeDiscount = some(10000)
// nestedDiscount = some(some(10000))
```

To understand the last three lines, you only need to inspect the signatures `subtotal : Order → number` and `eligibleDiscount : number → Option<number>`. **The number of context layers in the return type** usually tells you immediately whether to pick `map` or `flatMap`.

**Trade-off:** if the condition "subtotal insufficient for discount" must be an **error with an explanation**, returning `Result<number, DiscountError>` expresses the business rule more clearly than `Option<number>`. Decide on the context type first, then select the matching chaining operation.

## 10. Purity, Immutability, Eager/Lazy Evaluation, and Computational Cost

The three operations are tools for **transformation and composition**, and do not dictate all execution characteristics on their own. The following points directly impact correctness and performance.

### 10.1. A Callback with Side Effects Is Still a Side Effect

```ts
const visited: number[] = [];

[1, 2].flatMap((n) => {
  visited.push(n);       // Side effect.
  return [n, n * 10];
});

// visited = [1, 2]
```

Impure callbacks can make results depend on timing, state, or call order. Changing from two passes `map(...).flat(1)` to `flatMap(...)` with complex data/effects must be weighed against real semantics. In FP design, place side effects at the orchestration boundary and keep business steps pure whenever possible.

### 10.2. Immutability Is a Separate Contract

`Readonly` in TypeScript prevents invalid assignments at compile time, but does not freeze objects at runtime. A `map` function can receive a reference to an object and mutate that very object; then value laws and composition become harder to reason about. Using immutable data and returning new objects generally helps verify correctness.

### 10.3. Eager vs. Lazy Differs by Data Type

- Standard `Array.map` and `Array.flatMap` are **eager**: they traverse and build the result array immediately.
- `Option`/`Result` in the examples run the callback **immediately when encountering a value branch**.
- `Promise.then` runs callbacks asynchronously when the Promise settles; however, the original Promise task may already have **started** before `then` was called.
- `Task<A> = () => Promise<A>` only starts the task when the consumer **invokes the Task function**.
- Iterators/generators or lazy structures can yield elements on demand, though they can hold traversal state and resources.

A Monad-style API is not inherently lazy, pure, or parallel.

### 10.4. `map` and `flatMap` Do Not Automatically Make Code Faster

If the callback itself is expensive, fusing operations can still take comparable time. On large arrays, multiple consecutive `map` calls can allocate intermediate arrays; `flatMap` can avoid some steps, yet also creates/merges subarrays, and the output element count can exceed the input count.

For `Array.flat(1)`, merging data requires allocating the result array. For `Option`, wrapping/unwrapping also carries a small cost; in ordinary programs, prioritize **semantic accuracy and readability** before optimizing, and measure only when specific performance requirements arise.

## 11. Common Misconceptions

1. **"`map` always flattens."** False. In the Functor model, `map` preserves the outer layer; if the callback returns `F<B>`, the result is typically `F<F<B>>`.
2. **"`flatMap` and `flatten` have identical parameters."** False. `flatMap` takes a **context-producing function**; `flatten` takes **two already-nested context layers**.
3. **"`flatten` strips all nesting levels."** False. `flatten : F<F<A>> → F<A>` strips only one layer, unlike `Array.flat(Infinity)`.
4. **"Every nested context should be flattened."** False. `Option<Result<A,E>>` may encode business distinctions that forcing a merge would erase; two layers with different `F` also require custom rules.
5. **"`Array.flatMap` is identical to `Option` `flatMap`."** False. Array can produce zero, one, or many elements; Option has only zero or one.
6. **"`Promise.then` is just a pure `map`."** Inaccurate. `then` assimilates Promises/thenables, turns exceptions into rejected Promises, and has its own scheduling rules.
7. **"Using `flatMap` means no more errors."** False. With `Result` we can represent errors as data; callbacks can still throw exceptions or perform I/O if uncontrolled.
8. **"Having a function named `flatMap` makes a lawful Monad."** False. You need `pure`/`of` and the three laws—left identity, right identity, associativity—with an appropriate notion of equivalence.
9. **"`flatMap` executes lazily."** Not true across all APIs. `Array.flatMap` is eager; Task/generators can be lazy depending on design.
10. **"Any `Result` `flatten` can merge arbitrary error types."** Not true. When layers use different error types, errors must be mapped into a unified type contract.

## 12. Self-Check Exercises

**Exercise 1 — Counting context layers.** Given `value: Option<number>` and `parse: number → Option<string>`, determine the result types of `mapOption(value, parse)`, `flatMapOption(value, parse)`, and `flattenOption(mapOption(value, parse))`.

**Exercise 2 — Distinguishing states.** Write possible meanings for the three values `none`, `some(none)`, and `some(some("An"))` in the type `Option<Option<string>>`. If flattened, what information is lost?

**Exercise 3 — `Result`.** Given `parsePort : string → Result<number,string>` and `requireValidPort : number → Result<number,string>`. Write how to chain the two steps with `flatMapResult`, then format with `mapResult`.

**Exercise 4 — `Array`.** Predict the results of:

```ts
["a-b", "c"].map((s) => s.split("-"));
["a-b", "c"].flatMap((s) => s.split("-"));
[[[1]], [[2, 3]]].flat(1);
```

**Exercise 5 — `Promise`.** Why does `Promise.resolve(1).then(x => Promise.resolve(x + 1))` not return a Promise whose normal fulfillment value is a child Promise? When does a `fetch` task start?

**Exercise 6 — Different context types.** Why is `flattenOption(some(ok(3)))` ill-typed? Propose a rule turning `none` into `err("Không có dữ liệu")` while preserving the error inside `some(err(...))`.

**Exercise 7 — Monad laws.** Write the three laws using `flatMap` and `pure`. Test associativity on `Option`, using `f(x) = some(x + 1)` and `g(x) = x % 2 === 0 ? some(x) : none`.

**Exercise 8 — Design decision.** A function already has `Option<Order>` and needs to compute the order total (which cannot fail), then look up a discount amount that may be absent. Which step uses `map`, and which uses `flatMap`? If it needs to explain why no discount applies, which context should be switched to?

### Answer Hints

- **Exercise 1:** `Option<Option<string>>`, `Option<string>`, and `Option<string>`.
- **Exercise 2:** `none` could mean no outer object; `some(none)` means the object exists without the field; `some(some("An"))` has both. Flattening merges both kinds of missing data into `none`.
- **Exercise 3:** `flatMapResult(parsePort(text), requireValidPort)`, then `mapResult(..., toAddress)`.
- **Exercise 4:** `[["a","b"],["c"]]`; `["a","b","c"]`; `[[1],[2,3]]`.
- **Exercise 5:** `then` applies Promise/thenable assimilation rules; calling `fetch` usually initiates the network request immediately when the call executes.
- **Exercise 6:** Because the inner layer is `Result`, not `Option`. Use a helper mapping `none` to `err` and keeping `result` for `some(result)`.
- **Exercise 7:** `flatMap(pure(a), f) ≈ f(a)`; `flatMap(m, pure) ≈ m`; `flatMap(flatMap(m,f),g) ≈ flatMap(m, x => flatMap(f(x),g))`. With `Option`, results stay consistent whether steps return `some` or `none`.
- **Exercise 8:** `subtotal : Order → number` should use `mapOption`; `discount : number → Option<number>` should use `flatMapOption`. If failure reasons are needed, consider `Result` with a specific error type.

## Conclusion

**`map` transforms a value inside a context, `flatten` removes one layer of nested same-type context, and `flatMap` chains a context-returning computation and flattens the result.** Simply inspecting the callback signature—`A → B` vs. `A → F<B>`—and the input data type is enough to select the right operation in most situations. When moving from `Option` to `Result`, lists, or `Promise`, the same type pattern handles missing data, errors, element multiplicity, and asynchrony differently. Understanding the Monad laws, the scope of `flatten`, and side-effect boundaries helps compose transformations in a clear and testable way.
