# Scan to Retain Intermediate Accumulated Results

In **Functional Programming**, a **fold** feeds the elements of a dataset into an accumulation function one by one to produce **a single final result**. Yet in many problems, knowing only the final result is not enough: we need the balance after *every* transaction, inventory after *every* change, subtotal after *every* item, or processing state after *every* event. **Scan** addresses this need: it uses the same accumulation mindset as fold, while **retaining the sequence of intermediate states**.

This lesson belongs to the **Folds and Aggregation** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is not just memorizing a function name in a library, but understanding the immutable state model, using higher-order functions to compose computations, consequences of purity, and trade-offs regarding memory, lazy execution, and side effects.

After this lesson, you will be able to:

- Distinguish **map**, **fold**, and **scan** by data types, outputs, and meaning.
- Trace by hand and implement **left scan** and **right scan**, distinguishing results with or without the initial value.
- Use scan for running totals, balances, cumulative statistics, and state sequences.
- Identify bugs caused by mutating shared state objects, and understand the purity of update functions.
- Choose among scan, fold, streaming processing, and parallel prefix computations based on practical requirements.

## 1. From Fold to Scan: Why Keep Every State?

Suppose an account starts with **100 thousand VND**, followed by three transactions of **+40**, **−25**, and **−50** (in thousands of VND).

A **left fold** only reports the final balance:

~~~text
100 --(+40)--> 140 --(-25)--> 115 --(-50)--> 65
                                                    |
                                                    +--> fold: 65
~~~

If we need to explain how the balance changed, detect the first time the balance dropped below a threshold, or plot a historical chart, we need all the values:

~~~text
scan: [100, 140, 115, 65]
        ^     ^    ^   ^
      init  step1 step2 step3
~~~

**Left scan** uses the exact same update rule as left fold, but emits **the initial state and the state after each element**.

| Operation | Result on [40, −25, −50], starting at 100 | Meaning |
| --- | --- | --- |
| **map** with doubling function | [80, −50, −100] | Transforms each element independently |
| **foldLeft** with addition | 65 | Keeps only the final state |
| **scanLeft** with addition | [100, 140, 115, 65] | Preserves every state from start to finish |

Scan is also known as **prefix scan**, **prefix accumulation**, or **prefix sum** when the accumulation operator is addition. Prefix sum is a common case, yet scan can accumulate **any state type**: numbers, statistical pairs, value sets, domain records, or a state machine.

## 2. Precise Definition of Left Scan

Given input sequence **[x₁, x₂, …, xₙ]**, initial state **z**, and update function **f**, define:

\[
s_0 = z,\qquad s_i = f(s_{i-1}, x_i)\quad (1\le i\le n).
\]

Then:

\[
\operatorname{scanLeft}(f,z,[x_1,\ldots,x_n])
=[s_0,s_1,\ldots,s_n].
\]

In the finite case, each state can be viewed as the fold result on a prefix:

\[
s_i=\operatorname{foldLeft}(f,z,[x_1,\ldots,x_i]).
\]

Thus, **scan returns all fold results over progressively longer prefixes**.

With addition, `z = 0`, and input `[2, 3, 5]`:

| Step | Element being processed | Update | State | Output sequence so far |
| --- | --- | --- | --- | --- |
| 0 | None read yet | Initialization | 0 | [0] |
| 1 | 2 | 0 + 2 | 2 | [0, 2] |
| 2 | 3 | 2 + 3 | 5 | [0, 2, 5] |
| 3 | 5 | 5 + 5 | 10 | [0, 2, 5, 10] |

Two important properties when the **input is finite**:

1. **scanLeft** with an initial state has **n + 1 results** when the input has `n` elements.
2. The **last element** of `scanLeft` equals the `foldLeft` result with the same update function and initial state.

~~~text
scanLeft (+) 0 [2,3,5] = [0,2,5,10]
foldLeft (+) 0 [2,3,5] = 10
last (scanLeft (+) 0 [2,3,5]) = 10
~~~

With empty data, left scan **still returns the initial state**:

~~~text
scanLeft (+) 0 [] = [0]
foldLeft (+) 0 [] = 0
~~~

Note: `f` can accept different state type **S** and element type **A**, with conceptual signature **f: (S, A) → S**. Scan is not restricted to adding numbers of the same type.

## 3. Writing Scan in Haskell

