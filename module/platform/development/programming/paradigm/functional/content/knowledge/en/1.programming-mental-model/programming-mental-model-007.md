# Distinguishing Functional Programming Style from Simply Using Lambdas

In TypeScript, JavaScript, Java, C#, or Python, we can write a short function inline right where it is used. That syntax is commonly called a **lambda** (in JavaScript/TypeScript, an *arrow function*). Lambdas let us pass behavior as a value, yet the presence of `=>` or `lambda` is **not enough** to conclude a program is designed according to **functional programming** (FP).

Functional programming is a **way of organizing and reasoning about programs**: expressing most logic as data transformations with predictable results; limiting mutation of shared state; representing, isolating, and controlling side effects; and combining small functions to build larger processing flows. A real-world system still has to read data, call APIs, and save results. What matters is whether the boundary between computation and those interactions is clear.

## Learning Objectives

After this lesson, you can:

1. Explain the difference between **lambda syntax**, **higher-order functions**, and **functional programming style**.
2. Recognize when a callback uses a lambda yet still causes side effects, depends on hidden state, or mutates input data.
3. Design a processing flow using **pure functions**, **immutable data**, and **function composition**, while pushing I/O to an appropriate boundary.
4. Place recursion, lazy evaluation, and Functor/Monad in their proper context: tools and concepts related to FP, not prerequisites for a program to be considered FP.
5. Evaluate when to apply functional style and when to combine it with other approaches.

## 1. Lambda Describes *How a Function Is Written*; FP Describes *How Logic Is Designed*

Consider the following TypeScript snippet:

```ts
const prices = [100, 200, 300];
let total = 0;

prices.forEach((price) => {
  total += price;
});

console.log(total); // 600
```

The callback `(price) => { ... }` is a lambda. However, the callback **mutates the `total` variable outside its own scope**. We must trace execution order and state before/after each iteration to understand the result. This is not a representative example of a pure functional computational core.

Compare:

```ts
const prices = [100, 200, 300];
const total = prices.reduce((sum, price) => sum + price, 0);

console.log(total); // 600
```

`reduce` also takes a lambda, but the callback here uses only its arguments and returns a new sum. The accumulated state is **passed explicitly** via `sum`, not written to a shared variable. Given the same input list, the computation yields the same result, provided the values and operations have the same semantics.

Simply using `reduce` does not mean you are writing FP. For example:

```ts
let extraFee = 10;

const calculate = (prices: readonly number[]) =>
  prices.reduce((sum, price) => sum + price + extraFee, 0);

calculate([100]); // 110
extraFee = 20;
calculate([100]); // 120, even though the argument did not change
```

The lambda inside `reduce` **reads a mutable external variable**. `calculate` is therefore no longer fully determined by its arguments. If the fee is part of the business input, pass it into the function:

```ts
const calculate = (prices: readonly number[], extraFee: number) =>
  prices.reduce((sum, price) => sum + price + extraFee, 0);
```

This example only illustrates making dependencies explicit; if the fee is charged **once for the entire order**, adding the fee needs to sit *outside* `reduce`. Purity and **correctness of business rules** are two distinct requirements.

| Question | Using Lambdas Only | Functional-Style Design |
| --- | --- | --- |
| Focus | How to declare/pass a short function | How to decompose logic, data, and side effects |
| State | May read or mutate external variables | Prefers passing state via parameters and return values |
| Input data | May be mutated directly | Prefers creating new values when transforming |
| Predictability | Not guaranteed by syntax | Strives to maximize deterministic, pure computations |
| I/O | May appear inside any callback | Identified and moved to controllable boundaries |
| Testing | May require setting up/restoring hidden state | Many computations can be tested with just inputs and outputs |

> **Distinguish three concepts:** A lambda is *function expression syntax*. A *higher-order function* is a function that **takes a function or returns a function**, such as `map`, `filter`, or `reduce`. FP is a *program organization style*. Both lambdas and higher-order functions can be used either in a pure functional way or in a stateful way.

## 2. Core Criteria: Pure Functions and Value Substitution

A **pure function** has two essential properties:

- Given the same inputs, it yields the same result under the same computational semantics; it does not depend on the clock, random values, mutable global variables, network responses, or hidden databases.
- When executed, it produces no observable side effects on the outside world: does not mutate arguments, write shared variables, log, send network requests, or write files.

```ts
// Pure: all information determining the result is in parameters.
const applyDiscount = (amountCents: number, percent: number): number =>
  Math.round((amountCents * (100 - percent)) / 100);

// Impure: depends on runtime clock.
const currentYear = (): number => new Date().getFullYear();

// Impure: mutates its argument.
const addItem = (items: string[], item: string): string[] => {
  items.push(item);
  return items;
};
```

