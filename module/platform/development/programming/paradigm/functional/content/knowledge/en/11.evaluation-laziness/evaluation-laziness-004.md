# When is a computation actually triggered?

In the **Evaluation and laziness** chapter of **Functional Programming**, the question “when does the computation run?” is no less important than “what result does the computation produce?” An expression may have already been **described**, a function may have already been **created**, yet computing the value may happen immediately, only on demand, or never at all.

This directly affects performance, the ability to handle infinite sequences, side-effect ordering, error timing, and how we reason about programs. **Lazy evaluation** is the strategy of deferring a computation until its result is actually needed. However, deferral must be distinguished from **strict/eager evaluation**, **asynchronous execution**, and **memoization**.

The TypeScript examples in this lesson use JavaScript, which predominantly evaluates arguments strictly, while providing explicit deferral mechanisms such as wrapper functions (*thunks*) and generators. A few Haskell examples illustrate how a language with default lazy evaluation handles result demand.

## Learning objectives

After this lesson, you will be able to:

1. Explain **evaluation**, **demand**, **forcing**, **eager**, and **lazy** with concrete examples.
2. Identify evaluation timing for arguments, conditional branches, deferred expressions, generators, and Promises.
3. Distinguish **call-by-value**, **call-by-name**, and **call-by-need**, especially regarding re-evaluation versus result sharing.
4. Design pipelines that process only the elements genuinely demanded.
5. Analyze trade-offs in memory, error timing, side effects, and reusability.

## 1. What does “triggering” a computation mean?

**Expression evaluation** is the process of determining an expression's value or behavior according to language rules. When saying a computation is “triggered,” we usually want to know **when the work to compute the value begins executing**. That does not necessarily coincide with when the work finishes.

For example, adding two numbers is small work that can finish right away. A network data-read call may **start** immediately yet **complete** later. A lazy transformation may be described without having read any source element yet.

Key terms to grasp:

| Term | Meaning | Question to ask |
|---|---|---|
| **Eager/strict** | Input values are usually computed before being used in a call | Does it compute even if the result is unused? |
| **Deferred** | Work is packaged so it can be triggered later | Who will invoke or trigger it? |
| **Lazy** | Work is only performed when a needed result is demanded | What demand makes it run? |
| **Demand** | A context needs to know a value to proceed | Is the result truly needed? |
| **Force** | Requesting a value from a deferred computation | To what depth is evaluation forced? |
| **Memoization** | Storing the result of an executed computation for reuse | Must the next request recompute it? |

We can visualize a deferred computation as follows:

```text
Create computation description
         |
         v
    Unevaluated
         |
         | someone needs the value (demand / force)
         v
     Evaluation
         |
         +----> Return result (optionally memoize for reuse)
         |
         +----> Raise error if computation fails
```

The crux is that **the existence of a computation description does not guarantee the computation has run**. Conversely, a computation in an eager environment can still run even if the caller ignores the return value.

## 2. In JavaScript, arguments are usually computed before the call

Consider this TypeScript snippet:

```ts
function calculate(): number {
  console.log("Computing argument");
  return 10 * 2;
}

function accept(value: number): number {
  console.log("Entered accept");
  return value + 1;
}

const answer = accept(calculate());
// Prints in order:
// Computing argument
// Entered accept
// answer === 21
```

Because `accept`'s argument is the expression `calculate()`, JavaScript must evaluate that argument expression before entering `accept`'s body. This holds true even when `accept` does not use the parameter:

```ts
function ignore(_value: number): string {
  return "finished";
}

ignore(calculate()); // Still prints "Computing argument"
```

This illustrates **call-by-value**: the function receives the evaluated value of the argument. For objects in JavaScript, the passed “value” is a reference to the object; this **does not mean the object is deep-copied**.

### 2.1. Strict does not mean every sub-expression runs

Conditional operators follow **short-circuit** rules: evaluating only what is necessary to determine the result.

```ts
function expensiveCheck(): boolean {
  console.log("Checked");
  return true;
}

const a = false && expensiveCheck(); // Does not call expensiveCheck
const b = true || expensiveCheck();   // Does not call expensiveCheck
const c = true && expensiveCheck();  // Calls expensiveCheck

const value: number | null = null;
const fallback = value ?? (expensiveCheck() ? 1 : 0);
// Calls expensiveCheck because the left side of ?? is null.
```

