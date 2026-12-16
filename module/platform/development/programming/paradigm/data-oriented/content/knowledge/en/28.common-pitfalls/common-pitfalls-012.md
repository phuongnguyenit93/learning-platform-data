# Trading Off Correctness or Maintainability Just for a Faster Measurement

In the **Common Pitfalls** chapter of the **DATA_ORIENTED_PROGRAMMING** module, a particularly dangerous mistake is treating a smaller benchmark number as sufficient justification to skip data validation, alter computation results, break API contracts, introduce hard-to-control mutation into the system, or rewrite the entire application as unreadable index-based arrays. **Being faster while doing the wrong work is not an optimization.** Being faster in a measurement that does not represent the real workload also does not prove the actual system will be better.

Data-Oriented Programming (DOP) aims for **explicit data and contracts**, separating processing from storage representation where appropriate and limiting hidden mutable state. Data-Oriented Design (DOD) guides reasoning about **memory layout, locality, ECS, batch processing, and SIMD** grounded in actual access patterns. Both perspectives serve both correctness and performance; neither says you should sacrifice correctness, security, or maintainability for an attractive microbenchmark number.

Imagine a kernel that compacts active entities: the old version outputs all 10,000 entities in order. The new version is 35% faster, yet drops entities whose value is 0. Or a data path converting from binary64 to float32 runs faster, yet miscalculates money amounts. Or an SoA table scans faster within a single tick, yet every request has to convert object→SoA→object, resulting in slower p99 and peak memory exceeding limits. These cases are not merely “a few bugs”; they illustrate **the lack of decision criteria for optimization**.

**After this lesson, learners will be able to:**

- Distinguish **semantic equivalence**, **accepted error bounds**, and **intentional product changes**.
- Write invariants for data filtering, aggregation, ID/entity mapping, SoA/ECS, numeric operations, and buffer ownership.
- Test an optimization with an independent oracle, boundary tests, differential/property/metamorphic tests, and concurrency failure cases.
- Distinguish **kernel-only** numbers from end-to-end latency, success throughput, p99, allocations, and peak memory.
- Recognize shortcuts such as skipping validation, unstable reordering, silent precision loss, aliasing, and dropping errors.
- Make decisions grounded in **performance budgets, correctness risk, maintenance complexity, and reproducible evidence**.
- Roll out changes in small scopes with regression tests, production observability, and a rollback/forward-fix plan.

## 1. Speed Only Has Meaning When Two Versions Solve the Same Problem

To compare two implementations A and B, you must first know **whether they share the same input/output contract**.

| Aspect | Question to answer |
|---|---|
| Input scope | Do they accept the same valid records and reject the same invalid ones? |
| Output | Do they produce the same values, count, entity identities, and relationships between fields? |
| Ordering | Does the result require stable order, or may it be permuted? |
| Error tolerance | Is there an explicit float/decimal error bound, or is bitwise equivalence required? |
| Side effects | Same number of writes, same transactions, no duplicate messages sent? |
| Mutation | Can inputs be mutated, or does the output alias a backing buffer? |
| Errors | Same error reporting, timeout, retry, quarantine, and validation rules? |
| Concurrency | Are snapshots/epochs and publication barriers preserved properly? |
| Security | Are authorization checks, resource limits, and input validation intact? |
| Measurement scope | Are parsing, conversion, I/O, and materialization included when they are real costs? |

If A processes 100% of records while B skips the 1% “hard” records, B having higher `records/s` does **not** mean it handles the real workload better. If A writes durably to a database while B merely enqueues into memory, the `latency` of the two approaches has **different endpoints**.

### Example: a faster change that is not equivalent

```ts
type Payment = Readonly<{
  id: string;
  amountMinor: number;
  settled: boolean;
}>;

function totalSettledCorrect(rows: ReadonlyArray<Payment>): number {
  let total = 0;
  for (const row of rows) {
    if (!row.settled) continue;
    total += row.amountMinor;
  }
  return total;
}

function totalSettledWrong(rows: ReadonlyArray<Payment>): number {
  let total = 0;
  for (const row of rows) {
    // Bug: only sums payments with positive amounts.
    if (row.settled && row.amountMinor > 0) {
      total += row.amountMinor;
    }
  }
  return total;
}

const payments: Payment[] = [
  { id: "charge", amountMinor: 10_000, settled: true },
  { id: "refund", amountMinor: -3_000, settled: true },
  { id: "draft", amountMinor: 50_000, settled: false }
];
console.log(totalSettledCorrect(payments)); // 7000.
console.log(totalSettledWrong(payments));   // 10000: business logic error.
```

No faster measurement turns a wrong result into “a reasonable performance tradeoff”. If you want to change how refunds are calculated, that requires a **business decision and migration contract**, not a commit labeled “optimized loop”.

## 2. Three Kinds of Changes to Distinguish from the Start

| Kind | Examples | Acceptance conditions |
|---|---|---|
| **Equivalent optimization** | Scanning SoA instead of AoS while returning the exact same results and contract | Verify equivalence, performance, and resource budget |
| **Contracted approximation** | Using float32 within allowed error bounds for graphics | Error bounds, distributions, and edge cases approved by the product owner; verified |
| **Feature/semantics change** | Unstable sort, dropping fields, loosening validation, partial processing | Review as a product/API/security change with versioning/migration; do not call it purely an optimization |

This classification determines **who has authority to approve**, which tests are required, and whether the change can ship silently. Trading away precision may be completely reasonable in a graphics simulation with a specified tolerance; it is **not** a default choice for money amounts, IDs, authorization, or audit calculations.

### What should an optimization be allowed to change?

Normally, an optimization should be free to change:

- Internal traversal order **if** output order and results are unaffected.
- Data layout, batch size, or internal data structures behind non-public boundaries.
- How buffers are allocated/reused **if** lifetimes, ownership, and memory limits remain sound.
- The algorithm **if** results, side effects, and error levels still honor the contract.
- Parallelism level **if** consistency, snapshots, race safety, and completion semantics still hold.

What an optimization must not arbitrarily alter: units, data completeness, access control, persistent identity, schema version, retry rules, meaningful ordering, or precision required by the contract.

## 3. Minimum Commitment: Invariants and Verification Checks

Before replacing a kernel, describe the **invariants that must hold** in a testable form.

```text
Input:
  N slots, each with id, value, activeMask.
  activeMask[i] ∈ {0,1}; all columns have length N.
  Active IDs are unique and non-negative.
  Active values must be finite.
  Inactive slots may hold sentinel NaN and MUST NOT be read as values.

Output:
  K = count where mask==1.
  K elements packed contiguously.
  Preserve the appearance order of active slots.
  Preserve each (id,value) from the source slot.
  Do not mutate input; output does not alias input.

Error:
  Invalid mask, mismatched column lengths, duplicate ID, active NaN -> raise error.
```

From there, you can write concrete checks:

\[
K=\sum_{i=0}^{N-1}[active_i=1]
\]

and for the strictly increasing sequence of active indices `i_0 < i_1 < ... < i_{K-1}`:

\[
output.id_j=input.id_{i_j},\quad
output.value_j=input.value_{i_j}.
\]

**This is an example contract** for stable compaction. An unstable compaction algorithm may be valid in another problem, yet in that case you must update the specification and corresponding tests rather than silently trading away the ordering of an existing API.

## 4. Separate Microbenchmarks from Product Outcomes

```mermaid
flowchart TD
    A["Real input / request arrival schedule"] --> B["Parse + validate"]
    B --> C["Mapping / build SoA / ECS query"]
    C --> D["Hot kernel"]
    D --> E["Aggregate, materialize / serialize"]
    E --> F["I/O, commit, response"]
    A -.-> G["End-to-end latency + success throughput"]
    F -.-> G
    D -.-> H["Kernel-only microbenchmark"]
    H --> I["Explains root cause, not the final decision"]
    G --> J["Check budget + correctness"]
    I --> J
```

A benchmark measuring only D can be very useful for deciding **whether an optimization is worth exploring further**. Yet it cannot serve as proof that the entire A→F path became faster, because B, C, E, and F can shift depending on data layout.

Examples of work that kernel-only benchmarks routinely omit:

- Parsing JSON/Protobuf, schema validation, and authorization checks.
- AoS→SoA or sparse→dense conversions.
- Buffer allocation, pool reuse, GC, and retained memory.
- Query matching/archetype migration in ECS.
- Barriers, queueing, and synchronization across workers.
- Transaction writes, durability, and ACKs.
- Converting outputs back to API DTOs and serialization.

**An optimization is useful when it improves the system's target metric**, not merely a few nanoseconds or microseconds on an isolated code path.

## 5. A Faster Measurement Must Pass the “Correctness Gate”

Before looking at timing charts, the new version must pass:

