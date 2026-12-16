# Testing Empty, Singleton, Sparse, and Large Datasets

In the **Testing** chapter of the **Data-Oriented Programming (DOP)** module, boundary cases are not decorative extras added after an algorithm "works" on sample data. They are often where **data contracts, memory layouts, and performance assumptions** are tested most rigorously.

Consider a system updating millions of entities or processing sensor measurement batches. With 100 valid elements, filtering and aggregation look simple. Yet when a batch is empty, splitting across three workers can create invalid ranges; when there is only one element, an `off-by-one` bug can wipe out the whole result; when data is sparse, a value of `0` can be mistaken for "absent"; and when data is very large, testing with full-array copies can run out of memory **before even testing the algorithm**.

In DOP, the goal is to represent data, validity conditions, inputs, and outputs **explicitly**, reduce shared mutable state, and separate processing from storage representation. In Data-Oriented Design (DOD), SoA scans, ECS, batching, locality, and SIMD make errors in indices, masks, chunks, capacity, or aliasing even more critical. Accordingly, this lesson uses **TypeScript/Node.js** as the illustrative language, while the principles apply to Java/JVM, C++, Rust, databases, and data pipelines.

**After this lesson**, readers can:

- Write clear contracts for empty inputs, single-element inputs, and inputs with zero valid elements.
- Distinguish sparse data from data containing many zeros; distinguish **holes, `undefined`, `null`, inactive slots, and tombstones**.
- Test scan, filter, stable compaction, aggregation, and chunk-splitting algorithms using quantitative invariants.
- Build independent reference oracles, differential tests, property-based tests, and metamorphic tests.
- Test large data using **virtual data sources, streaming, and batching**, without huge allocations.
- Detect index overflows, limit bugs, SoA/ECS inconsistencies, use-after-release, and synchronization bugs.
- Measure end-to-end costs across size, density, and distribution, never claiming speedups without measurements.

## 1. Why Must These Four Data Groups Be Tested Separately?

| Data Group | Common Risks | What Must Be Proven |
|---|---|---|
| **Empty (`N=0`)** | Divide by 0, indexing first element, empty chunks, ambiguous aggregate results | Function determines exact result or error per contract without indexing |
| **Singleton (`N=1`)** | `start/end` bugs, loop conditions, out-of-bounds neighbor access | Element processed exactly once; boundary rules are explicit |
| **Sparse (`K \ll N`)** | Confusing `0` with absent, wrong mask traversal, wrong ID↔offset mapping | Only valid elements processed; order and identity preserved |
| **Large (`N` huge)** | Overflow, memory spikes, OOM, GC pauses, conversion cost exceeding gains | Memory and time within budget; exact results across batch/chunk splits |

A test suite containing only arrays of length 10, 100, and 1,000 with all active elements easily misses all four groups above. "Testing on large data" does not replace "empty tests" either: an algorithm can run fine on a million elements yet fail immediately at `N=0`.

One common confusion: **N=0** (no slots) differs from **N>0, K=0** (slots exist, yet none are valid). An empty queue and an ECS array with millions of inactive slots both produce an empty active result, yet carry different structural costs and meanings.

## 2. Write the Contract Before Writing Tests

Suppose a kernel must aggregate values of active entities. We must decide:

1. **Input shape:** do `ids`, `values`, and `active` columns share the exact same slot count?
2. **What counts as active:** `active[i] === 1`, or is any non-zero value treated as true?
3. **What does ID mean:** is slot index `i` the entity ID?
4. **Values in inactive slots:** can they hold `NaN`, stale data, or sentinels?
5. **Empty aggregate:** `sum=0`, `count=0`, and `mean=null`, or throw an error?
6. **Does output preserve order:** compact active entries in slot order, or may order change?
7. **Mutation:** does the function mutate source data, or return views sharing backing buffers?
8. **Limits:** what are max total length, max active count, and max memory?
9. **Precision:** binary64, `float32`, safe integers, or decimals?
10. **Errors:** how are bad masks, mismatched column lengths, duplicate IDs, or non-finite active values handled?

This is a **sample contract**, not a universal rule for every app. The lesson picks these choices so code and tests stay self-consistent. If a product uses a different contract, tests must reflect the product rather than arbitrarily altering data to make code "pass tests".

### Test Responsibilities

```mermaid
flowchart TD
    A["Write contract and valid data domain"] --> B["Build simple reference model"]
    B --> C["Boundary tests: N=0, N=1, K=0, K=1"]
    C --> D["Sparse tests: mask, zero, holes, IDs"]
    D --> E["Large tests: chunks, overflow, memory"]
    E --> F["Compare optimized against oracle + invariants"]
    F --> G["Benchmark under identical semantics"]
    G --> H["Monitor and add regression tests"]
```

When switching storage from objects to SoA or adding SIMD/workers, **the output contract should remain unchanged** unless an explicit change is documented. Reference tests then serve to separate performance work from semantic bugs.

## 3. Distinguishing Different Kinds of "Empty"

The word "empty" covers at least four situations:

| Situation | Example | Usually Sensible Output |
|---|---|---|
| No slots | `new Float64Array(0)` | Result array of length 0 |
| Slots exist, none active | `values.length=500, all-zero mask` | Active count 0, empty compacted output |
| Record exists, field holds empty value | `note=""`, `value=0` | **Do not automatically treat the record as absent** |
| No data yet because stream is incomplete | Frame not fully received | Do not publish final result; wait or report incomplete |

**Never equate "no elements" with "average equals 0".** The mean of an empty set is undefined unless specified by a business rule. An API can return `null` or an `Option` type; silently returning 0 loses the distinction between "no data" and "an actual mean of 0".

Example testing aggregate rules:

```ts
type Aggregate = Readonly<{
  count: number;
  sum: number;
  mean: number | null;
}>;

function aggregateValues(values: ReadonlyArray<number>): Aggregate {
  let sum = 0;
  for (const value of values) {
    if (!Number.isFinite(value)) {
      throw new Error("Values must be finite");
    }
    sum += value;
    if (!Number.isFinite(sum)) {
      throw new Error("Sum overflowed");
    }
  }
  return {
    count: values.length,
    sum,
    mean: values.length === 0 ? null : sum / values.length
  };
}

console.log(aggregateValues([]));
// { count: 0, sum: 0, mean: null }
console.log(aggregateValues([0]));
// { count: 1, sum: 0, mean: 0 }
```

**Floating-point note:** binary64 addition has rounding error; `sum` can differ when changing reduction order, even though the problem is mathematically equivalent. Sum tests should define an explicit float comparison policy rather than assuming bit-for-bit equality across parallel sums.

## 4. The `N=0` Case Across Common Algorithms

| Algorithm | Mandatory Question |
|---|---|
| `map` | Return empty array or skip output? |
| `filter/compaction` | Return empty array of right type and capacity? |
| `reduce(sum)` | Is identity element 0 defined? |
| `min/max` | Is there a safe sentinel or must it return `null/Option`? |
| `average` | Avoids division by 0 and unintended `NaN`? |
| `prefix sum` | Returns empty array or exclusive prefix with leading 0? |
| `partition/chunk` | Avoids spawning dummy tasks or dividing by 0? |
| `sort/search` | Does search return "not found" per contract? |
| `ECS system` | Zero entities matching query: does system exit cleanly? |
| `serialization` | Is a zero-length frame/array valid format or treated as error? |

Example:

```ts
function minimum(values: ReadonlyArray<number>): number | null {
  if (values.length === 0) return null;
  let best = Number.POSITIVE_INFINITY;
  for (const value of values) {
    if (!Number.isFinite(value)) {
      throw new Error("Non-finite input");
    }
    if (value < best) best = value;
  }
  return best;
}

console.log(minimum([])); // null.
console.log(minimum([0])); // 0.
console.log(minimum([-5])); // -5.
```

Never write `Math.min(...values)` on large datasets just to make empty tests pass: spreading millions of elements as function arguments can hit runtime argument limits or exhaust memory. An explicit scan loop bounds memory easily and extends naturally to streaming.