Similarly, in `condition ? whenTrue() : whenFalse()`, only one of the two branches is evaluated. For `&&` and `||`, JavaScript returns the selected operand's value rather than coercing the entire expression to a boolean. With `??`, the right-hand side only runs when the left-hand side is `null` or `undefined`.

Thus, “JavaScript is an eager language” only describes its **normal evaluation strategy**, without contradicting conditional rules or explicit deferral mechanisms.

## 3. Deferring with a wrapper function: create first, compute later

A **thunk** is a zero-argument function used to wrap a computation, giving control over when that computation is called:

```ts
function heavyWork(): number {
  console.log("Computing");
  return 6 * 7;
}

const eagerResult = heavyWork();
// Prints "Computing" immediately on the line above.

const later = () => heavyWork();
// Only creates a function; prints nothing more yet.

const lazyResult = later();
// Now prints "Computing"; lazyResult === 42.
```

The two expressions mean different things:

- `heavyWork()` asks to perform the work **immediately at the call site**.
- `() => heavyWork()` creates a **function value** representing the work; the work only runs if `later()` is called.

In JavaScript, **passing a thunk** itself still passes a value via call-by-value. The deferral comes from the programmer **not invoking the wrapper immediately**.

### 3.1. Call-by-name and call-by-need differ on recomputation

In programming language theory, three strategies are worth distinguishing:

| Strategy | When argument expression is evaluated | If value is needed twice |
|---|---|---|
| **Call-by-value** | Before entering the function body | Usually evaluated once, then the existing value is used |
| **Call-by-name** | When the argument expression is needed | May be re-evaluated on each reference |
| **Call-by-need** | The first time the argument expression is needed | Memoizes the result and shares it for later uses |

Let us simulate the call-by-name idea using a thunk called twice:

```ts
function sumTwice(getNumber: () => number): number {
  return getNumber() + getNumber();
}

const withoutCache = () => {
  console.log("Computing 21");
  return 21;
};

const total = sumTwice(withoutCache);
// Prints "Computing 21" twice.
// total === 42
```

This simulation does not turn TypeScript into a call-by-name language: we **actively invoke** `getNumber()` inside the function body. It illustrates an important consequence: without storing the result, a deferred computation may be executed multiple times.

### 3.2. Deferring with result memoization

A **call-by-need**-style thunk can be simulated by storing the result after the first successful evaluation:

```ts
function memoizeThunk<T>(compute: () => T): () => T {
  let state:
    | { kind: "pending" }
    | { kind: "ready"; value: T } = { kind: "pending" };

  return () => {
    if (state.kind === "ready") {
      return state.value;
    }

    const value = compute();
    state = { kind: "ready", value };
    return value;
  };
}

const withCache = memoizeThunk(() => {
  console.log("Computing 21");
  return 21;
});

const cachedTotal = sumTwice(withCache);
// Only prints "Computing 21" once.
// cachedTotal === 42
```

The moment `withCache` is **created** does not trigger the computation. The first call evaluates `compute()` and caches the result; the second call returns the cached result. In this particular implementation, **if `compute()` throws an error, the error is not cached**, so the next call will retry computing.

Note that the example uses a mutable `state` variable inside the closure. That is an **internal caching mechanism**, not a stateless function in a rigid sense. With pure computations, caching usually does not change observable results; however, if `compute` logs, reads the clock, writes to a database, or performs other side-effectful work, deferring and running only once can **change behavior**. The log in the example above was added specifically so learners can see the trigger count.

## 4. When does a language with default lazy evaluation force evaluation?

In lazy languages like Haskell, an expression can represent unexecuted work. The system evaluates only the portion **actually required** to produce the result. Under typical Haskell implementations, laziness comes with **result sharing** in the spirit of call-by-need.

Haskell example:

```haskell
answer = let unused = error "not evaluated" in 42
-- answer has value 42: the variable unused is not needed.

firstFive = take 5 [1..]
-- firstFive = [1,2,3,4,5]
```

