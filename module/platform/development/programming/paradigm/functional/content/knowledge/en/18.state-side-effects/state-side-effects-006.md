# The IO Type and the Difference Between Building a Description and Running a Task

A *pure function* can compute from its inputs and return a result without reading or changing the outside world. Yet real programs need to read files, call APIs, write to databases, display notifications, fetch the current time, and accept user input. These operations have **side effects** or depend on external state; we cannot eliminate them merely by turning every statement into a function.

A central idea in functional programming is **distinguishing a value that describes an effectful computation from the action of executing that computation**. In some ecosystems, this concept is represented by the type **`IO<A>`**: a value representing a task that may interact with the environment and eventually produce a value of type `A`. When modeled cleanly, we can **assemble the program description first**, then let the runtime or application boundary **execute** the task at a chosen moment.

This lesson belongs to the **State and Side Effects** chapter of the **FUNCTIONAL_PROGRAMMING** module. The content connects effect management with pure functions, immutable data, higher-order functions, composition, Functor/Monad, and trade-offs when using *lazy evaluation*. The main examples use TypeScript; a short Haskell example helps distinguish **the IO model in a language with an explicit effect type system** from **deferring execution via functions in JavaScript**.

After this lesson, learners will be able to:

- Explain the difference between **creating a task description** and **executing a task**.
- Represent a simple `IO<A>` using a thunk `() => A` and compose with `map`/`flatMap`.
- Distinguish `IO`, an already-created Promise, and `Task = () => Promise<A>` in JavaScript.
- Identify proper execution boundaries, execution counts, effect ordering, and failure handling.
- Design a pure business core, effectful adapters, and test strategies using dependency injection.
- Recognize the limitation: **wrapping a side effect in a function does not make it disappear or guarantee an `IO` type is completely safe**.

## 1. Distinguishing Pure Computations from Effectful Tasks

Consider two TypeScript functions:

```ts
const calculateTotal = (
  unitPrice: number,
  quantity: number
): number => unitPrice * quantity;

const printTotal = (total: number): void => {
  console.log(`Total amount: ${total}`);
};
```

`calculateTotal` depends only on its arguments and writes no external state; given the same values under JavaScript numeric semantics, it returns the same result. `printTotal` calls `console.log`, altering observable environment behavior. We distinguish:

| Kind of work | Example | What is observed? |
| --- | --- | --- |
| Pure transformation | `calculateTotal(100, 3)` | Result `300` |
| Reading environment | `Date.now()`, reading external config variable | Result depends on timing or state |
| Writing environment | `console.log`, saving a record | External state or I/O stream changes |
| Calling services | HTTP, DB, filesystem | Has latency, exceptions, failures, retries |
| Asynchronous work | `Promise`, callbacks, events | Completion behavior and start timing must be defined |

**Pure functions** allow reasoning by substitution: replacing a call with its corresponding result without changing observable behavior, within the chosen model and assumptions. **Effectful functions** can yield different results over time or produce effects beyond their return values.

Example:

```ts
let counter = 0;

const nextCounter = (): number => {
  counter += 1;
  return counter;
};

nextCounter(); // 1
nextCounter(); // 2
```

The signature `() => number` does not say the function reads/mutates an external variable. In TypeScript, **ordinary function signatures do not automatically encode all effects**. This motivates organizing effectful tasks into **separate values and APIs**.

## 2. Two Phases: Building a Description and Running a Task

Imagine a requirement to "write a greeting to the log":

```ts
console.log("Hello");
```

The statement above produces an effect **as soon as it is executed**. If replaced by an **uninvoked function**:

```ts
const sayHello = (): void => {
  console.log("Hello");
};

// Only creates a function; prints nothing yet.
sayHello(); // Only now prints "Hello".
```

`const sayHello = ...` constructs **a value describing how to perform the work** (in this model, a closure). `sayHello()` is what **executes** the task body.

We can express this with a diagram:

```mermaid
flowchart LR
    A["Define task"] --> B["Description value: IO<A>"]
    B --> C["Compose with map/flatMap"]
    C --> D["Complete program description"]
    D --> E["Execution boundary: run()"]
    E --> F["Actual side effects"]
    F --> G["Result A"]
```

**A description is not the result.** An `IO<number>` value represents work that can produce a `number` when run; it **does not necessarily already hold a number**. Likewise, `Task<User>` is not `User` itself: it is a task that, when executed, can produce a `User`.

However, two important distinctions are needed:

1. **Creating a function does not guarantee construction itself is pure.** If an effectful function is called while constructing the thunk, the effect can still occur at construction time.
2. **Not every `IO` implementation is a data tree or serializable plan.** Across ecosystems, it may be an abstract description, a closure, or a runtime value with a different representation. "Describe first, run later" is a reasoning model; the representation and executor depend on the language/library.

## 3. Minimal Synchronous `IO<A>` Implementation in TypeScript

