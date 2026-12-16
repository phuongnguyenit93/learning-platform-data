# Deferred side effects and how observation order changes

An expression can **be created now yet evaluated at another time**. That is the core idea of *lazy evaluation*. In functional programming, laziness allows deferring computation and producing only the values actually needed. However, when a computation contains **side effects** such as logging, calling APIs, mutating shared variables, or throwing errors, deferral also alters **when and in what order external observers see what happens**.

For example, two code snippets both returning `[4, 6]` are not necessarily equivalent if one writes three log lines when constructing a pipeline, whereas the other writes two lines when the pipeline is consumed. This distinction matters for testing, resource handling, data streams, transactions, and performance.

This lesson belongs to the **Evaluation and laziness** section of the **Functional Programming** module. The goal is to understand when effects occur, why changing evaluation order can alter behavior, and how to design clear boundaries between **describing computations**, **executing computations**, and **side effects**. Examples use JavaScript/TypeScript so behavior can be observed directly; in pure, lazily evaluated languages like Haskell, effect-execution rules must be viewed through the language's own mechanisms.

## 1. Distinguishing expression creation, evaluation, and observation

Consider three distinct moments:

1. **Constructing the computation**: creating a function, generator, expression, or processing plan.
2. **Requesting the result**: calling a function, calling `next()`, iterating an iterator, or running a described task.
3. **Observing the result or effect**: receiving a return value, seeing a log line, seeing a variable mutated, sending an HTTP request, or raising an error.

In strict/eager programs such as ordinary JavaScript, function call arguments are evaluated before entering the function body:

~~~ts
const events: string[] = [];

function produceNumber(): number {
  events.push("produce");
  return 10;
}

function double(n: number): number {
  events.push("double");
  return n * 2;
}

const answer = double(produceNumber());

console.assert(answer === 20);
console.assert(events.join(",") === "produce,double");
~~~

Conversely, when passing **a zero-parameter function** (*thunk*) instead of an already-computed value, the caller can decide when evaluation happens:

~~~ts
const events: string[] = [];

function produceNumber(): number {
  events.push("produce");
  return 10;
}

const deferred: () => number = () => produceNumber();

console.assert(events.length === 0); // Only created the computation.
const result = deferred();           // Evaluated here.
console.assert(result === 10);
console.assert(events.join(",") === "produce");
~~~

**Key distinction:** a thunk is **the capability to run a computation later**, whereas a computed value is **a result**. Wrapping a call in a function defers both the computation and any effects inside it; it does not turn an effectful computation into a pure function.

### Common evaluation strategies

| Strategy | Idea | Typical consequence |
| --- | --- | --- |
| *Call by value* | Evaluates arguments before calling the function | Effects inside arguments occur before the function body starts |
| *Call by name* | Uses the unevaluated expression each time it is needed | One expression may be evaluated multiple times |
| *Call by need* | Defers, then memoizes the result when first needed | Subsequent uses typically share the computed result |
| *Explicit thunk* | Programmer manually wraps the computation in a function | When and how often it is called is decided by code |

These are **evaluation models**, not interchangeable names for every iterator or Promise. A system can combine mechanisms: JavaScript evaluates arguments eagerly, while generators have deferred bodies; libraries can also build lazy APIs on top of an eager language.

## 2. Side effects are what observers can detect

In the functional programming model, a pure function is determined by **its inputs and return value**; calling it causes no observable changes to external state. For example:

~~~ts
const square = (n: number): number => n * n;

square(3); // 9
square(3); // 9, no external state mutated
~~~

Conversely, the following behaviors are side effects or environment dependencies:

- Mutating global variables or objects shared across multiple references.
- Writing logs, displaying notifications, reading/writing files, and sending network requests.
- Reading clocks or random sources so results do not depend solely on arguments.
- Opening, using, and closing external resources.
- Throwing an error to the caller; even without necessarily mutating state, an error is an **observable control outcome** and when it occurs can matter.

Example:

~~~ts
let totalCalls = 0;

