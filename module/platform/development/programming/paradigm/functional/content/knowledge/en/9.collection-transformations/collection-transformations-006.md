# Selecting, Dropping, and Splitting Sequences by Count or Condition

## Learning Objectives

When building applications, we frequently need to **take the first N elements**, **drop K elements**, **take consecutive elements while a condition holds**, or **split a sequence at a business boundary**. At first glance these resemble `filter`, yet they differ crucially in **ordering, stopping criteria, and how much data is traversed**.

For example, from `[2, 4, 7, 8, 10]`, filtering all even numbers gives `[2, 4, 8, 10]`, whereas **taking the leading consecutive even prefix** gives only `[2, 4]`. One operation asks "which elements anywhere are valid?"; the other asks "how many consecutive elements at the start are valid?" Choosing the wrong one changes business semantics even though both accept a predicate.

This lesson belongs to the **Collection Transformations** chapter of the **FUNCTIONAL_PROGRAMMING** module. Its concepts connect to pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, and reasoning about side effects. Furthermore, error modeling and data boundaries connect to `Result`, `Option`, and trade-offs between declarative style and execution efficiency. Here, "collection" in the chapter title means a **sequence**: ordered and potentially containing duplicates, **not an unordered mathematical set**.

After this lesson, you can:

1. Clearly distinguish **`take`, `drop`, `takeWhile`, `dropWhile`, `filter`, and `partition`**.
2. Understand element count and predicate condition as **two distinct boundary kinds**.
3. Implement `take`/`drop` and `splitAt` with well-defined semantics for `0`, empty sequences, counts exceeding length, and invalid arguments.
4. Implement `takeWhile`/`dropWhile` and `span`, understanding the split point as the **first time the predicate returns `false`**.
5. Explain the law `take(n, xs) ++ drop(n, xs) = xs` when `n` is valid and order is preserved.
6. Use `slice` without confusing it with `splice`, and avoid mutating inputs accidentally.
7. Split sequences into fixed-size `chunk`s, **sliding windows**, or delimiter-separated segments.
8. Distinguish **eager `Array`s** from **lazy `Iterable`/generators**, especially on long or infinite streams.
9. Recognize limits of **one-shot iterators**, I/O sources, and side-effecting callbacks.
10. Weigh creating intermediate arrays against single-pass boundary computation and **early termination**.
11. Write algebraic laws and property tests for slicing, splitting, rejoining, order preservation, and input preservation.
12. Complete a TypeScript ES2020 program demonstrating combinations on finite arrays and lazy generators.

> **Illustration language:** TypeScript with `strict: true`, running on JavaScript ES2020 or newer with no third-party FP libraries. The `take`/`drop` functions in the examples are **custom helpers we implement**, not built-in methods on `Array.prototype` across all JS runtimes. Test helpers explicitly enforce non-negative safe integers; do not conflate that contract with how `Array.slice` interprets negative indices.

## 1. Ordered Sequences: Collections as Sequences, Not Sets

An `Array<T>` or `Iterable<T>` can hold:

- Elements in a **defined order** when the source has an ordering contract.
- **Duplicate** values, such as `[1, 1, 2]`.
- Elements with equal values yet distinct identities.
- On `Iterable`, sources that are **finite, infinite, single-pass, or lazily generated on demand**.

```ts
const sequence = [1, 1, 2, 3];
const uniqueSet = new Set(sequence);

console.log(sequence);               // [1, 1, 2, 3]
console.log([...uniqueSet]);         // [1, 2, 3]
```

`take(3, sequence)` must mean **taking the first three positions** `[1, 1, 2]`, not taking three distinct values. Converting data into a `Set` first alters quantity semantics.

### 1.1. Why Care About Ordering?

Given a transaction log:

```text
[txA, txB, txC, txD, txE]
```

"Take the first three transactions" has stable meaning only if source order is **defined**. If a database query lacks `ORDER BY`, calling `take(3)` at the application layer can pick three different records across runs.

### 1.2. Prefix/Suffix Split Model

A sequence `xs` of length `m` and a non-negative `n` split at boundary:

\[
k=\min(n,m).
\]

Then:

\[
take(n,xs)=xs[0..k)
\]

\[
drop(n,xs)=xs[k..m).
\]

Notation `[a..b)` denotes a half-open range **including `a` and excluding `b`**.

## 2. Four Distinct Questions: Taking, Dropping, Splitting, and Filtering

From the sequence:

```text
xs = [2, 4, 7, 8, 10]
```

We ask:

| Intent | Function | Result |
| --- | --- | --- |
| Take first 2 elements | `take(2, xs)` | `[2, 4]` |
| Drop first 2 elements | `drop(2, xs)` | `[7, 8, 10]` |
| Take consecutive leading even prefix | `takeWhile(even, xs)` | `[2, 4]` |
| Drop consecutive leading even prefix | `dropWhile(even, xs)` | `[7, 8, 10]` |
| Keep all even numbers across entire sequence | `filter(even, xs)` | `[2, 4, 8, 10]` |
| Drop all even numbers across entire sequence | `filter(notEven, xs)` | `[7]` |

**Key point:** `takeWhile` and `dropWhile` find **a single boundary from the start of the sequence**. Once `7` is reached, `takeWhile(even)` stops; it does not keep picking up `8` later on.

### 2.1. By Count: No Predicate Needed

`take(3, xs)` depends solely on `3` and sequence order. On random-access arrays, you typically do not inspect element contents to find the boundary.

### 2.2. By Condition: Requires a Predicate

`takeWhile(p, xs)` tests `p` sequentially from the start until the first `false`. With a pure predicate, we can reason about the **longest prefix** satisfying the condition.

### 2.3. Global Selection Differs from Contiguous Prefix Selection

`filter(p, xs)` performs **per-element selection**. It can retain elements near the end even if earlier elements failed. Therefore, "filter succeeding transactions" and "take consecutive succeeding transactions until the first failure" are two different business requirements.

## 3. `take`: Taking Up to the First N Elements

We define:

```ts
function take<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);
  return values.slice(0, count);
}
```

`assertCount` is defined in Section 4. When `count` is a non-negative integer, `slice(0, count)` returns a **new array** from the start up to before index `count`.

```ts
take([10, 20, 30, 40], 2); // [10, 20]
take([10, 20, 30, 40], 0); // []
take([10, 20, 30, 40], 8); // [10, 20, 30, 40]
take([], 3);               // []
```

### 3.1. Boundary Rules

If `count > length`, select the **entire sequence**. Do not pad with `undefined` elements to reach `count`, because `take` means **selecting existing elements**, not padding.

### 3.2. Ordering and Duplicates Are Preserved

```ts
take(["A", "A", "B"], 2); // ["A", "A"]
```

No sorting, no deduplication, and no replacement of selected values.

### 3.3. Returning a New Array Does Not Mean Deep Copy

```ts
const item = { id: "X" };
const input = [item];
const chosen = take(input, 1);

console.log(chosen !== input); // true
console.log(chosen[0] === item); // true
```

The new array still holds **references to the original objects**. If those objects are mutable, an external alias can still modify contents visible through `chosen`.

## 4. Parameter Contract: Non-Negative, Integer, and Safe `count`

When designing `take`/`drop`, choose an explicit policy for inputs like `-1`, `1.5`, `NaN`, and `Infinity`.

This lesson uses the contract **reject any `count` that is not a non-negative safe integer**:

```ts
function assertCount(count: number): void {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new RangeError(
      "count must be a non-negative safe integer"
    );
  }
}
```

Two reasons:

1. Helpers have **predictable semantics**: an element count is a natural number.
2. They do not accidentally inherit JavaScript's normalization of negative indices, fractions, `NaN`, or `Infinity` in `slice`.

### 4.1. Could a Clamping Policy Be Chosen Instead?

Another library might define `take(-3, xs) = []`. That is a **different contract choice**, not inherently wrong. However, consistency must be kept across `take`, `drop`, `splitAt`, and documented laws.

In this lesson:
- `count = 0`: valid.
- `count = 1, 2, ...`: valid when a safe integer.
- `count > length`: valid, clamps at sequence length.
- `count < 0`, `NaN`, `Infinity`, decimals: **throw `RangeError`**.

### 4.2. Business Input Errors Can Be Modeled with `Result`

For page parameters from query strings, you can use:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function parseCount(raw: string): Result<number, "INVALID_COUNT"> {
  if (!/^(0|[1-9]\d*)$/.test(raw)) {
    return { ok: false, error: "INVALID_COUNT" };
  }

  const count = Number(raw);

  return Number.isSafeInteger(count)
    ? { ok: true, value: count }
    : { ok: false, error: "INVALID_COUNT" };
}
```

The boundary turns `string`/`unknown` into a validated number, while pure helpers enforce clean contracts. If the application enforces page-size quotas, add a **maximum** bound during parse/validation; `take` does not handle security or authorization on its own.

## 5. `drop`: Dropping Up to the First N Elements

```ts
function drop<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);
  return values.slice(count);
}
```

`drop` skips the prefix and keeps the entire remainder:

```ts
drop(["a", "b", "c", "d"], 2); // ["c", "d"]
drop(["a", "b", "c", "d"], 0); // ["a", "b", "c", "d"]
drop(["a", "b", "c", "d"], 9); // []
drop([], 9);                  // []
```

### 5.1. `drop` Does Not Filter by Value

`drop(2, [2, 2, 2, 3])` returns `[2, 3]`. It drops the **first two positions**, not every value equal to `2`.

### 5.2. `drop` and `take` Complement Each Other

For valid `n`:

\[
take(n,xs)\mathbin{++}drop(n,xs)=xs,
\]

where `++` is sequence concatenation **preserving order and duplicate counts**.

```ts
const xs = [3, 3, 8, 9];
const joined = [...take(xs, 2), ...drop(xs, 2)];

console.log(joined); // [3, 3, 8, 9]
```

This law compares **ordered contents**, without requiring the joined result to share array reference identity with `xs`.

### 5.3. Watch Allocations When Calling `drop` on Arrays

`values.slice(count)` allocates a new array holding remaining elements: for `m` elements, copying scales with output length `max(0, m - count)`. For huge sequences where only traversal is needed without holding a new array, use the **lazy iterators** shown later.

## 6. `splitAt`: Splitting a Sequence into Two Halves by Count

`splitAt` returns a **pair**: prefix and remainder.

```ts
type Split<T> = Readonly<{
  prefix: readonly T[];
  rest: readonly T[];
}>;

function splitAt<T>(
  values: readonly T[],
  count: number
): Split<T> {
  assertCount(count);

  return {
    prefix: values.slice(0, count),
    rest: values.slice(count)
  };
}
```

Example:

```ts
splitAt([10, 20, 30, 40], 2);
// { prefix: [10, 20], rest: [30, 40] }