For a self-contained example, let us choose:

```ts
type IO<A> = () => A;
```

This is a **pedagogical definition**: `IO<A>` is simply a zero-argument function that can be called to produce `A`. TypeScript does not prevent an IO constructor from performing effects during construction, nor does it prove contents are pure. We rely on a **design convention**: *while building the description, do not run external operations yet; place effects inside the returned function*.

### `pure`: Lifting a Value into the IO Context

```ts
const pureIO = <A>(value: A): IO<A> =>
  () => value;
```

Example:

```ts
const getNumber = pureIO(42); // IO<number>
// getNumber() will return 42.
```

`pureIO` creates a task that needs no external effect to return the supplied value. Note: if the expression computing **the `value` argument** has an effect, that effect happens before `pureIO` is called:

```ts
const bad = pureIO(console.log("Already ran early"));
// console.log already ran; bad is merely IO<void>.
```

To defer `console.log`, write:

```ts
const good: IO<void> = () => console.log("Prints only when run");
```

**This is the crucial difference between wrapping an *already-computed result* and wrapping an *unexecuted computation*.**

### `mapIO`: Transforming the Result When the Task Runs

Given `IO<A>` and a function `A → B`, we want to produce `IO<B>`:

```ts
function mapIO<A, B>(
  source: IO<A>,
  f: (value: A) => B
): IO<B> {
  return () => f(source());
}
```

It **does not call `source` when `mapIO` is called**. Running `source()` and `f(...)` happens inside the new thunk.

```ts
const readTime: IO<number> = () => Date.now();

const describeTime: IO<string> = mapIO(
  readTime,
  timestamp => `Timestamp: ${timestamp}`
);

// Only built describeTime; Date.now() has not been called via this thunk yet.
const label = describeTime(); // Now reads the time.
```

Under this model, `map` only transforms the **result value**, without changing the context or performing work immediately.

### `flatMapIO`: Chaining a Next Step Dependent on the Result

If the second step also returns `IO<B>`, using `mapIO` produces a nested context `IO<IO<B>>`. To flatten and chain them, we need `flatMapIO`:

```ts
function flatMapIO<A, B>(
  source: IO<A>,
  next: (value: A) => IO<B>
): IO<B> {
  return () => {
    const value = source();
    return next(value)();
  };
}
```

How to read it:

1. Only when the combined `IO` runs does `source()` run to produce `A`.
2. Use `A` to pick the next task via `next(value)`.
3. Run the second `IO` to produce `B`.
4. Return the final result.

```ts
const readGreeting: IO<string> = () => "Hello";

const greetingProgram = flatMapIO(
  readGreeting,
  greeting => () => {
    console.log(greeting);
    return greeting.length;
  }
);

// Not logged yet: only created the program description.
const length = greetingProgram();
// Now logs "Hello" and returns 5.
```

In this example, `length` is computed using JavaScript's counting rules for the string used. For Unicode in general, `String.length` counts UTF-16 code units rather than user-perceived characters; that is orthogonal to the `IO` concept.

### Is `run` a Mandatory Method?

No. In a function-based representation, **calling `io()` itself is running**. A library may provide `IO.run()`, `unsafeRunSync()`, an interpreter, or a dedicated runtime depending on design.

```ts
function runIO<A>(program: IO<A>): A {
  return program();
}
```

`runIO` here is simply an **explicitly named execution boundary**. Naming an API `run` does not make the task inherently safe; it only makes the place where effects start easier to spot.

## 4. Tracking the Exact Moment Side Effects Appear

Build a simulated data-reading task, then map and log it:

```ts
const events: string[] = [];

const readQuantity: IO<number> = () => {
  events.push("read");
  return 3;
};

const calculate: IO<number> = mapIO(
  readQuantity,
  quantity => {
    events.push("map");
    return quantity * 10;
  }
);

const program: IO<void> = flatMapIO(
  calculate,
  total => () => {
    events.push(`print:${total}`);
  }
);

// Right after building program:
// events = []

runIO(program);
// events = ["read", "map", "print:30"]
```

The `events` array here is **only used to observe ordering**, so the illustrative callbacks themselves have effects. The logical execution sequence of `flatMapIO` is:

```text
runIO(program)
    └── run readQuantity
          └── map result
                └── build logging IO
                      └── run logging IO
```

If called again:

```ts
runIO(program);
// events appends "read", "map", "print:30" again.
```

With non-memoized thunks, **running twice usually performs side effects twice**. This matters especially when tasks write data, process payments, send emails, or update state.

**Do not equate `IO<A>` with a cached result `A`.** It is a description of a computation that can be run; whether it re-runs or memoizes depends on the API and program policy.

## 5. `map`/`flatMap` Keep Effect-Context Computations Composable

`mapIO` and `flatMapIO` illustrate the Functor/Monad intuition, yet have different types:

| Operation | Callback | Result type | Meaning |
| --- | --- | --- | --- |
| `mapIO` | `A → B` | `IO<B>` | Transform result when the task runs |
| `flatMapIO` | `A → IO<B>` | `IO<B>` | Run first computation, then choose/run second task |
| `pureIO` | Value `A` | `IO<A>` | Create a task returning a value |
| `runIO` | `IO<A>` | `A` | Execute task at the boundary |

Example chaining multiple steps:

```ts
type Order = Readonly<{
  sku: string;
  quantity: number;
}>;

const readSku: IO<string> = () => "PEN-01";
const readCount: IO<number> = () => 4;

const readOrder: IO<Order> = flatMapIO(
  readSku,
  sku => mapIO(
    readCount,
    quantity => ({ sku, quantity })
  )
);

const order = runIO(readOrder);
// { sku: "PEN-01", quantity: 4 }
```

Steps are constructed before running; at run time, we fetch SKU first and then count. This synchronous example involves no real I/O, yet demonstrates the shape of composition.

### The Three Monad Laws in This Model

Let `f: A → IO<B>`, `g: B → IO<C>`, and `m: IO<A>`. We expect:

\[
\operatorname{flatMapIO}(\operatorname{pureIO}(a),f)
\simeq f(a)
\]

\[
\operatorname{flatMapIO}(m,\operatorname{pureIO})
\simeq m
\]

\[
\operatorname{flatMapIO}(\operatorname{flatMapIO}(m,f),g)
\simeq
\operatorname{flatMapIO}\bigl(m,\ a\mapsto\operatorname{flatMapIO}(f(a),g)\bigr)
\]

These equations express **left identity, right identity, and associativity**. However, `≃` must be understood under **the chosen observational semantics**, not `===` reference equality of two JavaScript closures.

When **every description-building operation obeys the convention of causing no effects at construction time** and task bodies run in deterministic order, we can reason about effect sequences across both groupings. If `f(a)` logs immediately when called to build an IO, or arbitrarily reads/mutates external state during construction, refactoring can create observable differences. Monad laws do not exempt code from controlling effects outside the model.

## 6. `IO` Does Not Automatically Turn Effectful Actions into Pure Functions

Compare:

```ts
const pureAdd = (a: number, b: number): number => a + b;

const readRandom: IO<number> = () => Math.random();
```

`pureAdd` is a pure transformation. `readRandom` is **a description of a computation that depends on randomness** wrapped in a function. Return values from `runIO(readRandom)` can differ on each call.

What improved is not "erasing effects," but **separating assembly time from execution time**:

```ts
const randomLabel: IO<string> = mapIO(
  readRandom,
  n => `Value: ${n}`
);
```

Creating `randomLabel` does not call `Math.random()` in this implementation. Calling `randomLabel()` still reads randomness.

### Cases That Break Deferred Intent

**Mistake 1 — effect happens before creating `IO`:**

```ts
const now = Date.now();               // Reads time immediately.
const fixedTime: IO<number> = () => now;
```

`fixedTime` looks like `IO` yet only returns a **value snapshot**. If you want to read the current time on every run:

```ts
const currentTime: IO<number> = () => Date.now();
```

**Mistake 2 — factory creating `IO` does work immediately:**

```ts
function makeBadTask(): IO<number> {
  console.log("Ran on creation!");
  return () => 7;
}

const task = makeBadTask(); // Already printed during construction.
```

**Correct per deferral convention:**

```ts
function makeDeferredTask(): IO<number> {
  return () => {
    console.log("Ran on run!");
    return 7;
  };
}
```

**Mistake 3 — confusing `pure` with deferral:**

```ts
const badTask = pureIO(Math.random());
// Already called Math.random(); every run returns the same captured number.

const actualRandom: IO<number> = () => Math.random();
```

**Rule:** to defer, you must **defer the effect-producing call itself**, not merely defer returning a value already produced by an effect.

## 7. Haskell: `IO a` Is an Action Value, While `main` Is Executed by the Runtime

In Haskell, pure functions and I/O actions are distinguished **explicitly in the return type**. For example:

```haskell
double :: Int -> Int
double n = n * 2

askName :: IO String
askName = getLine

program :: IO ()
program = do
  name <- askName
  putStrLn ("Hello, " ++ name)

main :: IO ()
main = program
```

Meaning:

- `double :: Int -> Int` is a pure function under normal Haskell semantics.
- `askName :: IO String` is **an IO action** capable of reading a line when executed by the runtime.
- `program :: IO ()` represents a sequence of actions: read a name, then print a greeting.
- `main` supplies the entry-point action to the runtime, where effectful work actually runs.

In Haskell, constructing and composing `IO` values can **be written as pure expressions**, while effects reside in the semantics of running the action. That **does not require** `IO` to be implemented as an AST syntax tree; it is an abstract type whose semantics are defined by the language/runtime.

