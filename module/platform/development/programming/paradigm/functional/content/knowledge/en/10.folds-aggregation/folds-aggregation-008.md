# Associativity and Conditions for Partitioning Aggregation Work

When aggregating millions of records, a crucial question arises: **can we compute results on separate parts of the data and then merge those partial results into a global result?** The answer depends on the merging rule, how data is split, and the semantics of the result—not merely on whether `reduce` was used.

In the **Folds and Aggregation** chapter of the **FUNCTIONAL_PROGRAMMING** module, this lesson connects *fold* with **associativity**, the **identity element**, and partial aggregation. This forms the basis for reasoning about pure computations, designing distributed aggregations, and determining when parallel execution preserves program meaning.

## 1. Learning Objectives

After this lesson, you will be able to:

1. State and check the associativity of an operation over a **defined value domain**.
2. Distinguish associativity, commutativity, and idempotence; identify requirements for changing **grouping** versus changing **order**.
3. Explain why an aggregation with a proper identity element can also handle empty lists.
4. Build **partition → compute local results → merge results** computations using `fold`.
5. Design aggregation states for metrics such as average, state-transition counts, or grouped-by-key results.
6. Recognize practical limitations: floating-point rounding errors, side effects, cross-partition boundary interactions, data transfer overhead, and duplicate records.

## 2. Fold Aggregates a List Using a Combining Operation

**Fold** collapses multiple elements into one accumulated result. In TypeScript, `Array.prototype.reduce` performs a form of **left fold**: processing elements from left to right and updating the accumulated value with a function.

```ts
const values = [5, 8, 2, 9];

const total = values.reduce(
  (accumulator, value) => accumulator + value,
  0,
);

console.log(total); // 24
```

In this example:

- `values` is the input sequence.
- `(accumulator, value) => accumulator + value` is the **combiner**.
- `0` is the **initial value**.
- `24` is the value after the entire fold.

Step-by-step progression:

| Step | Accumulator before | Element | Accumulator after |
| --- | ---: | ---: | ---: |
| Initialization | — | — | 0 |
| 1 | 0 | 5 | 5 |
| 2 | 5 | 8 | 13 |
| 3 | 13 | 2 | 15 |
| 4 | 15 | 9 | 24 |

This form **runs sequentially**: each step uses the result of the previous step. To aggregate across independent data partitions, we need a combining operation with suitable mathematical properties.

## 3. Associativity: Parenthesization Can Be Changed

A binary operation `⊕` on a set of values `M` is **associative** when, for all `a`, `b`, `c` in `M`:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

This condition allows changing **how computations are grouped** without altering the result under the equality criterion in use.

Example with integer addition within exact calculation bounds:

\[
(2 + 3) + 4 = 2 + (3 + 4) = 9
\]

Therefore, the sum of four elements can be computed using a reduction tree:

\[
((a+b)+(c+d))
\]

instead of being forced into a linear chain:

\[
(((a+b)+c)+d)
\]

### Associativity Differs from Commutativity

**Commutativity** allows swapping two operands:

\[
a \oplus b = b \oplus a
\]

These two properties answer **two different questions**:

- **Associativity:** May we change where the parentheses go?
- **Commutativity:** May we swap the positions of elements?

String concatenation is an intuitive example:

```ts
("A" + "B") + "C"; // "ABC"
"A" + ("B" + "C"); // "ABC"

// Swapping element order yields a different result:
"A" + "B"; // "AB"
"B" + "A"; // "BA"
```

String concatenation is associative yet **not commutative**. We may group `["A", "B", "C"]` in various ways, but to get `"ABC"` we **must preserve element order**.

**Idempotence** is a different property:

\[
a \oplus a = a
\]

For instance, `max(a, a) = a`; whereas `a + a` usually differs from `a`. Associativity **does not mean** applying the same partial result twice is safe.

| Combining operation and domain | Associative? | Commutative? | Idempotent? | Notes |
| --- | --- | --- | --- | --- |
| Exact integer addition | Yes | Yes | No | Can overflow machine numeric limits |
| Exact integer multiplication | Yes | Yes | No | Identity element is `1` |
| String concatenation | Yes | No | No | Must preserve order |
| `min`/`max` on valid numbers | Yes | Yes | Yes | Must specify handling of `NaN` and missing data |
| *Set union* | Yes | Yes | Yes | Considered by set contents |
| Numeric subtraction | No | No | No | Cannot arbitrarily regroup |
| Numeric division | No | No | No | Beware division by `0` |

