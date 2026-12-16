# Recognizing the Practical Benefits of Functors Without Overusing Jargon

When processing a list of products, a user that may not exist yet, a calculation that might fail, or a network request that has not completed, we often want to do the exact same thing: **transform a value into another value while preserving how the data is organized**. For example, converting each product into a display name, turning an optional value into an uppercase string, or turning a data-fetch result into UI-ready information.

That is the most useful intuition of a **Functor** in functional programming: *applying an ordinary transformation function inside a context without manually unwrapping and re-wrapping that context at every step*. Terms like *Functor*, *map*, and *composition* have value when they help programmers spot patterns, simplify code, and verify refactoring safety. If terminology is only used to dress up an ordinary array `map` without improving understanding or design, that jargon brings no practical benefit.

This lesson belongs to the **Functor** chapter of the **FUNCTIONAL_PROGRAMMING** module. Its content connects pure functions, immutable data, higher-order functions, composition, and types that express absence, failure, or asynchronous computation. The goal is to **recognize when the Functor concept helps solve a problem**, understand the two core laws, and know when an ordinary function is already clear enough.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain in plain language what `map` means on a **context holding a value**.
2. Identify transformations on `Array`, `Option`, `Result`, and `Promise`, while distinguishing the runtime characteristics of each structure.
3. State the two laws—**identity** and **composition**—and explain how they help when refactoring code.
4. Distinguish `map`, `filter`, `flatMap`, and functions for error handling or supplying fallback values.
5. Place business computation in pure functions, letting each structure manage its own context.
6. Avoid ceremonial overuse: unnecessary wrappers, side-effectful callbacks, gratuitous context nesting, and premature abstraction.
7. Choose concrete APIs, clear function names, and an appropriate level of abstraction for the TypeScript/JavaScript code at hand.

## 2. Practical Problem: One Value Transformation, Many Contexts

Suppose a business rule converts a base price into a price with 10% VAT:

```ts
function addVat(priceVnd: number): number {
  return Math.round(priceVnd * 1.1);
}
```

If we have a single price, calling the function directly is enough:

```ts
const afterVat = addVat(100_000); // 110_000
```

Real-world data, however, comes in many shapes:

| Available data | Problem to solve | What the author wants to preserve |
| --- | --- | --- |
| `number[]` | Apply the rule to each price | The list and element order |
| `Option<number>` | If a price exists, compute; if absent, keep absent | Both `some` / `none` cases |
| `Result<number, Error>` | If successful, compute; if failed, propagate the error | Success or error case |
| `Promise<number>` | Compute once the amount is ready | Asynchronous result and rejection path |

Instead of rewriting the VAT rule for each case, we keep **one pure function** `addVat: number → number`, and apply it via the appropriate transformation operation of each structure.

```ts
const prices = [100_000, 200_000];
const pricesWithVat = prices.map(addVat);
// [110_000, 220_000]
```

Notably, `map` transforms **the inner values**, while responsibility for "how many elements," "is there an error," or "when does the value arrive" stays with the structure holding the data.

## 3. Minimal Model: `map` Transforms Inside a Context

Conceptually, a Functor `F` has the operation:

\[
\operatorname{map}_F : (A \to B) \to (F<A> \to F<B>)
\]

It can be read as:

> If we know how to transform a value of type `A` into type `B`, we have a way to transform a value in context `F<A>` into a value in context `F<B>`.

In TypeScript, the conceptual shape is:

```ts
// Describes type-specific shapes, not a single generic Functor
// interface applicable directly to every type F in TypeScript.

// Array<A>     + (A -> B) => Array<B>
// Option<A>    + (A -> B) => Option<B>
// Result<A, E> + (A -> B) => Result<B, E>
// Promise<A>   + (A -> B) => Promise<B>
```

`F` does not always mean "a box holding one item." A list can hold many items; an Option can hold zero items; a Result carries an error branch; a Promise describes a result arriving later or rejecting. In other Functors, `F<A>` can represent a readable environment, a tree structure, or a computation with a specialized context.

The **common ground** lies in the **mapping rule** and its **laws**. The implementation of `map`, processing cost, and runtime behavior differ across structures.

### What Functor Does Not Do Automatically

`map` does not mean:

- **Filtering elements:** dropping elements is usually the job of `filter`, or a separately defined transformation capable of omitting items.
- **Flattening nested contexts:** if the callback returns a new context, ordinary `map` preserves the nesting; `flatMap`/`chain` performs combining with flattening.
- **Error recovery or fallback defaults:** mapping over Result typically keeps the error branch unchanged; recovery requires a different operation.
- **Lazy execution:** `Array.map` evaluates immediately; `Promise.then` registers a transformation for a future result; the Functor concept does not dictate evaluation strategy.
- **Guaranteeing callback purity:** a library can accept any callback, yet using algebraic laws for safe reasoning usually requires pure callbacks.

## 4. Two Laws That Make `map` Reliable

What makes a Functor an algebraic concept rather than merely a utility function named `map` are **the laws**.

### 4.1. Identity: Not Changing Values Leaves the Structure Unchanged Observationally

The identity function:

\[
id(x) = x
\]

The law:

\[
\operatorname{map}(id, fa) = fa
\]

That means mapping with a function that does not modify values must return a **result equivalent** to the original structure.

```ts
const numbers = [2, 4, 6];
const sameValues = numbers.map((x) => x);

// Both arrays have the same elements in order:
console.log(sameValues); // [2, 4, 6]

// Yet they are two distinct array objects:
console.log(sameValues === numbers); // false
```

The law refers to **equality according to the structure's meaning**, such as identical elements in order for ordinary arrays; it does not necessarily mean **the same object reference** in JavaScript. Other structures need their own appropriate equivalence checks.

### 4.2. Composition: Sequential Mapping Equals Mapping the Composed Function

Given two pure functions `f: A → B` and `g: B → C`:

\[
\operatorname{map}(g, \operatorname{map}(f, fa))
=
\operatorname{map}(g \circ f, fa)
\]

Here `g ∘ f` means running `f` first and then `g`:

```ts
const prices = [100, 200, 300];

const addFee = (price: number): number => price + 20;
const format = (price: number): string => String(price) + " VND";

const stepByStep = prices.map(addFee).map(format);

const composed = prices.map(
  (price) => format(addFee(price)),
);

console.log(stepByStep); // ["120 VND", "220 VND", "320 VND"]
console.log(composed);   // ["120 VND", "220 VND", "320 VND"]
```

This law allows us to **merge two pure transformation steps into one** or split one step into clearly named stages, depending on readability and desired performance.

With `Array.map`, writing a single pass can avoid allocating an intermediate array. Still, do not fuse every `map` mechanically; multiple short steps can be easier to understand and the actual allocation cost may be negligible.

### When Should We Not Assume Both Forms Are Equivalent?

If callbacks have **side effects**, the number or order of callback invocations can change:

```ts
const trace: string[] = [];

const f = (x: number): number => {
  trace.push("f(" + x + ")");
  return x + 1;
};

const g = (x: number): number => {
  trace.push("g(" + x + ")");
  return x * 2;
};

const input = [1, 2];

// input.map(f).map(g) produces trace:
// f(1), f(2), g(2), g(3)

// input.map((x) => g(f(x))) produces trace:
// f(1), g(2), f(2), g(3)
```

Both forms may produce the same result array yet **differ in logs**. If logs or effects are part of the behavior that must be preserved, fusing is no longer an equivalence-preserving substitution for the whole program.

**Lesson:** The Functor laws apply most reliably to **pure transformations** under a well-defined notion of value equivalence. An API named `map` does not ensure every callback obeys the laws when side effects are observed.

## 5. Array: The Most Recognizable Case

Lists have `map` built directly into JavaScript:

```ts
type Order = Readonly<{
  id: string;
  subtotalVnd: number;
}>;

const orders: readonly Order[] = [
  { id: "A01", subtotalVnd: 100_000 },
  { id: "A02", subtotalVnd: 200_000 },
];

const summaries = orders.map((order) => ({
  label: "Order " + order.id,
  amountVnd: addVat(order.subtotalVnd),
}));

// [
//   { label: "Order A01", amountVnd: 110000 },
//   { label: "Order A02", amountVnd: 220000 }
// ]
```

Here, `map` focuses on one thing: **each order becomes a summary**. Readers do not need to track indices, accumulator variables, `push` calls, or how the new array is constructed.

For a **normal array with no holes**, `map` creates a new array of the same length and corresponding positions. For a *sparse array* with holes, the callback skips empty slots and the hole structure is preserved; this rule matters when checking the laws under JavaScript array semantics. `map` does not make data deeply immutable: if the callback mutates input objects, allocating a new array does not remove that side effect.

