# Multiple re-evaluations, result memoization, and semantic differences

## 1. Why is “computing on demand” not enough to describe lazy evaluation?

In Functional Programming, the **evaluation timing** of an expression determines when the program executes the computation, whether it repeats the computation, and whether the result is **shared** across uses. These choices can affect runtime, memory, program termination, and observable side effects.

Consider a short definition:

```text
f(x) = x + x
e    = an expensive computation returning 21
f(e) = ?
```

The final mathematical value is `42` if `e` terminates and always returns `21`. However, the program can execute it in several ways:

- **Compute upfront:** Compute `e` once, then pass the value `21` into `f`.
- **Substitute expression then compute:** Place `e` at both uses of `x`, potentially computing `e` **twice**.
- **Defer and share:** Do not compute `e` right away; when `x` is first used, compute `e` and **memoize the result** for later uses.

Both of the latter two defer evaluation, yet **only the last one shares the result automatically**. Therefore, when discussing *lazy evaluation*, separate two questions: **“When is it computed?”** and **“When needed again, is it recomputed or is the previous result reused?”**

This lesson belongs to the **Evaluation and laziness** chapter, focusing on evaluation strategies at the language-model level. Examples use TypeScript for simulation; TypeScript/JavaScript **do not automatically turn ordinary function arguments lazy**. In languages like Haskell, lazy evaluation and sharing are part of execution semantics, though mechanisms still exist to demand strict evaluation (*strictness*).

## 2. Three strategies: call by value, call by name, and call by need

Define three common ways of passing arguments:

| Strategy | When is the argument evaluated? | An argument used twice | If the argument is never used |
| --- | --- | --- | --- |
| **Call by value** | Before entering the function body | Evaluates the argument expression once, reuses the value | Still evaluates the argument |
| **Call by name** | Each time the argument expression is needed | May re-evaluate twice | No need to evaluate |
| **Call by need** | The first time the value is actually needed | Evaluates on first use, then shares the result | No need to evaluate |

These are semantic models, not merely three function-call syntaxes. A language system can combine mechanisms depending on position: for example, a predominantly strict language can provide short-circuit conditional operators or generator constructs for local deferral.

### 2.1. Call by value: evaluating arguments before calling the function

JavaScript and TypeScript evaluate ordinary function arguments before invoking the function:

```ts
let computations = 0;

function expensive(): number {
  computations += 1;
  return 21;
}

function twiceValue(x: number): number {
  return x + x;
}

const answer = twiceValue(expensive());

// answer === 42
// computations === 1
```

`expensive()` is computed upfront; `twiceValue` receives a value of type `number`. Even though `x` is used twice, the original computation runs only once. In exchange, even a function ignoring its argument forces upfront evaluation:

```ts
function ignore(_x: number): string {
  return "ok";
}

// expensive() is still called before ignore() runs.
const result = ignore(expensive());
```

This can perform redundant work, or produce side effects that the function body never needed.

### 2.2. Call by name: deferring, yet potentially recomputing

We can simulate **some characteristics** of call by name by passing a zero-parameter function, commonly called a **thunk**:

```ts
let computations = 0;

function expensive(): number {
  computations += 1;
  return 21;
}

function twiceThunk(value: () => number): number {
  return value() + value();
}

const answer = twiceThunk(() => expensive());

// answer === 42
// computations === 2
```

`twiceThunk` invokes the thunk twice; each time, the thunk reruns `expensive`. In this example, the thunk can be viewed as a deferred expression. However, **a thunk in JavaScript is not automatically language-level call by name**: the author must decide where to create it, where to call it, and how to manage state.

The benefit of deferral stands out when the argument is not needed:

```ts
function ignoreThunk(_value: () => number): string {
  return "ok";
}

const result = ignoreThunk(() => expensive());
// expensive() is not called
```

### 2.3. Call by need: deferring and memoizing the result

Call by need is often illustrated with a thunk where, after the first successful evaluation, subsequent requests reuse that result:

```ts
function lazyOnce<T>(compute: () => T): () => T {
  let evaluated = false;
  let cached!: T;

  return () => {
    if (!evaluated) {
      const value = compute();
      cached = value;
      evaluated = true;
    }
    return cached;
  };
}

let computations = 0;

const delayed = lazyOnce(() => {
  computations += 1;
  return 21;
});

// At this point computations === 0
const first = delayed();   // 21, computations === 1
const second = delayed();  // 21, computations is still === 1
```

`evaluated` is a **state flag** distinguishing “not yet computed” from “computed to `undefined`.” Using `cached === undefined` to detect an empty cache would recompute forever whenever the valid result happens to be `undefined`.

`lazyOnce` is a **simple simulation of a memoized thunk**. Exception handling in this code is: if `compute()` throws synchronously, `evaluated` stays `false`, so the next call **retries computing**. A true call-by-need runtime may define error memoization, recursive forcing detection (*black hole*), and concurrency rules differently. Do not treat the choices in this TypeScript example as the specification for every lazy language.

### 2.4. Comparing with a single execution trace

For expression `f(e)` where `f(x) = x + x` and `e` returns `21`, assuming the call terminates:

```text
Call by value:
    e -> 21
    f(21) -> 21 + 21 -> 42               [e: 1 time]

Call by name:
    f(e) -> e + e -> 21 + 21 -> 42        [e: 2 times]

Call by need:
    f(e) -> force(e) + shared(e)
         -> 21 + 21 -> 42                [e: 1 time, on demand]
```

A diagram of **demand and sharing**:

```mermaid
flowchart TD
    A["Receive expression e"] --> B{"Evaluation strategy"}
    B -->|Value| C["Compute e before the call"]
    C --> D["Function body uses computed value"]
    B -->|Name| E["Keep e unevaluated"]
    E --> F["On each use: recompute e"]
    B -->|Need| G["Keep unevaluated thunk"]
    G --> H["On first use: compute e and store"]
    H --> I["Later uses: read stored value"]
```

**Note on sharing scope:** Call by need memoizes the result of **a single shared binding/computation cell**. Two independent calls creating two separate thunks do not automatically share one global cache. For example, if `lazyOnce(expensive)` is created twice, each thunk normally computes `expensive` once separately when requested.

## 3. Unused computations: differences in termination

An important **semantic** difference arises when an argument does not terminate:

```ts
function neverEnds(): never {
  while (true) {
    // Theoretical example: never execute this in a real program.
  }
}

function constantValue(_x: number): string {
  return "ready";
}

function constantThunk(_x: () => number): string {
  return "ready";
}

// constantValue(neverEnds());   // Never reaches the function body.
// constantThunk(neverEnds);     // Returns "ready".
```

In call by value, `neverEnds()` must run before entering `constantValue`, so the call does not terminate. When passing a thunk, `constantThunk` can skip that computation entirely. Call by name and call by need allow skipping unneeded expressions.

Therefore, we cannot conclude that **all pure expressions are observably identical under every evaluation strategy**. Restricting to **terminating** pure expressions with no special observable behavior, strategies can yield the same value. With expressions that may fail to terminate or throw errors, timing differences directly affect whether a result can be returned.

A function **strict in an argument** needs that argument's value to produce a result; a **non-strict** function can produce a result without evaluating one or more arguments. For example, a function always returning `"ready"` does not need its argument's value, yet call by value still forces argument evaluation at the call site.

**Self-check:** In `choose(flag, expensiveA, expensiveB)`, why might passing two precomputed values do more redundant work than passing two thunks and calling only one branch? When does the condition have to be checked first?

## 4. Side effects make differences observable

Pure functions allow replacing an expression with its value without changing external behavior. However, **reading time, incrementing counters, writing logs, calling APIs, or drawing random numbers** can all create visible differences when expressions are evaluated at different times or multiple times.

Consider a thunk reading external state:

```ts
let currentPriceVnd = 100_000;
const readPrice = () => currentPriceVnd;

const byName = readPrice;
const byNeed = lazyOnce(readPrice);

const firstName = byName(); // 100000
const firstNeed = byNeed(); // 100000, memoizes result

currentPriceVnd = 120_000;

const secondName = byName(); // 120000
const secondNeed = byNeed(); // still 100000
```