1. **Golden fixtures:** cases defined independently of the optimized code.
2. **Differential tests:** comparing outputs of a reference implementation and the candidate on identical inputs.
3. **Property/metamorphic tests:** invariants across varying sizes, distributions, and input transformations.
4. **Negative tests:** malformed inputs, overflow, invalid schemas, duplicate IDs, missing data.
5. **Ownership/concurrency tests:** buffer lifetimes, cancellation, retries, barriers, and stale references.
6. **Resource guards:** no allocations exceeding budget, no infinite loops on empty input or large N.
7. **Business invariants:** per-currency totals, uniqueness, authorization, referential integrity, and auditing where required.

Not every kernel needs every test category at the exact same depth. Yet **dropping tests to squeeze out a few extra percent of speed** is an unfounded decision. Checks at the input boundary may be hoisted out of the hot loop *once it is proven* that data inside the region stays trusted; they do not disappear from the system.

## 6. Do Not Eliminate Branches by Dropping Valid Elements

In sparse data, `0` is a valid value. If you write:

```ts
// Wrong: value=0 is treated as absent.
if (active[i] && value[i]) {
  output.push(value[i]);
}
```

the output becomes shorter and runtime can look “better” simply because fewer writes occur. At its core, this is **doing less work in the wrong way**. Similarly:

- `if (amount > 0)` drops negative refunds;
- `if (timestamp)` drops timestamps at epoch 0;
- `if (id)` drops ID 0 when the system allows it;
- `if (payload)` drops valid empty strings;
- `if (!record.deleted)` can be wrong when a field is missing and the contract requires rejecting the input.

An optimization review should ask: “Which cases did the old code handle that the new code silently dropped?” before looking at `ops/s`.

## 7. The SoA Model Used Across Examples

Take an entity batch:

```ts
type Slots = Readonly<{
  ids: Int32Array;
  values: Float64Array;
  active: Uint8Array;
}>;

type Packed = Readonly<{
  ids: Int32Array;
  values: Float64Array;
}>;

function validateSlots(input: Slots): void {
  const n = input.ids.length;
  if (input.values.length !== n || input.active.length !== n) {
    throw new Error("SoA columns have different lengths");
  }

  const seenActiveIds = new Set<number>();
  for (let i = 0; i < n; i++) {
    const bit = input.active[i];
    if (bit !== 0 && bit !== 1) {
      throw new Error("active mask must contain only 0 or 1");
    }
    if (bit === 0) continue; // Do not read inactive values.

    const id = input.ids[i];
    if (id < 0 || seenActiveIds.has(id)) {
      throw new Error("Duplicate or negative active ID");
    }
    seenActiveIds.add(id);
    if (!Number.isFinite(input.values[i])) {
      throw new Error("Non-finite active value");
    }
  }
}
```

**Illustrative assumptions:** IDs lie in the non-negative int32 domain; inactive slots may hold NaN or stale values. Column `ids[i]` is the **logical identity**, whereas `i` is only the offset at read time. `Readonly` on the object locks property reassignment at the TypeScript level; it **does not make typed arrays immutable at runtime**. Sharing buffers across multiple workers requires separate ownership or synchronization.

In educational code, `Set` checks unique active IDs at the cost of `O(K)` extra memory. For very large datasets, validation can move to a boundary that already enforces unique constraints, check per partition, or use another structure — **but you must not silently drop the uniqueness invariant**.

## 8. Correct Stable Compaction and a “Fast” Incorrect Variant

### Reference implementation with an explicit contract

```ts
function packStable(input: Slots): Packed {
  validateSlots(input);
  let count = 0;
  for (let i = 0; i < input.active.length; i++) {
    if (input.active[i] === 1) count++;
  }

  const result: Packed = {
    ids: new Int32Array(count),
    values: new Float64Array(count)
  };
  let write = 0;
  for (let read = 0; read < input.active.length; read++) {
    if (input.active[read] !== 1) continue;
    result.ids[write] = input.ids[read];
    result.values[write] = input.values[read];
    write++;
  }
  if (write !== count) {
    throw new Error("Compaction count mismatch");
  }
  return result;
}
```

This function scans in `O(N)`, allocates `O(K)` output, and validates IDs with `O(K)` auxiliary memory. It preserves input order, does not mutate the source, and produces independent output buffers.

### Incorrect variant: filtering by truthiness of value

```ts
function packWrong(input: Slots): Packed {
  const ids: number[] = [];
  const values: number[] = [];
  for (let i = 0; i < input.active.length; i++) {
    if (input.active[i] && input.values[i]) {
      ids.push(input.ids[i]);
      values.push(input.values[i]);
    }
  }
  return {
    ids: Int32Array.from(ids),
    values: Float64Array.from(values)
  };
}

const source: Slots = {
  ids: Int32Array.from([17, 23, 99, 101]),
  values: Float64Array.from([0, NaN, -3, 8]),
  active: Uint8Array.from([1, 0, 1, 1])
};

console.log(Array.from(packStable(source).ids));
// [17,99,101] — active slots, including value=0.
console.log(Array.from(packWrong(source).ids));
// [99,101] — lost entity 17 with value=0.
```

In practice, **no benchmark is needed** to reject `packWrong`: it violates the `K=3` invariant. Even if a benchmark reports it as faster, that difference has zero value as justification to deploy.

## 9. Independent Differential Testing

You should not compute expected results for `packStable` using `packStable` itself. An oracle built on a different representation catches bugs more easily:

```ts
import assert from "node:assert/strict";

type Row = Readonly<{ id: number; value: number }>;

function referenceRows(input: Slots): Row[] {
  validateSlots(input);
  const rows: Row[] = [];
  for (let i = 0; i < input.active.length; i++) {
    if (input.active[i] === 1) {
      rows.push({ id: input.ids[i], value: input.values[i] });
    }
  }
  return rows;
}

function unpack(output: Packed): Row[] {
  assert.equal(output.ids.length, output.values.length);
  const rows: Row[] = [];
  for (let i = 0; i < output.ids.length; i++) {
    rows.push({
      id: output.ids[i],
      value: output.values[i]
    });
  }
  return rows;
}

assert.deepStrictEqual(unpack(packStable(source)), [
  { id: 17, value: 0 },
  { id: 99, value: -3 },
  { id: 101, value: 8 }
]);
assert.deepStrictEqual(
  unpack(packStable(source)),
  referenceRows(source)
);
assert.notDeepStrictEqual(
  unpack(packWrong(source)),
  referenceRows(source)
);
```

Because the oracle and optimized implementation still share the definition of `active` mask, comparing two code paths alone cannot prove the product contract is right. **Golden fixtures approved by business owners** and independent checks (database state, data specifications, mathematical laws) reduce the risk of “both implementations being wrong in the same way”.

## 10. Boundary and Distribution Tests: N, K, and Active Positions

Cases to test:

| Case | Input mask | What easily breaks |
|---|---|---|
| N=0 | `[]` | Reading `[0]`, division by zero, bad buffer allocation |
| N=1 inactive | `[0]` | Returning one garbage element |
| N=1 active, value=0 | `[1]` | Dropping a valid zero |
| Slots present but K=0 | `[0,0,0]` | Reading inactive sentinels |
| K=N | `[1,1,1]` | Wrong count or undersized buffer |
| Active only at start | `[1,0,0]` | Leading offset bug |
| Active only at end | `[0,0,1]` | Off-by-one condition `i<n-1` |
| Alternating | `[1,0,1,0,1]` | Read/write pointer drift |
| Vector/chunk boundaries | N=31,32,33 or W±1 | Tail elements skipped |
| Invalid mask | `[0,2,1]` | Optimized code treats 2 as true |
| Duplicate IDs | Two active slots with the same ID | Duplicated entity/business event |

**N=0 differs from K=0 with large N**: both produce empty output, yet differ in scan cost and data-handling code paths. A memory/performance test may verify a no-active shortcut, while preserving input validation when the contract requires it.

## 11. Speeding Up Numeric Operations While Silently Changing Precision

A common DOD proposal is replacing `Float64Array` with `Float32Array` to shrink byte size and enable better vectorization. This choice **can be very sensible**, yet it is not always an equivalent optimization.

```ts
const original = 0.1;
const inFloat32 = Math.fround(original);

console.log(original === inFloat32); // false.
console.log(inFloat32); // A binary32 approximation of 0.1.
```

Additional examples:

- Integers up to `2^24` are represented exactly in binary32; many larger integers lose unit precision.
- `Infinity`, `NaN`, and `-0` carry distinct semantics; transformations can erase distinctions if code relies on truthiness or casts.
- Adding floating-point numbers in a different order can yield different results due to rounding.
- Summing in parallel across chunks/workers can change the **reduction tree**, introducing discrepancies.
- Compilers may replace multiply/add sequences with fused multiply-add or other instructions when optimization flags permit; results must be checked against the contract.

### Two types of numeric contracts

