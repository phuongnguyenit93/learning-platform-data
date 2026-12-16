# Compacting Valid Elements into a Contiguous Result Region

In the **Batch Processing** chapter of **Data-Oriented Programming (DOP)**, a very common operation is: **reading a set of elements, selecting those that satisfy a condition, and placing them side-by-side at the start of a result region**. This technique is known as *stream compaction*, *data compaction*, or *filter-and-pack*.

For instance, a simulation holds one million entities, yet in the current frame only a subset is `active`. A sensor processor receives many samples, some outside the target time window. A query filter picks records with a valid flag before handing them to the next computation step. These tasks do not necessarily want "holes" left behind by dropped elements; they need a **dense** slice of data with an explicit length that can be scanned sequentially.

This technique aligns naturally with DOP because the **selection rule**, **input data**, **buffer state**, and **output** all express cleanly as explicit contracts. In Data-Oriented Design (DOD), it also enables **spatial locality, batch processing, ECS, and certain vectorization/SIMD patterns**. However, compaction carries costs: reading the source, evaluating predicates, moving elements, and potentially allocating or maintaining index mappings.

**Learning objectives:** understand how stream compaction differs from byte compression and sorting; write two-pointer algorithms in-place and out-of-place; preserve order and SoA columns; use masks with prefix sums; manage capacity, aliasing, and lifetimes; apply compaction to ECS, batches, and streams; and verify both correctness and performance.

## 1. From Sparse Data with Holes to a Dense Result Region

Consider a six-element array. Each element has a `keep` flag indicating whether it moves to the next stage:

```text
Source index:    0    1    2    3    4    5
Value:          12    8   20    4   15    9
Keep:            1    0    1    0    1    0

Desired result, stable:
Dest index:      0    1    2
Value:          12   20   15
Valid element count k = 3
```

If we allocate a destination buffer with capacity for six elements, only the **first three slots** hold meaningful output; the remaining slots are spare capacity:

```text
Destination capacity = 6
[12, 20, 15, _, _, _]
 |<-- k=3 -->|

Only read region [0, k); region [k, capacity) does not belong to the result.
```

Distinguish these terms:

- **Filter:** decides which elements to keep based on a predicate or mask.
- **Compaction:** writes kept elements into contiguous slots, leaving no gaps.
- **Stable compaction:** relative order of kept elements matches the source order (`12, 20, 15`).
- **Unstable compaction:** kept elements may change order to minimize data movement; valid only if the contract does not require ordering.
- **Capacity:** total writable slots in the buffer.
- **Count/length:** actual number of elements in the compacted result.

*Compaction* here is **not** ZIP-style byte compression or changing encoding to use fewer bits per value. Keeping `k` out of `n` elements yields its direct benefit by shrinking the element count processed downstream.

## 2. "Valid" Is a Contract, Not a Vague Notion

Before writing a loop, precisely define the **retention condition**. Examples:

| Problem | Retention condition | When should you NOT silently drop? |
|---|---|---|
| ECS system | Entity is `active` and has required components | Corrupted component data or broken ID mapping |
| Sensor processing | `timestamp` inside target window, validated value | Malformed samples belong in a dead-letter queue/audit |
| Inventory query | `stock > 0` and product is publishable | Access permission failures or inconsistent references |
| Graphics | Object lies within the *visible set* | NaN transformation matrices may need error reporting |
| Prediction batch | Record has all features and passed validation | Missing required features should report reasons |

There are **two distinct decisions**:

1. **Is the data contract-valid?** Wrong types, duplicate IDs, disallowed NaNs, or version mismatches generally require failing or quarantining.
2. **Is valid data selected for this task?** Inactive entities, out-of-window samples, or occluded objects may be skipped normally.

Never turn every data defect into "predicate returns false" if doing so silently loses data or skews reports. When needed, split streams into **accepted**, **rejected with reason**, and **invalid** rather than a single output list.

### Formal Contract

Given input `x[0..n)` and predicate `keep(x[i], i)`, stable compaction produces `y[0..k)` such that:

\[
k = \sum_{i=0}^{n-1} \mathbf{1}_{\operatorname{keep}(x_i,i)}
\]

For every `j` from `0` to `k - 1`, `y[j]` is the `j`-th kept element from the source sequence. No unkept element appears in the result slice, and no kept element is skipped or duplicated.

If the predicate has side effects or reads mutable state changing mid-scan, the "kept" condition becomes unstable. Prefer predicates that are **pure, deterministic, and evaluated over an explicit snapshot**.

## 3. The Two-Pointer Algorithm: Read Forward, Pack Tightly

The clearest way to build a dense result uses two indices:

- `read` scans every input element.
- `write` points to the next slot in `output`.
- Only when an element is kept do we write `output[write]` and increment `write`.

```text
read:     0  1  2  3  4  5
source:  12  8 20  4 15  9
keep:     Y  N  Y  N  Y  N

read=0 → output[0]=12, write=1
read=1 → skip,         write=1
read=2 → output[1]=20, write=2
read=3 → skip,         write=2
read=4 → output[2]=15, write=3
read=5 → skip,         write=3

Result: output[0..3) = [12, 20, 15]
```

### 3.1. TypeScript: Filtering Numbers by a Mask

We use `Float64Array` for numeric values and `Uint8Array` for the mask. The contract restricts mask entries to **only 0 or 1**; any other value is a contract error rather than interpreted via "truthiness."

```ts
type PackedNumbers = Readonly<{
  storage: Float64Array;
  count: number;
}>;

function packByMask(
  input: Float64Array,
  mask: Uint8Array
): PackedNumbers {
  if (input.length !== mask.length) {
    throw new Error("Data and mask lengths differ");
  }

  // Validate full mask before constructing the result.
  // For trusted internal sources, validation can live at
  // the batch boundary instead of inside the hot path.
  for (let i = 0; i < mask.length; i++) {
    if (mask[i] !== 0 && mask[i] !== 1) {
      throw new Error("Mask may contain only 0 or 1");
    }
  }

  const storage = new Float64Array(input.length);
  let write = 0;
  for (let read = 0; read < input.length; read++) {
    if (mask[read] === 1) {
      storage[write] = input[read];
      write++;
    }
  }
  return { storage, count: write };
}

const values = Float64Array.from([12, 8, 20, 4, 15, 9]);
const mask = Uint8Array.from([1, 0, 1, 0, 1, 0]);
const packed = packByMask(values, mask);

console.log(packed.count); // 3
console.log(Array.from(packed.storage.subarray(0, packed.count)));
// [12, 20, 15]
```

