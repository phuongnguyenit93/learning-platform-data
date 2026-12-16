# Expressing Counting, Summing, Extrema, and Grouping with Folds

## 1. From Accumulation Loops to Folds

In Functional Programming, a **fold** is a way to turn a sequence of values into **a single accumulated result** by repeatedly applying the same rule. That result can be a count, total amount, maximum element, summary table, grouped list, or a complex data structure.

Consider summing money with a loop:

```ts
let totalVnd = 0;

for (const line of lines) {
  totalVnd += line.amountVnd;
}
```

We need to know the initial state is `0`, the update rule is `totalVnd + line.amountVnd`, and after traversing all items, `totalVnd` holds the result. **Fold expresses that exact model**: an initial value, an accumulation rule, and the data to traverse.

In JavaScript/TypeScript, `Array.prototype.reduce` is one way to perform a **left fold** (folding from left to right):

```ts
const totalVnd = lines.reduce(
  (accumulator, line) => accumulator + line.amountVnd,
  0,
);
```

Reading a fold in terms of four components:

| Component | In the example | Meaning |
| --- | --- | --- |
| Input data | `lines` | Sequence of elements to traverse |
| Initial value (*seed*) | `0` | Result before reading any element |
| Accumulation function (*step/reducer*) | `(acc, line) => acc + line.amountVnd` | Takes the result so far and the new element, returning the next result |
| Result | `totalVnd` | State after consuming the entire sequence |

With element type `A` and accumulator state type `B`, the model is:

```text
foldLeft : (sequence of A, initial B, function (B, A) -> B) -> B

acc₀ = seed
acc₁ = step(acc₀, item₁)
acc₂ = step(acc₁, item₂)
...
accₙ = step(accₙ₋₁, itemₙ)
```

In JavaScript's `reduce`, the callback can also receive the index and source array, but the two important parameters for reasoning are the **accumulator** and the **current element**. Their types **do not have to match**: we can fold a sequence of objects into a number, a `Map`, or a statistics object.

### Data Used Throughout This Lesson

We assume each transaction line already has a subtotal in **integer VND**. Inputs have been validated so quantities and amounts are non-negative integers, and totals do not exceed JavaScript's safe integer limit.

```ts
type Line = Readonly<{
  orderId: string;
  category: string;
  quantity: number;
  amountVnd: number;
}>;

const lines: ReadonlyArray<Line> = [
  { orderId: "O-01", category: "book",       quantity: 2, amountVnd: 240_000 },
  { orderId: "O-02", category: "stationery", quantity: 3, amountVnd: 45_000 },
  { orderId: "O-03", category: "book",       quantity: 1, amountVnd: 125_000 },
  { orderId: "O-04", category: "gift",       quantity: 0, amountVnd: 0 },
];
```

The last line has `quantity = 0` to illustrate the difference between **counting lines** and **counting active lines**. This is a data convention for the example, not a mandatory rule for every system.

## 2. Counting with Fold: Defining Exactly What Is Counted

Counting all elements in an array is a simple task:

```ts
const lineCount = lines.reduce(
  (count, _line) => count + 1,
  0,
);
// 4
```

If the data is already an array and you only want the element count, `lines.length` is clearer and more direct. Fold is useful when **the counting condition is complex**, the data is a stream, or we want to combine counting with other statistics.

Counting lines with positive quantity:

```ts
const activeLineCount = lines.reduce(
  (count, line) => count + (line.quantity > 0 ? 1 : 0),
  0,
);
// 3
```

Counting **total product units** is summing quantities, not counting lines:

```ts
const totalQuantity = lines.reduce(
  (quantity, line) => quantity + line.quantity,
  0,
);
// 2 + 3 + 1 + 0 = 6
```

The three numbers `4`, `3`, and `6` are all correct, yet they answer **three different questions**. When designing a reducer, name state variables after business semantics: `lineCount`, `activeLineCount`, `totalQuantity`; avoid naming everything `count` when multiple definitions exist.

### Accumulator Invariant When Counting

After processing `k` elements, `activeLineCount` must equal the number of elements with `quantity > 0` among the **first k elements**. This is a *loop invariant* expressed in fold terms. It helps prove correctness:

1. Before the first element (`k = 0`), the number of matching lines is `0`.
2. When encountering a valid line, add `1`; otherwise, add `0`.
3. After the last element, the count is accurate for the entire sequence.

**Self-practice:** Count lines in the `"book"` category and lines with `amountVnd >= 100_000`. Each count must define its condition and initial value clearly.

## 3. Summing: Choosing the Quantity and Identity Value

For addition, `0` is the natural initial value because `0 + x = x`:

```ts
const amountSumVnd = lines.reduce(
  (sum, line) => sum + line.amountVnd,
  0,
);
// 410_000
```

Multiple sums can be combined in a **single pass** using an object accumulator:

```ts
type BasicTotals = Readonly<{
  lineCount: number;
  totalQuantity: number;
  amountVnd: number;
}>;

const totals = lines.reduce<BasicTotals>(
  (acc, line) => ({
    lineCount: acc.lineCount + 1,
    totalQuantity: acc.totalQuantity + line.quantity,
    amountVnd: acc.amountVnd + line.amountVnd,
  }),
  { lineCount: 0, totalQuantity: 0, amountVnd: 0 },
);
// { lineCount: 4, totalQuantity: 6, amountVnd: 410000 }
```

Each step **returns a new state object** without mutating `acc` or the input line. We combined three small reducers into one larger reducer whose state has three fields.

Do not treat `sum` as a default suitable for every problem:

- **Product** has identity element `1`, not `0`.
- **List concatenation** uses an empty list as its identity element.
- **String concatenation** uses an empty string as its identity element.
- **Average** requires storing both **sum** and **count**, then dividing after the fold finishes.

Example computing average amount per line:

```ts
type AverageState = Readonly<{ count: number; sumVnd: number }>;

const averageState = lines.reduce<AverageState>(
  (state, line) => ({
    count: state.count + 1,
    sumVnd: state.sumVnd + line.amountVnd,
  }),
  { count: 0, sumVnd: 0 },
);

const averageVnd =
  averageState.count === 0
    ? undefined
    : averageState.sumVnd / averageState.count;
// 102_500, including the 0 VND line
```

Note: the average from `sum / count` is not necessarily an integer; if used for monetary calculations, a rounding rule must be specified. **An average of averages** is also incorrect when two groups have different sizes; instead, add each group's sum and count before dividing.

## 4. Finding Extrema: Handling Empty Data and Ties

Finding the maximum differs from summing in one crucial way: **an empty list has no maximum element**. If you pick `0` as an initial maximum, you might return a result that does not exist in the input; this is wrong when searching for a specific record or when data can contain negative numbers.

Use `undefined` to represent "no candidate yet":

```ts
const largestLine = lines.reduce<Line | undefined>(
  (best, line) =>
    best === undefined || line.amountVnd > best.amountVnd
      ? line
      : best,
  undefined,
);
// O-01, amountVnd = 240_000
```

How to read the reducer:

- When there is no candidate yet, the first element becomes the candidate.
- Once there is a candidate, replace it when a new element is **strictly greater**.
- If two elements tie, keep the one encountered **earlier** because the comparison uses `>`.

Similarly, finding the minimum:

```ts
const smallestLine = lines.reduce<Line | undefined>(
  (best, line) =>
    best === undefined || line.amountVnd < best.amountVnd
      ? line
      : best,
  undefined,
);
// O-04, amountVnd = 0
```

If business logic only considers active lines, bring that condition into the problem:

```ts
const smallestActiveLine = lines
  .filter((line) => line.quantity > 0)
  .reduce<Line | undefined>(
    (best, line) =>
      best === undefined || line.amountVnd < best.amountVnd
        ? line
        : best,
    undefined,
  );
// O-02, amountVnd = 45_000
```

Filtering first then reducing is very readable, though it creates an intermediate array. That array can be avoided with a conditional reducer when processing large datasets. Both have `O(n)` time complexity.

### A General Function for Finding Extrema

We can abstract using a **higher-order function** accepting a rule for "the new candidate is better than the current one":

