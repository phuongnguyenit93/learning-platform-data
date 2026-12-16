# Collecting Results When Processing Multiple Fallible Items

## 1. The problem: multiple items, multiple ways to fail

In Functional Programming, a transformation is commonly expressed by a pure function `f: A → B`. When the input is a list `Array<A>`, `map` applies `f` across every element to yield `Array<B>`. Yet if each element **can fail**, the function type is no longer `A → B` and may instead be:

```text
validate : A → Result<B, E>
parse    : String → Option<Number>
```

Calling `map(validate)` on a list produces an **array of per-element results**:

```text
Array<A> ── map(validate) ──> Array<Result<B, E>>
```

This is a valid structure, yet another business step may require **a single combined outcome**:

```text
Result<Array<B>, E>
```

The two shapes answer two different questions:

- **`Array<Result<B,E>>`:** Which elements succeeded, and which failed? Continues tracking per-position details.
- **`Result<Array<B>,E>`:** Did the entire operation succeed? If so, give the array of `B` values; if it failed, give error `E`.

When multiple elements are invalid, another major decision arises: **return only the first error** or **collect all errors**? If partial success is accepted, we instead need a report holding both valid items and errors.

This lesson belongs to the **Errors and Missing Values** chapter, connecting `Result` and `Option` with `map`, `fold`, `sequence`, `traverse`, Monad/Applicative, and side-effect control in software design. We use TypeScript with custom-defined data types for illustration; this is not a built-in JavaScript `Result` API.

### Objectives

After this lesson, you can:

1. Distinguish `map` from `sequence`, `traverse`, and grouping into successes/failures.
2. Write **fail-fast**, **accumulate-all**, and **partial success** collection operations.
3. Accurately explain differences among **missing values**, **known errors**, **exceptions**, and **rejected Promises**.
4. Preserve input order, row indices, and error causes in reports.
5. Choose sequential or concurrent execution matching data dependencies and side effects.
6. Verify critical invariants before processing real data.

## 2. The `Result` model before aggregating multiple outcomes

To express a fallible operation, we use the sum type `Result<T,E>`:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function ok<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function err<E>(error: E): Result<never, E> {
  return { ok: false, error };
}

function mapResult<A, B, E>(
  result: Result<A, E>,
  f: (value: A) => B,
): Result<B, E> {
  return result.ok
    ? ok(f(result.value))
    : result;
}
```

`ok(value)` carries a success value; `err(error)` carries the failure reason. `mapResult` invokes the callback only on the success branch, leaving the error branch untouched.

Example of a simple parser:

```ts
type ParseError = Readonly<{
  code: "invalid_positive_integer";
  input: string;
}>;

function parsePositiveInt(
  text: string,
): Result<number, ParseError> {
  if (!/^[1-9][0-9]*$/.test(text)) {
    return err({ code: "invalid_positive_integer", input: text });
  }

  const n = Number(text);

  return Number.isSafeInteger(n)
    ? ok(n)
    : err({ code: "invalid_positive_integer", input: text });
}

parsePositiveInt("12"); // ok(12)
parsePositiveInt("0");  // err({ code: ..., input: "0" })
parsePositiveInt("abc"); // err({ code: ..., input: "abc" })
```

We deliberately accept only unsigned decimal positive integers without leading zeros. This is the **example's parsing policy**, not a mandatory standard for every system. It prevents accidentally accepting strings like `"2e3"`, `" 2 "`, or numbers exceeding exact integer precision.

### 2.1. `map` on an array does not aggregate the batch

```ts
const rawValues = ["12", "bad", "7", "0"];

const processed = rawValues.map(parsePositiveInt);
// [
//   ok(12),
//   err({ code: ..., input: "bad" }),
//   ok(7),
//   err({ code: ..., input: "0" }),
// ]
```

The output has type `Result<number, ParseError>[]`, preserving **four positions** including two successes and two errors. This works when the UI needs per-row status.

However, suppose the next step may run **only when all data is valid**. Then we need a collection operation of type:

```text
Array<Result<A,E>> → Result<Array<A>,E>
```

This transformation is typically called **`sequence`** (in supporting abstractions). When simultaneously running `f: A → Result<B,E>` and collecting results, it is called **`traverse`**.

## 3. Fail-fast collection using `sequence`

**Fail-fast** means: upon encountering the first failure in processing order, stop processing remaining elements and return that error. A version for an already-computed array of results:

```ts
function sequenceResultArray<A, E>(
  items: ReadonlyArray<Result<A, E>>,
): Result<ReadonlyArray<A>, E> {
  const values: A[] = [];

  for (const item of items) {
    if (!item.ok) return item;
    values.push(item.value);
  }

  return ok(values);
}
```

Checks:

```ts
sequenceResultArray([ok(4), ok(5)]);
// ok([4, 5])