function trackedSquare(n: number): number {
  totalCalls += 1;
  return n * n;
}

trackedSquare(3); // 9; totalCalls = 1
trackedSquare(3); // 9; totalCalls = 2
~~~

Both calls return `9`, yet the program can read `totalCalls` and tell them apart. Therefore, **“same return value” is not enough to conclude two computations are behaviorally equivalent**.

With pure transformations, a call can be replaced by its value without changing program meaning (*referential transparency*). With effectful computations, **how many times, when, and in what order** they are called is also part of behavior.

## 3. Generators: effects inside the body appear only during consumption

In JavaScript, calling a *generator function* produces an iterator object; the generator body **does not run** until `next()` is called. Upon encountering `yield`, the generator pauses and resumes from there on the next `next()` call.

~~~ts
const trace: string[] = [];

function* makeNumbers(): Generator<number> {
  trace.push("start");
  yield 10;
  trace.push("after 10");
  yield 20;
  trace.push("end");
}

const iterator = makeNumbers();
console.assert(trace.length === 0); // Generator body has not run yet.

console.assert(iterator.next().value === 10);
console.assert(trace.join("|") === "start");

console.assert(iterator.next().value === 20);
console.assert(trace.join("|") === "start|after 10");

iterator.next(); // Completes the generator.
console.assert(trace.join("|") ===
  "start|after 10|end");
~~~

Timeline:

~~~text
Create iterator      1st next()            2nd next()            3rd next()
      │                   │                     │                     │
      ▼                   ▼                     ▼                     ▼
   no logs          "start"; yield 10    "after 10"; yield 20       "end"
~~~

This differs from `Array.prototype.map()`, which invokes callbacks during `map`'s execution and immediately creates the result array. Generators are often helpful when the data source is large, values are expensive to compute, or callers only need part of the results. Yet if callbacks log or mutate state, **deferral applies to those effects as well**.

### Building a lazy pipeline with generators

~~~ts
function* mapLazy<A, B>(
  input: Iterable<A>,
  transform: (value: A) => B
): Generator<B> {
  for (const value of input) {
    yield transform(value);
  }
}

function* filterLazy<A>(
  input: Iterable<A>,
  predicate: (value: A) => boolean
): Generator<A> {
  for (const value of input) {
    if (predicate(value)) yield value;
  }
}

const trace: string[] = [];

const pipeline = filterLazy(
  mapLazy([1, 2, 3], (value) => {
    trace.push("map " + value);
    return value * 2;
  }),
  (value) => {
    trace.push("filter " + value);
    return value > 2;
  }
);

console.assert(trace.length === 0);

console.assert(pipeline.next().value === 4);
console.assert(trace.join("|") ===
  "map 1|filter 2|map 2|filter 4");

console.assert(pipeline.next().value === 6);
console.assert(trace[trace.length - 1] === "filter 6");
~~~

To produce the first result, `filterLazy` must ask `mapLazy` to process element `1`, discard `2`, then process element `2` and keep `4`. The two stages **interleave element by element**. If the same callbacks ran through an eager array chain like `[1,2,3].map(...).filter(...)`, all three `map` calls would happen before any `filter` calls begin. The final results might match, yet **the order of logs differs**.

This is why you cannot equate “the final result array is right” with “execution timing has not changed.”

## 4. Reordering a pipeline can preserve values while changing effects

Suppose the business rule is to take numbers greater than `1` and double them. Both approaches below yield `[4, 6]`:

~~~ts
const numbers = [1, 2, 3];

const first = numbers
  .map((n) => n * 2)
  .filter((n) => n > 2);

const second = numbers
  .filter((n) => n > 1)
  .map((n) => n * 2);

console.assert(JSON.stringify(first) === JSON.stringify(second));
~~~

This equivalence holds because the predicate was translated from `2n > 2` to `n > 1`, not because `map` and `filter` can always swap arbitrarily. Adding logging to the doubling step shows:

~~~ts
const trace1: string[] = [];
const result1 = [1, 2, 3]
  .map((n) => {
    trace1.push("x2 " + n);
    return n * 2;
  })
  .filter((n) => n > 2);

const trace2: string[] = [];
const result2 = [1, 2, 3]
  .filter((n) => n > 1)
  .map((n) => {
    trace2.push("x2 " + n);
    return n * 2;
  });

console.assert(JSON.stringify(result1) === JSON.stringify(result2));
console.assert(trace1.join(",") === "x2 1,x2 2,x2 3");
console.assert(trace2.join(",") === "x2 2,x2 3");
~~~

After the change, doubling executes **fewer times**. This is usually a welcome optimization if the function is pure. However, if `map` logs audit events, charges per API call, or generates random IDs, skipping executions can alter business behavior.

To reorder transformations safely, check all of:

1. **Result semantics**: are the filter rules before and after truly equivalent?
2. **Purity of steps**: do callbacks read or mutate external state?
3. **Behavior on errors**: which step can throw, and will errors still occur?
4. **Termination**: can the new pipeline skip an expensive or infinite computation?

With pure pipelines, computing only needed elements generally does not change values observed by callers, assuming equivalence is proven. With effectful pipelines, execution counts and effect ordering can outweigh computation savings.

## 5. Short-circuiting: not every step runs

**Short-circuit evaluation** skips parts of an expression unneeded to determine the result. This is a form of selective evaluation, even in an eager language.

~~~ts
const trace: string[] = [];

const first = false && (trace.push("AND right side"), true);
const second = true || (trace.push("OR right side"), false);

console.assert(first === false);
console.assert(second === true);
console.assert(trace.length === 0);
~~~

Because the left-hand side already determines the result, the right-hand side does not execute, so the effect pushing into `trace` never happens. Note that in JavaScript, `&&` and `||` return the value of one of their operands rather than necessarily returning a `boolean`; in this example both operands happen to be booleans.

Array methods `some`, `every`, and `find` can also stop early:

~~~ts
const checked: number[] = [];

const found = [1, 2, 3, 4].some((n) => {
  checked.push(n);
  return n >= 3;
});

console.assert(found === true);
console.assert(checked.join(",") === "1,2,3");
~~~

Meanwhile, a standard `filter` checks every element of an existing array to build the complete output array. Switching from `filter(...).length > 0` to `some(...)` with an effectful predicate changes how many times the predicate runs. Thus, a seemingly obvious optimization still requires checking callback observability.

### “Lazy evaluation” does not mean “guaranteed to run”

A lazy computation may be:

- **Never run**, if nobody requests the result.
- **Partially run**, if the consumer stops at the first match.
- **Run to completion**, if the consumer consumes the entire structure.
- **Rerun**, if another iterator is created or an unmemoized thunk is invoked again.

Do not put mandatory logic such as “saving a transaction must happen exactly once” inside a pipeline callback that is only **potentially** consumed. Without clear guarantees on consumption and invocation count, that behavior is not assured.

## 6. Promise, async, and Task: different startup timings

A common misconception is “with Promises, everything is lazy.” With **native JavaScript Promises**, the *executor* function passed to `new Promise` runs **immediately when the Promise is created**:

~~~ts
const trace: string[] = [];

const promise = new Promise<number>((resolve) => {
  trace.push("executor");
  resolve(42);
});

console.assert(trace.join("|") === "executor");

promise.then((value) => {
  trace.push("then " + value);
});

// The .then handler is queued as a microtask, not run synchronously here.
console.assert(trace.join("|") === "executor");
~~~

`.then` handlers are scheduled asynchronously even when the Promise is already fulfilled; meanwhile, the executor already ran synchronously. Similarly, calling an `async` function begins running its body **immediately up to the first suspending `await`**:

~~~ts
const trace: string[] = [];

async function operation(): Promise<number> {
  trace.push("before await");
  await Promise.resolve();
  trace.push("after await");
  return 42;
}

const pending = operation();
console.assert(trace.join("|") === "before await");

