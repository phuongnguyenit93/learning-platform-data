# Side Effects in Accumulation Functions and the Risk of Shared State

In **Functional Programming**, *fold* is a way to transform a collection of elements into a result value by updating an accumulated state across each element. For example, from a list of orders, we can compute total revenue, build a statistics table, group data, or derive the final state of a system.

However, the phrasing "updating state" easily leads to a misconception: **must the accumulated state be an object mutated in place?** When an accumulation function mutates external variables, writes logs, calls APIs, or reuses the same object as the accumulator, the result of a fold can come to depend on execution history. Even a function with a valid return type can alter data elsewhere in the program.

This lesson belongs to the **Folds and Aggregation** chapter and focuses on the boundary between pure data transformations, local state mutations, and observable side effects. Through this, we see why **pure functions, data immutability, function signatures, composition, and side-effect control** are vital tools when applying functional style to software design.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the accumulator and step function (*step/reducer*) in a fold; distinguish **returning** a state value from **directly mutating** a state object.
2. Identify side effects when a fold reads/writes external state, mutates input data, performs I/O, or relies on time or randomness.
3. Analyze **shared reference (aliasing)** bugs, reused initial state, processing order, and re-running the same fold.
4. Design pure folds using immutable data, or encapsulate local state mutations when performance requires it.
5. Determine when to separate pure decision steps from side-effect execution steps, especially with async work, retries, or parallel processing.

## 2. What Does Fold Actually Do?

Given an input sequence \([x_1,x_2,\dots,x_n]\), an initial value \(z\), and a step function \(s\), a *left fold* computes:

\[
\begin{aligned}
a_0 &= z,\\
a_1 &= s(a_0,x_1),\\
a_2 &= s(a_1,x_2),\\
&\dots\\
a_n &= s(a_{n-1},x_n).
\end{aligned}
\]

The result is \(a_n\). At each step, the "new state" is **the value returned by the step function**. This formula does not require the program to mutate the object \(a_{i-1}\) in place.

In Haskell, the conceptual form is:

~~~haskell
foldl :: (b -> a -> b) -> b -> [a] -> b
~~~

In TypeScript, an array version can be written as:

~~~ts
function foldLeft<Item, Acc>(
  items: readonly Item[],
  initial: Acc,
  step: (acc: Acc, item: Item) => Acc
): Acc {
  return items.reduce(step, initial);
}

const total = foldLeft([4, 7, 9], 0, (sum, n) => sum + n);
// total = 20
~~~

The state progression in this example is \(0\rightarrow4\rightarrow11\rightarrow20\). The step function adds two numbers without modifying input data or external state. Fold can be viewed as an **encapsulated recursion pattern**: instead of writing manual recursive calls across every element, we supply an initial value and a state transition rule to the library.

**Three questions when reading a fold:**

- **Where does the initial value come from?** Is it created fresh on each call, or is it a shared object?
- **What does the step function receive and return?** Does it create a new result, or mutate an object and return that same object?
- **What changes besides the return value?** Are any arrays, maps, variables, caches, files, networks, or databases affected?

## 3. Side Effects and Purity in Accumulation Functions

A *pure function* can be reasoned about strictly from its inputs and outputs: the same inputs produce the same output, and evaluating the function causes no observable side effects. This condition allows replacing a call with its value without changing program meaning (*referential transparency*).

Consider two accumulation styles:

~~~ts
// Value-pure step function: returns a new number.
const sumStep = (acc: number, x: number): number => acc + x;

// Step function with side effect: mutates an external variable.
let observedTotal = 0;
const recordingStep = (acc: number, x: number): number => {
  observedTotal += x;
  return acc + x;
};

const input = [2, 3, 5];
input.reduce(sumStep, 0);       // 10
input.reduce(recordingStep, 0); // 10, observedTotal = 10
input.reduce(recordingStep, 0); // 10, observedTotal = 20
~~~

**The fold still returning 10 does not mean the step function is pure.** Calling it one more time increments the external variable further. If a system retries a job, re-runs to verify, or caches/replays results, that effect may occur multiple times.

Common side effects found in reducers:

| Behavior inside step function | Risk to consider |
|---|---|
| Incrementing counters, mutating global objects/maps | Subsequent runs depend on earlier runs |
| Calling `push` on the input array or an array held elsewhere | Caller's data is silently altered |
| Logging, emitting events, sending notifications | Re-running the fold can produce duplicate effects |
| Reading current time, random numbers, mutable config | Same input data can yield different results |
| Querying or updating a database | Fold depends on environment, network errors, retries, and order |
| Calling uncontrolled async functions | Work may still be incomplete when the fold finishes |