sequenceResultArray([
  ok(4),
  err("invalid_second"),
  err("invalid_third"),
]);
// err("invalid_second")

sequenceResultArray([]);
// ok([])
```

Characteristics:

- When **every element succeeds**, returns `ok` with values in exact **input order**.
- Upon hitting the first error, returns that error; earlier collected success values **do not** appear in the final result.
- An empty list returns `ok([])`: no element violates the "all succeeded" condition.
- The function does not mutate the source array; `values` is a local accumulator.
- Time complexity is `O(k)` if the first error is at position `k`; the error-free case is `O(n)`. Auxiliary space is at most `O(n)` for collected values.

However, there is a crucial detail: given an input `Array<Result<A,E>>`, **the operations producing those Results may have already finished before `sequence` begins**. "Stopping at the first error" here refers only to **iterating and collecting the result array**, not undoing computations already executed.

### 3.1. Two snippets with identical outcomes yet different work executed

```ts
const inputs = ["12", "bad", "7"];

// parsePositiveInt runs on all three elements first:
const allComputed = inputs.map(parsePositiveInt);
const collected = sequenceResultArray(allComputed);

// collected holds the error for "bad", yet "7" was already parsed.
```

If you only want to process up to the first error, do not construct the entire `Array<Result<...>>` beforehand. Fuse the **compute step** and **collect step** with `traverse`.

## 4. Fail-fast `traverse`: process and collect in one pass

A `traverseResultArray` function takes an array of `A` and a callback `A → Result<B,E>`, returning `Result<Array<B>, E>`:

```ts
function traverseResultArray<A, B, E>(
  items: ReadonlyArray<A>,
  f: (item: A, index: number) => Result<B, E>,
): Result<ReadonlyArray<B>, E> {
  const output: B[] = [];

  for (const [index, item] of items.entries()) {
    const result = f(item, index);

    if (!result.ok) return result;

    output.push(result.value);
  }

  return ok(output);
}
```

Usage:

```ts
const parsed = traverseResultArray(
  ["12", "bad", "7"],
  (text) => parsePositiveInt(text),
);
// err({ code: "invalid_positive_integer", input: "bad" })
```

Only elements up to and including the first error are passed to the callback.

### 4.1. Why does `traverse` differ from `map(...).sequence(...)` in execution?

For **pure, terminating functions**, both approaches yield the same **final value** under fail-fast policy:

```text
traverse(f, xs)
    ≈
sequence(xs.map(f))
```

Yet in eager JavaScript, `xs.map(f)` runs the callback over the entire array upfront, while the `traverse` loop above **stops early**. If the callback logs, makes API calls, throws non-Result exceptions, or does not terminate, differences in **invocation count and execution order** become observable.

```ts
const seen: string[] = [];

const result = traverseResultArray(
  ["12", "bad", "7"],
  (text) => {
    seen.push(text);
    return parsePositiveInt(text);
  },
);

// seen is ["12", "bad"].
```

This is only a tracing example; the callback had a side effect mutating `seen`. In the **functional core**, keep parsers pure and isolate logging/instrumentation at a separate boundary.

### 4.2. Fail-fast suits mutually dependent steps

Typical suitable cases:

- Processing a sequence where a later step is meaningful only if earlier steps are valid.
- Reading ordered rows where the first error must abort the import.
- Preparing a business operation without spawning expensive work when data is already invalid.
- Scanning a large source sequentially with the ability to halt immediately on error.

Conversely, if users need to **know every error** to fix them in one go, fail-fast forces multiple re-submissions. In that case, a different contract is required.

## 5. Accumulating all errors: not stopping at the first one

Suppose a CSV file has 1,000 rows. In a single validation pass, we want to know **every invalid row and field**, rather than fixing the first error and re-uploading repeatedly. This is the **error accumulation** problem.

We need two accumulators:

1. A list of valid checked values.
2. A list of all discovered errors.

If at least one error exists, return all errors; if no errors exist, return the array of success values.

### 5.1. `traverseAll` for errors combinable into an array

```ts
function traverseAll<A, B, E>(
  items: ReadonlyArray<A>,
  f: (item: A, index: number) =>
    Result<B, ReadonlyArray<E>>,
): Result<ReadonlyArray<B>, ReadonlyArray<E>> {
  const values: B[] = [];
  const errors: E[] = [];

  for (const [index, item] of items.entries()) {
    const outcome = f(item, index);

    if (outcome.ok) {
      values.push(outcome.value);
    } else {
      errors.push(...outcome.error);
    }
  }

  return errors.length === 0
    ? ok(values)
    : err(errors);
}
```

Unlike `traverseResultArray`, this function **does not return early on error**. The callback runs for every element, even after prior errors, and errors are appended in **traversal order**.

One contract condition: the callback's error branch returns an **array of errors**; with the version above, ensure **each failure contains at least one error**, avoiding an `err([])` that adds nothing to the accumulator. If the system could return `err([])`, replace the contract with a non-empty list type or track a separate `hasFailure` flag.

### 5.2. Why use error-array concatenation?

Array concatenation has identity element `[]` and is associative:

```text
[] ++ issues = issues
issues ++ [] = issues