### Do Not Use `map` Solely to Perform Effects

```ts
const invoices = ["A01", "A02"];

// Confusing: creates an array of undefined values only to discard it.
invoices.map((id) => {
  console.log("Printing invoice", id);
});

// Clear intent to perform an action for each element:
invoices.forEach((id) => {
  console.log("Printing invoice", id);
});
```

`map` fits when **new values** are the goal. For I/O, `forEach` or a loop with explicit error handling and ordering can be more direct. If you want a sum, `reduce`/`fold` fits. If you only want elements matching a predicate, `filter` fits.

### Beware of Callbacks Accepting Extra Parameters

`Array.map` passes three arguments to its callback: `(value, index, array)`. Passing a multi-parameter function directly can change its meaning:

```ts
const values = ["10", "11", "12"];

console.log(values.map(parseInt));
// [10, NaN, 1]
// parseInt receives index as radix: parseInt("11", 1) => NaN,
// parseInt("12", 2) => 1.

console.log(values.map((text) => Number.parseInt(text, 10)));
// [10, 11, 12]
```

Functor laws are normally stated for **single-argument functions** `A → B`. When using real JavaScript APIs, explicitly wrap functions in single-argument callbacks if the target function has optional extra parameters that affect behavior.

## 6. Option: Transforming a Possibly Absent Value

In applications, not every value exists. A user may not have a nickname yet, a profile may lack an address, or a query may find no matching record.

Checking `null` before every transformation easily leads to repetitive code:

```ts
function normalizeName(name: string | null): string | null {
  if (name === null) return null;

  const trimmed = name.trim();
  return trimmed.toUpperCase();
}
```

**Option** explicitly models two cases: `some(value)` and `none`. We can implement it simply in TypeScript:

```ts
type Option<T> =
  | Readonly<{ kind: "none" }>
  | Readonly<{ kind: "some"; value: T }>;

function some<T>(value: T): Option<T> {
  return { kind: "some", value };
}

function none<T = never>(): Option<T> {
  return { kind: "none" };
}

function mapOption<A, B>(
  option: Option<A>,
  fn: (value: A) => B,
): Option<B> {
  if (option.kind === "none") return none();
  return some(fn(option.value));
}
```

Usage:

```ts
const nickname: Option<string> = some("  an  ");
const missing: Option<string> = none();

const normalize = (value: string): string =>
  value.trim().toUpperCase();

console.log(mapOption(nickname, normalize));
// { kind: "some", value: "AN" }

console.log(mapOption(missing, normalize));
// { kind: "none" }
```

**Practical benefit:** The `normalize` rule does not need to know how absence is represented. `mapOption` performs the `some`/`none` check once at the structure boundary. Consequently, computation rules become easy to reuse and test independently.

### Mapping Does Not Choose a Fallback Value Automatically

`mapOption` keeps `none` as `none`. If the UI needs a final string, choose the fallback value at the **consumption step**:

```ts
function getOrElse<T>(option: Option<T>, fallback: T): T {
  return option.kind === "some" ? option.value : fallback;
}

const label = getOrElse(mapOption(missing, normalize), "NO NAME PROVIDED");
// "NO NAME PROVIDED"
```

Valid values such as `0`, `false`, or `""` can still be wrapped in `some`; do not confuse them with `none`. If inputs already use `null`/`undefined`, convert them to Option at the boundary and then work with the explicit structure:

```ts
function fromNullable<T>(
  value: T | null | undefined,
): Option<T> {
  return value == null ? none() : some(value);
}

const count = fromNullable(0);
console.log(mapOption(count, (n) => n + 1));
// { kind: "some", value: 1 }
```

### What Do the Option Laws Mean?

- `mapOption(option, x => x)` preserves `some`/`none` and the inner value.
- `mapOption(mapOption(option, f), g)` is equivalent to `mapOption(option, x => g(f(x)))` for pure computations.

Thus, steps can be written clearly and their composition adjusted without rewriting "if missing, skip" logic everywhere.

## 7. Result: Transforming the Success Branch, Preserving the Error Branch

**Result** models a computation that can succeed or fail. A simple structure:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function mapResult<A, B, E>(
  result: Result<A, E>,
  fn: (value: A) => B,
): Result<B, E> {
  if (result.ok === false) {
    return { ok: false, error: result.error };
  }

  return { ok: true, value: fn(result.value) };
}
```

When valid data is present, `mapResult` transforms the value; when an error is already present, it **does not call the callback** and preserves the error information.

```ts
function parseQuantity(raw: string): Result<number, string> {
  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value < 0) {
    return { ok: false, error: "Invalid quantity" };
  }

  return { ok: true, value };
}