## 5. Single Element Is a Strong Boundary Test

At `N=1`, assumptions like "there is always a second element" break immediately. Pay special attention to:

- `for (let i=0; i<n-1; i++)` not executing: is that the intended behavior?
- `[start,end)` range has `start=0,end=1`, not `end=0`;
- neighbor lookups `i-1`/`i+1` must follow boundary rules;
- compaction of one active element produces length 1; inactive produces length 0;
- min/max of a singleton equals that value;
- prefix sum of one element must clarify inclusive vs. exclusive semantics;
- batch sizes larger than `N` should not spawn hundreds of empty chunks unnecessarily.

### Example Stencil with an Explicit Boundary Policy

Rule: when no out-of-bounds neighbor exists, repeat the boundary element itself.

```ts
function smoothOnce(current: Float64Array): Float64Array {
  const next = new Float64Array(current.length);
  const n = current.length;
  for (let i = 0; i < n; i++) {
    const left = current[i === 0 ? 0 : i - 1];
    const right = current[i === n - 1 ? n - 1 : i + 1];
    next[i] = (left + current[i] + right) / 3;
  }
  return next;
}

console.log(Array.from(smoothOnce(new Float64Array(0)))); // []
console.log(Array.from(smoothOnce(Float64Array.of(9)))); // [9]
console.log(Array.from(smoothOnce(Float64Array.of(3, 6))));
// [4,5]
```

For a singleton, `left=center=right=9`, so output is 9. For `N=0`, the loop does not run and output has length 0; `current[-1]` is never read.

**Warning:** this is an illustrative kernel assuming finite inputs unmutated during execution. If inputs can contain `NaN` or be modified by another worker, add proper validation/snapshots. Not every neighbor algorithm uses "clamp/repeat edge" policy as here; verify your application's contract.

## 6. Testing the Empty and Singleton Matrix in Node.js

The TypeScript test snippets below assume a Node environment supporting `node:assert/strict`, with functions from prior sections in the **same module** or imported appropriately. They illustrate test logic rather than a full standalone runner project.

```ts
import assert from "node:assert/strict";

assert.deepStrictEqual(aggregateValues([]), {
  count: 0, sum: 0, mean: null
});
assert.deepStrictEqual(aggregateValues([0]), {
  count: 1, sum: 0, mean: 0
});
assert.deepStrictEqual(aggregateValues([-7]), {
  count: 1, sum: -7, mean: -7
});

assert.equal(minimum([]), null);
assert.equal(minimum([15]), 15);

assert.deepStrictEqual(
  smoothOnce(new Float64Array(0)),
  new Float64Array(0)
);
assert.deepStrictEqual(
  smoothOnce(Float64Array.of(-11)),
  Float64Array.of(-11)
);
```

With a test runner like `node:test` or Vitest/Jest, assertions can be split into separate test cases so failures pinpoint the exact condition. Function behavior is the core; frameworks do not replace picking expected outputs from the contract.

## 7. "Sparse Data" Has Multiple Representations

**Sparse data** means useful elements occupy only a small fraction of a large index/key space; it does not mean values are small or zero.

For example, a space of 10,000 entity IDs with only 37 active entities. Possible representations:

| Representation | Strength | Risk / Cost |
|---|---|---|
| Dense array + `activeMask` | Sequential scan, batch-friendly | Wastes space on inactive slots |
| `Map<ID,Value>` | No empty slots stored | Hash/entry overhead, uneven locality |
| Sorted `(index,value)` pairs | Stores only present items, good for sparse scan | Random lookup needs search/index |
| Bitset/bitmap | Compact active flags | Bit decoding, handling tail bits |
| CSR/CSC (sparse matrix) | Structured row/column scans | Harder offset invariants; costly structural edits |
| ECS sparse set | Entity ID ↔ dense component offset | ID/generation, swap-remove, stale indices |

If `K` is active elements and `N` is candidate slots, density is:

\[
\rho=\frac{K}{N},\quad N>0.
\]

For `N=0`, **do not define `K/N` as ordinary division**; density-reporting APIs can return `null` or a documented sentinel.

Example: `N=1,000,000, K=100` has density `0.0001` (`0.01%`). Yet an **active element with value=0** still counts toward `K`. Treating "`value !== 0` means active" is wrong whenever 0 is a valid value.

## 8. Distinguishing Holes, `undefined`, `null`, Zero, and Tombstones

In JavaScript, the following states can differ:

```ts
const holes = new Array<number | undefined>(3);
holes[1] = 0;
holes[2] = undefined;

console.log(0 in holes); // false: hole.
console.log(1 in holes); // true: value=0.
console.log(2 in holes); // true: explicit undefined.
console.log(holes[0]);   // undefined, yet no property at index 0.
console.log(holes[2]);   // undefined, property exists.

const typed = new Float64Array(3);
console.log(Array.from(typed)); // [0,0,0]: zero-initialized.
```

| Concept | Representation | Valid Data? |
|---|---|---|
| Hole in sparse JS array | `!(i in array)` | Depends on schema |
| Explicitly written `undefined` | `i in array` and `array[i]===undefined` | Depends on schema |
| `null` | Explicit value | Depends on schema |
| `0` | Complete numeric value | **Yes**, if 0 is in valid domain |
| Inactive mask | `active[i]===0` | Slot exists but is skipped |
| Tombstone | Deleted state kept for history/version | Not equivalent to never having existed |
| `NaN` | Non-finite number | May be invalid data or sentinel per contract |

`new Float64Array(3)` initializes all elements to 0, so **presence cannot be inferred** from value alone. To distinguish unpopulated slots, maintain `validMask`/`activeMask`, actual written count, or an explicit presence structure.

**Note:** `Array.prototype.map` skips holes, while some other traversals treat holes as `undefined`. Switching algorithms or calling `Array.from` can alter semantics. Tests should distinguish "sparse arrays with holes" from "dense arrays containing `undefined`".

## 9. Running SoA Model for Testing: IDs, Values, and Mask

We pick three equal-length columns:

```text
index:       0    1    2    3    4
ids:        42   10   99  101  120
values:    4.0   NaN  -3.0 0.0  8.0
active:      1    0    1    1    0

Active elements: 42→4, 99→-3, 101→0
Stable compaction output:
  ids      = [42,99,101]
  values   = [4,-3,0]
```

`NaN` at slot 1 is **invalid for computation**, yet because the mask marks it inactive and the contract ignores inactive values, this example **permits skipping it**. This is an important decision: if computing checksums over **all storage** or serializing inactive slots too, `NaN` must be handled per a dedicated contract.

```ts
type Slots = Readonly<{
  ids: Int32Array;
  values: Float64Array;
  active: Uint8Array;
}>;

function validateSlots(input: Slots): void {
  const n = input.ids.length;
  if (input.values.length !== n || input.active.length !== n) {
    throw new Error("All columns must have equal length");
  }
  const activeIds = new Set<number>();
  for (let i = 0; i < n; i++) {
    const mask = input.active[i];
    if (mask !== 0 && mask !== 1) {
      throw new Error("active mask must be 0 or 1");
    }
    if (mask === 0) continue; // Do not read inactive values.

    const id = input.ids[i];
    if (id < 0 || activeIds.has(id)) {
      throw new Error("Active IDs must be unique and nonnegative");
    }
    activeIds.add(id);
    if (!Number.isFinite(input.values[i])) {
      throw new Error("Active value must be finite");
    }
  }
}
```

**SoA invariant:** slot `i` across columns corresponds to the same entity. `ids[i]` is the logical identifier; `i` is only the current storage offset. Using `Set` in the validator keeps code simple yet uses `O(K)` memory for active IDs; for huge datasets, use unique constraints, sorted IDs, or hash partitioning to check within bounded memory.

## 10. Aggregation Reading Only Active Elements

Contract applied: `sum=0`, `count=0`, `mean=null` when no active elements; reads only active values; never mutates input.

