# Deferring computations with zero-argument functions or data structures

In the **Evaluation and laziness** chapter of the **FUNCTIONAL_PROGRAMMING** module, an important question is: **when is an expression actually computed?** Describing *what to compute* and deciding *when to compute it* are two distinct decisions. Separating them helps programs avoid unnecessary work, represent data that can be generated on demand, and manage side-effect boundaries.

The simplest technique to defer a computation in a normally strict-evaluating language like JavaScript/TypeScript is **wrapping the expression in a zero-argument function** (a thunk). A more general approach is designing a **lazy data structure**, in which the next portion of data is only created when someone asks for it.

This lesson focuses on the language model of Functional Programming: pure expressions, higher-order functions, immutability, recursion, lazy evaluation, and reasoning about side effects. The techniques here also serve as a foundation for understanding more abstract interfaces for computations later on; there is no need to learn Functor or Monad before mastering deferral.

## Learning objectives

After this lesson, you will be able to:

1. Explain the difference between **eager/strict evaluation** and **lazy/deferred evaluation**.
2. Use a zero-argument function to defer an expression and know the exact moment the expression executes.
3. Distinguish a thunk that recomputes on every call from a thunk with **memoization**, including when valid results are `0`, `false`, or `undefined`.
4. Build sequences of elements on demand using **generators** or **lazy data structures**, avoiding upfront generation of all data.
5. Identify risks related to hidden dependencies, side effects, exceptions, memory, latency, and asynchrony.

## 1. Eager evaluation and deferred evaluation

In JavaScript/TypeScript, arguments of an ordinary function call are **evaluated before the function receives those arguments**. If we write an expensive computation as an argument, the computation runs even if the function never uses the result afterward.

~~~ts
function expensiveDetail(): string {
  console.log("Computing detail");
  return "Analysis report";
}

function renderCard(showDetail: boolean, detail: string): string {
  return showDetail ? detail : "Summary only";
}

renderCard(false, expensiveDetail());
// Prints: "Computing detail"
// Returns: "Summary only"
~~~

The `renderCard` function ignores the detail content, yet the call `expensiveDetail()` already ran **before** `renderCard` started. This is a consequence of eager argument evaluation, not a bug in the conditional operator.

To defer, replace the computed value with **a recipe that can be called later**:

~~~ts
type Thunk<T> = () => T;

function renderCardLazy(
  showDetail: boolean,
  makeDetail: Thunk<string>,
): string {
  return showDetail ? makeDetail() : "Summary only";
}

renderCardLazy(false, () => expensiveDetail());
// Prints nothing; only returns: "Summary only"

renderCardLazy(true, () => expensiveDetail());
// Prints: "Computing detail"; returns: "Analysis report"
~~~

The function **() => expensiveDetail()** can be created immediately without calling `expensiveDetail`. The computation only runs when the receiver calls **makeDetail()**. We have shifted the responsibility of deciding *when* from the expression creator to the expression consumer.

### Two moments to distinguish

| Moment | What happens? |
| --- | --- |
| Creating a thunk: `const later = () => compute()` | Creates a function object; the body of `compute` has not run yet |
| Forcing evaluation (*force*): `later()` | Executes the function body, returning a result or producing an error/side effect |

In real code, the name **delay** often refers to creating a thunk; **force** or **run** often refers to executing a thunk. These are conceptual model names, not special JavaScript keywords.

### Not every expression is evaluated immediately

JavaScript already has operators that **only evaluate the needed branch**. For example:

~~~ts
const value: string | null = "Available";

const result = value ?? expensiveDetail();
// expensiveDetail() does not run because value is neither null nor undefined

const canShow = false;
const selected = canShow ? expensiveDetail() : "Hidden";
// Only the "Hidden" branch is evaluated
~~~

These are built-in *short-circuit* cases. Thunks are useful when we want to design an API capable of deferring or passing a computation elsewhere.

## 2. Zero-argument functions (thunks): deferring an expression

A **thunk** is a function typically taking no parameters, representing a computation that can be performed later:

~~~ts
type Thunk<T> = () => T;

const calculateLater: Thunk<number> = () => 6 * 7;

