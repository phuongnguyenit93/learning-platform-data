# Distinguishing Monads from Asynchrony, Side Effects, and Specific Type Classes

In functional programming, **Monad** frequently appears alongside **Promise**, **I/O**, **error handling**, **optional values**, and **asynchrony**. Because of these practical examples, learners easily draw wrong conclusions: "Monad is a way to run async," "Monad is a side-effect wrapper," or "Monad is a special class." Those statements describe only a few applications, **not the definition of Monad**.

At the language-model level, a Monad is **a structure with an operation for lifting a value into a context and an operation for chaining computation steps that return the same kind of context**, obeying consistent laws. This idea applies to **completely synchronous and pure** computations such as `Option`, `Result`, and `List`; it can also be used to organize **asynchronous or side-effectful** computations when an appropriate context type is chosen.

This lesson belongs to the **Monad** chapter of the **FUNCTIONAL_PROGRAMMING** module, connecting the topics of pure functions, immutable data, higher-order functions, composition, and reasoning about side effects. The focus is **distinguishing abstract essence from concrete implementations**, helping you choose the right tool in software design.

## Learning Objectives

After this lesson, you will be able to:

1. State Monad in terms of the **type pattern `M<A>`**, two operations **`pure`/`of`** and **`flatMap`/`bind`**, and the three Monad laws.
2. Demonstrate by example that **`Option`**, **`Result`**, and **`Array`** can chain via `flatMap` **without needing asynchrony or I/O**.
3. Distinguish Monad from **Promise, `async/await`, side effects, and a specific class or interface**.
4. Explain the difference between **a value representing work** and **when the work actually runs**.
5. Distinguish the needs for **`map`**, **`Applicative`/`map2`**, and **`flatMap`**, especially when the next step depends on the previous step's value.
6. Recognize limitations around exceptions, memory, side-effect ordering, and testing laws in TypeScript.

## 1. Three Common Misconceptions and Corrections

| Misconception | Why is it easy to confuse? | Accurate understanding |
| --- | --- | --- |
| **Monad is asynchrony** | Promises have `then`, which can chain async work | `Option`, `Result`, and `Array` can all be **synchronous** Monads |
| **Monad is side effects** | Some `IO`/`Task` models use Monads to organize I/O | Monad describes **how to compose contextual computations**; it does not inherently create, prevent, or handle all side effects |
| **Monad is a class** | Some libraries name classes `Maybe`, `IO`, `Task`, or `Monad` | Monad is a **contract of operations and laws**, implementable with pure functions, sum types, or classes |

A short way to remember:

> **Monad answers "how do we chain steps where each step also carries a context?"**, and does not automatically answer "which thread does it run on?", "does it send HTTP?", or "which class must it inherit?".

Questions about **evaluation timing**, **I/O**, **scheduling**, **resource management**, and **concurrency** are separate concerns, even though they may appear in the same program that uses Monads.

## 2. Minimal Structure: `pure` and `flatMap`

Suppose **`M<A>`** is a context type containing or representing a result of type `A`:

- **`pure` / `of`** takes `A` and lifts it into context `M<A>`.
- **`flatMap` / `bind`** takes `M<A>` and a function **`A → M<B>`**, returning `M<B>`.

~~~text
pure    : A -> M<A>

flatMap : M<A> -> (A -> M<B>) -> M<B>
~~~

Parameter order can differ across libraries, yet the core meaning is the same. For instance, in TypeScript we can write a function **`flatMapOption(input, next)`**, whereas an object-oriented API might write **`input.flatMap(next)`**.

### 2.1. Why Do We Need `flatMap` Instead of Only `map`?

**`Functor.map`** takes a function `A → B`:

~~~text
map : M<A> -> (A -> B) -> M<B>
~~~

If the next step **can also fail, lack data, or produce multiple results**, the callback returns **`M<B>`**, not `B`. Ordinary `map` keeps that result **inside** the original context:

~~~text
map(M<A>, A -> M<B>)     = M<M<B>>
flatMap(M<A>, A -> M<B>) = M<B>
~~~

`flatMap` both **runs the next step according to the context's rules** and avoids creating an unnecessary nested layer **`M<M<B>>`**. It does not mean "flatten any arbitrary data type": the result must follow the rules of **that exact context kind `M`**.