Counterexample for subtraction:

```ts
(10 - 3) - 2; // 5
10 - (3 - 2); // 9
```

Because the results differ, we cannot independently merge groups using subtraction and expect the result of the original sequential subtraction.

## 4. Identity Element and Monoid

An **identity element** `e` for a combining operation `⊕` satisfies both sides:

\[
e \oplus x = x = x \oplus e
\]

Examples:

- Numeric addition: `e = 0` because `0 + x = x = x + 0`.
- Numeric multiplication: `e = 1`.
- String concatenation: `e = ""`.
- Set union: `e` is the empty set.
- `max` on an appropriate extended numeric domain: `e = -Infinity`, assuming no `NaN`.

A value set together with a combining operation that is **closed on that set**, **associative**, and has a **two-sided identity element** forms a **monoid**. This name helps identify an aggregation structure that can start from an empty value and merge partial computations. You do not need to memorize jargon to apply the idea.

```ts
const combine = (a: string, b: string): string => a + b;
const empty = "";

const names: readonly string[] = ["An", "Bình", "Chi"];
const result = names.reduce(combine, empty);

// "AnBìnhChi"
const noNames = ([] as string[]).reduce(combine, empty);
// ""
```

If the initial value is **not** the identity element, it can get counted repeatedly when partitioning:

```ts
const data = [1, 2, 3, 4];
const chunks = [[1, 2], [3, 4]];

// Starting once from 10:
const whole = data.reduce((sum, x) => sum + x, 10); // 20

// Each chunk starts from 10, then chunks are summed:
const partials = chunks.map(
  (chunk) => chunk.reduce((sum, x) => sum + x, 10),
); // [13, 17]

const wrong = partials.reduce((sum, x) => sum + x, 0); // 30
```

`10` is not the identity element of addition. If we use `0` for each chunk and when merging chunks, the result is `10`; afterward we can add `10` once as required by business logic.

**Note:** In JavaScript/TypeScript, passing `initialValue` to `reduce` is recommended practice to define empty-list behavior and the accumulator's type.

## 5. Mathematical Condition for Partitioning Aggregation

Suppose each input element `x` is mapped to an aggregated value `f(x)` in domain `M`; the combining operation `⊕` on `M` has identity `e`. Define:

\[
F(xs) = \operatorname{fold}(\oplus, e, \operatorname{map}(f,xs))
\]

When `⊕` is associative and `e` is a two-sided identity, for two sequences `A` and `B`:

\[
F(A \mathbin{+\!\!+} B) = F(A) \oplus F(B)
\]

where `++` is **order-preserving** sequence concatenation. In other words, merging two partial aggregations equals aggregating the concatenated sequence.

From this property, we can generalize to multiple consecutive partitions:

\[
F(C_1 ++ C_2 ++ \cdots ++ C_k)
=
F(C_1) \oplus F(C_2) \oplus \cdots \oplus F(C_k)
\]

We can change **how partial results are grouped**—such as tree-style merging—as long as we preserve the order `C_1, C_2, ..., C_k` if the combining operation is non-commutative.

### Illustration with Integer Sums

```ts
const add = (a: number, b: number): number => a + b;

const values = [12, 25, 7, 6]; // Small integer data, within safe bounds
const whole = values.reduce(add, 0); // 50

const chunks = [[12, 25], [7, 6]];
const partials = chunks.map((chunk) => chunk.reduce(add, 0));
// [37, 13]

const combined = partials.reduce(add, 0); // 50
```

Diagram:

```text
Original sequence:   [12, 25, 7, 6]
                        /       \
Partitioned:       [12, 25]   [7, 6]
                       |        |
Local fold:            37       13
                        \      /
Merged result:             50
```

Empty sequences also work cleanly: folding an empty partition yields `0`, and merging `0` into the sum leaves the result unchanged.

A general aggregation function can be written as:

```ts
function foldMap<T, M>(
  items: readonly T[],
  mapItem: (item: T) => M,
  empty: M,
  combine: (left: M, right: M) => M,
): M {
  return items.reduce(
    (acc, item) => combine(acc, mapItem(item)),
    empty,
  );
}

const totalLetters = foldMap(
  ["fp", "fold", "map"],
  (word) => word.length,
  0,
  (a, b) => a + b,
);

console.log(totalLetters); // 9
```

At the **type level**, this function works with many `M`s. Yet safe partitioning and merging still require `combine` and `empty` to **actually satisfy the laws**, which TypeScript type declarations cannot prove by themselves.

