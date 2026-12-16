# Call-by-value, call-by-name, and call-by-need

When calling a function, we often focus on **what the function does** and rarely ask **when the arguments are computed**. The second question is the subject of *evaluation strategy*. It determines whether the program evaluates argument expressions immediately before the call, waits until parameters are used, and if a parameter is used multiple times, whether it recomputes the expression or reuses the already-computed result.

Three classic strategies are **call-by-value**, **call-by-name**, and **call-by-need** (often associated with *lazy evaluation* with result sharing). They connect directly to functional programming (*FP*) thinking: helping explain pure computations, recursion, how to avoid redundant computation, as well as how *side effects* behave when execution timing changes.

In this lesson, examples primarily use TypeScript/JavaScript to **simulate** the strategies. Keep in mind: JavaScript normally evaluates **function call arguments before entering the function body**. A function accepting a callback or thunk is a programming technique we actively construct; it does not switch all of JavaScript to call-by-name or call-by-need.

## Learning objectives

After studying this lesson, you will be able to:

1. Distinguish argument evaluation timing, evaluation count, and result-caching capability across the three strategies.
2. Trace step-by-step evaluation of an expression when a parameter is unused, used once, or used multiple times.
3. Explain why call-by-name may evaluate repeatedly, whereas call-by-need defers **and memoizes** the result.
4. Write a *thunk* and a thunk memoizer in TypeScript, while recognizing the limits of the simulation.
5. Analyze impacts on purity, side effects, exceptions, termination, memory, and performance.
6. Distinguish call-by-need from other mechanisms such as short-circuiting, generators, `Promise`, `map`, and `reduce`.

## 1. What does an evaluation strategy decide?

Consider the hypothetical call:

```text
combine(expensive())
```

`expensive()` is an **expression** that may take a long time to compute, raise an error, or produce side effects. `combine` may use the parameter value zero times, once, or multiple times. The evaluation strategy answers:

- Does `expensive()` run **before** entering `combine`, or only when `combine` needs it?
- If `combine` reads the parameter twice, does `expensive()` run **once or twice**?
- If the parameter is never read, does the argument expression need to run?

| Strategy | When is the argument expression computed? | If the parameter is used multiple times | If the parameter is not used |
| --- | --- | --- | --- |
| **Call-by-value (CBV)** | Before executing the function body | The computed result is reused | The expression is still computed upfront |
| **Call-by-name (CBN)** | Each time the parameter is actually requested | May **recompute** the expression each time | Not computed |
| **Call-by-need (CBNeed)** | The first time the parameter is actually requested | **Memoizes and shares** the first result | Not computed |

Two keywords help remember:

- **Strict/eager:** evaluates argument expressions before the function body uses them, like ordinary function calls under CBV.
- **Non-strict/lazy:** does not require evaluating an expression if its result is not needed for the output. Both CBN and CBNeed can avoid computing unused arguments; CBNeed adds sharing.

**Do not equate “lazy” with “fast.”** Deferral can avoid redundant work, but it can add management overhead and hold intermediate values in memory longer.

## 2. Tracing the same expression under three strategies

Suppose we have the mathematical definition:

```text
twice(x) = x + x
slow()   = 20 + 1

twice(slow())
```

The expression `slow()` simply means returning `21` with no side effects. Because `twice` uses parameter `x` twice, we observe differences in **computation count**:

### 2.1. Call-by-value: compute upfront, pass the result

```text
twice(slow())
  -> compute slow() = 21           [1 time]
  -> bind x = 21
  -> x + x
  -> 21 + 21
  -> 42
```

Once `slow()` is computed, the function body uses the **value** `21`. There is no reason to rerun the original expression when reading `x`.

### 2.2. Call-by-name: substitute the expression on demand

```text
twice(slow())
  -> x + x
  -> slow() + slow()
  -> 21 + slow()                   [computation 1]
  -> 21 + 21                       [computation 2]
  -> 42
```

We can picture parameter `x` as an expression waiting to be computed. Each time `x`'s position needs a value, the corresponding expression is computed. In formal semantics, call-by-name is not just textual string substitution; substitution must avoid **variable capture**. The mental model above is only for understanding evaluation flow.

### 2.3. Call-by-need: compute lazily once, then share