// "after await" will be recorded in a subsequent microtask turn.
void pending;
~~~

Therefore, **adding the `async` keyword does not turn a call lazy**. For network operations, calling `fetch(url)` starts work when invoked, without waiting for someone to `await` its Promise.

### Describing a Task to defer startup

We can define a task type as a function returning a Promise:

~~~ts
type Task<A> = () => Promise<A>;

type Product = Readonly<{ id: string; priceCents: number }>;

function createLoadTask(
  id: string,
  loadProduct: (id: string) => Promise<Product>
): Task<Product> {
  return () => loadProduct(id);
}

const events: string[] = [];
const fakeLoader = async (id: string): Promise<Product> => {
  events.push("load " + id);
  return { id, priceCents: 1_500 };
};

const task = createLoadTask("P1", fakeLoader);
console.assert(events.length === 0); // Task is only described.

const pendingProduct = task();         // I/O is started here.
console.assert(events.join("|") === "load P1");

void pendingProduct;
~~~

This is a **custom “cold” Task**: only calling `task()` begins execution. Calling `task()` twice normally launches two runs unless explicit memoization or sharing is added. The `Task` value itself can be passed around as data; **executing the Task remains a side-effectful operation**.

### `map` and `flatMap` on Task

This also serves as a bridge to informally understand Functor/Monad in a task context:

~~~ts
type Task<A> = () => Promise<A>;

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

const base: Task<number> = async () => 5;
const doubled = mapTask(base, (n) => n * 2);
const plusThree = flatMapTask(doubled, (n) => async () => n + 3);

// Steps execute only when plusThree() is called.
void plusThree(); // Promise resolving to 13.
~~~

`mapTask` creates a new Task applying a transformation to the previous Task's result; `flatMapTask` creates a new Task where the next step can depend on the previous step's result. Both **describe dependency order** without running Tasks when `mapTask` or `flatMapTask` is called.

This is only a small model for understanding async and deferred contexts; correctness of a Functor/Monad abstraction also involves its respective laws. If callbacks have effects, the order of those effects must still be examined explicitly.

## 7. Side effects in concurrent calls: start vs. completion

When multiple asynchronous tasks exist, we also need to distinguish **start order**, **completion order**, and **output data order**.

~~~ts
declare function fetchProduct(
  id: string
): Promise<{ id: string; priceCents: number }>;

const ids = ["P1", "P2", "P3"];

// Calls fetchProduct for every id during this map.
const requests = ids.map((id) => fetchProduct(id));

// Awaits all three; result array preserves original ids order.
const products = await Promise.all(requests);
~~~

`map` calls `fetchProduct` in array element order, **without waiting for the previous request to finish** before starting the next. If `fetchProduct` initiates a request immediately upon being called, requests can overlap in flight. When they finish depends on I/O, servers, schedulers, and other factors; **do not assume completion order matches `ids` order**. `Promise.all` specifically returns **a result array in input Promise order** once all succeed.

If business logic requires the next task to start only after the previous task finishes, an alternative expression is:

~~~ts
const productsInSequence = [];

for (const id of ids) {
  const product = await fetchProduct(id);
  productsInSequence.push(product);
}
~~~

This waits for one request's result before calling the next. In real code, declare the type of `productsInSequence` to match the result type. Both strategies involve trade-offs:

| Strategy | Startup order | Pros | Caveats |
| --- | --- | --- | --- |
| `Promise.all(ids.map(fetchProduct))` | Calls consecutively without waiting for each result | Can exploit concurrency | Non-deterministic completion order; needs concurrency limits under high load |
| `for ... of` with `await` | Waits for previous completion before calling next | Easy to coordinate order-dependent tasks | Can be slow if requests are completely independent |
| Tasks created then invoked conditionally | Can defer even starting | Avoids launching unneeded work | Must decide where to run, run count, cancellation, and error handling |

Scheduling guarantees cannot be deduced solely from the `Promise` type. If data writes require **strict ordering**, picking `Promise.all` or adding `await` is not enough to ensure consistency across multiple processes or servers; transactions, locks, or storage-layer ordering may be needed.

