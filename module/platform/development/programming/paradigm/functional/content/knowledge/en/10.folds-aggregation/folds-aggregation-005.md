# Designing Accumulator State with Meaningful Data

In the **Folds and Aggregation** chapter of *Functional Programming*, a **fold** processes elements one by one and carries along an **accumulator state**. This state is commonly named `acc` for short. When summing numbers, `acc` can simply be a number. However, when computing an average, generating reports, grouping, or tracking multiple metrics, a single numeric variable no longer expresses enough meaning.

Good design means **choosing data that accurately represents what is known after processing part of the input**. Each field of the accumulator should have a clear name, type, unit, and update rule; derived values should be left for the final result-building step. The fold then becomes a sequence of state transitions that can be tested, composed, and reasoned about.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish input elements, intermediate state, and the final result of a fold.
2. Design meaningful accumulators using explicit data types and field names instead of ambiguous variables or positional slots.
3. Define the initial state, state transition function, invariants, and rules for handling empty data.
4. Write pure accumulations without mutating old data, keeping only necessary information.
5. Recognize when accumulators can be merged to process data in chunks.

## 1. Fold Is a Rule-Driven State Transition

One way to visualize a left-to-right fold:

```text
Initial state S₀
     │
     ├── receive element x₁ → S₁
     ├── receive element x₂ → S₂
     ├── receive element x₃ → S₃
     │                     ...
     └── receive element xₙ → Sₙ → build report result
```

Conceptually, there is a transition function:

\[
\operatorname{step}: S \times X \rightarrow S
\]

where:

- `X` is the type of one input element;
- `S` is the type of the accumulator state;
- `S_0` is the initial state;
- `step` takes the current state and an element, then returns the next state.

After processing all data, we can apply an additional function `finalize: S \rightarrow R` to convert internal state into the user-facing result type `R`. **The three types `X`, `S`, and `R` can all be different**.

In TypeScript, the array `reduce` method is one way to implement a fold:

```ts
const numbers = [4, 7, 9];

const total = numbers.reduce(
  (sum, current) => sum + current,
  0
);

// total === 20
```

In this example, the accumulator is a number; the transition is addition; `0` is the initial state. But if the requirement is **computing the average**, storing only the sum loses information about the number of elements.

The question worth asking before writing `reduce` is: *After processing part of the data, what do we need to remember in order to process the rest and produce the exact result?*

## 2. Choosing Sufficiently Informative State: Sum and Count

Suppose we need to calculate the average score of a list. A poor implementation averages directly after reading each score:

```ts
// WRONG for ordinary arithmetic mean.
const wrong = [10, 10, 0].reduce(
  (average, score) => (average + score) / 2,
  0
);

// wrong === 3.75; actual mean is 20 / 3.
```

The current average **does not carry information about how many elements have been processed**. To update properly, we can keep a pair of sum and count. Instead of an array `[20, 3]`, we give fields clear names:

```ts
type ScoreAccumulator = Readonly<{
  count: number;
  sum: number;
}>;

const initialScoreState: ScoreAccumulator = {
  count: 0,
  sum: 0
};

function accumulateScore(
  state: ScoreAccumulator,
  score: number
): ScoreAccumulator {
  return {
    count: state.count + 1,
    sum: state.sum + score
  };
}

const scores: readonly number[] = [10, 10, 0];

const scoreState = scores.reduce<ScoreAccumulator>(
  accumulateScore,
  initialScoreState
);

// scoreState === { count: 3, sum: 20 }
```

Here, `count` explicitly states the number of elements; `sum` explicitly states their total. The accumulator stores only the information needed for subsequent processing. **There is no need to store an extra `average` field**, because it is derived from the two fields above.

A finalization step can model the case where there is no data:

```ts
type AverageResult =
  | Readonly<{ kind: "empty" }>
  | Readonly<{
      kind: "value";
      count: number;
      average: number;
    }>;

function finalizeAverage(
  state: ScoreAccumulator
): AverageResult {
  if (state.count === 0) {
    return { kind: "empty" };
  }

  return {
    kind: "value",
    count: state.count,
    average: state.sum / state.count
  };
}

const result = finalizeAverage(scoreState);
// { kind: "value", count: 3, average: 6.666666666666667 }

const emptyResult = finalizeAverage(initialScoreState);
// { kind: "empty" }
```

**Why should the empty state be explicitly represented?** If we returned an average of `0` for an empty array, readers could not distinguish "no scores" from "an actual average of 0." A *discriminated union* forces calling code to handle either `empty` or `value`.

> **Domain assumptions:** These examples assume input scores are finite numbers valid under business rules. In JavaScript/TypeScript, the `number` type still permits `NaN` and `Infinity`; if data comes from outside, validate it before feeding it into the fold. Floating-point decimals also carry rounding errors.

### 2.1. Accumulator Invariants

An **invariant** is a condition that must hold for the state after every step. With `ScoreAccumulator`, after reading `k` valid elements:

\[
\text{count} = k,\qquad
\text{sum} = \sum_{i=1}^{k} x_i.
\]

The invariant can be checked by induction:

1. **Initialization:** before reading any element, `count = 0` and `sum = 0`.
2. **Transition step:** if the invariant holds after `k` elements, `accumulateScore` increments `count` by one and adds the `(k+1)`-th element to `sum`, so the invariant continues to hold.
3. **Termination:** after `n` elements, `sum / count` is the average of the whole input if `n > 0`.

This is a key benefit of meaningful state: we can **explain and prove** correctness through the meaning of the data fields, not only by running a few examples.

## 3. A Multi-Field Accumulator for a Business Report

Suppose a system needs to aggregate orders across two categories: `book` and `course`. Only paid orders (`paid`) count toward totals, while skipped orders are counted and revenue is broken down by category.

Instead of discrete variables `a`, `b`, `c` or an array `[total, count, ...]`, we model the requirements with domain types:

```ts
type Category = "book" | "course";
type OrderStatus = "paid" | "pending" | "cancelled";

type Order = Readonly<{
  id: string;
  category: Category;
  status: OrderStatus;
  amountCents: number;
}>;

type CategoryTotals = Readonly<{
  orderCount: number;
  revenueCents: number;
}>;

type SalesAccumulator = Readonly<{
  overall: CategoryTotals;
  byCategory: Readonly<Record<Category, CategoryTotals>>;
  skippedCount: number;
}>;
```

The names `amountCents` and `revenueCents` specify **the smallest unit of currency**, preventing confusion between dollars, cents, or scaled figures. The example assumes `amountCents` is a non-negative integer within the safe range of `number`. In real applications, currency units must be consistently defined per currency; for very large amounts, `bigint` or a decimal library may be required.

### 3.1. Initialization Reflects the Meaning of Empty Data

```ts
function emptyCategoryTotals(): CategoryTotals {
  return { orderCount: 0, revenueCents: 0 };
}

function emptySales(): SalesAccumulator {
  return {
    overall: emptyCategoryTotals(),
    byCategory: {
      book: emptyCategoryTotals(),
      course: emptyCategoryTotals()
    },
    skippedCount: 0
  };
}
```

Each category starts with `0` orders and `0` revenue. Do not use `null` if an empty category literally means "no orders yet, total is 0." Conversely, for metrics like *average* or *minimum*, an empty group may need a separate case because no result exists yet.

### 3.2. Pure State Transition Function