```text
twice(slow())
  -> create a shared thunk for x, without running slow()
  -> first need for x: compute slow() = 21 [1 time]
  -> store result 21 in the thunk
  -> second need for x: read 21 from cache
  -> 21 + 21
  -> 42
```

**Thunks** are computations packaged so they can execute later. Call-by-need uses a thunk **shared** across references and updates the thunk's state after computing.

In pure examples, all three approaches yield `42`, but the processing count can differ. For very expensive expressions, call-by-name can cause repeated computation; call-by-need avoids this by memoizing the result.

## 3. Two cases where the difference becomes clear

### 3.1. A parameter is never used

Consider the function:

```text
ignore(x) = "ready"
ignore(expensive())
```

With **call-by-value**, `expensive()` is computed even before `ignore` runs, even though the body does not need `x`. With **call-by-name** and **call-by-need**, `expensive()` does not need to be computed because `x` is not requested.

The consequence is even clearer if the argument expression **does not terminate** or **throws an error**. In a pure model, `ignore(nonTerminating())` may fail to terminate under CBV yet return `"ready"` under CBN/CBNeed because it never touches the parameter.

There is no need to create an infinite loop to observe this meaning. A safer JavaScript example uses a throwing function:

```ts
function fail(): number {
  throw new Error('The argument expression was evaluated');
}

function ignoreEager(_x: number): string {
  return 'ready';
}

function ignoreThunk(_getX: () => number): string {
  return 'ready';
}

// ignoreEager(fail()); // Throws error before entering ignoreEager's body.
ignoreThunk(fail);     // 'ready': the callback was never invoked.
```

In the second example, passing the **function reference** `fail` does not run `fail`'s body. This simulates deferral with a thunk; it does not mean JavaScript automatically uses call-by-name.

### 3.2. A parameter is used multiple times

Consider `twice(x)` above. CBV evaluates the argument upfront and reuses the value; CBN evaluates each time it is needed; CBNeed evaluates when first needed and reuses it. This is the key difference between **call-by-name** and **call-by-need**.

| Case | CBV | CBN | CBNeed |
| --- | --- | --- | --- |
| Unused argument | Still computed | Skipped | Skipped |
| Argument used exactly once | Computed upfront | Computed when needed | Computed when needed |
| Argument used twice | Usually computed once | May be computed twice | Computed once |
| Time-consuming argument | May do redundant work | May compute repeatedly | Saves recomputation, has cache cost |
| Argument with side effects | Effects happen before body | May happen on each read | May happen only on first read |

The rows about side effects only describe what happens **if** expressions with side effects are allowed in the model. When building systems, you should not arbitrarily change the evaluation strategy for I/O without reviewing business meaning and event ordering.

## 4. Simulating the three strategies in TypeScript

JavaScript uses CBV for ordinary function calls, but we can intentionally pass a **thunk**: a zero-argument function responsible for providing a value when called.

First, two consumer functions:

```ts
// Receives an already-computed value.
function twiceValue(value: number): number {
  return value + value;
}

// Receives an unrun computation: each thunk call requests a value.
function twiceThunk(read: () => number): number {
  return read() + read();
}
```

`twiceValue` models the CBV view. If we pass `compute()`, JavaScript evaluates `compute()` before entering `twiceValue`. Whereas with `twiceThunk(compute)`, the body of `twiceThunk` decides when and how many times to call `compute` — close to CBN.

### 4.1. A thunk memoization helper

To simulate **call-by-need**, we need to keep the first result. The following version intentionally handles **synchronous thunks**, storing both successful results and synchronous errors while detecting re-entrant calls to the same thunk while it is computing:

```ts
function memoThunk<T>(compute: () => T): () => T {
  type State =
    | { tag: 'empty' }
    | { tag: 'running' }
    | { tag: 'value'; value: T }
    | { tag: 'error'; error: unknown };

  let state: State = { tag: 'empty' };

  return (): T => {
    switch (state.tag) {
      case 'value':
        return state.value;
      case 'error':
        throw state.error;
      case 'running':
        throw new Error('Thunk re-requested while already computing');
      case 'empty':
        break;
    }

    state = { tag: 'running' };

    try {
      const result = compute();
      state = { tag: 'value', value: result };
      return result;
    } catch (error) {
      state = { tag: 'error', error };
      throw error;
    }
  };
}
```

