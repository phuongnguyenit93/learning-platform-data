# The Problem of Transforming Values Inside a Context

## Learning Objectives

In **Functional Programming**, many values do not appear in isolation: a record may **exist or be absent**, a validation check may **succeed or fail**, a data source may contain **multiple elements**, and an asynchronous task may **not have produced a result yet**. The question is: once we already have a pure function that transforms an ordinary value, how can we use it in those situations without repeatedly writing boilerplate to unwrap, handle special cases, and re-wrap the result?

A **Functor** provides a way to reason about this problem through one core operation: `map`.

After this lesson, learners will be able to:

- Explain what a "value in a context" means, distinguishing the **value** from the **structure/context** that holds it.
- Lift a pure function `A → B` into a transformation `F<A> → F<B>` using `map`.
- Implement a sound `map` for `Option` and `Result`, and use `Array.map`; recognize the distinct meaning of each context.
- Understand the two laws—**identity** and **composition**—that verify whether a `map` operation preserves meaning.
- Distinguish `map` from `flatMap`, `filter`, and `forEach`, and note the characteristics of Promises, immutable data, lazy evaluation, and side effects.
- Design transformations that are easy to compose, test, and extend without overlooking error paths or missing-data cases.

## 1. The Problem: Values Do Not Always Stand Alone

Suppose we have a function that normalizes a customer's name:

```ts
const normalizeName = (name: string): string =>
  name.trim().replace(/\s+/g, " ");

normalizeName("  Nguyễn   An  "); // "Nguyễn An"
```

This function takes a `string` and returns a `string`; for the same input it returns the same output and mutates no external state. However, a real application may obtain that name in many forms:

| Real-world data | Inner value | Context to preserve |
| --- | --- | --- |
| `string | undefined` | A name or no name | Absence of a value |
| `Option<string>` | `some(name)` or `none` | Presence/absence of a value, explicitly represented in the type |
| `Result<string, Error>` | `ok(name)` or `err(error)` | Success or failure carrying error information |
| `string[]` | Multiple names | Order and number of elements in the list |
| `Promise<string>` | A name available once the task completes | Asynchronous state and how the result is received |

If for every context we had to write our own `if` blocks, loops, error branches, and re-wrapping code, the `normalizeName` logic would become tangled with structural handling logic. What we want is to **preserve the meaning of the context** while changing the value inside.

For example:

```text
some("  An  ")         -- map(normalizeName) --> some("An")

none                   -- map(normalizeName) --> none

ok("  An  ")           -- map(normalizeName) --> ok("An")

err("Not found")       -- map(normalizeName) --> err("Not found")

["  An  ", "  Bình "]  -- map(normalizeName) --> ["An", "Bình"]
```

Each case uses **the exact same value transformation**, while letting the context decide whether the function is called and how the result is placed back into the structure.

This is the core question of the lesson: **Can we separate the value transformation from the rules for handling the context?**

## 2. From Ordinary Functions to `map`

Let `A` be the input data type, `B` be the output type, and `F` be a "type context" (*type constructor*) capable of holding values of type `A`.

```text
       f : A → B

      map(f) : F<A> → F<B>
```

We can illustrate this as:

```mermaid
flowchart LR
    A["Value A"] -->|f| B["Value B"]
    FA["Value in F&lt;A&gt;"] -->|"map(f)"| FB["Value in F&lt;B&gt;"]
```

This idea is commonly called **lifting** a function: instead of calling `f` directly on `A`, we use `map` to apply `f` inside `F<A>`.

A conceptual way to write the signature is:

```text
map : (A → B) → F<A> → F<B>
```

This is descriptive notation, **not direct TypeScript generic syntax**. TypeScript does not have full first-class support for higher-kinded type parameters `F<_>` as some FP languages do; each type such as `Option`, `Result`, or `Array` can provide its own `map` function. FP libraries can simulate this general abstraction using specialized type-level encodings.

A Functor in the functional programming sense consists of:

1. A type structure/context `F` for which we can talk about `F<A>` and `F<B>`.
2. A `map` operation that turns a function `A → B` into a transformation `F<A> → F<B>`.
3. Two laws—**identity** and **composition**—ensuring that `map` preserves structural meaning under the chosen notion of equivalence.

**Important:** Merely having a method named `map` or a matching signature is not enough to prove that a structure is a lawful Functor.

### 2.1. What `map` Preserves and What `map` Changes

From `F<A>` to `F<B>`:

- **Changes:** the inner type and value can change from `A` to `B`, for instance from `string` to `number`.
- **Preserves:** the nature of context `F`, e.g., an `Option` remains an `Option`, a `Result` remains a `Result`, and a list remains a list.
- **Preserves according to its specific contract:** `Option` preserves presence/absence; `Result` preserves the error branch; a standard list preserves element count and positions.

"Preserving the context" does not mean returning **the exact same object reference**. A new array with the same contents can still be equivalent under the list laws.

## 3. `Option`: Transforming Only When a Value Is Present

`Option<A>` models data that **may be absent** using two explicitly named variants:

```ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> => ({
  tag: "some",
  value,
});

const none: Option<never> = { tag: "none" };
```

An `Option<string>` can hold `some("An")` or `none`. If we query a database and no name is found, `none` distinguishes that case from an actual empty string.

### 3.1. The Manual Approach Leads to Code Duplication

Without a general operation, every transformation must check beforehand:

```ts
function normalizeOptionalName(
  input: Option<string>,
): Option<string> {
  return input.tag === "some"
    ? some(normalizeName(input.value))
    : none;
}

function lengthOfOptionalName(
  input: Option<string>,
): Option<number> {
  return input.tag === "some"
    ? some(input.value.length)
    : none;
}
```

The two functions differ in the **computation on the value**, yet are identical in their rule: "if `some`, compute; if `none`, leave as is." We can extract the context-handling rule into a higher-order function.

### 3.2. Implementing `mapOption`

```ts
function mapOption<A, B>(
  input: Option<A>,
  transform: (value: A) => B,
): Option<B> {
  return input.tag === "some"
    ? some(transform(input.value))
    : none;
}

const nameA: Option<string> = some("  Nguyễn   An  ");
const nameB: Option<string> = none;

mapOption(nameA, normalizeName);
// { tag: "some", value: "Nguyễn An" }

mapOption(nameB, normalizeName);
// { tag: "none" }

mapOption(nameA, (name) => name.length);
// { tag: "some", value: 15 } because it runs on the unnormalized string
```

`mapOption` does not care whether `transform` normalizes a string, computes a length, or builds an object. It only guarantees:

- For `some(x)`, apply `transform(x)` once and return `some(result)`.
- For `none`, return `none` and **do not call** `transform`.
- Do not unilaterally decide that missing data is a business error: `none` simply represents absence.

Example of computing length after normalization:

```ts
const formattedLength = mapOption(
  mapOption(nameA, normalizeName),
  (name) => name.length,
);
// { tag: "some", value: 9 }
```

Here, the first `map` preserves the `Option` context and turns the input string into a normalized string; the second `map` preserves `Option` while changing the inner value's type from `string` to `number`.

**Note on TypeScript:** `Readonly` mainly restricts assignments during type checking; it does not automatically freeze objects at runtime. If `transform` receives an object and mutates the input object, the API cannot guarantee purity merely by being named `map`.

### 3.3. From `null`/`undefined` to `Option`

A helper commonly used when receiving data from an API:

```ts
function fromNullable<A>(
  value: A | null | undefined,
): Option<A> {
  return value == null ? none : some(value);
}

const rawName: string | null = null;

const normalized = mapOption(
  fromNullable<string>(rawName),
  normalizeName,
);
// { tag: "none" }
```

This turns the missing-data state into an explicit variant in the type. If an empty string needs to be treated as "no name," that is a **separate validation rule**; `fromNullable` does not make that decision on its own.

## 4. `Result`: Transforming Success Values and Preserving the Error Path