Terminology note: Haskell is **non-strict** by default, yet laziness of expression evaluation and the execution order of **IO actions** are two distinct questions. `do` notation and `bind` define the **dependency/sequence** of actions in a program; it does not mean side effects happen while the compiler or programmer is merely declaring `program`.

### Comparison with TypeScript

| Aspect | Haskell `IO a` | TypeScript `type IO<A> = () => A` |
| --- | --- | --- |
| Effect distinction in type system | `IO a` supported by language type/semantic system | Only an alias for a zero-argument function |
| Execution time | Action executed by runtime when running program | Caller directly invokes thunk or `runIO` |
| Guarantee of "build without running effects" | Stronger semantic/type foundation in normal model | Relies on programmer discipline; factory functions can still cause effects |
| Result type | `IO a` | `IO<A>` |
| Composition | `do`, `(>>=)`, `fmap`, applicative | User-defined `mapIO`, `flatMapIO` functions |
| Asynchronous I/O | Haskell runtime model | Requires `Task` or a separate abstraction over Promises |

**Do not assume having a type alias named `IO` stops TypeScript from letting a pure function call `console.log`.** TypeScript has no built-in general effect checker in ordinary function types.

## 8. An Already-Created Promise Differs from an Unrun `Task`

In JavaScript, `Promise<A>` represents an asynchronous result. **A Promise does not automatically mean a lazy description.** Observe:

```ts
console.log("Start");

const alreadyStarted = new Promise<number>(resolve => {
  console.log("Executor runs immediately");
  resolve(10);
});

console.log("After creating Promise");

// Log order:
// Start
// Executor runs immediately
// After creating Promise
```

The executor passed to `new Promise(...)` runs **synchronously as soon as the Promise is created**. Calling `.then(...)` or `await` later is not when the work starts.

By contrast, we can define a **deferred asynchronous Task**:

```ts
type Task<A> = () => Promise<A>;
```

Example:

```ts
const delayedNumber: Task<number> = () =>
  new Promise(resolve => {
    console.log("Started when calling Task");
    resolve(10);
  });

// Nothing printed when creating delayedNumber.
const promise = delayedNumber();
// Now prints "Started when calling Task".
```

Thus:

```text
Promise<A>         : already has an object representing an async result
Task<A>            : describes how to start a task when called
Task<A>()          : executes to produce Promise<A>
await Task<A>()    : waits for the result of that run
```

**Be careful:** an `async` function starts running **as soon as it is called** up to its first suspension point, even though it returns a Promise. To defer, retain an **uninvoked function**.

```ts
async function fetchNumber(): Promise<number> {
  console.log("Starting fetchNumber");
  return 10;
}

const eagerPromise = fetchNumber(); // Already printed.
const lazyTask: Task<number> = () => fetchNumber(); // Not printed yet.

const result = await lazyTask(); // Only now does work begin.
```

The name `lazyTask` only describes **deferring start time**. It is not **memoized call-by-need**: calling `lazyTask()` multiple times can start the work multiple times.

## 9. `mapTask` and `flatMapTask`: Building Async Flows First, Running Later

Similar to synchronous `IO`:

```ts
const pureTask = <A>(value: A): Task<A> =>
  () => Promise.resolve(value);

function mapTask<A, B>(
  source: Task<A>,
  f: (value: A) => B
): Task<B> {
  return async () => f(await source());
}

function flatMapTask<A, B>(
  source: Task<A>,
  next: (value: A) => Task<B>
): Task<B> {
  return async () => {
    const value = await source();
    return next(value)();
  };
}
```

When calling `mapTask(source, f)` or `flatMapTask(source, next)`, this version **only constructs a function**. `source()` and `next(value)()` run only when the combined `Task` is invoked.

Example:

```ts
const readId: Task<string> = async () => {
  console.log("Reading identifier");
  return "user-7";
};

const readProfile = (id: string): Task<string> =>
  async () => {
    console.log(`Loading profile ${id}`);
    return `Profile ${id}`;
  };

const profileTask = flatMapTask(readId, readProfile);

// Nothing logged while building profileTask.
const profile = await profileTask();
// Logs "Reading identifier"
// Logs "Loading profile user-7"
// profile = "Profile user-7"
```

The two steps have a **data dependency**: `id` must be obtained from the first task before the argument to the second task is known. Using `flatMap` makes that dependency explicit.

### Failure in This `Task` Model

If `source()` returns a rejected Promise, `next` is not called in `flatMapTask` above, and the combined `Task` rejects. If `f` throws inside `mapTask`, the returned `Task` also rejects. This is **JavaScript Promise/async semantics**, not an automatic typed error channel like `Result`.

We can choose `Task<Result<A,E>>` when **expected errors** should become structured data. However, exceptions must still be caught/normalized at appropriate boundaries to preserve the contract.

## 10. Combining Independent Tasks: Sequential or Concurrent?