### 2.2. Why Is It Called "Dependent Chaining"?

~~~text
M<A>
  |
  | flatMap(next)
  v
A --next--> M<B>
             |
             v
            M<B>
~~~

We often **do not know the specific next step** until we have the value `A`. For example, from a valid country code, choose the matching shipping policy; from a found user ID, construct the query to fetch that user's orders.

Yet "chaining" here means **dependency between steps**, not necessarily "running asynchronously" or "running sequentially on an OS thread." How execution happens depends on type `M` and the implementation of `flatMap`.

### 2.3. Monad Is a Structure with Laws, Not Just Matching Signatures

A pair of functions with the right types **is not enough** to form a Monad. They must also satisfy three laws:

1. **Left identity:** `flatMap(pure(a), f) = f(a)`.
2. **Right identity:** `flatMap(ma, pure) = ma`.
3. **Associativity:** `flatMap(flatMap(ma, f), g) = flatMap(ma, a => flatMap(f(a), g))`.

The equalities hold under the **context's semantics / observable equivalence**, not requiring every implementation to return the same memory reference. The laws are analyzed with concrete examples in Section 8.

## 3. `Option`: A Completely Synchronous Monad

**`Option<A>`** expresses having a value (**`Some`**) or having no value (**`None`**). No Promises, network, threads, or I/O are needed to use `Option`.

### 3.1. Implementing `Option`, `pure`, and `flatMap`

~~~ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const none: Option<never> = { tag: "none" };

function some<A>(value: A): Option<A> {
  return { tag: "some", value };
}

function pureOption<A>(value: A): Option<A> {
  return some(value);
}

function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>,
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none;
}

function mapOption<A, B>(
  input: Option<A>,
  transform: (value: A) => B,
): Option<B> {
  return flatMapOption(input, value => some(transform(value)));
}
~~~

**`None`** prevents `next` from running; **`Some(a)`** passes `a` into `next` to obtain a new `Option`. Every computation here can be a synchronous pure function.

### 3.2. A Data-Dependent Workflow Without Async

Suppose only positive integer quantities are allowed, and only quantities not exceeding stock are accepted:

~~~ts
function parseQuantity(raw: string): Option<number> {
  if (!/^[1-9]\d*$/.test(raw)) return none;

  const quantity = Number(raw);
  return Number.isSafeInteger(quantity)
    ? some(quantity)
    : none;
}

function withinStock(
  quantity: number,
  stock: number,
): Option<number> {
  return quantity <= stock ? some(quantity) : none;
}

const quantity = flatMapOption(
  parseQuantity("3"),
  q => withinStock(q, 5),
); // Some(3)

const tooMany = flatMapOption(
  parseQuantity("8"),
  q => withinStock(q, 5),
); // None

const invalid = flatMapOption(
  parseQuantity("abc"),
  q => withinStock(q, 5),
); // None, does not call withinStock
~~~

**`withinStock`** needs the parsed **`q`** to decide whether to produce `Some` or `None`. This is a **value-dependent** computation, yet still completely **synchronous**.

~~~text
parseQuantity("3")  --> Some(3)
                          |
                          v
                     withinStock(3, 5)
                          |
                          v
                        Some(3)

parseQuantity("abc") --> None --> skip withinStock
~~~

### 3.3. What Happens If `map` Is Used?

~~~ts
const nested = mapOption(
  parseQuantity("3"),
  q => withinStock(q, 5),
);
// Option<Option<number>> = Some(Some(3))

const chained = flatMapOption(
  parseQuantity("3"),
  q => withinStock(q, 5),
);
// Option<number> = Some(3)
~~~

`map` fits when the callback returns **`number`**, **`string`**, or an ordinary value. `flatMap` fits when the callback returns **`Option<number>`**, because the next step itself can also lose the value.

**First conclusion:** we already have a working Monad with zero asynchronous operations or side effects.

## 4. `Result`: A Monad for Chaining Fallible Steps

**`Result<E, A>`** represents a computation returning **`Ok(A)`** or **`Err(E)`**. It preserves **failure details**, whereas `Option` only indicates no result.

~~~ts
type Result<E, A> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