Meaning of the states:

- `empty`: the computation has not run; the first read will run `compute()`.
- `running`: a call is currently executing; calling the same thunk again now is treated as a cyclic dependency error.
- `value`: the result is ready; subsequent reads return the stored result.
- `error`: the first run threw a synchronous error; subsequent reads rethrow **the same error value**, without recomputing.

This is a technique for simulating **on-demand computation**, not a full runtime for a lazy language. For instance, with a `Promise`, the function above only memoizes the returned `Promise` object: an asynchronous failure manifests through the Promise's rejected state rather than entering the synchronous `catch` branch. Caching, retrying, and canceling asynchronous tasks require separate policies.

### 4.2. Counting actual evaluations

```ts
let executions = 0;

const compute = (): number => {
  executions += 1; // Used only as an illustrative counter.
  return 21;
};

executions = 0;
const a = twiceValue(compute());
console.log(a, executions); // 42, 1  (CBV)

executions = 0;
const b = twiceThunk(compute);
console.log(b, executions); // 42, 2  (simulated CBN)

executions = 0;
const shared = memoThunk(compute);
const c = twiceThunk(shared);
console.log(c, executions); // 42, 1  (simulated CBNeed)

const d = twiceThunk(shared);
console.log(d, executions); // 42, 1  (still the same cache)
```

The `shared` reference holds the result after the first forced evaluation. If you create **a new thunk** via `memoThunk(compute)`, that thunk has its own cache and can compute again from scratch. This is why call-by-need requires the concept of **sharing a cell for a computation**, not simply “wrapping every function call with memoize.”

The `executions` counter intentionally creates a side effect to observe execution count; `compute` itself in the example is therefore no longer a pure function. The next section explains why that matters.

## 5. Side effects: evaluation timing can change the result

In **pure** computations, evaluating the same expression multiple times does not change values or external state. CBN and CBNeed generally yield the same final result, differing only in work done and memory used.

With expressions that have side effects, results can differ:

```ts
let counter = 0;

const next = (): number => {
  counter += 1;
  return counter;
};

counter = 0;
twiceValue(next());         // 1 + 1 = 2; counter = 1

counter = 0;
twiceThunk(next);           // 1 + 2 = 3; counter = 2

counter = 0;
twiceThunk(memoThunk(next)); // 1 + 1 = 2; counter = 1
```

Neither strategy is more “correct” here: they **specify different times to execute side effects**. Changing how evaluation happens can alter how many times logs are written, clocks are read, services are called, or random numbers are drawn. In real applications, clearly decide the desired behavior and separate I/O from pure transformations.

Example with mutable data:

```ts
let rate = 10;

const readRate = () => rate;
const savedRate = memoThunk(readRate);

savedRate(); // 10: first read, cache stores 10
rate = 20;

readRate();  // 20: reads current value directly
savedRate(); // 10: stored value
```

This is a desirable consequence when we want to **freeze a snapshot**; it can also be a “stale data” bug if the program needs to read the latest information. Whenever considering memoization or lazy evaluation, always ask **whether the value depends on mutable state** and **what scope the cache lives in**.

## 6. When does a computation terminate?

An evaluation strategy does not just decide fast vs. slow. It can determine **whether an expression produces a result at all**, when an argument is never needed.

Consider the symbolic expression:

```text
forever() = forever()      // Never produces a value
first(x, y) = x

first(5, forever())
```

- **CBV:** must evaluate `forever()` before running `first`, so the call never reaches a result.
- **CBN:** `first`'s body only needs `x` and does not request `y`, so it can return `5`.
- **CBNeed:** similar to CBN, `y`'s thunk is not forced; returns `5`.

This relates to the concept of **strictness** of a function with respect to a parameter. Saying a function is **strict in a parameter** (in pure semantics) means that if that argument fails to produce a result, computing the function's result cannot complete either. `first` is **non-strict** in its second parameter because its result does not depend on that parameter.

Differences in termination are critical for recursive programs, infinite data structures, and unevaluated branches. Still, CBN/CBNeed **do not make an infinite computation automatically terminate**; they can only avoid forcing parts that are not needed.

### Can we define an infinite sequence and “take the first few elements”?