## 8. Errors can also be deferred until consumption time

A generator can contain a `throw` statement yet **not throw when first created**:

~~~ts
function* potentiallyBroken(): Generator<number> {
  yield 1;
  throw new Error("invalid data");
}

const iterator = potentiallyBroken(); // Does not throw.
console.assert(iterator.next().value === 1);

try {
  iterator.next(); // Error occurs here.
} catch (error) {
  console.assert(error instanceof Error);
}
~~~

Moving a validation check from before pipeline creation into a generator can shift error detection from **setup time** to **iteration time**. If traversal never reaches the failing segment, that error may never surface.

This has practical consequences:

- A `try/catch` placed **only around iterator creation** will not catch errors thrown during subsequent `next()` calls.
- A UI page may render normally when constructing a list yet fail when the user scrolls to subsequent elements.
- A file-reading stream may only expose malformed data when the consumer actually reads that section.
- When moving to concurrent processing, other tasks may have already started before one task fails.

With Promises, errors can be represented as **rejections** and handled via `await` with `try/catch`, or `.catch`. Do not infer from successfully creating a Promise that all async work succeeded.

**Contract design:** specify whether errors are validated **at initialization**, **upon starting execution**, or **during consumption**. If inputs must be well-formed before the application accepts a request, validate explicitly at the appropriate boundary rather than hoping a lazy pipeline will be traversed completely to catch mistakes.

## 9. A thunk can run multiple times: deferral differs from memoization

An ordinary thunk **does not automatically memoize** its result:

~~~ts
let calls = 0;
const compute = (): number => {
  calls += 1;
  return calls;
};

console.assert(compute() === 1);
console.assert(compute() === 2); // Reruns the body.
~~~

To simulate *call by need* behavior for a synchronous computation, we can create a wrapper that memoizes successful results:

~~~ts
function once<A>(compute: () => A): () => A {
  let completed = false;
  let cached!: A;

  return () => {
    if (!completed) {
      cached = compute();
      completed = true;
    }
    return cached;
  };
}

let calls = 0;
const deferredOnce = once(() => {
  calls += 1;
  return calls * 10;
});

console.assert(calls === 0);
console.assert(deferredOnce() === 10);
console.assert(deferredOnce() === 10);
console.assert(calls === 1);
~~~

Here, the side effect incrementing `calls` occurs **only once after the first successful call**. Replacing `deferredOnce` with an unmemoized thunk causes the effect on every call. This wrapper **does not cache exceptions**: if `compute` throws, `completed` stays `false` and the next call retries. Caching errors as well requires a different design.

Memoization is an optimization and execution-control technique, yet it can alter behavior of effectful computations. For instance, caching a call reading the current time or mutable data causes subsequent uses to receive **stale values**. Therefore, do not add memoization casually just because a function is wrapped in a thunk.

Another issue is **mutable references**: the wrapper returns the same object across calls. If a consumer mutates that object, later reads observe the mutated state. Memoizing values does not automatically guarantee deep immutability.

## 10. Resource management: deferred opening must pair with timely closing

Laziness helps when processing large data streams, yet resources like files, database cursors, and network connections have their own lifecycles. A sound principle is **open only when needed and ensure closing when stopping**, even if the consumer reads only partially or an error occurs.

Generators can use `try/finally`:

~~~ts
const trace: string[] = [];

function* records(): Generator<number> {
  trace.push("open source");
  try {
    yield 1;
    yield 2;
    yield 3;
  } finally {
    trace.push("close source");
  }
}

for (const value of records()) {
  console.assert(value === 1);
  break; // for...of calls the iterator's return() on early exit.
}

console.assert(trace.join("|") === "open source|close source");
~~~

When `for...of` exits early via `break`, it requests the iterator to close via `return()` if present; this allows `finally` in a paused generator to execute. However, if creating an iterator manually, calling `next()` once and **never calling again or calling `return()`**, cleanup is not automatically guaranteed right away. This also requires care when pipelines layer multiple iterators, stream libraries, or APIs with their own cancellation mechanisms.