Two tasks that **do not depend on each other's results** can be described upfront and combined using an Applicative-style operation such as `map2`/`zip`.

### Sequential Composition

```ts
async function runSequential<A, B>(
  first: Task<A>,
  second: Task<B>
): Promise<readonly [A, B]> {
  const a = await first();
  const b = await second();
  return [a, b];
}
```

Here `second()` only starts after `first()` succeeds. This fits when ordering is required or resource constraints exist.

### Starting Both Before Waiting for Results

```ts
async function runConcurrent<A, B>(
  first: Task<A>,
  second: Task<B>
): Promise<readonly [A, B]> {
  const a = first();
  const b = second();
  return Promise.all([a, b] as const);
}
```

Here `first()` is called, then `second()` is called, and both Promises can make overlapping progress. **True multi-core CPU parallelism is not guaranteed.** For I/O with wait times, they can overlap each other's waiting periods.

Type-wise, both functions have a similar shape:

```text
(Task<A>, Task<B>) → Promise<[A, B]>
```

Yet **start order, timing, effects, and failure behavior differ**. Applicative is a pattern for combining tasks; it does not implicitly prescribe a specific execution schedule.

**Practical conditions:**

- Tasks must genuinely be **independent** to allow overlapping execution.
- `Promise.all` rejects when one Promise rejects, but **does not automatically cancel** the remaining tasks.
- If a task writes data or sends notifications, starting concurrently can introduce resource contention or state races.
- When results from all tasks must be collected, consider `Promise.allSettled` with a clear interpretation policy.
- For tasks requiring cancellation, deadlines, or retries, design corresponding mechanisms explicitly (such as cancellation signals and supporting protocols).

**Do not switch from sequential to concurrent merely because output types match.** Value equivalence does not guarantee full equivalence in timing and effects.

## 11. Building a Task Description Does Not Mean Executing a Transaction

An order-processing application has two parts:

1. **Business computation:** validate quantities, compute totals, decide validity.
2. **Real effects:** persist the order, reserve inventory, emit events, or send emails.

The business core can be designed as pure functions separated from the I/O boundary:

```ts
type OrderInput = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

type ValidOrder = Readonly<{
  sku: string;
  quantity: number;
  totalCents: number;
}>;

type OrderError = "INVALID_QUANTITY" | "INVALID_PRICE";

type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

function validateOrder(
  input: OrderInput
): Result<ValidOrder, OrderError> {
  if (
    !Number.isSafeInteger(input.quantity) ||
    input.quantity <= 0
  ) {
    return { ok: false, error: "INVALID_QUANTITY" };
  }

  if (
    !Number.isSafeInteger(input.unitPriceCents) ||
    input.unitPriceCents < 0
  ) {
    return { ok: false, error: "INVALID_PRICE" };
  }

  const totalCents = input.quantity * input.unitPriceCents;

  if (!Number.isSafeInteger(totalCents)) {
    return { ok: false, error: "INVALID_PRICE" };
  }

  return {
    ok: true,
    value: {
      sku: input.sku,
      quantity: input.quantity,
      totalCents
    }
  };
}
```

The function above only transforms data and returns a typed result, causing no side effects. In a real program, also validate SKU existence, authorization, business limits, and external input validity before trusting TypeScript types.

Persistence is supplied via a **port**:

```ts
type SaveOrder = (order: ValidOrder) => Task<string>;

function makeSaveOrder(
  save: SaveOrder,
  order: ValidOrder
): Task<string> {
  return save(order);
}
```

`SaveOrder` is an abstract interface: the application **does not know** whether the concrete adapter saves to a DB or calls a service. Importantly, this interface **by convention** expects `save(order)` only to build a `Task`, not execute I/O immediately.

Example composing with the pure core:

```ts
function planOrder(
  input: OrderInput,
  save: SaveOrder
): Result<Task<string>, OrderError> {
  const checked = validateOrder(input);

  if (!checked.ok) {
    return checked;
  }

  return {
    ok: true,
    value: makeSaveOrder(save, checked.value)
  };
}
```

`planOrder` returns **one of two values**:

```text
Err(OrderError)            -- business validation failed
Ok(Task<string>)           -- contains description of save-order task
```

At this point **there is no guarantee data has been saved**. Only when the caller extracts the `Task` from the `Ok` branch and runs it can saving occur.

```ts
const simulatedSave: SaveOrder = order =>
  async () => {
    console.log(`Saving ${order.sku}`);
    return "order-123";
  };

const prepared = planOrder(
  { sku: "PEN-01", quantity: 2, unitPriceCents: 1500 },
  simulatedSave
);

// Has not printed "Saving" yet.
if (prepared.ok) {
  const orderId = await prepared.value();
  // Now prints, and orderId = "order-123".
}
```