The results differ because `readPrice` is **impure**: it depends on mutable values. Result memoization changes the meaning of subsequent reads; in this case it returns a **snapshot of the price at first forced evaluation**, not the current price.

Another example with logging:

```ts
function showBoth(read: () => number): number {
  const left = read();
  const right = read();
  return left + right;
}

function loggedValue(): number {
  console.log("evaluated");
  return 21;
}

showBoth(loggedValue);                // Prints "evaluated" twice
showBoth(lazyOnce(loggedValue));      // Prints "evaluated" once
```

When using a memoized thunk, the log count changes. If the thunk charges payments, sends emails, or writes to a database, changing how many times it runs is a **business-logic change**, not a mere optimization. Memoization cannot be used to guarantee correct transactions or replace idempotency at external services.

### 4.1. Side-effect ordering is also part of semantics

If two computations can log, write data, or throw errors, **forcing order** can matter. In JavaScript, arguments of an ordinary function call are evaluated left-to-right before the function body runs:

```ts
function trace(label: string): number {
  console.log(label);
  return label.length;
}

function add(a: number, b: number): number {
  return a + b;
}

add(trace("first"), trace("second"));
// Logs "first" then "second", before add runs.
```

If arguments are replaced with thunks, the callee can decide order and timing:

```ts
function addThunks(
  left: () => number,
  right: () => number,
): number {
  const b = right();
  const a = left();
  return a + b;
}

addThunks(
  () => trace("first"),
  () => trace("second"),
);
// Logs "second" then "first".
```

In FP-oriented languages, a common strategy is **keeping pure computations inside the evaluation model**, while ordering of I/O actions is described explicitly at execution boundaries (such as task/effect structures or `IO`-like mechanisms). Monad is a useful concept for modeling how contextual computations chain together; **Monad is not synonymous with lazy evaluation**. The two topics relate but solve two different problems: **value evaluation** and **chaining computation/effect steps**.

## 5. How do memoization and result sharing differ?

**Memoization** usually refers to caching a function's result for known arguments so duplicate calls do not recompute. **Call by need** applies the sharing idea to **evaluating a deferred expression**. The two concepts are related but not identical.

| Property | Call-by-need memoized thunk | Argument-keyed function memoization |
| --- | --- | --- |
| What is stored | Result of one expression/computation cell | Results keyed by one or more input keys |
| When computed | When the cell is forced for the first time | When encountering a call with a key not yet in cache |
| Sharing scope | Callers sharing references to the cell/thunk | Calls sharing the cache and using the same key |
| Result on repeat call | The computed value for that cell | The stored value for that key |
| Risks | Retaining closures and referenced data | Wrong keys, stale data, cache bloat, invalidation policy |

Example of argument-keyed caching for a pure function:

```ts
function memoizeNumber(
  f: (n: number) => number,
): (n: number) => number {
  const cache = new Map<number, number>();

  return (n) => {
    if (cache.has(n)) {
      return cache.get(n)!;
    }
    const result = f(n);
    cache.set(n, result);
    return result;
  };
}

const square = memoizeNumber((n: number) => n * n);

square(4); // Computes: 16
square(4); // Reads cache: 16
square(5); // Computes another value: 25
```

Using `cache.has(n)` instead of just testing value truthiness handles `0`, `undefined`, or other falsy stored values accurately in more general versions.

Argument-keyed caching only makes sense when **the key captures all dependencies** of the computation. `square` is pure, so the same `n` always yields the same result. Conversely, if a function implicitly reads `Date.now()`, fresh pricing tables from an API, or mutable state, caching solely by `n` can return stale data. When caching dynamic data is necessary, specify time-to-live (*TTL*), data versions, cache invalidation, or adjust business contracts.

A subtle pitfall: **memoization does not turn a function depending on hidden state into a pure function in the original sense**. It merely makes certain calls reuse values; results may depend on call order and when the cache was created.

### 5.1. Sharing must happen at the right boundary