**Note:** output is `storage` with capacity `input.length`. Only `[0, count)` is valid output. In this freshly allocated `Float64Array`, remaining slots hold 0—**not valid implicitly appended elements**. Respect the capacity boundary and never serialize the full `storage` as an `n`-element list.

### 3.2. Loop Invariant

After processing the first `read` elements:

1. `0 <= write <= read <= n`.
2. `storage[0..write)` holds **exactly the selected elements** from `input[0..read)`.
3. Relative order of kept elements is preserved.
4. No dropped element sits inside `[0, write)`.

At loop end, `read = n`, so `write = k`; slice `[0, k)` is precisely the desired output.

### 3.3. Baseline Cost

Given `n` elements and `k` kept elements:

- Mask evaluation: `O(n)`.
- Output writes: **`k` writes**, not `n`.
- Main scan loop: `O(n)` time.
- Output buffer in the code above: `O(n)` capacity, even though only `k` elements are meaningful.
- Separate mask validation: adds one `O(n)` pass without changing asymptotic complexity.

Actual runtime depends on branch prediction, caching, prefetching, data types, allocations, and kept-element density.

## 4. Stable In-Place Compaction: Using One Array

When mutating the input buffer itself is allowed, no second buffer is needed. **Stable in-place compaction** still uses two pointers, both indexing the same array:

```ts
function compactInPlace<T>(
  items: T[],
  keep: (item: T, index: number) => boolean
): number {
  let write = 0;
  for (let read = 0; read < items.length; read++) {
    const item = items[read];
    if (keep(item, read)) {
      items[write] = item;
      write++;
    }
  }
  items.length = write; // Only plain Arrays shrink like this.
  return write;
}

const samples = [12, 8, 20, 4, 15, 9];
const kept = compactInPlace(samples, (x) => x >= 12);
console.log(kept);    // 3
console.log(samples); // [12, 20, 15]
```

**Why is overwriting safe?** At all times `write <= read`. When reading a source element at `read`, its output slot lies at `read` or earlier. Writing therefore never clobbers elements **not yet read**.

However, this assumes the predicate depends only on **the current element and its index**, never silently reading earlier neighbors that may already have been overwritten. For instance, "keep elements larger than the previous element in the original array" cannot directly read `items[index - 1]` after compaction begins; capture a snapshot or track the prior source value explicitly.

### When NOT to Compact In-Place

- Multiple consumers still need the **intact source data**.
- Data is an immutable snapshot or part of an uncommitted transaction.
- Another worker may be reading/writing the array concurrently.
- Original element positions are referenced externally by index.
- Elements are objects and the predicate triggers shared side effects.
- Full distinction or ordering of removed items must be preserved (e.g., for auditing).

**TypeScript `ReadonlyArray<T>` only prevents writes at the type level; it does not copy or freeze memory at runtime.** In-place functions should accept explicit mutable ownership, never casting away immutability on a promised snapshot.

## 5. Stable vs. Unstable: Trading Order for Fewer Moves?

Sometimes output order **has no business meaning**. For example, active entities may run in any order as long as each selected entity appears once. In that case, **swap-with-last** works:

```ts
function compactUnstableInPlace<T>(
  items: T[],
  keep: (item: T) => boolean
): number {
  let read = 0;
  let end = items.length;

  while (read < end) {
    if (keep(items[read])) {
      read++;
    } else {
      end--;
      items[read] = items[end];
      // Do not increment read: the element swapped from the end
      // into the current slot still needs checking.
    }
  }
  items.length = end;
  return end;
}

const unordered = [12, 8, 20, 4, 15, 9];
compactUnstableInPlace(unordered, (x) => x >= 12);
console.log(unordered); // May be [12, 15, 20], unstable order.
```

**Characteristics:**

- Each iteration either increments `read` or decrements `end`, giving at most `n` predicate checks.
- Does not preserve ordering of kept elements.
- Suitable for internal active lists if moved elements **have no external index-based references**.
- The element moved from the tail might fail the predicate; re-check it before advancing `read`.

In ECS, swap-and-remove normally requires updating `entityId → offset` for the moved entity. If a system retains a stale index after compaction, it reads the wrong entity. This is an **identity consistency issue**, not just filter correctness.

**Order stability is part of the contract:** transaction logs, chronological events, or data aligned to source indices generally cannot switch to unstable compaction casually.

## 6. Capacity, Count, Slices, and Buffer Lifetimes

A dense output has two common memory-management options:

| Strategy | Visible output | Advantages | Trade-offs |
|---|---|---|---|
| **Capacity-n buffer + count k** | `storage.subarray(0, k)` or `{storage, count}` | Single write pass; buffer reusable | Retains full n capacity even when k is tiny |
| **Exact k-element array** | `new Float64Array(k)` or `slice(0, k)` copy | No long-term slack capacity | Requires pre-counting or an extra copy |
| **Plain Array + push** | Array of length k | Easy to write, works with objects | Allocation and layout depend on runtime |
| **Reused chunk buffers** | Multiple `[0, count)` segments | Bounded memory, streaming-friendly | Must manage backpressure and chunk lifetimes |

### 6.1. `subarray` Does Not Copy Data

```ts
const buffer = Float64Array.from([4, 8, 12, 16, 20]);
const view = buffer.subarray(0, 3);
console.log(Array.from(view)); // [4, 8, 12]
buffer[0] = 99;
console.log(view[0]);          // 99: both views share memory.
```

`subarray` creates a **view** over the same backing memory. It works well when the consumer finishes immediately before the producer reuses the buffer. If the producer overwrites `buffer` in the next batch, a consumer still holding `view` sees mutated data. Even a small view keeps the **entire underlying `ArrayBuffer`** alive in memory.

