# Lifting Values into a Context and Avoiding Extra Wrapper Layers

In functional programming, we do not always have a value `A` to pass directly into a function `f: A → B`. Sometimes a value **may or may not exist**, sometimes a computation **may fail**, sometimes we work with **multiple choices**, or a piece of work **has not been executed yet**. We say the value resides in a **context**: `Option<A>`, `Result<A>`, `Array<A>`, `Task<A>`, etc.

`map` transforms a value *inside* a context. However, many important operations themselves **return a contextual value**. If we keep using `map` to chain such operations, we quickly produce nested types like `Option<Option<User>>` or `Result<Result<Quote>>`. That is not merely a syntax issue: nested types often signify **two different layers of meaning**, whereas what we need is **a single computation chain preserving one context**.

**Monad** provides two core ideas for organizing this case:

- **Lifting a plain value into a context** using `of`, `pure`, or `return` depending on the library/language.
- **Chaining a context-returning computation with the next computation** using `flatMap` or `bind`, instead of creating unnecessary wrapper layers.

This lesson belongs to the **Monad** section of the **FUNCTIONAL_PROGRAMMING** module, focusing on the behavior of `of`/`flatMap`/`join`, relationships with `map` and `Applicative`, TypeScript examples, and practical limits when dealing with side effects.

After this lesson, you will be able to:

1. Explain the types `A`, `F<A>`, `F<F<A>>` and why they should not be confused.
2. Distinguish `map` from `flatMap` via the type of the transformation function.
3. Use `of` and `flatMap` to write pipelines for `Option`, `Result`, arrays, and `Task`.
4. Understand that `join` only removes **one layer of the same context type**, rather than arbitrarily stripping every wrapper.
5. Check the three Monad laws to reason about program refactoring.
6. Identify where side effects, errors, evaluation order, and data dependencies must be kept explicit.

## 1. What Does "Lifting a Value into a Context" Mean?

Let `F` be a context type. The notation `F<A>` denotes a value of type `A` represented or computed **according to the rules of `F`**:

| Context `F` | Example value | Meaning |
| --- | --- | --- |
| `Option` | `Some(5)` or `None` | Present or absent value |
| `Result` | `Ok(5)` or `Err("...")` | Success or error |
| `Array` | `[5, 7, 9]` | Zero, one, or multiple choices |
| `Task` | `() => Promise.resolve(5)` | Work that can produce a value when run |

An operation commonly called `of` or `pure` has the conceptual type:

\[
\operatorname{of}: A\rightarrow F<A>
\]

We can think of it as **placing an already-available value into the context's representation**. For example:

~~~ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> =>
  ({ tag: "some", value });

const none = <A>(): Option<A> =>
  ({ tag: "none" });

const ofOption = <A>(value: A): Option<A> =>
  some(value);

const ordinary = 12;
const wrapped = ofOption(ordinary);

console.assert(wrapped.tag === "some");
~~~

Here `ofOption(12)` represents `Some(12)`; it **does not** execute any computation with side effects. In other examples, `ofList(12)` could be `[12]`; `ofTask(12)` could be an unexecuted function that, when called, returns a Promise succeeding with `12`. They share the same conceptual name, yet each context has its own **way of constructing a value**.

### `of` Is Not Data Validation

Calling `ofOption(value)` does not automatically validate the value, read a database, or prove the value exists in the real world. It merely places an **already-existing value** into `Some`:

~~~ts
const one = ofOption(1);           // Some(1)
const missing = none<number>();    // None
const stillPresent = ofOption(undefined); // Some(undefined)

console.assert(one.tag === "some");
console.assert(missing.tag === "none");
console.assert(stillPresent.tag === "some");
~~~

In this example, `Some(undefined)` **differs** from `None`. If you want to treat `undefined` or `null` as absent, there must be a **conversion operation** with an explicit rule; `of` itself does not decide that.

In Haskell, `return` is another name for lifting a value into a Monad. **It does not mean "exit the function" like the `return` keyword in JavaScript/TypeScript.** In this lesson, we prefer the name `of` to avoid confusion.

## 2. `map`: Transforming the Value While Preserving the Wrapper

Given a context `F<A>` and an ordinary function `f: A → B`, `map` produces `F<B>`:

\[
\operatorname{map} : F<A> \rightarrow (A\rightarrow B)\rightarrow F<B>
\]

This is the defining operation of **Functor**. For `Option`:

~~~ts
function mapOption<A, B>(
  input: Option<A>,
  transform: (value: A) => B
): Option<B> {
  return input.tag === "some"
    ? some(transform(input.value))
    : none<B>();
}