`Option` only knows presence or absence. If we also want to preserve the **reason for failure**, we typically use `Result` (also called `Either` in some libraries):

```ts
type Result<A, E> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

const ok = <A, E = string>(value: A): Result<A, E> => ({
  tag: "ok",
  value,
});

const err = <E, A = never>(error: E): Result<A, E> => ({
  tag: "err",
  error,
});

function mapResult<A, B, E>(
  input: Result<A, E>,
  transform: (value: A) => B,
): Result<B, E> {
  return input.tag === "ok"
    ? ok<B, E>(transform(input.value))
    : input;
}
```

`mapResult` intentionally invokes `transform` only on the `ok` branch. If the input is `err(error)`, the error is preserved without any fabricated transformation.

```ts
type Customer = Readonly<{
  id: string;
  name: string;
}>;

const customer: Result<Customer, string> = ok({
  id: "c-01",
  name: "  Nguyễn   An  ",
});

const missing: Result<Customer, string> = err(
  "Customer not found",
);

const displayName = (c: Customer): string =>
  normalizeName(c.name);

mapResult(customer, displayName);
// { tag: "ok", value: "Nguyễn An" }

mapResult(missing, displayName);
// { tag: "err", error: "Customer not found" }
```

Thus, the **success path** can reuse existing pure functions, while the **failure path** preserves the semantics of `Result`.

### 4.1. `map` Does Not Automatically Turn Exceptions into `err`

Consider a callback that throws an exception:

```ts
const unsafeParse = (text: string): number =>
  JSON.parse(text) as number;

// mapResult(ok("not JSON"), unsafeParse);
// Still throws SyntaxError; it does not automatically become err(...).
```

The `mapResult` defined above does not `try/catch`, so exceptions can escape. To handle errors with `Result`, the conversion boundary must **explicitly catch exceptions and return `err`**:

```ts
function parseJson(text: string): Result<unknown, string> {
  try {
    return ok(JSON.parse(text));
  } catch {
    return err("Invalid JSON");
  }
}
```

Distinguishing between "a failure represented as an `err` value" and "a runtime exception" is important in API design. The `Result` type does not automatically guarantee that every callback or I/O call is safe.

## 5. Lists: Applying the Same Function to Multiple Values

In a list context, `map` means "transform **each element** using the same rule, preserving element order and count":

```ts
const names = [" An ", "  Bình", "Chi  "];

const cleaned = names.map(normalizeName);
// ["An", "Bình", "Chi"]

const lengths = cleaned.map((name) => name.length);
// [2, 4, 3]
```

Unlike `Option` and `Result`, a list does not pick a single branch. The transformation function is applied to each element; `Array.map` returns a new array.

| Context | When is the transform called? | Case with no value | Meaning of the result |
| --- | --- | --- | --- |
| `Option<A>` | When `some` | `none` | Remains `Option<B>` |
| `Result<A, E>` | When `ok` | `err` | Preserves error type `E` |
| `A[]` | For each element actually visited | Empty array | Remains a list `B[]` |

In JavaScript, **sparse arrays** have empty slots; `Array.map` preserves holes rather than calling the callback for every index. Therefore, when explaining the Functor laws for lists, we typically consider **ordinary dense value lists** and pure callbacks. Details like `Proxy`, getters, and mutation during iteration must be handled according to specific JavaScript semantics.

### 5.1. `map` Is Not `filter` or `reduce`

- `map`: changes element contents according to a function, **preserving the list context and positions**.
- `filter`: selects elements matching a predicate, which may **change the number of elements**.
- `reduce`/`fold`: combines multiple elements into an accumulated value, which may **remove the list layer altogether**.
- `forEach`: iterates to perform an action and returns `undefined`, typically used at effect boundaries; it is not a data-transforming `map`.

```ts
const source = [1, 2, 3, 4];

source.map((n) => n * 2);          // [2, 4, 6, 8]
source.filter((n) => n % 2 === 0); // [2, 4]
source.reduce((sum, n) => sum + n, 0); // 10
```