### 6.2. `slice` Creates an Owned Copy of Exact Length

```ts
const buffer2 = Float64Array.from([4, 8, 12, 16, 20]);
const ownedCopy = buffer2.slice(0, 3);
buffer2[0] = 99;
console.log(ownedCopy[0]); // 4: independent of buffer2.
```

To turn `packByMask`'s output into an independent exact-`k` snapshot:

```ts
const exact = packed.storage.slice(0, packed.count);
console.log(exact.length); // 3
```

The price is one extra allocation and copying `k` elements. For huge datasets or low keep ratios, instead of allocating `n` and slicing, use **two passes: count first, allocate exact `k`, then write**. Section 10 on prefix sums expands on this approach.

### 6.3. Typed Arrays Do Not Shrink Automatically

You cannot set `values.length = k` to truncate a fixed `Float64Array` like a plain Array. When returning typed arrays, communicate **`count`** explicitly or return an appropriate view/copy. Never serialize unused trailing capacity over APIs when only `k` elements are valid.

## 7. Compacting Multiple SoA Columns: Keeping Logical Rows Aligned

In **Structure of Arrays (SoA)**, an entity may span columns `id`, `x`, `y`, and `active`. Compacting `x` while forgetting `y` and `id` **breaks row alignment**: `x[i]` and `y[i]` no longer belong to the same entity.

Therefore, apply the **same keep/drop decision** to **every column of the same record**.

```text
Source:
index    ids       x       y     active
  0      "A"      10     100       1
  1      "B"      20     200       0
  2      "C"      30     300       1
  3      "D"      40     400       0

Output:
index    ids       x       y
  0      "A"      10     100
  1      "C"      30     300

sourceIndex: [0, 2]
oldToNew:    [0, -1, 1, -1]
```

`sourceIndex[newIndex]` tells which source row produced each destination row. `oldToNew[oldIndex]` tells where each kept source row landed in the output; `-1` means dropped.

### 7.1. An Implementation with Contract Checks and Exact Output

The snippet below records selection choices in a mask, then allocates exact-sized output buffers. For **active** entities, non-finite coordinates are treated as **data errors**, not silently dropped.

```ts
type PositionColumns = Readonly<{
  ids: ReadonlyArray<string>;
  x: Float64Array;
  y: Float64Array;
  active: Uint8Array;
}>;

type PackedPositions = Readonly<{
  ids: ReadonlyArray<string>;
  x: Float64Array;
  y: Float64Array;
  sourceIndex: Uint32Array;
  oldToNew: Int32Array;
}>;

function packActivePositions(
  source: PositionColumns
): PackedPositions {
  const n = source.ids.length;
  if (source.x.length !== n ||
      source.y.length !== n ||
      source.active.length !== n) {
    throw new Error("SoA columns have mismatched row counts");
  }
  // oldToNew uses Int32 and sourceIndex uses Uint32.
  // Cap n so every index and sentinel -1 are representable.
  if (n > 0x7fff_ffff) {
    throw new Error("Row count exceeds example index limit");
  }

  const selection = new Uint8Array(n);
  let count = 0;
  for (let i = 0; i < n; i++) {
    const active = source.active[i];
    if (active !== 0 && active !== 1) {
      throw new Error("active column may contain only 0 or 1");
    }
    if (active === 1) {
      if (!Number.isFinite(source.x[i]) ||
          !Number.isFinite(source.y[i])) {
        throw new Error("Invalid coordinates on active entity");
      }
      selection[i] = 1;
      count++;
    }
  }

  const ids = new Array<string>(count);
  const x = new Float64Array(count);
  const y = new Float64Array(count);
  const sourceIndex = new Uint32Array(count);
  const oldToNew = new Int32Array(n);
  oldToNew.fill(-1);

  let write = 0;
  for (let read = 0; read < n; read++) {
    if (selection[read] === 0) continue;

    ids[write] = source.ids[read];
    x[write] = source.x[read];
    y[write] = source.y[read];
    sourceIndex[write] = read;
    oldToNew[read] = write;
    write++;
  }
  if (write !== count) {
    throw new Error("Selection changed during packing");
  }
  return { ids, x, y, sourceIndex, oldToNew };
}
```

### 7.2. Test Example

```ts
const positions: PositionColumns = {
  ids: ["A", "B", "C", "D"],
  x: Float64Array.from([10, 20, 30, 40]),
  y: Float64Array.from([100, 200, 300, 400]),
  active: Uint8Array.from([1, 0, 1, 0]),
};

const activePositions = packActivePositions(positions);
console.log(activePositions.ids); // ["A", "C"]
console.log(Array.from(activePositions.x)); // [10, 30]
console.log(Array.from(activePositions.y)); // [100, 300]
console.log(Array.from(activePositions.sourceIndex)); // [0, 2]
console.log(Array.from(activePositions.oldToNew)); // [0, -1, 1, -1]
```

**Correctness:** every kept record appears once, all columns stay aligned, and relative ordering is preserved. Returning both index maps is optional; if consumers never map back to source rows, **do not allocate them** on the hot path.

**Limitations:** the code assumes source data stays immutable across both scans. If `active` or coordinate columns change concurrently, `selection` may diverge from copied values. Snapshots, locks, versioning, or clear ownership are required. Additionally, `ids` is not checked for duplicates here; enforce uniqueness at ingestion boundaries when required.

## 8. Dropped Elements and Identity: Be Careful with Indices

In many problems, buffer position is merely a **physical index**, not long-lived identity:

```text
Before compaction:
  entity C → index 2

After stable compaction:
  entity C → index 1

If an older task still holds index 2,
it may read another entity or out-of-bounds memory.
```

Safeguards:

1. **Never expose raw offsets as public IDs.** APIs and queues should use domain IDs or generational entity handles.
2. **Update secondary indices** if lookup by ID is needed: `entityId → newIndex`.
3. **Keep `sourceIndex` or `oldToNew`** when writing results back to source or emitting in original order.
4. **Version snapshots:** an offset is valid only within the buffer generation that produced it.
5. **Prevent systems from holding long-lived views** if buffers can compact, swap, or be freed.