In `answer`, defining `unused` does not mean the error-raising expression ran. Since the result is `42` and does not need `unused`, the `error` call is never forced. In `take 5 [1..]`, the integer list is described as an infinite sequence, yet returning the first five elements only demands **a finite prefix**.

### 4.1. “Forcing evaluation” is not synonymous with “computing everything”

In a lazy system, composite values can be evaluated **partially**. For instance, if we need to know the outer structure of a list to take its first element, the program does not necessarily have to compute the entire tail.

```haskell
first = head (1 : undefined)
-- first = 1
```

`undefined` is a value that cannot evaluate to a normal result. However, `head` only needs the first element, so the tail is not evaluated in this example.

Distinguish two levels:

1. **Evaluating just enough to recognize the outer structure** of a value (e.g., whether a list is empty or has an element).
2. **Deeply evaluating** inner components if the consumer actually needs them.

How far a language or library “forces” a value depends on the strategy and operation used. Do not assume that a small demand will evaluate an entire structure.

### 4.2. A computation may never run

If a deferred expression is never used, the computation may **never be executed**. This is part of the value of laziness: avoiding computations that do not serve the result. But it also means placing a side effect in a deferred spot may cause that side effect to happen later than expected, or not at all. Therefore, functional style encourages keeping data transformations **pure**, while interactions with the outside world are managed explicitly.

## 5. Generators in JavaScript: each `next()` demands more work

JavaScript does not have default lazy evaluation for every expression, yet **generators** are a mechanism for providing values on demand. Calling a `function*` creates an **iterator**; the generator body does not run immediately upon iterator creation.

```ts
function* squaresFromOne(): Generator<number> {
  let n = 1;

  while (true) {
    console.log("Computing square of " + n);
    yield n * n;
    n += 1;
  }
}

const cursor = squaresFromOne();
// Nothing printed yet.

const first = cursor.next();
// Prints "Computing square of 1".
// first = { value: 1, done: false }

const second = cursor.next();
// Prints "Computing square of 2".
// second = { value: 4, done: false }
```

Each call to `next()` **resumes running** the generator until the next `yield` or completion. The generator pauses at `yield`, preserving execution position and local state to continue later.

Note:

- **Creating an iterator** via `squaresFromOne()` does not run the generator body.
- **Calling `next()`** demands computing the next value.
- **Reusing the same iterator** continues from the current position rather than automatically recomputing initial values.
- Generators typically **do not memoize all emitted values**. To re-read from the start, create a new iterator or design a separate storage mechanism.

Creating the iterator may still require **evaluating argument expressions** passed into the generator call. Laziness here pertains to **the generator body**, not every expression surrounding it.

## 6. Lazy pipelines: doing only the work needed for the output

The benefit of laziness becomes clearer when composing multiple transformations. Consider the problem: from positive integers, select even numbers, square them, and take only **the first three results**.

First, build generator functions focused on pure data transformations:

```ts
function* integersFrom(start: number): Generator<number> {
  let current = start;
  while (true) {
    yield current;
    current += 1;
  }
}

function* filterLazy<T>(
  input: Iterable<T>,
  predicate: (value: T) => boolean
): Generator<T> {
  for (const value of input) {
    if (predicate(value)) {
      yield value;
    }
  }
}

function* mapLazy<A, B>(
  input: Iterable<A>,
  project: (value: A) => B
): Generator<B> {
  for (const value of input) {
    yield project(value);
  }
}

function take<T>(input: Iterable<T>, limit: number): T[] {
  if (!Number.isInteger(limit) || limit < 0) {
    throw new RangeError("limit must be a non-negative integer");
  }

  const output: T[] = [];
  if (limit === 0) return output;

  for (const value of input) {
    output.push(value);
    if (output.length === limit) break;
  }

  return output;
}

const evens = filterLazy(integersFrom(1), n => n % 2 === 0);
const squares = mapLazy(evens, n => n * n);
const firstThree = take(squares, 3);

// firstThree = [4, 16, 36]
```

Creating `evens` and `squares` only **assembles the transformation descriptions**. It is `take(squares, 3)` that creates demand for values from the pipeline. To get the first three even numbers, the pipeline checks numbers `1` through `6` and only squares `2`, `4`, and `6`. It does not need to generate larger numbers.

The flow of demand can be visualized as:

```text
take(3) demands a result
    │
    ▼
mapLazy demands an even number
    │
    ▼
filterLazy reads source sequence until finding an even number
    │
    ▼
mapLazy squares the received number
    │
    ▼
take receives the result, then requests more if still short
```

### 6.1. Comparison with standard array methods

The following TypeScript looks like a pipeline, but uses **eagerly evaluated** array methods:

```ts
const values = [1, 2, 3, 4, 5, 6];

const eager = values
  .filter(n => n % 2 === 0)
  .map(n => n * n)
  .slice(0, 2);

// eager = [4, 16]
```

`filter` traverses the input array and builds an intermediate array; `map` transforms the filtered elements into a new array; `slice` then selects the first two elements. `slice` **cannot turn back time** to prevent the earlier `filter` and `map` steps from having run. Array pipelines like this still fit moderate datasets because they are clear and readable; choose generators/iterators when saving computation or streaming data truly matters.

### 6.2. Infinite sequences still need a stopping point

The `integersFrom` example can continue indefinitely. `take` sets an explicit bound so the snippet completes. Writing a consumer that tries to collect the **entire** infinite iterator into an array may fail to terminate and exhaust resources. **Lazy does not mean zero cost; it only shifts cost to the moment of demand.**

## 7. Promises and `async/await`: asynchronous does not mean lazy

A common misconception is: “A `Promise` represents a future result, so work has not started yet.” In JavaScript, **the executor of `new Promise(...)` runs immediately** when the Promise is created:

```ts
const promise = new Promise<number>(resolve => {
  console.log("Executor starts");
  resolve(7);
});

console.log("After creating Promise");

// Prints:
// Executor starts
// After creating Promise
```

A Promise represents **a future or already settled completion state**, and by itself does not guarantee deferring work. Callbacks registered with `.then(...)` are scheduled via microtasks; that is a matter of **scheduling when callbacks run**, distinct from whether the underlying computation has started.

Similarly, calling an `async function` begins executing its body immediately and runs synchronously up to the first suspension point:

```ts
async function loadNumber(): Promise<number> {
  console.log("Before await");
  await Promise.resolve();
  console.log("After await");
  return 42;
}

const pending = loadNumber();
console.log("After call");

// Print order:
// Before await
// After call
// After await
```

If an `async function` has no `await`, its body may run to completion immediately upon calling; the result is still wrapped in a Promise. Calling `fetch(url)` typically initiates the network request right at the call; `await`ing the returned Promise is not the signal that “starts sending.”

To **defer the start time** of an asynchronous operation, defer **the call that creates the task** itself:

```ts
// Creates a function without calling fetch yet.
const startRequest = (url: string) => () => fetch(url);

const requestLater = startRequest("/api/report");
// No request sent here yet.

// Only when explicitly invoked:
// const responsePromise = requestLater();
```

Ask two separate questions: **“When does the task start?”** and **“When does the result become ready?”** For asynchronous streaming pipelines, also examine whether the data source pushes values (*push*) or yields only when the consumer calls `next()` (*pull*), since exact behavior depends on the library and I/O source.

## 8. Laziness changes error timing and side effects

With eager computation, errors can appear right when creating a value. When deferred, the same error may **appear only when the result is demanded**.

```ts
function parsePositive(text: string): number {
  const value = Number(text);

  if (!Number.isFinite(value) || value <= 0) {
    throw new Error("Value must be a finite positive number");
  }

  return value;
}

const deferred = () => parsePositive("invalid");
// Does not throw when creating deferred.

// deferred(); // Throws error at this call.
```

This has two sides. If a branch does not need the erroneous data, the program avoids an unnecessary computation. But if a misconfiguration is hidden inside a thunk, the error may surface far from initialization, making root-cause diagnosis harder.

With side effects, timing and execution count also matter:

```ts
let attempts = 0;

const action = () => {
  attempts += 1;
  return attempts;
};

const deferredA = action;             // Has not incremented attempts yet.
const one = deferredA();              // attempts === 1
const two = deferredA();              // attempts === 2

const deferredOnce = memoizeThunk(action);
const three = deferredOnce();         // attempts === 3
const stillThree = deferredOnce();    // attempts is still 3
```