splitAt([10, 20], 10);
// { prefix: [10, 20], rest: [] }
```

### 6.1. Advantage When Both Halves Are Needed

If business logic needs both processed and pending segments, `splitAt` expresses intent more clearly than calling `take` and `drop` separately.

### 6.2. Laws to Verify

For `n ≥ 0`:

\[
splitAt(n,xs).prefix = take(n,xs)
\]

\[
splitAt(n,xs).rest = drop(n,xs)
\]

and:

\[
|prefix|+|rest|=|xs|.
\]

### 6.3. Multiple Result Shapes Are Valid

Some languages/libraries return a tuple `[prefix, rest]`. This lesson uses named object fields to prevent positional mix-ups, especially when passing both halves across long call chains.

## 7. `slice`, `splice`, and `toSpliced`: Do Not Confuse Reading with Mutating

In JavaScript:

- `array.slice(start, end)`: **returns a new array** containing elements in the index range.
- `array.splice(start, deleteCount, ...)`: **mutates the original array**, returning deleted elements.
- `array.toSpliced(...)`: copy-based modification creating a new array where ES2023 is supported.

Example:

```ts
const original = [10, 20, 30, 40];

const picked = original.slice(1, 3);
// picked = [20, 30]
// original = [10, 20, 30, 40]

const changed = [...original];
const removed = changed.splice(1, 2);
// removed = [20, 30]
// changed = [10, 40]
```

### 7.1. End Index Is Exclusive

`xs.slice(1, 3)` selects indices `1` and `2`, **excluding** index `3`. With zero-based arrays, this fits half-open intervals `[start, end)` nicely.

### 7.2. Negative Indices Mean Something Different from Negative Counts

```ts
const xs = [10, 20, 30, 40];

xs.slice(-2);   // [30, 40]: last two elements
xs.slice(0, -1);// [10, 20, 30]: all except last element
xs.slice(0, -0);// []: -0 is treated as 0
```

Thus, if a helper passes negative `count` directly into `slice`, it can return an **unexpected slice** instead of reporting an error.

### 7.3. `slice` Does Not Deep-Copy

`slice` creates a new array yet keeps the same references for object elements. Not mutating the source array **does not mean** a deep copy or fully isolated snapshot was made.

### 7.4. Sparse Arrays Are a Special Case

```ts
const sparse = Array(3);
sparse[1] = "A";

const copied = sparse.slice();
```

Sparse arrays contain **holes**, unlike dense arrays with explicit `undefined` values. `slice` preserves sparseness at many slots; `for...of` and `filter` have different semantics on empty slots. **Sequence laws in this lesson apply directly to dense arrays or `Iterable`s with well-defined semantics.** If inputs can be sparse, establish a normalization policy upfront.

## 8. `takeWhile`: Taking the Longest Prefix Matching a Predicate

Defined for sequence `xs` and condition `p`:

> `takeWhile(p, xs)` returns the **longest contiguous prefix** such that **every** element in the prefix satisfies `p`. It stops before the first element where `p` is `false`.

```ts
type Predicate<T> = (value: T) => boolean;

function takeWhile<T>(
  values: readonly T[],
  predicate: Predicate<T>
): T[] {
  const result: T[] = [];

  for (const value of values) {
    if (!predicate(value)) {
      break;
    }

    result.push(value);
  }

  return result;
}
```

Example:

```ts
const values = [2, 4, 7, 8, 10];

takeWhile(values, x => x % 2 === 0);
// [2, 4]
```

### 8.1. Condition Fails Immediately at the Start

```ts
takeWhile([7, 2, 4], x => x % 2 === 0);
// []
```

The first element `7` fails, so the matching prefix is empty. The function **does not** continue looking for `2` or `4`.

### 8.2. Condition Holds Across the Entire Sequence

```ts
takeWhile([2, 4, 6], x => x % 2 === 0);
// [2, 4, 6]
```

It must inspect every element to verify no stopping point occurred.

### 8.3. Predicate Is Called Up to the First Failing Element

With `[2, 4, 7, 8]` and `even`, evaluation inspects `2, 4, 7`; `8` **is not inspected**. If the predicate logs or increments a counter, call count differs from `filter`. Therefore, business callbacks should be **pure** for safe reasoning and refactoring.

## 9. `dropWhile`: Dropping the Contiguous Prefix Matching a Predicate

`dropWhile` drops leading elements **while the condition remains true**, then returns **the entire remainder**, including later items that satisfy the condition again.

```ts
function dropWhile<T>(
  values: readonly T[],
  predicate: Predicate<T>
): T[] {
  let boundary = 0;

  while (
    boundary < values.length
    && predicate(values[boundary] as T)
  ) {
    boundary++;
  }

  return values.slice(boundary);
}
```

For dense arrays, this increments `boundary` until the first failing element, then copies the suffix.

```ts
dropWhile([2, 4, 7, 8, 10], x => x % 2 === 0);
// [7, 8, 10]
```

### 9.1. Why Is `filter(x => !p(x))` Not Equivalent?

```ts
const values = [2, 4, 7, 8, 10];

values.filter(x => x % 2 !== 0);
// [7]
```

Global filtering drops `8` and `10`; `dropWhile` retains them because they lie past the boundary at `7`.

### 9.2. Two Boundary Edge Cases

```ts
dropWhile([7, 2, 4], x => x % 2 === 0);
// [7, 2, 4]: condition fails immediately at the start.

dropWhile([2, 4, 6], x => x % 2 === 0);
// []: condition always holds.
```

### 9.3. Do Not Depend on an Exact Fixed Callback Call Count

An implementation might find the boundary via `while` or `findIndex`. With side-effecting callbacks, switching implementations can alter call order/counts around sparse arrays, errors, or optimizations. A solid contract specifies **value results** and states short-circuit guarantees only where the API explicitly commits to them.

## 10. `span`: Finding the Predicate Boundary Once

When both halves are needed:

\[
span(p,xs)=(takeWhile(p,xs),dropWhile(p,xs)).
\]

You do not need to call two separate functions and evaluate the predicate twice over the same prefix. Use a single loop to find the **boundary**:

```ts
function span<T>(
  values: readonly T[],
  predicate: Predicate<T>
): Split<T> {
  let boundary = 0;

  while (boundary < values.length) {
    const value = values[boundary] as T;

    if (!predicate(value)) {
      break;
    }

    boundary++;
  }

  return {
    prefix: values.slice(0, boundary),
    rest: values.slice(boundary)
  };
}
```

```ts
span([2, 4, 7, 8, 10], x => x % 2 === 0);

// {
//   prefix: [2, 4],
//   rest: [7, 8, 10]
// }
```

### 10.1. Single-Boundary Partition Law

With a pure predicate, dense array, and stable references:

\[
span(p,xs).prefix\mathbin{++}span(p,xs).rest=xs.
\]

Additionally, every element in `prefix` satisfies `p`, and **if `rest` is non-empty, the first element of `rest` fails `p`**.

### 10.2. Finding the Boundary in One Pass

If `k` leading elements match and element `k + 1` fails, `span` typically invokes the predicate `k + 1` times to locate the boundary, then copies two slices. If the whole sequence matches, `p` runs `length` times. For expensive callbacks, finding the boundary once is helpful.

### 10.3. When to Separate into `takeWhile` and `dropWhile`?

When only the prefix or only the suffix is needed, use the matching function to express intent clearly. When both are needed, `span` avoids evaluating conditions twice and ensures both segments share **the exact same boundary evaluation**. That matters especially if a callback is impure, though making predicates pure remains the better design.

## 11. `breakAt`: Splitting **Before** the First Element Satisfying a Stop Condition

While `span(p, xs)` stops when `p` is **false**, `breakAt(p, xs)` stops when `p` is **true**:

```ts
function breakAt<T>(
  values: readonly T[],
  stopWhen: Predicate<T>
): Split<T> {
  return span(values, x => !stopWhen(x));
}
```

Example with `0` as a terminator marker:

```ts
breakAt([3, 5, 7, 0, 9], x => x === 0);

// {
//   prefix: [3, 5, 7],
//   rest: [0, 9]
// }
```

### 11.1. Where Does the Triggering Element Go?

In this definition, element `0` **belongs to `rest`**. This differs from a `takeUntilInclusive` function that might **include** the stopping element in the prefix.

### 11.2. Choose Inclusive vs. Exclusive Semantics Intentionally

If the requirement is "read up to before the END marker", `breakAt` fits. If the requirement is "include the session-closing record", use a separate inclusive function. Never silently flip semantics with just a code comment.

### 11.3. When the Stop Condition Never Occurs

If no element satisfies `stopWhen`, the entire sequence goes into `prefix` and `rest` is empty. This is valid if the domain permits "no delimiter found." If a delimiter is mandatory, an outer **validator/`Result`** must raise an error instead of silently accepting it.

## 12. `filter` and `partition`: Selecting Globally Across the Sequence

`filter` checks **every element** rather than stopping at a single boundary.

```ts
const values = [2, 4, 7, 8, 10];

const even = values.filter(x => x % 2 === 0);
// [2, 4, 8, 10]
```

To split into two groups (**matching / non-matching**) while keeping relative internal order, use `partition`:

```ts
function partition<T>(
  values: readonly T[],
  predicate: Predicate<T>
): Readonly<{
  accepted: readonly T[];
  rejected: readonly T[];
}> {
  const accepted: T[] = [];
  const rejected: T[] = [];

  for (const value of values) {
    if (predicate(value)) {
      accepted.push(value);
    } else {
      rejected.push(value);
    }
  }

  return { accepted, rejected };
}
```

```ts
partition([2, 4, 7, 8, 10], x => x % 2 === 0);

// {
//   accepted: [2, 4, 8, 10],
//   rejected: [7]
// }
```

### 12.1. `partition` Is Not Equivalent to `span`

`span` cuts at **one position**, preserving global sequence order under `prefix ++ rest`.

`partition` separates into **two value groups**. Concatenating `accepted ++ rejected` usually **changes overall order**, even though order inside each group is preserved.

### 12.2. Partition Laws

When the predicate is a pure boolean function, each element lands in **exactly one of the two groups**:

\[
|accepted|+|rejected|=|xs|.
\]

`accepted` has the same elements in the same order as `filter(p, xs)`, while `rejected` equals `filter(\neg p, xs)`.

### 12.3. `partition` Differs from Validation

"Failing the filter predicate" does not necessarily mean **invalid data**. For instance, a valid out-of-stock item belongs in `rejected` when filtering by `available`; a row with a negative price should fail at validation rather than silently landing alongside out-of-stock items.

## 13. Taking or Dropping from the End: `takeRight` and `dropRight`

Finite sequences can be sliced from the **end** without reversing the entire sequence:

```ts
function takeRight<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);

  const boundary = Math.max(0, values.length - count);
  return values.slice(boundary);
}