In ECS, an entity handle can remain valid after moving physical locations while its component offset changes. **Compaction does not increment an entity's generation while the entity remains alive**; instead, component mappings update. When an entity is destroyed, the entity manager updates lifecycle/generation per its contract.

## 9. One Pass, Two Passes, and Allocation Trade-offs

There are two common ways to size output:

### One Pass with Capacity-n Output

```text
allocate n slots
read input once
write selected items into [0, k)
return count k
```

Pros: **single select/write scan**, buffer-reusable. Cons: buffer scales to **n**, not k; if k is 1% of n, most capacity sits idle.

### Two Passes for Exact-k Output

```text
pass 1: evaluate keep and count k
allocate k slots
pass 2: copy selected items into exact k slots
```

Pros: minimizes long-lived output memory without a trailing `slice` copy. Cons: evaluates/reads decisions twice; may require storing a mask so **expensive or effectful predicates are not re-evaluated**.

In `packActivePositions`, `selection` retains decisions from pass 1 so pass 2 copies selected rows without re-evaluating active status. Still, `x/y` must come from a **stable snapshot**; saving a mask does not by itself wrap the source in a transaction.

| Usage pattern | Strategy worth trying |
|---|---|
| Small datasets, simplicity first | One pass + Array push or generously sized buffer |
| Large batch n, tiny k, long-lived output | Pre-count and allocate exact k |
| Many batches sharing max size | Reuse scratch buffer + count |
| Very expensive predicate | Store mask / predicate result once |
| Consumer processes chunk-by-chunk immediately | Compact into chunk buffer and emit by count |
| Compacting solely to compute a sum/reduction | Skip compaction entirely; fuse into a direct reduction |

**Do not compact just because you can.** If the consumer only needs the sum of valid values, filtering and summing in one loop eliminates **all output allocations**. Compaction pays off when downstream truly requires dense data or reuses it multiple times.

## 10. Masks and Prefix Sums: Computing Each Kept Element's Write Address

The two-pointer algorithm relies on a single incrementing `write` variable. That is trivial on one CPU thread, yet hard to split across workers without coordination: if workers A and B share `write`, they must synchronize writes.

A general parallel-friendly alternative uses an **exclusive prefix sum** (*scan*) over the mask:

```text
index:           0  1  2  3  4  5
mask:            1  0  1  0  1  0
exclusivePrefix: 0  1  1  2  2  3

Element at index i is kept if mask[i] = 1.
Its destination address = exclusivePrefix[i].
Total kept count = 3.

index 0 → output[0]
index 2 → output[1]
index 4 → output[2]
```

Definition:

\[
p_i = \sum_{j=0}^{i-1} m_j, \qquad
k = \sum_{j=0}^{n-1} m_j
\]

With `m_i` in `{0, 1}`, whenever `m_i = 1`, write `output[p_i] = input[i]`. Because each kept element counts how many kept elements **preceded it**, destination indices strictly increase and **never collide**.

### 10.1. TypeScript: Prefix + Scatter

```ts
function compactByPrefix(
  input: Float64Array,
  mask: Uint8Array
): Float64Array {
  const n = input.length;
  if (mask.length !== n) {
    throw new Error("Mask and input lengths differ");
  }
  // Uint32Array holds offsets; if n exceeds limit,
  // implementation must use a wider index type.
  if (n > 0xffff_ffff) {
    throw new Error("Input too large for Uint32 offsets");
  }

  const offset = new Uint32Array(n);
  let count = 0;
  for (let i = 0; i < n; i++) {
    const bit = mask[i];
    if (bit !== 0 && bit !== 1) {
      throw new Error("Invalid mask");
    }
    offset[i] = count; // Exclusive prefix.
    count += bit;
  }

  const output = new Float64Array(count);
  for (let i = 0; i < n; i++) {
    if (mask[i] === 1) {
      output[offset[i]] = input[i];
    }
  }
  return output;
}

const result = compactByPrefix(
  Float64Array.from([12, 8, 20, 4, 15, 9]),
  Uint8Array.from([1, 0, 1, 0, 1, 0])
);
console.log(Array.from(result)); // [12, 20, 15]
```

On a **single thread**, this spends extra memory for `offset` and an extra read/write pass compared to two pointers. Its value lies in **explicit per-element output addresses**, forming the basis for parallel scans, GPU compaction, and certain SIMD variants where supported.

### 10.2. Why Prefix Sums Preserve Order Stability

If `i < j` and both are kept, then `p_j >= p_i + 1`. Earlier source elements always receive strictly smaller destination addresses than later ones. No post-sort is required.

In parallel implementations, workers must observe a **consistent mask**, complete counting/prefix phases before scattering, and write into disjoint output slices. Mutating the mask mid-way causes miswrites or lost elements.

## 11. Parallel Chunked Compaction and Prefix Sums

Instead of computing a per-element prefix on one thread, divide the input into **chunks**:

```text
Source of 8 elements, split into 2 chunks:

Chunk 0: index 0..3, mask [1,0,1,1] → count 3
Chunk 1: index 4..7, mask [0,1,0,1] → count 2

Per-chunk counts: [3, 2]
Exclusive prefix of chunk counts: [0, 3]

Chunk 0 writes into output[0..3)
Chunk 1 writes into output[3..5)

Total output length = 5.
```

General workflow:

1. Each worker validates or reads a verified mask and **counts kept elements in its chunk**.
2. Compute the exclusive prefix sum of `chunkCounts` to assign each chunk's **starting offset**.
3. Allocate output of size equal to the total count.
4. Each worker scans its chunk sequentially and packs starting from its assigned offset.
5. Publish output only after all workers finish and checks pass.

```mermaid
flowchart TD
    I["Input + stable mask"] --> C["Split into chunks"]
    C --> N["Count valid items per chunk"]
    N --> P["Exclusive prefix of chunk counts"]
    P --> A["Allocate output for total count"]
    A --> S["Workers scatter into disjoint ranges"]
    S --> V["Finish, verify, and publish result"]
```