| Contract | Examples | How to verify |
|---|---|---|
| **Exact by unit/business rule** | Integer minor currency units; IDs; transaction counts | Exact value comparison; check overflow, currency, and units |
| **Approximation with tolerance** | Position simulation, rendering, approximate statistics | Choose absolute/relative error, range, percentile/worst-case, and check invariants |

For approximate computation, you can define:

\[
|actual-expected|
\le \epsilon_{abs}+\epsilon_{rel}|expected|.
\]

However, **this formula does not adequately handle NaN/Infinity/units** and only checks element-by-element values. A simulation may also need to conserve mass, energy, or event ordering; a small per-step error tolerance does not guarantee bounded long-term drift.

### Explicit conditional float comparison helper

```ts
function nearlyEqual(
  actual: number,
  expected: number,
  absTol: number,
  relTol: number
): boolean {
  if (![actual, expected, absTol, relTol]
       .every(Number.isFinite) ||
      absTol < 0 || relTol < 0) {
    return false;
  }
  return Math.abs(actual - expected) <=
    absTol + relTol * Math.abs(expected);
}

assert.equal(nearlyEqual(
  Math.fround(0.1), 0.1, 1e-7, 1e-6
), true);
assert.equal(nearlyEqual(
  999, 1000, 1e-6, 1e-6
), false);
assert.equal(nearlyEqual(NaN, NaN, 1e-6, 1e-6), false);
```

The thresholds in this example are **strictly illustrative test values**, not constants to copy verbatim into finance, physics, or geospatial domains. **The business owner and algorithm specification** must decide what error bounds are acceptable.

## 12. Overflow and Domain Loss from “Fast Casting”

A few shortcuts that look cheap:

```ts
const largeId = 2 ** 32 + 1;
console.log(Int32Array.of(largeId)[0]); // 1, identity lost.

const largeLength = 2 ** 31 + 7;
console.log(largeLength | 0); // Negative number from signed 32-bit cast.

const amount = Number.MAX_SAFE_INTEGER;
console.log(amount + 2 === amount + 1); // true due to rounding.
```

**When data represents money, IDs, offsets, counts, or timestamps**, these casts cannot be dismissed as “unimportant implementation details”. An `Int32Array` is a bounded representation; if the ID domain exceeds that bound, you need a mapping or a wider representation before optimizing.

Example of checking allocated byte counts:

```ts
function requiredBytes(
  count: number,
  strideBytes: number,
  maxBytes: number
): number {
  if (!Number.isSafeInteger(count) || count < 0 ||
      !Number.isSafeInteger(strideBytes) || strideBytes <= 0 ||
      !Number.isSafeInteger(maxBytes) || maxBytes < 0) {
    throw new Error("Invalid capacity arguments");
  }
  const result = count * strideBytes;
  if (!Number.isSafeInteger(result) || result > maxBytes) {
    throw new Error("Capacity overflows or exceeds budget");
  }
  return result;
}

assert.equal(requiredBytes(0, 8, 1_000_000), 0);
assert.equal(requiredBytes(125_000, 8, 1_000_000), 1_000_000);
assert.throws(() => requiredBytes(
  Number.MAX_SAFE_INTEGER, 8, Number.MAX_SAFE_INTEGER
));
```

This check guards the **capacity arithmetic**, though the runtime can still refuse allocation due to object size limits or available RAM. Do not use gigantic N values to attempt unbounded test allocations; separate **metadata tests** from **budgeted stress tests**.

## 13. Reordering Data: Stable, Unstable, and Side Effects

Some algorithms remove invalid items by **swapping the last element into the deleted slot**. That avoids shifting the rest of the array and makes sense in ECS dense storage, yet **does not preserve order**.

```text
Input in logical order:
  [A, B, C, D, E]

Delete B via swap-with-last:
  [A, E, C, D]

Delete B via stable erase:
  [A, C, D, E]
```

If the system treats the entity collection as unordered, both can be valid outcomes of a delete operation. If it represents event order, display order, job priority, invoice sequence, or replay order, **changing order changes semantics**.

### Dangerous scenarios

- An audit log requires events in `sequence` order; unstable compaction scrambles the sequence.
- A *non-commutative* reducer produces different results when order changes.
- Adding floats in a different order changes rounding; it does not necessarily stay within tolerance.
- An ECS uses runtime offsets as entity identities; swap-remove makes old references point to the wrong entity.
- A stable sort is replaced by an unstable sort, swapping records that share the same key.

**Rule:** if an optimization wants to alter order, explicitly state whether the contract permits a **set/multiset** or mandates an **ordered sequence**. Test by key/ID, not merely by comparing `sum` or `count`.

## 14. “Zero-Copy” Does Not Guarantee Safe Data

Replacing an output copy with a view such as `subarray` can reduce allocations, yet changes the **lifetime/ownership contract**.

```ts
const buffer = Float64Array.from([10, 20, 30, 40]);
const view = buffer.subarray(1, 3);
const independentCopy = buffer.slice(1, 3);

buffer[1] = 99;
assert.equal(view[0], 99);
assert.equal(independentCopy[0], 20);
```

A sequential pipeline can be designed so the consumer reads the view **before** the producer reuses the backing buffer. Yet if an async consumer is still holding the view when the producer writes the next batch, already-delivered results can change **after the task was reported complete**.

### Questions to answer when using a buffer pool

1. Who is the current owner of the backing buffer?
2. Who is allowed to read, and who is allowed to write, during which epoch?
3. When is the producer permitted to reuse a buffer?
4. Does the consumer need an immutable snapshot or a temporary view?
5. Does the pool cap how many bytes it retains while idle?
6. Do errors, task cancellation, or timeouts release the lease exactly once?
7. If shared across workers/threads, are barriers, atomics, or fences required?

**A costlier copy is not necessarily “bad design”**: it can be the simplest way to guarantee lifetime independence across an API boundary. Conversely, a zero-copy view is a valid optimization when protected by an explicit ownership protocol, not when slipped in silently.

## 15. ECS: Skipping Handle Checks for Speed Causes Subtle Bugs

An ECS might map:

```text
Entity ID 1001 → dense index 0, generation 4
Entity ID 2002 → dense index 1, generation 7
Entity ID 3003 → dense index 2, generation 2
```

After swap-remove, entity 3003 can move into index 1. If an optimization skips generation verification or caches dense offsets too long, a stale handle can end up pointing to a different entity.

```ts
type EntityHandle = Readonly<{
  index: number;
  generation: number;
}>;

type SlotState = Readonly<{
  generation: Uint32Array;
  alive: Uint8Array;
}>;

function isLiveHandle(
  handle: EntityHandle,
  state: SlotState
): boolean {
  const i = handle.index;
  return Number.isSafeInteger(i) &&
    i >= 0 && i < state.generation.length &&
    state.alive.length === state.generation.length &&
    state.alive[i] === 1 &&
    state.generation[i] === handle.generation;
}

const state: SlotState = {
  generation: Uint32Array.from([4, 8]),
  alive: Uint8Array.from([1, 1])
};
assert.equal(isLiveHandle(
  { index: 1, generation: 7 }, state
), false);
assert.equal(isLiveHandle(
  { index: 1, generation: 8 }, state
), true);
```

**This is an illustrative slot-based handle check**: in an ECS with a sparse map, world ID, or separate entity ID, the validator must also check those fields; `generation` can wrap within a finite range and requires an appropriate reuse policy. Dropping handle checks to save one branch is valid only if **callers establish the invariant via another verified protocol**.

### Structural changes require barriers

If system A is iterating over an archetype's components, system B must not mutate the layout of those components mid-scan without a synchronization protocol. “A faster loop” cannot justify reading a half-mutated snapshot. Tests should exercise adding/removing entities, archetype changes, and handle reuse across epochs.

## 16. Parallel Processing: Faster Without a Barrier Is Wrong

A parallel compaction can run in three phases:

```mermaid
flowchart TD
    A["Immutable input snapshot"] --> B["Each worker counts active slots in its chunk"]
    B --> C["Barrier: all counts completed"]
    C --> D["Prefix offsets in chunk order"]
    D --> E["Scatter into non-overlapping output ranges"]
    E --> F["Barrier: all outputs written"]
    F --> G["Publish output snapshot to consumers"]
```

If you drop either barrier to make a benchmark faster:

- Prefix computation may read an unfinished worker's default count of 0.
- Scatter may read non-final offsets.
- Consumers may read partially written output.
- Retries may write twice or overwrite output in a newer epoch.
- A worker may retain a view into an input buffer that the producer already reused.

### Prefix computation with overflow guards