(a ++ b) ++ c = a ++ (b ++ c)
```

Yet concatenation is **not commutative**, because error order can matter:

```text
["row2"] ++ ["row4"] = ["row2", "row4"]
["row4"] ++ ["row2"] = ["row4", "row2"]
```

That is why **collecting all errors** is usually modeled by an error-combining **Validation/Applicative** structure rather than the default fail-fast `Result` Monad.

**Combining** multiple independent errors preserves full error info; yet data-dependent steps (e.g., needing to parse an ID before querying a product) still must be sequenced by dependency. You cannot accumulate errors from a step whose valid input does not yet exist.

## 6. Hands-on example: validating an order import table

Consider an order import template with three string fields: SKU, quantity, and unit price in VND. Each row can contain **multiple simultaneous errors**.

### 6.1. Input and validated output types

```ts
type RawRow = Readonly<{
  sku: string;
  quantity: string;
  unitPriceVnd: string;
}>;

type ValidRow = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Field = "sku" | "quantity" | "unitPriceVnd";

type RowIssue = Readonly<{
  field: Field;
  code: "required" | "invalid_positive_int" | "invalid_price";
}>;

type IndexedIssue = RowIssue & Readonly<{
  rowNumber: number;
}>;
```

We check safe integers in decimal string form to avoid accepting out-of-contract data:

```ts
function positiveInt(text: string): number | undefined {
  if (!/^[1-9][0-9]*$/.test(text)) return undefined;

  const value = Number(text);

  return Number.isSafeInteger(value)
    ? value
    : undefined;
}

function nonnegativeInt(text: string): number | undefined {
  if (!/^(0|[1-9][0-9]*)$/.test(text)) return undefined;

  const value = Number(text);

  return Number.isSafeInteger(value)
    ? value
    : undefined;
}
```

Both parsers are pure: given the same input string, they return the same number or `undefined`. `0` is allowed for **price** but disallowed for **quantity** under this example's policy.

### 6.2. Collecting multiple errors within a single row

```ts
function validateRow(
  row: RawRow,
): Result<ValidRow, ReadonlyArray<RowIssue>> {
  const issues: RowIssue[] = [];

  const sku = row.sku.trim();
  const quantity = positiveInt(row.quantity);
  const unitPriceVnd = nonnegativeInt(row.unitPriceVnd);

  if (sku.length === 0) {
    issues.push({ field: "sku", code: "required" });
  }

  if (quantity === undefined) {
    issues.push({
      field: "quantity",
      code: "invalid_positive_int",
    });
  }

  if (unitPriceVnd === undefined) {
    issues.push({
      field: "unitPriceVnd",
      code: "invalid_price",
    });
  }

  if (
    sku.length === 0 ||
    quantity === undefined ||
    unitPriceVnd === undefined
  ) {
    return err(issues);
  }

  return ok({ sku, quantity, unitPriceVnd });
}
```

This is a pure function on inputs conforming to `RawRow`; it independently checks all three fields and **accumulates errors within one row**. It returns `ok(ValidRow)` only when all three fields are valid.

`ReadonlyArray` prevents callers from mutating the error array via the type system, though TypeScript does not make arrays immutable at runtime. Inside the function, `issues` is updated locally before returning; no shared state is mutated.

### 6.3. Four sample rows

```ts
const rawRows: ReadonlyArray<RawRow> = [
  { sku: "BOOK", quantity: "2", unitPriceVnd: "120000" },
  { sku: "", quantity: "-1", unitPriceVnd: "abc" },
  { sku: "PEN", quantity: "3", unitPriceVnd: "15000" },
  { sku: "BOOK", quantity: "0", unitPriceVnd: "10000" },
];
```

Validation outcomes:

| Row | Status | Errors |
| --- | --- | --- |
| 1 | Success | None |
| 2 | Failure | Missing `sku`, invalid quantity, invalid unit price |
| 3 | Success | None |
| 4 | Failure | Invalid quantity |

Assume UI row numbers start at **1**, rather than 0-based array indices. Error codes are kept in a structure carrying `rowNumber`, `field`, and `code` for easy rendering, filtering, and testing.

### 6.4. Collecting all errors across all rows

```ts
function validateAllRows(
  rows: ReadonlyArray<RawRow>,
): Result<ReadonlyArray<ValidRow>, ReadonlyArray<IndexedIssue>> {
  return traverseAll(
    rows,
    (row, index): Result<
      ValidRow,
      ReadonlyArray<IndexedIssue>
    > => {
      const checked = validateRow(row);

      if (checked.ok) return checked;

      return err(
        checked.error.map((issue) => ({
          ...issue,
          rowNumber: index + 1,
        })),
      );
    },
  );
}