Not every side effect is "wrong." Writing data and communicating with external systems are necessary. The issue is that **such effects must be identified, placed at appropriate boundaries, and given clear contracts**, rather than being accidentally hidden inside data accumulation.

## 4. Classic Bug: Sharing an Accumulator Across Multiple Calls

Suppose we need to summarize amounts and item codes:

~~~ts
type LineItem = {
  readonly code: string;
  readonly price: number;
};

type MutableSummary = {
  total: number;
  codes: string[];
};

// WRONG: initial object lives outside the function and is shared.
const sharedSeed: MutableSummary = { total: 0, codes: [] };

function summarizeBad(items: readonly LineItem[]): MutableSummary {
  return items.reduce((acc, item) => {
    acc.total += item.price;
    acc.codes.push(item.code);
    return acc;
  }, sharedSeed);
}

const first = summarizeBad([{ code: "A", price: 10 }]);
// first.total === 10

const second = summarizeBad([{ code: "B", price: 20 }]);
// second.total === 30, even though the second call only had 20
// first.total === 30, even though first was created in the earlier call
// first === second
// second === sharedSeed
~~~

### Why Does This Bug Occur?

In JavaScript, objects and arrays are passed by **reference value**. The variables `first`, `second`, and `sharedSeed` all point to **a single object**. The reducer does not create a new result state; it mutates the very object used as the initial value.

~~~text
  Call 1: summarizeBad([A]) ─┐
                             ├────► sharedSeed ───► { total: 30, codes: ["A", "B"] }
  Call 2: summarizeBad([B]) ─┘            ▲
                                          │
                                   first, second
~~~

The harm is not limited to wrong cumulative sums: a variable thought to be an "old result snapshot" gets altered later as well. With UI state management, caches, or concurrent requests, this bug is very hard to trace.

### Initializing Fresh for Each Call

The smallest change is moving the initial value inside the function:

~~~ts
function summarizeWithFreshSeed(
  items: readonly LineItem[]
): MutableSummary {
  const seed: MutableSummary = { total: 0, codes: [] };

  return items.reduce((acc, item) => {
    acc.total += item.price;
    acc.codes.push(item.code);
    return acc;
  }, seed);
}
~~~

Each call now gets its own `seed`. However, the reducer **still mutates** the accumulator directly. This approach can be suitable if the new state is created locally, not shared, and never escapes for others to observe during the fold. It is not yet an *immutable reducer* pattern safe for arbitrary contexts.

## 5. Two Distinct Issues: Mutation and Aliasing

**Mutation** is modifying an object's contents in place. **Aliasing** is two or more places accessing that same object. Mutation becomes especially dangerous when the object is shared.

~~~ts
const input = ["A", "B"];
const accumulator = input; // Two names for the same array.

const result = ["C"].reduce((acc, code) => {
  acc.push(code);
  return acc;
}, accumulator);

// input  = ["A", "B", "C"]  (input data was modified)
// result === input         (same reference)
~~~

Even if a reducer uses no global variables, it can still alter data owned by the caller if **the accumulator is the input data itself** or contains shared nested objects.

### Shallow Copying Can Still Share Nested State

~~~ts
const previous = {
  total: 0,
  metadata: { tags: ["new"] }
};

const next = { ...previous };
next.metadata.tags.push("processed");

// previous.metadata.tags also has "processed".
// previous.metadata === next.metadata
~~~

Object spread (`...previous`) only copies top-level properties; it does not deep-copy `metadata`. Similarly, `Object.freeze(previous)` only freezes `previous` itself; child objects are not automatically frozen.

In TypeScript, `readonly` and `Readonly<T>` primarily prevent modifications through the type system at compile time. They **do not automatically make data immutable at runtime**. If data comes from external libraries, JSON, untyped JS, or another mutable reference, object ownership must still be tracked.

## 6. Designing Pure Reducers with Immutable Accumulators

An immutable reducer returns a **new state value** rather than mutating the passed-in state:

~~~ts
type Summary = {
  readonly total: number;
  readonly codes: readonly string[];
};

function summarizePure(items: readonly LineItem[]): Summary {
  return items.reduce<Summary>(
    (acc, item) => ({
      total: acc.total + item.price,
      codes: [...acc.codes, item.code]
    }),
    { total: 0, codes: [] }
  );
}