function ok<A>(value: A): Result<never, A> {
  return { tag: "ok", value };
}

function err<E>(error: E): Result<E, never> {
  return { tag: "err", error };
}

function flatMapResult<E, A, B>(
  input: Result<E, A>,
  next: (value: A) => Result<E, B>,
): Result<E, B> {
  return input.tag === "ok"
    ? next(input.value)
    : input;
}

function mapResult<E, A, B>(
  input: Result<E, A>,
  transform: (value: A) => B,
): Result<E, B> {
  return flatMapResult(input, value => ok(transform(value)));
}
~~~

### 4.1. Chaining Validation with `flatMap`

~~~ts
function readQuantity(raw: string): Result<string, number> {
  if (!/^[1-9]\d*$/.test(raw)) {
    return err("Số lượng phải là số nguyên dương");
  }

  const quantity = Number(raw);
  return Number.isSafeInteger(quantity)
    ? ok(quantity)
    : err("Số lượng vượt miền số nguyên an toàn");
}

function checkStock(
  quantity: number,
  stock: number,
): Result<string, number> {
  return quantity <= stock
    ? ok(quantity)
    : err("Không đủ tồn kho");
}

const validOrder = flatMapResult(
  readQuantity("3"),
  q => checkStock(q, 5),
); // Ok(3)

const outOfStock = flatMapResult(
  readQuantity("8"),
  q => checkStock(q, 5),
); // Err("Không đủ tồn kho")

const badInput = flatMapResult(
  readQuantity("abc"),
  q => checkStock(q, 5),
); // Err("Số lượng phải là số nguyên dương")
~~~

When `readQuantity` returns `Err`, `checkStock` **is not called**. When `readQuantity` returns `Ok(q)`, `checkStock` receives that exact `q` and can **return a new `Err`**. We are composing fallible computations, not orchestrating asynchrony.

### 4.2. `Result` Does Not Automatically Catch Every Exception

~~~ts
const result: Result<string, number> = ok(10);

// If the callback throws, flatMapResult above does not automatically turn it into Err:
// flatMapResult(result, () => {
//   throw new Error("Lỗi ngoài dự kiến");
// });
~~~

`Result` is **a value representing one of two branches**. It is not an all-catching `try/catch` mechanism. To convert exceptions into `Err`, you need an intentional handling step at the API boundary. Do not swallow programming bugs and turn all of them into "business errors."

Type `E` in the example is held fixed to keep the code easy to follow. When multiple steps return different error types, you can build a unified error type or use a library that combines error types; the essence of Monad does not require `E` to be `string`.

**Second conclusion:** error handling can use Monads, yet Monad **is not synonymous** with "all errors are caught" or "all errors are collected."

## 5. `Array`: A Monad with Multi-Choice Semantics, Not I/O

Arrays do not only support `map`; JavaScript also has **`Array.prototype.flatMap`**:

~~~ts
const choices = [1, 2];

const nested = choices.map(n => [n, n * 10]);
// [[1, 10], [2, 20]]

const flattened = choices.flatMap(n => [n, n * 10]);
// [1, 10, 2, 20]
~~~

For `Array`, `flatMap` applies a function **`A → Array<B>`** to each element and concatenates the resulting lists in order. If a branch returns an empty array, that branch contributes no results.

~~~ts
type Color = "Đỏ" | "Xanh";
type Size = "S" | "M";

const colors: readonly Color[] = ["Đỏ", "Xanh"];
const sizes: readonly Size[] = ["S", "M"];

const variants = colors.flatMap(color =>
  sizes.map(size => ({ color, size })),
);

console.log(variants);
// [
//   { color: "Đỏ", size: "S" },
//   { color: "Đỏ", size: "M" },
//   { color: "Xanh", size: "S" },
//   { color: "Xanh", size: "M" }
// ]
~~~

This is a *nondeterministic choice* model in the algebraic sense: one input can lead to multiple results. There is no network, waiting time, or mandatory state mutation in the definition.

**`pure` for `List`/`Array`** is typically a function creating a single-element list: **`x → [x]`**. With `Array.flatMap` and this `pure`, the Monad laws hold on **finite lists with sequential semantics**, when callbacks are pure and results are compared by value.