Haskell provides **scanl** in the standard library:

~~~haskell
scanl (+) 0 [2, 3, 5]
-- [0,2,5,10]

scanl (*) 1 [2, 3, 5]
-- [1,2,6,30]

scanl (\balance delta -> balance + delta) 100 [40, -25, -50]
-- [100,140,115,65]

scanl (+) 0 []
-- [0]
~~~

General type signature of the function:

~~~haskell
scanl :: (b -> a -> b) -> b -> [a] -> [b]
~~~

- **a**: input element type.
- **b**: accumulator state type (also the type of each output element).
- **b -> a -> b**: update function taking the current state, then the next element, and returning the new state.
- Second **b**: initial state.

A recursive definition to observe the mechanism:

~~~haskell
myScanl :: (b -> a -> b) -> b -> [a] -> [b]
myScanl step seed [] = [seed]
myScanl step seed (x:xs) =
  seed : myScanl step (step seed x) xs
~~~

The pattern **seed : ...** places the current state at the head of the result list; the recursive call continues with the newly computed state. There are no updates to external shared variables. When the input is empty, the result is simply **[seed]**.

### 3.1. The scanl1 Variant and the Initial Value Question

Haskell also provides **scanl1**, which uses **the first element as the initial state**:

~~~haskell
scanl1 (+) [2, 3, 5]
-- [2,5,10]

scanl1 (+) ([] :: [Integer])
-- []
~~~

**scanl1** fits when state and elements share the same type and the sequence needs no separate seed value. However, it **cannot represent the state before processing the first element** without an explicit initial value. Moreover, `scanl`'s general type is more flexible when the accumulated state differs in type from the elements.

In the balance example, **100** is meaningful business data, so **scanl (+) 100 ...** should be used rather than treating the first transaction as the balance.

## 4. Implementing Left Scan Yourself in TypeScript

Multi-paradigm languages like TypeScript, JavaScript, Python, or Kotlin can still express scan using **higher-order functions**. The example below returns all states and allows the state type to differ from the input data type:

~~~typescript
function scanLeft<A, S>(
  items: readonly A[],
  seed: S,
  step: (state: S, item: A, index: number) => S
): S[] {
  const states: S[] = [seed];
  let current = seed;

  items.forEach((item, index) => {
    current = step(current, item, index);
    states.push(current);
  });

  return states;
}

const deltas = [40, -25, -50];

const balances = scanLeft(
  deltas,
  100,
  (balance, delta) => balance + delta
);

console.log(balances); // [100, 140, 115, 65]
~~~

The **scanLeft** function has a local variable **current** that changes during computation. Using this temporary variable **does not by itself destroy purity**: if the update function **step** is pure, input data is not mutated, and there are no externally observable effects, each call with the same inputs produces the same result.

What matters is **not mutating a shared state object**. Each step must produce a new state, or ensure no old reference is altered. Object-related pitfalls will be examined closely later.

### 4.1. Inclusive and Exclusive Scan

With sequence **[2, 3, 5]**, addition, and initial state **0**:

- **Full including seed and every step:** **[0, 2, 5, 10]** — the result of `scanLeft` above, length `n + 1`.
- **Inclusive prefix scan:** **[2, 5, 10]** — each position includes the current element, length `n`.
- **Exclusive prefix scan:** **[0, 2, 5]** — each position is the result *before* processing the current element, length `n`.

~~~typescript
const values = [2, 3, 5];
const allStates = scanLeft(values, 0, (sum, x) => sum + x);
const inclusive = allStates.slice(1);
const exclusive = allStates.slice(0, -1);

console.log(allStates); // [0, 2, 5, 10]
console.log(inclusive); // [2, 5, 10]
console.log(exclusive); // [0, 2, 5]
~~~

For an empty sequence, the **allStates** form is **[seed]**, whereas both length-`n` inclusive/exclusive forms are **[]**. Function names across libraries may adopt different conventions regarding whether the seed is included, so always check the API contract, especially when comparing data libraries, GPU APIs, or parallel algorithms.

## 5. Right Scan: Accumulating from the End of the Sequence

**scanRight/scanr** records the states while folding a sequence **from the right**. Given input `[x₁, …, xₙ]` and seed `z`, compute:

\[
r_n=z,\qquad r_{i-1}=f(x_i,r_i)\quad (i=n,\ldots,1).
\]

