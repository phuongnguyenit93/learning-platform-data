# Eager evaluation and lazy evaluation

## Learning objectives

In functional programming, writing an expression and **computing the value of that expression** do not necessarily happen at the same time. After this lesson, you will be able to:

- Distinguish **eager evaluation** (*eager/strict evaluation*) from **lazy evaluation** based on when a computation is actually executed.
- Explain the difference between **call by value**, **call by name**, and **call by need**.
- Recognize whether `Array.map`, `filter`, `reduce`, generators, iterators, thunks, `Promise`, and conditional expressions in JavaScript/TypeScript compute immediately or defer computation.
- Build on-demand data pipelines, including with value-generating sources that have no definite ending point.
- Reason about purity, side effects, evaluation order, termination, execution time, and memory when choosing an evaluation strategy.

## 1. What does evaluating an expression mean?

**Evaluation** is the process of executing the steps needed to obtain the value of an expression. For example, the expression `3 * (4 + 2)` evaluates to `18`. In a larger program, the system must decide **when** to compute `4 + 2`: immediately when encountering the expression, or only when that value is actually used.

Distinguish two core ideas:

- **Eager evaluation:** evaluates an expression immediately at the moment execution rules require it, even if the result may not be used later. For functions passing arguments by value, arguments are usually computed before the function body runs.
- **Lazy evaluation:** defers computing an expression until the program actually needs the result (*demand*). Depending on the mechanism, the result may be recomputed or stored for reuse.

Consider a hypothetical function that only cares about its first argument:

```text
first(42, expensiveCalculation())
```

Under a call-by-value mechanism, `expensiveCalculation()` must be evaluated to produce the second argument before `first` runs. If the argument is passed as a deferred computation, `first` can return `42` without needing to evaluate the second argument.

**Important:** eager and lazy describe **when computation happens**, do not directly state whether a function is pure or not, and are not synonymous with *synchronous/asynchronous*. A deferred computation can still run synchronously when demanded; an asynchronous call can start work immediately.

## 2. Argument-passing models: value, name, need

Consider the computation `f(x) = x + x` with argument `expensive()`. Three models are commonly compared as follows:

| Mechanism | When is `expensive()` evaluated? | If `x` is used twice | If `x` is not used |
| --- | --- | --- | --- |
| **Call by value** | Before running the body of `f` | Computed once; the computed value is passed | Argument is still evaluated before the call |
| **Call by name** | Each time the body of `f` needs the value of `x` | May be computed twice | Does not need to be computed |
| **Call by need** | The first time the body of `f` needs `x` | Computed once, then the memoized result is used | Does not need to be computed |

**Call by need** is usually what learners refer to when talking about *lazy evaluation with result sharing*. Call by name also defers, but does not memoize by default. This caching is called **memoization**.

In JavaScript/TypeScript, ordinary function calls are **call by value** in the sense that argument expression values are determined before entering the function body. For objects, the passed value is a reference to the same object; that does **not** mean the language uses call by reference in the sense that a parameter is an assignable alias for the caller's variable.

### 2.1. Call by value: unused parts are still evaluated

```ts
function first(a: number, _b: number): number {
  return a;
}

function fail(): number {
  throw new Error("The argument was evaluated");
}

// In JavaScript, fail() runs before first() starts:
// first(42, fail()); // Throws an error
```

Changing how the second argument is passed to a zero-parameter function can explicitly defer computation:

```ts
function firstDeferred(a: number, _getB: () => number): number {
  return a;
}

const result = firstDeferred(42, () => fail());
// result = 42; fail() is not called.
```

The function `() => fail()` is a **thunk**: a function wrapping a computation so it only runs when called. This example shows how to *simulate* laziness at an API boundary in a language that evaluates function arguments by value.

### 2.2. Thunk without default memoization

```ts
let computations = 0;

const compute = (): number => {
  computations += 1;
  return 21;
};

const twice = (getValue: () => number): number =>
  getValue() + getValue();

const a = twice(compute); // 42
// computations = 2; the thunk was called twice.
```