function dropRight<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);

  const boundary = Math.max(0, values.length - count);
  return values.slice(0, boundary);
}
```

```ts
takeRight([10, 20, 30, 40], 2); // [30, 40]
dropRight([10, 20, 30, 40], 2); // [10, 20]
takeRight([10, 20], 0);        // []
dropRight([10, 20], 0);        // [10, 20]
```

### 13.1. The `slice(-count)` Pitfall When `count = 0`

```ts
const xs = [10, 20, 30];

xs.slice(-0); // [10, 20, 30], NOT [].
```

To guarantee `takeRight(xs, 0) = []`, handle `0` explicitly or compute `slice(length - count)` as shown above.

### 13.2. On Infinite Streams, "Last Elements" May Have No Meaning

`takeRight` on a finite array is straightforward. On an infinite `Iterable`, there are no well-defined "last N elements" when the stream never ends. A `takeRightFromIterable` function would have to **exhaust the entire source** while buffering N elements, making it unsuitable for infinite or unbounded sources.

### 13.3. Fetching Latest Items Is Not Automatically Taking the End

If a list lacks a defined chronological order, `takeRight(10)` only takes the **last ten positions**, not the ten most recent events. To get "latest", sort or query with the proper ordering before taking.

## 14. `chunk`: Splitting a Sequence into Fixed-Size Groups

`chunk(xs, size)` typically splits a sequence left-to-right into **non-overlapping** segments. Each full segment has `size` elements; the final segment may be shorter.

```ts
function assertPositiveSize(size: number): void {
  if (!Number.isSafeInteger(size) || size <= 0) {
    throw new RangeError(
      "size must be a positive safe integer"
    );
  }
}

function chunk<T>(
  values: readonly T[],
  size: number
): T[][] {
  assertPositiveSize(size);

  const groups: T[][] = [];

  for (let start = 0; start < values.length; start += size) {
    groups.push(values.slice(start, start + size));
  }

  return groups;
}
```

```ts
chunk([1, 2, 3, 4, 5], 2);
// [[1, 2], [3, 4], [5]]

chunk([], 2);
// []
```

### 14.1. Why Must `size = 0` Be Rejected?

With `for (start += size)`, `size = 0` never advances `start`, causing an infinite loop. Negative sizes are also invalid for forward chunking.

### 14.2. When the Final Segment Is Incomplete

This lesson chooses to **keep the trailing segment**, even if shorter. Another API might drop incomplete chunks or pad them to `size`; those are different operations requiring names like `chunkExact`, `chunkPadded`, or an explicit policy parameter.

### 14.3. Total Element Count Is Conserved

For positive `size` and dense arrays:

\[
flatten(chunk(xs,size))=xs.
\]

And the group count when `xs` is non-empty:

\[
\left\lceil\frac{|xs|}{size}\right\rceil.
\]

For `xs = []`, the group count is `0`.

### 14.4. `chunk` Is Useful, Yet Not a Transaction

Splitting a batch into 100-item chunks caps items per request. However, per-chunk commits, retries, idempotency, and rollbacks remain the responsibility of the **imperative shell**, not pure `chunk`.

## 15. Sliding Windows: `windows` Is Not `chunk`

A **sliding window** of length `size` advances by `step`. Windows can **overlap**.

```ts
function windows<T>(
  values: readonly T[],
  size: number,
  step: number = 1
): T[][] {
  assertPositiveSize(size);
  assertPositiveSize(step);

  const result: T[][] = [];

  for (
    let start = 0;
    start + size <= values.length;
    start += step
  ) {
    result.push(values.slice(start, start + size));
  }

  return result;
}
```

```ts
windows([1, 2, 3, 4, 5], 3);
// [[1, 2, 3], [2, 3, 4], [3, 4, 5]]

windows([1, 2, 3, 4, 5], 3, 2);
// [[1, 2, 3], [3, 4, 5]]

windows([1, 2], 3);
// []
```

### 15.1. This Implementation Emits **Full Windows Only**

It adds a window only when `start + size <= length`. For sequences shorter than `size`, the result is empty. If partial trailing windows are needed, **design a separate API** and explicitly test element counts.

### 15.2. Counting Windows

For `m = |xs| ≥ size`:

\[
count = \left\lfloor\frac{m-size}{step}\right\rfloor+1.
\]

If `m < size`, the window count is `0`.

### 15.3. Memory Cost

Each window is a new array of `size` elements. If building all full windows with heavy overlap, total copied references can reach **O(size × window count)**. For huge inputs, a lazy generator or rolling buffer uses far less peak memory.

### 15.4. Applications

- Computing moving averages over `k` measurements.
- Detecting patterns spanning `k` consecutive events.
- Generating n-grams from token sequences.
- Gathering context before/after an event.

Ensure data has reliable ordering and stable timestamps. A window over an out-of-order array may not correspond to a real "time window."

## 16. Splitting by Delimiter: `splitWhen` and Keeping/Dropping Delimiters

Split points are not always determined by a **fixed count** or a **single first match**. Some sequences contain multiple delimiters and must be split into multiple segments.

For example, `0` marks the end of a group:

```text
[1, 2, 0, 3, 0, 4, 5]
           ↑     ↑
     delimiter delimiter
```

We want:

```text
[[1, 2], [3], [4, 5]]
```

### 16.1. An Explicit Contract for `splitWhen`

In this lesson, `splitWhen(xs, isSeparator)` follows these rules:

- Every element where `isSeparator(value)` is true is a **delimiter** and **does not appear** in output segments.
- All other elements keep their order and values.
- Each delimiter creates **one boundary**, so two consecutive delimiters produce an empty segment.
- Leading or trailing delimiters **preserve empty segments** at the start or end.
- On an empty input, the result is **one empty segment `[[]]`**.

Implementation:

```ts
function splitWhen<T>(
  values: readonly T[],
  isSeparator: (value: T) => boolean
): T[][] {
  const groups: T[][] = [];
  let current: T[] = [];

  for (const value of values) {
    if (isSeparator(value)) {
      groups.push(current);
      current = [];
    } else {
      current.push(value);
    }
  }

  groups.push(current);
  return groups;
}
```

```ts
splitWhen([1, 2, 0, 3, 0, 4, 5], x => x === 0);
// [[1, 2], [3], [4, 5]]

splitWhen([0, 1, 0, 0], x => x === 0);
// [[], [1], [], []]

splitWhen([], x => x === 0);
// [[]]
```

### 16.2. Why Keep Empty Segments?

In delimiter-separated field formats, two consecutive delimiters represent **an empty field that must be recorded**. Silently dropping empty segments can corrupt column counts, positional alignment, or "missing value" indicators.

By contrast, a word-tokenizing use case may want empty pieces dropped. In that case, express it intentionally as `splitWhen(...).filter(segment => segment.length > 0)`, making the **semantic difference explicit**.

### 16.3. Delimiters Are Removed: Conservation Changes

There is no `flatten(splitWhen(xs, p)) == xs` law when delimiters exist, because separator elements are dropped. The matching law is:

\[
flatten(splitWhen(xs,p)) = filter(x\mapsto \neg p(x),xs)
\]

for pure predicates on dense arrays.

### 16.4. Do Not Use Simple `splitWhen` to Parse General CSV

CSV allows delimiters inside quoted fields, escaped quotes, and newlines inside quotes. Splitting solely on `','` **lacks parser state**; use a proper CSV parser for real data ingestion.

## 17. Grouping Adjacent Elements by Key: `groupAdjacentBy`

Sometimes boundaries are not special delimiter values, but **changes in a projection's value**.

For example, events ordered by status:

```text
[OPEN, OPEN, PAID, PAID, OPEN]
```

We want to split into **three contiguous runs**:

```text
[[OPEN, OPEN], [PAID, PAID], [OPEN]]
```

Notice the two `OPEN` runs do not merge because `PAID` sits between them.

### 17.1. Sample Code

```ts
function groupAdjacentBy<T, K>(
  values: readonly T[],
  keyOf: (value: T) => K,
  sameKey: (a: K, b: K) => boolean = Object.is
): T[][] {
  const groups: T[][] = [];

  let current: T[] = [];
  let previousKey: K | undefined;
  let hasPrevious = false;

  for (const value of values) {
    const key = keyOf(value);

    if (hasPrevious && !sameKey(previousKey as K, key)) {
      groups.push(current);
      current = [];
    }

    current.push(value);
    previousKey = key;
    hasPrevious = true;
  }

  if (hasPrevious) groups.push(current);
  return groups;
}
```

```ts
groupAdjacentBy(
  ["OPEN", "OPEN", "PAID", "PAID", "OPEN"],
  value => value
);
// [["OPEN","OPEN"],["PAID","PAID"],["OPEN"]]
```

Here `hasPrevious` distinguishes "no key seen yet" from an actual key whose value is `undefined`. Never rely solely on `previousKey === undefined` to detect the first group if `undefined` can be a valid key.

### 17.2. `groupAdjacentBy` Differs from Global `groupBy`

A general `groupBy` combines **all** items with key `OPEN` into one group regardless of position. `groupAdjacentBy` groups only **contiguous runs**. When "splitting contiguous user sessions", positional boundaries are essential.

### 17.3. Side-Effecting Projections Make Groups Unreliable

If `keyOf` reads a mutable cache or clock, two identical items may split differently across runs. Use pure projections and snapshotted data when stable runs are needed.

## 18. Real-World Applications: Cutting by Order, Count, and Business Boundaries

### 18.1. Paginating an Ordered List

Given existing data:

```ts
type Event = Readonly<{
  id: string;
  createdAt: number;
}>;

const sortedEvents: readonly Event[] = [
  // Sorted by createdAt and ID tie-breaker.
];

function page<T>(
  values: readonly T[],
  offset: number,
  limit: number
): T[] {
  assertCount(offset);
  assertCount(limit);

  return take(drop(values, offset), limit);
}
```

Offset + limit pagination has clean semantics, yet:

- `take` does not establish source order itself.
- Offset pagination over changing datasets can **duplicate or skip items across pages**.
- On huge sources, building an intermediate array via `drop` then `take` allocates unnecessarily; `values.slice(offset, offset + limit)` (after bounds checks) or database queries usually fit better.
- Database pagination requires stable `ORDER BY`, or cursor/keyset pagination when stronger consistency is needed.
- `limit` needs a **system cap** at boundaries; never blindly read 2 billion rows because a user sent 2 billion.

### 18.2. Taking Events Up to Before the First Error

```ts
type JobResult =
  | Readonly<{ tag: "ok"; value: number }>
  | Readonly<{ tag: "error"; message: string }>;