### What Guarantees Zero Write Collisions?

Chunk `c` owns output slice `[base_c, base_c + count_c)`. By prefix-sum construction, slices are **contiguous and non-overlapping**. Workers write into private slices without per-element atomic counters, provided:

- Input is partitioned into disjoint chunks.
- `count_c` matches the exact kept count during scatter.
- Output has full capacity and is not reused by other workers.
- A synchronization barrier completes before consumers read output.

A simpler alternative lets each worker fill a private buffer and concatenates buffers in chunk order. That avoids contention at the cost of extra copies and temp buffers. For small batches, multi-worker coordination overhead usually exceeds parallel gains.

**Parallel compaction is not automatically faster.** Work splitting, scans, allocations, synchronization, and RAM bandwidth can dominate. Benchmark on target data and hardware.

## 12. Streaming Batches: Flush When Full Without Retaining Everything

When input is a huge or unbounded stream, you cannot pre-allocate output of size `n`. One option uses a **small fixed-capacity buffer**, accumulating valid items and emitting batches:

```text
Input stream → filter
                  |
                  v
            [packed buffer]
                  |
            count == capacity?
                /       \
              Yes        No
              |           |
        flush batch    keep reading
              |
       prepare buffer
        for next batch
```

Define **end-of-stream behavior**: if `count > 0` remains in the buffer when input ends, flush that tail batch or data will be lost.

### 12.1. Chunked Generator Example Without Holding All Results

```ts
function* compactChunks(
  source: Iterable<number>,
  keep: (value: number) => boolean,
  capacity: number
): IterableIterator<Float64Array> {
  if (!Number.isSafeInteger(capacity) || capacity <= 0) {
    throw new Error("Capacity must be a positive integer");
  }
  let buffer = new Float64Array(capacity);
  let count = 0;

  for (const value of source) {
    if (!keep(value)) continue;
    if (!Number.isFinite(value)) {
      throw new Error("Kept value must be finite");
    }
    buffer[count] = value;
    count++;

    if (count === capacity) {
      // Slice so the consumer receives an independent snapshot.
      yield buffer.slice(0, count);
      count = 0;
    }
  }
  if (count > 0) {
    yield buffer.slice(0, count);
  }
}

const chunks = [...compactChunks(
  [1, -1, 2, 3, -2, 4, 5],
  (x) => x >= 0,
  2
)];
console.log(chunks.map((chunk) => Array.from(chunk)));
// [[1, 2], [3, 4], [5]]
```

The code calls `slice` so emitted batches **do not share backing memory with the buffer overwritten next**. That adds one copy per chunk—a deliberate trade-off for clean ownership. If pooling buffers to eliminate copies, enforce a protocol ensuring consumers return buffers and never read views after producer reuse.

**Note:** this example runs **synchronously** on `Iterable`. For networks, database cursors, or async streams, use an async API with **backpressure**: producers must not allocate and push unboundedly when consumers lag. Synchronous generators do not handle I/O or cancellation by themselves.

## 13. ECS: From an Active Mask to a Packed Processing List

ECS often processes only entities matching a component set and state. A simulation might look like:

```text
Position / Velocity columns:
  entity 101   entity 102   entity 103   entity 104
     |            |            |            |
   active        inactive      active       active

Compaction:
  [101, 103, 104] + matching Position/Velocity columns

MovementSystem scans only the packed list.
```

Potential benefits:

- Kernels skip per-element `active` checks on **all subsequent passes**.
- Co-accessed components sit contiguously, improving locality.
- The active set can be reused across many steps while state stays unchanged.
- Dense slices split easily across workers given clear schedules and write ownership.

However, **building the active list costs time and memory**. For a single pass where most entities are active, a straight scan with a branch can beat allocating packed buffers. If the active set is reused hundreds of times with rare changes, compaction cost amortizes.

### Do Not Confuse View Compaction with Entity Destruction

When building a temporary `active` list, unselected entities **are not destroyed from ECS**. They are simply absent from the **task's view**. Their entity handles, generations, and underlying components remain intact.

If compaction alters the **primary ECS storage**, you must maintain sparse indices, `slot → dense index` maps, archetypes/chunks, and read/write permissions. Building a separate output buffer avoids touching primary mappings, though consumers must not mistake the filtered buffer for the whole ECS world.

### Structural Changes May Need Deferral to Phase End

If one system iterates over a compacted buffer while another deletes or moves components in the same phase, offsets become invalid. A common strategy is **deferring structural changes** to a sync point, applying them in batch, and rebuilding views as needed—respecting frame ordering and consistency rules.

## 14. SIMD, Branch Prediction, and Kept-Element Density

Two key factors are the **keep/drop bit pattern** and **copy cost**:

- If nearly all elements are kept, the `if (keep)` branch predicts easily; compaction approaches a sequential copy.
- If nearly all elements are dropped, few writes occur, yet all `n` elements are still read and checked.
- If keep/drop alternates unpredictably, branch prediction may degrade; treat this as a hypothesis to measure.
- On some architectures, vector instructions compare multiple lanes, build bitmasks, and execute **compress-store** or scan/gather/scatter. Not every runtime emits these from TypeScript.
- With large elements or many columns, buffer read/write traffic and memory bandwidth can outweigh predicate cost.

**Distinguish two optimizations:**

1. **Vectorizing the predicate:** evaluating the condition across multiple lanes via vector ops.
2. **Vectorizing compaction:** packing kept lanes contiguously, which is harder than independent maps because output count varies dynamically.

Not every masked algorithm translates naturally into SIMD. A GPU might use parallel prefix sums; a CPU kernel might use a scalar write pointer; an optimized library might dispatch variants by size, density, and ISA. **Measure** instead of asserting one winner everywhere.

## 15. Compaction vs. Fusion: Is an Intermediate Output Needed?

Suppose the next step sums valid elements. There are two designs:

**A. Compact then compute:**

```text
input → compact → packed output → sum
```

**B. Fuse filtering with computation:**

```text
input → if kept then accumulate sum
```

If only one sum is needed and the packed list is never reused, approach B eliminates the intermediate buffer:

```ts
function sumMasked(
  input: Float64Array,
  mask: Uint8Array
): number {
  if (input.length !== mask.length) {
    throw new Error("Data and mask lengths differ");
  }
  let total = 0;
  for (let i = 0; i < input.length; i++) {
    if (mask[i] !== 0 && mask[i] !== 1) {
      throw new Error("Invalid mask");
    }
    if (mask[i] === 1) {
      total += input[i];
    }
  }
  return total;
}
```

For floating-point sums, parallelizing reductions alters addition order and may shift low bits; specify arithmetic criteria clearly. If inputs may contain `NaN`/`Infinity`, enforce appropriate validation rules.

**When is packed output still worth it?** When multiple downstream steps reuse the filtered set; when exporting a list; when downstream kernels require contiguous inputs; or when kept count is small compared to `n`, shrinking subsequent passes.

Rule of thumb: **never compact just to immediately scan once and throw away** if fusing filter and compute preserves the contract.

## 16. Cost Model and Deciding Whether to Compact

Let:

- `n`: source element count;
- `k`: kept element count;
- `T_select(n)`: cost to evaluate the predicate and build packed output;
- `T_full(n)`: time of one downstream pass scanning all `n` elements;
- `T_packed(k)`: time of one downstream pass scanning `k` packed elements;
- `R`: number of downstream passes reusing the selected set.

General comparison model:

\[
T_{\mathrm{without}} \approx R \cdot T_{\mathrm{full}}(n)
\]

\[
T_{\mathrm{with}} \approx T_{\mathrm{select}}(n)
  + R \cdot T_{\mathrm{packed}}(k)
  + T_{\mathrm{sync}}
\]

`T_sync` covers synchronization, index mapping, copying, or view refreshes when source data changes. The model is meaningful only when **both paths perform equivalent work and yield equivalent outputs**. One scans `n` skipping inactives while the other scans `k` packed items; include active-check cost in the first and buffer-creation cost in the second.

### Numerical Example to Visualize the Break-Even Point

Suppose a workload has **hypothetical** measurements:

| Operation | Hypothetical cost |
|---|---:|
| Filter and compact n elements | 4 ms |
| One pass over all n elements | 2 ms |
| One pass over k packed elements | 0.4 ms |
| Sync/transfer results | 0.5 ms per view build |

For one pass, compaction costs `4 + 0.4 + 0.5 = 4.9 ms`, whereas direct scanning takes `2 ms`. For ten passes reusing **the same stable view**, compaction costs `4 + 10 × 0.4 + 0.5 = 8.5 ms`, whereas direct scanning takes `20 ms`.

These figures **solely illustrate the reasoning**, not real benchmarks. If the active set changes every pass, views must rebuild and math shifts. When `n` is small or `k` approaches `n`, compaction rarely pays off. **The faster data mutates, the harder view reuse is to amortize.**

### Count Bytes Before Optimizing

Suppose `n = 1,000,000`, `x` and `y` are `Float64Array`, and `active` is `Uint8Array`:

- Source `x/y` columns: `2 × 8 × n = 16,000,000 bytes` (~15.26 MiB).
- Source `active`/mask: `1 × n = 1,000,000 bytes` (~0.95 MiB).
- Keeping `k = 250,000`, output `x/y` takes `4,000,000 bytes` (~3.81 MiB).
- `sourceIndex` (`Uint32Array` for k elements): `1,000,000 bytes`.
- `oldToNew` (`Int32Array` for n elements): `4,000,000 bytes`.
- Separate selection mask for n elements: `1,000,000 bytes` if retained.

These are **raw numeric byte sizes**, excluding IDs, metadata, alignment, GC, auxiliary buffers, and serialization copies. If downstream never needs index mappings, dropping `sourceIndex` and `oldToNew` saves substantial memory.

## 17. Proper Benchmarking: Density, Distribution, and Full Lifecycle

Measuring `packByMask` on a few hundred elements misses behavior at one million elements. Axes to test:

| Axis | Cases | Significance |
|---|---|---|
| **Keep density** | 1%, 10%, 50%, 90%, 100% | Write counts and output size |
| **Distribution pattern** | Contiguous runs, alternating, pseudo-random | Branch prediction and cache/prefetch behavior |
| **Size n** | Small, medium, larger than cache | Allocation overhead vs. memory bandwidth |
| **Reuse count R** | 1, 10, 100 | Does compaction amortize? |
| **Representation** | Array, TypedArray, AoS, SoA/chunk | Separates layout effects from algorithm |
| **Allocation** | Fresh alloc, reuse, 1-pass + slice, 2-pass exact | Peak RAM, allocations, GC |
| **Stability** | Stable/unstable | Compare only when business rules allow |
| **Timing** | p50, p95/p99, throughput | Tail latency can dominate |
| **End-to-end** | Select + downstream kernel + export | Real product benefit |

### 17.1. Illustrative TypeScript Benchmark Harness

The code below compares the functions from Sections 3 and 10. Both implementations must yield **identical outputs** per run. Results are neither measured nor pre-claimed in this text.