With async generators (`async function*`), pulling results may require `await`; closing and cancellation must follow the data source's protocol. Do not assume every stream or Promise automatically aborts I/O simply because the caller stops caring about the result.

### Backpressure and incremental consumption

An iterator producing elements only when demanded by the consumer can reduce how many elements exist in memory concurrently. This is the foundation of *pull-based iteration* and relates to **backpressure**: production rate aligns with consumption demand rate.

However, a network source or internal buffer may still keep producing ahead of iterator calls, depending on how the API is implemented. Using `Iterable` or `AsyncIterable` alone does not prove the entire system processes only the exact amount of data currently needed; inspect buffering, opening, and cancellation mechanisms of each library.

## 11. Designing effects as a testable plan

When effects must occur, a reliable approach is **explicitly deciding who is responsible for execution**, rather than hiding writes inside callbacks that might never be traversed.

Suppose business logic determines which orders need notifications sent. The core can merely produce a **work description**:

~~~ts
type Order = Readonly<{
  id: string;
  paid: boolean;
  email: string;
}>;

type Notification = Readonly<{
  orderId: string;
  recipient: string;
  message: string;
}>;

function planNotifications(
  orders: readonly Order[]
): readonly Notification[] {
  return orders
    .filter((order) => order.paid)
    .map((order) => ({
      orderId: order.id,
      recipient: order.email,
      message: "Payment confirmed",
    }));
}

type SendNotification =
  (notification: Notification) => Promise<void>;

async function runNotifications(
  jobs: readonly Notification[],
  send: SendNotification
): Promise<void> {
  for (const job of jobs) {
    await send(job);
  }
}
~~~

`planNotifications` takes data and returns a **list of jobs**; it can be tested with fixed values without sending any actual notifications. `runNotifications` is the effectful orchestration layer: it chooses a sequential execution strategy and handles potential errors per system policy.

This separation helps answer key questions: **when does sending start**, **in what order**, **how are failures retried**, and **can a task run twice**. In distributed environments, guaranteeing “exactly-once” delivery does not come from `Promise` or laziness alone; it typically requires job IDs, idempotency, and result persistence.

A variant stores the plan as a `Task` and only executes at system boundaries. When using Functor/Monad to compose Tasks, distinguish **the expression describing the task chain** from **interpreting and executing that chain**. Pure description makes reasoning easier, yet effects inside Tasks still need control when executed.

## 12. Testing both values and effect traces

For pure functions, tests usually only need to compare results:

~~~ts
const addTax = (amount: number, tax: number): number =>
  amount + tax;

console.assert(addTax(100, 8) === 108);
~~~

For code with deferred side effects, also verify **execution timing, execution count, and observed order**. You can inject an event-recording function to test without emitting real logs:

~~~ts
type RecordEvent = (event: string) => void;

function makeDeferredWork(
  record: RecordEvent
): () => number {
  return () => {
    record("start");
    record("finish");
    return 7;
  };
}

const trace: string[] = [];
const work = makeDeferredWork((event) => trace.push(event));

console.assert(trace.length === 0);       // Not yet executed.
console.assert(work() === 7);              // First execution.
console.assert(trace.join("|") === "start|finish");

console.assert(work() === 7);              // Second execution.
console.assert(trace.join("|") ===
  "start|finish|start|finish");
~~~

This test highlights the difference between **creating work** and **invoking work**, as well as rerunning on each call. Replacing `work` with an `once` wrapper reduces the event count; that change requires corresponding tests.

In asynchronous systems, test **actually required ordering constraints**, such as “recording the result happens only after verification succeeds,” rather than asserting an incidental completion order among independent requests. A particular log sequence from a scheduler is not always a stable program contract.

## 13. Trade-offs of using lazy evaluation with side effects