const prefix = takeWhile(results, r => r.tag === "ok");
```

For "stop processing on the first error", `takeWhile` works on an **already-ordered list of results**. Distinguish this from **executing** jobs: if every job already ran to build `results`, `takeWhile` only slices the **results** and cannot undo earlier jobs.

To genuinely avoid running jobs after the first failure, use a **lazy/sequential pipeline**, or an orchestration loop with an error policy.

### 18.3. Batching Requests

```ts
const batches = chunk(items, 100);
```

Splitting into batches is a pure data transformation. Sending each batch over the network is a **side effect** in the shell; it needs concurrency limits, retries, timeouts, partial-failure handling, and idempotency.

### 18.4. Detecting a Consecutive Window

To detect "three consecutive bad signals":

```ts
const badTriples = windows(signals, 3).filter(
  group => group.every(isBadSignal)
);
```

This is clear on small sequences. With millions of elements, materializing **every** window wastes memory; consider a rolling counter or generator emitting one window at a time.

### 18.5. Extracting Elements After a Sentinel

```ts
const { rest } = breakAt(lines, x => x === "START");

// rest contains "START" itself, if found.
const afterStart = rest.length > 0
  ? rest.slice(1)
  : [];
```

If `"START"` is mandatory, checking `rest.length` alone is insufficient when empty sequences are valid or sentinels differ; use a `Result`-returning API or locate the delimiter index explicitly to distinguish "not found."

## 19. Algebraic Laws for Verifying Slicing Operations

Functional programming lets us write **equations testable with property-based tests** rather than relying solely on a handful of fixed examples. The laws below assume:

- `xs` is finite, dense, and ordered.
- `a`, `b`, `n` are non-negative safe integers.
- Predicates are **pure and non-throwing**, and data is not mutated between calls.
- `≈` denotes **content and order equality**, not identical array reference.

### 19.1. `take` and `drop` Concatenation Law

\[
take(n,xs) \mathbin{++} drop(n,xs) \approx xs.
\]

Together with:

\[
|take(n,xs)| = \min(n,|xs|),
\]

\[
|drop(n,xs)| = \max(0,|xs|-n).
\]

These laws catch off-by-one bugs.

### 19.2. Repeated `take`

\[
take(a,take(b,xs)) \approx take(\min(a,b),xs).
\]

Example:

```ts
take(take([1, 2, 3, 4, 5], 4), 2);
// [1, 2]
```

### 19.3. Repeated `drop`

\[
drop(a,drop(b,xs)) \approx drop(a+b,xs)
\]

when `a + b` remains a safe integer per contract. On finite sequences, both skip up to the first `a + b` elements.

### 19.4. `take` After `drop`: A Slice

\[
take(a,drop(b,xs)) \approx xs[b..b+a).
\]

In practice, `xs.slice(b, b + a)` is safe only if index addition does not overflow and inputs satisfy the stated semantics.

### 19.5. `span` Rejoins to Original Sequence

\[
span(p,xs).prefix \mathbin{++} span(p,xs).rest \approx xs.
\]

Every element of `prefix` satisfies `p`; if `rest` is non-empty, the first element of `rest` fails `p`.

### 19.6. `chunk` Rejoins When Flattened

\[
flatten(chunk(xs,size)) \approx xs.
\]

Here `flatten` concatenates chunks in order; `size` must be positive.

### 19.7. `partition` Does Not Preserve Global Order When Rejoined

`accepted ++ rejected` does **not necessarily** equal `xs` in order. The valid properties are:
- Each source position goes into exactly one branch.
- Both branches preserve relative order within that branch.
- Sum of lengths equals input length.
- `accepted` elements satisfy `p`; `rejected` elements fail `p`.

### 19.8. Laws Break When Predicates Have Side Effects

If `p` returns `true` on the first call and `false` on a later call, calling `takeWhile(p, xs)` and `dropWhile(p, xs)` independently can find **two different boundaries**. Then concatenating the results is no longer reliable. This explains why **purity is the practical prerequisite for algebraic laws**.

## 20. Eager vs. Lazy Sequences: When Are Elements Consumed?

`Array.filter`, `Array.map`, and `Array.slice` in JavaScript build results **eagerly** when called. By contrast, an `Iterable` can yield elements **on demand when the consumer calls `next()`**.

### 20.1. Generator Producing an Infinite Sequence

```ts
function* countFrom(start: number): Generator<number, void, unknown> {
  let n = start;

  while (true) {
    yield n;
    n++;
  }
}
```

You cannot do:

```ts
// Never terminates on an infinite generator:
// const values = Array.from(countFrom(1));
```

Yet you can take the **first 5 elements** with lazy slicing:

```ts
function* takeIterable<T>(
  source: Iterable<T>,
  count: number
): Generator<T, void, unknown> {
  assertCount(count);

  if (count === 0) return;

  let emitted = 0;

  for (const item of source) {
    yield item;
    emitted++;

    if (emitted >= count) return;
  }
}

const firstFive = Array.from(takeIterable(countFrom(1), 5));
// [1, 2, 3, 4, 5]
```

### 20.2. Lazy `drop`

```ts
function* dropIterable<T>(
  source: Iterable<T>,
  count: number
): Generator<T, void, unknown> {
  assertCount(count);
  let dropped = 0;

  for (const item of source) {
    if (dropped < count) {
      dropped++;
      continue;
    }

    yield item;
  }
}

const afterThree = Array.from(
  takeIterable(dropIterable(countFrom(1), 3), 4)
);
// [4, 5, 6, 7]
```

`dropIterable` skips three elements **only when a consumer pulls data**. On an infinite source it still produces an infinite iterable; here `takeIterable(..., 4)` lets the consumer stop after pulling four needed elements.

### 20.3. Lazy `takeWhile`

```ts
function* takeWhileIterable<T>(
  source: Iterable<T>,
  predicate: Predicate<T>
): Generator<T, void, unknown> {
  for (const item of source) {
    if (!predicate(item)) return;
    yield item;
  }
}

const belowFive = Array.from(
  takeWhileIterable(countFrom(1), n => n < 5)
);
// [1, 2, 3, 4]
```

To detect the stopping point, the function **must pull the first element that fails the predicate** — `5` in this example. That element has been **consumed from the iterator**, even though it does not appear in the output.

### 20.4. Lazy `dropWhile`

```ts
function* dropWhileIterable<T>(
  source: Iterable<T>,
  predicate: Predicate<T>
): Generator<T, void, unknown> {
  let dropping = true;

  for (const item of source) {
    if (dropping && predicate(item)) {
      continue;
    }

    dropping = false;
    yield item;
  }
}
```

Upon finding the first element **failing** `predicate`, `dropWhileIterable` yields that element and **stops calling `predicate` on all subsequent elements**. This is the core difference from `filter(!p)`.

### 20.5. Complexity and Memory of Lazy Slicing

A generator iterator typically needs only a few state variables to represent the cut at runtime. `takeIterable` over an infinite source still returns a finite result when `count` is finite. However, **the underlying source may hold resources**, closures, and internal buffers; never assume total memory is always `O(1)`.

## 21. One-Shot Iterators, Source Closing, and Risks of Splitting Lazy Branches

Not every `Iterable<T>` can be **re-traversed from the start**. A generator object returned by `function*` is both an iterable and holds a single mutable cursor, making it a **one-shot iterator**.

### 21.1. Wrong: Treating Two Cuts as Independent Reads of the Same Source

```ts
const source = countFrom(1);

const prefix = takeIterable(source, 3);
const rest = dropIterable(source, 3);

// Cannot assume prefix/rest are two halves of one
// snapshot: both consume the same generator.
```

Iterating `prefix` can **close `source`** when stopping early (due to `for...of` iterator-closing rules on early exit). Even when a custom iterator does not close, `source`'s cursor has already advanced. `rest` cannot be treated as an "independent remaining half" merely because both reference `source`.

### 21.2. Why Is `splitAtIterable` Harder Than `splitAt(Array)`?

With arrays, random access lets us create two arrays from one snapshot easily. On a single-pass stream, returning two independent lazy branches usually requires:

- A **buffer** holding already-read items for the slower branch.
- **Tee/fork** coordination across two consumers with backpressure.
- Defined consumption ordering.
- Rules for closing the source when one branch goes unused.
- Memory bounds so unbounded buffering does not occur if consumers run at different speeds.

Therefore, never present a "simple" `splitAtIterable` as `[takeIterable(source, n), dropIterable(source, n)]` without addressing **iterator ownership and state**.

### 21.3. When Both Prefix and Remainder Are Needed

If the source is **finite and safe to materialize**, a clean approach is:

```ts
const snapshot = Array.from(sourceFinite);
const both = splitAt(snapshot, 3);
```

However, this drains the entire source and uses memory proportional to input size; for huge or infinite data, design streaming/buffering explicitly rather than materializing blindly.

### 21.4. Iterator Closing

In many JavaScript iterators/generators, exiting `for...of` early invokes the iterator's `return()` method; in generators with `finally`, cleanup code runs when closed. When building lazy APIs reading files/sockets, clarify **who owns the resource and who triggers `return`/cancellation**.

Never treat a generator as just a cheap array; it carries **execution timing and resource lifecycles**.

## 22. Asynchronous Data: `AsyncIterable` and Limits of `async` Callbacks

When elements arrive from networks, files, or async streams, use `AsyncIterable<T>`. A count-based slice:

```ts
async function* takeAsync<T>(
  source: AsyncIterable<T>,
  count: number
): AsyncGenerator<T, void, unknown> {
  assertCount(count);

  if (count === 0) return;

  let emitted = 0;

  for await (const item of source) {
    yield item;
    emitted++;

    if (emitted >= count) return;
  }
}
```

### 22.1. `async filter` Does Not Await Promises

```ts
// Wrong: Array.filter does not await Promise<boolean> results.
const wrong = records.filter(async record =>
  await isAllowed(record)
);
```

A `Promise` is a truthy object, so the output does not reflect the intended async condition. When record count is finite and manageable:

```ts
const decisions = await Promise.all(
  records.map(record => isAllowed(record))
);