**Important note:** `planOrder` can only be treated as a pure plan builder if calling `save(order)` to create the `Task` **also causes no immediate effects**. TypeScript does not prove that; the port contract and adapter implementation must be verified. You can also defer calling the `save` factory itself if that condition cannot be controlled:

```ts
const deferredSave: Task<string> = () =>
  save(validatedOrder)();
```

In the last snippet, `validatedOrder` is a `ValidOrder` value assumed to be already validated. In a real program, it comes from the `Ok` branch of `validateOrder`.

## 12. Executing at the Boundary: A Way to Organize Applications

The **functional core, imperative shell** pattern helps separate:

- **Functional core:** pure functions processing data, making business decisions, returning `Result` or immutable data.
- **Imperative shell:** receiving requests, invoking I/O, coordinating time, and writing responses.

One way to organize this:

```mermaid
flowchart TD
    A["Input from UI/API"] --> B["Validate at boundary"]
    B --> C["Pure core: compute/check"]
    C --> D{"Result?"}
    D -->|Err| E["Map error to response"]
    D -->|Ok| F["Build Task/IO"]
    F --> G["Runtime / application boundary"]
    G --> H["Execute I/O"]
    H --> I["Receive result or error"]
    I --> J["Build response and telemetry"]
```

In this design, most business logic can be tested by calling pure functions, **without needing a network or DB**. The real tasks are replaced by stubs in tests.

### Example Injected Adapter

```ts
type Clock = Readonly<{
  now: Task<number>;
}>;

const realClock: Clock = {
  now: () => Promise.resolve(Date.now())
};

const fixedClock: Clock = {
  now: () => Promise.resolve(1730000000000)
};

function makeTimestampedLabel(
  clock: Clock,
  label: string
): Task<string> {
  return mapTask(
    clock.now,
    timestamp => `${label}@${timestamp}`
  );
}

const testTask = makeTimestampedLabel(fixedClock, "order");

// Clock not read during construction.
const label = await testTask();
// "order@1730000000000"
```

The clock is an **injected dependency**, not hidden inside business-processing functions. Swapping `realClock` for `fixedClock` makes tests repeatable.

However, `Clock` using `Task<number>` here is merely illustrative; if business rules require timezone handling, synchronization, precision, or monotonicity, additional specific contracts must be defined. Decoupling dependencies does not replace proper domain data design.

## 13. Error Handling: `Task<Result<A, E>>` and Exception Boundaries

Two kinds of failures can occur:

1. **Expected failures in the business domain:** invalid input, insufficient inventory, policy rejection.
2. **Technical failures at runtime:** timeouts, connection loss, malformed responses, library exceptions.

Use `Result<A,E>` to model expected errors; for asynchronous tasks, a common pattern is:

```ts
type TaskResult<A, E> = Task<Result<A, E>>;
```

That is, **an unrun function that, when run, returns a Promise containing a `Result`** (if the task completes as expected).

```ts
type ReadError = "NOT_FOUND" | "UNAVAILABLE";

type FetchText = (key: string) => Promise<string | null>;

function readTextTask(
  key: string,
  fetchText: FetchText
): TaskResult<string, ReadError> {
  return async () => {
    try {
      const text = await fetchText(key);

      return text === null
        ? { ok: false, error: "NOT_FOUND" }
        : { ok: true, value: text };
    } catch {
      return { ok: false, error: "UNAVAILABLE" };
    }
  };
}
```

The snippet maps exceptions from `fetchText` to `"UNAVAILABLE"` because the example lacks finer classification signals. **Do not claim every exception is a timeout**, nor expose stack traces and technical secrets in public errors. If the API provides distinct error codes, classify timeout, permission, rate limit, etc. based on reliable evidence.

**No absolute totality guarantee.** A `Task` may never finish, be cancelled, or fail outside the `try` block. `Task<Result<...>>` models a **typed result channel**; it does not automatically provide timeouts, idempotency, retries, or a guarantee of never rejecting.

### When Composing `TaskResult`s

Keep business transformation functions pure:

```ts
const parseNonEmpty = (
  raw: string
): Result<string, "EMPTY"> =>
  raw.trim().length > 0
    ? { ok: true, value: raw.trim() }
    : { ok: false, error: "EMPTY" };
```

With `TaskResult`, chaining steps requires clarifying **extensible error types** or normalizing errors into a union. Do not collapse every error into a string `"FAILED"` just to force types to align.

## 14. Re-Running IO and Issues of Retry, Idempotency, and Transactions

Running an `IO` description multiple times is a design decision with consequences:

```ts
let sent = 0;

const sendMessage: IO<void> = () => {
  sent += 1;
};

runIO(sendMessage);
runIO(sendMessage);

// sent === 2
```

If the real task sends an email, persists an order, or transfers money, **two runs can create two effects**. Calling `IO` a "description" does not automatically imply **at-most-once** or **exactly-once** execution.

### Questions That Must Be Answered