const doubled = mapOption(some(6), (n) => n * 2);
const noResult = mapOption(none<number>(), (n) => n * 2);

console.assert(doubled.tag === "some" && doubled.value === 12);
console.assert(noResult.tag === "none");
~~~

The rule is cleanly separated:

- If we have `Some(a)`, the callback `f(a)` is invoked and its result is wrapped back into `Some(b)`.
- If it is `None`, the callback does not run and the result remains `None`.

When the callback returns an **ordinary value**, this is what we want. But what happens when the callback **itself returns an `Option`**?

## 3. When `map` Produces Two Layers of Context

Suppose we receive a user ID as a string. The first step tries to parse it into a valid ID; the second step looks up the user from an available list. **Both steps may fail to return a value**:

~~~ts
type User = Readonly<{
  id: number;
  displayName: string;
}>;

const users: readonly User[] = [
  { id: 1, displayName: "An" },
  { id: 2, displayName: "Bình" },
];

function parseUserId(raw: string): Option<number> {
  if (!/^[1-9]\d*$/.test(raw)) return none<number>();

  const id = Number(raw);
  return Number.isSafeInteger(id)
    ? some(id)
    : none<number>();
}

function findUserById(id: number): Option<User> {
  const user = users.find((candidate) => candidate.id === id);
  return user === undefined ? none<User>() : some(user);
}
~~~

If we only use `mapOption`:

~~~ts
const id = parseUserId("2"); // Option<number>

const nested: Option<Option<User>> =
  mapOption(id, findUserById);

console.assert(nested.tag === "some");
if (nested.tag === "some") {
  console.assert(nested.value.tag === "some");
}
~~~

`mapOption` keeps the outer `Option` layer, while `findUserById` returns an additional **inner `Option<User>`**. We receive `Option<Option<User>>`. For the string `"99"`, the result will be `Some(None)`; for an invalid string, the result will be `None`.

Those two cases could carry distinct meanings if the business logic **deliberately needed two levels of absence**. But here the requirement is simply: "If the ID is valid **and** the user is found, return the user; otherwise return `None`." We want:

\[
\operatorname{Option<User>}
\quad\text{instead of}\quad
\operatorname{Option<Option<User>>}
\]

This is the exact scenario `flatMap` solves. We do not need repetitive manual `tag` checks at each step.

## 4. `flatMap`: Chaining Computations in the Same Context

The `flatMap` operation, also called `bind`, typically has the type:

\[
\operatorname{flatMap} :
F<A>\rightarrow(A\rightarrow F<B>)\rightarrow F<B>
\]

The difference from `map` lies in the **type of the callback**:

| Operation | Callback receives `A` | Output type |
| --- | --- | --- |
| `map(fa, f)` | `f: A → B` | `F<B>` |
| `map(fa, g)` with `g: A → F<B>` | `g: A → F<B>` | `F<F<B>>` |
| `flatMap(fa, g)` | `g: A → F<B>` | `F<B>` |

With `Option`, the implementation is very concise:

~~~ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none<B>();
}

const found = flatMapOption(
  parseUserId("2"),
  findUserById
);

const notFound = flatMapOption(
  parseUserId("99"),
  findUserById
);

const invalid = flatMapOption(
  parseUserId("abc"),
  findUserById
);

console.assert(found.tag === "some");
console.assert(notFound.tag === "none");
console.assert(invalid.tag === "none");
~~~

Notable point: `flatMapOption` **does not wrap the result of `next(value)` again**. It directly returns the `Option<B>` created by `next`.

For `None`, `next` is not called. For `Some(a)`, `next(a)` returns an `Option<B>` and we use **that exact result**. This is how `flatMap` maintains a **single potentially absent pipeline** rather than creating nested `Option` layers at each step.

### Multiple Data-Dependent Steps

Suppose we must check that the user has a sufficiently long name:

~~~ts
function requireLongName(user: User): Option<User> {
  return user.displayName.length >= 3
    ? some(user)
    : none<User>();
}

function findEligibleUser(rawId: string): Option<User> {
  return flatMapOption(
    flatMapOption(parseUserId(rawId), findUserById),
    requireLongName
  );
}

console.assert(findEligibleUser("2").tag === "some");
console.assert(findEligibleUser("1").tag === "none");
console.assert(findEligibleUser("abc").tag === "none");
~~~

The order is: **parse ID → find user → check name**. The next step is only executed when the previous step has supplied a value. There is no need to use `!` for type assertions or rely on global variables.

Here `Option` only says "no result"; it does not store **the reason** which step failed. If you need to distinguish "malformed ID", "user not found", and "name too short", consider `Result` in a later section.