A useful consequence of purity is **referential transparency**: a function call can be replaced by its resulting value without changing the observable behavior of the program. For example, if `applyDiscount(10000, 10)` always equals `9000`, we can substitute `9000` for that expression when reasoning about the computation. That makes testing, code review, refactoring, and sometimes optimization easier.

Note: a function declared with regular `function` syntax can still be pure; a lambda can easily be impure. **Naming or syntax does not determine purity.**

## 3. Data Immutability: Create New Values Instead of Mutating Old Ones

**Immutability** helps reduce unexpected changes between processing steps. When updating, we create a new value and leave the input untouched:

```ts
type Profile = Readonly<{
  name: string;
  points: number;
}>;

const addPoints = (profile: Profile, earned: number): Profile => ({
  ...profile,
  points: profile.points + earned,
});

const before: Profile = { name: "An", points: 20 };
const after = addPoints(before, 5);

console.log(before.points); // 20
console.log(after.points);  // 25
```

If multiple places hold references to `before`, none of them will unexpectedly see the score change because of calling `addPoints`. Returning a new version of state also clarifies *when* and *why* changes occur.

Understand tool limitations accurately:

- TypeScript's `Readonly<T>` prevents property reassignment **at type-checking time**; it does not freeze objects at runtime and provides only *shallow* protection.
- The spread operator (`{ ...object }`, `[...array]`) performs a shallow copy. Nested objects inside may still be shared.
- Operations like `array.sort()`, `push()`, and `splice()` mutate the original array. You can use `[...array].sort(compare)` to sort a copy or `toSorted()` when the environment supports it.
- Immutability does not require deep-copying every structure at every step; large data can use structural sharing techniques or suitable libraries after weighing the costs.

The goal is **controlling mutation rights and state sharing**, not trying to eliminate every local assignment.

## 4. End-to-End Example: Cart Checkout Calculation

Suppose a system needs to compute a total in the smallest currency unit (`cents`) and then save a receipt. Each item has a unit price and quantity; a discount code is represented by an already-validated percentage from `0` to `100`. The example rule is **sum all line amounts first, then round the discount once on the total**. A real system must also confirm tax rules, decimals, and business rounding policies.

### 4.1. Lots of Lambdas, Yet Mixing State and I/O

```ts
type Item = Readonly<{
  sku: string;
  priceCents: number;
  quantity: number;
}>;

type Cart = Readonly<{
  items: readonly Item[];
  discountPercent: number;
}>;

const auditTrail: string[] = [];

function checkoutTotal(cart: Cart): number {
  let subtotal = 0;

  cart.items.forEach((item) => {
    subtotal += item.priceCents * item.quantity;
    auditTrail.push(`Calculated ${item.sku}`);
  });

  return Math.round(subtotal * (100 - cart.discountPercent) / 100);
}
```

`checkoutTotal` uses a lambda, yet writes to `auditTrail` in an outer scope. Calling the function a second time with the old cart alters the audit history. The function both computes and performs a side effect; when testing the billing logic, we have to account for audit state.

### 4.2. Separating the Pure Computational Core from Data Persistence

```ts
type Item = Readonly<{
  sku: string;
  priceCents: number;
  quantity: number;
}>;

type Cart = Readonly<{
  items: readonly Item[];
  discountPercent: number;
}>;

type ReceiptLine = Readonly<{
  sku: string;
  amountCents: number;
}>;

type Receipt = Readonly<{
  lines: readonly ReceiptLine[];
  subtotalCents: number;
  finalCents: number;
}>;

// Pure core: does not mutate cart, calls no external services.
function priceCart(cart: Cart): Receipt {
  const lines = cart.items.map((item): ReceiptLine => ({
    sku: item.sku,
    amountCents: item.priceCents * item.quantity,
  }));

  const subtotalCents = lines.reduce(
    (sum, line) => sum + line.amountCents,
    0,
  );

  return {
    lines,
    subtotalCents,
    finalCents: Math.round(
      subtotalCents * (100 - cart.discountPercent) / 100,
    ),
  };
}

// Interactive shell: side-effectful part is made explicit.
async function checkout(
  cart: Cart,
  saveReceipt: (receipt: Receipt) => Promise<void>,
): Promise<Receipt> {
  const receipt = priceCart(cart);
  await saveReceipt(receipt);
  return receipt;
}
```

Here:

1. `map` creates a new list of line amounts from the input data.
2. `reduce` aggregates data without touching global variables.
3. `priceCart` returns a complete `Receipt` and does not send/save anything itself.
4. `checkout` coordinates saving the receipt via a passed-in dependency (`saveReceipt`). That call itself is a side effect, can fail, and must be handled at the application layer.