```ts
function bestBy<T>(
  items: ReadonlyArray<T>,
  isBetter: (candidate: T, current: T) => boolean,
): T | undefined {
  return items.reduce<T | undefined>(
    (best, item) =>
      best === undefined || isBetter(item, best) ? item : best,
    undefined,
  );
}

const mostExpensive = bestBy(
  lines,
  (candidate, current) => candidate.amountVnd > current.amountVnd,
);

const leastExpensive = bestBy(
  lines,
  (candidate, current) => candidate.amountVnd < current.amountVnd,
);
```

This snippet demonstrates behavioral composition: the fold manages state while the callback decides the criterion. If policy requires breaking ties by `orderId` or timestamp, write the tie-break rule **explicitly and consistently**. Do not implicitly rely on input order if data might be processed in parallel or reordered.

**Self-practice:** Find the line with the largest `quantity`; when two lines tie, pick the one with the lexicographically smaller `orderId`. Return `undefined` for an empty list.

## 5. Grouping: The Accumulator Does Not Have to Be a Number

**Grouping** partitions input into collections by key. Each line can be placed under its `category` group, and then each group can be summed or further processed.

One result could look like:

```text
book       -> [O-01, O-03]
stationery -> [O-02]
gift       -> [O-04]
```

If using `Map<string, Line[]>`, the reducer must retrieve the current group, append the new line, and update the corresponding key. A version that **leaves previous accumulators unchanged** looks like this:

```ts
function groupByCategory(
  input: ReadonlyArray<Line>,
): ReadonlyMap<string, ReadonlyArray<Line>> {
  return input.reduce<ReadonlyMap<string, ReadonlyArray<Line>>>(
    (groups, line) => {
      const next = new Map(groups);
      const previousItems = groups.get(line.category) ?? [];
      next.set(line.category, [...previousItems, line]);
      return next;
    },
    new Map<string, ReadonlyArray<Line>>(),
  );
}

const groups = groupByCategory(lines);
// groups.get("book") has O-01 and O-03
// groups.get("missing") === undefined
```

Each step creates a new `Map` and a new array for the updated group; the accumulated result before that step is untouched. `ReadonlyMap` and `ReadonlyArray` express **read-only intent during type checking**, but TypeScript does not make `Map` and objects immutable at runtime.

If we do not need to keep all lines in each group, we can **group directly into statistics** to save memory:

```ts
type CategoryStats = Readonly<{
  lineCount: number;
  amountVnd: number;
}>;

function summarizeCategories(
  input: ReadonlyArray<Line>,
): ReadonlyMap<string, CategoryStats> {
  return input.reduce<ReadonlyMap<string, CategoryStats>>(
    (groups, line) => {
      const previous = groups.get(line.category) ?? {
        lineCount: 0,
        amountVnd: 0,
      };

      const next = new Map(groups);
      next.set(line.category, {
        lineCount: previous.lineCount + 1,
        amountVnd: previous.amountVnd + line.amountVnd,
      });
      return next;
    },
    new Map<string, CategoryStats>(),
  );
}

const categoryStats = summarizeCategories(lines);
// book       -> { lineCount: 2, amountVnd: 365000 }
// stationery -> { lineCount: 1, amountVnd: 45000 }
// gift       -> { lineCount: 1, amountVnd: 0 }
```

When computing grouped statistics, define the **key** and **metrics** independently. For instance, `lineCount` means the number of lines in the group, not necessarily the sum of `quantity` in the group. To count product units per group, accumulate `totalQuantity` using `line.quantity`.

### Perspective on Performance and Local Mutation

The two versions using `new Map(groups)` above are easy to reason about because every state is preserved, yet copying the entire key table at each step has a cost. With `n` lines and `k` groups, copying the `Map` can take up to `O(nk)` operations; copying group arrays also incurs costs depending on each group's size, worst-case `O(n²)` when every line falls into the same group.

If large data volumes must be handled, we can use **controlled local mutation** inside the function:

```ts
function summarizeCategoriesFast(
  input: ReadonlyArray<Line>,
): ReadonlyMap<string, CategoryStats> {
  const result = input.reduce<Map<string, CategoryStats>>(
    (groups, line) => {
      const prev = groups.get(line.category) ?? {
        lineCount: 0,
        amountVnd: 0,
      };

      groups.set(line.category, {
        lineCount: prev.lineCount + 1,
        amountVnd: prev.amountVnd + line.amountVnd,
      });
      return groups;
    },
    new Map<string, CategoryStats>(),
  );

  return result;
}
```