```ts
let calls = 0;
const calculate = () => {
  calls += 1;
  return 42;
};

const shared = lazyOnce(calculate);
const a = shared(); // calls = 1
const b = shared(); // calls = 1

const separateA = lazyOnce(calculate);
const separateB = lazyOnce(calculate);
separateA();         // calls = 2
separateB();         // calls = 3
```

A common mistake when replacing eager with lazy is **creating a new thunk on every access**, such as `lazyOnce(expensive)()` inside a loop. Since each thunk creation creates a fresh cache, the program still recomputes. To share results, retain **the same thunk** or a cache with an appropriately scoped lifetime.

## 6. Lazy evaluation does not mean caching every data stream

JavaScript supports deferring element generation with **generators**. This clearly illustrates *deferral* but does not mean *memoizing all results*:

```ts
function* numbers(): Generator<number> {
  console.log("begin");
  yield 10;
  yield 20;
}

const iterator = numbers();     // Generator body has not run yet
const first = iterator.next();  // Logs "begin", returns { value: 10, done: false }
const second = iterator.next(); // Returns 20, does not rerun earlier part
const last = iterator.next();   // Finishes: done = true
```

An iterator is a **forward-moving state machine**. Once a portion is consumed, it offers no way to replay that portion merely by calling `next()`; creating a fresh generator reruns the corresponding computations.

```ts
const iterator = numbers();

const once = Array.from(iterator);   // [10, 20]
const twice = Array.from(iterator);  // []: iterator is exhausted

const again = Array.from(numbers()); // [10, 20]: fresh generator
```

Therefore:

- **Generator/iterator:** defers creating elements and traverses incrementally; typically *one-shot* per iterator, does not automatically memoize all elements.
- **Memoized thunk:** defers a single computation and returns the same result when forced multiple times.
- **Cached list/stream:** can remember already-produced elements for multiple readers to reuse; requires explicit design for memory, order, and termination.
- **Lazy sequences** in some languages/libraries: may combine deferred computation with per-element caching; read the specific contract rather than inferring from the word “lazy.”

Specifically, `lazyOnce(() => numbers())` only memoizes **the created iterator object**, not the `10` and `20` values yielded out of it. If multiple places read that same iterator, they share the iterator's advancing state and can steal elements from one another.

### 6.1. Example of truncating computation

Suppose we only need the first three even numbers from a very large source:

```ts
function* evenNumbers(limit: number): Generator<number> {
  for (let n = 0; n < limit; n += 1) {
    if (n % 2 === 0) yield n;
  }
}

const iterator = evenNumbers(1_000_000);
const firstThree = [
  iterator.next().value,
  iterator.next().value,
  iterator.next().value,
];
// [0, 2, 4]; does not traverse all one million numbers
```

When demanding only a short prefix, lazy generation reduces work performed. If the entire source is ultimately consumed, the benefit may merely be **avoiding intermediate arrays**, while the iterator can introduce dispatch overhead. There is no rule that lazy is always faster than eager.

## 7. Be careful with Promises: eager startup, sharing, and errors

Promises in JavaScript often cause learners to confuse **a result not yet ready** with **work not yet started**. A `Promise` represents an asynchronous result state; **creating a Promise does not mean deferring the start of work**.

```ts
function startTask(): Promise<number> {
  return new Promise((resolve) => {
    console.log("started");
    resolve(42);
  });
}

const promise = startTask(); // Logs "started" immediately
// await promise;             // Awaits/receives result; does not restart executor
```

A function returning a Promise may begin work as soon as it is called (such as sending an HTTP request). To **defer startup**, store a function that will create the Promise:

```ts
const startLater = () => startTask(); // Does not log yet

const firstPromise = startLater();    // Logs "started"
const secondPromise = startLater();   // Logs again
```

To defer **and** share a single asynchronous task, you can memoize the Promise:

```ts
const sharedTask = lazyOnce(() => startTask());

// No task has started yet
const p1 = sharedTask(); // Starts task exactly once
const p2 = sharedTask(); // Same Promise as p1

// p1 === p2
// await Promise.all([p1, p2]); // Both await one task
```

Differences regarding errors:

- If `startTask()` **throws synchronously before returning a Promise**, `lazyOnce` above does not store the result; the next call retries.
- If `startTask()` **returns a Promise and the Promise rejects**, the Promise is already cached, so the next call receives **the same rejected Promise**; there is no automatic retry.
- To retry a failed task, actively define when to clear the cache, backoff timing, and retry limits. Do not assume Promise memoization automatically makes repeated I/O safe.

For repeated API calls, sharing a Promise in memory only prevents launching multiple calls **within that cache's scope**. It does not replace server-side idempotency, transaction locks, or network-failure retry handling.

## 8. Semantic differences: not just about speed

Eager evaluation, re-evaluation, and memoization can differ along multiple axes. The table below distinguishes **value equivalence** from **observable behavior equivalence**.

| Scenario | Eager / call by value | Lazy / call by name | Lazy / call by need |
| --- | --- | --- | --- |
| Pure, always-terminating argument used twice | Computed once before call | May compute twice | Computed once when needed |
| Unused argument | Still computed | Not computed | Not computed |
| Non-terminating argument ignored by body | Entire call fails to terminate | Can return result | Can return result |
| Argument with logs / counter increment | Side effect happens preparing call | May happen on each use | Happens on first force (if forced) |
| Argument reading mutable state | Captures value at call time | Each use may see different state | Retains value at first force |
| CPU-heavy argument used multiple times | Usually avoids recomputation | Can waste CPU recomputing | Usually saves CPU via sharing |
| Memory cost | Holds evaluated value | May avoid caching yet repeat computation | Holds thunk and forced result within sharing scope |

The table describes basic models. Optimizing compilers may alter **execution mechanics** within allowed bounds while preserving committed semantics; do not deduce hardware execution counts of pure computations solely from program syntax. Specifically, **runtime** and **allocated memory** are generally not part of an expression's value, yet remain critical characteristics for real-world performance.

### 8.1. Time: recompute multiple times or pay storage cost?

Suppose computing `expensive()` takes `T` units of work and the result is used `m` times:

- Re-evaluating each time costs approximately `m × T`.
- Deferring and memoizing costs approximately `T` plus cache check/lookup overhead.
- If the expression is never used, both call by name and call by need can avoid paying `T`.
- If the value is very cheap and used once, memoization may offer no meaningful benefit.

This estimate assumes **the same valid result can be shared**. It does not apply literally when inputs or external state change, side effects exist, or key construction / cache allocation overhead is large.

### 8.2. Memory: memoizing results can retain data longer

Memoization sometimes trades **less CPU** for **more memory**. An unforced thunk can retain a closure along with captured objects; once forced, the cache can retain a large result. If the program keeps referencing the thunk/cache for a long time, the garbage collector cannot reclaim those objects yet.

```ts
function makeCachedReport(
  rows: ReadonlyArray<number>,
): () => number[] {
  return lazyOnce(() => rows.map((x) => x * 2));
}

const hugeRows = Array.from({ length: 500_000 }, (_, i) => i);
const report = makeCachedReport(hugeRows);

// report retains a closure referencing hugeRows.
// After calling report(), the new result array is also retained.
```

For large datasets or one-off queries, producing values on demand **without caching everything** may fit better. For small reports read many times, caching reduces repeated work. If a cache is long-lived, examine size limits, TTL, reference clearing, and measure actual memory usage.

### 8.3. Do not confuse “re-evaluation” with “computing incorrectly”

Call by name does not mean “computing wrong”; it strictly follows its chosen evaluation strategy. For pure, terminating expressions, computing twice still returns the same value. The primary downside is repeated work. For impure expressions, computing twice can **alter behavior**. Conversely, memoization is not “always more correct” because it can freeze a value that business logic expects to read fresh on each call.

## 9. Where to place laziness in application design?

Consider an order-display application that shows a quick total immediately and generates a detailed analytical report only when the user opens the “Statistics” tab. One design could be:

```text
Validated order data
    |
    +-- Pure function computing quick total (eager, small cost)
    |
    +-- Thunk generating detailed report (lazy)
            |
            +-- First time opening tab: compute report
            |
            +-- Reopening same data version: reuse memoized result
```

Written in TypeScript:

```ts
type Order = Readonly<{
  id: string;
  category: string;
  amountVnd: number;
}>;

type CategoryTotal = Readonly<{ category: string; totalVnd: number }>;

function buildCategoryReport(
  orders: ReadonlyArray<Order>,
): ReadonlyArray<CategoryTotal> {
  const sums = new Map<string, number>();

  for (const order of orders) {
    sums.set(
      order.category,
      (sums.get(order.category) ?? 0) + order.amountVnd,
    );
  }

  return Array.from(sums, ([category, totalVnd]) => ({
    category,
    totalVnd,
  }));
}

function createReportView(
  orders: ReadonlyArray<Order>,
): { getReport: () => ReadonlyArray<CategoryTotal> } {
  const getReport = lazyOnce(() => buildCategoryReport(orders));
  return { getReport };
}
```

`buildCategoryReport` uses a local `Map` to accumulate and does not mutate `orders` or shared state, so from equal valid inputs it produces equivalent reports. `createReportView` establishes cache timing and scope. Both responsibilities are clearly named.

There is one **important assumption**: `orders` must be treated as an **immutable snapshot of one data version**. `ReadonlyArray` only restricts mutations during TypeScript type checking; it does not freeze data at runtime. If elsewhere in the program the array or its elements are mutated, cached results can become stale or depend on when the tab was first opened.

When order data changes, create a **new view with a new snapshot** or key the cache by version; do not keep reusing the old thunk expecting it to detect data changes:

```ts
const version1: ReadonlyArray<Order> = [
  { id: "O-1", category: "book", amountVnd: 100_000 },
];

const view1 = createReportView(version1);
const firstReport = view1.getReport();
// book -> 100000

const version2: ReadonlyArray<Order> = [
  ...version1,
  { id: "O-2", category: "book", amountVnd: 50_000 },
];

const view2 = createReportView(version2);
const secondReport = view2.getReport();
// book -> 150000

// view1 still describes the previous version.
```

### 9.1. Decisions to document in design

Before adding lazy evaluation or memoization, a designer should answer:

1. **When is the computation needed?** Is there genuinely a common path that does not use the result?
2. **Can it be recomputed?** Is the computation pure, or does it involve I/O, randomness, time, or hidden state?
3. **Within what scope is the result shared?** One call, one session, one data version, or the entire application?
4. **What invalidates the cache?** Input changes, configuration, prices, permissions, or business-rule versions?
5. **What do empty data, errors, and retries mean?** Should `undefined`, exceptions, or rejected Promises be cached?
6. **What are the result's size and lifetime?** Will the cache retain a large data tree that is no longer needed?
7. **When is the result forced?** Forcing points can cause errors to appear late, away from where the thunk was created.

There is no single optimal choice for all situations: higher-order functions, composition, immutable data, recursion, lazy evaluation, and Functor/Monad are all **thinking tools** in FP. Focusing on sound reasoning and well-organized side effects matters more than making every computation lazy.

## 10. Common pitfalls when simulating call by need

### Pitfall 1 — Creating a new thunk on every read

```ts
let calculations = 0;
function costly() {
  calculations += 1;
  return 7;
}

// Recreated each time: each thunk has its own cache.
const x = lazyOnce(costly)();
const y = lazyOnce(costly)();
// calculations === 2
```

**Fix:** Keep the same thunk if sharing is desired:

```ts
const shared = lazyOnce(costly);
const a = shared();
const b = shared();
// Two reads of the same cached value.
```

### Pitfall 2 — Assuming generators automatically memoize values

As seen, an iterator holds **traversal position**, not a saved copy of all elements read for other consumers. To let multiple consumers read the results, decide whether to recreate the generator or cache the materialized list.

### Pitfall 3 — Caching changing data without refresh rules

`lazyOnce(() => Date.now())` memoizes **the timestamp of the first thunk call**, not “the current time” on later calls. For deadline logic, pass time as an **input obtained from an outer layer**, or set an expiring cache policy.

### Pitfall 4 — Error caching differs from value caching

The `lazyOnce` helper in this lesson **retries** after a synchronous error, yet **memoizes a rejected Promise** because the Promise itself was returned normally from `compute`. The two behaviors do not contradict; they apply at different boundaries. In real implementations, specify retry contracts explicitly instead of relying on incidental implementation details.