```ts
function aggregateActive(input: Slots): Aggregate {
  validateSlots(input);
  let count = 0;
  let sum = 0;
  for (let i = 0; i < input.active.length; i++) {
    if (input.active[i] !== 1) continue;
    sum += input.values[i];
    count++;
    if (!Number.isFinite(sum)) {
      throw new Error("Active sum overflowed");
    }
  }
  return {
    count,
    sum,
    mean: count === 0 ? null : sum / count
  };
}

const exampleSlots: Slots = {
  ids: Int32Array.from([42, 10, 99, 101, 120]),
  values: Float64Array.from([4, NaN, -3, 0, 8]),
  active: Uint8Array.from([1, 0, 1, 1, 0])
};

console.log(aggregateActive(exampleSlots));
// { count: 3, sum: 1, mean: 1/3 (approx) }
```

**An optimization hazard:** if a kernel substitutes `if (active[i])` for `active[i] === 1`, it would accept mask `2`. Because the validator rejects masks outside `{0,1}`, both produce the same output on **valid inputs**; yet removing boundary validation alters semantics. Tests must include invalid masks to keep optimizations from turning into silent bugs.

### Boundary Cases for Active Aggregation

```ts
const emptySlots: Slots = {
  ids: new Int32Array(0),
  values: new Float64Array(0),
  active: new Uint8Array(0)
};

const noActive: Slots = {
  ids: Int32Array.from([5, 7]),
  values: Float64Array.from([NaN, Infinity]),
  active: Uint8Array.from([0, 0])
};

const oneActiveZero: Slots = {
  ids: Int32Array.of(77),
  values: Float64Array.of(0),
  active: Uint8Array.of(1)
};

assert.deepStrictEqual(aggregateActive(emptySlots), {
  count: 0, sum: 0, mean: null
});
assert.deepStrictEqual(aggregateActive(noActive), {
  count: 0, sum: 0, mean: null
});
assert.deepStrictEqual(aggregateActive(oneActiveZero), {
  count: 1, sum: 0, mean: 0
});

assert.throws(() => aggregateActive({
  ids: Int32Array.of(1),
  values: Float64Array.of(5),
  active: Uint8Array.of(2)
}));
assert.throws(() => aggregateActive({
  ids: Int32Array.of(1),
  values: new Float64Array(0),
  active: Uint8Array.of(1)
}));
```

Tests like `noActive` catch code that **accidentally reads inactive values**: replacing the loop with `values.reduce(...)` could yield `NaN` even with zero active elements.

## 11. Stable Compaction: Empty, Singleton, and Sparse Outputs

Compaction **packs valid elements** into contiguous output storage. In DOP/DOD, stable compaction has this contract:

- Retain only slots where `active[i] === 1`.
- Output columns share length `K`.
- Active elements in output **preserve their input slot order**.
- Values and IDs stay unchanged.
- Input is never mutated and no views into input are exposed.

A clear two-pass implementation:

```ts
type Packed = Readonly<{
  ids: Int32Array;
  values: Float64Array;
}>;

function compactActive(input: Slots): Packed {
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

This implementation runs in `O(N)` time and uses `O(K)` output space (besides `O(K)` ID-checking Set in the validator). At `K=0`, both outputs have length 0; at `K=1`, output holds only the selected element regardless of whether it was at the start, middle, or end of input.

### Representative Tests

```ts
assert.deepStrictEqual(compactActive(emptySlots), {
  ids: new Int32Array(0),
  values: new Float64Array(0)
});
assert.deepStrictEqual(compactActive(noActive), {
  ids: new Int32Array(0),
  values: new Float64Array(0)
});
assert.deepStrictEqual(compactActive(oneActiveZero), {
  ids: Int32Array.of(77),
  values: Float64Array.of(0)
});
assert.deepStrictEqual(compactActive(exampleSlots), {
  ids: Int32Array.from([42, 99, 101]),
  values: Float64Array.from([4, -3, 0])
});

// Single active element at the very end of input.
assert.deepStrictEqual(compactActive({
  ids: Int32Array.from([1, 2, 3]),
  values: Float64Array.from([9, 8, 7]),
  active: Uint8Array.from([0, 0, 1])
}), {
  ids: Int32Array.of(3),
  values: Float64Array.of(7)
});
```

**Never treat `ids[0]` as "data exists"**: ID 0 can be valid in other systems. Presence must be determined by masks or meaningful lengths, not incidental values.

## 12. Reference Oracle Independent of Optimized Kernels

If a test builds expected outputs by calling `compactActive` itself, algorithm bugs appear in both "actual" and "expected", making the test meaningless. A **structurally independent** oracle catches bugs.

For example, build reference data using named-field objects and standard `Array`:

```ts
type Row = Readonly<{ id: number; value: number }>;

function referencePacked(input: Slots): Row[] {
  // Oracle used only in tests within valid input domain.
  const rows: Row[] = [];
  for (let i = 0; i < input.active.length; i++) {
    if (input.active[i] === 1) {
      rows.push({
        id: input.ids[i],
        value: input.values[i]
      });
    }
  }
  return rows;
}

function unpackPacked(packed: Packed): Row[] {
  assert.equal(packed.ids.length, packed.values.length);
  const rows: Row[] = [];
  for (let i = 0; i < packed.ids.length; i++) {
    rows.push({ id: packed.ids[i], value: packed.values[i] });
  }
  return rows;
}

assert.deepStrictEqual(
  unpackPacked(compactActive(exampleSlots)),
  referencePacked(exampleSlots)
);
```

The oracle uses the **exact same active definition from the contract**, yet has different control flow and result representation. This catches offset/length bugs in SoA implementations. For complex semantics, oracles can be specified by domain experts or come from another implementation (Java, SQL, golden fixtures) to avoid **both paths sharing one bug**.

## 13. Test Matrix for Sparse Data

Density `K/N` is only **one** axis. Where active elements sit also matters greatly:

| Case | Illustrative Mask | Bugs Easily Exposed |
|---|---|---|
| All inactive | `000000` | Kernel still reads disabled slots |
| All active | `111111` | Wrong count, extra/dropped copies |
| Only first active | `100000` | Fails to keep first element |
| Only last active | `000001` | Off-by-one at tail |
| Alternating | `101010` | Wrong read/write pointers |
| Single middle cluster | `001110` | Wrong offset handling |
| Two distant clusters | `11000011` | Filter terminates early |
| Active with value 0 | `101` with middle/last = 0 | Confuses `0` with absent |
| Inactive with `NaN`/sentinel | `010` with inactive `NaN` | Reads data outside contract |
| Sparse non-contiguous IDs | `ids=[4,1000,99]` | Confuses ID with index |

**Do not test only 1% active** and stop. A 1%-active distribution packed at the front behaves differently from scattered clusters, both for compaction correctness and branch prediction/caching. Each workload needs representative distributions and deliberate edge cases.

## 14. Reproducible Random Data Generation

Property-based testing needs a **seed** so CI failures are reproducible. The code below generates valid inputs for small/medium `N` and multiple densities:

```ts
function seededRandom(seedValue: number): () => number {
  let seed = seedValue >>> 0;
  return () => {
    seed ^= seed << 13;
    seed ^= seed >>> 17;
    seed ^= seed << 5;
    return (seed >>> 0) / 0x1_0000_0000;
  };
}

function generateSlots(
  n: number,
  density: number,
  seed: number
): Slots {
  if (!Number.isSafeInteger(n) || n < 0 ||
      !Number.isFinite(density) ||
      density < 0 || density > 1) {
    throw new Error("Invalid generator arguments");
  }
  const next = seededRandom(seed);
  const ids = new Int32Array(n);
  const values = new Float64Array(n);
  const active = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    ids[i] = i; // Unique within Int32 range of this small test.
    active[i] = next() < density ? 1 : 0;
    values[i] = active[i] === 1
      ? Math.trunc(next() * 2001) - 1000
      : Number.NaN;
  }
  return { ids, values, active };
}