const firstSummary = summarizePure([{ code: "A", price: 10 }]);
const secondSummary = summarizePure([{ code: "B", price: 20 }]);
// firstSummary.total === 10
// secondSummary.total === 20
// firstSummary !== secondSummary
~~~

In this code:

- `acc.total + item.price` produces a new number; `[...acc.codes, item.code]` creates a new array.
- The reducer does not mutate `acc` or the input `LineItem`s.
- The initial value is created fresh for **each call**.
- Each call yields a result with independent contents; the caller cannot accidentally alter another call's statistics through a shared `codes` array.

Note that `readonly` annotations are TypeScript-level guarantees. If results must be protected from untyped JavaScript code, appropriate runtime safeguards are needed at data-ownership boundaries.

### Diagram of How Fold Produces States

~~~mermaid
flowchart LR
  I["Initial state a0"] --> S1["step(a0, x1)"]
  X1["x1"] --> S1
  S1 --> A1["New state a1"]
  A1 --> S2["step(a1, x2)"]
  X2["x2"] --> S2
  S2 --> A2["New state a2"]
~~~

In the pure model, each state is a distinct logical value; no hidden external references are mutated. This enables step-by-step reasoning, saving snapshots, testing the step function in isolation, and composing other operations.

## 7. Performance Trade-Off: Immutability Does Not Mean Copying Everything

The `summarizePure` example clarifies the concept, yet `[...acc.codes, item.code]` copies the entire accumulated code list at every step. For \(n\) items, the number of copied elements is approximately:

\[
0+1+\dots+(n-1)=\frac{n(n-1)}{2},
\]

meaning the code list portion can take **\(O(n^2)\)** time instead of \(O(n)\). This is a real design trade-off in functional programming.

Three options to weigh:

| Approach | When appropriate | Points to watch |
|---|---|---|
| Return immutable state at every step | Small state; need snapshots, audit trails, or reusable reducers | Copying large arrays/maps incurs heavy cost |
| *Persistent data structures* | Many state versions exist, safe structural sharing needed | Often requires libraries or dedicated structures; has its own overhead |
| Local mutation without leaking references | Large data accumulation, only final result needed | Must ensure the object is never shared while computing |

Example of a function encapsulating local mutation:

~~~ts
function summarizeEfficient(
  items: readonly LineItem[]
): Summary {
  let total = 0;
  const codes: string[] = [];

  for (const item of items) {
    total += item.price;
    codes.push(item.code);
  }

  return { total, codes };
}
~~~

Here, `codes` is created fresh in each call and cannot be accessed by anything else before the function returns. The function modifies neither inputs nor external variables. **In terms of input/output data contents**, this computation has no external side effects; mutable state is purely a local implementation detail.

In JavaScript, every call still allocates a new object, so reference equality (`===`) can observe differences. When discussing purity at the design level, clarify whether you mean **by-value equivalence** and reference ownership. If the returned value is subsequently mutated elsewhere while also used as a snapshot, immutability across the whole pipeline is still broken.

**Pragmatic principle:** Mutation may be used to optimize inside a privately owned scope, but that mutable state must never become shared property across computations.

## 8. Hidden Side Effects in Callbacks Even with Fresh Accumulators

Using a fresh accumulator is **not enough** to make a fold pure if the callback affects the environment.

~~~ts
let processedItems = 0;

function calculateTotal(items: readonly LineItem[]): number {
  return items.reduce((sum, item) => {
    processedItems += 1; // Side effect outside the fold.
    return sum + item.price;
  }, 0);
}

calculateTotal([{ code: "A", price: 10 }]);
calculateTotal([{ code: "A", price: 10 }]);
// Return values match, yet processedItems increases every time.
~~~

Such a callback is dangerous when:

1. **Recomputing:** the application re-runs calculations due to data updates, state recovery, or re-rendering.
2. **Retrying after failure:** a job is retried; the side effect may already have executed before the job was marked complete.
3. **Splitting/merging data:** work is split into batches, or an optimizer alters how many times the reducer is invoked.
4. **Running concurrently:** multiple tasks update the shared variable or object simultaneously.

If you just want to know how many elements were processed, include it in the **fold result**:

~~~ts
const stats = [10, 20, 30].reduce(
  (acc, price) => ({
    count: acc.count + 1,
    total: acc.total + price
  }),
  { count: 0, total: 0 }
);
// stats = { count: 3, total: 60 }
~~~