This is why you should avoid placing operations like payments, business logging, or data persistence into a lazy pipeline without specifying **who consumes**, **when consumption occurs**, **whether it can be consumed multiple times**, and **what happens if stopped halfway**. Functional programming style makes reasoning easier when most transformations are **pure functions** on immutable data and side effects are managed at clear boundaries.

## 9. When to choose eager, lazy, or memoized lazy?

There is no single best strategy for every scenario.

| Scenario | Usually sensible choice | Reason |
|---|---|---|
| Computing an addition, small check, or cheap transformation | **Eager** | Readable and predictable error timing |
| Processing a large source, taking only the first few elements | **Lazy iterator/generator** | Avoids processing unnecessary data |
| Describing a pipeline and running only when a consumer exists | **Lazy** | Decouples building the computation from demanding results |
| Expensive pure computation, same result used multiple times | **Lazy + memoization** | Avoids recomputing if the value is demanded |
| Side-effectful work that must happen exactly once | **Explicit task lifecycle management** | Simple caching does not replace business guarantees |
| Data source requiring file closure or connection release | **Explicit close/cancel rules** | Partial consumption can leave resources open |

### 9.1. Less obvious costs

**Retained memory:** A thunk can hold a reference to a large object through a closure even before being called. A cache can retain a large result after computation finishes. Laziness only saves memory if storage and data lifecycles fit.

**Dispatch overhead:** Creating many thunks, iterators, and `next()` steps can incur extra overhead compared to a direct loop. For small datasets and cheap computations, eager is often simpler.

**Ordering:** For ordered data, lazy transformations preserve element order, yet **when** callbacks run is shifted to consumption time. If callbacks have side effects, switching from eager to lazy can alter observable behavior order.

**Repeated evaluation:** Deferring without memoizing can cause expensive computations to repeat. Conversely, unbounded memoization can grow memory. Only cache when benefits and lifecycles justify it.

**Early exit and cancellation:** A consumer taking only a few elements can skip remaining work. For data from networks, files, or databases, design cancellation/closing mechanisms if resources remain active.

## 10. Exercises for predicting runtime timing

Write down the expected line output order yourself before looking at the answers.

### Exercise 1: Function called or only created?

```ts
function show(label: string): number {
  console.log(label);
  return 10;
}

const first = show("A");
const second = () => show("B");
const chosen = false ? second() : first;
console.log("C", chosen);
```

**Question:** Is `B` printed? Which lines appear, and in what order?

### Exercise 2: Two demands, two computations?

```ts
let calls = 0;
const compute = () => {
  calls += 1;
  return 5;
};

const plain = () => compute();
const cached = memoizeThunk(compute);

plain();
plain();
cached();
cached();

console.log(calls);
```

**Question:** What is `calls`? Why do the two kinds of thunks behave differently?

### Exercise 3: Infinite data stream

Given the pipeline:

```ts
const chosen = take(
  mapLazy(
    filterLazy(integersFrom(1), n => n % 3 === 0),
    n => n + 1
  ),
  2
);
```

**Question:** What is `chosen`? How many initial source numbers must the pipeline read?

<details>
<summary>Answers and explanations</summary>

1. Prints `A` then `C 10`. `show("A")` is called immediately; `second` is only a created function; the branch `false ? second() : first` does not call `second`.
2. `calls === 3`. `plain()` executes `compute()` twice; `cached()` executes on the first call and reuses the result on the second call.
3. `chosen` is `[4, 7]`. The filter receives the first two multiples of 3 (`3` and `6`), so it only needs to read the first six source numbers.

</details>

## Key takeaways

- **Eager:** computation is performed immediately when the evaluation context requires it; ordinary JavaScript function arguments are evaluated before entering the function body.
- **Lazy:** computation is deferred until its result is demanded; unneeded parts may not run.
- **Call-by-name** may re-evaluate; **call-by-need** memoizes to share computed results.
- **Thunks** and **generators** let programmers control computation timing in a predominantly eager language.
- **Promise/async** address asynchronous completion and scheduling, and do not automatically ensure initial work has not started.
- Laziness is very useful for **pure transformations**, large pipelines, and partial data consumption. Explicitly determine error timing, side effects, resource management, and cache costs when applying it in software design.