const valid = mapResult(parseQuantity("3"), (q) => q * 25_000);
const invalid = mapResult(parseQuantity("-2"), (q) => q * 25_000);

console.log(valid);
// { ok: true, value: 75000 }

console.log(invalid);
// { ok: false, error: "Invalid quantity" }
```

There are two clear benefits:

1. **Separating calculation from error management:** The function `q => q * 25_000` only knows how to compute an amount; `mapResult` decides whether it should run.
2. **Preserving error details:** There is no need to turn a failed result into an arbitrary default number, avoiding masking invalid data.

If you need to change the **error branch**, that is a separate operation, typically called `mapError`. If you need to **handle the error and try an alternative**, use a recovery function or pattern-match both branches. `mapResult` does not catch errors thrown by the callback itself; if a callback throws an exception, exceptions must be modeled or handled under a separate contract.

### Example: Formatting a Display Name for Valid Data

```ts
type User = Readonly<{ firstName: string; lastName: string }>;

function displayName(user: User): string {
  return (user.firstName + " " + user.lastName).trim();
}

const lookup: Result<User, string> = {
  ok: true,
  value: { firstName: "Ngọc", lastName: "Anh" },
};

const rendered = mapResult(lookup, displayName);
// { ok: true, value: "Ngọc Anh" }
```

`displayName` is responsible solely for turning `User` into `string`. It works for a single user, an `Array<User>`, `Option<User>`, or `Result<User,E>` without modifying business logic.

## 8. Promise: Transforming a Future Result

With Promises, transforming one value into another is normally expressed using `then`:

```ts
async function fetchDisplayName(): Promise<string> {
  // Simulates an asynchronous value.
  return "  BÌNH  ";
}

const normalizedName: Promise<string> =
  fetchDisplayName().then((name) => name.trim().toLowerCase());

// When the promise fulfills, the value is "bình".
```

Within the scope of **synchronous, pure** callbacks, `then(f)` can be viewed as applying `f` to the **fulfilled** branch of the Promise; the rejected branch is propagated if no error handler is attached.

We can write a function named `mapPromise` to highlight the operation:

```ts
function mapPromise<A, B>(
  pending: Promise<A>,
  fn: (value: A) => B,
): Promise<B> {
  return pending.then(fn);
}

const amount: Promise<number> = Promise.resolve(100_000);
const withVat = mapPromise(amount, addVat);
// Resulting Promise fulfills with 110_000.
```

**Do not infer that a Promise waits until `then` is called to start work.** Many asynchronous operations start **the moment the Promise-creating function is called**. `then` only registers a reaction for the fulfilled state; it does not itself ensure lazy evaluation.

An important technical point: `Promise.prototype.then` **assimilates Promises/thenables** when the callback returns a Promise-like value. Hence `then` can express both mapping synchronous results and chaining asynchronous computations. When analyzing Functor laws, restrict `fn` to appropriate value transformations and examine observational equivalence by result, because execution timing, side effects, and error handling cannot be ignored.

### What Does Mapping an Array with an Async Function Produce?

```ts
async function loadScore(id: number): Promise<number> {
  return id * 10;
}

const promises = [1, 2, 3].map(loadScore);
// Promise<number>[], not number[].

const scores = await Promise.all(promises);
// number[] = [10, 20, 30]
```

`Array.map` **does not await** Promises returned by its callback. `Promise.all` is a separate asynchronous coordination operation with its own failure rules and work-starting semantics. This is a classic example of why understanding **input/output structure** matters more than looking at the function name `map`.

## 9. `map` and `flatMap`: Transforming Values or Chaining Contexts?

A simple callback `f: A → B` fits `map`. However, if the callback **already returns a context**, we end up with **nested contexts**.

With arrays:

```ts
const tokens = ["a b", "c d"];

const nested = tokens.map((text) => text.split(" "));
// [["a", "b"], ["c", "d"]]

const flattened = tokens.flatMap((text) => text.split(" "));
// ["a", "b", "c", "d"]
```

With Option, we face the exact same situation:

```ts
function findCode(text: string): Option<number> {
  const code = Number(text);
  return Number.isSafeInteger(code) && code > 0
    ? some(code)
    : none();
}