## 5. `join`/`flatten`: Seeing the "Unwrap One Layer" Mechanism Clearly

Another way to understand `flatMap` is as combining `map` with an operation that **merges two layers of the same context into one**. That operation is usually called `join`, `flatten`, or `μ`:

\[
\operatorname{join}:F<F<A>>\rightarrow F<A>
\]

For `Option`:

~~~ts
function flattenOption<A>(
  nested: Option<Option<A>>
): Option<A> {
  return nested.tag === "some"
    ? nested.value
    : none<A>();
}

console.assert(
  JSON.stringify(flattenOption(some(some(7)))) ===
  JSON.stringify(some(7))
);
console.assert(flattenOption(some(none<number>())).tag === "none");
console.assert(flattenOption(none<Option<number>>()).tag === "none");
~~~

We can build `flatMap` from `map` and `flatten`:

\[
\operatorname{flatMap}(fa,f)
=\operatorname{join}(\operatorname{map}(fa,f))
\]

~~~ts
function flatMapViaJoin<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>
): Option<B> {
  return flattenOption(mapOption(input, next));
}

const result = flatMapViaJoin(
  some(4),
  (n) => n > 0 ? some(n * 10) : none<number>()
);

console.assert(result.tag === "some" && result.value === 40);
~~~

Conversely, `flattenOption(nested)` can be defined via `flatMapOption(nested, identity)`, where `identity(x)=x`. Both statements are structurally equivalent:

~~~text
                  map(f)
Option<A> ───────────────────▶ Option<Option<B>>
      │                                  │
      │ flatMap(f)                       │ flatten
      ▼                                  ▼
  Option<B> ◀────────────────────── Option<B>
~~~

The diagram shows why `flatMap` keeps **one context level** when the callback returns the same `Option` type.

### Not Every Kind of Wrapper Can Be Merged Together

`join` does not mean "remove any arbitrary generic layer". For example:

- `Option<Option<User>>` can be merged with `flattenOption`.
- `Result<Result<User>>` can be merged with `flattenResult` of the **same Result context with compatible error rules**.
- `Option<Result<User>>` **cannot** be passed directly into `flattenOption`, because the inner layer is `Result`, not `Option`.
- `Task<Option<User>>` can be an **entirely intentional** result type: the task runs asynchronously, yet the user might not be found.

Two **different** layers usually carry two dimensions of meaning. Do not "flatten" by silently erasing error information, absence, or the presence of effects.

## 6. How Are `of` and `flatMap` Related?

A Monad is commonly described via two operations:

\[
\begin{aligned}
\operatorname{of} &: A\rightarrow F<A> \\
\operatorname{flatMap} &: F<A>\rightarrow(A\rightarrow F<B>)\rightarrow F<B>
\end{aligned}
\]

`of` creates a computation in context without introducing failure or unusual choices. `flatMap` allows chaining a context-returning step with the next step.

From these two operations, `map` can be constructed by the formula:

\[
\operatorname{map}(fa,f)
=\operatorname{flatMap}(fa,\lambda a.\operatorname{of}(f(a)))
\]

~~~ts
function mapOptionViaFlatMap<A, B>(
  input: Option<A>,
  transform: (value: A) => B
): Option<B> {
  return flatMapOption(
    input,
    (value) => ofOption(transform(value))
  );
}

const a = mapOption(some(5), (n) => n * 3);
const b = mapOptionViaFlatMap(some(5), (n) => n * 3);

console.assert(JSON.stringify(a) === JSON.stringify(b));
~~~

Therefore, **it is not that `flatMap` is "stronger" by doing everything better than `map`**. It simply has the ability to express **a callback returning that same context**. When a callback actually returns an ordinary `B`, `map` is the clearer and more concise way to write it.

### Common Confusion: Wrapping Too Much

If the callback already returns `Option<B>`, wrapping the result with an extra `ofOption` misses the target type:

~~~ts
const correct: Option<number> = flatMapOption(
  some(3),
  (n) => n > 0 ? some(n + 1) : none<number>()
);

const redundant: Option<Option<number>> = mapOption(
  some(3),
  (n) => n > 0 ? some(n + 1) : none<number>()
);

console.assert(correct.tag === "some");
console.assert(redundant.tag === "some");
~~~

`redundant` is not ill-typed; it just carries **two layers of Option**. If the application only needs to know success or absence across the entire pipeline, this nested form complicates reading, checking, and passing data.

**Rule of thumb:** before choosing `map` or `flatMap`, look at **the return type of the callback**, not just the function name or whether the callback has a `return` statement.