This behaves similarly to *call by name*: each time the result is needed, we invoke the thunk again. Incrementing `computations` only serves to illustrate the number of executions; it is itself a side effect, so `compute` is **not** a pure function.

### 2.3. Memoized thunk: close to call by need

```ts
function lazy<T>(factory: () => T): () => T {
  let evaluated = false;
  let cachedValue: T | undefined;

  return () => {
    if (!evaluated) {
      cachedValue = factory();
      evaluated = true;
    }

    return cachedValue as T;
  };
}

computations = 0;
const getOnce = lazy(compute);

getOnce(); // 21, computations = 1
getOnce(); // 21, computations is still = 1
twice(getOnce); // 42, computations is still = 1
```

The two variables `evaluated` and `cachedValue` are encapsulated in a closure. The `evaluated` flag allows accurately storing even the case where `factory()` returns `undefined`, instead of using `undefined` to infer whether it has been computed.

The version above only **caches successful results**: if `factory()` throws an error, the flag is not set and the next call will attempt to recompute. If you need to memoize errors as well, handle multiple concurrent requests, cancel tasks, or bound cache lifetime, you must design a clearer mechanism. This is an illustrative utility, not a full implementation of a language's lazy semantics.

## 3. Strictness can vary across language constructs

We should not label all of JavaScript as “everything is eager.” JavaScript uses strict evaluation for ordinary function arguments, but many control constructs **only evaluate the needed branch**.

```ts
const loggedIn = true;

const message = loggedIn
  ? "Welcome"
  : fail(); // Does not run fail() because the condition is true.

false && fail(); // Does not evaluate the right-hand side.
true || fail();  // Does not evaluate the right-hand side.

const nullableLabel = (): string | null => "value";
const chosen = nullableLabel() ?? fail();
// chosen = "value"; the right-hand side does not run because the left-hand side is not null/undefined.
```

For `&&`, `||`, and `??`, the language has **short-circuit evaluation**. `&&` does not evaluate the right-hand side when the left-hand side is falsy; `||` skips the right-hand side when the left-hand side is truthy; `??` skips it when the left-hand side is neither `null` nor `undefined`. These operators return **the value of the selected operand**, not always a boolean.

Meanwhile, `Array.map`, `Array.filter`, and `Array.reduce` run their callbacks immediately when called on the elements they process:

```ts
const numbers = [1, 2, 3, 4];

const squares = numbers.map((x) => x * x);
// squares = [1, 4, 9, 16]; all four elements have been computed.

const biggerThanFive = squares.filter((x) => x > 5);
// biggerThanFive = [9, 16]; all four results were checked.
```

`map` here is **declarative about how data is transformed**, yet still **eager in execution timing**. Declarativeness, purity, and laziness are three dimensions to distinguish.

## 4. Generators and iterators: on-demand data processing in JavaScript

JavaScript is not lazy by default for function calls, but supports **iterators** and **generators** to produce values on demand. A generator's body begins executing when the consumer calls `next()`, then pauses at `yield`.

```ts
function* countdown(): Generator<number> {
  console.log("Starting value generation");
  yield 3;
  yield 2;
  yield 1;
}

const iterator = countdown();
// Nothing printed yet: creating the iterator has not run the generator body.

iterator.next(); // Prints log; returns { value: 3, done: false }.
iterator.next(); // Returns { value: 2, done: false }.
```

Generators defer computation **after** pause points. However, each iterator holds **iteration state**: calling `next()` again advances it further. This is hidden state inside the iterator mechanism, even if the input transformation part can be written with pure functions.

### 4.1. Building a lazy pipeline from higher-order functions

We write transformations that accept `Iterable<T>` and return a generator. Each step only requests an element from the source when downstream actually demands a new value:

```ts
function* integersFrom(start = 1): Generator<number> {
  for (let n = start; ; n += 1) {
    yield n;
  }
}

function* mapIter<A, B>(
  source: Iterable<A>,
  transform: (item: A) => B,
): Generator<B> {
  for (const item of source) {
    yield transform(item);
  }
}

function* filterIter<A>(
  source: Iterable<A>,
  predicate: (item: A) => boolean,
): Generator<A> {
  for (const item of source) {
    if (predicate(item)) yield item;
  }
}

function* takeIter<A>(
  source: Iterable<A>,
  count: number,
): Generator<A> {
  if (!Number.isInteger(count) || count < 0) {
    throw new RangeError("count must be a non-negative integer");
  }

  if (count === 0) return;

  let taken = 0;
  for (const item of source) {
    yield item;
    taken += 1;
    if (taken === count) break;
  }
}

const evens = filterIter(integersFrom(1), (x) => x % 2 === 0);
const squaresOfEvens = mapIter(evens, (x) => x * x);
const firstFive = Array.from(takeIter(squaresOfEvens, 5));

// firstFive = [4, 16, 36, 64, 100]
```

We have defined a source capable of generating unbounded numbers, yet only consumed enough elements to find the first five even numbers. The result array is finite with five elements; the pipeline does not pre-create an infinite array. The filter has to inspect odd numbers to find even ones: **taking five outputs does not necessarily mean computing only five inputs**.

```mermaid
flowchart LR
    S["Source 1, 2, 3, ..."] --> F["filter: even numbers only"]
    F --> M["map: square"]
    M --> T["take: 5 results"]
    T --> R["[4, 16, 36, 64, 100]"]
```

**Note on consumption:** `Array.from(iterable)` constructs an array by pulling elements until the iterator finishes. With `Array.from(integersFrom())`, traversal does not terminate and can consume resources until the program hits a limit; do not run it on an unbounded source without `take` or another stopping condition.

### 4.2. A lazy pipeline is not synonymous with pure computation

```ts
function* withLogging(): Generator<number> {
  console.log("Generating 1");
  yield 1;
  console.log("Generating 2");
  yield 2;
}

const stream = withLogging();
// No log yet.

stream.next(); // Logs "Generating 1".
stream.next(); // Logs "Generating 2".
```

Side effects are only **deferred** until the consumer requests an element, not eliminated. Similarly, `filterIter` and `mapIter` can invoke callbacks with side effects. In FP design, keep `transform`/`predicate` functions pure when possible and place logging, I/O, and storage at orchestration boundaries.

A typical generator object is a **single-pass** iterator. If you want two independent traversals, create **two new iterators** from a generator function instead of reusing an already consumed iterator. This affects API design because a lazy data stream can have behavior that depends on a previous read.

## 5. How is lazy evaluation different from asynchronous execution?

**Lazy** answers: *has computation started yet?* **Asynchronous** answers: *how does the program receive the result and continue work while the task is not yet finished?* These two properties are independent.

In JavaScript, the executor function passed to `new Promise(...)` runs **immediately when the Promise is created**, even if nobody has registered `.then()` or `await` yet:

```ts
const job = new Promise<number>((resolve) => {
  console.log("Executor runs immediately");
  resolve(42);
});

// The log has already appeared; await is not the operation that triggers the executor.
```

Similarly, calling `fetch(url)` normally initiates the network request upon invocation; merely not having `await`ed the result yet does not mean the request has not started. To **defer initialization**, you can pass in a task-creating function:

```ts
type User = Readonly<{ id: string; name: string }>;

async function loadUser(id: string): Promise<User> {
  const response = await fetch(`/api/users/${encodeURIComponent(id)}`);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return (await response.json()) as User;
}

const deferredRequest = () => loadUser("u-123");
// No network request on this line yet.

// At the execution boundary, the consumer calls:
// const user = await deferredRequest();
```

After calling `deferredRequest()`, the asynchronous work begins; a subsequent call will start a **new task**. If you want to share the same request across multiple consumers, you need a Promise caching or memoization policy, along with error handling and cache invalidation. Therefore, “lazy” and “async” should not be used interchangeably.