const allRows = validateAllRows(rawRows);
// err([
//   { rowNumber: 2, field: "sku", code: "required" },
//   { rowNumber: 2, field: "quantity", code: "invalid_positive_int" },
//   { rowNumber: 2, field: "unitPriceVnd", code: "invalid_price" },
//   { rowNumber: 4, field: "quantity", code: "invalid_positive_int" },
// ])
```

Across the four sample rows, there are **4 errors from 2 rows**. All are collected in a single pass.

When there are no errors, the result is `ok` holding the `ValidRow` list in input order. When errors exist, `validateAllRows`'s contract is **not to return the partial success list as the primary outcome** because the whole batch must be valid before persisting data.

### 6.5. Comparing fail-fast and accumulation

Reusing `rawRows`:

```ts
const failFast = traverseResultArray(
  rawRows,
  (row) => validateRow(row),
);
// err([...3 errors in row 2])
// Did not check row 3 or row 4.

const allErrors = validateAllRows(rawRows);
// err([...4 errors in row 2 and row 4])
// Checked all four rows.
```

Read the result carefully: **row-level fail-fast** can still return **multiple errors from the first failing row**, because `validateRow` already accumulated all errors within a row. "Fail-fast" and "accumulation" can operate at **different granularities** within the same application.

An application may choose: accumulate all errors per row yet stop the batch at the first bad row; or accumulate errors across all rows; or stop at the first bad field. These are distinct contracts and should be stated explicitly.

## 7. When partial success is needed: do not discard good values

Some problems are not "all or nothing". For example, a system syncing an independent list of products may save valid records and report invalid ones, depending on product policy.

Instead of `Result<Array<B>, E>`, we can preserve a **complete report**:

```ts
type SuccessAt<B> = Readonly<{
  index: number;
  value: B;
}>;

type FailureAt<E> = Readonly<{
  index: number;
  error: E;
}>;

type BatchReport<B, E> = Readonly<{
  successes: ReadonlyArray<SuccessAt<B>>;
  failures: ReadonlyArray<FailureAt<E>>;
}>;

function partitionResults<A, B, E>(
  input: ReadonlyArray<A>,
  f: (item: A, index: number) => Result<B, E>,
): BatchReport<B, E> {
  const successes: SuccessAt<B>[] = [];
  const failures: FailureAt<E>[] = [];

  for (const [index, item] of input.entries()) {
    const result = f(item, index);

    if (result.ok) {
      successes.push({ index, value: result.value });
    } else {
      failures.push({ index, error: result.error });
    }
  }

  return { successes, failures };
}
```

Usage:

```ts
const report = partitionResults(rawRows, validateRow);

// report.successes contains indices 0 and 2.
// report.failures contains indices 1 and 3.
// Note: index here is 0-based.
```

Unlike `validateAllRows`, this report retains successful items even when failures occur.

### 7.1. Business decisions before persisting partial success

**Having partial success information** does not mean **being allowed to commit partially**. The system must define:

- Are items business-independent?
- Can valid records be saved upfront, or does the batch require *atomicity*?
- If the batch is reprocessed, how are duplicate writes prevented?
- Do users need to re-download the failed rows linked back to original input rows?
- If cross-row constraints exist (such as total amounts or duplicate SKUs), is per-row validation sufficient?

For instance, importing a financial ledger may require **all journal entries to balance before writing**, so committing partial successes from `partitionResults` alone would be invalid. For independent records, partial commit can make sense if product requirements accept partial success.

## 8. `Option`: "absent" is not synonymous with "error"

`Option<A>` fits when not finding data is a normal state and **no error cause is needed**:

```ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const none: Option<never> = { kind: "none" };