## 7. `Result`: Chaining Fallible Steps Without Stacking `Result`

`Option` is convenient when you only need to signify presence/absence. In many systems, we need an **informative error value**. Use `Result<A>` with a string error field:

~~~ts
type Result<A> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: string }>;

const ok = <A>(value: A): Result<A> =>
  ({ ok: true, value });

const err = <A>(error: string): Result<A> =>
  ({ ok: false, error });

function flatMapResult<A, B>(
  result: Result<A>,
  next: (value: A) => Result<B>
): Result<B> {
  return result.ok ? next(result.value) : result;
}
~~~

Let us design a pipeline that reads an item quantity and calculates the price:

~~~ts
function parseQuantity(raw: string): Result<number> {
  if (!/^[1-9]\d*$/.test(raw)) {
    return err<number>("Số lượng phải là số nguyên dương");
  }
  const quantity = Number(raw);
  return Number.isSafeInteger(quantity)
    ? ok(quantity)
    : err<number>("Số lượng vượt giới hạn an toàn");
}

function validateStock(quantity: number): Result<number> {
  return quantity <= 5
    ? ok(quantity)
    : err<number>("Không đủ hàng tồn");
}

function priceOrder(quantity: number): Result<bigint> {
  return ok(BigInt(quantity) * 12_000n);
}

function createQuote(rawQuantity: string): Result<bigint> {
  return flatMapResult(
    flatMapResult(parseQuantity(rawQuantity), validateStock),
    priceOrder
  );
}

console.assert(JSON.stringify(createQuote("0")) ===
  JSON.stringify(err<bigint>("Số lượng phải là số nguyên dương")));
console.assert(createQuote("8").ok === false);

const accepted = createQuote("3");
console.assert(accepted.ok && accepted.value === 36_000n);
~~~

In this example, `JSON.stringify` is used **only on the error result** containing a string and boolean; it does not directly support `bigint`. When checking success, we access `value` after narrowing the `ok` branch. In a real system, to serialize a result containing `bigint` to JSON, an explicit serialization rule such as converting to a string or formatting currency units is needed.

### Why Does `Result` Fit `flatMap`?

- `parseQuantity` can fail when input is malformed.
- `validateStock` can only run once a valid quantity exists.
- `priceOrder` should only run when the quantity has passed stock validation.

Each function returns **one `Result`**. `flatMapResult` chains them into **one final `Result<bigint>`** and passes errors through to the caller.

If `parseQuantity` returns an error, `validateStock` and `priceOrder` **are not called by this pipeline**. That is how a **fail-fast** flow driven by data dependency is expressed. However, this `Result` does not yet represent I/O errors, timeouts, or uncaught exceptions; those failure modes must be handled at an appropriate boundary.

### When Should You Not Use `flatMap` for All Checks?

If multiple fields of a form can be validated **independently**, users usually want to see **all errors** in a single submission. A `flatMapResult` chain will stop at the first error; an **Applicative Validation** type with an error-accumulating `ap` operation may fit better.

Monad excels at **step chains dependent on earlier results**. Applicative helps when **the structure of steps to run is known in advance** and you want to combine independent inputs. These two perspectives complement rather than exclude each other.

## 8. Arrays: `flatMap` Concatenates Result Sets

With lists, a callback can produce **zero, one, or many results per element**:

~~~ts
function flatMapList<A, B>(
  values: readonly A[],
  next: (value: A) => readonly B[]
): B[] {
  return values.flatMap((value) => [...next(value)]);
}

const words = ["functional", "programming"];

const characters = flatMapList(
  words,
  (word) => word.split("")
);

console.assert(characters.join("") === "functionalprogramming");
~~~

If we used `map`, we would get `string[][]`: a subarray of characters for each word. In contrast, `flatMapList` returns a flat array preserving the **order of each element's results**.

In JavaScript, `Array.prototype.flatMap` is likewise the combination of `map` with **flattening exactly one level** under array rules:

~~~ts
const numbers = [1, 2, 3];

const nested = numbers.map((n) => [n, n * 10]);
const flat = numbers.flatMap((n) => [n, n * 10]);

console.assert(JSON.stringify(nested) ===
  JSON.stringify([[1, 10], [2, 20], [3, 30]]));
console.assert(flat.join(",") === "1,10,2,20,3,30");
~~~

### The List Monad Represents Subsequent Choices

Suppose each group has multiple shirt sizes and each size has multiple colors:

~~~ts
const sizes = ["S", "M"];

const variants = flatMapList(
  sizes,
  (size) => ["đỏ", "xanh"].map(
    (color) => ({ size, color })
  )
);