The result in **input position order** is:

\[
\operatorname{scanRight}(f,z,[x_1,\ldots,x_n])
=[r_0,r_1,\ldots,r_n].
\]

Examples:

~~~haskell
scanr (+) 0 [2, 3, 5]
-- [10,8,5,0]

scanr (-) 0 [1, 2, 3]
-- [2,-1,3,0]
~~~

With addition, the values are **sums of suffixes**:

| Position | Suffix computed | Sum |
| --- | --- | --- |
| 0 | [2, 3, 5] | 10 |
| 1 | [3, 5] | 8 |
| 2 | [5] | 5 |
| 3 | [] | 0 |

With subtraction, pay attention to direction and argument order:

~~~text
scanr (-) 0 [1,2,3]
= [1 - (2 - (3 - 0)), 2 - (3 - 0), 3 - 0, 0]
= [2, -1, 3, 0]

scanl (-) 0 [1,2,3]
= [0, -1, -3, -6]
~~~

Because subtraction is **non-associative**, you cannot arbitrarily swap left scan for right scan or reverse the data and reuse the same call. The two fold directions express **different operation grouping rules**.

### 5.1. Implementing Right Scan for Finite Arrays

~~~typescript
function scanRight<A, S>(
  items: readonly A[],
  seed: S,
  step: (item: A, state: S, index: number) => S
): S[] {
  const states: S[] = new Array(items.length + 1);
  let current = seed;
  states[items.length] = seed;

  for (let i = items.length - 1; i >= 0; i--) {
    current = step(items[i], current, i);
    states[i] = current;
  }

  return states;
}

console.log(scanRight([1, 2, 3], 0, (x, state) => x - state));
// [2, -1, 3, 0]
~~~

Unlike left scan, producing the **first result element** of right scan usually requires knowing the entire suffix. With addition on an infinite data stream, the first suffix sum cannot be known immediately; therefore, carefully evaluate streaming capability, laziness, and the shape of the update function before choosing right scan.

## 6. Practical Example: Inventory After Each Event

An inventory system records quantity changes per event. The starting quantity is **20 items**, and changes are **+10, −15, −9, +7**. Business requirement: determine the exact **first moment inventory drops below 10**.

~~~typescript
type StockChange = Readonly<{
  eventId: string;
  delta: number;
}>;

const changes: readonly StockChange[] = [
  { eventId: "e1", delta: 10 },
  { eventId: "e2", delta: -15 },
  { eventId: "e3", delta: -9 },
  { eventId: "e4", delta: 7 }
];

const stockTimeline = scanLeft(
  changes,
  20,
  (stock, change) => stock + change.delta
);

console.log(stockTimeline); // [20, 30, 15, 6, 13]

const firstLowIndex = stockTimeline.findIndex(
  (stock, index) => index > 0 && stock < 10
);

const triggeringEvent =
  firstLowIndex === -1 ? undefined : changes[firstLowIndex - 1];

console.log(triggeringEvent?.eventId); // "e3"
~~~

Because **stockTimeline[0]** is the initial state, **stockTimeline[i + 1]** is the state **after event changes[i]**. This index offset is a frequent source of off-by-one errors; agree on a clear convention when storing, charting, or displaying results.

| Time point | Event | Inventory after event |
| --- | --- | --- |
| Initial | — | 20 |
| 1 | e1: +10 | 30 |
| 2 | e2: −15 | 15 |
| 3 | e3: −9 | **6** |
| 4 | e4: +7 | 13 |

If the goal were only **current inventory**, using fold would avoid storing intermediate states. However, if you want to **display history**, **detect threshold crossings**, **analyze anomalies**, or **replay an event sequence**, scan provides the exact data shape needed.

In production systems, business invariants must be decided upfront: must deltas be integers, can inventory become negative, can events be duplicated, and is event order reliable? Scan **reconstructs state in input order**; it does not by itself solve input validation or concurrent update races in a database.

## 7. Scan with a State Type Different from the Input Type

Real-world problems often need more than a single number. Consider computing the **running average** of measurement points. The input is **number**; the accumulated state is a pair **(sum, count)**:

~~~typescript
type AverageState = Readonly<{
  sum: number;
  count: number;
}>;

const measurements = [10, 20, 15, 35];

const averageStates = scanLeft<number, AverageState>(
  measurements,
  { sum: 0, count: 0 },
  (state, value) => ({
    sum: state.sum + value,
    count: state.count + 1
  })
);