Worth noting: if `M` and `N` have many elements, generating all pairs can produce **`M × N`** results, consuming CPU and memory. An operation being a lawful Monad does not automatically guarantee the implementation has acceptable cost.

**Third conclusion:** Monads can also model **multiple results**, completely unrelated to asynchrony or error handling.

## 6. `Promise` and `async/await`: A Familiar Application, Not the Definition

In JavaScript, `Promise` has an operation close to the `flatMap` idea: **`then`** accepts a callback that can return either an ordinary value or a Promise/thenable, and returns a Promise "flattened" according to Promise resolution rules.

~~~ts
const value = Promise.resolve(3);

const transformed = value.then(n => n * 2);
// Promise<number>, resolves to 6.

const dependent = value.then(n => Promise.resolve(n + 5));
// Still Promise<number>, not Promise<Promise<number>>.
~~~

The following code also expresses obtaining the first step's result and using it to build the next step:

~~~ts
async function calculate(): Promise<string> {
  const quantity = await Promise.resolve(3);
  const price = await Promise.resolve(quantity * 80);
  return "Tổng: " + price;
}
~~~

Intuitively, **`then`** and **`await`** help chain dependent computations. However, details of real Promises must be carefully distinguished from a pure mathematical Monad.

### 6.1. `Promise` Is Not Always Lazy

~~~ts
function startRequest(): Promise<Response> {
  return fetch("/api/items");
}

const started = startRequest();
// fetch was already called on the line above.

const later = () => startRequest();
// fetch is not called until later() executes.
~~~

A `Promise` being **pending** does not mean work **has not started**. The `Promise` constructor runs its executor synchronously; calling `fetch` usually initiates the request immediately; an `async` function body also begins executing when called. Therefore, **`Promise` ≠ lazy computation**.

### 6.2. `async` Is a Scheduling Issue, Not a Monad Law

~~~text
Promise:
  describes the pending/fulfilled/rejected state of a result.

Monad:
  describes pure + flatMap structure and composition laws.

async/await functions:
  provide syntax for awaiting and chaining asynchronous tasks.
~~~

A program can use the `Option` Monad without `async`; it can use `async/await` without ever mentioning Monad; or it can use a `Task`-style abstraction with Monad operations to organize asynchronous workflows.

### 6.3. `Promise` Has Specific Semantics and Requires Caution with "Laws"

**`Promise.resolve`** and **`then`** evoke intuition for `pure` and `flatMap`, yet JavaScript Promises also have specific traits: **thenable assimilation**, scheduling callbacks via microtasks, rejection states, automatically converting thrown callback errors into rejections, and **not cancelling work automatically** when an outer Promise fails.

Hence, one should not take **reference equality** or **log ordering / execution timing** as direct measures of a Monad equality on `Promise`. When stating laws, you must specify the **observable equivalence relation** and scope of callbacks/behaviors considered. Promise examples are useful intuition tools, **not proof that arbitrary Promise code automatically satisfies all laws**.

## 7. Monad Is Not Side Effects: Distinguishing Values and Actions

A **side effect** is an observable change or interaction outside the return value, such as writing files, sending HTTP requests, updating shared variables, logging, or reading the clock. **Monad is not synonymous with any of these behaviors**.

### 7.1. A Pure Monad Can Have Zero Side Effects

~~~ts
const safe = flatMapOption(
  some(4),
  n => some(n * n),
);
// Some(16), mutates nothing outside.
~~~

There is no basis to call the computation above I/O or async. `Option` merely holds presence/absence rules for data.

### 7.2. Having a Monad Does Not Guarantee Callbacks Are Pure

~~~ts
const messages: string[] = [];

const unsafe = flatMapOption(
  some(4),
  n => {
    messages.push("Đã xử lý " + n);
    return some(n * n);
  },
);

console.log(messages); // ["Đã xử lý 4"]
~~~

An `Option`-typed result still appears, yet the callback had a side effect. TypeScript's type system here **does not forbid** pushing to an external array. If you later reorder or regroup computations based on algebraic laws while ignoring side effects, you can alter program behavior.

Monad **does not "purify" an effectful function** merely by wrapping it in `Some` or `Ok`. Purity and how side effects are expressed are separate design decisions.

### 7.3. `Task`/`IO` Represents an Action as a Value