for (const n of [0, 1, 2, 3, 31, 32, 33, 257]) {
  for (const density of [0, 0.01, 0.5, 0.99, 1]) {
    for (const seed of [1, 7, 12345]) {
      const input = generateSlots(n, density, seed);
      const actual = compactActive(input);
      assert.deepStrictEqual(
        unpackPacked(actual),
        referencePacked(input)
      );
      const aggregate = aggregateActive(input);
      assert.equal(aggregate.count, actual.ids.length);
      // Oracle uses small integers: sum is exact.
      const oracleSum = referencePacked(input)
        .reduce((sum, row) => sum + row.value, 0);
      assert.equal(aggregate.sum, oracleSum);
    }
  }
}
```

**Generator limitations:** this is not a full property-based library and does not shrink failing inputs. It only generates small IDs that fit `Int32Array`; testing 64-bit or string IDs needs a different model. Seeded tests also do not replace manual edge cases like active only at the last index, invalid masks, or duplicate IDs.

## 15. Metamorphic Tests: Transformations with Predictable Consequences

When writing expected outputs for every large dataset is hard, test **relations between two runs**:

1. Appending an inactive slot at the end changes neither active list nor sum.
2. Changing an inactive slot's value changes no output.
3. Flipping one slot from inactive to active increases `count` by 1 and inserts the element at its slot position.
4. Keeping active rows while changing active IDs preserves output values and updates output IDs correspondingly.
5. Splitting data into chunks and concatenating stable compactions in chunk order equals full compaction.
6. An element-independent processing step yields the same result when varying batch/chunk sizes.

Example with differing stale values in inactive slots:

```ts
const first: Slots = {
  ids: Int32Array.from([10, 20, 30]),
  values: Float64Array.from([1, NaN, 3]),
  active: Uint8Array.from([1, 0, 1])
};
const second: Slots = {
  ids: Int32Array.from([10, 20, 30]),
  values: Float64Array.from([1, Infinity, 3]),
  active: Uint8Array.from([1, 0, 1])
};
assert.deepStrictEqual(compactActive(first), compactActive(second));
assert.deepStrictEqual(aggregateActive(first), aggregateActive(second));
```

This holds **because the contract forbids reading inactive values**. If the goal were a binary snapshot preserving all bytes—including inactive slots—this would no longer be an equivalence transformation. Metamorphic relations must follow the contract, not be chosen because tests are easy to write.

## 16. Large Data: Test Correctness Before Allocating

For large data, separate two questions:

1. **Is the algorithm right for huge indices/lengths and rare distributions?**
2. **Does the implementation run within system time and memory limits?**

These require **two test types**. Never allocate a multi-gigabyte `Float64Array` in a unit test just to see whether a partition function handles large `N`. Conversely, a virtual source simulating length **cannot prove** real memory usage when allocating huge buffers.

| Test Type | Approach | What It Proves |
|---|---|---|
| Length-boundary unit test | Pass large `N` into index math, no arrays allocated | No overflow/bad intervals in metadata logic |
| Small-oracle unit test | `N` in hundreds/thousands | Detailed results, ordering, filtering/merging accuracy |
| Medium streaming test | `N` in hundreds of thousands/millions, index-computed source | Chunked logic does not require all data in RAM |
| Real integration test | Real files/DB/buffers within budget | I/O, allocation, GC, schema, backpressure |
| Performance/stress test | Increase `N`, density, chunk size, workers | Latency/throughput/RSS and resource limits |

**Huge `N` does not imply huge `K`.** A 2-billion-ID domain with 100 active records should never force allocating 2 billion slots just to test sparse structures. Representations and test types must fit density and the question asked.

## 17. Virtual Data Sources for Testing Chunked Algorithms

Instead of allocating giant arrays, represent an **index-accessible read-only source**:

```ts
type VirtualSource = Readonly<{
  length: number;
  isActive(index: number): boolean;
  valueAt(index: number): number;
}>;

function everyFifth(n: number): VirtualSource {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new Error("Invalid virtual length");
  }
  return {
    length: n,
    isActive: (i) => i % 5 === 0,
    valueAt: (i) => (i % 11) - 5
  };
}

function foldVirtual(
  source: VirtualSource,
  chunkSize: number
): { count: number; sum: number } {
  if (!Number.isSafeInteger(source.length) ||
      source.length < 0 ||
      !Number.isSafeInteger(chunkSize) ||
      chunkSize <= 0) {
    throw new Error("Invalid source length or chunk size");
  }

  let count = 0;
  let sum = 0;
  for (let start = 0; start < source.length;) {
    // Use length-start to avoid adding past safe integer limits.
    const take = Math.min(chunkSize, source.length - start);
    const end = start + take;
    for (let i = start; i < end; i++) {
      if (!source.isActive(i)) continue;
      const value = source.valueAt(i);
      if (!Number.isFinite(value)) {
        throw new Error("Active source value must be finite");
      }
      sum += value;
      count++;
      if (!Number.isFinite(sum)) {
        throw new Error("Virtual sum overflowed");
      }
    }
    start = end;
  }
  return { count, sum };
}
```

This model uses **O(1) scan memory**, allocating no array of `source.length`. It separates **logical length** from **storage capacity**, a core DOP idea. Still, time remains `O(N)`: passing `N=10^{12}` would spin the loop far too long for a reasonable unit test.

### Testing Invariance Under Chunk Size Changes

```ts
for (const n of [0, 1, 2, 5, 6, 31, 32, 33, 1_001]) {
  const source = everyFifth(n);
  const expected = foldVirtual(source, 1);
  for (const size of [2, 3, 7, 64, 1_024]) {
    assert.deepStrictEqual(
      foldVirtual(source, size),
      expected
    );
  }
  // Active indices: 0,5,10,... < n.
  assert.equal(expected.count, Math.ceil(n / 5));
}

const largeVirtual = everyFifth(1_000_001);
const a = foldVirtual(largeVirtual, 1_024);
const b = foldVirtual(largeVirtual, 65_536);
assert.deepStrictEqual(a, b);
assert.equal(a.count, 200_001);

assert.throws(() => foldVirtual(everyFifth(10), 0));
assert.throws(() => everyFifth(Number.MAX_SAFE_INTEGER + 1));
```

Here `valueAt` returns small integers whose sum stays within exact representation in the chosen tests, so comparing `sum` directly is appropriate. **Do not generalize** that arbitrary float reductions across chunks always match bit-for-bit; if chunks compute subtotals merged in different orders, define tolerances or fixed reduction trees.

## 18. Range Partitioning: Check with Arithmetic Before Allocating Bitmaps

A range-splitting function `[start,end)` must guarantee:

\[
[0,N)=\bigcup_j[start_j,end_j)
\]

with non-overlapping ranges and no skipped elements. For `N=0`, the result can be an **empty partition list**. For `N=1`, one partition `[0,1)` suffices even if 64 workers are requested.

```ts
type Range = Readonly<{
  workerId: number;
  start: number;
  end: number;
}>;

function partitionRanges(
  total: number,
  requestedWorkers: number
): Range[] {
  if (!Number.isSafeInteger(total) || total < 0 ||
      !Number.isSafeInteger(requestedWorkers) ||
      requestedWorkers <= 0) {
    throw new Error("Invalid partition arguments");
  }
  if (total === 0) return [];

  const count = Math.min(total, requestedWorkers);
  const quotient = Math.floor(total / count);
  const remainder = total % count;
  const ranges: Range[] = [];
  let cursor = 0;

  for (let workerId = 0; workerId < count; workerId++) {
    const size = quotient + (workerId < remainder ? 1 : 0);
    const end = cursor + size;
    ranges.push({ workerId, start: cursor, end });
    cursor = end;
  }
  return ranges;
}