## 6. Relationship to functional programming, pure functions, and composition

Concepts in FP address different questions:

| Concept | Concerned with | Can it combine with eager/lazy? |
| --- | --- | --- |
| **Pure function** | Same inputs produce the same observable result; no side effects | Yes; purity does not dictate invocation timing |
| **Immutable data** | Do not mutate existing data after creation | Yes; immutable values can still be computed eagerly or on demand |
| **Higher-order function** | Accepts or returns functions | Yes; `Array.map` is typically eager, `mapIter` is lazy |
| **Composition** | Combines transformations into a larger transformation | Yes; a lazy pipeline only executes the part demanded by the consumer |
| **Recursion** | Defines a problem via base cases and subproblems | Yes; in lazy languages, recursive structures can be unfolded incrementally |
| **Functor/Monad** | Represents transforming and chaining computations in a context according to specific laws | Does not dictate an evaluation strategy by itself; must check the specific API and runtime |

For example, `map` on a data type might return an immediately evaluated new structure, or a description of a computation to run later. Simply seeing the keyword `map` or `flatMap` is not enough to conclude laziness. Functor/Monad laws describe the meaning of composition, while evaluation strategy and side effects depend on implementation semantics.

When transformation functions are pure, changing when computation happens is usually easier to reason about because no logs or external state updates appear at different times. Even so, changing the evaluation strategy can still affect **termination, error timing, and resource usage**.

## 7. Lazy languages: Haskell examples and handling infinite lists

Haskell uses **non-strict semantics**, and common implementations apply a mechanism akin to **call by need** for suitable expressions. A program can describe a list with no final element yet only evaluate as many elements as the consumer actually demands.

```haskell
-- Haskell: [1..] is an ascending list of integers with no end point.
take 5 (map (*2) [1..])
-- [2,4,6,8,10]

take 3 (filter even [1..])
-- [2,4,6]
```

`take` requests a bounded number of elements; `map` and `filter` satisfy it incrementally. We do not have to construct the entire source list upfront. These examples illustrate **lazy data combined with a consumer that has finite demand**.

### 7.1. Right fold and laziness

An important characteristic of `foldr` on lazy lists: the combining function receives the result of the tail **as a computation that can be deferred**. If the combining function does not need the tail, the fold can complete even with an infinite tail remaining.

```haskell
foldr (||) False (True : repeat False)
-- True
```

The `(||)` operator only needs its left-hand side when it is `True`; `foldr` does not have to traverse all the `False` values in the tail. **However, not every `foldr` terminates on infinite data**: for example, summing the entire sequence of natural numbers has no finite result to return.

Conversely, `foldl` usually needs to reach the end of the list to return the final accumulated value, so it is unsuitable for completing an aggregation over an infinite list. For large finite lists in Haskell, lazy `foldl` can also accumulate many unevaluated thunks; `foldl'` in `Data.List` forces evaluation of the accumulator across steps and is usually better suited for sums and counts.

**Do not apply this directly to `Array.reduceRight` in JavaScript.** `reduceRight` still traverses a finite array from right to left under an eager API; it does not accept an infinite lazy list and does not automatically short-circuit like the Haskell example.

## 8. When evaluation strategy changes observable results

In an ideal model with pure computations, normal termination, and unbounded resources, eager and lazy can produce **the same output value**. In real applications, important differences appear in the following cases.

### 8.1. Non-terminating computations

```haskell
-- Haskell: the second argument is not used.
const 42 undefined
-- 42
```

Haskell does not force evaluation of `undefined` to execute `const 42`, because the second argument is unused. In JavaScript, `first(42, fail())` throws an error before entering the function. This illustrates **evaluation strategy**, not advice to rely on error expressions or infinite loops for program control flow.

### 8.2. Side effects and occurrence order

If two computations write logs or update the same external data, deferring one can cause logs to appear later, fewer times, or not at all. Memoization can also reduce I/O count but may retain stale results. Therefore:

- Keep pure business computations inside the pipeline so evaluation strategies are easier to swap.
- Separate the moment of **declaring work** from the moment of **executing I/O** with clear API names and call boundaries.
- If an action must happen exactly once, do not infer from laziness that it will execute exactly once; establish explicit contracts for invocation count, retries, cancellation, and caching.

### 8.3. Exceptions and error-handling timing

A lazy pipeline may successfully yield several elements and then throw an error on the next element. Conversely, an eager `Array.map` may throw an error while building the array, before the consumer ever receives the result array. Calling code needs to identify where the pipeline is actually **consumed** to place error handling appropriately.

## 9. Performance: computing less is not always better

Typical differences lie in the amount of work required and the amount of intermediate data retained.

| Scenario | Eager | Lazy | Practical trade-off |
| --- | --- | --- | --- |
| Only need the first 10 results of a very large set | May process the entire set upfront | Can stop after 10 results | Lazy saves work if both pipeline and source support early stopping |
| Need all results and reuse them multiple times | Computed once, accessed directly | May incur iterator, thunk, and cache overhead | Eager can be simpler and faster |
| Processing a streaming event source | Requires batching or buffering data | Uses iterators/streams to process incrementally | Must manage backpressure and resource lifecycles |
| Holding references to upstream data | Intermediate arrays can consume memory | Thunks/closures can also retain references for a long time | Lazy does not guarantee low memory usage |
| Input has no definite end point | Cannot build the entire array upfront | Can read a finite prefix | Still requires bounds, stopping conditions, or finite demand |
| Invoking callbacks with side effects | Usually occurs when producing results | Occurs when consuming results | Execution order and frequency can change |

### 9.1. Memory issues: retaining thunks, retaining the head of a sequence

Laziness can reduce the number of created elements, but can also retain deferred expressions, closures, and unreleased source data. In some runtimes, holding a reference to the head of a lazy list can prevent the garbage collector from reclaiming already-processed parts. In Haskell, a non-strict `foldl` chain can build up a large *thunk chain*.

In JavaScript, generators can hold local variables, connections, handles, or inner iterators until finished or closed. When stopping consumption early, pay attention to resource lifecycles; `for...of` normally calls the iterator's `return()` method on early exit, and `try/finally` inside a generator is useful for releasing resources:

```ts
function* resourceExample(): Generator<number> {
  console.log("Open resource");
  try {
    yield 1;
    yield 2;
  } finally {
    console.log("Close resource");
  }
}

for (const value of resourceExample()) {
  console.log(value);
  break;
}
// Open resource -> 1 -> Close resource
```

The example uses logs in place of a real resource to demonstrate the closing mechanism. If a consumer holds onto an iterator without finishing or calling `return()`, you cannot assume `finally` will run immediately when it is no longer used.

### 9.2. Complexity cannot be concluded from the word “lazy” alone

A `filter` pipeline may have to read many source elements before finding the first valid element. A pure `map` step can still be expensive per element. If memoization retains every computed result, memory cost grows with the number of elements seen.

Therefore, compare **the amount of data actually consumed**, **per-step cost**, **iteration count**, **retained memory**, and **resource release**. Only benchmark with inputs and constraints similar to the application when performance optimization is needed.

## 10. How to choose eager or lazy in software design

A practical decision process:

1. **Determine output demand.** Does the consumer need all results immediately, or only a prefix, a first result, or results on demand?
2. **Determine source characteristics.** Is the data small/finite, very large, arriving continuously, or potentially infinite? Is reading the source expensive in I/O or resources?
3. **Determine callback behavior.** Are transformation functions pure? Are there logs, errors, randomness, clocks, data writes, or network calls?
4. **Check repeatability.** Does the consumer traverse the results multiple times? Is a single-use iterator sufficient, or is caching / creating fresh iterators needed?
5. **Set stopping conditions and resource release.** With lazy evaluation, any potentially non-terminating source needs a finite consumption policy or timely stopping.
6. **Measure when necessary.** Choose for correctness and clarity first; benchmark with realistic data when optimizing resources.