| Question | Risk if ignored |
| --- | --- |
| How many times does the task run? | Duplicate orders/notifications |
| Is retrying on timeout safe? | Server may have executed even if client missed the response |
| Is there an idempotency key? | Cannot identify repeated calls with the same intent |
| Does the task perform multiple writes? | Partial success, partial failure |
| Are transactions/compensation needed? | Inconsistent system state |
| Who owns the `run` decision? | Multiple layers start the same task |

**Idempotency** is a business/protocol property: executing the same intent multiple times leaves the same desired effect outcome as executing once. It is not created merely by the `IO` type.

A common pattern is attaching an *idempotency key* or stable request ID to write actions, then deduplicating on the responsible receiving system. Some workflows also need DB transactions, version checks, or compensation mechanisms. These are decisions at the **effect boundary**, not pure transformations.

### Memoization Is Not Always the Answer

Caching a single run can avoid restarting certain tasks, yet introduces new concerns: cache lifetime, whether errors get cached, concurrent callers, cancellation, stale data, retries, and access control. For writes with external consequences, **client-process memoization does not replace server-side idempotency**.

## 15. Testing: Proving Construction Does Not Run and Execution Produces Effects

We can use pure stubs/observation data to test **start timing**.

```ts
const events: string[] = [];

const makeTestIO = (): IO<number> =>
  () => {
    events.push("executed");
    return 21;
  };

const source = makeTestIO();
const doubled = mapIO(source, n => n * 2);

// Right after building:
// events = []
if (events.length !== 0) {
  throw new Error("IO ran too early");
}

const first = runIO(doubled);
// first = 42; events = ["executed"]

const second = runIO(doubled);
// second = 42; events = ["executed", "executed"]
```

Tests should verify **not only results**, but also **execution counts and timing**:

- Does building the task log, make network calls, or update state?
- How many times does running once invoke dependencies?
- Does `flatMap` run the second step **after** receiving the first step's result?
- If the first `Task` fails, is the second `Task` prevented from running?
- Is multiple execution permitted? If not, who prevents duplicates?
- In real tests, can Clock, DB, HTTP, and Logger be replaced with fake adapters?

### Asynchronous Test Example

```ts
const log: string[] = [];

const first: Task<number> = async () => {
  log.push("first");
  return 2;
};

const second = (value: number): Task<number> =>
  async () => {
    log.push(`second:${value}`);
    return value * 3;
  };

const workflow = flatMapTask(first, second);

if (log.length !== 0) {
  throw new Error("Task started before run");
}

const value = await workflow();
// value = 6
// log = ["first", "second:2"]
```

This **verifies the behavior of sample functions**, not a proof that every task defers properly. TypeScript does not stop another factory from calling `fetch()` when building a `Task`.

## 16. Common Misconceptions

| Claim | Correction |
| --- | --- |
| "Wrapping an operation in `IO` removes side effects." | No. `IO` **describes, orders, and controls when** side effects occur; effects still happen on execution. |
| "`IO<A>` is a ready value `A`." | No. `IO` describes a task that can return `A` when executed. |
| "In TypeScript, `IO<A> = () => A` is effect-checked." | No. It only describes a function type; it does not forbid effects at construction time. |
| "Creating a Promise without `await` means the task hasn't started." | False. Many Promises/tasks begin running as soon as created. |
| "`Task<A> = () => Promise<A>` automatically memoizes." | False. A regular `Task` can restart on every call. |
| "`mapIO` immediately runs the source task." | Not in this lesson's definition: it returns a new thunk and runs source only when the thunk is called. |
| "`flatMap` lets you freely reorder I/O." | No. It expresses dependency; associativity does not permit reordering effects. |
| "Applicative always means parallel execution." | No. Execution schedule depends on context and implementation. |
| "`Task<Result<A,E>>` cannot fail outside `Err`." | No. A `Task` can still hang, be cancelled, reject, or throw unhandled errors. |
| "Calling an IO multiple times is like reading a cached result." | Not by default; it may re-execute every effect. |
| "`IO` is an AST that requires a separate interpreter." | No. `IO` can be represented via closures or other runtime mechanisms. |
| "Wrapping order validation in IO makes it safer." | Extract pure validation outside; keep I/O tasks at explicit boundaries. |

## 17. Self-Check Exercises and Solutions

### Exercise 1. Predict When Logs Appear

```ts
const log: IO<void> = () => console.log("HELLO");
const combined = mapIO(log, () => 42);

console.log("READY");
const result = combined();
```

**Answer:** Prints `"READY"` first, then `"HELLO"` when `combined()` runs. `result` is `42`. Building `log` and `combined` **does not run** `console.log("HELLO")`.

### Exercise 2. Spot the "Fake Deferral" Bug

```ts
const task = pureIO(Date.now());
```

Question: Does `Date.now()` run at build time or run time? If you need a fresh timestamp on every run, how do you fix it?