For real telemetry metrics, recording telemetry is an intentional side effect. Place it in the appropriate orchestration layer and clarify whether the counter tracks **invocations, attempts, or successfully processed items**, instead of letting one reducer both compute sums and silently perform other tasks.

## 9. Processing Order, Associativity, and Parallel Processing

Left fold is ordered: from the first element to the last. When reordering elements, changing grouping, or splitting data into chunks for parallel computation, **results are not automatically preserved**.

Example of non-associative subtraction:

~~~ts
const subtract = (acc: number, x: number) => acc - x;

const sequential = [10, 4].reduce(subtract, 0);
// sequential = -14

const partA = [10].reduce(subtract, 0); // -10
const partB = [4].reduce(subtract, 0);  // -4
const combined = subtract(partA, partB); // -6, differs from -14
~~~

To allow a fold to split into batches and recombine, examine the combining operation \(\oplus\) and identity element \(e\):

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c),\qquad
e\oplus a=a=a\oplus e.
\]

Those are the two properties **associativity** and **identity element** of a *monoid*. Integer summation (within a non-overflow model) with addition and identity `0` is a familiar example.

~~~ts
const batches = [[1, 2], [3, 4], [5]];
const partials = batches.map(batch =>
  batch.reduce((sum, n) => sum + n, 0)
);
const grandTotal = partials.reduce((sum, n) => sum + n, 0);
// grandTotal = 15
~~~

**Having an associative combiner still does not permit blindly running a side-effecting reducer multiple times.** Associativity governs **result values**, whereas file writes, variable updates, and event emissions can depend on invocation count and execution order.

Also note: JavaScript `number` values are IEEE 754 floating-point numbers. Floating-point addition is not strictly associative due to rounding, so regrouping can introduce small discrepancies; currency and high-precision figures need dedicated representation rules.

### Shared State with Asynchrony

JavaScript has an event loop, yet **logical race conditions** can still happen when async tasks read and write shared state:

~~~ts
let sharedBalance = 0;

async function addToBalance(amount: number): Promise<void> {
  const oldBalance = sharedBalance;
  await Promise.resolve(); // Yields control to other tasks.
  sharedBalance = oldBalance + amount;
}

async function demo(): Promise<void> {
  await Promise.all([
    addToBalance(10),
    addToBalance(20)
  ]);
  // sharedBalance can end up as 20 instead of 30 in this scenario.
}
~~~

Both tasks can read the same old value before writing; the later write overwrites the earlier one (*lost update*). This hazard often surfaces when shifting from sequential folding to multiple tasks operating concurrently on a single accumulation object.

Preventive measures include **accumulating separate state per task and then merging results**, or using proper synchronization/transactions when sharing resources is unavoidable. Be especially careful with monetary totals, business counters, and persistent data updates.

## 10. Separating Pure Decisions from Performing I/O

Suppose that when aggregating order events, the program must also trigger notification requests. Instead of calling the notification service directly inside the reducer, we can **compute a list of commands as data**:

~~~ts
type Order = {
  readonly id: string;
  readonly amount: number;
};

type NotificationCommand = {
  readonly kind: "notify";
  readonly orderId: string;
};

type Decision = {
  readonly total: number;
  readonly commands: readonly NotificationCommand[];
};

function decide(orders: readonly Order[]): Decision {
  return orders.reduce<Decision>(
    (acc, order) => ({
      total: acc.total + order.amount,
      commands: [
        ...acc.commands,
        { kind: "notify", orderId: order.id }
      ]
    }),
    { total: 0, commands: [] }
  );
}
~~~

This is the **decision** step: the same set of orders yields the same total and the same command list by content. No emails or network requests are sent when calling `decide`.

A separate orchestration layer executes them:

~~~ts
declare function sendNotification(
  orderId: string
): Promise<void>;

async function execute(
  commands: readonly NotificationCommand[]
): Promise<void> {
  for (const command of commands) {
    if (command.kind === "notify") {
      await sendNotification(command.orderId);
    }
  }
}

async function processOrders(
  orders: readonly Order[]
): Promise<number> {
  const decision = decide(orders);
  await execute(decision.commands);
  return decision.total;
}
~~~

This design lets you test `decide` without network access, explicitly control where I/O occurs, and handle execution-layer errors intentionally.

**Important limitation:** Separating commands from the fold **does not automatically guarantee exactly-once delivery**. If `execute` sends some notifications and then fails, a retry can resend them. For actions with real-world consequences, appropriate mechanisms such as **idempotency keys, progress tracking, outbox patterns, transactions, or receiver-side deduplication** are required. These depend on system architecture and business requirements; they cannot be deduced from the reducer's types alone.