## 6. Averages: Do Not Arbitrarily Merge Local Averages

The **arithmetic mean** is an important example of an aggregation needing **sufficient intermediate state**.

Consider two groups:

- Group A: `[10, 20]`, average `15`, `2` elements.
- Group B: `[30, 40, 50, 60]`, average `45`, `4` elements.

Averaging the two group averages gives:

\[
(15 + 45) / 2 = 30
\]

Yet the average of all six elements is:

\[
(10+20+30+40+50+60)/6 = 35
\]

The discrepancy occurs because **the two groups have different sizes**. We need to retain **both sum and element count**:

```ts
type Stats = Readonly<{
  sum: number;
  count: number;
}>;

const emptyStats: Stats = { sum: 0, count: 0 };

function combineStats(left: Stats, right: Stats): Stats {
  return {
    sum: left.sum + right.sum,
    count: left.count + right.count,
  };
}

function summarize(values: readonly number[]): Stats {
  return values.reduce(
    (acc, value) => combineStats(acc, { sum: value, count: 1 }),
    emptyStats,
  );
}

const groups: readonly (readonly number[])[] = [
  [10, 20],
  [30, 40, 50, 60],
];

const partials = groups.map(summarize);
// [{ sum: 30, count: 2 }, { sum: 180, count: 4 }]

const merged = partials.reduce(combineStats, emptyStats);
// { sum: 210, count: 6 }

const average = merged.count === 0
  ? null
  : merged.sum / merged.count;

// average = 35
```

The combiner `combineStats` is associative **under exact addition** because each field is associative; `{sum: 0, count: 0}` is the identity element. With floating-point `number` values, rounding errors still need consideration as discussed later.

The general principle: **do not keep only the finalized result if that result lacks information required for merging**. Find a summary structure with sufficient information, merge summaries first, and only then convert to the display value.

Examples following the same principle:

| Metric to compute | Mergeable local state | Finalization step |
| --- | --- | --- |
| `SUM` | Sum | Use directly |
| `COUNT` | Element count | Use directly |
| `AVG` | Pair `(sum, count)` | `sum / count` when `count > 0` |
| `MIN` / `MAX` | Extreme value and empty-case convention | Return extremum or no result |
| Exact `COUNT DISTINCT` | Set of distinct values | Take set size after union |
| Ordered list | String or list concatenated in order | Output list |

For `COUNT DISTINCT`, storing the entire set can use substantial memory. For metrics like **exact median**, retaining only per-group medians is insufficient; sometimes far more information must be carried, or approximations with dedicated guarantees accepted. Not every metric has a small, cheap mergeable summary.

## 7. What About Interactions Across Group Boundaries?

An aggregation **cannot be naively split** if the result depends on adjacent elements on either side of a boundary. Example: counting how many times state changes in an event sequence:

```text
A, A, B, B, A
      ^     ^
  change 1 and change 2
```

If we split `[A, A, B]` and `[B, A]` and merely add per-group changes, we must inspect the pair **end of left group — start of right group**. If they differ, add one more change.

We design a summary storing **first element, last element, element count, and number of state changes**:

```ts
type Segment = Readonly<{
  length: number;
  first: string | null;
  last: string | null;
  changes: number;
}>;

const emptySegment: Segment = {
  length: 0,
  first: null,
  last: null,
  changes: 0,
};

function summarizeSegment(events: readonly string[]): Segment {
  let changes = 0;

  for (let i = 1; i < events.length; i++) {
    if (events[i] !== events[i - 1]) {
      changes += 1;
    }
  }

  return {
    length: events.length,
    first: events.length === 0 ? null : events[0],
    last: events.length === 0 ? null : events[events.length - 1],
    changes,
  };
}

function combineSegments(a: Segment, b: Segment): Segment {
  if (a.length === 0) return b;
  if (b.length === 0) return a;

  return {
    length: a.length + b.length,
    first: a.first,
    last: b.last,
    changes: a.changes + b.changes + Number(a.last !== b.first),
  };
}

const segments = [
  summarizeSegment(["A", "A", "B"]),
  summarizeSegment(["B", "A"]),
];

const whole = segments.reduce(combineSegments, emptySegment);
// { length: 5, first: "A", last: "A", changes: 2 }
```

`combineSegments` yields the accurate summary for **concatenating two consecutive event sequences**. Because sequence concatenation is associative and the summary stores enough information, merging summaries under any **order-preserving parenthesization** describes the same sequence. However, **reversing group order can change the result**; this merge is non-commutative.