function verifyRangeCover(total: number, ranges: ReadonlyArray<Range>) {
  if (!Number.isSafeInteger(total) || total < 0) {
    throw new Error("Invalid total");
  }
  let expectedStart = 0;
  for (let i = 0; i < ranges.length; i++) {
    const part = ranges[i];
    if (part.workerId !== i ||
        !Number.isSafeInteger(part.start) ||
        !Number.isSafeInteger(part.end) ||
        part.start !== expectedStart ||
        part.end <= part.start ||
        part.end > total) {
      throw new Error("Gap, overlap or invalid partition");
    }
    expectedStart = part.end;
  }
  if (expectedStart !== total) {
    throw new Error("Partitions do not cover the source");
  }
}
```

**Advantage of range-level checks:** loops only over **partition count**, needing no `Uint8Array(N)` to mark visited items. You can test `N` larger than practical typed-array capacities.

```ts
for (const n of [0, 1, 2, 3, 31, 32, 33, 1000]) {
  for (const workers of [1, 2, 3, 8, 64]) {
    verifyRangeCover(n, partitionRanges(n, workers));
  }
}

// Checks metadata only, DOES NOT allocate over 4 billion elements.
const hugeLength = 2 ** 32 + 17;
const hugeRanges = partitionRanges(hugeLength, 8);
verifyRangeCover(hugeLength, hugeRanges);

assert.deepStrictEqual(partitionRanges(0, 4), []);
assert.deepStrictEqual(partitionRanges(1, 4), [
  { workerId: 0, start: 0, end: 1 }
]);
assert.throws(() => partitionRanges(8, 0));
assert.throws(() => partitionRanges(-1, 4));
```

**What remains unproven:** `verifyRangeCover` only validates the **partitioning plan**. It cannot guarantee real workers do not write outside their assigned ranges, double-write elements, or abort mid-task. Parallel execution requires instrumentation, barriers, and output reconciliation.

## 19. Large-Index Bugs: Safe Integers, Bitwise Ops, and Offsets

In JavaScript, `number` represents integers accurately in:

\[
-(2^{53}-1)\le n\le 2^{53}-1.
\]

Some bugs appear only when `N` is large:

- Using `n | 0` to "coerce to integer" truncates to **signed 32-bit**, potentially turning negative.
- Using `index << 2` to compute byte offsets also suffers 32-bit bitwise truncation.
- Computing `count * stride` without checking safe integers/allocation limits.
- Adding `start + chunkSize` near `Number.MAX_SAFE_INTEGER` loses precision.
- Assuming `TypedArray.length` supports every safe integer: actual limits depend on runtime, memory, and OS resources.
- Packing 64-bit database IDs into `Int32Array` truncates/overflows; small tests may miss it.

```ts
const largeIndex = 2 ** 32 + 3;
console.log(largeIndex | 0); // 3, no longer 4294967299.

function byteCount(
  elements: number,
  stride: number,
  maxAllowedBytes: number
): number {
  if (!Number.isSafeInteger(elements) || elements < 0 ||
      !Number.isSafeInteger(stride) || stride <= 0 ||
      !Number.isSafeInteger(maxAllowedBytes) ||
      maxAllowedBytes < 0) {
    throw new Error("Invalid size arguments");
  }
  const total = elements * stride;
  if (!Number.isSafeInteger(total) ||
      total > maxAllowedBytes) {
    throw new Error("Size exceeds supported budget");
  }
  return total;
}

assert.equal(byteCount(0, 8, 1_000_000), 0);
assert.equal(byteCount(1, 8, 1_000_000), 8);
assert.equal(byteCount(125_000, 8, 1_000_000), 1_000_000);
assert.throws(() => byteCount(125_001, 8, 1_000_000));
assert.throws(() => byteCount(
  Number.MAX_SAFE_INTEGER, 8, Number.MAX_SAFE_INTEGER
));
```

**Note:** even when `byteCount` returns a valid number, the allocator can still fail due to RAM, object caps, fragmentation, or runtime configuration. **Arithmetic checks are necessary, not a guarantee of successful allocation**.

## 20. Prefix Sums and Valid Element Counts at Scale

Parallel stable compaction typically needs:

1. Each chunk counts active elements `count_j`.
2. Compute **exclusive prefix sums** to get each chunk's output offset.
3. Each worker writes its chunk's elements into non-overlapping output ranges.
4. Publish output only after all scatters finish.

```text
chunkCounts:  [3, 0, 2, 1]
offsets:      [0, 3, 3, 5]
totalActive:   6

Chunk 0: writes [0,3)
Chunk 1: writes [3,3)  (empty)
Chunk 2: writes [3,5)
Chunk 3: writes [5,6)
```

### Prefix Function Testable Even with Empty Chunks

```ts
type PrefixPlan = Readonly<{
  offsets: number[];
  totalActive: number;
}>;

function planCompaction(counts: ReadonlyArray<number>): PrefixPlan {
  const offsets: number[] = [];
  let cursor = 0;
  for (const count of counts) {
    if (!Number.isSafeInteger(count) || count < 0) {
      throw new Error("Invalid active count");
    }
    offsets.push(cursor);
    if (count > Number.MAX_SAFE_INTEGER - cursor) {
      throw new Error("Prefix count exceeds safe integer range");
    }
    cursor += count;
  }
  return { offsets, totalActive: cursor };
}

assert.deepStrictEqual(planCompaction([]), {
  offsets: [], totalActive: 0
});
assert.deepStrictEqual(planCompaction([0]), {
  offsets: [0], totalActive: 0
});
assert.deepStrictEqual(planCompaction([1]), {
  offsets: [0], totalActive: 1
});
assert.deepStrictEqual(planCompaction([3, 0, 2, 1]), {
  offsets: [0, 3, 3, 5], totalActive: 6
});
assert.throws(() => planCompaction([-1]));
assert.throws(() =>
  planCompaction([Number.MAX_SAFE_INTEGER, 1])
);
```

These tests catch bugs that **skip empty chunks while shifting offsets wrongly** or accumulate totals in signed 32-bit ints. For real output typed arrays, also verify `totalActive` fits allocation budgets. Validating prefix metadata does not prove the allocator can allocate the full output.

### Scatter Invariant

With `offset_j` and `count_j`:

\[
[offset_j, offset_j+count_j)
\]

must not overlap and must unite to `[0,totalActive)`. If scatters only read an input snapshot and each worker writes strictly to its assigned range, no global per-element atomic counter is needed. **Barrier before prefix** and **barrier after scatter** are essential for a complete output.

## 21. Bitsets and Edge Cases at 32-Bit Word Boundaries

When storing only active/inactive flags, a bitmap reduces memory versus `Uint8Array`: theoretically **1 bit/slot** instead of 1 byte/slot. Yet it introduces boundary tests around every 32-bit word:

```text
N=0    → 0 words
N=1    → 1 word, only bit 0 is meaningful
N=31   → 1 word
N=32   → 1 word, bit 31 is meaningful
N=33   → 2 words, bit 0 of second word is meaningful
```

```ts
function packMask(mask: Uint8Array): Uint32Array {
  const words = new Uint32Array(Math.ceil(mask.length / 32));
  for (let i = 0; i < mask.length; i++) {
    if (mask[i] !== 0 && mask[i] !== 1) {
      throw new Error("Mask must be 0 or 1");
    }
    if (mask[i] === 1) {
      words[Math.floor(i / 32)] |= 1 << (i % 32);
    }
  }
  return words;
}

function unpackMask(
  words: Uint32Array,
  logicalLength: number
): Uint8Array {
  if (!Number.isSafeInteger(logicalLength) ||
      logicalLength < 0 ||
      logicalLength > 1_000_000 || // Demo budget; raise carefully.
      words.length !== Math.ceil(logicalLength / 32)) {
    throw new Error("Invalid bitmap length");
  }
  const out = new Uint8Array(logicalLength);
  for (let i = 0; i < logicalLength; i++) {
    out[i] = (words[Math.floor(i / 32)] >>> (i % 32)) & 1;
  }
  return out;
}