```ts
import { performance } from "node:perf_hooks";

function makeMask(n: number, keepRate: number): Uint8Array {
  if (!Number.isSafeInteger(n) || n < 0 ||
      keepRate < 0 || keepRate > 1 ||
      !Number.isFinite(keepRate)) {
    throw new Error("Invalid benchmark parameters");
  }
  const mask = new Uint8Array(n);
  // Fixed-seed xorshift32 PRNG for reproducible distribution.
  // Do not use for security.
  let seed = 0x12345678;
  for (let i = 0; i < n; i++) {
    seed ^= seed << 13;
    seed ^= seed >>> 17;
    seed ^= seed << 5;
    const sample = (seed >>> 0) / 0x1_0000_0000;
    mask[i] = sample < keepRate ? 1 : 0;
  }
  return mask;
}

function median(values: ReadonlyArray<number>): number {
  if (values.length === 0) throw new Error("No measurements");
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1
    ? sorted[mid]
    : (sorted[mid - 1] + sorted[mid]) / 2;
}

function benchmarkCompaction(n: number, rate: number) {
  const input = new Float64Array(n);
  for (let i = 0; i < n; i++) input[i] = i % 1_003;
  const mask = makeMask(n, rate);

  const methodA = () => {
    const result = packByMask(input, mask);
    return result.storage.slice(0, result.count);
  };
  const methodB = () => compactByPrefix(input, mask);

  const baseline = methodA();
  const alternative = methodB();
  if (baseline.length !== alternative.length) {
    throw new Error("Kept counts differ");
  }
  for (let i = 0; i < baseline.length; i++) {
    if (!Object.is(baseline[i], alternative[i])) {
      throw new Error("Outputs are not equivalent");
    }
  }

  let checksum = 0;
  function measure(operation: () => Float64Array): number {
    const start = performance.now();
    const result = operation();
    checksum += result.length;
    if (result.length > 0) checksum += result[result.length - 1];
    return performance.now() - start;
  }

  for (let i = 0; i < 10; i++) {
    measure(methodA);
    measure(methodB);
  }

  const timesA: number[] = [];
  const timesB: number[] = [];
  for (let i = 0; i < 24; i++) {
    if (i % 2 === 0) {
      timesA.push(measure(methodA));
      timesB.push(measure(methodB));
    } else {
      timesB.push(measure(methodB));
      timesA.push(measure(methodA));
    }
  }
  return {
    n,
    rate,
    kept: baseline.length,
    onePassThenCopyMs: median(timesA),
    prefixThenScatterMs: median(timesB),
    checksum,
  };
}

console.log(benchmarkCompaction(100_000, 0.1));
console.log(benchmarkCompaction(100_000, 0.5));
console.log(benchmarkCompaction(100_000, 0.9));
```

**Scope note:** `methodA` allocates an `n`-sized buffer then copies `k` via `slice` so both methods return exact-length outputs; `methodB` allocates exact `k` output while adding an `offset` array and two passes. This benchmark captures **those allocation/pass costs too**. It does **not** isolate "is write-pointer faster than pure prefix-sum"; to isolate algorithms, measure them under identical memory models and output contracts.

Sound conclusions require multiple independent runs, runtime warmup, variance inspection, GC/peak memory checks, and end-to-end comparisons. In Node.js, JIT tiering alters code paths; `performance.now()` over one short loop is insufficient for firm conclusions.

### 17.2. Three Common Measurement Errors

1. **Comparing unequal tasks:** one preserves order while the other reorders; one emits IDs while the other emits numbers only.
2. **Omitting view-build cost:** measuring downstream scans over `k` items while excluding compaction over `n` items when views rebuild every step.
3. **Ignoring lifetime:** reusing a `subarray` backing buffer prematurely, yielding corrupt data alongside misleadingly fast timings.

Performance only counts when outputs are accurate and data ownership is preserved.

## 18. Invariant Testing for Stream Compaction

Test cases should include:

| Category | Test data | What to verify |
|---|---|---|
| Empty | `n = 0` | Output count 0, no out-of-bounds access |
| Keep all | All mask entries 1 | `k = n`, exact order and values |
| Drop all | All mask entries 0 | `k = 0`, no phantom elements |
| Single element | Mask 0 and mask 1 | No off-by-one errors |
| Alternating | `1,0,1,0...` | Kept items contiguous and stable |
| Long runs | `0,0,0,1,1...` | Accurate counts and writes |
| Invalid mask | Values 2, 255, mismatched length | Rejected at boundary |
| Multi-column | SoA x/y/ID | Rows remain aligned |
| Immutable input | Source typed array | Unmodified by out-of-place compaction |
| In-place | Preserve source order | Array shrinks cleanly, no dropped items |
| Unstable | Order not required | Exact multiset and count |
| Offsets | `sourceIndex`, `oldToNew` | Both mappings consistent |
| Streaming | Full chunks and partial tail chunk | No lost or duplicated elements |
| Multi-threaded | Chunk counts/prefix | Disjoint write ranges, proper barrier |

### 18.1. Simple Property Test

For any numeric array and 0/1 mask, results must match a reference `filter`:

```ts
function assertSameValues(
  actual: ArrayLike<number>,
  expected: ReadonlyArray<number>
): void {
  if (actual.length !== expected.length) {
    throw new Error("Length mismatch");
  }
  for (let i = 0; i < expected.length; i++) {
    if (!Object.is(actual[i], expected[i])) {
      throw new Error("Value or order mismatch");
    }
  }
}

for (let n = 0; n < 200; n++) {
  const input = new Float64Array(n);
  const mask = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    input[i] = (i * 37) % 109;
    mask[i] = (i * 19 + n) % 3 === 0 ? 1 : 0;
  }
  const reference = Array.from(input)
    .filter((_, i) => mask[i] === 1);

  const onePass = packByMask(input, mask);
  assertSameValues(
    onePass.storage.subarray(0, onePass.count),
    reference
  );

  assertSameValues(compactByPrefix(input, mask), reference);

  const inPlace = Array.from(input);
  compactInPlace(inPlace, (_, i) => mask[i] === 1);
  assertSameValues(inPlace, reference);
}
```

This loop covers empty arrays and varying sizes, yet tests only one mask pattern. For real property-based testing, generate diverse seeds, densities, distributions, and boundary inputs, logging failing seeds for reproducibility. Unit tests do not replace integration benchmarks or concurrency testing.

## 19. Common Misconceptions

**"Compaction guarantees lower RAM usage."** No. Returning a `subarray` on a capacity-`n` buffer can retain the full `n`-element allocation; creating masks, offsets, and index maps can temporarily raise total memory.

**"Compaction is just calling `filter`."** `filter` satisfies functional filtering, not the typed-array/SoA layout, ownership, and buffer control kernels require.

**"In-place compaction is risk-free."** No. Mutations can corrupt snapshots read by other consumers, or predicates may inspect earlier slots already overwritten.

**"Reordering kept elements doesn't matter."** False whenever data depends on chronological order, IDs, source positions, or cross-column alignment.

**"Compacting one SoA column is enough."** False if other columns share the same logical rows. Apply identical selection and update mappings together.