This is a key lesson: **a computation depending on neighbors can still be partitioned if the intermediate data is designed appropriately**. You must verify that summary merging preserves the problem's semantics.

## 8. Conditions to Check Before Parallel Execution

An aggregation can be meaningfully partitioned when the following conditions hold:

1. **Clear partitioning rules.** The entire input is covered completely, and each record is counted the intended number of times. For ordered partitions, segments have a well-defined merge order.
2. **Closure over the summary type.** Merging two summary states yields another valid summary state ready for further merging.
3. **Associativity and a proper identity element.** Different reduction trees must produce equivalent results according to the problem's criteria.
4. **Preserve order when non-commutative.** Associativity allows regrouping, not permuting data.
5. **Summaries retain sufficient information.** Cross-boundary dependencies must be captured in the merge rule, as in the state-change count example.
6. **Independent local computation and side-effect management.** Avoid callbacks relying on mutable global variables, log ordering, or external service calls to determine results.
7. **Acceptable rounding and platform error behavior.** For machine floats, overflows, exceptions, or invalid records, specify expected outcomes before partitioning work.
8. **Performance gains outweigh split/merge overhead.** Spawning tasks, copying data, network transfer, synchronization, and storing intermediate results all have costs.

### A Reduction Tree and Parallel Execution

```mermaid
flowchart TB
  A["Ordered data sequence"] --> B["Split into segments"]
  B --> C["Fold group 1"]
  B --> D["Fold group 2"]
  B --> E["Fold group 3"]
  B --> F["Fold group 4"]
  C --> G["Merge 1 + 2"]
  D --> G
  E --> H["Merge 3 + 4"]
  F --> H
  G --> I["Merge summaries"]
  H --> I
  I --> J["Finalize result"]
```

The diagram depicts **the structure of the work**, not an automatic guarantee of parallel execution. Standard `Array.reduce` runs synchronously and sequentially. To execute across multiple CPUs or machines, the program needs a runtime or scheduling system such as workers, data pipelines, or distributed processing frameworks.

Given `n` elements and `p` independent partitions of similar cost, total aggregation work usually remains `O(n)`; under ideal conditions, local computation time can shrink with available resources and balanced tree merge depth is roughly `O(log p)`. Actual runtime also depends on data skew, data transfer, task creation overhead, and CPU capacity.

### Difference Between "Mathematically Correct" and "Correct on a Machine"

Mathematical real addition is associative; JavaScript `number` addition uses IEEE 754 floating-point arithmetic, where rounding can cause:

```ts
const a = 1e16;
const b = -1e16;
const c = 1;

const left = (a + b) + c; // 1
const right = a + (b + c); // 0
```

Consequently, two different reduction trees can yield **bitwise different results**. Depending on requirements, you can:

- Accept rounding tolerances within a defined threshold and document how to test them.
- Use exact integers when the domain allows; in JavaScript, respect `Number.MAX_SAFE_INTEGER` or use `bigint` where appropriate.
- Enforce a fixed merge order to increase reproducibility.
- Use numerically stable summation algorithms or exact decimal types when needed, and re-evaluate the combiner's properties.

You cannot test a few arithmetic examples and conclude a `number` combiner is strictly associative across all values.

## 9. Side Effects, Failures, and Duplicate Processing

Suppose a fold callback logs messages, mutates shared variables, or calls an API:

```ts
let processed = 0;

function countWithSideEffect(
  total: number,
  value: number,
): number {
  processed += 1; // Side effect depends on invocation count
  return total + value;
}
```

The summation part looks like associative addition, yet `processed` is external state. When splitting chunks, retrying failed chunks, or changing merge strategies, the total value and side-effect count may no longer align as expected. Separate **pure transformations** from **I/O operations**, placing side effects at boundaries with dedicated controls.

Another condition in distributed systems is that **records or partial results may be redelivered**. Aggregation by addition is not idempotent:

```ts
const firstPartial = 120;
const secondPartial = 80;

const expected = firstPartial + secondPartial;             // 200
const duplicated = firstPartial + firstPartial + secondPartial; // 320
```

Associativity does not guarantee correctness when the same partial result is applied twice. Reliable aggregation requires policies such as system-defined exactly-once processing, deduplication via unique identifiers, or designing combiners suited to redelivery mechanisms. **Do not equate associativity with idempotence.**

If a chunk fails, whether it can be recomputed safely depends on stable input data, pure computations, and how the system manages merged results. Exception ordering can also shift under concurrent execution; define a failure strategy if this impacts business semantics.