for (const n of [0, 1, 2, 31, 32, 33, 63, 64, 65, 129]) {
  const mask = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    mask[i] = i % 3 === 0 ? 1 : 0;
  }
  if (n > 0) mask[n - 1] = 1; // Last meaningful bit.
  if (n > 31) mask[31] = 1;  // High bit of first word.
  assert.deepStrictEqual(unpackMask(packMask(mask), n), mask);
}
```

In JavaScript, `<<`/`>>>` operate on 32-bit operands. `1 << 31` yields a signed negative intermediate value, yet storing into `Uint32Array` preserves the bit pattern; `>>>` in the decoder extracts the right bit.

**Tail bits:** bits past `logicalLength` in the last word are not valid slots. The code above zero-initializes the buffer and sets only valid bits. If receiving external bitmaps, the schema must specify whether to **reject non-zero tail bits or ignore them**, never counting them as live entities. Tests should directly set tail bits to verify policy enforcement.

## 22. Sparse Data in ECS: Entity ID Is Not an Offset

An ECS may use:

```text
Entity ID:    7     42     9001
Dense index:  0      1        2
Position:     x7    x42      x9001
```

Code using `position[entityId]` fails when IDs are large or sparse. The `entityId → dense index` mapping must stay updated on entity add/remove, especially with **swap-and-remove**.

### A Small Test Catching Stale Offsets

```ts
type DenseEntity = Readonly<{ id: number; value: number }>;

function removeBySwap(
  rows: DenseEntity[],
  removeIndex: number
): void {
  if (!Number.isInteger(removeIndex) ||
      removeIndex < 0 || removeIndex >= rows.length) {
    throw new Error("Invalid remove index");
  }
  const lastIndex = rows.length - 1;
  rows[removeIndex] = rows[lastIndex];
  rows.pop();
}

const entities: DenseEntity[] = [
  { id: 7, value: 10 },
  { id: 42, value: 20 },
  { id: 9001, value: 30 }
];

removeBySwap(entities, 1);
assert.deepStrictEqual(entities, [
  { id: 7, value: 10 },
  { id: 9001, value: 30 }
]);
assert.equal(entities[1].id, 9001);
```

After the operation, **dense index 1 is no longer entity 42**. Any old reference caching `index=1` now points to entity 9001. In a real ECS, update the `ID→index` map, validate entity handle generations, and prevent readers from keeping stale query views past structural-change barriers.

### ECS Matrix to Include

| State | Expectation |
|---|---|
| No entity matches query | Empty output, never reads junk chunks |
| One matching entity | Processed exactly once |
| Huge IDs with only a few components | ID lookup never allocates by `maxId` unnecessarily |
| Inactive slot holds old data | System skips via mask/query |
| Remove first/middle/last entity | Swap-remove and mappings stay consistent |
| Sparse component absent on an entity | Never reads default as if component existed |
| Entity ID reuse | Old handle caught by generation check |
| Archetype chunk move | ID preserved, offset/query version updated |
| Parallel query | Chunks/partitions write independently with barrier |

A test checking only **component counts** without checking **IDs and associations** misses "right count, wrong entity" bugs.

## 23. Snapshots, Aliasing, and Buffer Reuse in Tests

An output looking right immediately after computation yet mutating on the next step is a lifetime bug. For instance, `subarray` creates a view, not a copy:

```ts
const input = Float64Array.from([10, 20, 30, 40]);
const view = input.subarray(1, 3);
const snapshot = input.slice(1, 3);

input[1] = 99;
assert.equal(view[0], 99);      // Same backing buffer.
assert.equal(snapshot[0], 20);  // Independent copy.
```

In our sample compaction, outputs allocate `new Int32Array(K)` and `new Float64Array(K)` and share nothing with inputs:

```ts
const source: Slots = {
  ids: Int32Array.from([1, 2]),
  values: Float64Array.from([10, 20]),
  active: Uint8Array.from([1, 0])
};
const packed = compactActive(source);
source.values[0] = 999;
assert.equal(packed.values[0], 10);
```

When optimizing to return **zero-copy views**, the contract changes completely: callers must not keep views after producers return buffers to pools, write the next frame, or swap double buffers. Tests must extend consumer lifetimes and have producers reuse buffers early. With multiple workers, writing disjoint indices alone does not prove safety; memory ordering and publication barriers are still needed.

**TypeScript `Readonly` does not freeze typed arrays at runtime.** For shared data, tests must verify actual ownership rules rather than type declarations alone.

## 24. Verifying Actual Partition Execution Drops Nothing and Double-Writes Nothing

The range check in section 18 tests only the plan. In tests with moderate `N`, attach a **visitation bitmap** to verify each slot is processed exactly once:

```ts
function assertExactlyOnce(
  n: number,
  ranges: ReadonlyArray<Range>
): void {
  // Use only for small/medium N in tests; never allocate huge
  // arrays for metadata checks.
  if (!Number.isSafeInteger(n) || n < 0 || n > 1_000_000) {
    throw new Error("Test size exceeds bitmap budget");
  }
  const visits = new Uint8Array(n);
  for (const range of ranges) {
    for (let i = range.start; i < range.end; i++) {
      if (i < 0 || i >= n || visits[i] !== 0) {
        throw new Error("Out-of-range or duplicate visit");
      }
      visits[i] = 1;
    }
  }
  for (let i = 0; i < n; i++) {
    if (visits[i] !== 1) {
      throw new Error("Unvisited slot " + i);
    }
  }
}

for (let n = 0; n <= 300; n++) {
  for (const workers of [1, 2, 3, 4, 8, 16, 64]) {
    assertExactlyOnce(n, partitionRanges(n, workers));
  }
}
```

For real parallel outputs, observe differently:

- Each task reports `partitionId`, `start`, `end`, `inputVersion`, `outputDigest`, and status.
- Coordinator rejects duplicate completions, stale-epoch results, and out-of-range intervals.
- Barriers open only when every **required** partition succeeds.
- Use per-key checksums/comparisons to catch wrong values, not just task counts.
- If a worker dies mid-write, output is uncommitted or supports idempotent retries.

In some kernels, an "unwritten" sentinel can be prefilled in output, yet **never use valid values like 0 or `NaN` as sentinels if they can occur normally**. A separate visitation mask in tests is usually clearer.

## 25. Concurrency and Phase-Order Testing on Edge Data

Adding workers introduces new edge cases:

| Case | Bug Exposed |
|---|---|
| `N=0, P>0` | Waiting at barrier for nonexistent participants, deadlock |
| `N=1, P=64` | Spawning 63 empty tasks or double-writing one slot |
| `K=0` | Distributing 0-byte output yet still attempting scatter |
| `K=1` in last chunk | Wrong prefix offset at tail |
| One chunk finishes very slowly | Next phase reads incomplete results |
| One task errors | `Promise.all` rejects while another worker is still writing |
| Stale task returns after retry | Old-epoch result overwrites fresh snapshot |
| Partitions increment global count | Lost update without atomic/reduction |
| ECS structural change mid-phase | Offsets read after mapping shifts |
| Consumer holds old output view | Buffer swap/reuse corrupts snapshot |

### Same Algorithm, Multiple Parallelism Levels

1. **Sequential reference**: processes input with straightforward code.
2. **Partitioned sequential**: runs partitions one by one, verifying against reference.
3. **Actual parallel**: runs across workers/threads and awaits barrier; compares against reference.
4. **Schedule stress**: injects delays, faults, cancellations, retries, and out-of-order completions.

Passing step 2 does not prove step 3 has memory safety or right ordering. Yet if step 2 fails, never advance to step 3 where complexity rises. **Separating data-partitioning correctness from scheduler correctness** speeds up debugging.

## 26. Performance Testing Across Both `N` and Density

Two algorithms with the same `O(N)` complexity still differ in cost when:

- `N` is small vs. large;
- `K/N` is near 0%, 1%, 50%, or 100%;
- active elements are clustered vs. scattered;
- fields are read as AoS vs. SoA;
- inputs/outputs are freshly allocated vs. pooled;
- running on one vs. multiple workers;
- each element needs heavy math vs. a single addition;
- converting dense/sparse or serializing outputs.

### Benchmark Matrix to Plan Upfront

| N | Active Density | Distribution | Question |
|---:|---:|---|---|
| 0 | N/A | Empty | Empty-path overhead/semantics |
| 1 | 0% and 100% | Singleton | Handled cleanly without bloat |
| 32/33 | 0–100% | 32-bit word edge | Bitmaps/tails/loops |
| 1,024 | 1%, 50%, 99% | Random and clustered | Branch/copy overhead |
| 100,000 | 0%, 1%, 50%, 100% | Representative distribution | Typical throughput |
| 1,000,000 | 0%, 1%, 50%, 100% | Uniform and skewed | Bandwidth, GC, allocation |
| Larger | Per machine budget | Real data | Peak memory, batching, backpressure |

**Not every cell needs to run** in unit tests. Empty/singleton tests run fast in CI; large benchmarks/stress tests run on schedule or representative hosts with explicit resource limits.

### Simple Measurement Harness in Node.js

```ts
import { performance } from "node:perf_hooks";