Naming operations accurately ensures that laws are applied within their proper scope. We should not expect `filter` to preserve element counts like `map` does.

## 6. Asynchronous Tasks: Transforming Future Results

With asynchronous tasks, the value we want to transform may **not be ready yet**. A `map` operation for a future-result context describes how to process the value once it arrives.

In JavaScript, `Promise.then` can perform this kind of transformation:

```ts
const pendingName: Promise<string> =
  Promise.resolve("  Nguyễn   An ");

const normalizedName: Promise<string> =
  pendingName.then(normalizeName);

// When the Promise fulfills: normalizedName receives "Nguyễn An".
```

If the Promise is *rejected*, the fulfillment callback is not invoked and the resulting Promise remains rejected, unless error-handling logic is attached elsewhere. However, the following distinctions must be understood precisely.

### 6.1. Promises Are Not Automatically Lazy

```ts
const request = fetch("/api/profile");
// Calling fetch typically starts the task when this line executes.

// await request only waits for the result; it does not initiate the fetch.
```

A `Promise` represents an asynchronous result; it does not itself guarantee **deferring the start of work**. `then` registers a transformation on the result, and the callback is scheduled once the Promise settles appropriately.

If we want to describe **unstarted work** in a lazy style, we can use a **factory**:

```ts
type Task<A> = () => Promise<A>;

const loadProfileName: Task<string> = async () => {
  const response = await fetch("/api/profile");
  if (!response.ok) throw new Error("Failed to load profile");
  const profile = (await response.json()) as { name: string };
  return profile.name;
};

function mapTask<A, B>(
  task: Task<A>,
  transform: (value: A) => B,
): Task<B> {
  return () => task().then(transform);
}

const loadNormalizedName = mapTask(
  loadProfileName,
  normalizeName,
);

// So far loadProfileName has not been called, so fetch has not started.
// const name = await loadNormalizedName();  // Calling it starts the task.
```

`Task<A>` in this example is a function that **creates a task each time it is called**, rather than an already-running Promise. Calling `loadNormalizedName()` twice may issue two separate requests. If a shared result is needed, rules for memoization, caching, or cancellation must be added.

### 6.2. Be Careful with `then` and Nested Contexts

In JavaScript, `Promise.then` **assimilates/absorbs Promises or thenables** returned by its callback. Therefore:

```ts
const nested = Promise.resolve(2).then((n) =>
  Promise.resolve(n * 10),
);

// The actual type is Promise<number>, not Promise<Promise<number>>.
```

When a callback returns a Promise, `then` both transforms and performs *flattening* according to the Promise specification. In the conceptual pure Functor model, `map` for a function `A → B` is only expected to produce `F<B>`. Hence, do not assume `then` is always a mechanical implementation of `map` for every input function type; you must consider **Promise semantics and the callback kind**.

In addition, errors thrown by a callback cause the resulting Promise to reject, unlike the pure `mapResult` in the previous section. Using `Promise` alongside Functors requires keeping clear boundaries around I/O execution, error handling, and evaluation timing.

## 7. The Two Functor Laws: Why Is a `map` Trustworthy?

If a structure has `map`, how do we know that the operation truly **preserves the meaning of the context**?

Two fundamental laws answer this question.

### 7.1. The Identity Law

Let `id` be the function that returns its argument unchanged:

```text
id(x) = x

map(id, fa) ≈ fa
```

When transforming the inside with an operation that **does nothing**, the meaning of the value in its context must remain unchanged.

```ts
const id = <A>(value: A): A => value;

mapOption(some(8), id); // some(8), by content
mapOption(none, id);    // none

[1, 2, 3].map(id);      // [1, 2, 3]
```

The symbol `≈` denotes **appropriate semantic equivalence**, not necessarily `===` reference equality for objects. For example:

```ts
const numbers = [1, 2, 3];
const sameValues = numbers.map(id);

numbers === sameValues; // false: references to two different arrays.
```

Both arrays still have the same contents and order; that is what the list law cares about.

### 7.2. The Composition Law

For two pure functions:

```text
f : A → B
g : B → C

map(g, map(f, fa)) ≈ map(x => g(f(x)), fa)
```

Applying `map` twice or composing the two functions first and then calling `map` once must have the same meaning.

```ts
const trim = (s: string): string => s.trim();
const length = (s: string): number => s.length;

const input = some("  Lan  ");

const separate = mapOption(
  mapOption(input, trim),
  length,
); // some(3)

const composed = mapOption(
  input,
  (s) => length(trim(s)),
); // some(3)
```

The composition law explains why we can **combine small transformations** into larger steps without changing observable results when the law's conditions are satisfied. It does not guarantee that fusing steps is always optimal for performance in every structure.

### 7.3. Counterexample: Being Named `map` Can Still Break the Laws

```ts
function reversedMap<A, B>(
  values: readonly A[],
  f: (value: A) => B,
): B[] {
  return values.map(f).reverse();
}

reversedMap([1, 2, 3], id); // [3, 2, 1]
```

Even though the signature `(A → B) → A[] → B[]` looks reasonable, `reversedMap` violates the identity law of the list Functor. A "map then reverse" transformation can be useful if **named accurately**, but it should not be advertised as a standard lawful `map`.

### 7.4. The Laws Depend on Purity and What Is Observed

In JavaScript, callbacks can mutate external state:

```ts
const events: string[] = [];

const f = (n: number): number => {
  events.push("f:" + n);
  return n + 1;
};

const g = (n: number): number => {
  events.push("g:" + n);
  return n * 2;
};

// Case 1:
[1, 2].map(f).map(g);
// Log: f:1, f:2, g:2, g:3.

// Case 2, if we clear the log and run again:
[1, 2].map((n) => g(f(n)));
// Log: f:1, g:2, f:2, g:3.
```

The output value in both cases is `[4, 6]`, but the order of side effects differs. Therefore, substitutions based on the Functor laws require a **pure function** model or an equivalence semantics strong enough to account for allowed effects.

## 8. Why Distinguish `map` from `flatMap`?

`map` has the conceptual type:

```text
map : (A → B) → F<A> → F<B>
```

If the transformation function itself returns a context `F<B>`, the result of `map` is a **nested context**:

```text
f : A → F<B>

map(f, fa) : F<F<B>>
```

For example, looking up a customer and then looking up their city code (both operations may have no data):

```ts
type Person = Readonly<{
  name: string;
  cityCode?: string;
}>;

const findCityCode = (person: Person): Option<string> =>
  fromNullable(person.cityCode);

const maybePerson: Option<Person> = some({
  name: "An",
  cityCode: "HCM",
});

const nested: Option<Option<string>> =
  mapOption(maybePerson, findCityCode);

// some(some("HCM"))
```

If we want a chain of computations where "if any step fails/is absent, stop at that step," we need `flatMap`:

```ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>,
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none;
}

const cityCode: Option<string> =
  flatMapOption(maybePerson, findCityCode);

// some("HCM")
```

The difference:

| Operation | Input function | Result on `Option<A>` | Purpose |
| --- | --- | --- | --- |
| `mapOption` | `A → B` | `Option<B>` | Transform the inner value |
| `mapOption` with `A → Option<B>` | `A → Option<B>` | `Option<Option<B>>` | Keep the nested context layer |
| `flatMapOption` | `A → Option<B>` | `Option<B>` | Chain a step that may produce no result |

For instance, handling chains of dependent tasks may require `flatMap`; this is a step toward **Monad** thinking. Functor is the foundational idea: **transforming the value part without taking it upon yourself to alter the context**. Monad adds the rules for chaining computations that already carry a context.

Do not use `flatMap` just because the name sounds "more powerful": if you only need to adjust a name, compute a length, or format an existing value, `map` expresses the intent accurately and is simpler.

## 9. Real-World Scenario: Processing Customer Data Across Boundaries

Suppose an API returns JSON whose structure must be validated before display. We separate three responsibilities:

1. **Read JSON** at the system boundary: may involve I/O and exceptions.
2. **Validate the input data**: return `ok(Customer)` on success, `err` on failure.
3. **Transform valid data for display**: use `mapResult` with a pure function `Customer → CustomerView`.

```ts
type CustomerView = Readonly<{
  id: string;
  displayName: string;
}>;

function validateCustomer(raw: unknown): Result<Customer, string> {
  if (typeof raw !== "object" || raw === null) {
    return err("Customer data must be an object");
  }

  const record = raw as Record<string, unknown>;

  if (
    typeof record.id !== "string" ||
    typeof record.name !== "string"
  ) {
    return err("Missing valid id or name");
  }

  return ok({
    id: record.id,
    name: record.name,
  });
}

function toCustomerView(c: Customer): CustomerView {
  return {
    id: c.id,
    displayName: normalizeName(c.name),
  };
}

function formatCustomer(
  raw: unknown,
): Result<CustomerView, string> {
  return mapResult(validateCustomer(raw), toCustomerView);
}

formatCustomer({ id: "c-01", name: "  Nguyễn  An " });
// { tag: "ok", value: { id: "c-01", displayName: "Nguyễn An" } }

formatCustomer({ id: 42, name: "An" });
// { tag: "err", error: "Missing valid id or name" }
```

The strength of this design lies in **separation of concerns**: `validateCustomer` creates the success/failure context; `toCustomerView` handles only validated data; `mapResult` governs whether the transformation is allowed to run.

If the system needs to fetch data over the network, the `fetch` and `response.json()` calls stay outside the pure core, while validation and formatting can be tested without a network. This is how we reason about **side-effect boundaries** in FP.

### 9.1. Preserve the Context Until a Decision Must Be Made

Upon receiving `Result<CustomerView, string>`, the UI layer can handle both branches completely:

```ts
function renderCustomer(
  result: Result<CustomerView, string>,
): string {
  return result.tag === "ok"
    ? "Customer: " + result.value.displayName
    : "Cannot display: " + result.error;
}
```

Instead of turning `err` into a placeholder name like `"Unknown"` too early, keeping the error context lets the calling layer decide properly how to notify the user, log the error, or prompt for re-entry.

## 10. Performance, Laziness, and Design Trade-offs

A Functor is a **transformation contract**; it does not prescribe a single execution strategy:

| Type/context | When does the transformation usually happen? | Notable trade-offs |
| --- | --- | --- |
| `Option` in the functions above | Immediately when calling `mapOption` on `some` | Low overhead; single branch |
| `Result` in the functions above | Immediately when calling `mapResult` on `ok` | Preserves structured errors; callback may still throw |
| `Array.map` | Iterates eagerly to build the result array | May allocate intermediate arrays and run all callbacks |
| `Promise.then` | Callback runs when the Promise settles appropriately | Underlying task may already have started; Promise error/flattening rules apply |
| `mapTask` on `Task<A>` | When the new Task function is invoked | Re-runs the task each time unless cached |

If you only need the first few results from a very large source, you can choose an iterator/generator or stream abstraction that supports **lazy** `map`. Then building the transformation does not immediately consume the source. Conversely, for small lists, eager `Array.map` can be simpler and more readable.

**Laziness does not guarantee purity.** A callback invoked late can still read the clock, mutate external variables, or send HTTP requests. **Immutability does not guarantee good performance.** A pipeline with many `map` calls can allocate multiple intermediate arrays; you can fuse steps if composition conditions and purity are satisfied, then measure when performance actually matters.

In API design, name what the API is doing clearly: `map` transforms values, `flatMap` chains context-producing computations, `filter` selects elements, and `tap`/`forEach` indicates observing or performing effects. These names help readers predict behavior and know which laws apply.

## 11. Common Misconceptions