For example, with 20 items in a shopping cart, eager `array.map(...).reduce(...)` is usually clear and fast enough. With millions of records where only the first 5 valid records are needed, an iterator/stream pipeline can avoid creating unnecessary intermediate arrays. For a summary report aggregating all data, a lazy source still needs to traverse everything if business requirements demand full results; the main benefit may come from streaming and reducing buffer memory.

## 11. Common misconceptions

1. **“Functional programming always evaluates lazily.”** False. Many languages and APIs supporting FP are eager; JavaScript's `Array.map` is an example.
2. **“Lazy means it never computes.”** Lazy only defers until there is demand. If the consumer demands all results, the computation still has to run.
3. **“Using `Promise` means lazy.”** A Promise represents an asynchronous result; creating a Promise or calling an API usually starts the work immediately.
4. **“Passing a callback is equivalent to call by need.”** A callback only defers work; if called twice, the computation can run twice. Call by need also requires result sharing.
5. **“Using generators makes code pure.”** Generators have traversal state and can contain side effects. Laziness and purity are independent.
6. **“Lazy always saves memory.”** Thunks, closures, caches, or retained source data can increase memory usage.
7. **“`reduceRight` is like `foldr` in a lazy language.”** JavaScript's `Array.reduceRight` processes a finite array under an eager API; `foldr` on a lazy list can exploit finite demand.
8. **“If computations produce the same value, eager/lazy are equivalent in all cases.”** Error timing, side effects, termination, and resource usage can differ.

## 12. Self-check exercises

**Exercise 1 — Predict computation count.** Given the code below, determine what `calls` equals after three calls to `get()`; then replace `get = () => expensive()` with `get = lazy(expensive)` and explain the difference:

```ts
let calls = 0;
const expensive = () => { calls += 1; return 7; };
const get = () => expensive();

get();
get();
get();
```

**Exercise 2 — Compare pipelines.** Given `const nums = [1, 2, 3, 4, 5]`, write an eager version (`filter` then `map`) and a lazy version (`filterIter` then `mapIter`) to square the odd numbers. If only the first result is taken, which version can avoid processing the rest?

**Exercise 3 — Distinguish async/lazy.** Why might `const p = fetch(url)` have already started I/O even without `await p`? Change the API so the consumer decides when to initiate the task.

**Exercise 4 — Different behaviors.** Explain why `first(42, fail())` throws an error while `firstDeferred(42, () => fail())` does not. If `firstDeferred` starts calling `_getB()`, what changes?

**Exercise 5 — Unbounded data.** Starting from `integersFrom(1)`, use `filterIter`, `mapIter`, and `takeIter` to get the first four cubes of numbers divisible by `3`. Explain why `Array.from(integersFrom(1))` should not be used.

### Guided answers

- Exercise 1: an uncached thunk makes `calls = 3`; `lazy(expensive)` makes `calls = 1` after three calls if the computation succeeds.
- Exercise 2: the final result is `[1, 9, 25]`; the lazy pipeline can stop after receiving the first element, whereas the `Array.filter(...).map(...)` chain has already traversed and produced the results immediately.
- Exercise 3: `await` receives the result, it does not initiate a prior call; pass `() => fetch(url)` to defer the invocation.
- Exercise 4: call by value evaluates `fail()` beforehand; a thunk defers throwing the error until it is invoked.
- Exercise 5: result `[27, 216, 729, 1728]`, corresponding to `3³`, `6³`, `9³`, `12³`; the source has no end point so output count must be bounded.

## Conclusion

**Eager evaluation** performs computation when expressions are required in strict execution flow; **lazy evaluation** defers until there is demand and may memoize results to avoid recomputation. Functional programming's mindset lets us describe value transformations clearly, without forcing every program to be lazy. Choose a strategy based on consumption demand, purity, termination, execution count, memory cost, and side-effect boundaries; doing so allows combining eager and lazy intentionally within the same design.