function some<T>(value: T): Option<T> {
  return { kind: "some", value };
}
```

Converting an array of Options into an Option of an array, under the policy **all elements must be present**:

```ts
function sequenceOptionArray<A>(
  items: ReadonlyArray<Option<A>>,
): Option<ReadonlyArray<A>> {
  const values: A[] = [];

  for (const item of items) {
    if (item.kind === "none") return none;
    values.push(item.value);
  }

  return some(values);
}
```

Cases:

```ts
sequenceOptionArray([some(1), some(2)]);
// some([1, 2])

sequenceOptionArray([some(1), none, some(3)]);
// none

sequenceOptionArray([]);
// some([])
```

If we need to pinpoint **which item is missing**, a single `none` is insufficient. Retain `Array<Option<A>>` with indices, or switch to `Result` with an error type carrying position.

### 8.1. Three strategies for missing values

| Need | Suitable result | Meaning |
| --- | --- | --- |
| All must have a value | `Option<Array<A>>` | One `none` collapses the whole result |
| Preserve missing positions | `Array<Option<A>>` | Absent positions remain represented |
| Drop missing positions | `Array<A>` after intentional filtering | Count and positions can change |

Filtering out missing items is a **business decision**, not an automatic consequence of Functor or Monad. When row position, measurement timestamp, or access permissions carry meaning, silently dropping `none` entries can corrupt reports.

## 9. Connecting Functor, Monad, and Applicative when collecting results

Collecting outcomes touches three common abstractions:

| Concept | Intuition | Example |
| --- | --- | --- |
| **Functor** | Transform inside a context | `mapResult(ok(5), f)` |
| **Monad** | Chain dependent steps where prior outcome decides next step | `flatMapResult(m, f)` |
| **Applicative/Traversable** | Combine results of multiple steps across a known structure | `traverse`, `sequence` |

### 9.1. Why does `flatMap` normally keep the first error?

Standard `Result` with `flatMap`:

```ts
function flatMapResult<A, B, E>(
  input: Result<A, E>,
  f: (value: A) => Result<B, E>,
): Result<B, E> {
  return input.ok ? f(input.value) : input;
}
```

If `input` already failed, `f` never runs. There is no `f` outcome to combine. This is sensible for **dependent** steps.

By contrast, **independent** checks can all run and produce separate errors. A **Validation** abstraction with an error-combining operation can accumulate all errors; it can combine error lists using an **associative** operation with identity `[]`.

Remember: **Monad laws do not automatically dictate error accumulation**, and not every type named `Result` shares the same error-combining policy. Always read the concrete implementation's contract.

### 9.2. One `map` shape, multiple collection modes

```text
input: [a, b, c]
f: A → Result<B,E>

Per-item:
    [f(a), f(b), f(c)]

Fail-fast:
    First error → err(first e)
    No errors   → ok([b1, b2, b3])

Accumulate-all:
    Any errors → err([e1, e2, ...])
    No errors  → ok([b1, b2, b3])

Partial success:
    { successes: [...], failures: [...] }