```ts
function addPaidOrder(
  totals: CategoryTotals,
  amountCents: number
): CategoryTotals {
  return {
    orderCount: totals.orderCount + 1,
    revenueCents: totals.revenueCents + amountCents
  };
}

function accumulateOrder(
  state: SalesAccumulator,
  order: Order
): SalesAccumulator {
  if (order.status !== "paid") {
    return {
      ...state,
      skippedCount: state.skippedCount + 1
    };
  }

  return {
    overall: addPaidOrder(
      state.overall,
      order.amountCents
    ),
    byCategory: {
      ...state.byCategory,
      [order.category]: addPaidOrder(
        state.byCategory[order.category],
        order.amountCents
      )
    },
    skippedCount: state.skippedCount
  };
}

const orders: readonly Order[] = [
  { id: "O1", category: "book", status: "paid", amountCents: 12000 },
  { id: "O2", category: "course", status: "pending", amountCents: 50000 },
  { id: "O3", category: "course", status: "paid", amountCents: 30000 }
];

const sales = orders.reduce<SalesAccumulator>(
  accumulateOrder,
  emptySales()
);

// sales.overall = { orderCount: 2, revenueCents: 42000 }
// sales.byCategory.book = { orderCount: 1, revenueCents: 12000 }
// sales.byCategory.course = { orderCount: 1, revenueCents: 30000 }
// sales.skippedCount === 1
```

`accumulateOrder` does not mutate the old `state` object. The `...` spread creates copies at the levels that change, while `addPaidOrder` returns a new object. The input `orders` remains untouched. This is how **immutable updates** are performed when folding.

This state has easily expressed invariants:

\[
\begin{aligned}
\text{overall.orderCount}
&= \text{book.orderCount} + \text{course.orderCount},\\
\text{overall.revenueCents}
&= \text{book.revenueCents} + \text{course.revenueCents},\\
\text{overall.orderCount}+\text{skippedCount}
&= \text{orders read}.
\end{aligned}
\]

If a transition increments `overall` but forgets to increment the corresponding category, or increments `skippedCount` for a paid order, the invariant breaks. Invariants give us a solid foundation for writing meaningful tests.

### 3.3. Internal State and Output Report Can Have Different Types

`SalesAccumulator` holds both information needed to **continue folding** and information needed for the report. We do not have to expose the entire state externally. We can add a `finalizeSales` function to compute the paid-order rate:

```ts
type SalesReport = Readonly<{
  paidOrders: number;
  skippedOrders: number;
  revenueCents: number;
  paidRate: number | null;
}>;

function finalizeSales(
  state: SalesAccumulator
): SalesReport {
  const seen = state.overall.orderCount + state.skippedCount;

  return {
    paidOrders: state.overall.orderCount,
    skippedOrders: state.skippedCount,
    revenueCents: state.overall.revenueCents,
    paidRate:
      seen === 0 ? null : state.overall.orderCount / seen
  };
}
```

Here `paidRate` is a **derived value**, so there is no need to update it at every step. Separating `step` and `finalize` avoids redundant storage, especially fields that easily drift out of sync like keeping `count`, `sum`, and `average` simultaneously.

## 4. Key Design Decisions

### 4.1. Use Field Names Instead of Positions or Ambiguous Flags

Compare:

```ts
// Ambiguous: what do elements 0 and 1 mean?
type AmbiguousAccumulator = [number, number];

// Clear: the data type states the exact meaning.
type NamedAccumulator = Readonly<{
  count: number;
  sum: number;
}>;
```

Tuples remain useful for pairs with familiar semantics and very small scope, but in multi-field domain logic, explicit names reduce transposition bugs and aid extensibility. A name like `sum` can still be too generic: for money, `revenueCents` is better; for time, `durationMs` can be used.

Similarly, avoid turning state into a collection of flags like `isValid`, `hasError`, `isDone` if combinations of flags can contradict each other. When mutually exclusive states exist, use a tagged union such as `{ kind: "empty" } | { kind: "value"; ... }`.

### 4.2. Keep the Minimal State Necessary to Meet Requirements

To compute sums, counts, or averages, only statistical aggregates are needed; storing the entire list is unnecessary:

```ts
// Unnecessary if the goal is only to compute the average.
type HeavyState = Readonly<{
  values: readonly number[];
}>;

// Usually more appropriate.
type CompactState = Readonly<{
  sum: number;
  count: number;
}>;
```

With `CompactState`, state memory usage is constant `O(1)`, independent of list length. Conversely, if you must output all elements, compute an exact median from arbitrary data, or preserve detailed history, the state needs more information. **Do not oversimplify to the point where the correct result can no longer be produced.**

### 4.3. Choose a Policy for Invalid Data

What is an input with `amountCents = -300`: a valid refund, a data entry error, or a bookkeeping adjustment? There is no universal answer. Types and transition functions must reflect business policy:

- **Reject before folding:** validate data at the input boundary; the fold only accepts valid data.
- **Skip and count:** use a meaningful field like `skippedCount` if the report needs to track how many were ignored.
- **Record errors:** use a typed state for errors, such as a list of `{ rowId, reason }`, if line-by-line reporting is needed.
- **Classify transactions:** use a type like `credit`/`debit` or `sale`/`refund` with dedicated rules if negative values represent a legitimate business case.

Do not silently treat bad data as `0`, because the output will still "look valid" while error information is lost. If every step copies the whole error list via `[...oldErrors, newError]`, costs can escalate rapidly; for large datasets, consider an appropriate data structure or a controlled builder inside a clear boundary.

### 4.4. Preserve Purity and Data Immutability

An ideal transition function has signature `(state, item) => nextState` and neither reads/writes hidden state, makes network calls, nor logs as part of the computation. The same state and valid element must yield the same next state.

`Readonly<T>` in TypeScript helps block many assignments through the type system, yet **does not freeze objects at runtime** and does not by itself guarantee deep immutability for nested structures. When strict guarantees are required, control shared references, nested updates, and runtime immutability mechanisms.

Operations like exporting reports, writing to databases, or emitting events should live at the side-effect boundary; the result from the fold can be passed into that step. Consequently, the aggregation itself remains easy to unit test in isolation.

## 5. When Can Two Accumulator States Be Merged?

Fold is not limited to a single list. A system may aggregate separate data batches and then want to **merge their results**. This is safe only when the accumulator has a merging operation meeting the proper rules.

For score statistics, two states can be merged by adding `sum` and `count`:

```ts
function mergeScores(
  left: ScoreAccumulator,
  right: ScoreAccumulator
): ScoreAccumulator {
  return {
    count: left.count + right.count,
    sum: left.sum + right.sum
  };
}

const partA = [10, 10].reduce<ScoreAccumulator>(
  accumulateScore,
  initialScoreState
);

const partB = [0].reduce<ScoreAccumulator>(
  accumulateScore,
  initialScoreState
);

const combined = mergeScores(partA, partB);
// { count: 3, sum: 20 }
```

Do not merge by averaging the two averages:

\[
\frac{10 + 0}{2} = 5
\]

because the first batch has two scores while the second has one. The right result is:

\[
\frac{20 + 0}{2 + 1} = \frac{20}{3}.
\]

When merging states this way, the **empty state** `{ count: 0, sum: 0 }` is the *identity* element: merging with it leaves the other state unchanged. The merge is also **associative** in exact arithmetic:

\[
\operatorname{merge}(\operatorname{merge}(a,b),c)
= \operatorname{merge}(a,\operatorname{merge}(b,c)).
\]

A set of states with an associative merge and an identity element forms a structure commonly called a **monoid**. This is an important link between fold and algebraic models in functional programming: we can split data into batches, fold each batch, and merge the states using that structure.

**Practical limits:** Computer floating-point addition may not be strictly associative due to rounding; integer addition with `number` must stay within safe bounds. Moreover, **not just any `step` function permits arbitrary state merging**. If a fold depends on event ordering (for instance, tracking the latest state of a transaction over time), merging may require retaining extra information or respecting batch order.