A useful functional-style technique is **describing an action first, executing it later**. For example, we can use a simple `Task` type as a parameterless function returning a `Promise`:

~~~ts
type Task<A> = () => Promise<A>;

function pureTask<A>(value: A): Task<A> {
  return () => Promise.resolve(value);
}

function flatMapTask<A, B>(
  task: Task<A>,
  next: (value: A) => Task<B>,
): Task<B> {
  return async () => {
    const value = await task();
    return next(value)();
  };
}

const calculateLater = flatMapTask(
  pureTask(3),
  n => pureTask(n * 10),
);

// Creating calculateLater does not execute the Task bodies yet.
// const result = await calculateLater(); // Result 30.
~~~

This is a minimal model, not a built-in JavaScript `Task` type. The deferral mechanism is **the function `() => Promise<A>`**; Monad gives us a way to **compose task-producing functions** without launching them immediately at the description site.

### 7.4. Putting I/O into `Task`

~~~ts
function fetchText(url: string): Task<string> {
  return async () => {
    const response = await fetch(url);
    if (!response.ok) throw new Error("HTTP thất bại");
    return response.text();
  };
}

const source: Task<string> = fetchText("/api/report");

const reportLength: Task<number> = flatMapTask(
  source,
  text => pureTask(text.length),
);

// Creating source and reportLength does not call fetch yet.
// const length = await reportLength(); // Calling it starts the request.
~~~

This `Task` can be **called multiple times**, triggering **multiple network requests**. It does not automatically guarantee caching, retries, cancellation, or *exactly once* execution. Those policies must be designed separately. Instead of assuming "Monad manages all side effects," specify the **concrete context** and **execution contract**.

In languages with rich effect systems, an `IO` value may represent an action using a dedicated data structure or special runtime mechanism. That **does not turn the definition of Monad into "I/O"**; it is simply one application of Monads to organize effectful computations.

## 8. What Do the Monad Laws Allow Us to Reason About?

Monad laws are not just for memorizing terminology. They let us **regroup and eliminate redundant `pure` steps** when the computations involved obey the contract.

### 8.1. Left Identity

~~~text
flatMap(pure(a), f) = f(a)
~~~

If we lift `a` into context and immediately pass it into `f`, the result is equivalent to calling `f(a)` directly.

~~~ts
const f = (n: number): Option<number> =>
  n > 0 ? some(n + 1) : none;

const left = flatMapOption(pureOption(3), f);
const right = f(3);
// Both are Some(4).
~~~

### 8.2. Right Identity

~~~text
flatMap(ma, pure) = ma
~~~

If we take a value in context and put it back into the same context without transforming it, the original meaning is preserved.

~~~ts
const original: Option<number> = some(3);
const roundTrip = flatMapOption(original, pureOption);
// Both are Some(3) by value.
~~~

For object types, **`roundTrip === original`** is not the general standard: an implementation may create a new wrapper that remains data-equivalent.

### 8.3. Associativity

~~~text
flatMap(flatMap(ma, f), g)
  =
flatMap(ma, a => flatMap(f(a), g))
~~~

This law allows changing **how chained calls are grouped**; it does not mean we can swap the order of `f` and `g`.

~~~ts
const g = (n: number): Option<string> =>
  n % 2 === 0 ? some("Số chẵn " + n) : none;

const start: Option<number> = some(3);

const leftGrouped = flatMapOption(
  flatMapOption(start, f),
  g,
);

const rightGrouped = flatMapOption(
  start,
  n => flatMapOption(f(n), g),
);

// Both are Some("Số chẵn 4").
~~~

The key condition is that `f` and `g` have **matching types** and the Monad operations satisfy the laws. When callbacks have side effects or depend on mutable state, comparing only return values **is not enough** to conclude two programs are equivalent in all contexts.

### 8.4. A Small Test for `Option`

~~~ts
function sameOption<A>(
  left: Option<A>,
  right: Option<A>,
  equals: (a: A, b: A) => boolean,
): boolean {
  if (left.tag !== right.tag) return false;
  if (left.tag === "none") return true;
  return equals(left.value, (right as { tag: "some"; value: A }).value);
}

const numberEq = (a: number, b: number): boolean => a === b;