```

All three reuse the same transformation `f`, yet the **collection rules differ**. Choosing the wrong rule can drop errors, hide processed items, or cause unwanted side effects.

## 10. When multiple processing steps are asynchronous

In networked applications, the callback may return `Promise<Result<B,E>>` instead of `Result<B,E>`. We must distinguish **start order**, **completion order**, **report order**, and **stopping policy**.

### 10.1. Sequential traversal: start the next step only after the prior succeeds

```ts
async function traverseSequential<A, B, E>(
  items: ReadonlyArray<A>,
  f: (item: A, index: number) => Promise<Result<B, E>>,
): Promise<Result<ReadonlyArray<B>, E>> {
  const values: B[] = [];

  for (const [index, item] of items.entries()) {
    const result = await f(item, index);

    if (!result.ok) return result;

    values.push(result.value);
  }

  return ok(values);
}
```

Properties:

- Processes items left-to-right in order.
- Invokes `f` on the next item **only after the previous Promise fulfills** with a success result.
- Upon receiving `Result.err`, does not start remaining items.
- Total duration can be long for independent tasks because there is no concurrency.
- If a Promise **rejects**, `await` throws; this function does not automatically convert rejections into `Result.err`.

This function is **fail-fast over Result-represented errors**, without catching arbitrary exceptions. To represent network errors inside `Result`, convert them at the I/O boundary per contract.

### 10.2. Concurrent execution: `Promise.all` then collect

If items are independent and permitted to run concurrently:

```ts
async function traverseConcurrent<A, B, E>(
  items: ReadonlyArray<A>,
  f: (item: A, index: number) => Promise<Result<B, E>>,
): Promise<Result<ReadonlyArray<B>, E>> {
  const outcomes = await Promise.all(
    items.map((item, index) => f(item, index)),
  );

  return sequenceResultArray(outcomes);
}
```

`Promise.all` preserves **result order matching the input Promise order**, even when Promises settle out of order. `sequenceResultArray` then picks the **first error in array order**, which is not necessarily the earliest error in wall-clock time.

**Important:** `items.map(f)` starts every task before `Promise.all` awaits results. If one returns `Result.err`, it **does not cancel** remaining tasks; all tasks may keep running. Even if one Promise rejects causing `Promise.all` to reject early, already-started Promises are **not automatically cancelled**. Cancellation requires an explicit mechanism such as `AbortSignal` supported by the tasks, accounting for actions already performed.

### 10.3. Comparison table

| Property | Sequential | Concurrent with `Promise.all` |
| --- | --- | --- |
| Task startup | One item at a time | Typically starts all items |
| Collected result order | Input order | Input order |
| On `Result.err` | Later tasks never start | Other tasks already started |
| Error returned in example | First error encountered while iterating | First error in result array |
| Promise rejection | Can throw from `await` | Can cause `Promise.all` to reject |
| Concurrency level | One | Up to full element count |
| Best suited for | Dependent steps, early stopping | Independent work with bounded load |

For thousands of independent requests, never launch all of them concurrently by default: apply **concurrency limits**, timeouts, sensible retries, API protection, and resource cleanup policies. Those concerns belong to asynchronous engineering and are not solved merely by using `traverse`.

### 10.4. Collecting all errors from independent async tasks

We can wait for all `Promise<Result<...>>` to fulfill, then apply an **error-accumulating** function instead of fail-fast `sequenceResultArray`. First, however, decide how to handle **Promise rejections**:

- Normalize rejections into `Result.err` per task before collecting.
- Or use `Promise.allSettled` to get a report of fulfilled/rejected Promises, then convert into application error structures.
- Never silently drop a rejected Promise or treat it as a successful item.

Both approaches should attach an **index, item code, or business ID** to each error so failures can be traced accurately.

## 11. Ordering and item identity in reports

When processing multiple fallible items, knowing **which error belongs to which item** is often just as important as the error itself.

Returning `["invalid", "missing"]` alone is unhelpful without knowing which rows failed. A structured issue:

```ts
type Issue = Readonly<{
  rowNumber: number;
  field: string;
  code: string;
}>;
```

helps the UI attach messages to exact locations, while aiding testing and analytics.

Principles:

1. **0-based vs. 1-based indexing:** choose and document explicitly; CSV UIs typically use `rowNumber = index + 1` excluding headers.
2. **Error ordering:** if order matters, preserve row order and defined field order rather than request completion order.
3. **Stable IDs:** if items may be filtered, sorted, or retried, a business `id` is usually more stable than an array index.
4. **Duplicate records:** duplicate SKUs or IDs are cross-row errors; per-row `validateRow` alone cannot detect them.
5. **User messages:** separate stable `code` from localized display strings; do not tie logic to display text.

### 11.1. Do not let `sort` mutate source data unexpectedly

If results must be sorted by row number:

```ts
const sortedIssues = [...issues].sort(
  (a, b) => a.rowNumber - b.rowNumber,
);
```

`sort` mutates arrays in place, so here it runs on a **shallow copy** `[...issues]`. The source `issues` array is untouched. When errors are processed concurrently, sort by **source index** or explicit business key, never by task completion timestamps.

## 12. Side effects: validate first, persist after

Result collection often sits between **input checking** and **external actions**. A safe, testable architecture is:

```text
Untrusted data source
       │
       ▼
Parse & validate per item (pure core)
       │
       ▼