**Answer:** `Date.now()` ran when the argument expression was evaluated, before entering `pureIO`. Fix:

```ts
const task: IO<number> = () => Date.now();
```

### Exercise 3. Why Is `mapIO` Insufficient When the Next Step Is Also `IO`?

Given:

```ts
const readId: IO<number> = () => 7;
const getName = (id: number): IO<string> =>
  () => `user-${id}`;
```

Why does `mapIO(readId,getName)` have a different type from `flatMapIO(readId,getName)`?

**Answer:** `mapIO` returns `IO<IO<string>>`: running the outer layer yields another `IO`. `flatMapIO` returns `IO<string>`: when run, it also executes the `IO` produced by `getName(id)`, returning the final `string`.

### Exercise 4. Promise and Task

```ts
const promise = new Promise(resolve => {
  console.log("start");
  resolve(1);
});

const task = () => new Promise(resolve => {
  console.log("task-start");
  resolve(2);
});
```

Which log appears immediately when defining the two variables?

**Answer:** `"start"` appears immediately because the Promise executor runs on creation. `"task-start"` **does not appear yet** because `task` is still an uninvoked function.

### Exercise 5. Number of Task Executions

```ts
let counter = 0;

const increment: IO<number> = () => ++counter;

const value = mapIO(increment, x => x * 10);
runIO(value);
runIO(value);
```

What are the results and the final `counter`?

**Answer:** First run returns `10`, second run returns `20`; `counter === 2`. `mapIO` does not memoize the source.

### Exercise 6. Ordering Dependencies

Step 1 reads `userId`. Step 2 calls an API to fetch orders for that `userId`. Can both steps run concurrently and independently?

**Answer:** Not if `userId` is unknown beforehand: step 2 depends on step 1's result. A `Task` using `flatMapTask(readUserId, id => loadOrders(id))` expresses the dependency order cleanly. Concurrency only applies to tasks **whose inputs are already independently determined**.

### Exercise 7. Does `IO` Mean "No Side Effects"?

```ts
const send = (): IO<void> =>
  () => console.log("Sending notification");
```

How many times does the side effect occur when calling `const x = send();` then `x(); x();`?

**Answer:** Building `x` prints nothing; calling `x()` twice prints twice. The `IO` type lets you **control when execution occurs**, not guarantee single execution.

### Exercise 8. When Errors Are Modeled with `Result`

A service-reading `Task` rejects due to the network, while an order lacks inventory. Should both return the same `"INVALID_INPUT"` code?

**Answer:** No. Infrastructure errors should be classified as integration failures, while inventory errors are business errors that may need `requested`/`available` details. You can model outcomes with `Task<Result<A, AppError>>`, where `AppError` separates both categories and restricts public details appropriately.

### Exercise 9. Testing Deferral

Write a test confirming `makeSaveOrder` does not save data when building the `Task`, only when running it.

**Hint:**

```ts
let saves = 0;

const fakeSave: SaveOrder = _order =>
  async () => {
    saves += 1;
    return "id-1";
  };

const order: ValidOrder = {
  sku: "PEN-01",
  quantity: 1,
  totalCents: 1500
};

const task = makeSaveOrder(fakeSave, order);
// saves === 0

await task();
// saves === 1
```

In the test, maintain the convention that `fakeSave(order)` only builds the `Task` without starting work immediately.

## 18. Checklist for Designing an IO/Task API

Before introducing an `IO` or `Task` type, ask:

1. **Where are the effect points?** State reads/writes, network, files, logs, time, randomness, or UI updates?
2. **Is building the description pure?** Are APIs called, logs written, or time read when creating the `IO`/`Task`?
3. **What is the result type?** `IO<A>`, `Task<A>`, `Task<Result<A,E>>`, or another context?
4. **Who is allowed to run it?** Is there a clear application/runtime boundary, or are tasks invoked in many places?
5. **What is the execution schedule?** Which steps have data dependencies, which are independent, can any overlap or must they be sequential?
6. **Is running multiple times safe?** Are idempotency keys, transactions, or deduplication mechanisms needed?
7. **Where do errors live?** How are expected failures modeled; at which layer are exceptions/rejections caught?
8. **Are timeouts/cancellations/retries needed?** Are they necessary and appropriate for the task's semantics?
9. **Is it testable?** Can Clock, DB, HTTP, and Logger be injected and can tests verify building the task causes no effects?
10. **What are optimizations based on?** Use lazy/`IO` for clear boundaries, without assuming every thunk is faster or uses less memory.

**Conclusion:** `IO<A>` helps separate **a value describing an effectful computation** from **the action of executing that computation**. Used properly, descriptions can be composed with higher-order functions before tasks begin, making the pure business core easier to test and I/O boundaries clearer. Still, `IO` **does not erase effects** and does not automatically guarantee timing, execution counts, or transactional safety; those properties must be specified explicitly via language semantics, abstractions, and application architecture.