const rawCode: Option<string> = some("42");

const nested = mapOption(rawCode, findCode);
// Option<Option<number>>: some(some(42))
```

If the business meaning is **having a valid code or no code**, we normally want `Option<number>`. Let us define `flatMapOption`:

```ts
function flatMapOption<A, B>(
  option: Option<A>,
  fn: (value: A) => Option<B>,
): Option<B> {
  return option.kind === "some"
    ? fn(option.value)
    : none();
}

const parsedCode = flatMapOption(rawCode, findCode);
// { kind: "some", value: 42 }
```

This is a bridge to **Monads**: a structure with `flatMap`/`bind` and a way to place values into a context obeying corresponding laws. For concrete problems, though, understanding **"a function returning a value" versus "a function returning a contextual result"** matters much more than memorizing a large vocabulary of terms.

| Callback | Operation | Illustrative result |
| --- | --- | --- |
| `A → B` | `map` on `Option<A>` | `Option<B>` |
| `A → Option<B>` | `map` on `Option<A>` | `Option<Option<B>>` |
| `A → Option<B>` | `flatMapOption` | `Option<B>` |
| `A → B[]` | `map` on `A[]` | `B[][]` |
| `A → B[]` | `flatMap` on `A[]` | `B[]` |

**Not every Functor has a suitable `flatMap`.** Having `map` and the two Functor laws does not automatically guarantee we can flatten every `F<F<A>>`.

## 10. Two Context Layers: Transforming at the Right Layer

In an application, we might receive a **list** of lookup results, where each individual result may have **missing data**:

```ts
type Option<T> =
  | { kind: "none" }
  | { kind: "some"; value: T };

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return option.kind === "some"
    ? { kind: "some", value: f(option.value) }
    : { kind: "none" };
}

const names: Option<string>[] = [
  { kind: "some", value: " An " },
  { kind: "none" },
  { kind: "some", value: " Bình " },
];

const normalized = names.map((option) =>
  mapOption(option, (name) => name.trim().toUpperCase()),
);

// [
//   { kind: "some", value: "AN" },
//   { kind: "none" },
//   { kind: "some", value: "BÌNH" }
// ]
```

Here there are **two layers**:

- `Array.map` steps through each element of the **list**.
- `mapOption` enters only the `some` branch of **each Option**.

A common mistake is trying to call `names.map((name) => name.trim())` when `name` is not `string` but `Option<string>`. Always check the exact **input type of the callback at the layer being transformed**.

There is no need to label this snippet "Functor composition" in application code if nested `map` is already clear. The terminology is useful only when a team notices this combination pattern recurring frequently and wants to explain it or package it into a shared utility.

## 11. Concrete Design and Maintenance Benefits

### 11.1. Separating Business Rules from Data-Transport Contexts

If a rule is `formatMoney: number → string`, we do not need separate versions for arrays, error handling, or absence handling:

```ts
function formatMoney(amountVnd: number): string {
  return amountVnd.toLocaleString("vi-VN") + " đ";
}

const formattedList = [10_000, 25_000].map(formatMoney);
const formattedOption = mapOption(some(15_000), formatMoney);
const formattedResult = mapResult(
  { ok: true, value: 15_000 } as Result<number, string>,
  formatMoney,
);
```

`mapOption` and `mapResult` handle the context mechanics. `formatMoney` focuses solely on transforming a number into a string and can be tested independently.

In real products, formatting money also involves currency codes, thousands separators, and rounding rules. The example emphasizes reusing the transformation function.

### 11.2. Making It Explicit Which Branch Is Handled

`mapResult` makes clear that only **success values** are transformed. `mapOption` makes clear that when there is no value, the callback does not run. `Array.map` signals that a new result list is being constructed.

This mindset helps when reading code: merely seeing `Result<User, Error>` and a `mapResult(..., renderUser)` call tells the reader that failures are propagated rather than silently replaced with a fake string.

### 11.3. Refactoring Along Verifiable Laws

The composition law provides grounds for considering pipeline fusion:

```ts
const normalize = (s: string): string => s.trim();
const capitalize = (s: string): string => s.toUpperCase();

const a = [" a ", " b "].map(normalize).map(capitalize);
const b = [" a ", " b "].map((x) => capitalize(normalize(x)));