## 6. Design Process from Requirements to Accumulator

When encountering a new aggregation requirement, you can follow this sequence:

1. **Define the result:** do you need a sum, average, grouped table, ratio, error report, or sequence of events?
2. **Choose the minimal information to keep:** computing an average needs `sum` and `count`; computing a ratio needs numerator and denominator; knowing the minimum requires knowing whether any element has been seen yet.
3. **Use meaningful names and types:** clarify measurement units, business categories, and the no-data case. Use union types if there are mutually exclusive states.
4. **Define the initial state:** it must accurately represent having read zero elements and work for empty inputs.
5. **Write the transition function:** from a valid state and a valid element, produce a new valid state; avoid mutating old data.
6. **State invariants:** after each step, what do the fields mean? Are they mutually consistent?
7. **Separate finalization and consider merging:** compute derived fields at the end; if batching is needed, define the merge operation and verify the required properties.

### A Quick Self-Check

Design the state for the problem: "In a list of valid temperatures, compute the minimum, maximum, and average temperature; if the list is empty, return `empty`."

A meaningful accumulator is:

```ts
type TemperatureAccumulator = Readonly<{
  count: number;
  sumCelsius: number;
  minCelsius: number | null;
  maxCelsius: number | null;
}>;

const emptyTemperature: TemperatureAccumulator = {
  count: 0,
  sumCelsius: 0,
  minCelsius: null,
  maxCelsius: null
};

function accumulateTemperature(
  state: TemperatureAccumulator,
  valueCelsius: number
): TemperatureAccumulator {
  return {
    count: state.count + 1,
    sumCelsius: state.sumCelsius + valueCelsius,
    minCelsius:
      state.minCelsius === null
        ? valueCelsius
        : Math.min(state.minCelsius, valueCelsius),
    maxCelsius:
      state.maxCelsius === null
        ? valueCelsius
        : Math.max(state.maxCelsius, valueCelsius)
  };
}
```

`null` expresses "no temperature seen yet" better than a fake number like `0`, since valid temperatures can be zero or negative. For sums, `0` is indeed the right initial state. From `count`, `sumCelsius`, `minCelsius`, and `maxCelsius`, all three metrics can be derived without storing the whole list.

## 7. Review Questions

**Question 1.** Why is an accumulator holding only `average` generally insufficient to merge results from batches of different sizes?

**Question 2.** In the `SalesAccumulator` example, state at least two invariants that can be checked after every fold step.

**Question 3.** Why can storing `sum`, `count`, and `average` all together in the state cause problems?

**Question 4.** If a data group has no elements, should `min` be initialized to `0` or `null`? Why?

**Question 5.** Why can `mergeScores` be used for batch-wise statistics, whereas a reducer depending on state-update order cannot automatically merge states the same way?

<details>
<summary>Suggested Answers</summary>

1. Because it lacks the weights—the number of elements in each batch; an average of averages can be wrong.
2. Total paid orders equals the sum of paid orders across categories; total revenue equals the sum of revenue across categories; total orders read equals paid orders plus skipped orders.
3. `average` is derived data. If a step updates `sum` or `count` but forgets to update `average`, the state becomes inconsistent.
4. `null`, because no minimum value exists yet. `0` is a meaningful temperature value and can produce the wrong result if all temperatures are positive.
5. `mergeScores` stores exactly the additive information and has an identity element; an order-dependent reducer may lose context or lack an appropriate associative merge operation.

</details>

## Key Takeaways

- A good accumulator is a **data model of the aggregation progress**, meaningful even when only part of the input has been processed.
- Clearly distinguish **input `X`, state `S`, and result `R`**; they do not have to be the same type.
- Name fields after business concepts and units; store only necessary information and compute derived metrics in the final step.
- Build the initial state and transition function so **invariants always hold**, including on empty inputs.
- Prefer pure transition functions and immutable data; only merge states across batches once a semantically sound merge operation has been established.