With lazy structures, a program can describe an infinite sequence without constructing the entire sequence. Then taking the first few elements only requests the needed nodes. For instance, in Haskell, the concept is illustrated by:

```haskell
take 5 [1..]  -- [1,2,3,4,5]
```

Haskell normally uses lazy evaluation with sharing (*call-by-need*) for suitable expressions. The program does not have to generate all natural numbers before returning the first five elements.

In JavaScript, generators create a similar **on-demand generation** effect in usage, yet generators **do not automatically turn every expression into call-by-need**:

```ts
function* naturals(start = 1): Generator<number, void, unknown> {
  let current = start;
  while (true) {
    yield current;
    current += 1;
  }
}

const iterator = naturals();
iterator.next().value; // 1
iterator.next().value; // 2
iterator.next().value; // 3
```

A generator maintains traversal position state and only continues executing when `next()` is requested. It does not promise to automatically cache the result of every evaluation of an arbitrary expression like the call-by-need model.

## 7. Distinguishing call-by-need from other lazy mechanisms in JavaScript

“Lazy” is used for many techniques sharing **the goal of avoiding early work**, though not all implement the three parameter-passing strategies.

| Mechanism | What is deferred? | Does it automatically memoize the result? |
| --- | --- | --- |
| Ordinary JavaScript function arguments | Nothing: arguments are evaluated before the call | Computed value is bound to the parameter |
| Thunk `() => expensive()` | Running `expensive()` until the callback is invoked | No: calling the callback again can recompute |
| `memoThunk(() => expensive())` | Running until the first forced evaluation | Yes, within the scope of one created thunk |
| `&&`, `||`, `??`, ternary operator `?:` | Unneeded branch/operand | No general expression cache created |
| Generator `function*` | Resuming the generator body until `next()` | Maintains iterator state, not synonymous with expression memoization |
| `Array.map`, `Array.filter`, `Array.reduce` | Nothing: processes array elements immediately when called | Does not create general lazy evaluation |
| Standard `Promise` | `new Promise(...)` executor runs immediately on Promise creation | Completion state of **the same Promise** is retained and shared |

### 7.1. Short-circuiting is not the strategy of every function

```ts
const cached = true;

const needsRefresh = !cached && expensiveCheck();
// expensiveCheck is not called because the left side of && is false.

const label = cached ? 'Available' : expensiveLabel();
// expensiveLabel is not called.
```

Those are operators with **conditional evaluation** semantics. But in a call `ordinaryFunction(first(), second())`, JavaScript evaluates the argument expressions before starting the body of `ordinaryFunction`, unless we **actively** pass a thunk instead of a result.

### 7.2. Promises are often more eager than expected

```ts
const job = new Promise<number>((resolve) => {
  console.log('executor runs immediately');
  resolve(42);
});

// No need to await job for the executor to start running.
```

To defer Promise creation as well, you can write a function:

```ts
const startJob = (): Promise<number> =>
  new Promise((resolve) => {
    console.log('executor runs when startJob() is called');
    resolve(42);
  });

// startJob() has not been called yet, so executor has not run.
```

A `Promise` holds one fulfillment result or error for multiple consumers of **the same Promise object**. However, an already-created Promise is **not lazy by default**, and calling `startJob()` twice creates two Promises, starting two separate tasks.

## 8. Call-by-value is an evaluation strategy, not “copying every object”

A common confusion is inferring that “call-by-value” must deep-copy all input objects. In JavaScript, arguments evaluate to a **value**, and for objects that value is an **object reference**. A function receives a copy of the reference value and therefore can mutate the referenced object:

```ts
const user = { points: 5 };

function addPoint(data: { points: number }): void {
  data.points += 1;
}

addPoint(user);
console.log(user.points); // 6
```

That is still a function call evaluating arguments before running the function body. Call-by-value **does not automatically guarantee data immutability**, is not synonymous with pure functions, and is not “object copying.” If inputs need protection, use immutability contracts, appropriate `Readonly` types, intentional copying, or immutable data structures.

Similarly, call-by-need **does not automatically guarantee function purity**: a cache can still hold a reference to an object that another part of the system continues to mutate. Storing a reference is completely different from storing an immutable snapshot.

## 9. Trade-offs in time, memory, and debuggability