const chosen = records.filter((_, i) => decisions[i]);
```

Note that `Promise.all` may start all tasks concurrently, does not limit concurrency, and does not cancel in-flight tasks when one Promise rejects.

### 22.2. Condition-Based Slicing on Streams

`takeWhileAsync` must `await predicate(item)` **sequentially** until the first failing element; this differs completely from `Promise.all` evaluating every item before knowing the boundary.

```ts
async function* takeWhileAsync<T>(
  source: AsyncIterable<T>,
  predicate: (value: T) => Promise<boolean>
): AsyncGenerator<T, void, unknown> {
  for await (const item of source) {
    if (!(await predicate(item))) return;
    yield item;
  }
}
```

To preserve "stop before the first failing element", predicate evaluation must follow a **well-defined logical order**.

### 22.3. Cancellation and Cleanup

Production systems require explicit policies for:
- Timeouts and cancellation (e.g., `AbortSignal`) where supported.
- Closing iterators/streams when consumers stop early.
- Backpressure when producers outpace consumers.
- Retries and idempotency for side-effecting steps.
- Whether a mid-stream error yields partial data or fails the whole operation.

These belong to the **imperative shell/stream orchestration**; pure sequence cutting only expresses selection logic.

## 23. Performance: Early Termination, Array Allocations, and Predicate Call Counts

No single implementation is fastest for every workload. Consider **source type** and **actually required outputs**.

| Operation (dense array length `m`) | Typical Work | Output Allocation |
| --- | --- | --- |
| `take(n)` | Copies at most `min(n, m)` items | New array of length `≤ n` |
| `drop(n)` | Copies suffix of length `max(0, m - n)` | New array |
| `splitAt(n)` | Two slice copies totaling length `m` | Two new arrays |
| `takeWhile(p)` | Calls `p` until first false, copies prefix | New array |
| `dropWhile(p)` | Finds boundary then copies suffix | New array |
| `span(p)` | Finds boundary once then copies both segments | Two new arrays |
| `filter(p)` | Evaluates every item of array | New array, length `≤ m` |
| `partition(p)` | Evaluates every item and pushes to one group | Two new arrays |
| `chunk(size)` | Copies each element into a chunk | Multiple arrays |
| `windows(size, step)` | Copies windows, potentially overlapping | Can be large with many windows |
| `takeIterable(n)` | Pulls at most `n` items from lazy source | No array allocated until materialized |

### 23.1. Avoid Unnecessary Work

If you only need to **check whether any element matches**, `some` usually beats building a full `filter`. To find the **first matching element**, `find` or `findIndex` states intent directly. To take the **prefix up to the first failure**, `takeWhile` beats global filtering.

### 23.2. Optimizing Finite Pagination

```ts
take(drop(values, offset), limit)
```

allocates **two intermediate arrays**. When `values` is a dense array and `offset`/`limit` are validated, use a single `slice`:

```ts
const start = Math.min(offset, values.length);
const end = Math.min(values.length, start + limit);

const pageItems = values.slice(start, end);
```

With non-negative safe integers `start` and `limit`, `start + limit` could theoretically exceed `Number.MAX_SAFE_INTEGER`; if an API needs strict accuracy at extreme indices, check overflow or bound the slice length with `Math.min(limit, values.length - start)` before adding.

### 23.3. Enforcing Count Limits at Boundaries

If a user passes `limit = 1_000_000_000`, `take` clamps to length, yet the preceding database/stream query may consume vast resources. System protection requires:
- Maximum page-size caps.
- Authorization filtering before returning records.
- Request time/cost limits.
- Proper pagination/cursor contracts.
- Monitoring to detect excessive reads.

### 23.4. Local Mutation Is Not Automatically an External Side Effect

`chunk` and `partition` use `push` on local array builders. Provided the builder never leaks during construction, callbacks are pure, and inputs stay stable, the function can still be **value-pure**. Functional programming does not mean "never use `for` or `push` anywhere."

### 23.5. Do Not Estimate Performance by Line Count

`values.filter(...).slice(0, 10)` is short, yet evaluates **the entire `values` array** before slicing 10 items. When only the first 10 matches are needed, an iterator or counting loop with early exit can save considerable work.

However, if the predicate has side effects, changing evaluation counts/order changes behavior. **Preserve semantics before optimizing.**

## 24. Complete TypeScript ES2020 Program

The following practice program implements the key APIs **with no external dependencies**, covering:

- Count-based `take`, `drop`, `splitAt`.
- Predicate-based `takeWhile`, `dropWhile`, `span`, `breakAt`.
- `takeRight` and `dropRight` handling `count = 0` accurately.
- `partition`, `chunk`, `windows`, `splitWhen`, `groupAdjacentBy`.
- `takeIterable`, `dropIterable`, `takeWhileIterable`, `dropWhileIterable` for lazy sequences.
- Checks with independent expected values, prefix/suffix rejoining properties, input immutability, early termination, and invalid argument rejection.

Save the entire code below as `CollectionCutsDemo.ts`, using TypeScript `strict: true`, target ES2020 or newer:

```ts
// CollectionCutsDemo.ts — TypeScript ES2020, no libraries.

type Predicate<T> = (value: T) => boolean;

type Split<T> = Readonly<{
  prefix: readonly T[];
  rest: readonly T[];
}>;

function check(
  condition: unknown,
  message: string
): asserts condition {
  if (!condition) throw new Error(message);
}

function sameValues<T>(
  left: readonly T[],
  right: readonly T[]
): boolean {
  return left.length === right.length
    && left.every((value, index) =>
      Object.is(value, right[index])
    );
}

function assertCount(count: number): void {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new RangeError(
      "count must be a non-negative safe integer"
    );
  }
}

function assertPositiveSize(size: number): void {
  if (!Number.isSafeInteger(size) || size <= 0) {
    throw new RangeError(
      "size must be a positive safe integer"
    );
  }
}

function take<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);
  return values.slice(0, count);
}

function drop<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);
  return values.slice(count);
}

function splitAt<T>(
  values: readonly T[],
  count: number
): Split<T> {
  assertCount(count);

  return {
    prefix: values.slice(0, count),
    rest: values.slice(count)
  };
}

function takeWhile<T>(
  values: readonly T[],
  predicate: Predicate<T>
): T[] {
  const output: T[] = [];

  for (const item of values) {
    if (!predicate(item)) break;
    output.push(item);
  }

  return output;
}

function dropWhile<T>(
  values: readonly T[],
  predicate: Predicate<T>
): T[] {
  let boundary = 0;

  while (
    boundary < values.length
    && predicate(values[boundary] as T)
  ) {
    boundary++;
  }

  return values.slice(boundary);
}

function span<T>(
  values: readonly T[],
  predicate: Predicate<T>
): Split<T> {
  let boundary = 0;

  while (
    boundary < values.length
    && predicate(values[boundary] as T)
  ) {
    boundary++;
  }

  return {
    prefix: values.slice(0, boundary),
    rest: values.slice(boundary)
  };
}

function breakAt<T>(
  values: readonly T[],
  stopWhen: Predicate<T>
): Split<T> {
  return span(values, x => !stopWhen(x));
}

function takeRight<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);

  return values.slice(
    Math.max(0, values.length - count)
  );
}

function dropRight<T>(
  values: readonly T[],
  count: number
): T[] {
  assertCount(count);

  return values.slice(
    0, Math.max(0, values.length - count)
  );
}

function partition<T>(
  values: readonly T[],
  predicate: Predicate<T>
): Readonly<{
  accepted: readonly T[];
  rejected: readonly T[];
}> {
  const accepted: T[] = [];
  const rejected: T[] = [];

  for (const item of values) {
    if (predicate(item)) {
      accepted.push(item);
    } else {
      rejected.push(item);
    }
  }

  return { accepted, rejected };
}

function chunk<T>(
  values: readonly T[],
  size: number
): T[][] {
  assertPositiveSize(size);
  const groups: T[][] = [];

  for (
    let start = 0;
    start < values.length;
    start += size
  ) {
    groups.push(values.slice(start, start + size));
  }

  return groups;
}

function windows<T>(
  values: readonly T[],
  size: number,
  step = 1
): T[][] {
  assertPositiveSize(size);
  assertPositiveSize(step);

  const output: T[][] = [];

  for (
    let start = 0;
    start + size <= values.length;
    start += step
  ) {
    output.push(values.slice(start, start + size));
  }

  return output;
}

function splitWhen<T>(
  values: readonly T[],
  isSeparator: Predicate<T>
): T[][] {
  const groups: T[][] = [];
  let current: T[] = [];

  for (const item of values) {
    if (isSeparator(item)) {
      groups.push(current);
      current = [];
    } else {
      current.push(item);
    }
  }

  groups.push(current);
  return groups;
}

function groupAdjacentBy<T, K>(
  values: readonly T[],
  keyOf: (value: T) => K,
  sameKey: (a: K, b: K) => boolean = Object.is
): T[][] {
  const output: T[][] = [];
  let group: T[] = [];
  let lastKey: K | undefined;
  let hasLast = false;

  for (const item of values) {
    const key = keyOf(item);

    if (hasLast && !sameKey(lastKey as K, key)) {
      output.push(group);
      group = [];
    }

    group.push(item);
    lastKey = key;
    hasLast = true;
  }

  if (hasLast) output.push(group);
  return output;
}

function* takeIterable<T>(
  source: Iterable<T>,
  count: number
): Generator<T, void, unknown> {
  assertCount(count);
  if (count === 0) return;

  let emitted = 0;

  for (const item of source) {
    yield item;
    emitted++;

    if (emitted >= count) return;
  }
}

function* dropIterable<T>(
  source: Iterable<T>,
  count: number
): Generator<T, void, unknown> {
  assertCount(count);
  let dropped = 0;

  for (const item of source) {
    if (dropped < count) {
      dropped++;
      continue;
    }

    yield item;
  }
}

function* takeWhileIterable<T>(
  source: Iterable<T>,
  predicate: Predicate<T>
): Generator<T, void, unknown> {
  for (const item of source) {
    if (!predicate(item)) return;
    yield item;
  }
}

function* dropWhileIterable<T>(
  source: Iterable<T>,
  predicate: Predicate<T>
): Generator<T, void, unknown> {
  let dropping = true;

  for (const item of source) {
    if (dropping && predicate(item)) continue;

    dropping = false;
    yield item;
  }
}

function* countFrom(
  start: number
): Generator<number, void, unknown> {
  let current = start;

  while (true) {
    yield current;
    current++;
  }
}

function throwsRangeError(action: () => unknown): boolean {
  try {
    action();
    return false;
  } catch (error: unknown) {
    return error instanceof RangeError;
  }
}