### Pitfall 5 — A thunk forcing itself

```ts
let recursive!: () => number;
recursive = lazyOnce(() => recursive() + 1);

// recursive(); // Recursive forcing loop, causing stack overflow.
```

A full lazy runtime may include cycle detection (*black hole* detection). The simple helper here **lacks** that mechanism. Laziness does not make every recursive definition valid; an infinitely self-forcing computation can still fail to terminate.

### Pitfall 6 — Treating a memoized result as immutable when it can still be mutated

```ts
const getList = lazyOnce(() => [1, 2, 3]);

const listA = getList();
listA.push(4);

const listB = getList(); // [1, 2, 3, 4]
```

What is shared here is **the same array reference**. If one consumer mutates the array, later receivers observe the mutation. `ReadonlyArray` types, defensive copies, appropriate freezing, or immutable structures help define the contract; caching **does not create immutability automatically**.

## 11. Synthesis exercises and reasoning questions

### 11.1. Predicting evaluation counts

Do not run the code yet; calculate `calls` after each step yourself:

```ts
let calls = 0;

const work = () => {
  calls += 1;
  return 10;
};

function twice(fn: () => number): number {
  return fn() + fn();
}

const A = twice(work);
const B = twice(lazyOnce(work));
const C = lazyOnce(work);
const D = C();
const E = C();

// A === 20; calls === 2 after A
// B === 20; calls === 3 after B
// C created: calls still === 3
// D === 10; calls === 4 after D
// E === 10; calls still === 4
```

Explain why `B` only increments `calls` once, and why creating `C` has not incremented `calls`.

### 11.2. Predicting which expressions are forced

```ts
function firstIfTrue(
  flag: boolean,
  first: () => number,
  second: () => number,
): number {
  return flag ? first() : second();
}

const result = firstIfTrue(
  true,
  () => 100,
  () => {
    throw new Error("should not run");
  },
);
// result === 100
```

If parameters `first` and `second` are changed to type `number`, and two expressions producing those values are passed directly, what happens? State the impact of evaluating arguments before entering the function body.

### 11.3. Designing an appropriately scoped cache

An application generates a report from a transaction list. The report takes considerable time, yet only 20% of users open the statistics tab. Design:

- A pure function `buildReport(transactions)` accepting only valid data and returning the report.
- A thunk that computes only when the tab is opened.
- A mechanism ensuring reopening the tab multiple times for the **same data version** reuses the previous result.
- A rule to recreate or invalidate the cache when transaction data changes.
- Clear policies for report computation failure, two concurrent requests, and excessive memory retention by the report.

Evaluate the solution on: computation execution count, termination conditions, retained memory, data stability, and side-effect placement.

### 11.4. Concept-check questions

1. Both **call by name** and **call by need** defer computation. What makes their evaluation counts differ?
2. For `f(x) = 1`, how does passing a non-terminating expression make call by value differ from call by need?
3. Why can the result of `Date.now()` or a function reading a global variable cause memoization to alter behavior?
4. Is an already-created `Promise` the same as an uninvoked thunk? If not, why?
5. Why does calling `Array.from(iterator)` a second time on **the same iterator** not recompute from the beginning?
6. When can memoizing the result of a pure computation make a program use more memory?
7. What is the difference between **storing a value for a thunk** and **storing a table of results keyed by inputs**?
8. If a program requires recomputing fresh pricing data on each view, should you choose re-evaluation or caching? Which business conditions must be clarified before deciding?
9. Why are differences in when errors appear also considered semantic differences?
10. Can call by need be simulated with thunks in TypeScript? Which parts must still be managed by the programmer or a library?

**Lesson mastery criterion:** You can distinguish **computing upfront**, **deferring and recomputing**, and **deferring and sharing**; accurately predict forcing moments and execution counts; and understand that purity, side effects, termination, and memory determine when two evaluation strategies are genuinely equivalent. When applying this to software design, you know how to scope caches properly, choose refresh policies, and keep external actions at controllable boundaries.