## 10. Process for Designing a Partitionable Aggregation

Proceed step by step:

**Step 1 — Define the result and data domain.** Example: valid total order revenue, data may be empty, all amounts are non-negative integers, maximum order counts and totals are bounded.

**Step 2 — Choose the aggregation state.** Sum is a number; average needs `{sum, count}`; state transitions need first/last elements too.

**Step 3 — Determine the identity element and combiner.** Check both `combine(empty, x)` and `combine(x, empty)`.

**Step 4 — Prove or systematically check associativity.** Ensure the combiner truly represents the same data concatenation operation. Do not rely solely on naming it `merge` or `reduce`.

**Step 5 — Define ordering rules.** If associative but not commutative, preserve segment order and element order within each segment.

**Step 6 — Check boundaries, arithmetic, and side effects.** Check for cross-group dependencies, rounding, overflow, external writes, or retry handling on failure.

**Step 7 — Measure performance.** Before adding workers, measure merging and transport overhead; for small datasets, a simple sequential `reduce` can be faster and easier to reason about.

### Checking Laws by Example

For `combineStats`, we can write checks:

```ts
const a: Stats = { sum: 10, count: 1 };
const b: Stats = { sum: 20, count: 2 };
const c: Stats = { sum: 30, count: 3 };

const left = combineStats(combineStats(a, b), c);
const right = combineStats(a, combineStats(b, c));

console.log(left.sum === right.sum && left.count === right.count);
// true for this small data

const sameAsA = combineStats(emptyStats, a);
console.log(sameAsA.sum === a.sum && sameAsA.count === a.count);
// true
```

Checking a few values only verifies **specific examples**. Confidence can be increased with *property-based testing* across many triples, especially including empty groups, negative values, large values, duplicates, floating-point values near limits, or boundary cases. Mathematical proof remains necessary when a system requires exact results across all permitted inputs.

## 11. Applied Exercises

### Exercise 1 — Distinguish Associativity and Commutativity

Given group results `"X"`, `"Y"`, `"Z"` merged via string concatenation:

1. Compare `("X" + "Y") + "Z"` and `"X" + ("Y" + "Z")`.
2. Compare `"X" + "Y"` and `"Y" + "X"`.
3. Can groups be merged in arbitrary completion order?

**Answer hints:** Both groupings in Question 1 yield `"XYZ"`; Question 2 gives `"XY"` and `"YX"`; Question 3 is no if order is part of the output requirement.

### Exercise 2 — Find Identity Elements

Determine the identity element for integer multiplication, list concatenation, and set union. Explain the role of the identity element when a partition contains no data.

**Answer hints:** `1`, empty list `[]`, and empty set, respectively. Merging an empty partition's result leaves other partitions unchanged.

### Exercise 3 — Aggregating Average Scores

One partition has `sum = 180, count = 4`; another has `sum = 90, count = 2`. Compute the global average using a mergeable state. Why can we not assume "averaging the averages" works in general?

**Answer hints:** `sum = 270`, `count = 6`, average is `45`. Averaging group averages only works coincidentally when partitions have matching weights; with differing group sizes, sum and count are needed.

### Exercise 4 — Boundary Data

Given `["A", "B", "B", "C", "C"]` split into `["A", "B"]` and `["B", "C", "C"]`, compute the number of state changes using `summarizeSegment` and `combineSegments`, and explain the role of `first` and `last`.

**Answer hints:** Left group has 1 change, right group has 1 change, boundary pair `"B"`–`"B"` adds 0. Total is `2`. `first` and `last` enable checking the pair spanning two groups; without them, boundary adjustments cannot be determined from isolated counters.

### Exercise 5 — System Reprocessing a Group

A service already added revenue from chunk `C1`, then receives the same `C1` result again due to redelivery. Can associativity of addition be cited to claim the total stays correct? What must be added?

**Answer hints:** No. Addition is not idempotent; we need tracking of applied chunks or deduplication by identifier, along with result acknowledgment and failure recovery policies.

## 12. Key Takeaways

**Associativity permits changing grouping; commutativity permits changing order.** To safely partition an aggregation, you need a **mergeable intermediate state**, a **proper identity element**, and rules preserving the semantics of the original data. Fold expresses aggregation; it only becomes a sound basis for distributed or parallel processing when those conditions actually hold. In practice, also check floating-point errors, cross-boundary dependencies, side effects, duplicate processing, and operational overhead before deploying.