No single strategy is optimal for every program.

### Call-by-value

**Pros:** simple call rules; parameters inside the function body already have values; usually easier to track when errors or side effects occur. If a parameter is used multiple times, an ordinary argument expression is evaluated only once beforehand.

**Trade-offs:** can perform unnecessary computations when parameters go unused, such as in conditional branches or functions non-strict in an argument. For structures that cannot be built completely upfront, pure CBV may be unsuitable without adding explicit deferral.

### Call-by-name

**Pros:** avoids evaluating unnecessary arguments and can improve termination behavior for unused arguments.

**Trade-offs:** expressions referenced multiple times can be recomputed repeatedly, potentially escalating cost when dependent steps are nested. If side effects are allowed, each read may observe a different state.

### Call-by-need

**Pros:** retains the benefit of avoiding unneeded work like call-by-name while **sharing results** on reuse; suits many lazy data structures and pure transformations.

**Trade-offs:** requires memory to hold thunks and results; large values can be kept alive long-term via cache references (*space retention*). Execution timing cannot be determined solely from where an expression is written, making error tracking, logs, memory, and latency harder to trace. Cyclic dependencies can lead to non-terminating computations or require detecting “computing thunks” (*black hole detection*).

Other considerations:

- **Scoped memoization:** caching a result for a single computation differs from a long-lived global cache. Global caches require lifetimes, keys, capacities, and invalidation conditions.
- **Exceptions:** whether to memoize errors or retry every time is a design choice. `memoThunk` here memoizes synchronous errors; another lazy API might pick a different policy.
- **Asynchrony and concurrency:** may need to share the same in-flight Promise (*in-flight deduplication*), handle cancellation, and retry. The synchronous thunk in this lesson is not a complete solution for those cases.
- **Actual performance:** deferral avoids redundant work but also adds branch checks, closure objects, and cache storage. Measure on representative workloads instead of assuming one strategy is “always faster.”

## 10. Application design example: deferring an expensive dependency

Suppose we want to quote a shopping cart. When the pre-tax subtotal is `0`, business rules do not need to read the tax rate from a configuration service. A design that directly passes the **result** of reading tax forces the service call even when unnecessary:

```ts
type Line = Readonly<{ unitCents: number; quantity: number }>;

const subtotal = (lines: readonly Line[]): number =>
  lines.reduce(
    (sum, line) => sum + line.unitCents * line.quantity,
    0,
  );

function totalWithTaxEager(
  lines: readonly Line[],
  taxRate: number,
): number {
  const base = subtotal(lines);
  return base === 0 ? 0 : Math.round(base * (1 + taxRate));
}

// totalWithTaxEager([], readTaxRate());
// readTaxRate() still has to run before entering the function.
```

We can **pass the tax read** as a thunk:

```ts
function totalWithTaxOnDemand(
  lines: readonly Line[],
  getTaxRate: () => number,
): number {
  const base = subtotal(lines);
  if (base === 0) return 0;

  const rate = getTaxRate(); // Only read when actually needed.
  return Math.round(base * (1 + rate));
}

// totalWithTaxOnDemand([], readTaxRate);
// readTaxRate is not called because the cart is empty.
```

There are **two distinct layers** here:

1. `subtotal` is a pure computation if its inputs are validated valid numbers and are not mutated during computation.
2. `getTaxRate` is a dependency that may access configuration, clocks, or external services. We pass it explicitly to control I/O timing.

Using a thunk allows skipping unnecessary I/O, yet **does not make an I/O operation pure**. The system must handle configuration-read failures and determine at which point in the transaction lifecycle the tax rate should be fixed.

If a **pure and expensive** computation is needed multiple times in a processing chain, we can combine deferral with memoization:

```ts
const getExpensiveScore = memoThunk(() => {
  // A CPU-expensive algorithm with no dependence on external state.
  return [3, 1, 4, 1, 5].reduce((sum, n) => sum + n * n, 0);
});

function scoreReport(getScore: () => number): string {
  const high = getScore() >= 50;
  return (high ? 'high: ' : 'low: ') + String(getScore());
}

scoreReport(getExpensiveScore); // 'high: 52'; algorithm runs only once.
```