This reducer **mutates its accumulator**, so each individual callback is impure. Even so, the `Map` is created fresh inside the call and neither source data nor externally shared state is modified. Under those assumptions, the whole function returns equivalent data for the same input; typical `Map` performance usually brings grouped summarization down to `O(n)` time and `O(k)` extra space. `ReadonlyMap` only protects at the type level; if runtime immutability guarantees are needed, control exposure of mutable objects or provide a non-mutating interface.

These two versions serve **two different design requirements**. Choosing between them depends on state transparency, actual load, and the application's immutability contract. Do not conclude "if it uses `reduce`, it must be pure": purity depends on **callback behavior**, not the API name.

`Map` also avoids pitfalls with special keys like `"__proto__"` when using plain objects as grouping tables. If you choose `Record<string, ...>`, proactively handle keys and prototype behavior according to your data characteristics.

**Self-practice:** Build per-`category` statistics containing `lineCount`, `totalQuantity`, and `amountVnd`. For `book`, the result must have `lineCount = 2`, `totalQuantity = 3`, and `amountVnd = 365_000`.

## 6. Combining Multiple Statistics in a Single Fold

We already know how to count, sum, and find the maximum element. A report often needs **all results at once**. Instead of running multiple `reduce` calls, we use a "summary" as the accumulator:

```ts
type Summary = Readonly<{
  lineCount: number;
  activeLineCount: number;
  totalQuantity: number;
  amountVnd: number;
  maxLine: Line | undefined;
}>;

const initial: Summary = {
  lineCount: 0,
  activeLineCount: 0,
  totalQuantity: 0,
  amountVnd: 0,
  maxLine: undefined,
};

function addLine(acc: Summary, line: Line): Summary {
  const nextMax =
    acc.maxLine === undefined ||
    line.amountVnd > acc.maxLine.amountVnd
      ? line
      : acc.maxLine;

  return {
    lineCount: acc.lineCount + 1,
    activeLineCount: acc.activeLineCount + (line.quantity > 0 ? 1 : 0),
    totalQuantity: acc.totalQuantity + line.quantity,
    amountVnd: acc.amountVnd + line.amountVnd,
    maxLine: nextMax,
  };
}

const summary = lines.reduce(addLine, initial);
// lineCount: 4
// activeLineCount: 3
// totalQuantity: 6
// amountVnd: 410000
// maxLine: O-01
```

`addLine` is a **pure function** on validated data: given the same `acc` and `line`, it returns the same result without mutating parameters. In an application, this step can be tested directly without setting up a network, database, or clock.

On the flip side, a huge accumulator becomes hard to read if unrelated policies are mixed together. Give each field meaningful names, split out small update helpers when needed, and keep calculations consistent. Single-pass aggregation is only beneficial when the metrics genuinely belong to the same report or data stream.

### Interpreting via Fold Invariants

After processing `k` lines, `summary` must equal the statistics computed on **exactly the first k lines**. This can be stated per field:

- `lineCount` is the number of lines read.
- `activeLineCount` is the number of lines read with positive quantity.
- `totalQuantity` is the sum of quantities across the lines read.
- `amountVnd` is the sum of amounts across the lines read.
- `maxLine` is a line with the largest amount among those read, or `undefined` if none have been read; on ties, the earliest seen line is kept.

These invariants serve as the "contract" for designing and evaluating the reducer.

## 7. Why Does the Initial Value Matter?

The `initialValue` parameter defines the result on an empty sequence and the desired result type.

```ts
const empty: ReadonlyArray<Line> = [];

const count = empty.reduce((acc) => acc + 1, 0);
// 0

const sum = empty.reduce((acc, line) => acc + line.amountVnd, 0);
// 0

const max = empty.reduce<Line | undefined>(
  (best, line) =>
    best === undefined || line.amountVnd > best.amountVnd ? line : best,
  undefined,
);
// undefined
```