function runDemo(): void {
  const input = [2, 4, 7, 8, 10];
  const original = [...input];
  const even: Predicate<number> = n => n % 2 === 0;

  check(sameValues(take(input, 2), [2, 4]),
    "take by count wrong");
  check(sameValues(drop(input, 2), [7, 8, 10]),
    "drop by count wrong");
  check(sameValues(take(input, 0), []),
    "take(0) must be empty");
  check(sameValues(drop(input, 0), input),
    "drop(0) must keep content");
  check(sameValues(take(input, 100), input),
    "take exceeding length must clamp");
  check(sameValues(drop(input, 100), []),
    "drop exceeding length must be empty");

  const two = splitAt(input, 2);
  check(sameValues(two.prefix, [2, 4]),
    "splitAt.prefix wrong");
  check(sameValues(two.rest, [7, 8, 10]),
    "splitAt.rest wrong");

  check(sameValues(takeWhile(input, even), [2, 4]),
    "takeWhile wrong");
  check(sameValues(dropWhile(input, even), [7, 8, 10]),
    "dropWhile wrong");
  check(sameValues(input.filter(even), [2, 4, 8, 10]),
    "global filter wrong");

  const split = span(input, even);
  check(sameValues(split.prefix, [2, 4]),
    "span.prefix wrong");
  check(sameValues(split.rest, [7, 8, 10]),
    "span.rest wrong");

  const stopping = breakAt([1, 3, 0, 5], n => n === 0);
  check(sameValues(stopping.prefix, [1, 3]),
    "breakAt.prefix wrong");
  check(sameValues(stopping.rest, [0, 5]),
    "breakAt must keep delimiter in rest");

  check(sameValues(takeRight(input, 2), [8, 10]),
    "takeRight wrong");
  check(sameValues(dropRight(input, 2), [2, 4, 7]),
    "dropRight wrong");
  check(sameValues(takeRight(input, 0), []),
    "takeRight(0) must be empty");
  check(sameValues(dropRight(input, 0), input),
    "dropRight(0) wrong");

  const halves = partition(input, even);
  check(sameValues(halves.accepted, [2, 4, 8, 10]),
    "partition.accepted wrong");
  check(sameValues(halves.rejected, [7]),
    "partition.rejected wrong");

  const chunks = chunk([1, 2, 3, 4, 5], 2);
  check(
    JSON.stringify(chunks)
      === JSON.stringify([[1, 2], [3, 4], [5]]),
    "chunk wrong or dropped trailing chunk"
  );

  const sliding = windows([1, 2, 3, 4, 5], 3, 2);
  check(
    JSON.stringify(sliding)
      === JSON.stringify([[1, 2, 3], [3, 4, 5]]),
    "windows wrong"
  );
  check(windows([1, 2], 3).length === 0,
    "No full window must be empty");

  const segments = splitWhen([0, 1, 0, 0], n => n === 0);
  check(
    JSON.stringify(segments)
      === JSON.stringify([[], [1], [], []]),
    "splitWhen did not retain empty segments"
  );
  check(JSON.stringify(splitWhen([], n => n === 0))
      === JSON.stringify([[]]),
    "splitWhen([]) must be [[]] per contract");

  const runs = groupAdjacentBy(
    ["OPEN", "OPEN", "PAID", "PAID", "OPEN"],
    status => status
  );
  check(
    JSON.stringify(runs) === JSON.stringify([
      ["OPEN", "OPEN"],
      ["PAID", "PAID"],
      ["OPEN"]
    ]),
    "groupAdjacentBy merged non-adjacent groups"
  );

  // Lazy sequence can be infinite; consumer bounds finitely.
  const lazyFive = Array.from(
    takeIterable(countFrom(1), 5)
  );
  check(sameValues(lazyFive, [1, 2, 3, 4, 5]),
    "takeIterable on infinite source wrong");

  const lazyAfterDrop = Array.from(
    takeIterable(
      dropIterable(countFrom(1), 5),
      3
    )
  );
  check(sameValues(lazyAfterDrop, [6, 7, 8]),
    "dropIterable + takeIterable wrong");

  let generatorStarted = 0;

  function* watched(): Generator<number, void, unknown> {
    generatorStarted++;
    yield 123;
  }

  const zero = Array.from(takeIterable(watched(), 0));
  check(zero.length === 0 && generatorStarted === 0,
    "takeIterable(0) must not pull source");

  let pulled = 0;

  function* counted(): Generator<number, void, unknown> {
    for (const n of [2, 4, 7, 8]) {
      pulled++;
      yield n;
    }
  }

  const lazyPrefix = Array.from(
    takeWhileIterable(counted(), even)
  );
  check(sameValues(lazyPrefix, [2, 4]),
    "takeWhileIterable wrong");
  check(pulled === 3,
    "takeWhile must pull first failing item");

  const lazyRest = Array.from(
    dropWhileIterable([2, 4, 7, 8, 10], even)
  );
  check(sameValues(lazyRest, [7, 8, 10]),
    "dropWhileIterable wrong");

  // Properties across multiple sequences and valid counts.
  const cases: readonly (readonly number[])[] = [
    [],
    [1],
    [1, 1, 2],
    [2, 4, 7, 8, 10],
    [0, -1, 3, 3, 6, 8]
  ];

  for (const values of cases) {
    for (let n = 0; n <= values.length + 3; n++) {
      const joined = [
        ...take(values, n),
        ...drop(values, n)
      ];

      check(sameValues(joined, values),
        "take ++ drop must preserve sequence");
      check(
        take(values, n).length === Math.min(n, values.length),
        "take length invariant"
      );
      check(
        drop(values, n).length
          === Math.max(0, values.length - n),
        "drop length invariant"
      );
    }

    const selected = span(values, even);

    check(
      sameValues(
        [...selected.prefix, ...selected.rest],
        values
      ),
      "span must preserve contents when joined"
    );
    check(selected.prefix.every(even),
      "Every element in prefix must satisfy even");
    check(
      selected.rest.length === 0
        || !even(selected.rest[0] as number),
      "first rest element must fail even"
    );

    const groups = chunk(values, 2);
    check(sameValues(groups.flat(), values),
      "flatten(chunk) must return original sequence");
  }

  check(
    throwsRangeError(() => take(input, -1)),
    "take(-1) must reject"
  );
  check(
    throwsRangeError(() => drop(input, 1.5)),
    "drop(1.5) must reject"
  );
  check(
    throwsRangeError(() => chunk(input, 0)),
    "chunk size 0 must reject"
  );
  check(
    throwsRangeError(() => windows(input, 2, 0)),
    "windows step 0 must reject"
  );
  check(
    throwsRangeError(() => take(input, Infinity)),
    "take(Infinity) must reject"
  );

  check(sameValues(input, original),
    "Transformation mutated input");

  // Array copied, yet object elements still share references.
  const item = { id: "X" };
  const objects = [item];
  const copy = take(objects, 1);

  check(copy !== objects, "Root array must differ");
  check(copy[0] === item,
    "slice/take keeps object references");

  console.log(
    "PASS: count/predicate cuts, segments, lazy iterables, laws"
  );
  console.log("take(2): " + take(input, 2).join(","));
  console.log(
    "span(even): ["
    + split.prefix.join(",")
    + "] | ["
    + split.rest.join(",")
    + "]"
  );
  console.log("chunk(2): " + JSON.stringify(chunks));
  console.log("lazy after drop(5): "
    + lazyAfterDrop.join(","));
}

runDemo();
```

### 24.1. Running the Program

Once a compatible TypeScript compiler and Node.js are installed, compile and run:

```bash
tsc --strict --target ES2020 --lib ES2020,DOM CollectionCutsDemo.ts
node CollectionCutsDemo.js
```

`DOM` in `--lib` provides type definitions for `console` when `@types/node` is not installed. Node.js projects with `@types/node` typically configure different environment libs; adjust `tsconfig` for real projects.

Expected output:

```text
PASS: count/predicate cuts, segments, lazy iterables, laws
take(2): 2,4
span(even): [2,4] | [7,8,10]
chunk(2): [[1,2],[3,4],[5]]
lazy after drop(5): 6,7,8
```

### 24.2. Properties Verified by the Program

- **Count semantics:** `0`, exceeding length, negative, fractional, and infinity.
- **Not confusing `filter` with prefix selection** on sequences with matching items after a failing item.
- **`splitAt`/`span`:** both halves rejoin to the exact original sequence.
- **Keeping delimiter in `breakAt.rest`**, while **dropping delimiters in `splitWhen`** per each contract.
- **Chunk/window:** positive sizes, shorter trailing chunk, full windows with step.
- **Runs:** not merging non-adjacent groups sharing a key.
- **Lazy:** finite extraction from infinite generators; `takeIterable(0)` does not pull the source; `takeWhileIterable` consumes the first failing item.
- **Non-interference:** original input array unchanged; array copy still shares object element references.
- **Properties:** verified across multiple counts and datasets instead of a single example.

### 24.3. Limitations of the Demo

- Array operations assume **dense sequences** and stable elements; sparse arrays, proxies, and side-effecting getters require separate contracts.
- `sameValues` uses `Object.is` per element and is not a general deep-equality library.
- `assertCount` throws `RangeError` on caller contract violations; untrusted API data should be decoded/validated at boundaries.
- No cap on materialized size for huge sources; callers must enforce quotas.
- Uses no real network/files, nor demonstrates cancellation or backpressure.
- Does not benchmark CPU/heap costs; performance claims require profiling.
- With one-shot generator sources, never reuse the source once a cut consumes or closes it.

## 25. Testing Strategy: Right Boundaries, Right Laws, and Right Call Timing

A slicing function can work on "happy" inputs yet fail on `0`, the last element, empty sequences, duplicates, mid-sequence predicate failures, or single-pass sources.

### 25.1. Count-Based Test Matrix

| Source | Count | `take` | `drop` |
| --- | ---: | --- | --- |
| `[]` | 0 | `[]` | `[]` |
| `[]` | 5 | `[]` | `[]` |
| `[A]` | 0 | `[]` | `[A]` |
| `[A]` | 1 | `[A]` | `[]` |
| `[A,B,C]` | 2 | `[A,B]` | `[C]` |
| `[A,B,C]` | 3 | `[A,B,C]` | `[]` |
| `[A,B,C]` | 7 | `[A,B,C]` | `[]` |
| `[A,A,B]` | 2 | `[A,A]` | `[B]` |

For invalid counts such as `-1`, `0.5`, `NaN`, and `Infinity`, tests expect **`RangeError`** per the chosen contract.

### 25.2. Condition-Based Test Matrix

Given `xs = [2, 4, 7, 8]` and `p(x)` as "x is even":

| Operation | Expected | Note |
| --- | --- | --- |
| `takeWhile(p, xs)` | `[2, 4]` | Stops before `7` |
| `dropWhile(p, xs)` | `[7, 8]` | Keeps `8` despite being even |
| `filter(p, xs)` | `[2, 4, 8]` | Checks entire sequence |
| `span(p, xs)` | `([2, 4], [7, 8])` | Two halves at one boundary |
| `breakAt(x => x === 7, xs)` | `([2, 4], [7, 8])` | Element `7` stays in suffix |

Also test three edge cases: predicate failing on the very first element, holding on every element, and empty sequence.

### 25.3. Property-Based Testing

For random dense arrays and valid `n ≥ 0`:

```text
take(n,xs) ++ drop(n,xs) == xs
take(n,xs).length == min(n, xs.length)
drop(n,xs).length == max(0, xs.length - n)
span(p,xs).prefix ++ span(p,xs).rest == xs
flatten(chunk(xs,size)) == xs, if size > 0
```

Pick value comparison appropriate to `T`. For objects, test domain equality (ID/value object) or reference identity when verifying **structural sharing**, instead of assuming `JSON.stringify` is reliable deep equality in all cases.

### 25.4. Verifying Short-Circuiting

A predicate **instrumented specifically inside a test** can log calls:

```ts
const seen: number[] = [];