// Both arrays contain the same values in the same order.
```

When callbacks are pure, you can choose whichever style fits readability or avoids intermediate arrays. Having the law helps **explain why the change is valid**, rather than relying solely on a few test runs.

### 11.4. Expressing Absence and Errors in Types

Option and Result turn two critical business cases into **named, type-checked variants**. `map` keeps value transformation separate; wherever a fallback value or error handling is needed, an operation tailored to that branch is used. This often catches forgotten `none` or error-branch handling earlier.

## 12. What Are *Not* Benefits of Functors?

Certain assumptions easily lead to over-engineering:

**"Using `map` guarantees better performance than a loop."** Not necessarily. `Array.map` allocates a new array and invokes the callback for applicable elements; a loop can save memory or exit early. Generators or iterators may fit better when data is huge or lazy evaluation is needed.

**"Using Functors automatically prevents side effects."** False. `[1, 2].map(console.log)` still logs. Purity is a property of the chosen transformations and state management, not of the method name.

**"Every context with `map` behaves like an array."** False. A Promise can reject; a Result keeps an error branch; an Option may contain no value; some Functors do not represent finite collections of elements at all.

**"We need to write a project-wide generic `Functor` interface."** Not necessarily. TypeScript does not natively provide **higher-kinded types** in the general form found in languages with such type systems. It can be simulated via encodings or libraries, yet doing so adds substantial complexity. For an application with only a few context types, concrete functions like `mapOption` and `mapResult` can be much easier to understand.

**"Functor laws prove every transformation preserves business rules."** No. The laws only state how `map` behaves with identity and composition. They do not prove a tax formula is correct, user data is valid, or a network call runs at the right moment.

**"Functor and Monad are two names for the same thing."** No. Functor provides mapping `A → B` into a context. Monad adds composition of operations shaped `A → F<B>` under its own laws. A structure with `map` does not necessarily have a lawful `flatMap`.

## 13. When to Use Immediately vs. When a Simple Function Suffices

| Situation | Usually clearest choice | Why |
| --- | --- | --- |
| Single value `A` and function `A → B` | Call the function directly | No context needs preserving |
| List, need to transform each element | `Array.map` | Clear intent to produce a result list |
| List, need to exclude elements | `filter` | Expresses element selection |
| List, only need to find one element | `find` or `some` | Can short-circuit early |
| Option, change value only if present | `mapOption` or equivalent method | Keeps `none` and avoids repetitive checks |
| Result, change only success branch | `mapResult` | Preserves errors |
| Promise, transform result upon completion | `then` with pure sync callback, or `await` | Expresses async computation clearly |
| Callback already returns Option/list | `flatMap`/`chain` if flattening is desired | Avoids unnecessary context nesting |
| Need to call API, save file, write log | Explicit effect function/layer | Execution order and error handling matter |
| Used in only one simple place | Concrete, readable code | No need for a generic Functor abstraction yet |

You can follow this decision sequence:

1. **Do I have a single value or a value in a context?** If single, call the function directly.
2. **Do I want to transform the inner value while preserving the outer context?** If yes, `map` is a candidate.
3. **Does the callback return a plain value or another context?** If it returns a context, consider `flatMap`.
4. **Do I want to filter, exit early, recover from errors, or provide a default?** Pick the operation built for that goal; do not force `map` to do everything.
5. **Will refactoring alter side effects or execution timing?** If so, do not invoke pure-value laws mechanically.
6. **Does this abstraction help teammates understand the code faster?** If not, concrete function names and familiar structures are often the better choice.

## 14. Testing the Laws with a Small Example

The laws require holding for **all** values in the valid domain and appropriate callbacks. Checking a few examples gives only **experimental evidence** and does not replace a proof or property-based testing.

An illustrative check for Option:

```ts
type Option<T> =
  | { kind: "none" }
  | { kind: "some"; value: T };

const none: Option<number> = { kind: "none" };
const some = (x: number): Option<number> => ({ kind: "some", value: x });

function mapOption<A, B>(
  value: Option<A>,
  fn: (a: A) => B,
): Option<B> {
  return value.kind === "none"
    ? { kind: "none" }
    : { kind: "some", value: fn(value.value) };
}

const cases = [none, some(0), some(5)];
const f = (x: number): number => x + 1;
const g = (x: number): string => String(x * 2);

const same = (a: unknown, b: unknown): boolean =>
  JSON.stringify(a) === JSON.stringify(b);