function benchmarkCompaction(
  n: number,
  density: number,
  runs = 30
) {
  if (!Number.isSafeInteger(runs) || runs <= 0) {
    throw new Error("runs must be positive");
  }
  const input = generateSlots(n, density, 20261213);
  const durations: number[] = [];
  let checksum = 0;

  // Warm-up within current budget.
  for (let k = 0; k < 10; k++) compactActive(input);

  for (let k = 0; k < runs; k++) {
    const start = performance.now();
    const output = compactActive(input);
    durations.push(performance.now() - start);
    checksum += output.ids.length;
    // Never place oracle or assert inside the timed region.
    assert.deepStrictEqual(
      unpackPacked(output),
      referencePacked(input)
    );
  }

  durations.sort((a, b) => a - b);
  return {
    n,
    density,
    medianMs: durations[Math.floor(durations.length / 2)],
    checksum
  };
}

console.log(benchmarkCompaction(1_024, 0.01));
// Timings depend on hardware and runtime; never guess numbers.
```

**Reading measurements properly:** this harness measures `compactActive` **including validation, counting `K`, allocating output, and writing output**. For end-to-end pipeline time, also include data import/conversion, downstream kernels, and serialization/export. Measure `allocation rate`, `process.memoryUsage()`, GC counts, and p95/p99 separately on representative workloads. Running `assert` after timing can still affect GC on the next iteration; serious benchmarks separate correctness suites from measurement suites or use dedicated benchmarking tools.

**Especially at `N=0`:** tiny durations are easily skewed by call/timer overhead. Never conclude one algorithm is faster from a few `performance.now()` timings on an empty array.

## 27. Memory and Large Data: Avoid Needless OOM in Tests

Some operations are harmless at small `N` yet double or triple memory footprint at large `N`:

```text
Input SoA:
  ids    : N × 4 bytes
  values : N × 8 bytes
  active : N × 1 byte
  → Theoretical payload ≈ 13N bytes.

Two-pass stable compaction:
  output.ids    : K × 4 bytes
  output.values : K × 8 bytes
  → Output payload ≈ 12K bytes.

Plus:
  ID-validation Set, objects/Maps, alignment, GC metadata,
  scratch buffers, task queues, checksums, snapshots...
```

At `N=1,000,000` and `K=N`, **raw array payloads** are roughly 13 MB input plus 12 MB output, **excluding** the ID `Set` and overhead. Making extra copies of output for assertions raises peak memory. These are rough estimates, not measured RSS.

### Rules for Large-Data Tests

- Cap allocated bytes per fixture; compute `length × stride` with safe integers.
- Use **virtual sources** for metadata/partition checks and streaming algorithms.
- Use **file/chunk generators** to test I/O paths without holding all data in RAM.
- Never use `[...hugeArray]`, `Math.max(...hugeArray)`, or stringify full outputs in assertions.
- Keep oracles small or verify with chunk/specified golden hashes; compare by ID to avoid uncontracted read-order assumptions.
- Do not retain all historical outputs in benchmarks when measuring memory/throughput.
- Test **cancellation, timeouts, worker failures, and early-ending sources** to detect leaked buffers/leases.

### Never Use Hashes to Replace All Tests

Full-output hashes help compare two large datasets quickly, yet:

1. They require **canonical serialization** over schema, order, numeric types, and version.
2. Both paths can share a business logic bug using the same wrong rule.
3. A weak checksum can mask bugs as errors cancel out.
4. Hashes do not prove consumers dropped views to pooled buffers.

For critical data, combine **per-key invariants, counts, group totals, golden cases, hash/chunk checks**, and targeted sampling. For schema-migrated persisted data, retain metadata to trace errors.

## 28. Fault Injection: Testing How the System Fails

Do not test only "everything is valid and finishes". Intentional faults:

| Injected Fault | Contract Expectation |
|---|---|
| `N` negative or not a safe integer | Reject before allocating/running |
| Chunk size 0 or negative | Reject, no infinite loop |
| Mask contains 2/255 | Reject or normalize per **explicitly documented** policy |
| Active value `NaN`/`Infinity` | Reject, never produce fake valid aggregate |
| SoA columns differ in length | Reject, never ignore trailing elements |
| Duplicate active ID | Reject or handle per explicit policy |
| Source truncated mid-batch | Do not publish incomplete batch results |
| Worker cancelled mid-scatter | Do not commit half-written output |
| Early buffer-pool return | Consumer never reads reallocated data |
| Chunk retry | Never produces duplicate output/side effects |
| Disconnect after write | Distinguish "write committed" from "ACK received" |
| Large `N` exceeding memory budget | Controlled error, never allocates unboundedly |

### Some Negative Assertions

```ts
assert.throws(() => aggregateActive({
  ids: Int32Array.from([1, 1]),
  values: Float64Array.from([2, 3]),
  active: Uint8Array.from([1, 1])
}));

assert.throws(() => compactActive({
  ids: Int32Array.of(5),
  values: Float64Array.of(Infinity),
  active: Uint8Array.of(1)
}));