// The expression in the function body has not been computed yet.
const answer = calculateLater(); // 42
~~~

The type **Thunk<T>** answers the question: “When forcing execution of this computation, what kind of value do we receive?” It also turns a computation into a **first-class value**: it can be stored in a variable, passed as a parameter, returned from a function, and stored in data structures.

### 2.1. Choosing one of two computations

~~~ts
function choose<T>(
  condition: boolean,
  onTrue: Thunk<T>,
  onFalse: Thunk<T>,
): T {
  return condition ? onTrue() : onFalse();
}

const label = choose(
  true,
  () => "Eligible",
  () => expensiveDetail(),
);

console.log(label); // "Eligible"; does not call expensiveDetail
~~~

Here the two calls are **described** first, and `choose` decides to execute only one of them. If results were passed directly such as `choose(true, "Eligible", expensiveDetail())`, TypeScript would reject it because the parameters must be functions; semantically, `expensiveDetail` would run too early.

### 2.2. Deferring does not mean computing once

~~~ts
let runs = 0;

const counterThunk: Thunk<number> = () => {
  runs += 1;
  return runs;
};

console.log(counterThunk()); // 1
console.log(counterThunk()); // 2
console.log(runs);           // 2
~~~

A thunk only defers **when** computation occurs; by default, **each call recomputes**. If the computation has side effects, each call may also produce new side effects. If the expression is pure, multiple calls with the same stable data return the same value, though still incurring repeated cost.

### 2.3. Closures can capture changing dependencies

~~~ts
let rate = 0.1;
const calculateTax: Thunk<number> = () => 100 * rate;

rate = 0.2;
console.log(calculateTax()); // 20, not 10
~~~

The function retains access to the `rate` variable in the enclosing environment rather than snapshotting the value of `rate` when the thunk was created. This is very important: deferring can **lengthen the gap between declaring intent and executing computation**, making hidden dependencies harder to spot.

To fix values, pass data through parameters of a factory function:

~~~ts
function taxThunk(amount: number, rate: number): Thunk<number> {
  return () => amount * rate;
}

let currentRate = 0.1;
const fixedTax = taxThunk(100, currentRate);

currentRate = 0.2;
console.log(fixedTax()); // 10
~~~

The `number` parameters in the example are values passed in when creating the thunk. With objects or arrays, a closure can still hold a **reference** to data mutated elsewhere. If pure computation is required, ensure input data is managed immutably or take an appropriate snapshot.

## 3. Laziness and memoization are two different decisions

A computation is called **lazy** when it is only executed on demand. **Memoization** is the mechanism of keeping a computation's result so subsequent requests do not have to recompute it.

| Evaluation style | When is it computed? | Second call |
| --- | --- | --- |
| Eager | Immediately where the expression is created | Already has the precomputed value |
| Unmemoized thunk | When the thunk is called | Recomputes |
| Memoized thunk (*call-by-need* in a simple model) | On the first call | Uses the stored result |

This distinction relates to evaluation strategies in language theory:

- **Call-by-value:** evaluates arguments before calling the function, common in JavaScript.
- **Call-by-name:** an expression is deferred and can be recomputed each time it is used; a thunk typically simulates the core of that behavior.
- **Call-by-need:** defers and **shares the result after the first evaluation**; it can be pictured as a thunk plus a cache.

A manual thunk does not turn the entire JavaScript language into a lazy language. Only the places we actively wrap are deferred.

### 3.1. Creating a single-evaluation memoized thunk

~~~ts
function memoThunk<T>(produce: Thunk<T>): Thunk<T> {
  let ready = false;
  let stored!: T;

  return () => {
    if (!ready) {
      const computed = produce();
      stored = computed;
      ready = true;
    }
    return stored;
  };
}

let evaluations = 0;

const result = memoThunk(() => {
  evaluations += 1;
  return 21 * 2;
});

console.log(evaluations); // 0
console.log(result());    // 42
console.log(result());    // 42
console.log(evaluations); // 1
~~~

The first call to `result()` runs `produce`, stores the value, and sets the `ready` flag to `true`. Subsequent calls reuse `stored`. A **separate `ready` flag** is necessary: valid values can be `0`, `false`, empty string, or `undefined`; a truthy check cannot be used to decide whether it has been computed.