const runningAverages = averageStates
  .slice(1)
  .map(({ sum, count }) => sum / count);

console.log(runningAverages); // [10, 15, 15, 20]
~~~

In this example:

1. **scanLeft** accumulates immutable records **{sum, count}**;
2. **slice(1)** drops the state before any measurement was received;
3. **map** converts each state into an average.

This is composing **scan + map**: scan handles the **relationship across steps**, while map formats the **value to display at each step**. If only the final average is needed, **fold** with the same state type saves memory.

For empty input, the initial state is **{sum: 0, count: 0}** and no valid average exists. Do not divide **0/0** to represent the average of an empty collection; use an **Option/Maybe** type, an explicitly optional result, or a clear display convention.

## 8. Scan and Immutability: A Subtle Bug

**Scan must preserve meaningful intermediate states at the time they are created.** If every element in the result points to **the same mutable object**, historical data will change whenever the current state updates.

Wrong example:

~~~typescript
const shared = { total: 0 };
const wrong = scanLeft([2, 3, 5], shared, (state, value) => {
  state.total += value; // Mutates the same object
  return state;          // Returns the same reference
});

console.log(wrong.map((state) => state.total));
// [10, 10, 10, 10] - history has been overwritten
~~~

The expected result was **[0, 2, 5, 10]**. With objects, mutating in place can alter both the seed held by the caller and the previously recorded states in the result.

Fix by using a transformation that **creates a new object**:

~~~typescript
type TotalState = Readonly<{ total: number }>;

const correct = scanLeft<number, TotalState>(
  [2, 3, 5],
  { total: 0 },
  (state, value) => ({ total: state.total + value })
);

console.log(correct.map((state) => state.total));
// [0, 2, 5, 10]
~~~

Scan's purity depends on the update function and referenced data: if **step** reads the clock, emits logs, uses random numbers, or mutates shared memory, the overall call can have effects. **readonly** in TypeScript supports type checking but does not freeze objects at runtime, especially with nested data.

When you need to guarantee the resulting history is truly immutable, choose appropriate data structures/types, control reference ownership, and define the behavior of nested objects. For large objects, a **persistent data structure** can share unchanged portions instead of copying the entire state every time.

## 9. Scan, Streaming, and Lazy Evaluation

When **returning an array of all states**, scan requires memory for **n + 1 results**. Yet in many applications, consumers only need to **receive states sequentially** to draw charts, send notifications, or process data as it arrives.

### 9.1. Generating States on Demand

TypeScript/JavaScript can use a **generator** to avoid preallocating a result array:

~~~typescript
function* scanLeftStream<A, S>(
  items: Iterable<A>,
  seed: S,
  step: (state: S, item: A) => S
): Generator<S> {
  let current = seed;
  yield current;

  for (const item of items) {
    current = step(current, item);
    yield current;
  }
}

const stream = scanLeftStream([2, 3, 5], 0, (sum, x) => sum + x);
for (const prefixSum of stream) {
  console.log(prefixSum); // 0, then 2, then 5, then 10
}
~~~

The generator **defers** computing the next state until requested. If the consumer reads only the first three results, subsequent steps do not need to run. This is a form of **API-level lazy/streaming evaluation**, even though JavaScript is primarily an eagerly evaluated language.

With fixed-size state and a sequentially iterable source, the generator maintains roughly **O(1)** computational memory beyond the source data and whatever results the consumer chooses to retain. If the consumer converts the whole generator into an array, the **O(n)** history retention cost returns. For very large sources, the cost of the state objects themselves or the contents they reference must also be accounted for.

### 9.2. Lazy Lists in Haskell

Haskell can compute only the prefixes needed without forcing evaluation of the entire input list:

~~~haskell
take 5 (scanl (+) 0 [1..])
-- [0,1,3,6,10]
~~~

The source **[1..]** is an infinite sequence, yet **take 5** requests only the first five states. This is a natural synergy between **scan** and **lazy evaluation**. However, lazy evaluation does not guarantee small memory footprints: deferred updates and expressions can accumulate if the program retains many references or fails to force evaluation appropriately.

When strict accumulation state is needed, Haskell provides the **scanl'** variant in **Data.List**. The trade-off between **scanl** and **scanl'** depends on the accumulated data type, how results are consumed, and measured performance. If you only need the final result on a finite collection, **foldl'** is usually a more practical choice than generating the whole scan sequence.