| Aspect | Potential benefit | Risk if evaluation timing is unclear |
| --- | --- | --- |
| Compute resources | Skips computing unneeded elements | Mandatory work may never run |
| Memory | Can process sequentially instead of building full arrays | Buffers, closures, or caches can still hold large data |
| Testing | Easy to inject thunks/Tasks and record call order | Tests checking only values can miss effects |
| Error handling | Evaluates only actually needed steps | Errors appear late, at consumption sites |
| Performance | Can stop early or reduce computation counts | Iterator/thunk call and cache overhead can increase |
| Concurrency | Can decide when to start Tasks | Completion order is non-deterministic; reruns cause duplicate effects |
| External resources | Defers opening sources until demand arises | Forgetting to close iterators, connections, or streams on early stop |

Do not assume “lazy is always faster” or “eager is always easier to understand.” For small datasets used completely, pre-building arrays can be simple and efficient. For large or infinite data, or when only the first few elements are needed, laziness offers substantial advantages. The choice should rest on **data types, usage patterns, computation costs, and effect-observation requirements**.

A practical design guideline:

1. Keep **data transformation logic** pure whenever reasonable.
2. Document **when computation begins**, especially for generators, thunks, Promises, and Tasks.
3. Specify **execution count**: repeatable, cached, or requiring idempotency.
4. Place **mandatory effects** in orchestration layers responsible for invoking, monitoring errors, and cleaning up resources.
5. When optimizing via reordering or early stopping, verify both **result values** and **observable behavior**.

## 14. Practice exercises

### Exercise 1 — Predict the generator trace

Do not run the code immediately. Predict the `log` array after each statement, then run to verify:

~~~ts
const log: string[] = [];

function* sequence(): Generator<number> {
  log.push("A");
  yield 1;
  log.push("B");
  yield 2;
  log.push("C");
}

const iter = sequence();
iter.next();
iter.next();
iter.return(undefined);
~~~

Explain why `"C"` is not recorded. If a `finally { log.push("cleanup"); }` block wraps the body, how does the result change when calling `return`?

### Exercise 2 — Same result, different logs

Given the array `[1, 2, 3, 4]`, write two pipelines:

- `map(n => n * 3)` then filter results divisible by `2`.
- Filter even numbers first, then `map(n => n * 3)`.

Both return `[6, 12]`. Add logging inside the `map` callback to prove the two pipelines execute a different number of times. Explain when this optimization is valid and when it can break behavior.

### Exercise 3 — Are Promises truly lazy?

Write a small program recording the order of three events: `"create"`, `"executor"`, and `"then"` when creating an immediately resolved `new Promise`. Then wrap creating the Promise in a thunk `() => new Promise(...)`. Identify when the `"executor"` effect occurs in both cases.

### Exercise 4 — Execute only once

Use `once` from section 9 to wrap a computation incrementing a counter. Check the counter after creating the wrapper, after the first call, and after the second call. Try changing `compute` to throw on the first call and succeed on the second; explain why the current wrapper retries. Do not use this memoizer for transaction submission without a clearly defined retry policy.

### Exercise 5 — Errors and cleanup

Create a generator with `try/finally`, `yield` a value, then `throw`. Observe three scenarios: iterating to completion, exiting `for...of` with `break` right after the first value, and creating the iterator without iterating. Point out in which scenarios the error surfaces and when `finally` runs. Explain why mandatory cleanup logic should not rely solely on hoping an iterator gets consumed to the end.

## Key takeaways

**Laziness changes when evaluation occurs; if a computation has side effects, it also changes when, how often, and potentially in what order effects are observed.** Generators and thunks allow deferring execution; short-circuiting can skip a branch entirely; memoization can make a computation run only once; native JavaScript Promises start their executor immediately upon creation, whereas function-based Tasks can defer startup.

In functional programming, separating **pure transformations** from **effect execution** makes optimization, composition, recursion, and lazy processing easier to reason about. Always distinguish *final values*, *when values are demanded*, *when effects actually occur*, and *resource/error guarantees*. Together these determine program correctness, not the returned result array alone.