1. **"A Functor is a physical box."** Not quite. A "box" is a metaphor; a context can be optionality, an error, a list, a tree structure, or a description of a computation.
2. **"Having a `map` method guarantees it is a Functor."** False. It must satisfy the identity and composition laws under the appropriate semantics.
3. **"`map` handles all errors automatically."** False. `mapResult` preserves the `err` branch, yet a callback that throws an exception can still cause the entire call to throw.
4. **"`map` removes the context."** False for a lawful Functor. Mapping `Option<A>` still yields `Option<B>`; removing the context layer requires a different operation.
5. **"`map` and `flatMap` are the same."** False. When the function returns a context, `map` can produce two nested layers; `flatMap` chains computations under different rules.
6. **"`map` is always lazy."** False. JavaScript's `Array.map` is typically eager; execution timing depends on the context.
7. **"There are no side effects just because higher-order functions are used."** False. Callbacks can write logs, mutate objects, or call APIs; changing how they are composed can then change the order of effects.
8. **"Equivalence under the laws means `===`."** False. Two arrays with the same contents typically have different references; the laws consider the logical meaning of the structure.

## 12. Self-Check Exercises

**Exercise 1 — Context analysis.** For the values `some(3)`, `err("Error")`, and `[1, 2, 3]`, state what stays the same and what changes when applying `map` with `n => n * 2`.

**Exercise 2 — Writing `map`.** Implement `mapOption` using only a `tag` check. Test it on `some(" An ")` and `none` with `normalizeName`. Explain why the callback is not called on `none`.

**Exercise 3 — Functor laws.** Write the identity and composition equations. Given `some(5)`, `f(n) = n + 1`, and `g(n) = n * 3`, check both sides of the composition law.

**Exercise 4 — Counterexample.** Is the following `badMap` function lawful?

```ts
const badMap = <A, B>(
  items: readonly A[],
  f: (value: A) => B,
): B[] => items.map(f).slice(1);
```

Identify the shortest input case that causes the identity law to fail.

**Exercise 5 — `map` or `flatMap`?** Given `findCityCode: Person → Option<string>` and `some(person): Option<Person>`, what is the type of `mapOption(some(person), findCityCode)`? Why might `flatMapOption` be more useful in a subsequent lookup pipeline?

**Exercise 6 — Side effects.** Why can `arr.map(f).map(g)` and `arr.map(x => g(f(x)))` return the same array yet not be equivalent when both `f` and `g` write logs? Relate your answer to the composition law.

**Exercise 7 — Async and lazy.** In the `Task<A>` example, when does `fetch` start running? Why does merely using `Promise.then` not guarantee that the API call is deferred?

### Suggested Answers

- **Exercise 1:** `some(3) → some(6)`; `err("Error")` stays unchanged; `[1, 2, 3] → [2, 4, 6]`. The `Option`/`Result`/list structures each preserve their respective meaning.
- **Exercise 2:** If `tag === "some"`, apply the function and wrap with `some`; if `none`, return `none` without running the callback.
- **Exercise 3:** `map(id, fa) ≈ fa`; `map(g, map(f, fa)) ≈ map(g ∘ f, fa)`. For `5`, both sides produce `some(18)`.
- **Exercise 4:** `[1]` with `id` yields `[]`, which differs from `[1]`; identity fails.
- **Exercise 5:** The result is `Option<Option<string>>`; `flatMapOption` returns `Option<string>` and directly chains the step that may have missing data.
- **Exercise 6:** The two-pass version runs all `f` calls first and then all `g` calls; the composed version interleaves `f` and `g` per element. Side effects invalidate the assumptions required for substitution.
- **Exercise 7:** `fetch` inside the factory runs only when the consumer invokes the Task. With a Promise created from an earlier `fetch` call, the request was already started at the moment `fetch` was called.

## Conclusion

**The problem Functor solves is transforming values inside a context while preserving the semantics of that context.** A pure function `A → B` can be lifted with `map` into an operation `F<A> → F<B>`: `Option` transforms only when a value is present, `Result` transforms only on success, and a list transforms each element. The identity and composition laws provide the foundation for using `map` safely, composing small transformations, and refactoring with confidence. When building real software, you must also consider side effects, errors, immutability, and the evaluation strategy of each API, rather than looking solely at the name `map`.