Calling `[].reduce(step)` **without an initial value** causes JavaScript to throw a `TypeError`. On a non-empty array without a seed, `reduce` takes the first element as the accumulator and starts invoking the callback from the second element; this choice easily makes types and empty cases hard to control. In learning and production code, **passing an explicit seed** usually yields a clearer contract.

Rules for choosing a seed:

| Goal | Suitable seed | Result on empty sequence |
| --- | --- | --- |
| Counting | `0` | `0` |
| Summing | `0` | `0` |
| Product | `1` | `1` |
| String concatenation | `""` | `""` |
| Collecting into an array | `[]` | `[]` |
| Grouping | `new Map()` | Empty Map |
| Finding an extreme record | `undefined` | No record |
| Average | `{ count: 0, sum: 0 }` | Undefined when count is 0 |

Choosing a seed is a **semantic decision**, not just syntax compliance.

## 8. Left Fold, Right Fold, and Associativity

`reduce` traverses an array from left to right. `reduceRight` traverses from right to left. With integer addition in safe bounds, the sum does not change; with subtraction or order-sensitive structural assembly, results can differ:

```ts
const values = [1, 2, 3];

const left = values.reduce((acc, value) => acc - value, 0);
// ((0 - 1) - 2) - 3 = -6

const right = values.reduceRight((acc, value) => value - acc, 0);
// 1 - (2 - (3 - 0)) = 2
```

This shows that **order and operator grouping** matter. In theoretical terminology, a merging operation has **associativity** when:

```text
combine(combine(a, b), c) = combine(a, combine(b, c))
```

Adding an **identity element**—such as `0` for addition—yields a structure called a **monoid**. This mindset is very helpful for designing folds that can merge partial results:

```ts
type PartialTotals = Readonly<{
  lineCount: number;
  amountVnd: number;
}>;

const emptyTotals: PartialTotals = {
  lineCount: 0,
  amountVnd: 0,
};

function mergeTotals(
  left: PartialTotals,
  right: PartialTotals,
): PartialTotals {
  return {
    lineCount: left.lineCount + right.lineCount,
    amountVnd: left.amountVnd + right.amountVnd,
  };
}
```

If each data batch is summarized into `PartialTotals`, batches can be merged using `mergeTotals`. This merge is valid in an integer model as long as **safe integer bounds are not exceeded**. Conversely, subtraction is not associative and cannot be arbitrarily batched and merged. Machine floating-point numbers also suffer from rounding issues: `number` addition does not guarantee bitwise associativity even though mathematical addition is associative.

**Extrema** can be merged across batches if criteria and tie-breaking rules agree. If you need "the first occurring element in the entire sequence," batch merging must preserve **source order**; you cannot process in arbitrary order and expect the first-occurrence rule to hold.

### Where Do Fold, Functor, and Monad Fit in This Problem?

These concepts coexist in functional programming while doing different jobs:

- `map` (Functor intuition) **transforms each value** inside a structure: from `Line[]` to `number[]` while remaining an array.
- `flatMap` chains transformations whose results are nested structures: from each order to multiple order lines, then flattening one level.
- `fold/reduce` **collapses the entire structure** into a single accumulated value, such as a number, an optional result, or a grouped map.

For example, `lines.map(line => line.amountVnd)` produces an array of numbers, and `reduce` sums them. Those two steps can be fused into `lines.reduce((sum, line) => sum + line.amountVnd, 0)` to avoid an intermediate array. This is an expressive and performance decision; it does not alter the concept of side effects.

## 9. From Arrays to Data Streams and Application Design

Folding is not limited to arrays. Conceptually, we only need a source producing elements sequentially and an accumulation rule. TypeScript can express this via `Iterable<T>`:

```ts
function foldIterable<A, B>(
  source: Iterable<A>,
  seed: B,
  step: (acc: B, item: A) => B,
): B {
  let acc = seed;
  for (const item of source) {
    acc = step(acc, item);
  }
  return acc;
}

function* prices(): Generator<number> {
  yield 100_000;
  yield 25_000;
  yield 50_000;
}

const priceTotal = foldIterable(prices(), 0, (sum, value) => sum + value);
// 175_000
```

`foldIterable` consumes the source when called. A generator produces elements on demand, yet **folding the whole sequence** remains a *terminal* operation requiring a complete read of finite input to return a result. On an infinite stream, a fold for a final sum will not terminate unless there is a stopping condition or an explicit stream-cutting mechanism.