```ts
function exclusiveOffsets(counts: ReadonlyArray<number>): {
  offsets: number[];
  total: number;
} {
  const offsets: number[] = [];
  let total = 0;
  for (const count of counts) {
    if (!Number.isSafeInteger(count) || count < 0 ||
        count > Number.MAX_SAFE_INTEGER - total) {
      throw new Error("Invalid or overflowing count");
    }
    offsets.push(total);
    total += count;
  }
  return { offsets, total };
}

assert.deepStrictEqual(exclusiveOffsets([3, 0, 2, 1]), {
  offsets: [0, 3, 3, 5],
  total: 6
});
assert.deepStrictEqual(exclusiveOffsets([]), {
  offsets: [],
  total: 0
});
assert.throws(() => exclusiveOffsets([-1]));
assert.throws(() =>
  exclusiveOffsets([Number.MAX_SAFE_INTEGER, 1])
);
```

**A correct prefix alone does not guarantee a correct scatter.** Integration tests must verify that every output slot is written once by ID, with no gaps or overlaps, and is published only after all workers finish successfully. A *nondeterministic result* is also a contract change when consumers expect determinism.

## 17. Validation Is Not “Dead Weight to Cut for Speed”

At a parser or API boundary, validation prevents:

- Out-of-bounds array reads from mismatched lengths.
- Accepting masks outside `{0,1}`.
- Money/IDs exceeding safe representation bounds.
- Timestamps or currencies in the wrong units.
- Oversized strings/fields exhausting CPU/RAM.
- Missing fields or unsupported schema variants.
- Well-formed payloads lacking authorization.

A valid optimization can **move a check** to a trust boundary and keep the verified data under a controllable invariant.

```text
Untrusted input
       |
       v
Decode + schema validation + authorization
       |
       v
Trusted batch (shape, units, ownership guaranteed)
       |
       v
Hot loop without repeating per-element invariant checks
       |
       v
Output verification / trusted publication boundary
```

This is completely different from deleting validation:

- What guarantees the data actually passed through the check?
- Could later steps receive a mutated buffer?
- Could the schema change across an async/worker boundary?
- Are there operations that still need runtime checks inside the hot loop (such as overflow)?
- If a batch is corrupted, is the failure caught before commit or too late?

**Do not treat `as SomeType` in TypeScript as runtime validation.** Nor is placing data into typed arrays proof that units, currency, or IDs are valid. Validation and authorization must exist at the proper points in the architecture.

## 18. “No Logs or Errors Needed” Is Also a Contract Change

An optimization that drops verbose per-item logging inside a hot loop can be reasonable to cut I/O, yet **must not erase failure diagnosability**.

| Approach | Outcome |
|---|---|
| Log entire sensitive payloads for every record | Expensive I/O, privacy risk |
| Drop all details about failed records | Fast, yet impossible to know which records broke |
| Aggregate metrics by reason code, sampled logs, trace IDs, and appropriate audit trails | Balances observability, performance, and security |

Given a batch of 1,000 records where 10 are invalid, a new version that silently `continue`s achieves higher throughput, yet drops data from the output. If the contract demands **all-or-nothing**, that is a bug. If the business allows quarantining bad records, you must maintain `accepted/rejected counts`, reason codes, and a completeness policy.

**Removing telemetry because “instrumentation takes time” does not reliably make a system faster**. Choose appropriate sampling, histograms, and bounded instrumentation overhead while preserving essential production signals.

## 19. Memory Optimization Must Account for Both Peak and Retention

A buffer pool can lower **allocation rate** yet hold huge amounts of memory long after peak load:

```text
Before:
  allocate buffer per batch → high allocation rate
  → GC/released after processing

After:
  retain 200 × 4 MiB buffers in pool
  → few repeated allocations
  → may hold ~800 MiB of payload even while idle
```

Different metrics measure different things:

\[
\text{Allocation rate}=
\frac{\text{newly allocated bytes}}{\text{second}},
\]

\[
\text{Peak RSS}=
\max_{t\in\text{measurement interval}}RSS(t).
\]

**The before/after delta in heap used is not total allocated bytes.** GC may free objects during the measurement window, typed array backing stores may live in external memory, and the allocator may retain freed arenas.

When moving to object pooling, SoA buffers, or double buffering, measure:

- allocated bytes/op (using an appropriate profiler);
- RSS, heap used, and external/native/arrayBuffers in the target runtime;
- active bytes in use, idle pool bytes, and peak retained memory;
- p95/p99 latency when GC or pool locking occurs;
- OOM/rejections under container memory limits;
- throughput of the full pipeline rather than the producer alone.

**If the kernel is 20% faster yet the process exceeds memory limits and gets OOM-killed, the optimization fails the requirements.**

## 20. Maintainability Is a Real Cost, Not Personal Preference

An optimization might:

- Duplicate the same calculation across several systems to avoid a function call.
- Replace named fields with cryptic numeric indices.
- Add dozens of configuration flags without combinatorial tests.
- Fuse validation, parsing, querying, and mutation into one sprawling loop.
- Force every developer to memorize an undocumented binary layout.
- Rely on “lucky ordering” among workers or cache state.
- Introduce brittle JIT/compiler tricks across runtime versions.

Maintenance costs show up in **review time, onboarding, incident investigation, bug fixes, schema evolution, and runtime upgrades**. A change that shaves 2 µs yet adds days of debugging is rarely worthwhile, especially if that code accounts for a tiny fraction of a request.

### Practical tradeoff scale during code review

| Rating | Characteristics | Decision direction |
|---|---|---|
| **Good** | Code stays clear, well-tested, meaningful gain, easy rollback | Acceptable after measurement |
| **Conditional** | More complex code isolated inside a bounded hot kernel | Acceptable if docs, oracle, and performance thresholds are strong |
| **Questionable** | Modest single-benchmark win without system-level metrics | Keep baseline, re-measure |
| **Unacceptable** | Wrong results, data loss, skipped security, races, or over memory budget | Block before deployment |

This is an **evaluation framework**, not a universal quantitative formula for every company. A real-time application may tolerate more intricate kernel code than a low-traffic admin tool; even then, **technical debt must still be recorded and controlled**.

## 21. Amdahl's Law: Speeding Up a Small Fraction Works No Miracles

Suppose a kernel accounts for fraction `f` of end-to-end time and is sped up by a factor `s`, holding all other parts constant:

\[
S_{\text{total}} = \frac{1}{(1-f)+f/s}.
\]

If the kernel is 5% of a request and becomes 2× faster:

\[
S_{\text{total}}
=\frac{1}{0.95+0.05/2}
=\frac{1}{0.975}
\approx1.026.
\]

That is **about a 2.6% overall request speedup in an ideal model**, before subtracting any added conversion or synchronization costs. If the optimization makes code far harder to understand, the payoff may not justify ongoing upkeep.

**Limits of Amdahl's Law:** fraction `f` can shift as load rises, workers are added, or working sets grow; queueing, GC, and shared resources behave nonlinearly. Use the formula to **prioritize investigation**, not to replace end-to-end benchmarks and stress tests.

### Data layout conversion cost

Given AoS input, if a request scans `k` times:

\[
T_{\mathrm{AoS}}(k)=kT_{\mathrm{scan,AoS}},
\]

\[
T_{\mathrm{SoA}}(k)
=T_{\mathrm{import}}+kT_{\mathrm{scan,SoA}}
+T_{\mathrm{export}}.
\]

Illustrative numbers:

| Component | Hypothetical time |
|---|---:|
| One AoS scan | 5 ms |
| One SoA scan | 3 ms |
| Import AoS→SoA | 8 ms |
| Export SoA→API | 2 ms |

For `k=1`, AoS takes 5 ms and SoA takes 13 ms; for `k=10`, AoS takes 50 ms and SoA takes 40 ms. The model's break-even point is `k>5`. **These are not real measurements**, merely an illustration of amortization: an optimization that shines in a simulation running dozens of ticks can lose in an API touched only once.

## 22. Do Not Confuse Throughput with Latency and Success Rate

A change that raises average throughput can simultaneously cause:

- higher p99 latency because batches wait to fill;
- timeouts on heavy requests, leaving only fast successes in the latency histogram;
- queue buildup when offered rate exceeds capacity;
- delayed or lost writes due to new drop/reject policies;
- lower per-record compute time offset by slower serialization/commit.

| Metric | Needs clear definition |
|---|---|
| **Offered rate** | Total work arriving from upstream sources |
| **Accepted rate** | Work admitted by the system |
| **Success throughput** | Work completed per contract per second |
| **End-to-end latency** | From defined arrival/enqueue timestamp to defined completion timestamp |
| **p50/p95/p99** | Computed over which sample, how many observations, and how errors/timeouts are counted? |
| **Backlog and queue wait** | How much work is queued, and how long does it wait before execution? |
| **Resource budgets** | Peak memory, CPU, I/O, GC, and worker contention |

**Percentiles do not add linearly:** queue p99 plus service p99 does not equal end-to-end p99. Measure each request from proper boundaries. If a load generator sends the next request only after the previous response finishes, watch out for **coordinated omission** when real traffic arrives independently.