For large datasets, immutable array spreading at every step in the `decide` example incurs the copying cost noted in Section 7. You can replace it with persistent data structures, build the list using local mutation before publishing, or design command emission in batches.

### Connection to State, Writer, and Monad

In functional programming, stateful computations are sometimes described via the conceptual type `State<S, A> = S -> (A, S)`: state enters and exits **explicitly** rather than hiding in a shared variable. Similarly, `Writer<W, A>` returns a value paired with a log `W` having a suitable combining operation, **accumulating logs as data**. `IO` or `Task` are commonly used to represent computations interacting with the environment.

Suitable structures can support `map` (the **Functor** idea) and `flatMap`/`bind` (the **Monad** idea): chaining computation steps while preserving state, logs, or effects within the result structure. This extends the separation of "computing what to do" from "doing it." Using these abstractions still **does not automatically solve** duplicate sends, failed transactions, or external resource synchronization.

## 11. Other Limitations When Reasoning About Folds

### Initial Values and Empty Arrays

~~~ts
const a = [2, 3].reduce((sum, n) => sum + n, 0); // 5
const b = [].reduce((sum, n) => sum + n, 0);    // 0

// [].reduce((sum, n) => sum + n);
// Without initialValue, an empty array causes a TypeError.
~~~

The initial value defines behavior on empty data and often corresponds to the identity element if the combiner forms a monoid. Yet "having an `initialValue`" does not mean "safe" if it is a shared object that gets mutated.

### Do Not Mutate the Collection Being Traversed

~~~ts
const values = [1, 2, 3];
values.reduce((sum, value) => {
  values.push(value * 10); // Mutating the input data while iterating.
  return sum + value;
}, 0);
~~~

In JavaScript, `Array.prototype.reduce` locks in the array length before starting traversal; elements pushed later are not automatically visited in the same `reduce` call. Meanwhile, modifying or deleting unvisited elements can affect values read later. Logic consequently becomes coupled to array-iteration subtleties and hard to maintain.

### Synchronous Fold and Async Operations

`Array.prototype.reduce` is a **synchronous** traversal; it does not automatically await an `async` callback. To chain sequential async steps, the accumulator must be a `Promise`, awaiting the accumulator before running the next step:

~~~ts
declare function loadPrice(code: string): Promise<number>;

async function totalFromRemote(
  codes: readonly string[]
): Promise<number> {
  return codes.reduce<Promise<number>>(
    async (pendingTotal, code) => {
      const total = await pendingTotal;
      const price = await loadPrice(code);
      return total + price;
    },
    Promise.resolve(0)
  );
}
~~~

This pattern ensures promises are awaited sequentially as written, yet every `loadPrice` remains I/O that can fail or change over time. Hence `totalFromRemote` is impure even though the inner addition is pure. To parallelize requests, explicitly design ordering, concurrency limits, error handling, and result merging rules.

### Lazy Evaluation and When Computations Execute

In Haskell, `foldl` is non-strict in its accumulated state: if the step function does not force immediate evaluation of the accumulator, the program can build up a large chain of unevaluated expressions (*thunks*), spiking memory on long lists. `foldl'` (in `Data.List`) forces the accumulated state to *weak head normal form* after each step, usually suiting numeric accumulation better. It does not deeply evaluate every field of a nested structure.

This reminds us that **element traversal order** and **when expressions are actually evaluated** can be two separate issues in languages with *lazy evaluation*. That difference does not turn a pure fold into I/O: in Haskell, effects such as file reading or environment interaction are represented using appropriate effect types and execution mechanisms, never occurring spontaneously just from evaluating a pure expression.

### Having the Right Types Does Not Mean Zero Side Effects

A signature `(acc: A, item: B) => A` only describes **argument and return types**. In TypeScript, it does not prove the reducer has no mutations, I/O, exceptions, or non-termination. Some type systems can express effects in signatures (such as `IO` in Haskell), yet practical system constraints still apply.

## 12. Testing and Reviewing Reducers

To catch real-world bugs, verify both **return values** and **things that should remain unchanged**.

### Behavioral Verification

~~~ts
const items: readonly LineItem[] = [
  { code: "A", price: 10 },
  { code: "B", price: 20 }
];

const before = JSON.stringify(items);
const x = summarizePure(items);
const y = summarizePure(items);