console.assert(
  sameOption(
    flatMapOption(pureOption(3), f),
    f(3),
    numberEq,
  ),
);

console.assert(
  sameOption(
    flatMapOption(some(3), pureOption),
    some(3),
    numberEq,
  ),
);
~~~

This is only **testing on a few sample values**; it is not a proof for all inputs. You must also test `None`, `Some(0)`, boundary values, and diverse `f`/`g` functions. Property-based testing libraries can generate many datasets, yet can only assist in finding counterexamples; combining them with reasoning from type definitions and operations remains essential.

**Monad differs from Monoid**: Monad has laws about **`pure`/`flatMap` on a contextual type**, whereas Monoid has a binary operation combining two values in the same domain with an identity element. Both have an "associativity" law in mathematical naming, yet **the objects being combined and operation signatures differ**.

## 9. Monad Is Not Necessarily a Class or Framework

In some languages, Monad is expressed via a **type class** or abstract interface on parameterized types. In TypeScript libraries, you might see **`class Maybe`**, **`class IO`**, or an object holding **`of`**, **`map`**, **`chain`** functions. However, those details are **API implementation styles**, not the essence of the definition.

### 9.1. No `class` Needed to Have a Monad

All of `Option` in Section 3 was implemented with:

- A TypeScript **discriminated union**.
- A value constructor **`some`**.
- A function **`flatMapOption`**.

No `class` keyword, no inheritance, no mandatory special object. The Monad relationship comes from the **types and laws of the operations**.

### 9.2. Having a `class` Does Not Guarantee a Monad

~~~ts
class Box<A> {
  constructor(readonly value: A) {}

  map<B>(f: (a: A) => B): Box<B> {
    return new Box(f(this.value));
  }
}
~~~

`Box` currently declares only **`map`**, so it only shows Functor-like capability; the mere existence of `class Box` **does not give us a full Monad**. To regard `Box` as a Monad, we need an operation lifting a value into `Box` and a suitable `flatMap`, along with satisfying the laws.

Conversely, merely adding a method named **`flatMap`** is not enough either: an implementation might silently drop values, evaluate callbacks multiple times, or break identity/associativity laws.

### 9.3. Why Is It Hard to Write a Generic `Monad` Interface in TypeScript?

Monad abstracts over a **parameterized type `M<A>`**, rather than just one concrete data type `A`. TypeScript lacks direct **higher-kinded types** syntax like some other typed languages, so writing a completely generic interface for `M<A>` is not straightforward.

This leads to several library styles:

- APIs with **per-structure functions**, like `flatMapOption`, `flatMapResult`.
- **Method-based** APIs, like `value.flatMap(f)`.
- Simulations of **higher-kinded types (HKT)** or type-class encodings, when a project needs to write algorithms polymorphic across many context types.

All can express the same idea. Do not pick a framework just because it says "Monad"; examine the **laws**, **error model**, **execution timing**, and **learning/maintenance cost** of the API.

## 10. Relationship: Functor → Applicative → Monad

These three abstractions are related, yet serve different problems:

| Need | Typical signature | Abstraction |
| --- | --- | --- |
| Transform one contextual value | `M<A> + (A → B) → M<B>` | **Functor** |
| Combine known independent contexts | `M<A> + M<B> + (A, B → C) → M<C>` | **Applicative** |
| Choose next contextual step based on `A` | `M<A> + (A → M<B>) → M<B>` | **Monad** |

A valid Monad can derive a Functor:

~~~ts
function mapViaFlatMap<A, B>(
  option: Option<A>,
  f: (a: A) => B,
): Option<B> {
  return flatMapOption(option, a => pureOption(f(a)));
}
~~~

Algebraically, a Monad can also define **compatible** Applicative operations. However, not every Applicative for a data type equals the Applicative derived from that type's Monad. For example:

- Sequential **`Result`** typically preserves the **first error**.
- **`Validation`** has an Applicative that accumulates **multiple independent errors**.

When step two depends on step one's success result, the rule "merge all errors from independent checks" does not turn into a `flatMap` with the same semantics. This is why you should pick the **abstraction that accurately expresses the task's dependencies**, rather than always using Monad for everything.

### Decision Flowchart