Collect results per explicit policy
       │
       ├── Has errors ──> Report errors, do not write data
       │
       └── All valid
                 │
                 ▼
            Write data via I/O
                 │
                 ▼
            Report save outcome
```

For example:

```ts
type SaveRows = (
  rows: ReadonlyArray<ValidRow>,
) => Promise<void>;

async function validateAndSave(
  rows: ReadonlyArray<RawRow>,
  save: SaveRows,
): Promise<Result<number, ReadonlyArray<IndexedIssue>>> {
  const checked = validateAllRows(rows);

  if (!checked.ok) return checked;

  await save(checked.value);
  return ok(checked.value.length);
}
```

This `validateAndSave` performs I/O via `save`. Specifically, **an error from `save` can reject the Promise**; it does not automatically become `Result.err` because the current error type models only validation issues. In real apps, extend the error type to distinguish **validation errors** from **persistence errors**, and handle `try/catch` in orchestration if the contract requires the Promise to always fulfill with a Result.

Writing multiple records often requires **atomic transactions**. Pure validation verifies logic prior to writing; it does not prevent the database from changing during writes, prevent conflicts, or replace transactions.

### 12.1. Choosing when elements may run concurrently

A check like "is SKU format valid?" is independent and pure. A check like "is balance sufficient after each preceding transaction?" depends on **order and accumulated state**. Even if both return `Result`, never blindly parallelize the latter.

With side-effecting I/O like sending emails or charging payments, "collect all errors" does not mean executing every effect and only deciding success at the end. A mid-way failure leaves earlier effects applied; you need idempotency, compensation, retry, or transaction rules.

## 13. Invariants for evaluating collection operations

A sound collection operation has verifiable contracts.

### Fail-fast

- If all elements are valid, return `ok` with **exactly `n` values** in the same order.
- If errors exist, return the error of the **first failing element in traversal order**.
- Do not call the callback on elements after the error in sequential `traverse`.
- Empty array returns `ok([])`.
- Does not mutate input data.

### Accumulate-all

- Callback is invoked **exactly once per element** in standard sequential traversal.
- If no errors exist, return `ok` with all values in order.
- If errors exist, return `err` with **all errors** under the chosen combining rule.
- Errors include position and details sufficient to identify the item.
- If policy requires the entire batch to be valid, do not execute writes when any error exists.

### Partial success

- Every element belongs to **exactly one** group: success or failure.
- Sum of item counts across both groups equals source length (when each item has one outcome).
- Each report entry carries source index/ID.
- Acceptance and commit rules for partial success must be defined at the business level.

If `n` is element count and `e` is total error count, linear traversal and error-array collection as shown typically run in `O(n + e)` time and `O(n + e)` auxiliary memory when retaining both successes and errors. These estimates assume per-row checks and basic error objects are accounted separately; expensive validation rules will dominate actual runtime.

## 14. Common confusions

### 14.1. Confusing `Array<Result<A,E>>` with `Result<Array<A>,E>`

The first represents **per-element** results; the second represents the **overall batch outcome**. They are not interchangeable automatically.

### 14.2. Thinking `map` stops at the first error

`Array.map` invokes the callback on every existing array element per language semantics; it does not understand `Result.err`. To stop on an error Result, use `traverse` or an explicit loop.

### 14.3. Accumulating errors while losing position

Joining errors into one plain string without indices/IDs makes fixing data hard. Retain `rowNumber`, `field`, and `code` inside structured errors.

### 14.4. Seeing `err([])` and concluding the batch is valid

If a failure branch carries an empty error array, `traverseAll` checking `errors.length === 0` misses that failure. Ensure error branches are **non-empty** or track a dedicated failure flag.

### 14.5. Turning every error into `none`

`Option.none` carries no cause. If the app must distinguish not-yet-available data, bad format, unauthorized access, and network outages, retain `Result` with an appropriate error type.

### 14.6. Thinking fail-fast `Promise.all` cancels remaining tasks

`Promise.all` can reject early, yet already-started tasks **are not automatically cancelled**. And for multiple fulfilled Promises holding `Result.err`, `Promise.all` still waits for all to fulfill before producing the Result array to collect.

### 14.7. Thinking pure validation guarantees safe writes

Validation may run against a stale snapshot; writes still require consistency constraints. For I/O actions with side effects, returning an error does not roll back earlier steps.

### 14.8. Combining independent checks with a fail-fast Monad

`flatMapResult` is for when the next step **depends on the prior step's result**. For multiple independent checks needing all errors collected, choose an error-accumulating structure and matching combinator.

## 15. Comprehensive practice exercises

### Exercise 1 — Predicting `sequence` results

Given:

```ts
const cases = [
  [ok(1), ok(2)],
  [ok(1), err("bad"), ok(3)],
  [],
];
```

Predict what `sequenceResultArray` returns for each case. Explain why an empty array returns `ok([])`, and why the first error is picked in **input order**.

### Exercise 2 — Comparing `map + sequence` with `traverse`

Run `parsePositiveInt` on `["10", "oops", "20"]`. Add a counter observing parse invocations to check:

- How many times does `inputs.map(parse)` + `sequence` invoke the callback?
- How many times does `traverseResultArray(inputs, parse)` invoke the callback?
- Do both yield the same final error when callbacks are pure and non-throwing?

### Exercise 3 — Collecting all errors from CSV data

Using `rawRows` from the practical section, rewrite `validateAllRows` to return exactly **4 errors** and verify `rowNumber`, `field`, and `code`. When all rows are valid, the result must be `ok` containing all rows with parsed integers.

### Exercise 4 — One item with multiple bad fields

Distinguish three policies:

- Stop right at the first bad field of the first failing row.
- Collect all errors within the first failing row, then stop later rows.
- Collect all errors across all rows.

Write a comparison example where the three policies produce **different error counts**.

### Exercise 5 — Partial success

Use `partitionResults` to return two valid rows and two failed rows from `rawRows`. Explain why having the report **does not automatically permit saving** the two good rows in every system.

### Exercise 6 — Promises: result order and running tasks

Three independent tasks finish in order third, first, second; the second task returns `Result.err`. Under `traverseConcurrent`, which error is selected and how is initial result order determined? If the second task rejects its Promise instead, how does behavior differ? Are the other tasks cancelled automatically?

### Exercise 7 — Designing an import pipeline

Design an import pipeline for 10,000 rows with these requirements:

1. Show **all validation errors** on one screen.
2. Persist nothing if **any row is invalid**.
3. Preserve each error's position in the original file.
4. Ensure independent checks are testable without a database.
5. Enforce load limits when performing async catalog lookups.
6. When error-free, persist data consistently and report persistence errors separately.

Specify the return type of each stage, where side effects live, and the policy for Promise rejections.

### Self-assessment questions

1. Why is `Array<Result<A,E>>` not automatically `Result<Array<A>,E>`?
2. How do `sequence` and `traverse` differ in input function types?
3. Can you call `Array.map` and expect it to halt upon hitting `Result.err`?
4. Must fail-fast always return a single error code, or does it depend on aggregation granularity?
5. When should you choose accumulating all errors over stopping at the first?
6. Why attach `rowNumber` and `field` to errors?
7. What logic bug can `err([])` cause in an aggregator checking `errors.length`?
8. When should a list of optional values stay `Array<Option<A>>` instead of filtering out `none`?
9. Why does `Promise.all` not guarantee cancelling already-started tasks?
10. Why do fail-fast `Result` Monads and accumulating Validation usually serve different goals?
11. What does "all valid before saving" mean, and what mechanisms are still needed at the I/O layer?
12. How do you test ordering and invariants when collecting outcomes across multiple items?

## 16. Conclusion: choose the collection policy before writing the loop

A fallible per-item transformation:

```text
f : A → Result<B,E>
```

can be lifted to several different result shapes:

```text
map:
Array<A> → Array<Result<B,E>>

traverse fail-fast:
Array<A> → Result<Array<B>,E>

traverse accumulate:
Array<A> → Result<Array<B>,Array<E>>

partition:
Array<A> → { successes: Array<B>, failures: Array<E> }
           (should also keep ID or index per entry)
```

No single collection strategy is optimal for every domain. **Fail-fast** helps when later steps need valid data and remaining errors are unneeded. **Accumulate-all** fits reporting all independent errors, especially in forms and imports. **Partial success** fits when items are independent and the system permits partial acceptance. With `Option`, explicitly define whether missing data counts as failure; with `Promise`, account for ordering, rejections, cancellation, and concurrency limits.

Functional thinking separates **pure transformations**, **error semantics**, and **collection strategies** into components with clear contracts. Once you decide upfront what is preserved, what halts execution, and where errors are reported, you can apply `map`, `fold`, `traverse`, `sequence`, Functor/Monad, and combinators in ways that are both easy to reason about and well suited to real software demands.