console.assert(x.total === 30);
console.assert(y.total === 30);
console.assert(JSON.stringify(x) === JSON.stringify(y));
console.assert(JSON.stringify(items) === before);
console.assert(x !== y); // Two separate objects.
console.assert(x.codes !== y.codes); // Two separate code arrays.

const empty = summarizePure([]);
console.assert(empty.total === 0 && empty.codes.length === 0);
~~~

These assertions test several important behaviors, yet **do not absolutely prove purity**: a callback could silently write logs or hit a network without value checks detecting it. For nested structures, `JSON.stringify` cannot replace thorough immutability checks either (for instance with circular references, `Map`, or `undefined`).

### Questions During Code Review

| Question | Warning signs to watch for |
|---|---|
| Where is the accumulator created? | `const seed = ...` outside the function; reusing an object across calls |
| Does the callback mutate inputs or a shared accumulator? | `push`, `splice`, `sort`, `set`, property assignments, nested object updates |
| Are any external variables or I/O affected? | Counters, caches, loggers, network, files, time, and randomness |
| After fold returns, can previous states change? | Two results pointing to shared nested objects/arrays |
| Is re-running or retrying safe? | Duplicate commands/writes, extra counter increments, double updates |
| Can order be changed or batched? | Non-associative combiner; reducer with side effects |
| What does switching to immutability cost? | Copying large arrays/maps per step causing \(O(n^2)\) |
| What happens on empty data or I/O errors? | Missing `initialValue`, thrown exceptions, unawaited promises |

## 13. Applied Exercises

**Exercise 1 — Find the shared-state bug.** Given the code:

~~~ts
const seed = { count: 0 };
function countValues(xs: readonly number[]) {
  return xs.reduce((s, _x) => {
    s.count++;
    return s;
  }, seed);
}

const a = countValues([1, 2]);
const b = countValues([3]);
~~~

What are `a.count` and `b.count` after both calls? Why? Rewrite it as an immutable reducer.

**Exercise 2 — Identify side effects.** A callback computes revenue by adding amounts into the accumulator while also calling `sendAnalyticsEvent(item)`. If the whole batch is retried due to a network error on the last step, what can happen? Propose a better organization.

**Exercise 3 — Distinguish local vs. shared mutation.** Compare two functions: (a) creates a fresh array inside the function to collect codes and returns it; (b) uses a global cache array to collect codes and returns that cache. Which function can be designed not to alter external state across independent calls?

**Exercise 4 — Check batch merging.** Why can we not compute subtraction across a list by subtracting each batch separately and then subtracting the batch results? What algebraic conditions are required to merge batches?

**Exercise 5 — Performance trade-off.** State the cost of `codes: [...acc.codes, item.code]` with 100,000 elements. Propose an approach that preserves data ownership without exposing shared state.

### Suggested Answers

1. Both `a.count` and `b.count` end up as `3` because both point to `seed`. You can write `xs.reduce((count, _x) => count + 1, 0)` returning a number, or return a new object at each step: `xs.reduce((s, _x) => ({ count: s.count + 1 }), { count: 0 })`.
2. Analytics events may be sent twice if the batch retries. You can compute the list of events to send as data inside the fold, then process them in an orchestration layer with deduplication suitable for business requirements.
3. (a) can confine mutation within locally owned scope, producing a fresh result per call; (b) mutates shared state and can cause previous results to change retroactively.
4. Subtraction is not associative; grouping alters the result. To split into batches and merge using the same operation and identity value, the operation must be associative and have a proper identity element.
5. Copying a growing array can take \(O(n^2)\) time. You can use persistent data structures, or collect into a fresh array created privately inside the function (local mutation) and publish the final result without sharing that array with earlier states.

## 14. Principles to Remember

- In a fold, **the accumulator is a state value**, not necessarily an object mutated in place. A pure reducer returns a new state without causing observable side effects.
- **Aliasing combined with mutation** is a source of many bugs: old results change, subsequent runs inherit prior state, and callers lose control over data.
- **Do not reuse a mutable accumulator outside the function** when folds are expected to be independent across calls.
- **Separate decisions from I/O:** compute results and commands as data first; then execute effects at a clear boundary with error and retry handling.
- **Balance immutability and performance:** copying an entire collection at each step can be expensive; local mutation within private ownership or persistent structures are options to consider.
- **Do not infer purity from function signatures alone.** Check data ownership, re-entrancy, processing order, side effects, and termination, especially when extending folds to async or parallel execution.