~~~mermaid
flowchart TD
    A["Have data in context M?"] --> B{"What does the next step return?"}
    B -->|"B, plain value"| C["Functor: map"]
    B -->|"M<B>, depends on A"| D["Monad: flatMap"]
    A --> E{"Have another independent M<B>?"}
    E -->|"Yes"| F["Applicative: map2/ap"]
    E -->|"No"| G["Review data requirements"]
~~~

The flowchart is a guide, not a mechanical decision algorithm. One context type may support all three, and choosing an approach also depends on readability, error policy, latency, and runtime cost.

## 11. When to Use Monad and When Not To?

### Appropriate Cases

**Dependent validation workflows:** parse an ID, use the valid ID to query further, then use that result to check a new condition. With each step able to fail, `Result.flatMap` expresses intentional control flow.

**Steps that may lack data:** retrieve an optional key, look up a related value, then compute the result only if all prior steps yielded values. `Option.flatMap` avoids multiple nested `Option` layers.

**Generating multiple possibilities:** from one choice, generate a list of next choices. `Array.flatMap` expresses combining dependent possibilities.

**Dependent `Task` flows:** only when the first `Task` returns a value do we know which `Task` to create next. A `flatMapTask` can describe the workflow without launching it at construction time.

### Cases Not Needing Extra Complexity

**Value transformation only:** if a function has type `A → B` and preserves the context, `map` is enough.

**Combining independent data:** if you already have two `Option`s or two checks that do not depend on each other, `Applicative`/`map2` clearly expresses independence and the combining rule.

**Simple loops:** a small synchronous calculation without error/missing-data context can be written as an ordinary function without introducing Monad into the API design.

**Mandatory side effects:** writing to a database, sending notifications, or finalizing transactions require policies for idempotency, rollback, and monitoring. Wrapping in `Task` does not replace these policies.

### Practical Trade-offs

| Factor | Benefit of the Monad model | Risk to manage |
| --- | --- | --- |
| Branching code | Fewer repetitive `if/else` blocks with `Option`/`Result` | Can be hard to read if the team is unfamiliar with context types |
| Composition | Expresses dependent computation flow clearly | Multi-layer nested types can still become complex |
| Testing | Shared laws help verify chaining operations | Must define an appropriate equality relation |
| Errors | `Result` carries `Err` branch across steps | Does not automatically turn every exception into `Err` |
| Side effects | `Task` can separate description from execution | Does not automatically guarantee once-only execution, cancellation, or rollback |
| Performance | Can avoid unnecessary nested data layers | Array `flatMap` can allocate huge element counts; wrappers allocate objects |
| Reuse | Same mental model applies across many contexts | HKT/type-class abstractions can raise maintenance cost |

## 12. Practice Exercises

### Exercise 1 — True or False Classification

Evaluate each statement, explaining with an example or counterexample:

1. "Having a Monad means having I/O."
2. "Using `Promise` is guaranteed to be lazy evaluation."
3. "`Option` has `flatMap` without needing asynchrony."
4. "A class named `Monad` is guaranteed to obey the three Monad laws."
5. "Monads can help chain steps where the next step depends on the previous result."

### Exercise 2 — `map` and `flatMap` on `Option`

Given `parseQuantity("3")` and `withinStock(3, 5)` from Section 3. Predict:

~~~ts
const withMap = mapOption(
  parseQuantity("3"),
  n => withinStock(n, 5),
);

const withFlatMap = flatMapOption(
  parseQuantity("3"),
  n => withinStock(n, 5),
);
~~~

What types do the two results have? What happens if `parseQuantity("abc")` returns `None`?

### Exercise 3 — `Result` and Exceptions

Write a pipeline: parse quantity, check stock, then create label `"Đã chọn N sản phẩm"`. Keep type **`Result<string, string>`**. If the stock check returns `Err`, does the formatting step run? If a callback intentionally throws an exception, does it automatically turn into `Err`?

### Exercise 4 — `Array` Monad

Use `Array.flatMap` to generate all pairs between **`[1, 2]`** and **`["A", "B", "C"]`**. Predict the size and order of the resulting list. When both inputs have 10,000 elements, what must be noted?

### Exercise 5 — `Promise` and `Task`

Compare the two snippets:

~~~ts
const a = fetch("/api/items");
const b = () => fetch("/api/items");
~~~

Which snippet starts the network request when the line executes? If `b()` is called twice, what can happen? Explain why wrapping in a function changes **laziness**, not the **Monad definition**.

### Exercise 6 — Checking the Three Laws

Choose `ma = Some(3)`, `f(n) = Some(n + 1)`, `g(n) = n even ? Some("Even") : None`. Compute both sides of left identity, right identity, and associativity. Also try `ma = None` and identify which functions are not called.

### Exercise 7 — Picking the Simplest Tool

For each requirement, pick `map`, `map2`/Applicative, or `flatMap`/Monad:

1. Turn `Some(4)` into `Some("4")`.
2. Combine two independent input fields to build a record.
3. Based on a read country code, select a `Task` querying shipping fees.
4. Collect all validation errors of three independent fields.
5. From a number, generate a list of next choices.

### Exercise 8 — Designing the Side-Effect Boundary

A service reads an order ID, calls an API to fetch the order, then writes the new status to the database. Describe which parts are pure computations and which perform I/O; how do `Task` and `flatMapTask` help express dependencies? Do they automatically solve retries, timeouts, and duplicate writes?

### Answer Hints

- **Exercise 1:** (1) False: `Option` is a counterexample; (2) False: an already-created Promise may launch work immediately; (3) True; (4) False: a class name does not prove laws; (5) True.
- **Exercise 2:** `map` yields **`Some(Some(3))`** of type `Option<Option<number>>`; `flatMap` yields **`Some(3)`** of type `Option<number>`. When the start is `None`, neither calls `withinStock`; `map` returns `None` and `flatMap` also returns `None`.
- **Exercise 3:** Use `flatMapResult` through fallible steps; then use `mapResult` to format the success value. `Err` causes subsequent callbacks to be skipped; exceptions do not automatically become `Err` in the given implementation.
- **Exercise 4:** Produces 6 pairs in order `(1, A)`, `(1, B)`, `(1, C)`, `(2, A)`, `(2, B)`, `(2, C)`. With two 10,000-element sets, the result can reach **100 million pairs**, consuming huge memory.
- **Exercise 5:** `a` calls `fetch` immediately; `b` does not yet. Calling `b()` twice can trigger two requests. The thunk controls start timing, rather than Monad turning `Promise` lazy by itself.
- **Exercise 6:** The laws preserve `Option` values on both sides when `f`/`g` are pure. When `ma = None`, `flatMap` skips callbacks; left identity checks from a concrete value `a`, not placing `ma` directly in `a`'s position.
- **Exercise 7:** (1) `map`, (2) Applicative/`map2`, (3) Monad/`flatMap`, (4) Applicative `Validation`, (5) `flatMap` on `Array`.
- **Exercise 8:** Input validation, state calculation, and transition decisions can be pure functions; HTTP and DB writes are side effects. `Task` can describe work and only execute at the boundary; retries/timeouts/idempotency/transactions still need separate design.

## Key Takeaways

- **Monad is not synonymous with asynchrony, side effects, or a class.** It is a **structure with `pure` and `flatMap`**, obeying the three laws: left identity, right identity, and associativity.
- **`Option`, `Result`, `Array`** are **synchronous** Monad examples: respectively expressing missing data, errors, and multiple results. They demonstrate that Monad need not be tied to I/O.
- **`Promise.then`** and **`async/await`** evoke the intuition of chaining dependent computations, yet `Promise` has specific asynchronous semantics; an already-created `Promise` is not automatically a lazy computation.
- **`Task`/`IO`** can use Monads to describe and chain actions, yet do not automatically guarantee purity, single execution, transactional safety, cancellation, or retries.
- **`map`** transforms within a context; **Applicative** combines independent contexts; **`flatMap`** chains a context-returning step that depends on the received value.
- When using algebraic laws to refactor programs, also consider **side effects, exceptions, mutable objects, and equality relations**; method names or object-oriented syntax do not replace the laws.

Understanding Monad as **a rule for composing contextual computations** helps you clearly separate theory from implementation techniques. Consequently, you can use Monads when you truly need to chain dependent steps, while still picking simpler tools when the problem only requires `map`, combining independent data, or an ordinary pure function.