### Multi-criteria decision example

Suppose **illustrative figures** for one workload show:

| Option | Success throughput | p99 E2E | Peak RSS | Correctness |
|---|---:|---:|---:|---|
| Baseline | 20,000 records/s | 180 ms | 350 MiB | PASS |
| FastKernel A | 26,000 records/s | 190 ms | 360 MiB | PASS |
| Pool B | 25,000 records/s | 155 ms | 900 MiB | PASS |
| SkipValidate C | 31,000 records/s | 120 ms | 340 MiB | **FAIL** |

If the contract requires p99 ≤ 180 ms and memory ≤ 512 MiB, **none of A, B, or C satisfies all three criteria**, even though every candidate raised throughput. You may need a different optimization or a target adjustment through the business decision process. Never legitimize C just because it is “very fast”.

## 23. Writing Benchmarks with Correctness Checks and Matching Scope

A simple harness clarifies the difference between a **kernel benchmark** and a **full-path benchmark**. The TypeScript snippet below reuses `packStable`, `packWrong`, and `referenceRows` defined earlier; in a real project, place them in the same module or import them accordingly.

```ts
import { performance } from "node:perf_hooks";

type BenchResult = Readonly<{
  label: string;
  operations: number;
  elapsedMs: number;
  operationsPerSecond: number;
  checksum: number;
}>;

function benchPacked(
  label: string,
  operation: () => Packed,
  warmup: number,
  runs: number
): BenchResult {
  if (!Number.isSafeInteger(warmup) || warmup < 0 ||
      !Number.isSafeInteger(runs) || runs <= 0) {
    throw new Error("Invalid benchmark iterations");
  }

  let checksum = 0;
  for (let i = 0; i < warmup; i++) {
    const out = operation();
    checksum += out.ids.length;
  }
  const start = performance.now();
  for (let i = 0; i < runs; i++) {
    const out = operation();
    checksum += out.ids.length;
  }
  const elapsedMs = performance.now() - start;
  if (!(elapsedMs > 0) || !Number.isFinite(checksum)) {
    throw new Error("Invalid benchmark timing");
  }
  return {
    label,
    operations: runs,
    elapsedMs,
    operationsPerSecond: runs / (elapsedMs / 1000),
    checksum
  };
}

const data: Slots = {
  ids: Int32Array.from([10, 20, 30, 40, 50]),
  values: Float64Array.from([0, NaN, 2, 0, 9]),
  active: Uint8Array.from([1, 0, 1, 1, 1])
};

// Correctness acts as the gate before measurement:
assert.deepStrictEqual(
  unpack(packStable(data)),
  referenceRows(data)
);
assert.notDeepStrictEqual(
  unpack(packWrong(data)),
  referenceRows(data)
);

const result = benchPacked("stable pack", () => packStable(data),
  100, 1000);
console.log(result);

// DO NOT include packWrong in the optimization comparison table:
// it drops valid elements where value=0.
```

**Limitations:** a five-slot input is a **correctness check**, not representative of performance. Serious benchmarks need thousands or millions of slots depending on the machine, varied N/densities/distributions, multiple independent runs, protection against GC/JIT bias, and measurements aligned with scope. `benchPacked` counts **pack operations/sec**, not service requests/s or records/s. `checksum` ensures the result is observed yet does not guarantee the compiler will not optimize away unneeded paths; use a dedicated benchmarking tool when drawing firm conclusions.

## 24. Fair Benchmarking: Same Input, Same Functionality, Same Scope

Measurements can become biased unintentionally:

| Bias | Easy-to-reach wrong conclusion | How to fix |
|---|---|---|
| A validates, B skips it | B is faster because it does less work | Compare end-to-end with the same security/shape contract; optionally measure validation separately |
| A copies output, B returns a temp view | B allocates less | Check ownership and lifetimes; compare identical output contracts |
| A handles 100% of inputs, B drops errors | B pushes more records/s | Report accepted, rejected, and completed-success; compare coverage |
| A runs cold, B runs warm | B wins thanks to JIT/cache | Separate warm-up, alternate order, use multiple processes/forks |
| A tests random masks, B uses all-active | B has fewer branch misses | Match seed, N, K/N, and mask distribution |
| A uses large data, B fits in L1 cache | B wins due to tiny working set | Match input size and reuse pattern |
| A includes conversion, B is kernel-only | B wins by excluding conversion cost | Compare full end-to-end paths or label scope explicitly |
| A checks output inside timing, B does not | B avoids test overhead | Move correctness suite outside timed loops or use matching instrumentation |
| A runs single-core, B uses multiple cores | B simply uses more hardware | Report threads, CPU time, energy, and cost where relevant |
| B runs on an idle machine, A on a busy one | B wins due to environment noise | Multiple runs, record background load and hardware info |

**The goal is not to force every benchmark to be identical** — kernel-only microbenchmarks remain valuable. The goal is to **label measurements accurately** and avoid using a narrow measurement to justify claims about a broad target.

### Choosing metrics by application type

- **Batch ETL:** valid completed records/s, total job wall time, completeness, peak memory, retry cost.
- **Real-time API:** end-to-end p95/p99, error/timeout rate, throughput at target offered rate, CPU/RSS.
- **ECS simulation:** time/tick, deadline misses, snapshot determinism, allocation rate, component mapping cost.
- **Storage:** durable bytes written/s, read/write amplification, commit latency, consistency/durability.
- **Analytics:** time/query, exact vs approximate semantics, memory/I/O spill, and error bounds.

**No single metric fits every workload.** Even within the same system, hot loops and public endpoints may optimize against different criteria.

## 25. Property-Based and Metamorphic Tests: Guarding Contracts Across Diverse Data

A small fixture suite catches obvious bugs, yet struggles to cover varied sizes and masks. Add deterministic seeded data generation:

```ts
function makeRandom(seedValue: number): () => number {
  let seed = seedValue >>> 0;
  return () => {
    seed ^= seed << 13;
    seed ^= seed >>> 17;
    seed ^= seed << 5;
    return (seed >>> 0) / 0x1_0000_0000;
  };
}

function generateSlots(
  count: number,
  activeProbability: number,
  seed: number
): Slots {
  if (!Number.isSafeInteger(count) || count < 0 ||
      count > 100_000 ||
      !Number.isFinite(activeProbability) ||
      activeProbability < 0 || activeProbability > 1) {
    throw new Error("Invalid generator arguments");
  }
  const rand = makeRandom(seed);
  const ids = new Int32Array(count);
  const values = new Float64Array(count);
  const active = new Uint8Array(count);
  for (let i = 0; i < count; i++) {
    ids[i] = i; // Unique, non-negative, within int32 budget.
    active[i] = rand() < activeProbability ? 1 : 0;
    values[i] = active[i] === 1
      ? Math.floor(rand() * 201) - 100
      : NaN; // Sentinel allowed by contract on inactive slots.
  }
  return { ids, values, active };
}

for (const n of [0, 1, 2, 3, 31, 32, 33, 257, 4097]) {
  for (const probability of [0, 0.01, 0.5, 0.99, 1]) {
    for (const seed of [1, 7, 12345]) {
      const input = generateSlots(n, probability, seed);
      assert.deepStrictEqual(
        unpack(packStable(input)),
        referenceRows(input)
      );
    }
  }
}
```

**Warning:** this is a manual generator over a finite test grid, not a full property-based testing library with shrinking and adversarial distributions. Cases like `duplicate ID`, `mask=2`, `active NaN`, or N over budget must be covered by dedicated **negative** tests.

### Metamorphic relations for compaction

When the contract states inactive slots do not affect the result:

1. Appending an inactive slot at the end does not change output.
2. Changing any value in an inactive slot (including NaN) does not change output.
3. Flipping one slot to active increases K by exactly one while preserving order.
4. Permuting the input yields output in the exact order of active slots in the permuted input.
5. Compacting chunks in order and concatenating equals compacting the whole source, assuming no cross-chunk rules.

Check one critical property:

```ts
const first: Slots = {
  ids: Int32Array.from([1, 2, 3]),
  values: Float64Array.from([10, NaN, 30]),
  active: Uint8Array.from([1, 0, 1])
};
const second: Slots = {
  ids: Int32Array.from([1, 2, 3]),
  values: Float64Array.from([10, Infinity, 30]),
  active: Uint8Array.from([1, 0, 1])
};
assert.deepStrictEqual(packStable(first), packStable(second));

// Inactive sentinel is permitted, while active values must be valid.
assert.throws(() => packStable({
  ids: Int32Array.of(5),
  values: Float64Array.of(NaN),
  active: Uint8Array.of(1)
}));
assert.throws(() => packStable({
  ids: Int32Array.of(5),
  values: Float64Array.of(5),
  active: Uint8Array.of(2)
}));
```