const prefix = takeWhile([2, 4, 7, 8], value => {
  seen.push(value);
  return value % 2 === 0;
});

// prefix = [2,4]
// seen   = [2,4,7]
```

This is a **test-code side effect to observe execution**; do not put such counting/logging inside business callbacks if algebraic laws must hold.

### 25.5. Testing Lazy Sequences

An instrumented generator can verify:
- `takeIterable(0)` does not pull from the source when materialized.
- `takeIterable(3)` does not request a fourth element from the source.
- `takeWhileIterable(p)` can **pull the first failing element** to detect the boundary.
- Early-closed generators run `finally` cleanup per the iterator contract.
- Infinite sources are materialized only **after** applying a finite bound.

If a test relies on exact call counts of a custom iterator, verify generator/`for...of` contracts and how the consumer calls `next` and `return`.

### 25.6. Testing Non-Mutation of Inputs and Aliasing

Save snapshots of the array and inner objects before calling. Verify:
- Source array order is unchanged.
- No elements added to or removed from the source.
- Helper returns a new array per contract.
- Object elements may still share references unless cloning is part of the contract.
- If deeply immutable snapshots are required, test copy/ownership boundaries accordingly.

### 25.7. Mutation Tests

Intentionally introduce faults to check test coverage:
- Change `slice(0, n)` to `slice(0, n + 1)`.
- Change `takeWhile`'s `break` to `continue`.
- Implement `dropWhile` as `filter(!p)`.
- Use `slice(-n)` without handling `n = 0`.
- Let `chunk(size = 0)` pass validation.
- Drop `start + size <= length` in `windows`.
- Have `splitWhen` drop empty segments when the contract keeps them.
- Let `groupAdjacentBy` merge non-adjacent groups.
- Share one one-shot generator to build two independent halves.
- Put `Array.from` before `takeIterable` on an infinite source.

A solid test suite catches all of these mutations rather than merely checking syntax.

## 26. Common Pitfalls

1. **"Collections in this chapter always mean `Set`."** No: `take`/`drop` focus on **ordered sequences that can contain duplicates**.
2. **"`take(3)` takes three distinct values."** No: it takes the first three **positions**.
3. **"`drop(3)` removes all values equal to 3."** No: it drops the first three positions.
4. **"`take` is a built-in method on every JS `Array`."** No: in this lesson it is a custom helper; some libraries offer similar APIs.
5. **"`take(-1)` has one universal meaning."** No: library-dependent; our contract rejects it.
6. **"`slice(-2)` takes the first two elements."** Wrong: it typically takes the **last two elements**.
7. **"`slice(start, end)` includes `end`."** No: `end` is exclusive.
8. **"`slice` mutates the original array."** No: `splice` mutates the original array by standard contract.
9. **"`splice` is an immutable slice."** No: it mutates the source.
10. **"`slice` deep-copies inner objects."** No: object elements retain original references.
11. **"`takeWhile` and `filter` are equivalent."** Wrong whenever the predicate turns false and later turns true again.
12. **"`dropWhile` drops all matching elements everywhere."** No: it drops only the contiguous leading **prefix**.
13. **"`takeWhile` keeps checking after the first failing element."** Not under prefix semantics.
14. **"`dropWhile` must evaluate the predicate on every remaining element."** No: past the boundary it keeps the whole suffix.
15. **"`span` splits into matching/non-matching groups regardless of position."** No: it splits at one boundary.
16. **"`partition` preserves overall order if both groups are joined."** Not in general: it preserves order only **within each group**.
17. **"`breakAt` always drops the delimiter."** No: our definition keeps the delimiter at the start of `rest`.
18. **"This lesson's `splitWhen` keeps delimiters."** No: delimiters are dropped and empty segments are retained.
19. **"Empty segments between consecutive delimiters are a bug."** No: that choice can intentionally represent missing fields.
20. **"`chunk([])` and `splitWhen([])` must return the same shape."** No: `[]` and `[[]]` respectively under our contracts.
21. **"`chunk(size = 0)` simply returns an empty list."** No: typical loops fail to advance; it must be rejected.
22. **"`chunk` and `windows` are the same kind of split."** No: windows can overlap.
23. **"`windows` always includes a partial trailing window."** No: our function returns full windows only.
24. **"`takeRight(xs, 0)` equals `xs.slice(-0)`."** No: `slice(-0)` returns the entire sequence.
25. **"Taking the last elements of an infinite stream is finite."** No: there is no end to reach.
26. **"Just calling `take(10)` authorizes 10 records."** No: access control must be enforced independently.
27. **"`take(10)` returns the 10 newest events on any source."** No: data order must be guaranteed first.
28. **"Offset pagination never duplicates or skips rows when the DB changes."** No: snapshots or cursor/keyset pagination are required.
29. **"A predicate callback cannot have side effects."** It can still mutate globals or do I/O despite function syntax.
30. **"The `takeWhile ++ dropWhile` law holds for call-dependent predicates."** Not guaranteed: the two calls can find different boundaries.
31. **"Local builder mutation makes every function impure."** Not if state never leaks and value results stay deterministic.
32. **"All `Array` pipelines are lazy."** No: `map`/`filter`/`slice` on arrays are eager.
33. **"`Array.from` on an infinite `Iterable` followed by `slice` still terminates."** No: `Array.from` tries to drain the entire source first.
34. **"`takeIterable(5)` always pulls the entire source then picks 5."** No: generators can stop after yielding the needed items.
35. **"`takeWhileIterable` never reads an un-yielded element."** Wrong: it must read the first element failing the predicate.
36. **"A generator object can be reused from the start arbitrarily."** No: generators are typically one-shot.
37. **"`[takeIterable(source, n), dropIterable(source, n)]` automatically creates two independent branches."** Wrong when `source` is a one-shot iterator.
38. **"Early exit from a generator needs no cleanup."** It may need to close resources and trigger `finally`/`return()`.
39. **"`filter(async predicate)` automatically awaits Promises."** Wrong: `Array.filter` is synchronous.
40. **"`Promise.all` caps concurrency and cancels sibling tasks on rejection."** Neither is true.
41. **"Generating all sliding windows always uses `O(n)` memory."** Cloning each window can cost `size × windowCount`.
42. **"Taking 10 items with `filter(...).slice(0, 10)` stops at the 10th match."** No: `filter` typically scans the whole source.
43. **"Sparse data behaves like dense data across all iterators and `Array` methods."** No: holes differ semantically from `undefined` values.
44. **"Chunking data into batches automatically provides transactions, retries, and idempotency."** No: those belong to the shell.
45. **"`groupAdjacentBy` equals global `groupBy`."** No: it groups only **contiguous runs**.
46. **"Equal result array contents mean identical object reference with input."** No: content equality and reference identity are distinct.
47. **"Output count always equals `count` even on short sources."** No: `take` does not pad.
48. **"A Big-O formula proves real-world latency."** No: allocations, GC, cache, I/O, and scale matter too.

## 27. Practice Exercises

**Exercise 1 — Prediction.** Given `xs = [1, 1, 2, 3, 5]`, compute `take(xs, 3)` and `drop(xs, 3)`. Why can results still contain duplicates?

**Exercise 2 — Count = 0.** Compute `take(xs, 0)`, `drop(xs, 0)`, and `splitAt(xs, 0)`. What do they return when `xs = []`?

**Exercise 3 — Count exceeding length.** Given `xs = [10, 20]`, compute `take(xs, 100)`, `drop(xs, 100)`, and `splitAt(xs, 100)`.

**Exercise 4 — Negative count.** Under this lesson's contract, what must `take(xs, -1)` do? Why not pass `-1` straight to `slice`?

**Exercise 5 — Fractions and `NaN`.** Why reject `1.5` and `NaN` in an API taking an **element count**?

**Exercise 6 — Concatenation law.** Prove `take(n, xs) ++ drop(n, xs) = xs` positionally for `n ≥ 0`.

**Exercise 7 — `slice`/`splice`.** Write two snippets: extract indices `1..2` without mutating the source, and remove indices `1..2` **mutating** a copy of the source.

**Exercise 8 — Prefix vs. `filter`.** Given `[2, 4, 7, 8, 10]`, predict `takeWhile(even)`, `dropWhile(even)`, and `filter(even)`.

**Exercise 9 — Failing immediately.** Given `[7, 2, 4]`, predict `takeWhile(even)` and `dropWhile(even)`. Explain.

**Exercise 10 — Always-true predicate.** Given `[2, 4, 6]` and `even`, compute `span(even)`. How many predicate calls are needed in a single-pass boundary search?

**Exercise 11 — Impure predicate.** Write a counter-based predicate returning different results across calls. Why can calling `takeWhile` and `dropWhile` separately break the rejoining law?

**Exercise 12 — `breakAt`.** Given `[10, 20, 0, 30]` and `x === 0`, state `prefix` and `rest`. Which side holds `0`?

**Exercise 13 — Inclusive stop.** Design `takeUntilInclusive(xs, p)` including the first element satisfying `p`; how does it differ from `breakAt`?

**Exercise 14 — `partition`.** Given `[2, 4, 7, 8]` and an even predicate, compute `accepted` and `rejected`. Why does concatenating them not necessarily match input?

**Exercise 15 — `takeRight`.** Write a function taking the last `n` elements handling `n = 0` properly. Point out the `slice(-0)` bug.

**Exercise 16 — `dropRight`.** Given `[1, 2, 3, 4]` and `n = 3`, compute output. What if `n = 5`?

**Exercise 17 — `chunk`.** Compute `chunk([1, 2, 3, 4, 5], 2)` and `chunk([], 2)`. How must `size = 0` be handled?

**Exercise 18 — Sliding windows.** Given `[1, 2, 3, 4, 5]`, compute `windows(size = 3, step = 1)` and `windows(size = 3, step = 2)`.

**Exercise 19 — Window count.** With `m = 11`, `size = 4`, `step = 3`, how many full windows exist? What are their start indices?

**Exercise 20 — `splitWhen`.** With `[0, 1, 0, 0]` and delimiter `0`, what is the output under the keep-empty-segments contract?

**Exercise 21 — Preserving delimiters.** If delimiters must be kept, should you use this lesson's `splitWhen` directly? Propose an appropriate output shape.

**Exercise 22 — Adjacent runs.** Split `[A, A, B, B, A]` by identity key. Why don't the two `A` runs merge into one?

**Exercise 23 — `undefined` values.** When writing `groupAdjacentBy`, why shouldn't `previousKey === undefined` alone detect whether a previous item existed?

**Exercise 24 — Lazy infinite.** Write a generator yielding `1, 2, 3, ...` and take the first 5 numbers with `takeIterable`. Why can't `Array.from` be called before cutting?

**Exercise 25 — Lazy drop/take.** Evaluate `Array.from(takeIterable(dropIterable(countFrom(1), 3), 4))`.

**Exercise 26 — Lazy stopping point.** In `takeWhileIterable([2, 4, 7, 8], even)`, how many source elements are pulled, and which pulled element does not appear in the output?

**Exercise 27 — One-shot iterators.** Explain why two iterables built from the same generator do not automatically act as two independent branches of `splitAt`.

**Exercise 28 — Async predicates.** Why is `array.filter(async x => await check(x))` wrong? Propose a fix for finite arrays and one risk of `Promise.all`.

**Exercise 29 — Pipeline optimization.** If only the first 10 products satisfying a predicate in a huge source are needed, why can `filter(p).slice(0, 10)` do more work than an early-stopping traversal?

**Exercise 30 — Synthesis.** An API reads events ordered by timestamp/ID, batches 100 items at a time, and stops when encountering the first error event. Design the pipeline with clear pure-core/imperative-shell boundaries, choosing among `chunk`, `takeWhile`/lazy `take`, validation, and necessary tests.

### Suggested Answers

- **Exercise 1:** `take(xs, 3) = [1, 1, 2]`, `drop(xs, 3) = [3, 5]`; sequences preserve positions and duplicates.
- **Exercise 2:** `take(0) = []`, `drop(0) = xs`, `splitAt(0) = {prefix: [], rest: xs}`; for `xs = []`, both halves are empty.
- **Exercise 3:** `[10, 20]`, `[]`, `{prefix: [10, 20], rest: []}`.
- **Exercise 4:** Throw `RangeError`; `slice(-1)` indexes from the end, distinct from a negative count.
- **Exercise 5:** Counts are non-negative integers; `NaN`/fractions make boundaries undefined under the contract and can be silently coerced by runtimes.
- **Exercise 6:** Splitting at `k = min(n, length)`, prefix covers `[0, k)` and rest covers `[k, length)`. Concatenating restores the exact original sequence.
- **Exercise 7:** `const chosen = xs.slice(1, 3)`; `const copy = [...xs]; const removed = copy.splice(1, 2)`.
- **Exercise 8:** `[2, 4]`, `[7, 8, 10]`, and `[2, 4, 8, 10]`.
- **Exercise 9:** `takeWhile = []`; `dropWhile = [7, 2, 4]` because `7` fails immediately without checking `2`/`4` again.
- **Exercise 10:** `{prefix: [2, 4, 6], rest: []}`; predicate runs three times, once per element.
- **Exercise 11:** A predicate using `let calls = 0; return ++calls <= 2`; separate calls to `takeWhile` and `dropWhile` see different counter states and find different boundaries.
- **Exercise 12:** `prefix = [10, 20]`, `rest = [0, 30]`; delimiter `0` is in `rest`.
- **Exercise 13:** Iterate sequentially, push `item` to output before checking `p(item)`, stop immediately if true; result includes the sentinel.
- **Exercise 14:** `accepted = [2, 4, 8]`, `rejected = [7]`; concatenating gives `[2, 4, 8, 7]`, differing from input.
- **Exercise 15:** `values.slice(Math.max(0, values.length - n))` after validating `count`; `slice(-0)` returns the whole sequence, wrong for `takeRight(0)`.
- **Exercise 16:** `dropRight([1, 2, 3, 4], 3) = [1]`; for `5`, returns `[]`.
- **Exercise 17:** `[[1, 2], [3, 4], [5]]` and `[]`; `size = 0` throws `RangeError`.
- **Exercise 18:** Step 1: `[[1, 2, 3], [2, 3, 4], [3, 4, 5]]`. Step 2: `[[1, 2, 3], [3, 4, 5]]`.
- **Exercise 19:** `floor((11 - 4) / 3) + 1 = 3`, start indices `0, 3, 6`.
- **Exercise 20:** `[[], [1], [], []]`, keeping leading/trailing empty segments and the one between consecutive delimiters.
- **Exercise 21:** No, `splitWhen` drops delimiters. Return `{segment, delimiterAfter}` or a typed token stream if delimiters must be retained.
- **Exercise 22:** `[[A, A], [B, B], [A]]` because runs are **contiguous**, not global by key.
- **Exercise 23:** `undefined` can be a valid key; use a boolean `hasPrevious` or tagged state to separate "unset" from "key is `undefined`."
- **Exercise 24:** `function* countFrom(n) { while (true) yield n++; }` and `Array.from(takeIterable(countFrom(1), 5))`. `Array.from(countFrom(1))` never terminates.
- **Exercise 25:** `[4, 5, 6, 7]`.
- **Exercise 26:** Pulls `2, 4, 7`: 3 elements read, `7` is not yielded because it fails the predicate. `8` is never pulled.
- **Exercise 27:** Generator objects hold a mutable cursor and can be closed on early exit; buffer/tee or materialize per policy.
- **Exercise 28:** Synchronous `filter` treats Promises as truthy; use `Promise.all(values.map(check))` then filter by flags if concurrent execution is allowed. Large workloads need concurrency limits and cancellation policies.
- **Exercise 29:** `filter` inspects the entire sequence before `slice`; taking the first 10 matches can stop as soon as 10 matches are found.
- **Exercise 30:** Shell handles decoding/auth, obtains an ordered/cursor stream, applies quotas/cancellation; core cuts valid data with `takeWhile` and batches with `chunk(100)` or streaming batching. Requests, retries/idempotency, commits, timeouts, and logs live in the shell; test ordering, stop-on-error, no dropped/duplicate records, partial batches, and memory limits.

## 28. API Selection and Design Contract Checklist

When reading a requirement to "take, drop, or split a sequence", determine in order:

1. **What is the source?** Dense array, one-shot `Iterable`, `AsyncIterable`, database query, or sorted result?
2. **Is order defined?** If not, "first/last" usually has no stable meaning.
3. **Is the boundary a count or a condition?** Count → `take`/`drop`/`splitAt`. Leading condition → `takeWhile`/`dropWhile`/`span`.
4. **Global selection or prefix selection?** `filter`/`partition` differ from prefix cutting.
5. **Need one segment or both halves?** `span`/`splitAt` return both halves sharing one boundary.
6. **Keep or drop delimiters?** Critical for parsing and stream protocols.
7. **Can data be infinite?** Avoid materializing before bounding.
8. **Is the source re-iterable?** Do not split a one-shot generator across two consumers.
9. **Are count/size/step validated and bounded?** Validate integers and enforce quotas.
10. **Any risk of side effects in predicates?** If so, call order and counts need explicit contracts; better yet, move side effects to the shell.
11. **Are non-interference or deeply immutable snapshots needed?** `slice` copies only the array, not inner objects.
12. **Are benchmarks needed?** Measure CPU, allocations, GC, throughput, or latency on real workloads, not just Big-O.

### 28.1. Quick Selection Table

| Goal | Appropriate Transformation |
| --- | --- |
| First N items | `take` |
| Skip first N items | `drop` |
| Split at index N | `splitAt` |
| Contiguous prefix satisfying `p` | `takeWhile` |
| Suffix after prefix satisfying `p` | `dropWhile` |
| Split at first point where `p` is false | `span` |
| Split right before first point where `stop` is true | `breakAt` |
| All items satisfying `p` anywhere | `filter` |
| Two groups matching/failing `p` globally | `partition` |
| Last N items of a finite sequence | `takeRight` |
| Drop last N items of a finite sequence | `dropRight` |
| Non-overlapping fixed-size segments | `chunk` |
| Potentially overlapping sliding windows | `windows` |
| Segments separated by delimiters | `splitWhen` |
| Contiguous runs sharing a key | `groupAdjacentBy` |
| Bounded slice of a lazy stream | `takeIterable` or `takeAsync` |

### 28.2. Template for Documenting a Design Decision

```text
Use case name:
Data ordering guaranteed by:
Source type (Array / Iterable / AsyncIterable):
Boundary definition (inclusive/exclusive):
Valid count/size/step and quota:
Meaning of [] / missing delimiter:
Keep or drop separator elements:
Is input mutation allowed:
Element immutability level:
Re-iterable or single-pass source:
Stop / error / cancellation conditions:
Tested laws and edge cases:
Resources to measure in production:
```

A sequence-cutting API with an explicit contract is far more valuable than multiple similarly named helpers that each handle negative values, delimiters, and empty inputs differently.

## Conclusion

**Taking, dropping, and splitting sequences** are foundational transformations in Functional Programming, yet their meaning depends on **ordering, stopping criteria, and source contracts**. `take`/`drop` split by **count**; `takeWhile`/`dropWhile` split by **contiguous leading predicate match**; `filter`/`partition` select **across the whole sequence**. `splitAt` and `span` express complementary halves clearly; `chunk`, `windows`, `splitWhen`, and `groupAdjacentBy` extend splitting into multi-segment operations with distinct semantics.

When writing production code, distinguish **copying an array** from **deeply immutable snapshots**, distinguish **eager `Array`s** from **lazy `Iterable`s**, and remember that generators can be **consumed only once**. Keep predicates pure so laws like `take ++ drop = xs` and `span.prefix ++ span.rest = xs` stay trustworthy. For async sources, networking, authorization, and infrastructure errors, keep side effects in the orchestration layer rather than hiding them inside sequence-cutting callbacks.

Start from **exact boundary contracts**, test `0`, empty sequences, consecutive delimiters, and early-stopping predicates, and evaluate performance/streaming when scale demands it. The ultimate goal is not using the largest vocabulary of function names, but **turning sequence-processing requirements into clear, composable, testable operations that execute safely on real data**.