for (const value of cases) {
  const identity = mapOption(value, (x) => x);
  if (!same(identity, value)) {
    throw new Error("Identity law violated");
  }

  const stepwise = mapOption(mapOption(value, f), g);
  const combined = mapOption(value, (x) => g(f(x)));
  if (!same(stepwise, combined)) {
    throw new Error("Composition law violated");
  }
}
```

`JSON.stringify` is convenient here solely for **small, flat, consistently constructed Option objects**. It is not a general equivalence comparison for arbitrary JavaScript structures (such as `undefined`, `Map`, cyclic objects, or differing key orders). In real applications, pick a comparator matching the data type's semantics.

To increase confidence, you can test many samples using *property-based testing*: covering `none`, `some`, boundary values, differing output types, and pure transformations. Still, the true definition of a Functor remains the **algebraic contract**, not merely a function name and a test suite.

## 15. Applied Exercises

### Exercise 1 — Identifying the Context

Given a list `User[]` and a function `fullName: User → string`, determine the return type of `users.map(fullName)` and what is preserved from the input structure.

**Answer:** `string[]`. The result list has values corresponding to each input element in the same order; for a standard array without holes, the element count is preserved.

### Exercise 2 — Option and Default Values

For an `Option<string>` holding `none`, state what `mapOption(value, s => s.toUpperCase())` returns. Does it automatically return `"UNKNOWN"`?

**Answer:** It returns `none` and does not invoke the callback. To obtain `"UNKNOWN"`, a separate extraction or fallback step is needed after mapping.

### Exercise 3 — Already Failed Result

Suppose `parsePrice("abc")` returns `{ ok: false, error: "Invalid price" }`. What happens if we call `mapResult(result, addVat)`?

**Answer:** The error result is preserved; `addVat` is not called. Recovering from the error requires a separate error-handling mechanism.

### Exercise 4 — Composition Law

Given `f(x) = x + 2` and `g(x) = x * 3`, applied to `[1, 2]`, compare `map(g, map(f, xs))` and `map(x => g(f(x)), xs)`.

**Answer:** Both produce `[9, 12]`. For pure computations, the composition law permits rewriting while preserving observable values.

### Exercise 5 — `map` or `flatMap`?

Given `["a,b", "c,d"]` and callback `text => text.split(",")`, distinguish the results of `map` and `flatMap`.

**Answer:** `map` produces `[["a", "b"], ["c", "d"]]`; `flatMap` produces `["a", "b", "c", "d"]`. `flatMap` flattens one list layer produced by the callback.

### Exercise 6 — Promise and Result Types

Given `async function fetchOne(id: number): Promise<string>`, what is the type of `[1,2].map(fetchOne)`? What operation is used to obtain `string[]`?

**Answer:** `Promise<string>[]`. You can use `await Promise.all([1, 2].map(fetchOne))` to obtain `string[]` if all Promises fulfill.

### Exercise 7 — Side-Effect Counterexample

Suppose `f` and `g` both append messages to the same log array. Are `xs.map(f).map(g)` and `xs.map(x => g(f(x)))` guaranteed to preserve **log order**?

**Answer:** No. The first runs `f` on every element and then `g` on every element; the second interleaves `f` and `g` per element. Transformations based on Functor laws guarantee equivalence only under suitable equivalence relations and appropriate—typically pure—callbacks.

### Exercise 8 — Choosing Just Enough Abstraction

One screen only needs to turn `number[]` into display strings. The team proposes creating a `GenericFunctor` library with multiple typeclasses and type encodings just to call `map`. Which option would you choose?

**Suggested answer:** Use `prices.map(formatMoney)`, since the operation is clear and idiomatic to the language. Consider a general abstraction only when you already have multiple context types, a genuine need for a uniform API, a team able to maintain it, and benefits that outweigh the added complexity.

## 16. Takeaways

**The benefit of Functors is separating value transformation functions from how the value's context is managed.** The two laws—**identity** and **composition**—explain why `map` can be rewritten in different ways while preserving value meaning when callbacks are pure. Examples with `Array`, `Option`, `Result`, and transforming Promise results show the same core idea operating with different execution rules, missing-data handling, errors, and result timing.

In practical software design, just recognize the question: **"Am I changing the value inside while wanting to keep the outer context, right?"** If yes, `map` is usually a good fit. If you need filtering, folding, flattening, early exit, or error handling, pick the specialized operation. Learn the terminology to express patterns and communicate precisely; use concrete, clearly named, easily testable functions to solve the problem.