In this example, `3² + 1² + 4² + 1² + 5² = 52`. If each independent report needs its own cache, create the thunk inside each report build instead of placing a single thunk in long-lived shared state.

## 11. Connection to other concepts in functional programming

| Concept | Relationship to evaluation strategy |
| --- | --- |
| **Pure function** | Lets us reason that re-evaluating the same expression does not alter the result or outside world; favorable for result sharing |
| **Immutable data** | Mitigates cases where a cache retains references to data mutated after computation |
| **Higher-order function** | Accepts/manipulates thunks or callbacks to control execution timing |
| **Function composition** | Chains transformations; evaluation strategy affects when each step executes |
| **Recursion** | Deferral can avoid forcing an unneeded branch; does not cure every infinite recursion |
| **Lazy evaluation** | Call-by-need is a representative model: deferring and memoizing; yet “lazy” also appears in iterators, generators, and other APIs |
| **Functor/Monad** | Describes how to map/chain computations in a context; they do not independently dictate whether a language uses CBV, CBN, or CBNeed |

For example, `Array.map` can use a pure function callback yet remain **eager** on a JavaScript array. Conversely, a generator can be **lazy** while its body still mutates external variables. Thus, **purity**, **evaluation strategy**, and **API presentation** are separate dimensions to examine.

## 12. Misconceptions to avoid

**“Having a lambda means having lazy evaluation.”** False. `const f = () => expensive()` creates a thunk, but `f()` still runs `expensive()` on every call; memoizing the result requires a separate mechanism.

**“Call-by-name and call-by-need are the same.”** Both defer; call-by-need additionally shares the result of the first evaluation. They can have different costs and behaviors when computations have side effects.

**“Call-by-value always computes everything in the program.”** CBV describes how **function call arguments** are evaluated; control constructs like `if`, `&&`, `||` can have their own rules to evaluate only the chosen branch.

**“Once memoized, data is always fresh.”** Caching shares a prior result; if the computation reads mutable state, storing the result may not suit requirements needing fresh reads.

**“Using Promise means deferring until await.”** `new Promise`'s executor runs immediately upon creation, and an `async` function also starts running when called; `await` is not the command triggering an unstarted task.

**“Lazy always saves memory.”** It can avoid creating unnecessary data, but thunks/result structures held too long can increase memory consumption.

## 13. Self-practice

### Exercise 1 — trace execution counts

Given `f(x) = x * 3 + x` and a pure expression `g()` returning `5`. If `f(g())` is called, state how many times `g()` is evaluated under CBV, CBN, and CBNeed.

*Answer:* **1, 2, 1** respectively; the final result is `20` in all three cases.

### Exercise 2 — unneeded argument

Given `choose(x, y) = x` where `y` is a non-terminating expression. Which strategies can return the value of `x` without waiting for `y`?

*Answer:* **CBN and CBNeed** can return when no other operation forces evaluation of `y`. Under ordinary CBV, `y` must be evaluated before entering the function.

### Exercise 3 — how many times is the callback called?

```ts
let calls = 0;
const read = () => {
  calls++;
  return 8;
};

const result = twiceThunk(read);
```

*Answer:* `result = 16` and `calls = 2`. To keep the result `16` while having `calls = 1`, pass `memoThunk(read)` into `twiceThunk`.

### Exercise 4 — caching and mutable data

```ts
let count = 3;
const readCount = memoThunk(() => count * 10);

count = 4;
const first = readCount();
count = 5;
const second = readCount();
```

*Answer:* `first = 40` and `second = 40` because **the first forced evaluation** occurred after `count` changed to `4`; the second call uses the cache even though `count` is already `5`.

### Exercise 5 — API design

Suppose a report-building function only needs to fetch statistical data from the network if the user requests detailed statistics. Propose how to pass the dependency to avoid making a network call when unnecessary.

*Hint:* accept a function `loadDetails: () => Promise<Details>` instead of a pre-created Promise; only call `loadDetails()` in the branch that needs the data. If multiple parts of the report request the data together, consider sharing the same Promise **within the scope of one report build**, with explicit error handling and retry policies.

When designing or reading a function, ask three questions: **when is the argument expression evaluated, how many times might it be evaluated, and is the result shared?** These three answers distinguish call-by-value, call-by-name, and call-by-need, while pinpointing where computation costs and side effects may emerge.