This example intentionally **only stores successful results**. If `produce` throws an exception, `ready` remains `false`; the next call will retry. Another mechanism might memoize exceptions as well. Depending on the problem, both are reasonable, but the contract must be chosen explicitly.

### 3.2. When can memoization cause bugs?

If a thunk reads the current time, changing exchange rates, or updatable state, memoizing will produce a **stale** value on subsequent calls:

~~~ts
let exchangeRate = 25_000;

const cachedRate = memoThunk(() => exchangeRate);
console.log(cachedRate()); // 25000

exchangeRate = 26_000;
console.log(cachedRate()); // Still 25000
~~~

The result is not wrong relative to a contract of “take one snapshot and reuse it,” but it will be wrong if the user expects “always return the latest exchange rate.” Therefore, a cache needs **a lifetime scope, invalidation rules**, and conditions ensuring data stability.

A thunk memoizing a large value can also keep that object in memory for a long time. If a consumer mutates the returned object, subsequent reads will observe that mutation. Memoizing a result **does not automatically guarantee immutability**.

## 4. Deferral at the data structure level

A thunk defers a single computation. A lazy data structure defers **parts of a dataset**: instead of preparing all N elements upfront, the program creates elements only when requested. This is especially useful for very large sequences, pagination, or potentially infinite sequences.

### 4.1. Generators in JavaScript/TypeScript

Generators are declared with **function\***. The function body does not run immediately when called to create a generator object; it runs incrementally as the consumer requests the next element via `next()` or iteration.

~~~ts
function* numbers(): Generator<number> {
  console.log("Starting generator");
  yield 10;
  console.log("Creating next element");
  yield 20;
}

const sequence = numbers(); // Prints nothing yet

console.log(sequence.next().value);
// Prints "Starting generator", then prints 10

console.log(sequence.next().value);
// Prints "Creating next element", then prints 20
~~~

**yield** outputs a value and pauses execution. The next `next()` resumes from the pause point. This separates the **production** process from the **consumption** moment.

### 4.2. Infinite sequences while taking only what is needed

~~~ts
function* naturals(): Generator<number> {
  let n = 1;
  while (true) {
    yield n++;
  }
}

function* filterLazy<T>(
  source: Iterable<T>,
  predicate: (value: T) => boolean,
): Generator<T> {
  for (const item of source) {
    if (predicate(item)) yield item;
  }
}

function* mapLazy<A, B>(
  source: Iterable<A>,
  transform: (value: A) => B,
): Generator<B> {
  for (const item of source) {
    yield transform(item);
  }
}

function* takeLazy<T>(
  count: number,
  source: Iterable<T>,
): Generator<T> {
  if (count <= 0) return;

  let taken = 0;
  for (const item of source) {
    yield item;
    taken += 1;
    if (taken >= count) return;
  }
}

const firstThreeEvenSquares = [
  ...takeLazy(
    3,
    mapLazy(
      filterLazy(naturals(), n => n % 2 === 0),
      n => n * n,
    ),
  ),
];

console.log(firstThreeEvenSquares); // [4, 16, 36]
~~~

The `naturals` sequence has no ending point, yet the program only needs the natural numbers from **1 to 6** to find the first three even numbers, square them, and collect the result. No infinite array is pre-allocated, and millions of subsequent elements are not computed.

An essential condition is having a **finite consumer** like `takeLazy(3)`. Attempting to turn all of `naturals` into an array, such as `[...naturals()]`, will not terminate and will continue consuming resources.

In the snippet above, `mapLazy`, `filterLazy`, and `takeLazy` only start iterating when the outer array uses spread syntax to consume the data. The generator functions themselves remain code that is **run on demand**, so they can be composed without generating intermediate arrays.

### 4.3. A generator object differs from a repeatable iterable source

~~~ts
const once = naturals();

console.log(once.next().value); // 1
console.log(once.next().value); // 2

const again = naturals();
console.log(again.next().value); // 1
~~~