### 9.3. Differences with Right Scan

In left scan, the next state depends on the **previous state and the new element**, fitting forward-arriving event streams. In right scan, the state at the beginning **typically depends on subsequent elements as well**. Implementations on finite arrays can iterate backward, whereas a forward-only stream whose end is unknown cannot support the same mechanism for accumulating functions like addition.

Do not conclude that every right scan is impossible on lazy data: the ability to yield results also depends on the operator and how data is represented. The thing to check is: **how much of the input must be known to produce the first output?**

## 10. Costs and Choosing Appropriately

Suppose there are **n** elements and updating one state takes constant time:

| Technique | Time | Result retention memory | When to use |
| --- | --- | --- | --- |
| **foldLeft** returning final state | O(n) | O(1) for fixed-size state | Only final sum, state, or statistics needed |
| **scanLeft** returning array | O(n) | O(n) states | Full accumulation history, charts, or tracing needed |
| **scanLeft** emitting via generator | O(n) if fully consumed | O(1) extra if consumed sequentially | Large sources or streaming data processing |
| **scanRight** on array | O(n) | O(n) states | Suffixes needed, data can be read from the end |

This is a baseline estimate: if the state itself grows in size—for example, accumulating a list by copying the entire list at each step—cost can exceed **O(n)** in time and memory. Avoid concatenating large arrays or strings inside a reducer without checking actual complexity.

**Parallel scan** is an important algorithm when the operator is **associative** and has an **identity element**, such as exact integer addition within type bounds:

~~~text
Associative:  (a ◦ b) ◦ c = a ◦ (b ◦ c)
Identity e:   e ◦ a = a ◦ e = a
~~~

When these conditions are guaranteed, data can be split into chunks, chunk sums computed, and prefix results adjusted to utilize multiple CPU/GPU cores. However:

- **Subtraction and division** are generally not associative, so changing operation grouping can alter the result.
- **Floating-point addition** has rounding errors that can yield different results when grouping order changes, even though ideal real addition is associative.
- An arbitrary state update function **(S, A) → S** is not automatically an associative operation over a single-type set, so it cannot be parallelized like a prefix sum by default.
- A scan whose reducer has side effects also cannot arbitrarily reorder execution because observable behavior will be affected.

This connects to **Monoid** theory in functional programming: a set of values equipped with an associative operation and an identity element. Monoids provide the algebraic basis for many optimized folds and scans, yet **general scan** still works sequentially when the update function does not meet those conditions. There is no need to force Functor or Monad labels onto every scan; those concepts address different forms of composition in FP.

## 11. Distinguishing Scan from Related Techniques

| Technique | Question it answers | When to choose |
| --- | --- | --- |
| **map** | What value does each element become, independent of prior elements? | Format conversion, per-product pricing |
| **filter** | Which elements satisfy the condition? | Filtering transactions, filtering events |
| **fold** | What single final result do all elements produce? | Final sum, final state, merged report |
| **scan** | What is the accumulated state after each step? | Balance history, inventory timeline, running average |
| **windowed/rolling** | What result do only the elements in the recent window produce? | Last 7-day average, rolling maximum |
| **mapAccum** or equivalent variant | Thread state across elements while emitting a per-element output? | Stateful parsing, indexing, or stream transformation |

**Scan** differs from **rolling window**: prefix sum accumulates from the start, whereas a windowed sum drops old data. In some cases, the difference between two prefix sums can compute a window sum, but that is an additional transformation step requiring attention to operator properties.

**Scan** also differs from full **event sourcing**: event sourcing is a pattern for persisting domain events and deriving state from them, in which scan is a natural tool for **reconstructing successive states**. Scan itself does not handle storage, deduplication, idempotency, or cross-source ordering guarantees.

## 12. Testing Scan Invariants

Instead of checking only one concrete output, we can assert **invariants** that hold for any finite input:

1. Output length with seed equals **input length + 1**.
2. First result equals **seed**.
3. Every consecutive state pair must satisfy **states[i + 1] = step(states[i], items[i])**.
4. Final result equals **foldLeft** with the same seed and step.
5. When the reducer is pure and input data is immutable, scanning must not mutate the original data.

Example tests using Node.js and TypeScript:

~~~typescript
import assert from "node:assert/strict";

const items = [2, 3, 5];
const seed = 0;
const step = (sum: number, item: number) => sum + item;
const actual = scanLeft(items, seed, step);

assert.deepEqual(actual, [0, 2, 5, 10]);
assert.equal(actual.length, items.length + 1);
assert.equal(actual[0], seed);
assert.equal(actual.at(-1), items.reduce(step, seed));

for (let i = 0; i < items.length; i++) {
  assert.equal(actual[i + 1], step(actual[i], items[i]));
}

assert.deepEqual(items, [2, 3, 5]);
assert.deepEqual(scanLeft([], seed, step), [seed]);
~~~

In older JavaScript environments, **actual.at(-1)** can be replaced with **actual[actual.length - 1]**. When state is an object, tests should compare **values at each point in time** and catch accidental reuse of mutable references; checking only the last element is not enough.

## 13. Guided Practice Exercises

**Exercise 1 — Trace by hand.** With input **[3, −1, 4]**, seed **2**, and addition, write the results of `foldLeft`, full `scanLeft`, inclusive scan, and exclusive scan.

**Answer:** `foldLeft` = **8**; full `scanLeft` = **[2, 5, 4, 8]**; inclusive = **[5, 4, 8]**; exclusive = **[2, 5, 4]**. Note that the inclusive/exclusive results here use **seed = 2**; the term inclusive does not imply starting from 0.

**Exercise 2 — Accumulation direction.** Evaluate the following two expressions and explain why the results differ:

~~~haskell
scanl (-) 0 [1, 2, 3]
scanr (-) 0 [1, 2, 3]
~~~

**Answer:** **[0, −1, −3, −6]** and **[2, −1, 3, 0]**, respectively. The difference comes from seed placement, element traversal direction, and the grouping order of subtractions.

**Exercise 3 — Detecting an alert state.** Starting from inventory `20` and deltas **[10, −15, −9, 7]**, find the first event causing inventory to fall below `10`.

**Answer:** scan yields **[20, 30, 15, 6, 13]**; the third event (**−9**) causes state **6**. When indexing into the seeded state array, subtract 1 to find the corresponding index in the event array.

**Exercise 4 — Evaluating choices.** One service receives 10 million events and only needs the final sum; a dashboard needs to emit a running total after each event. What should each use?

**Hint:** the service needing only the final sum should use **fold**; the dashboard should use **scan** or **streaming scan** if keeping the entire history in RAM is unnecessary. Time-series streams may use streaming sources with backpressure, batching, and platform-specific storage.

**Exercise 5 — Composite state.** Input **[4, −2, 7]**. Use scan to track a pair **{sum, maximumPrefixSum}** so that each result records the current sum and the highest sum seen so far, with seed **{sum: 0, maximumPrefixSum: 0}**.

~~~typescript
type PeakState = Readonly<{
  sum: number;
  maximumPrefixSum: number;
}>;

const peaks = scanLeft<number, PeakState>(
  [4, -2, 7],
  { sum: 0, maximumPrefixSum: 0 },
  (state, delta) => {
    const sum = state.sum + delta;
    return {
      sum,
      maximumPrefixSum: Math.max(state.maximumPrefixSum, sum)
    };
  }
);

// [
//   {sum: 0, maximumPrefixSum: 0},
//   {sum: 4, maximumPrefixSum: 4},
//   {sum: 2, maximumPrefixSum: 4},
//   {sum: 9, maximumPrefixSum: 9}
// ]
~~~

Exercise 5 shows that **scan is a general state transition**, not merely a cumulative sum. It preserves enough history to answer *what the system knew at each step*, while the update function can still be written purely, use immutable data, and be tested independently.

## 14. Questions to Ask Yourself When Designing

Before choosing scan, determine **what the consumer needs**: only the final state, every state, or a stream of states over time? Next determine what business meaning the **seed** carries, **how each input element transforms the state**, **whether results must be retained permanently**, and **whether the reducer has side effects or mutates shared data**. If you want to reorder or parallelize, prove associativity of the operation rather than relying on the name "scan."

The core mindset of Functional Programming here is **expressing state progression as a chain of value transformations**. **Fold** takes the endpoint of that chain; **scan** keeps the milestones along the way. Choosing the right form lets you both reason clearly about results and produce history for explanation, testing, alerting, and visualization.