console.assert(variants.length === 4);
console.assert(variants[0].size === "S");
console.assert(variants[3].color === "xanh");
~~~

Here `flatMap` creates **a combination of choices** from each step's results. If the next step needs to rely on the shirt size to decide which colors are allowed for sale, the callback can return different color lists depending on `size`.

Do not confuse flattening with arbitrary data removal: `flatMapList` only concatenates lists by one level. For multi-level heterogeneous arrays or deeper nesting, you must determine the **type and meaning** of each level rather than calling `flat(Infinity)` on everything.

## 9. `Task`: Same `flatMap` Rule, but with Execution Timing

In a program interacting with a network or database, we can describe **`Task<A>`** as an unexecuted function that returns a Promise when invoked:

~~~ts
type Task<A> = () => Promise<A>;

const ofTask = <A>(value: A): Task<A> =>
  () => Promise.resolve(value);

function mapTask<A, B>(
  task: Task<A>,
  transform: (value: A) => B
): Task<B> {
  return async () => transform(await task());
}

function flatMapTask<A, B>(
  task: Task<A>,
  next: (value: A) => Task<B>
): Task<B> {
  return async () => {
    const value = await task();
    return next(value)();
  };
}
~~~

`Task` here is a custom type, not a built-in JavaScript type. `ofTask` lifts a value into the context of **a task that will succeed with that value when executed**. `flatMapTask` takes a task, awaits its result, **uses the result to construct the next task**, and then runs the new task.

### Why Does `map` Easily Produce a `Task` Wrapping a `Task`?

~~~ts
const original: Task<number> = ofTask(5);

const nestedTask: Task<Task<number>> = mapTask(
  original,
  (value) => ofTask(value * 10)
);

const oneTask: Task<number> = flatMapTask(
  original,
  (value) => ofTask(value * 10)
);
~~~

`mapTask` keeps the outer `Task` layer while the callback returns an inner `Task`. When running `nestedTask()`, the received value is **another Task function**; to get the number, you must invoke that Task too. Conversely, `oneTask()` executes both steps according to their dependency and returns a Promise for the number `50`.

### Execution Trace: Describe First, Effects Later

~~~ts
const trace: string[] = [];

const loadUserId: Task<number> = async () => {
  trace.push("load user ID");
  return 7;
};

const loadUserName = (id: number): Task<string> =>
  async () => {
    trace.push("load name for " + id);
    return "Người dùng " + id;
  };

const userNameTask = flatMapTask(loadUserId, loadUserName);

console.assert(trace.length === 0); // No Task has been called yet.

async function demoTask(): Promise<void> {
  const name = await userNameTask();
  console.assert(name === "Người dùng 7");
  console.assert(trace.join("|") ===
    "load user ID|load name for 7");
}

void demoTask();
~~~

Creating `userNameTask` **does not start** `loadUserId`. Only when `userNameTask()` is called does the first task start; the second step depends on the ID, so it is only created and called after the ID has been received.

This differs from an **already-created Promise**: the executor of `new Promise(...)` runs immediately when the Promise is constructed; calling an `async` function also starts executing its body immediately up to the first suspending `await`. Using `Task = () => Promise<A>` helps **intentionally defer the start time**, but does not make the I/O inside pure.

### Not Every `flatMap` Is Concurrent

Because `next` receives the **output value** of the previous Task, `flatMapTask` above describes a **sequential data-dependent chain**. If two tasks are already determined independently, we can combine them in an **Applicative** style with an `ap` operation for Task and consider `Promise.all` to launch them together.

`Promise.all` can allow I/O tasks to overlap, but does not automatically run synchronous CPU computations across multiple cores. Furthermore, when one Promise fails, other work is not implicitly cancelled. These are **execution semantics**, not things inferred solely from the Monad type.

### Re-running a `Task` Is an Effectful Choice

A simple Task like in the example can be invoked multiple times:

~~~ts
let runCount = 0;

const countRuns: Task<number> = async () => {
  runCount += 1;
  return runCount;
};

async function checkRuns(): Promise<void> {
  console.assert(await countRuns() === 1);
  console.assert(await countRuns() === 2);
}

void checkRuns();
~~~

Chaining Tasks with `flatMap` **does not** guarantee exactly-once execution, safe retries, or idempotency. If a Task processes payments, sends emails, or writes data, a contract at the orchestration/storage layer is needed to manage errors, retries, cancellation, and duplicate prevention.

## 10. Nested Wrappers Are Not Always "Redundant"

A dangerous misconception is that "Monads always flatten every wrapper type." In reality:

\[
\operatorname{join}:F<F<A>>\rightarrow F<A>
\]

It only speaks of **two layers of the same context type `F`**. When the two layers differ, we usually **do not want to lose either meaning**.

### Example: `Task<Option<User>>`

An asynchronous query can succeed at the I/O level yet **find no user**. The following type expresses both dimensions accurately:

~~~ts
type Task<A> = () => Promise<A>;

declare const getUserFromDatabase:
  (id: number) => Promise<User | null>;

const lookupUserTask = (id: number): Task<Option<User>> =>
  async () => {
    const user = await getUserFromDatabase(id);
    return user === null ? none<User>() : some(user);
  };
~~~

`Task<Option<User>>` states that:

- Executing the Task can be affected by timing, network errors, or database failures.
- When the Task executes successfully, the **business result** can be `Some<User>` or `None`.

They are not two identical wrappers, so **`flattenOption` cannot be applied directly**. To continue work when a user exists, you can write an orchestration function handling both **Task** and **Option**, or use a context-combining model with explicit rules.

### Example: `Result<Option<A>>`

`Result<Option<A>>` can distinguish:

- `Err("Database unavailable")`: **system error**.
- `Ok(None)`: query succeeded, but **not found**.
- `Ok(Some(user))`: query succeeded and found a user.

If you force all three cases into a single `Option<A>`, you **lose system error details**. If you force them into `Result<A>`, you must choose a rule mapping `None` to a specific error or introduce another representation. That is a **business decision**, not a default feature of `join`.

### When Is a Nested Structure Intentional?

`Option<Option<A>>` can also have its own meaning—for example, one layer indicates "was the parameter submitted?", and the other indicates "if submitted, did the user pick a value or intentionally clear it?". In that case:

- Outer `None`: do not update the field.
- `Some(None)`: update to absent.
- `Some(Some(a))`: update to value `a`.

**Do not automatically call `flattenOption`** if the two levels are used to distinguish these three operations; merging them loses information. Determine the **data contract** before stripping wrapper layers.

## 11. The Three Monad Laws and Their Meaning

A Monad is not merely a type with two functions `of` and `flatMap` that look reasonable. A proper Monad implementation must also satisfy **three fundamental laws**, with an equivalence scope defined appropriately for the context.

### 11.1. Left Identity

\[
\operatorname{flatMap}(\operatorname{of}(a), f) \equiv f(a)
\]

If we simply lift `a` into the context via `of` and chain `f`, the result must be equivalent to calling `f(a)` directly. `of` must not add behavior that alters the meaning of the next step.

### 11.2. Right Identity

\[
\operatorname{flatMap}(m,\operatorname{of}) \equiv m
\]

If the next step merely **re-wraps the same value**, that chain must not alter the meaning of the initial computation. This is why `of` is viewed as the identity element of Monadic chaining.

### 11.3. Associativity

\[
\operatorname{flatMap}(
  \operatorname{flatMap}(m,f),g
)
\equiv
\operatorname{flatMap}(
  m,\lambda x.\operatorname{flatMap}(f(x),g)
)
\]

This law allows **changing the grouping** of a dependent computation chain while preserving its meaning: perform `m`, then `f`, then `g`, regardless of how the two `flatMap` calls are grouped.

Important: **associativity does not mean commutativity**. The law does not say you can swap the order of `f` and `g`, or arbitrarily run dependent computations in parallel.

### Illustrating Law Checks with `Option`

~~~ts
const f = (n: number): Option<number> =>
  n > 0 ? some(n + 1) : none<number>();

const g = (n: number): Option<string> =>
  some("Giá trị: " + n);

const m: Option<number> = some(3);

// Left identity
const leftIdentity = flatMapOption(ofOption(3), f);
const direct = f(3);

// Right identity
const rightIdentity = flatMapOption(m, ofOption);

// Associativity
const groupedLeft = flatMapOption(flatMapOption(m, f), g);
const groupedRight = flatMapOption(
  m,
  (value) => flatMapOption(f(value), g)
);

console.assert(JSON.stringify(leftIdentity) === JSON.stringify(direct));
console.assert(JSON.stringify(rightIdentity) === JSON.stringify(m));
console.assert(JSON.stringify(groupedLeft) === JSON.stringify(groupedRight));
~~~

This is a **check on concrete examples**, not a proof for all values. `JSON.stringify` is used here only to compare small `Option` objects containing simple JSON values; it is not a general equivalence comparison for functions, `undefined`, `bigint`, cycles, or effectful state.

### How Do the Laws Help Refactoring?

Suppose a data-processing pipeline has three steps:

~~~ts
const step1 = (n: number): Option<number> =>
  n > 0 ? some(n) : none<number>();

const step2 = (n: number): Option<number> =>
  n < 10 ? some(n * 2) : none<number>();

const step3 = (n: number): Option<string> =>
  some("Số: " + n);

const pipeline = (input: Option<number>): Option<string> =>
  flatMapOption(
    flatMapOption(
      flatMapOption(input, step1),
      step2
    ),
    step3
  );
~~~

Thanks to the associativity law, we can **encapsulate a group of steps** into a new function without changing the semantics for pure `Option`. This is the foundation of **composability**.

For `Task` or effectful contexts, we must also consider **the kind of equivalence** guaranteed by the library: final value, errors, start timing, call count, ordering, and resource cleanup. A transformation valid under a pure Monad model does not automatically prove that all scheduling choices and runtime optimizations are effect-equivalent.

## 12. Monad, Functor, and Applicative: Choosing the Right Operation

A typical Monad can also provide consistent Functor and Applicative operations, yet the three levels of abstraction serve three distinct needs:

| Need | Operation | Typical callback type |
| --- | --- | --- |
| Transform a value already inside `F` | `map` | `A → B` |
| Combine `F<A>`, `F<B>` when steps are already determined | `ap`, `liftA2` | Wrapped function or multi-parameter function |
| Next step needs the **actual value** of the previous step to choose a new computation | `flatMap` | `A → F<B>` |
| Merge two layers of the **same context** | `join`, `flatten` | `F<F<A>> → F<A>` |
| Lift an existing value into context | `of`, `pure`, `return` | `A → F<A>` |

Consider a sales system problem:

- `map`: already have `Option<Price>`, only want to convert from cents to a pure display representation.
- `ap`: have independent `Validation<Product>` and `Validation<Quantity>`, want to combine errors to create a line item.
- `flatMap`: only after loading the customer do we know `region` to select which tax table lookup step to run.
- `of`: finished computing a pure value, want to return success in a `Result`.
- `join`: a process currently yields `Option<Option<A>>` and **the two levels have no separate meaning**, needing a single `Option<A>`.

### A Chain of `map` and `flatMap` Can Be Mixed

Suppose after finding a user, we only want to retrieve their name:

~~~ts
const userName = mapOption(
  flatMapOption(parseUserId("2"), findUserById),
  (user) => user.displayName
);

console.assert(userName.tag === "some");
if (userName.tag === "some") {
  console.assert(userName.value === "Bình");
}
~~~

Choose `flatMapOption` for the **potentially absent lookup** step, then `mapOption` for the **ordinary property extraction** step. This is usually the clearest usage: each operation reflects the exact **result type** of the next step.

## 13. Common Mistakes When "Removing Wrapper Layers"

### Mistake 1 — Using `map` for a Callback Returning the Same Context

~~~ts
const nested: Option<Option<number>> =
  mapOption(some(3), (n) => some(n + 1));

const flat: Option<number> =
  flatMapOption(some(3), (n) => some(n + 1));
~~~

If you only need a single present/absent state, use `flatMap`. If the two layers represent two independent decisions, keeping the nested structure may actually be right.

### Mistake 2 — Using `flatMap` for a Function Returning a Bare Value

~~~ts
const correct: Option<number> =
  mapOption(some(3), (n) => n + 1);

const unnecessarilyWrapped: Option<number> =
  flatMapOption(some(3), (n) => ofOption(n + 1));
~~~

Both expressions may be equivalent under pure Monad laws, yet the first **expresses intent more clearly**. An increment function is not a computation returning an extra context.

### Mistake 3 — Losing Information Across Two Different Layer Types

`Result<Option<A>>` is not synonymous with `Option<A>`. If you remove `Result`, you must decide how success/failure errors are handled. If you remove `Option`, you must decide how missing data is interpreted. You cannot invent a generic `flatten` that bypasses those questions.

### Mistake 4 — Confusing a `Promise` with an Unstarted `Task`

~~~ts
const events: string[] = [];

const eagerPromise = new Promise<number>((resolve) => {
  events.push("executor");
  resolve(1);
});

console.assert(events.join(",") === "executor");

const delayedTask: Task<number> = () => {
  events.push("task");
  return Promise.resolve(2);
};

console.assert(events.join(",") === "executor");
void delayedTask(); // Only now is "task" recorded.
~~~

An already-created Promise is no longer an "unstarted" description; the executor code has already been invoked. Moreover, **JavaScript Promises automatically assimilate nested Promises/thenables upon resolution**, so do not assume `Promise<Promise<T>>` is preserved as a two-layer value at runtime. When illustrating **a Task containing another Task**, the function type `Task<Task<T>>` above is clearer.