Property tests **do not replace business golden cases**. An implementation and an oracle sharing the same misunderstanding of a filter rule will both pass random inputs. Combine structural tests, business rules, and deliberate edge cases.

## 26. Testing Large Data Without Making the Test Runner OOM

With millions or billions of logical slots, allocating input, output, oracle, and JSON copies simultaneously just to test can exhaust RAM. Separate:

1. **Metadata logic tests:** check lengths, key ranges, and large offsets without allocating size-N buffers.
2. **Small/medium correctness tests:** element-by-element checks against an oracle on diverse inputs.
3. **Streaming/batch tests:** generate chunks incrementally rather than holding the full dataset.
4. **Real integration tests:** read files/DB or allocate real buffers within budget.
5. **Stress/performance tests:** measure memory/time on representative infrastructure with limits and failure scenarios.

Index arithmetic can be tested for N larger than typed array capacity without allocation:

```ts
type Range = Readonly<{ start: number; end: number }>;

function chunkRanges(
  total: number,
  size: number,
  maxRanges = 100_000
): Range[] {
  if (!Number.isSafeInteger(total) || total < 0 ||
      !Number.isSafeInteger(size) || size <= 0 ||
      !Number.isSafeInteger(maxRanges) || maxRanges < 0 ||
      Math.ceil(total / size) > maxRanges) {
    throw new Error("Invalid chunk plan");
  }
  const ranges: Range[] = [];
  for (let start = 0; start < total;) {
    const end = start + Math.min(size, total - start);
    ranges.push({ start, end });
    start = end;
  }
  return ranges;
}

function validateCoverage(total: number, ranges: ReadonlyArray<Range>) {
  if (!Number.isSafeInteger(total) || total < 0) {
    throw new Error("Invalid total");
  }
  let nextStart = 0;
  for (const range of ranges) {
    if (!Number.isSafeInteger(range.start) ||
        !Number.isSafeInteger(range.end) ||
        range.start !== nextStart || range.end <= range.start ||
        range.end > total) {
      throw new Error("Gap, overlap or invalid range");
    }
    nextStart = range.end;
  }
  if (nextStart !== total) throw new Error("Incomplete coverage");
}

const large = 2 ** 32 + 17;
const ranges = chunkRanges(large, 2 ** 30);
validateCoverage(large, ranges);
assert.deepStrictEqual(chunkRanges(0, 100), []);
assert.deepStrictEqual(chunkRanges(1, 100), [
  { start: 0, end: 1 }
]);
assert.throws(() => chunkRanges(100, 0));
assert.throws(() => chunkRanges(1_000_001, 1));
```

**This only tests the chunking plan.** A real implementation can still write wrong output or race even when ranges cover the input cleanly. The example sets `maxRanges` to reject range counts over budget; production also needs caps on in-flight tasks and buffer memory. For truly massive sources, yield ranges on demand via an iterator instead of materializing the full list.

## 27. What Evidence Should a Code Review of an Optimization Demand?

A pull request claiming “25% faster” should include at least:

| Section | Evidence |
|---|---|
| **Goal** | Where is the bottleneck, which requirement is unmet, why target this code? |
| **Change** | What changed in data layout, algorithm, mutation/ownership, vectorization, or validation? |
| **Contract** | What must remain invariant? Are any error tolerances or order changes allowed? |
| **Correctness** | Golden/reference tests, invariants, negative/boundary/concurrency cases |
| **Benchmark** | Source revision, hardware/runtime, N/K, dataset seed, warm-up, runs, metric units |
| **Added costs** | Conversion, allocation, index caches, synchronization, pool retention |
| **Product impact** | E2E latency, success throughput, error rate, peak memory, and SLOs |
| **Maintainability** | Layout documentation, tests for assumptions, and isolation of the optimization |
| **Rollout** | Feature flags if any, canary, monitoring, rollback/forward-fix |

Not every PR needs a lengthy academic report. Yet **evidence depth must match risk**: changing a simple display loop is very different from altering pricing math, a real-time ECS, or a multi-million-record payment pipeline.

### Especially effective review questions

“If the new code is faster because it **skipped part of the old work**, which test would catch that?” This is a concise way to uncover unfair benchmarks.

“If the hot path shifts to another bottleneck after deployment, will the new design still be easy to adjust?” This reminds everyone that maintainability is vital **adaptability**, not just coding style.

## 28. Isolate Optimizations: Clear Contracts Outside, Fast Kernels Inside

A pragmatic approach:

```mermaid
flowchart LR
    A["Typed API/Domain DTO"] --> B["Boundary validation"]
    B --> C["Immutable trusted snapshot"]
    C --> D["Adapter mapping AoS → SoA/Chunk"]
    D --> E["Fast kernel with clear invariants"]
    E --> F["Verify/normalize result"]
    F --> G["API/Domain result"]
```

Keep optimized kernels inside a module that provides:

- Clear schema/column names and units.
- Input preconditions documented in prose and tests.
- Buffer ownership and lifetime rules.
- A simple reference implementation with differential tests.
- A versioned benchmark harness and dataset.
- A public API that does not accidentally expose implementation details.

If data already originates in the optimized layout and is reused many times, you may **avoid converting on every pass**. If another consumer needs objects, build a projection at the boundary. What matters is **not forcing the entire system to abandon clean types just to serve a single hot loop**.

### When in-place mutation can be valid

Not every optimization involving mutation is wrong. In-place updates can be accepted when:

1. The buffer has a single writer owner in the current epoch.
2. No other reader needs the old snapshot.
3. The API explicitly declares that it **mutates input** or returns an updated handle.
4. Aliasing is forbidden or handled intentionally.
5. Cancellation/errors never expose half-updated state outside the contract.
6. Tests verify these conditions, including across multiple workers if applicable.

Instead of absolutist bans like “never mutate” or “never copy”, choose **ownership rules that are easy to verify and measure**.

## 29. Controlled Rollouts: Shadowing, Canaries, and Stop Conditions

A development-environment benchmark cannot capture:

- Real input distributions (especially sparse inputs, outliers, legacy schemas).
- Differences in CPU, JIT, GC, network, filesystem, and database behavior.
- Concurrency, queue pressure, backpressure, and concurrent data mutations.
- Relational data and audit/traceability requirements.
- Background load, infrastructure failures, retries, and cancellations.

A rollout plan may include:

1. **Shadow/cross-check:** run the candidate against matching snapshot inputs and compare outputs against the baseline without triggering business side effects a second time.
2. **Small canary:** route a slice of traffic keyed by a stable tenant/key and monitor correctness, tail latency, errors, and memory.
3. **Gradual expansion:** increase rollout only when gates show zero mismatches and resources stay within budget.
4. **Rollback/forward-fix:** know when reverting code suffices and when persisted data needs repair or restoration.
5. **Regression suite:** turn any canary failure case into an automated test.

### Shadowing must use compatible inputs/versions

If the baseline reads source version `v1` and the candidate reads updated version `v2`, differences do not automatically indicate a bug. Use snapshots, watermarks, event sequences, or comparisons aligned to the same data generation.

**For operations with side effects** such as sending emails, posting ledger entries, or altering permissions, shadow runs **must never execute real actions twice**. Use input snapshots with simulated outputs, or controlled read-only adapters.

### Illustrative stop-condition examples

| Signal | Stop / investigation condition |
|---|---|
| Output mismatch | **Any** critical mismatch in money/IDs/permissions triggers halt and triage |
| Duplicate/missing records | Block rollout if exceeding completeness contract; some domains require a zero threshold |
| Errors/timeouts | Rise above approved thresholds |
| End-to-end p99 | Exceeds budget at target load |
| Peak RSS | Approaches process/container limits |
| GC/queue lag | Climbs systematically or backlog fails to drain |
| Audit/provenance gap | Critical changes cannot be traced |

**Actual thresholds must be defined beforehand by product owners**. Never rely on an example table to judge acceptable error rates in financial or safety-critical systems.

## 30. Rolling Back a Data Optimization Is Not Always Flipping a Feature Flag

If an optimization only changed in-memory computation while preserving input/output formats, rolling back code may be simple. Yet if the optimization:

- changed storage schemas;
- switched binary64 to binary32 and lost precision;
- compacted/remapped IDs;
- dropped fields or filtered record types under a new policy;
- accepted writes only in the new format;
- committed side-effecting outputs;

then **recovery cannot be guaranteed by running an inverse transform**. A lossy compaction or incorrect write may require replaying from retained valid source snapshots, running corrective migrations, reconciling records, and auditing.

### Distinguishing three actions

| Action | When |
|---|---|
| **Code/routing rollback** | Legacy data path remains compatible and no new writes are lost |
| **Discard staging / re-run** | Output has not been published yet, and source snapshots/manifests remain intact |
| **Traceable forward-fix** | New data has already been persisted/consumed, and no safe inverse exists |

For critical data, every side-effecting migration or optimization should record:

```text
changeId
codeVersion
inputSnapshot / sourceWatermark
schemaVersion
mappingRuleVersion
resultDigest / verificationReport
cutoverEpoch
owner / approval
```

This metadata supports traceability, yet must obey access control and retention policies; never store unnecessary PII or secrets purely for debugging.

**An unacceptable rollback cost can itself be reason to reject an optimization**, even with stellar pre-deployment benchmarks.

## 31. Synthesis Case Study: “38% Faster” Yet Rejected

Suppose a system updates state for 500,000 entities. A team proposes replacing an object-based stable compaction pipeline with branchless SoA plus a buffer pool.

**Hypothesis:** the SoA kernel cuts memory bandwidth and allocations while keeping output equivalent to baseline.

### Controlled measurement scenario

| Aspect | Illustrative setup |
|---|---|
| Workload | 500,000 slots, 10% active, including active `value=0` |
| Input | Persistent IDs, mask, and timestamps from a snapshot |
| Measurements | Kernel-only + full tick + end-to-end request |
| Correctness | Golden cases, ID mapping, order stability, empty/boundary inputs |
| Resources | Peak RSS, allocated bytes/op, GC, barrier wait |
| Load | 1/4/8 workers, multiple chunk sizes |

### **Hypothetical** results (not a real benchmark)

| Metric | Baseline | Candidate |
|---|---:|---:|
| Kernel time | 10 ms | 6.2 ms |
| Full tick p95 | 18 ms | 19 ms |
| End-to-end p99 | 80 ms | 115 ms |
| Peak RSS | 420 MiB | 880 MiB |
| Active entity count | 50,000 | 49,992 |
| Correct order / entity mapping | PASS | FAIL |
| Buffer lease errors | 0 | 3 in stress tests |

The candidate cuts kernel time by **38%**, yet fails the correctness gate and worsens both p99 and memory. **It must not be accepted** solely for the smaller kernel time. Hypotheses to investigate:

- Why are eight entities missing? Possibly filtered due to `value=0` or a skipped vector/chunk tail.
- Why is ordering wrong? Swap-remove or buggy scatter offsets?
- Why did p99 worsen? Added conversions, queue wait, pool lock contention, or GC?
- Why did peak RSS climb? Buffer pool holding backing memory longer?
- Why lease errors? Consumers still reading buffers already returned to the pool?

### Fixes mapped to each root cause

1. Restore **correctness** via stable mask-based filtering and count verification.
2. Fix ownership with leases/versions, publishing output only after the barrier.
3. Isolate the SoA hot kernel, cutting conversion overhead by reusing trusted layouts **when the contract permits**.
4. Enforce an idle-byte budget on the pool and observe memory after peak load.
5. Re-benchmark including errors/timeouts and p99 on representative inputs.
6. Consider rollout only when correctness, E2E budget, and memory budget are **all satisfied simultaneously**.

A sound optimization can keep **part** of the new idea — for example SoA for the hot path without a shared pool — rather than choosing “keep everything” or “delete everything”. That is pragmatic balancing of DOP and DOD.

## 32. Misconceptions to Avoid

**“30% faster is enough to merge.”** Not if output, side effects, resources, or SLOs change unacceptably.

**“Skipping zero-value elements speeds up sparse processing.”** Not when 0 is valid. Presence must follow the mask/schema.

**“Totals match, so all entities match.”** No. One record can be dropped while another is duplicated or IDs are swapped.

**“An unstable sort can always replace a stable sort.”** Not when the relative order of equal-key items matters.

**“Float32 only saves RAM without changing results.”** False. Precision and range differ; explicit tolerance/contracts are required.

**“Bitwise integer coercion for speed is safe.”** Not for large IDs/offsets exceeding signed 32-bit bounds.

**“Dropping hot-loop validation is the same as dropping API validation.”** No. Validation can move to a trust boundary, yet the contract cannot vanish.

**“TypeScript types are enough to trust JSON from the network.”** No. Runtime decoders/validators remain necessary.

**“TypeScript `Readonly` guarantees no mutation.”** No. Typed arrays and aliases remain mutable; explicit ownership is needed.

**“Zero-copy leaves the API unchanged.”** It can tie output validity to input/pool lifetimes; that is a major semantic difference.

**“An ECS dense index is the entity ID.”** No. Swap-remove and generations make them separate concepts.

**“Dropping a barrier only adds speed without affecting results.”** No. It can publish incomplete output or introduce races.

**“More workers automatically scale throughput linearly.”** No. CPU, memory bandwidth, locks, and queues can saturate.

**“Zero logging means clean, fast code.”** No. Losing diagnosability hurts operations; log with proper levels and permissions.

**“Sample data has no errors, so negative tests aren't needed.”** No. Production inputs arrive malformed, missing, duplicated, or oversized.

**“One benchmark at N=100 proves scalability.”** No. Working sets, density, and runtime behavior change with N.

**“GC heap delta equals allocated bytes.”** No. Allocation rate, live heap, and RSS are distinct quantities.

**“Low p99 on successes proves good user experience.”** Not if timeouts/drops rise and failed requests are omitted from evaluation.

**“Microbenchmark numbers represent end-to-end performance.”** Not when import/export, validation, I/O, or queueing are excluded.

**“You can add phase p99s to get total p99.”** No. Percentiles of a sum must be measured directly.

**“SoA, SIMD, and batching always beat objects/AoS.”** No. It depends on the workload and conversion/ownership costs.

**“An unreadable change that is 1% faster is always worth it.”** No. Consider measurement noise, bottleneck size, and maintenance cost.

**“Any layout change can be rolled back with an inverse transform.”** Not if information was discarded or new writes cannot fit the old schema.

**“Once deployed, minor correctness bugs can wait.”** Not for critical invariants. Define stop conditions and verified fixes.

## 33. Exercises and Applied Scenarios

### Scenario A — `value=0` vanishes after optimization

A compaction takes active records, yet new code uses `if (value)` because benchmarks run faster. Inputs contain many exact zeros; output element count shrinks.

> **Hint:** Filter by active mask, never truthiness. Test K, ID list, order, and active zeros at start/middle/end. Treat the new version as FAIL before comparing timing.

### Scenario B — Fast money sum skips refunds

A team adds `if (amount > 0)` to optimize an aggregation table, causing negative refund amounts to be ignored. Dashboards show higher throughput.

> **Hint:** This is an invalid business-logic change. Restore the proper sum definition by transaction type and unit; add charge/refund golden cases and reconciliation totals.

### Scenario C — Float32 drifts outside tolerance

Simulation positions switch from float64 to float32. Small tests show tiny error, yet over many ticks trajectories drift past limits.

> **Hint:** Establish domain-approved tolerances/long-run invariants; test N, tick counts, extremes, error accumulation, and compare against a scalar reference. Accept only as a contracted approximation.

### Scenario D — Lost IDs from int32

A backend ID equal to `2^32+1` is stored in an `Int32Array` and reads back as 1. Benchmarks say int32 cuts storage by over 50%.

> **Hint:** Storage savings do not excuse losing identity. Map with a stable dictionary to dense offsets or use a wide enough ID type; test round-trips across boundary values.

### Scenario E — Swapping stable for unstable

A system replays events chronologically. A team uses swap-with-last to quickly delete invalid rows, scrambling the remaining event order.

> **Hint:** Stable order is part of the contract. Use stable compaction or change the contract/replay logic with verification; do not compare only counts or sums.

### Scenario F — Zero-copy view mutated after returning results

An API returns a view backed by a pool buffer; the producer overwrites it with the next batch before the consumer finishes reading. Client responses occasionally change unpredictably.

> **Hint:** Define leases/ownership and ACKs, copy if snapshots are needed, and test concurrent reuse/cancellation/retries. Never accept solely for fewer allocations/s.

### Scenario G — ECS skips generation check

To eliminate a branch, code indexes using only the handle's dense index. After an old entity is destroyed and its slot reused, updates write into a different entity.

> **Hint:** Keep generation/world/ID validation at access boundaries or prove an equivalent trusted-handle protocol. Test stale handles and structural changes.

### Scenario H — Parallel prefix missing barrier

One worker finishes counting slower than others. Prefix sums read stale zeros, causing output chunks to overlap.

> **Hint:** Barrier after counts, exclusive prefix in chunk order, scatter to disjoint ranges, barrier before publish. Test worker delays/failures and no-gap/no-overlap invariants.

### Scenario I — Parser drops validation for speed

After a change, raw JSON missing `currency` defaults silently to USD; throughput rises because errors aren't thrown.

> **Hint:** This is a contract violation or silent data fabrication. Keep validation and error policy at the trust boundary; never invent defaults without business backing.

### Scenario J — Histogram measures only successful requests

Candidate B cuts success p99 from 140 ms to 90 ms, yet timeouts jump from 0.2% to 5%. A report claims B “improved experience”.