This is the structure often called **functional core, imperative shell**: the core executes easily verifiable transformations, while the outer layer orchestrates I/O, time, storage, and system communication. FP style does not require every function in a program to be pure; it encourages **making clear where side effects occur and shrinking their scope**.

```text
Input / API
    |
    v
Validate and normalize data    (may raise errors)
    |
    v
priceCart(cart)                (pure computation)
    |
    v
saveReceipt(receipt)           (I/O: may fail)
    |
    v
Return result to caller
```

Two calls to `priceCart` with equal input values yield identical receipt contents; however, you must not infer that **two calls to `checkout`** are equivalent, because each call may persist another record. Designing a real workflow also requires handling duplicate operations, transactions, and network errors.

## 5. Higher-Order Functions and Composition: Using Lambdas to Express Workflows

**Higher-order functions** take functions as parameters or return new functions. They separate *transformation policy* from *data-iteration mechanics*. **Function composition** combines small transformations into a pipeline readable from input to output.

```ts
type User = Readonly<{
  name: string;
  active: boolean;
  points: number;
}>;

const selectActive = (users: readonly User[]): User[] =>
  users.filter((user) => user.active);

const namesByPoints = (users: readonly User[]): string[] =>
  [...users]
    .sort((a, b) => b.points - a.points)
    .map((user) => user.name);

const activeNamesByPoints = (users: readonly User[]): string[] =>
  namesByPoints(selectActive(users));
```

`selectActive` and `namesByPoints` are independent, easily testable steps. `activeNamesByPoints` expresses how they are composed. Copying with `[...users]` before `sort()` avoids mutating the array owned by the caller.

We can also pass a policy as a function:

```ts
const keepWhere = <T>(
  items: readonly T[],
  predicate: (item: T) => boolean,
): T[] => items.filter(predicate);

const positive = keepWhere([3, -1, 8], (n) => n > 0); // [3, 8]
```

What matters is not the `=>` operator, but whether each transformation has a **clear input/output contract**, leaves inputs intact, and can be combined without needing to know hidden state. A `map().filter().reduce()` chain that logs, mutates objects, calls APIs, or writes to external variables can still be hard to reason about.

## 6. What Role Do Recursion and Lazy Evaluation Play?

### Recursion: Expressing Nested Structures

In many FP languages and texts, **recursion** is a natural way to describe tree structures or solve a problem through subproblems:

```ts
type Tree = Readonly<{
  value: number;
  children: readonly Tree[];
}>;

function sumTree(tree: Tree): number {
  return tree.value + tree.children.reduce(
    (sum, child) => sum + sumTree(child),
    0,
  );
}
```

The function does not mutate the tree; the result is constructed from the current node's value and the results of its subtrees. Even so, **recursion is not a mandatory badge of FP**. For linear lists, `map`, `reduce`, or a local loop can be just as suitable. Overly deep recursion in JavaScript can overflow the stack without appropriate alternatives.

### Lazy Evaluation: Deferring Computation Until Needed

**Lazy evaluation** is a strategy of computing a value only when there is a demand to use it. For instance, `Generator` in JavaScript enables sequential generation:

```ts
function* numbersFrom(start: number): Generator<number> {
  let current = start;
  while (true) {
    yield current;
    current += 1;
  }
}

const iterator = numbersFrom(10);
iterator.next().value; // 10
iterator.next().value; // 11
```

Here there is no need to preallocate an infinite array. However, `Array.prototype.map()` in JavaScript executes **eagerly** over array elements; it does not become lazy just because its callback is a lambda. Likewise, a generator carries iteration progress state and can contain side effects: using a generator does not automatically make logic pure. Choosing eager vs. lazy depends on the problem, data size, and debuggability.

## 7. Functor and Monad: Placing Abstraction at the Right Level

Once comfortable combining functions, you may encounter two common concepts in FP literature:

- **Functor** (in a programming context): a structure with a `map` operation to apply a function to the value inside while preserving the context's shape. For example, `Array.map` maps over elements; `Option.map` maps over a value if it exists.
- **Monad**: a structure with a way to chain computations that **return the same kind of context** without creating multiple nested wrapper layers. In many APIs, this operation is named `flatMap`, `chain`, or `bind`. Obeying the composition laws is an important part of the mathematical concept, not just having a method with the right name.

Minimal example with an optional data type `Option<T>`:

```ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const mapOption = <A, B>(
  option: Option<A>,
  transform: (value: A) => B,
): Option<B> =>
  option.kind === "some"
    ? { kind: "some", value: transform(option.value) }
    : { kind: "none" };

const flatMapOption = <A, B>(
  option: Option<A>,
  transform: (value: A) => Option<B>,
): Option<B> =>
  option.kind === "some" ? transform(option.value) : { kind: "none" };

const parsePositive = (raw: string): Option<number> => {
  const value = Number(raw);
  return Number.isFinite(value) && value > 0
    ? { kind: "some", value }
    : { kind: "none" };
};

const raw: Option<string> = { kind: "some", value: "42" };
const result = flatMapOption(raw, parsePositive);
// { kind: "some", value: 42 }
```

Because `parsePositive` already returns `Option<number>`, calling `mapOption(raw, parsePositive)` would produce `Option<Option<number>>`. `flatMapOption` chains the two steps to yield `Option<number>` and automatically propagates the `none` case. This approach is helpful when handling chains of steps that might lack values or fail.

**You do not need to start learning FP with Monads.** Master pure functions, immutability, higher-order functions, and composition first. Functor/Monad help name principled function-chaining patterns; they do not replace understanding side effects or business rules.

## 8. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Having lambdas means writing FP." | A lambda is only a way to declare a function; a lambda can mutate state, make network calls, or log. |
| "Using `map/filter/reduce` means the code is pure." | You must inspect whether callbacks depend on mutable variables, mutate objects, or perform I/O. |
| "Not using `let` guarantees immutability." | Objects declared with `const` can still have their properties or elements mutated. |
| "FP forbids I/O." | Applications need I/O; FP aims to represent and control I/O with clear boundaries. |
| "Recursion is always better than loops." | Recursion fits certain structures; performance and stack depth still require consideration. |
| "Lazy is always faster." | Laziness can save unnecessary work, but adds coordination overhead and makes evaluation behavior less visible. |
| "Just convert all code to arrow functions." | Changing syntax does not fix hidden state, shared object mutation, or side-effect flows. |

Another easy-to-misread case is **closures**. A lambda can retain references to variables in an enclosing scope:

```ts
let rate = 0.1;
const tax = (base: number) => base * rate;

tax(100); // 10
rate = 0.2;
tax(100); // 20
```

Closures are useful tools; the issue here is that **the captured variable is mutable**. If you want to make dependencies explicit, pass `rate` as a parameter or create a function with a fixed rate that is not modified afterward.

## 9. When to Apply Functional Style, and When to Combine?

Functional style often brings clear benefits for data transformations, pricing calculations, rule checks, state transitions, report aggregation, AST/tree transformations, and business logic that needs testing across many variants. Pure functions are easy to test with input–output tables; immutable data limits bugs from shared state; composition helps reuse independent steps.

On the flip side, creating many copies can consume memory; multi-stage pipelines can allocate intermediate data; overly generic abstractions can make code harder for the team to read and debug. Parts that depend on I/O, high-performance tasks, or interacting with inherently stateful APIs often need a hybrid style. Certain in-place algorithms can be a reasonable choice when **encapsulated behind a clear interface** without leaking unexpected state.

A pragmatic approach is:

1. **Specify inputs and outputs explicitly** for computations; pass in variable dependencies such as time, config, and exchange rates.
2. **Separate business rules from I/O**: read data first, compute with pure functions, then write or call services at the boundary.
3. **Prefer immutability at data-sharing points**; avoid mutating inputs owned by the caller.
4. **Use `map`, `filter`, `reduce`, and composition when they clarify intent**; do not force simple operations into long, hard-to-follow pipelines.
5. **Measure when performance is a real requirement**, especially with large lists, deeply nested structures, and memory allocation counts.

## 10. Self-Check with a Code Snippet

Inspect the following example:

```ts
const records = [{ score: 4 }, { score: 7 }];
let multiplier = 2;

const result = records.map((record) => {
  record.score *= multiplier;
  return record.score;
});
```

Answer for yourself: (a) does this snippet use a lambda; (b) is the callback pure; (c) will calling it again with the same array yield the same result; (d) how would you fix it to make reasoning easier?

**Suggested answers:** (a) yes; (b) no, because it mutates `record.score` and reads mutable `multiplier`; (c) not guaranteed, because the array holds objects mutated by the previous run; (d) pass the factor as a parameter and return a new array, keeping each input object untouched:

```ts
type RecordScore = Readonly<{ score: number }>;

const scaleScores = (
  records: readonly RecordScore[],
  multiplier: number,
): number[] => records.map((record) => record.score * multiplier);

scaleScores([{ score: 4 }, { score: 7 }], 2); // [8, 14]
```

When reading code that uses lambdas, do not stop at syntax. Ask **where data enters, where results exit, which state is mutated, where side effects occur, and whether the computation can be replaced by its value**. Asking those questions and designing around the answers is what demonstrates functional programming thinking.