**once** holds the current iteration position and has already consumed elements. Each call to `naturals()` creates **a new generator object** and starts from 1. Therefore, if an API needs to run the same pipeline multiple times, manage how new iterators are created or store results when needed. Do not assume every `Iterable` can be re-read from the start: a generator object is a single-pass iterator by its state.

## 5. Lazy linked structures: deferring the tail

Generators are just one way to build lazy sequences. We can also represent data with a structure where the **head** is already present, while the **tail** is a thunk invoked to produce the remainder.

~~~ts
type Thunk<T> = () => T;

type Stream<T> = Readonly<{
  head: T;
  tail: Thunk<Stream<T>>;
}>;

function from(start: number): Stream<number> {
  return {
    head: start,
    tail: () => from(start + 1),
  };
}

function takeStream<T>(stream: Stream<T>, count: number): T[] {
  const result: T[] = [];
  let current = stream;

  for (let i = 0; i < count; i++) {
    result.push(current.head);
    if (i + 1 < count) current = current.tail();
  }

  return result;
}

const counting = from(1);
console.log(takeStream(counting, 5)); // [1, 2, 3, 4, 5]
~~~

When calling `from(1)`, only the first node is created: `head = 1`, and `tail` holds the **recipe** to create node 2. If `tail()` is called, node 2 and a recipe for node 3 are created. For operations that only need a finite number of elements, we do not need to create the entire infinite sequence.

~~~text
Creating from(1):

[head: 1 | tail: () => from(2)]
                   |
                   +-- next node not yet created

After calling tail():

[head: 1 | tail: thunk] --> [head: 2 | tail: thunk]
                                           |
                                           +-- node 3 not yet created
~~~

**Note:** this `Stream` example has data **with no terminating node**. A lazy list that can be finite typically must add an empty/nil case to the data type and handle it during traversal. The example focuses on deferring the tail to clarify the mechanism.

### 5.1. Recreate the tail or memoize the tail?

In the version above, calling **counting.tail()** twice can create **two new nodes** both with `head = 2`. They are not a single shared object. To share the next node, wrap the tail thunk with `memoThunk` written in section 3:

~~~ts
function fromCached(start: number): Stream<number> {
  const next = memoThunk(() => fromCached(start + 1));

  return {
    head: start,
    tail: next,
  };
}

const stream = fromCached(1);
const secondA = stream.tail();
const secondB = stream.tail();

console.log(secondA === secondB); // true
~~~

We have two distinct properties:

- **Lazy:** the next node is not created when only the current node is created.
- **Sharing/memoization:** once created, the next node is shared across accesses.

This is the foundational intuition behind many lazy data structures in functional programming languages. Even so, memoizing every node can also **retain memory** for segments of the sequence the application no longer needs if references to the root remain.

## 6. Deferring computation differs from asynchronous execution

Three concepts are easily conflated:

| Concept | Answers the question | Example |
| --- | --- | --- |
| Lazy/deferred | When does computation start? | `() => calculate()` |
| Asynchronous | When is the result or response available? | `Promise`, `await` |
| Memoized | Does it recompute on subsequent calls? | `memoThunk(compute)` |

A computation can be **lazy yet synchronous**, such as `() => 2 + 2`. It can also be **eager yet asynchronous**, such as a Promise that starts work immediately upon creation. Or it can be **lazy and asynchronous**, if a thunk only initiates I/O when invoked.

### 6.1. Ordinary Promises do not automatically make work lazy

~~~ts
const promise = new Promise<number>(resolve => {
  console.log("Executor runs immediately");
  resolve(42);
});

// Log appears immediately at new Promise, even before await.
async function getValue(): Promise<number> {
  return 42;
}

const started = getValue(); // The async function has already been called
~~~

The executor passed to the `Promise` constructor is invoked **synchronously when creating the Promise**. An `async` function body also starts running when called and runs until it hits an appropriate suspension point; you cannot conclude from the `Promise` type that work is deferred.

### 6.2. Using a thunk returning a Promise to defer starting I/O

~~~ts
type Task<T> = () => Promise<T>;

// Illustrative example in an environment with fetch.
const loadReport: Task<string> = async () => {
  const response = await fetch("/api/report");
  if (!response.ok) {
    throw new Error("Failed to load report");
  }
  return response.text();
};