### Mistake 5 — Assuming `flatMap` Automatically Guarantees Purity

~~~ts
let counter = 0;

const nextNumber = (n: number): Option<number> => {
  counter += 1;
  return some(n + counter);
};

const a = flatMapOption(some(3), nextNumber);
const b = flatMapOption(some(3), nextNumber);

console.assert(a.tag === "some" && a.value === 4);
console.assert(b.tag === "some" && b.value === 5);
~~~

`flatMapOption` itself does not write to `counter`, but the callback has a side effect causing two calls with identical arguments to return different results. **A method name does not automatically turn a callback into a pure function.**

An effect library can organize effects in a controlled way using a Monad; that is different from claiming every computation inside a Monad is pure or can be arbitrarily reordered.

## 14. Practice Exercises

These exercises use the `Option`, `Result`, `Task` definitions and functions from this lesson. Predict the **return type** yourself before running code, and check success, absence, and error cases.

### Exercise 1 — Predicting the Number of Wrapper Layers

Given `f: number → Option<string>`, determine the types of:

~~~ts
const a = mapOption(some(5), f);
const b = flatMapOption(some(5), f);
const c = mapOption(none<number>(), f);
~~~

State the types of `a`, `b`, and `c`. Explain why `a` gains an extra `Option` layer while `b` keeps one layer. Does `c` call `f`?

### Exercise 2 — Using `flatMap` to Look Up a User

From `parseUserId` and `findUserById`, write `getDisplayName(raw): Option<string>`. Use `flatMap` for the user lookup step, then `map` to extract `displayName`. Test the three inputs `"2"`, `"99"`, and `"abc"`. Explain why `Option<Option<string>>` is not needed.

### Exercise 3 — Implementing `flatten` Yourself

Write `flattenResult<A>(input: Result<Result<A>>): Result<A>` for the `Result` type in this lesson. Test three cases: `Ok(Ok(3))`, `Ok(Err("x"))`, and `Err("y")`. Explain why both of the latter failure cases are represented by **a single `Result<A>`**.

### Exercise 4 — Chaining a Validation Workflow

Write a pipeline that takes a product price from a string, checks for a non-negative integer, checks a discount policy, and returns the payable amount. Each step returns `Result<bigint>`. Use `flatMapResult` to ensure subsequent steps do not run when an earlier step fails. State the currency unit clearly and how oversized values are handled.

### Exercise 5 — Arrays and Multiple Choices

Given `sizes = ["S", "M"]` and a function returning allowed colors:

~~~ts
const colorsFor = (size: string): readonly string[] =>
  size === "S" ? ["đỏ", "xanh"] : ["đen"];
~~~

Use `flatMapList` to generate `{ size, color }` pairs. Predict how many elements there will be. Compare with using `map` and explain the difference in array nesting levels.

### Exercise 6 — Checking the Three Laws

With `Option`, pick a value `m = some(4)`, a `none` value, and functions `f`/`g` returning `Option`. Check left identity, right identity, and associativity. Also test the case where `f` returns `None`. Explain why a few tests cannot substitute for a general proof.

### Exercise 7 — An Intentional Wrapper Layer

Design a profile-update data type for the `nickname` field: *do not update*, *clear nickname*, and *set new nickname*. You may use `Option<Option<string>>`. Explain which two operations applying `flattenOption` here would conflate.

### Exercise 8 — Task and Effect Ordering

Create two Tasks: the first loads `userId`, the second loads the list of orders for that ID. Use `flatMapTask` to combine them. Record a trace when each Task starts running; verify that before calling the combined Task no effect has occurred. Then invoke the combined Task twice and point out why data might be fetched twice; suggest where caching, retries, or idempotency should be managed.

## Key Takeaways

**`of` lifts a plain value into a context; `map` transforms the inner value and keeps the wrapper; `flatMap` chains a computation returning that same context without creating redundant wrapper layers; `join` merges one layer of `F<F<A>>` into `F<A>`.** This is the fundamental set of ideas enabling Monads to express **data-dependent** computation steps under a unified contract.

With `Option`, we chain potentially absent steps; with `Result`, we forward errors; with lists, we concatenate multiple choices; with `Task`, we describe the next task based on the result of the previous one. The three **Monad laws** allow changing how steps are grouped while preserving meaning in an appropriate model. When applying them in real software, do not automatically remove wrappers that carry **distinct business meanings**, and do not mistake composability for effects being safely skippable, parallelizable, or safely repeatable.