assert.throws(() => planCompaction([0, -3, 2]));
assert.throws(() => partitionRanges(5, Number.NaN));
assert.throws(() => byteCount(100_000, 16, 100));
```

In distributed systems, not every fault immediately throws: parsers may return `Result`, batches may quarantine, workers may cancel, or queues may reject tasks. Tests must check **completion state and external side effects**, not merely "did the function throw".

## 29. Common Misconceptions and Pitfalls

**"Empty array means the average is 0."** No. Empty sum has identity 0; empty mean needs its own contract, e.g., `null`.

**"If `N=10^6` passes, we don't need `N=0` and `N=1`."** No. Divide-by-zero, first/last indexing, or empty-task bugs often appear only at tiny `N`.

**"Zero means missing in sparse data."** No. A measurement, position, or health of 0 can be completely valid.

**"Holes and explicit `undefined` in JS arrays are identical."** No. Property presence (`in`) and traversal methods behave differently.

**"A zero-initialized `TypedArray` means every slot has valid data."** No. Presence requires masks, counts, or schemas.

**"Testing 1% density is enough."** No. Active-at-start/end, clustered, alternating, all-active, and all-inactive patterns also matter.

**"Entity ID and dense component array index are the same."** No. ECS has mappings and generations; structural changes shift offsets.

**"Right partition cover means workers never overwrite each other."** No. That is only metadata; execution must be tested separately.

**"Random data generation is enough without saving seeds."** No. Seeds reproduce failures, and edge cases must be forced explicitly.

**"An oracle reusing the optimized algorithm is independent proof."** No. Both paths can share the same bug.

**"Matching total, count, and hash mean all records are right."** No. Swapped values, wrong mappings, or business bugs can go unnoticed.

**"A typed array can use any length up to `MAX_SAFE_INTEGER`."** No. Actual runtime and memory limits are much smaller.

**"Using `n|0` safely converts large `N` to integer."** No. It truncates to signed 32-bit.

**"Using `subarray` copies data."** No. It normally shares the backing buffer and reflects source writes.

**"`Promise.all` finishing a task means all outputs are ready."** No. Only when all required tasks succeed and the scheduler enforces barriers/publication.

**"SIMD or SoA is always faster on sparse data."** No. Account for masks, branches, compaction, conversion, and bandwidth on representative workloads.

**"Fastest benchmark skips validation."** Unfair if baseline and optimized versions do not uphold the same safety contract.

**"Large `N` must be tested by allocating one gigantic array."** No. Metadata tests, virtual sources, and streaming verify many invariants without OOM; integration tests still measure real memory.

## 30. Practice Exercises and Scenarios

### Scenario A — Sum and Mean of an Empty Set

A statistics function returns `sum=0, mean=0` when `values=[]`. A dashboard treats this as an average measurement of 0. What is the bug and how should tests be fixed?

> **Hint:** empty sum can be 0, yet mean has no data. Return `count=0, mean=null` or `Option`; test to distinguish from `values=[0]`.

### Scenario B — `N=1` with a Stencil

A kernel reads `values[i-1]` and `values[i+1]` with no boundary policy. At `N=1`, output becomes `NaN`. What is needed?

> **Hint:** define boundary policy (clamp/repeat edge, periodic, zero-padding...) then test `N=0,1,2`. Never pick a policy arbitrarily just to make tests pass.

### Scenario C — Sparse Mask and Zero Values

A slot has `active=1` yet `value=0`. Code uses `if (value)` to compact, dropping the entity. How do you catch it?

> **Hint:** test active zeros at start/middle/end; filter by mask, never by value truthiness.

### Scenario D — Sparse IDs in ECS

Entity IDs are 10, 1,000, and 9,000,001; a system allocates `new Float64Array(maxId+1)` and uses ID as offset. What optimization fits?

> **Hint:** decouple logical ID from dense index using sparse-set/map lookup; test with huge IDs and small `K` to catch `maxId`-sized allocations.

### Scenario E — Stable Compaction

Input mask `[0,1,0,1]`, IDs `[40,50,60,70]`. What must output be if order matters?

> **Hint:** `ids=[50,70]`, exact two elements, preserving source order. Also test `[0,0,0,0]` and `[1]`.

### Scenario F — Bug in the Last Word of a Bitmap

A 33-slot bitmap needs two words. Code computes `N/32` truncated to 1 word. Which case catches it?

> **Hint:** `N=31,32,33` with active bit at index 32. Word count requires `ceil(N/32)`.

### Scenario G — Large `N` Turning Index Negative

A scheduler writes `total | 0` to coerce to integer. When `total` exceeds `2^31`, it turns negative. Fix the contract and tests?

> **Hint:** `Number.isSafeInteger` and application bounds; never use 32-bit bitwise ops for large logical lengths. Test via metadata instead of allocating huge arrays.

### Scenario H — Empty Chunk Mid-Compaction

Per-chunk counts are `[3,0,2,1]`. What are the right offsets and total?

> **Hint:** Offsets `[0,3,3,5]`, `totalActive=6`. Verify chunk 1 does not corrupt chunk 2's offset.

### Scenario I — Reusing Buffers in an Async Pipeline

A worker returns a `subarray` view while the producer reuses the backing buffer for the next batch. Old consumers see data mutate. What should be done?

> **Hint:** copy snapshots, transfer ownership/leases, or block producer writes until consumer ACKs. Test lifetimes rather than checking only right after view creation.

### Scenario J — Stress Test Causing OOM in CI

A team tries `N=10^9` by allocating multiple typed arrays and oracle copies. CI runs out of RAM before assertions run. How to redesign?

> **Hint:** separate metadata tests with `partitionRanges(N,P)`, virtual/streaming sources for logic, and budgeted integration tests on representative hosts. Keep large tests, change the method appropriately.

### Scenario K — 100% Processed Yet Missing a Record

Every worker reports "finished chunk". One worker skipped writing the last element; default-zero output lets the total checksum match by luck. What is missing?

> **Hint:** visitation bitmaps in tests, per-key/per-range reconciliation, counts, and output digests; barriers publish only after all chunks are verified.

### Scenario L — Sparse Benchmark Using Only One Density

A branchless optimization is faster at 50% active yet much slower at 0.1% active. The team plans to announce "faster overall". How should this be reported?

> **Hint:** measure across `N`, `K/N`, patterns (clustered/random), hardware, and import/export costs; distinguish kernel-only from end-to-end and never extrapolate from a single measurement point.

## 31. Checklist for Testing Empty, Singleton, Sparse, and Large Cases

1. **Define `N`, `K`, and presence:** what do slot count, active count, and masks mean?
2. **Document empty results:** sum, min/max, average, filter, prefix, serialization.
3. **Test `N=0` first:** no indexing, no bogus participants/barriers.
4. **Test `N=1`:** active/inactive, 0 values, negatives, boundary policy.
5. **Test `N=2` and word/chunk boundaries:** 31/32/33, `chunkSize±1`.
6. **Distinguish absent/`null`/`undefined`/holes/zero/`NaN`/tombstones.**
7. **Verify all SoA column lengths match.**
8. **Separate ID from offset:** test huge, sparse, duplicate IDs, generations, structural changes.
9. **Test `K=0`, `K=1`, `K=N`:** even when `N` is huge.
10. **Test multiple sparse distributions:** start, end, clusters, alternating, random, all active.
11. **Verify immutable inputs:** outputs never mutate sources or create uncontracted aliases.
12. **Compare against independent oracle:** never use the kernel under test as expected.
13. **Use seeded property-based tests:** save failing cases, shrink when libraries exist.
14. **Use metamorphic properties:** add inactive slots, vary chunks, valid permutations.
15. **Verify stable prefix/compaction:** counts, order, offsets, no gaps/overlaps.
16. **Test partition metadata without huge allocations.**
17. **Check integer and byte offsets:** no 32-bit or safe-integer overflow.
18. **Use virtual sources and streaming:** test large-`N` logic within RAM limits.
19. **Test real I/O/execution within budgets:** peak memory, GC, network/file chunks.
20. **Test fail-fast on bad inputs:** masks, lengths, active `NaN`, duplicate IDs.
21. **Test retries/cancellations:** no double writes or partial outputs.
22. **Synchronize across phases:** barriers, epochs, snapshots, buffer lifetimes.
23. **Protect buffer pools/views:** no use-after-return, no reuse before ACK.
24. **Benchmark across multiple densities:** not just `N` or one "flattering" sample.
25. **Measure end-to-end:** validation, conversion, compaction, allocation, merge, export.
26. **Never trade correctness for speed:** optimized versions uphold the same contract.
27. **Monitor production:** empty counts, densities, p95/p99, retries, OOM, mismatches.
28. **Retain regression fixtures:** turn every real bug into a reproducible test case.

## Conclusion

**Testing empty, singleton, sparse, and large cases** is the most direct way to expose hidden assumptions in data-centric algorithms: assuming elements always exist, confusing `0` with absent, conflating IDs with offsets, reading inactive slots, dropping trailing items, miscomputing prefixes, or allocating past budgets. Each data group needs **its own invariants and test strategies**, none replaceable by a single "big enough" test.

In DOP, write explicit contracts for **presence, mutation, IDs, ordering, numeric domains, and empty results**, using reference implementations and property checks to protect semantics. In DOD, verify **access patterns, SoA/ECS, batching, bitmaps, compaction, lifetimes, and barriers** before measuring locality or SIMD gains. For huge datasets, combine **metadata tests, virtual sources, streaming, and budgeted stress tests** instead of uncontrolled allocations. **A trustworthy optimization is truly good only when it stays right at every published boundary, fails safely on invalid inputs, and proves performance on representative workloads.**