If data arrives asynchronously from an API or stream, the same idea applies with `AsyncIterable` and `for await...of`, though I/O reading should be managed at the application boundary. Reducer functions computing business rules should avoid reading global state, sending requests, or logging on every element. That makes them easy to replay on fixed data and unit-test rule by rule.

### Choosing the Right Tool for Data and Requirements

| Problem | Appropriate expression | Notes |
| --- | --- | --- |
| Count all elements of an array | `array.length` | Most direct |
| Count conditionally | `reduce` or `filter(...).length` | Single pass or readability first |
| Sum | `reduce(..., 0)` | Validate numeric type and bounds |
| Find min/max | `reduce` with `undefined` | Tie-break rule and empty data |
| Group keeping all elements | `reduce` into `Map<K, T[]>` | Memory grows with element count |
| Group statistics by key | `reduce` into `Map<K, Stats>` | Only per-group state needed |
| Aggregate multiple metrics | `reduce` into one `Summary` | Keep reducer meaningfully scoped |
| Long or on-demand data | Fold over `Iterable` | Fold still consumes data to produce result |
| Performance-sensitive loops | `for...of` or local updates | Benchmark to choose structure |

You can view `reduce` as the mechanism **organizing accumulation**, while statistics objects, billing rules, and comparisons are the **business logic**. Functional style shines brightest when making that business logic clear, testable, and safe from uncontrolled side effects.

## 10. Comprehensive Practice: Category Revenue Report

**Requirement:** Given input `lines`, produce a report containing total line count, active line count, total quantity, total amount, highest-amount line, and per-category statistics. The input must remain unmodified after computation.

A pragmatic design can use two small folds with clear responsibilities:

```ts
const overall = lines.reduce(addLine, initial);
const byCategory = summarizeCategories(lines);

const report = {
  overall,
  byCategory,
};
```

Verify against sample data:

| Metric | Expected value |
| --- | --- |
| Line count | `4` |
| Active lines | `3` |
| Total quantity | `6` |
| Total amount | `410_000 VND` |
| Highest-amount line | `O-01` (`240_000 VND`) |
| `book` group | `2` lines, `365_000 VND` |
| `stationery` group | `1` line, `45_000 VND` |
| `gift` group | `1` line, `0 VND` |

To test your understanding more deeply, try varying the input data one case at a time:

1. **Empty array:** Sums and counts become `0`, extrema are `undefined`, grouped table is empty; no error occurs.
2. **Two lines tied at maximum:** The current `>` rule retains the earlier line; make the criterion explicit if another tie-breaker is wanted.
3. **One category with many lines:** Compare the number of copies made using `new Map(groups)` versus the locally mutating version.
4. **Reordering lines:** Sums, counts, and per-group totals stay unchanged; order of lines inside groups can change, and ties for extrema may pick another line.
5. **Invalid lines:** Decide where to report errors if `quantity` is negative, `amountVnd` is non-integer, or totals exceed safe bounds. Do not let the reducer silently mask bad data.
6. **Adding an average metric:** Compute average revenue per **active line**, distinguishing it from average across all lines, and handle the case where there are zero active lines.

### Comprehension Check Questions

- Why does `reduce` need a seed, and what seed makes sense when finding a maximum **record**?
- What is the difference between "counting lines," "counting lines matching a condition," and "summing quantities"?
- How do accumulator invariants help prove a reducer is correct?
- Why does creating a new `Map` and new arrays at each step preserve old state, yet potentially become resource-intensive?
- When a reducer mutates a local accumulator, what conditions are required so the **overall function** remains predictable and does not mutate input data?
- Why are `{ sum, count }` statistics suitable for merging averages across batches, whereas averaging batch averages directly can be wrong?
- What condition allows merging fold results from multiple data partitions without altering semantics?

Once you can answer and implement these cases yourself, you have grasped how to view **counting, summing, extrema, and grouping as variations of a single fold**. This lays the groundwork for moving from small lists to designing data aggregation pipelines: representing state clearly, defining combining rules, handling empty cases, and placing side effects at proper boundaries.