> **Hint:** Count success/error/rejection rates, latency up to timeout, and offered rate. B may simply be shedding hard requests from the histogram. Decide against end-to-end SLOs.

### Scenario K — Buffer pool exceeds RAM

An application retains 300 × 4 MiB buffers to avoid reallocations inside a container with only 1 GiB RAM.

> **Hint:** Idle payload alone is ~1.2 GiB before overhead. Pools need a budget, shrink policy, OOM stress tests, and peak RSS measurements. Never prioritize allocation rate over process survival.

### Scenario L — Kernel gain wiped out by conversion

Hot scanning takes 8 ms in AoS vs 4 ms in SoA, yet import/export takes 7 ms and each request scans only once.

> **Hint:** AoS ~8 ms vs SoA ~11 ms under the simple model. Measure end-to-end, and consider layout conversion only where data is reused across multiple passes.

### Scenario M — Benchmark discards output

A microbenchmark loops over computations while throwing away the result. The JIT/optimizer may simplify or eliminate unobserved work.

> **Hint:** Observe outputs via controlled checksums, use a benchmark framework, and check results independently; never let the two variants execute unequal work units.

### Scenario N — Refactoring into anonymous arrays for speed

A system uses named-field DTOs. A team switches to `number[][]` with a comment “index 5 is status”, adding hundreds of mapping lines and schema bugs.

> **Hint:** Use array layouts strictly inside kernels that genuinely benefit, keeping typed contracts and boundary adapters. Measure post-mapping performance alongside maintenance cost.

### Scenario O — Shadow run triggers side effects twice

To compare old and new code, a team runs both paths on live payment requests, causing each path to issue a debit command.

> **Hint:** Shadow over snapshots using read-only/dry-run adapters, block side effects, and compare outputs at the same version. Never duplicate real actions just to benchmark.

### Scenario P — Lossy data transformation

A candidate converts storage to float32 and drops the old column, later revealing discrepancies. The team plans to roll back by casting float32 back to float64.

> **Hint:** Upcasting cannot recover discarded bits. Retain authoritative source snapshots, verification reports, and forward-fix runs; plan rollback before shipping.

### Scenario Q — Better counter yet worse E2E

A candidate cuts LLC misses/record by 20% yet raises instructions/record and pushes end-to-end p99 up 10%.

> **Hint:** Hardware counters are diagnostic evidence, not final goals. Check conversion overhead, extra work, CPU/GC/queueing, and re-measure the full workload; never ship on one PMU event.

### Scenario R — Tiny optimization with high review cost

A JIT trick shaves ~0.5% off a non-critical kernel while introducing custom layouts, global flags, and runtime-version-specific code.

> **Hint:** Check end-to-end impact, benchmark noise, regression risk, and maintenance hours. Often keeping the simpler baseline and optimizing a larger bottleneck wins.

### Scenario S — Batch optimization reorders processing

A pipeline groups events sharing a key to improve cache locality. Some same-key events swap order, changing final state.

> **Hint:** For non-commutative transforms, process in per-key sequence/version order, partition stably, and test replay. Never use batch throughput to excuse wrong final state.

### Scenario T — CI only tests all-active inputs

A SIMD candidate works whenever N is divisible by vector width and every item is active. Production hits K=0, `W+1` tails, and inactive NaNs, producing wrong counts and NaNs.

> **Hint:** Test N=0,1,W-1,W,W+1, K=0,1,N, varied masks, scalar oracles, and buffer lifetimes. Measure speed only after passing the correctness gate.

## 34. Auditable Performance Decision Record Template

A **performance decision record** helps future engineers understand why the team accepted a more complex kernel:

```text
Change: <ID / commit / author / date>
Question: <Which bottleneck affects which goal?>
Hypothesis: <What change is expected to improve it?>

Contracts preserved:
  Input schema / units / accepted values: <...>
  Output values / order / IDs: <...>
  Validation + error semantics: <...>
  Ownership + concurrency: <...>
  Exact vs tolerance: <...>

Verification:
  Reference implementation / golden fixtures: <...>
  Boundary/property/negative tests: <...>
  Scenario-specific security/integrity checks: <...>
  Failures and resolutions: <...>

Benchmark:
  Hardware / OS / runtime / flags: <...>
  Dataset version / seed / N / active density: <...>
  Warm-up / run count / histogram: <...>
  Kernel-only baseline vs candidate: <...>
  End-to-end baseline vs candidate: <...>
  Success/error/timeout: <...>
  Allocation/peak RSS: <...>
  Confidence and limitations: <...>

Maintainability:
  New invariants / layout docs: <...>
  Code complexity / API compatibility: <...>
  Reviewers and owners: <...>

Rollout:
  Canary / shadow plan: <...>
  Stop conditions: <...>
  Rollback / forward-fix: <...>

Decision: ACCEPT / REJECT / INVESTIGATE
Reason: <balance of correctness, benefit, risk, and cost>
```

**Never fabricate numbers as real benchmark results**. When figures are not yet measured, write `NOT_MEASURED` or `N/A` and state what must be measured next. For small changes, the template can stay concise; for storage migrations, security-sensitive paths, or real-time simulations, evidence should be deeper.

## 35. Checklist Before Accepting a “Faster” Optimization

1. **State the product goal:** p99, throughput, tick budget, memory, or cost.
2. **Know how much end-to-end time the code consumes** before optimizing.
3. **Define identical work units** and identical valid work across baseline/candidate.
4. **Write the input/output contract** including units and precision per field.
5. **Specify ordering semantics:** stable sequence vs unordered set/multiset.
6. **Verify IDs and relationships**, not just totals or counts.
7. **Test K=0, N=0, singletons, and `value=0`.**
8. **Test inactive sentinels, sparse/dense masks, and vector/chunk tails.**
9. **Reject bad masks, mismatched columns, and duplicate IDs** per contract.
10. **Never drop validation/authorization** to speed up a benchmark.
11. **Document the trusted-data boundary** if validation moves out of hot loops.
12. **Check for overflow** when using int32/byte offsets/counts.
13. **Define error tolerances** before switching float64→float32 or changing reduction order.
14. **Preserve snapshots/epochs** when computing results in parallel.
15. **Verify barriers and no-gap/no-overlap** across output partitions.
16. **Verify entity generations, persistent IDs, and stale handles.**
17. **Document ownership and lifetimes** when moving from copies to zero-copy/views.
18. **Test cancellation, retries, and buffer reuse** to uncover races.
19. **Keep errors, timeouts, and rejected records observable**, without silent skips.
20. **Use an independent oracle/golden fixtures**, never checking code against itself.
21. **Run differential/property/metamorphic tests** with reproducible seeds.
22. **Separate correctness suites from benchmark suites** to avoid timing assertion overhead.
23. **Match N, density, pattern, and data version** across variants.
24. **Label benchmark scope clearly:** kernel-only, conversion, or end-to-end.
25. **Include import/export and allocation costs** when incurred on the real path.
26. **Include warm-up and multiple runs/processes**, controlling load/JIT/GC.
27. **Report variance, sample size, and units**, not just the best percentage.
28. **Distinguish offered, accepted, and success throughput**, accounting for errors/timeouts.
29. **Measure p95/p99 across proper boundaries** rather than summing phase p99s.
30. **Measure allocated bytes/op with proper tools**, not inferred from heap delta.
31. **Measure peak RSS, pool retention, GC, and container limits.**
32. **Do not assume SIMD/cache gains from layout alone**; verify with tools when available.
33. **Evaluate conversion amortization and Amdahl's Law** to avoid negligible wins.
34. **Isolate complex code inside hot kernels** with clear contracts and module boundaries.
35. **Document layouts, invariants, and compiler/runtime assumptions.**
36. **Review maintenance cost, schema flexibility, and debuggability.**
37. **If results differ, classify as a product change** rather than an optimization.
38. **Keep shadow/canary runs free of duplicate side effects**, comparing aligned snapshots.
39. **Define stop conditions and rollback/forward-fix plans** before rollout.
40. **Keep regression tests and the decision record** once the optimization ships.

## Conclusion

**Trading off correctness or maintainability just for a faster measurement** is a thinking error: it elevates an out-of-context number above the real job the system exists to perform. Optimization under DOP must protect **schemas, contracts, identity, ordering, units, error bounds, and side effects**; optimization under DOD must weigh **layout, locality, ECS, batching, SIMD, and buffer ownership** over semantically identical data.

A faster kernel-only result can be a promising signal for deeper investigation, yet it is only deployable when the **correctness gate passes**, end-to-end performance improves on representative workloads, resources stay within budget, and maintenance risks are accepted deliberately. If an optimization requires less accurate results or changed behavior, route it through **contract/product design changes** rather than disguising it under a performance label. **Sustainable optimization means doing the right work at lower cost while keeping the system clear enough to verify, operate, and evolve.**