// Creating loadReport has not sent an HTTP request yet.
// const report = await loadReport(); // Calling it starts sending the request
~~~

The **Task<T>** type here is just a name we define for a function returning a Promise; JavaScript has no built-in `Task` type like this. By representing work as a value, we can pass it into a scheduler, conditional check, or retry handler.

Calling `loadReport()` twice may by default start two HTTP requests. Memoizing an **in-flight Promise** allows callers to share a single execution; however, error handling, cancellation, cache lifetime, and retries must be designed deliberately. Memoizing a failed Promise long-term can cause retries to immediately receive the same stale error.

### 6.3. Side effects become dependent on when evaluation is forced

~~~ts
const events: string[] = [];

const delayedAction = () => {
  events.push("Executed");
  return events.length;
};

console.log(events.length); // 0
delayedAction();
console.log(events.length); // 1
~~~

Here, deferral changes **when** the side effect occurs. If nobody calls the thunk, the side effect does not happen. If called multiple times, the side effect happens multiple times. Therefore, **deferral does not turn a function with side effects into a pure function**.

A design that is easy to reason about keeps pure computations holding data and combination rules, while an orchestration layer decides **when** to load data, run computations, or send results. For operations affecting the outside world, it must be clearly defined whether they may be rerun, skipped, or memoized.

## 7. Benefits and trade-offs of applying laziness

### Benefits

**Avoid computing what is not used.** A UI can build detail sections only when opened. A pipeline can process only enough records to satisfy a query.

**On-demand data consumption.** Large sequences can be processed element by element; generators avoid materializing all intermediate steps.

**Flexible composition.** You can describe a `map/filter/take` chain or compose multiple `Task`s before deciding to execute. Computations are passed as data through higher-order functions.

**Representing potentially infinite structures.** `Stream`-style structures can describe the natural numbers sequence by generating only the needed portion instead of trying to store infinitely many elements.

### Costs and risks

| Issue | Why it happens | Mitigation |
| --- | --- | --- |
| Latency on first use | Heavy work is moved to access time | Measure where latency occurs; proactively precompute at an appropriate time |
| Unintended recomputation | Plain thunks recompute on every call | Memoize if data is stable and the contract allows |
| Stale cached results | External dependencies change while cache stays alive | Bound lifetime, version, or invalidate the cache |
| Long-lived memory retention | Closures retain references, lazy nodes retain links | Manage lifecycles, avoid holding sequence roots too long |
| Late errors | Computation did not run where thunk was created | Force evaluation at clear boundaries, handle errors at consumption sites |
| Hard-to-predict side-effect ordering | Thunks are forced in the order consumers request them | Separate pure computations from I/O commands |
| Non-terminating sequences | Source can be infinite while consumer demands all items | Use `take`, limits, stopping conditions, or cancellation |
| Wrapper overhead | Closures, iterators, and caches all cost allocations/dispatch | Measure performance and pick an appropriate implementation |

### Not every generator reduces memory usage

For instance, if the input is already an array of one million elements, wrapping it in a generator does not automatically eliminate the memory of the **source array**. Generators primarily help **avoid creating extra intermediate data or preparing an entire new source upfront**. Similarly, if `Array.from` is ultimately used to collect all elements, the resulting array can still be large.

### Laziness does not guarantee resource safety

A generator holds execution state; a lazy pipeline reading a file or database may hold **pointers, connections, or buffers** while partially consumed. For real I/O sources, conventions for closing/canceling resources upon stopping midway are required. Specific mechanisms depend on the API; you cannot infer from the word lazy that resources will be reclaimed on time.

### On purity and sharing

A pure computation allows replacing an expression with its value without changing observable behavior (*referential transparency*). As a result, computing late, early, or memoizing is **usually easier to justify** regarding results, provided resource limits or error-timing differences do not alter expectations. Conversely, when a thunk reads the clock, generates random numbers, writes logs, or mutates external data, forcing order becomes part of program behavior.

## 8. Process for choosing how to defer

Before turning an expression into a thunk or lazy collection, answer:

1. **Is deferral actually needed?** If every branch always uses the result, computing directly can be shorter and easier to debug.
2. **Defer one result or defer per element?** A single computation uses a thunk; large sequences of elements use generators, iterators, or lazy structures.
3. **Does the result need to be shared?** If so, consider memoization and determine when the cache expires.
4. **Are there side effects?** If so, identify who has authority to force it, how many times, and how errors and retries are handled.
5. **Is the source finite?** If not, appropriate bounds or stopping conditions during consumption are mandatory.
6. **Can data be mutated after creating the thunk?** If so, consider snapshots, immutability, or passing values explicitly.
7. **Are there latency/memory constraints?** Measure both creation time and consumption time rather than looking only at complexity on paper.

In many cases, a readable approach is: describe the computation with a **pure function**, wrap it in a thunk when deferral is needed, place execution time at a clear boundary, and only add caching when justified by cost or sharing.

## 9. Self-check exercises

### Exercise 1 — Predict execution order

~~~ts
function printAndReturn(label: string): number {
  console.log(label);
  return 5;
}

function useFirst(a: number, b: number): number {
  return a;
}

const value = useFirst(
  printAndReturn("A"),
  printAndReturn("B"),
);
~~~

Are both `"A"` and `"B"` printed, and in what order? Rewrite the `useFirst` API so the second computation does not run when unnecessary.

### Exercise 2 — Thunk and memoThunk

~~~ts
let x = 0;
const read = () => ++x;
const remembered = memoThunk(read);

const a = remembered();
const b = remembered();
const c = read();
~~~

Predict `a`, `b`, `c`, and `x` after the three calls. Explain why remembering the result differs from merely deferring.

### Exercise 3 — Closures and mutable state

Write a thunk that computes the total price from a mutable shopping cart. Demonstrate that the result can differ if the cart changes **after creating the thunk but before calling it**. Then fix the design by taking a data snapshot or using immutable data; explain why wrapping in `() =>` does not guarantee purity.

### Exercise 4 — Lazy pipeline

Create a generator yielding positive integers starting from 1, a generator accepting only numbers divisible by 3, and a generator squaring numbers. Take only the first four elements. Indicate which source numbers must be generated to obtain the result.

### Exercise 5 — Designing report loading

A UI has three tabs, with only one tab currently open. The report tab needs to call an API and transform a large set of records. Which step would you defer with a `Task`, and which step with a generator? Does the fetched data need memoization? Describe how to handle when the user opens the tab twice, when the API errors, and when the user closes the tab early.

### Reference hints

- **Exercise 1:** JavaScript evaluates both arguments before calling `useFirst`, so it prints `A` then `B`. Change parameters to `Thunk<number>` and only call the first thunk.
- **Exercise 2:** The first `remembered` returns `1` and memoizes; the second still returns `1`; calling `read` directly increments to `2`. Hence `a = 1`, `b = 1`, `c = 2`, `x = 2`.
- **Exercise 3:** The thunk holds a reference to the cart, so it reads the value at call time. Use an unmodified snapshot or design immutable inputs to make the result deterministic.
- **Exercise 4:** The first four multiples of 3 are 3, 6, 9, 12; squaring gives `[9, 36, 81, 144]`. The source needs to generate numbers from 1 to 12 when the filter consumes sequentially.
- **Exercise 5:** `Task` fits deferring I/O start; a generator fits processing records incrementally. Choose explicit caching/retry/cancellation rules based on product requirements and data lifecycles.

## Key takeaways

- A **thunk** turns a computation into a zero-argument function; creating a thunk has not run the expression yet, only calling the thunk executes it.
- **Lazy** is *when to compute*; **memoization** is *whether to keep the result to avoid recomputing*. An unmemoized thunk can run multiple times.
- **Generators** and **structures with a thunk tail** help produce parts of data on demand; infinite sources still require a bounded consumer or stopping condition.
- **Asynchronous does not mean deferred**: a Promise may start work immediately upon creation; a thunk returning a Promise controls when work starts.
- Laziness helps avoid redundant work but requires careful reasoning about **hidden dependencies, side-effect ordering, late errors, cache lifecycles, and memory costs**.

Understanding clearly where an expression is created, where it is **forced**, and where results are stored is a key step to applying lazy evaluation intentionally in functional-style software design.