**"Having `count` still lets you read full capacity."** No. Only `[0, count)` is output; the remainder is slack or stale garbage.

**"`subarray` lets consumers hold data indefinitely."** Not if the producer reuses the backing buffer. Clone, transfer ownership, or enforce a lifetime protocol.

**"Prefix sums always beat write pointers."** No. Prefix sums add memory and work on a single thread; benefits arise under parallelism, GPUs, and specific workloads.

**"SIMD compacts every mask automatically."** No. Compaction packs selected lanes contiguously; compiler/runtime/ISA support dictates actual vectorization.

**"An entity missing from an active view was deleted."** No. It may simply be excluded from a temporary ECS projection.

**"Benchmarks only need kernel time after compaction."** No. Include view construction, data movement, ID mapping, allocations, and synchronization when part of the real path.

**"Dropping contract-invalid records is the safe default."** No. Specify error reporting, quarantine, or auditing to avoid silent data loss.

## 20. Practice Scenarios and Exercises

### Scenario A — Filtering Sensors While Preserving Order

A batch contains samples in chronological order. The system retains only samples with `quality = "good"` for reporting, and downstream relies on timestamp ordering. Choose stable or unstable?

> **Hint:** Stable compaction. If malformed samples must be excluded, route them to an explicit rejected stream; never conflate quality filtering with silently dropping bad data.

### Scenario B — Allocating n When k Is Only 1% of n

A batch holds one million items, keeping 10,000 on average. `packByMask` allocates a one-million-element buffer, and consumers hold the 10,000-item view for minutes. What should change?

> **Hint:** `subarray` retains the huge underlying buffer. Consider counting first and allocating exact `k`, or taking a `slice(0, k)` copy and releasing the `n`-sized buffer. Measure extra pass/copy cost and peak memory.

### Scenario C — Processing Position and Velocity in ECS

An ECS stores `x/y/vx/vy/active` in columns. The author compacts only `x` and `y`, while the motion kernel still indexes `vx/vy` with old indices.

> **Hint:** Columns lost row alignment. Apply the same mask to all columns the kernel needs, or index velocities via `sourceIndex`. Verify IDs and mappings after any structural change.

### Scenario D — Parallel Filtering with Many Workers

One million elements split into parallel chunks. If every worker uses a single shared atomic counter for output slots, what happens and how do prefix sums help?

> **Hint:** An atomic counter causes contention and makes output order schedule-dependent. Count per chunk and run an exclusive prefix sum to assign disjoint output slices; preserve in-chunk and chunk ordering if stability is required.

### Scenario E — Predicate Depending on the Prior Row

We want to keep `values[i]` if it exceeds `values[i-1]` in the **original source array**. Can we call `compactInPlace(values, (x, i) => x > values[i-1])`?

> **Hint:** Unsafe because `values[i-1]` may already be overwritten during compaction. Read from a source snapshot, track the original previous value, or precompute a mask before writing.

### Scenario F — Multiple Passes Over the Same Active Set

A simulation runs 200 kernels over a stable active set where only 15% of entities are active. Should it build a packed active buffer once and reuse it?

> **Hint:** Strong candidate. Compare compaction cost + 200 scans over `k` elements against 200 scans over `n` elements, accounting for view rebuilds on active-set changes, memory, and mappings.

### Scenario G — Input Stream with a Slow Consumer

A producer reads events fast and emits compacted chunks continuously, while the downstream consumer lags. RAM grows unboundedly.

> **Hint:** Introduce a bounded queue and backpressure/cancellation instead of piling up pending batches. Clarify whether the producer reuses buffers; if so, enforce an ownership return protocol.

### Scenario H — Compacting Just to Count

A dashboard only needs the count of in-stock products. The code builds an array of valid products and reads `.length`.

> **Hint:** If no consumer uses the packed list, count in a single pass without allocating or copying. Maintain identical filter conditions and authorization rules as the original query.

## 21. Safe Stream Compaction Implementation Checklist

1. **Clarify the goal:** does downstream need a packed list or just a sum/count?
2. **Write the predicate/contract:** distinguish unselected valid rows from malformed data needing errors.
3. **Choose stability:** is relative ordering part of the contract?
4. **Choose ownership:** may in-place compaction mutate the source, or is an independent output needed?
5. **Choose layout:** Array, TypedArray, AoS, SoA, ECS chunk; which columns must stay row-aligned?
6. **Choose memory strategy:** `n`-capacity + count, exact `k`, buffer pool/chunks, or streaming.
7. **Define index mappings:** if positions shift, does the consumer need `sourceIndex`, `oldToNew`, or stable IDs?
8. **Write the simple baseline:** a stable two-pointer implementation is easy to verify.
9. **Prove invariants:** every kept item appears once; output lies in `[0, k)`, no out-of-bounds writes.
10. **Test inputs and edge cases:** `n = 0`, invalid masks, all kept, all dropped, malformed data.
11. **Try two-pass/prefix/parallel only with justification:** add complexity when workloads demonstrate gains.
12. **Define snapshots and synchronization:** never mutate masks or source columns between count and scatter phases.
13. **Measure end-to-end:** include filtering, copying, buffers, mappings, GC, downstream passes, and lifetimes.
14. **Keep the simplest option meeting SLOs:** do not turn a few-hundred-element filter into complex parallel prefix scans needlessly.

## Conclusion

**Compacting valid elements into a contiguous result region** transforms sparse selections into **a dense output slice of exact length**. The two-pointer algorithm provides a stable, readable, easily verified baseline. In-place compaction saves buffers when mutation ownership is clear; unstable compaction can reorder elements and demands index updates; masks paired with prefix sums compute explicit write addresses suited for chunking and parallel execution.

In DOP, clarify **selection rules, data errors, output contracts, count/capacity, IDs, and ownership**. In DOD, weigh **SoA, ECS, locality, batching, SIMD, and memory-transfer costs**. Packed datasets often lighten downstream stages, especially when kept ratios are low and views are reused repeatedly. Yet **compaction has its own cost**: apply it when full-path benefits exceed filtering, moving, allocation, and consistency-maintenance overhead.
