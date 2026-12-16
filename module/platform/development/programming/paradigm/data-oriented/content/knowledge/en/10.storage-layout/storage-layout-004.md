# BitSets, Status Flags, and Small-Domain Set Representations

In **DATA_ORIENTED_PROGRAMMING**, storage structures should clearly reflect **what value domain the data has**, **which operations run frequently**, and **who is allowed to mutate the data**. For a set whose elements come from a finite domain—such as completed learning objectives or enabled permissions—you do not necessarily need an object or string per element. You can use **one bit per true/false value**, packing many values into a machine word or an array of words.

**BitSet** (bit array/bitmap) and **bitmask** are two key representations of this approach. They can reduce data size and enable set operations via bitwise instructions. However, efficiency and clarity depend on domain size, element density, ID mapping, update rules, serialization requirements, and access patterns. This lesson belongs to the **Storage Layout** chapter, connecting those decisions to explicit contracts, bounded mutable state, batch processing, locality, ECS, and SIMD.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **independent flags**, **mutually exclusive states**, and **sets of elements from a finite domain**.
- Explain how an index maps to a **word and bit** position, how capacity is calculated, and the semantics of `AND`, `OR`, `XOR`, `NOT`.
- Implement a BitSet using `Uint32Array` in TypeScript with bounds checks, add/remove/has operations, union, and intersection.
- Identify JavaScript bitwise operator pitfalls (signed 32-bit ints, shifting by 31, shift-count modulo 32, `BigInt`).
- Compare bitsets against `Set`, boolean arrays, index lists, and sparse set structures by density and access pattern.
- Determine when row-oriented vs. column-oriented bitmaps, versioned ID mapping contracts, and safe read/write strategies are needed.

## 2. Start from the Contract: What Are We Representing?

The three problems below all mention "state," yet **they do not share the same model**:

| Problem | Semantics | Suitable representation |
| --- | --- | --- |
| An order is **either** pending, **or** delivered, **or** cancelled | Only one mutually exclusive variant at a time | `enum`, sealed type / discriminated union; optionally with per-variant payload |
| A user holds independent `READ`, `WRITE`, `EXPORT` permissions | Multiple options can be active simultaneously | Bit flags inside a bitmask |
| Which of 128 numbered objectives has a student completed | A **subset** of index domain `0..127` | A 128-bit BitSet |

If you use three flags `isPending`, `isDelivered`, `isCancelled` for an order, you can accidentally create a state that is both delivered and cancelled. **A bitmask does not prevent invalid combinations on its own.** When only one state is allowed at a time, represent it as a single state code or sum type with validated transitions. Use a bitmask when attributes are genuinely **combinable**, or when the contract explicitly defines the valid combinations.

For a BitSet, you must define a stable mapping:

- The domain has `N` positions; valid indexes are integers from `0` to `N - 1`.
- Bit `i` is `1` when the element at index `i` is **present** in the set; `0` when **absent**.
- Two bitsets can only be directly unioned/intersected if they use **the same domain and the same index-mapping rules**.
- If index `7` means "Read docs" today and changes to "Take quiz" tomorrow, an old bitmap will be misinterpreted without schema versioning or migration rules.

A BitSet represents an **unordered set without duplicates**. If you must record completion order, attempt counts, or completion timestamps, additional data is required; a single bit cannot store that information.

## 3. Bit-Packing Mechanics: Position, Mask, and Capacity

Suppose there are 10 objectives numbered `0..9`. The following bit sequence represents objectives `0`, `3`, and `8` completed:

```text
Index:       9 8 7 6 5 4 3 2 1 0
Value:       0 1 0 0 0 0 1 0 0 1
                                   ^
                        bit 0 is the lowest bit
```

We adopt the convention that **the least significant bit is bit 0** of a machine word. For a 32-bit word:

```text
wordIndex = floor(i / 32)
bitOffset = i mod 32
mask      = 1 << bitOffset
```

Examples:

| Index `i` | `wordIndex` | `bitOffset` | Corresponding mask |
| ---: | ---: | ---: | --- |
| 0 | 0 | 0 | bit 0 in word 0 |
| 7 | 0 | 7 | bit 7 in word 0 |
| 31 | 0 | 31 | highest bit in word 0 |
| 32 | 1 | 0 | lowest bit in word 1 |
| 63 | 1 | 31 | highest bit in word 1 |
| 64 | 2 | 0 | lowest bit in word 2 |

For `N` elements, `W = ceil(N / 32)` `Uint32` words are needed. The **packed bit payload** size is `4 × ceil(N / 32)` bytes, excluding array metadata, allocator overhead, or wrapper objects. For exactly `N = 128`, four words are needed, or **16 bytes** of bit data. For `N = 130`, five words (**20 bytes**) are needed; the upper 30 bits of the last word carry no meaning and must be kept at 0 or masked off during `NOT`.

Comparing against `boolean[]` or `Set<number>` in JavaScript must rely on actual measurement: each array slot or Set entry **does not have a fixed 1-byte size**, as internal representations depend on the runtime. The formula above describes only **the payload size of `Uint32Array`**, not total resident memory of the whole program.

### Bitwise Operations to Remember

| Operation | Meaning on flags/bitsets | Example |
| --- | --- | --- |
| `x & mask` | Test bit; 0 means bit is unset | Check `READ` permission |
| `x | mask` | Set bits in mask, preserve others | Add completed objective |
| `x & ~mask` | Clear bits in mask | Revoke `EXPORT` permission |
| `x ^ mask` | **Flip** bits in mask | Toggle flag when flipping is truly intended |
| `A | B` | Union of two sets on the same domain | Completed in wave A **or** wave B |
| `A & B` | Intersection of two sets | Completed in **both** waves |
| `A & ~B` | Set difference `A \ B` | Present in A but not in B |

For large sets, these operations are applied **word by word**, not merely to a single 32-bit integer. A bitwise OR for union processes 32 logical elements in one 32-bit word operation. This is **word-level bit parallelism**, not proof that the compiler emitted SIMD vector instructions.

## 4. Bitmasks for a Small Set of Independent Flags

With three permissions `READ`, `WRITE`, `EXPORT`, each can be assigned its own bit:

```ts
const Permission = {
  READ: 1 << 0,
  WRITE: 1 << 1,
  EXPORT: 1 << 2,
} as const;

let permissions = (Permission.READ | Permission.EXPORT) >>> 0;
const canRead = (permissions & Permission.READ) !== 0;  // true
const canWrite = (permissions & Permission.WRITE) !== 0; // false

permissions = (permissions | Permission.WRITE) >>> 0;   // Enable WRITE
permissions = (permissions & ~Permission.EXPORT) >>> 0; // Disable EXPORT
```

To check **all** permissions in a `required` mask, use `(permissions & required) === required`. To check **at least one** permission in the mask, use `(permissions & required) !== 0`. These two expressions mean different things and are easily confused in authorization logic.

Do not treat the `number` type alone as proof of valid permissions. Validate untrusted input, especially when receiving masks over an API:

```ts
const knownPermissions =
  (Permission.READ | Permission.WRITE | Permission.EXPORT) >>> 0;

function decodePermissions(raw: unknown): number | null {
  if (
    typeof raw !== "number" ||
    !Number.isSafeInteger(raw) ||
    raw < 0 ||
    raw > 0xFFFF_FFFF
  ) {
    return null;
  }
  const mask = raw >>> 0;
  return (mask & ~knownPermissions) === 0 ? mask : null;
}

console.log(decodePermissions(5));  // 5 = READ | EXPORT
console.log(decodePermissions(8));  // null: undefined bit
```

A mask only states which bits are set; **it does not by itself decide whether a person is actually allowed to perform an action** in every context. Business rules may require role, resource ownership, time window, tenant, or deny-overrides policies. Do not bundle I/O dependencies into bit-manipulation functions if you want transformations to remain easy to test.

### Limits of JavaScript Bitwise Operators

JavaScript evaluates `&`, `|`, `^`, `~`, `<<`, and `>>` on `number` operands as **signed 32-bit integers** (after conversion); `>>>` is unsigned right shift and yields a non-negative 32-bit `number`. Consequences:

- `1 << 31` is negative in signed 32-bit representation; to express an **unsigned** 32-bit mask as a positive number, use `(1 << 31) >>> 0`.
- `1 << 32` **does not produce bit 33**: the shift count is taken modulo 32, yielding `1 << 0`. Never use a single `number` with regular bitwise operators to represent 40 or 64 flags directly.
- `~` inverts all **32 bits**, including bits outside the valid domain. For bitsets shorter than 32 or a partially filled final word, mask back to the valid domain before exposing a complemented result.
- A JavaScript `number` represents exact integers up to `Number.MAX_SAFE_INTEGER`, yet bitwise operators on `number` still operate only on **32 bits**.

For up to a few dozen flags, a 32-bit mask with carefully handled sign bit works well. For more flags, use `BigInt` (`1n << BigInt(index)`) or a `Uint32Array`. **Do not mix `BigInt` and `number` in the same bitwise expression.** `JSON.stringify` does not serialize `BigInt` directly; define a string or structured encoding convention at the boundary.

## 5. BitSet over `Uint32Array`: TypeScript Example with a Contract

We build a BitSet with a **fixed index domain**. For example, serving 128 learning objectives or a dense index list; it does not take string IDs directly. Rules:

1. `capacity` is an integer in `0..1_000_000` per the application's illustrative bound; valid indexes are in `[0, capacity)`.
2. `add` and `remove` **mutate the instance itself**, so the caller must own write access.
3. `has` and `count` are read-only; `union` and `intersection` **return a new BitSet** without mutating either operand.
4. Two sets may only be unioned/intersected if `capacity` matches **and** the application guarantees the same ID → index mapping. Checking equal capacity alone does not prove identical mappings.
5. Only in-domain bits may be set; unused trailing bits in the last word stay 0 across all provided operations.

### 5.1. Implementation

```ts
class FixedBitSet {
  readonly #capacity: number;
  readonly #words: Uint32Array;

  constructor(capacity: number) {
    if (
      !Number.isSafeInteger(capacity) ||
      capacity < 0 ||
      capacity > 1_000_000
    ) {
      throw new RangeError("capacity must be in range 0..1_000_000");
    }
    this.#capacity = capacity;
    this.#words = new Uint32Array(Math.ceil(capacity / 32));
  }

  get capacity(): number {
    return this.#capacity;
  }

  private checkIndex(index: number): void {
    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      index >= this.#capacity
    ) {
      throw new RangeError("index is out of BitSet domain");
    }
  }

  private checkCompatible(other: FixedBitSet): void {
    if (this.#capacity !== other.#capacity) {
      throw new RangeError("BitSets have different capacities");
    }
    // Caller must also ensure both sets use the same ID-mapping schema.
  }

  has(index: number): boolean {
    this.checkIndex(index);
    const word = Math.floor(index / 32);
    const bit = index % 32;
    return (this.#words[word] & (1 << bit)) !== 0;
  }

  add(index: number): void {
    this.checkIndex(index);
    const word = Math.floor(index / 32);
    const bit = index % 32;
    this.#words[word] |= 1 << bit;
  }

  remove(index: number): void {
    this.checkIndex(index);
    const word = Math.floor(index / 32);
    const bit = index % 32;
    this.#words[word] &= ~(1 << bit);
  }

  union(other: FixedBitSet): FixedBitSet {
    this.checkCompatible(other);
    const output = new FixedBitSet(this.#capacity);
    for (let w = 0; w < this.#words.length; w++) {
      output.#words[w] = this.#words[w] | other.#words[w];
    }
    return output;
  }

  intersection(other: FixedBitSet): FixedBitSet {
    this.checkCompatible(other);
    const output = new FixedBitSet(this.#capacity);
    for (let w = 0; w < this.#words.length; w++) {
      output.#words[w] = this.#words[w] & other.#words[w];
    }
    return output;
  }

  count(): number {
    let total = 0;
    for (const word of this.#words) {
      let bits = word;
      while (bits !== 0) {
        bits = (bits & (bits - 1)) >>> 0; // Clear lowest set bit
        total++;
      }
    }
    return total;
  }

  toIndices(): number[] {
    const result: number[] = [];
    for (let i = 0; i < this.#capacity; i++) {
      if (this.has(i)) result.push(i);
    }
    return result; // Already in ascending index order
  }
}
```

`add/remove` operate on the instance-owned `Uint32Array`. At bit position 31, `1 << 31` is negative in the intermediate expression, yet OR/AND still operate on all 32 bits accurately; when written back to `Uint32Array`, the result is stored as unsigned. `has` only compares against `0`, independent of mask sign. The `count` loop uses `>>> 0` to keep each intermediate result normalized as unsigned.

The example **caps `capacity ≤ 1_000_000`**; without that bound, bit-shift index arithmetic could suffer 32-bit truncation, and huge allocations could fail with out-of-memory errors. Bounds must come from application requirements and be enforced at data boundaries.

### 5.2. Usage Across the 31/32 Bit Boundary

```ts
const completed = new FixedBitSet(130);
completed.add(0);
completed.add(31);
completed.add(32);
completed.add(129);

console.log(completed.has(31));   // true
console.log(completed.has(33));   // false
console.log(completed.count());   // 4
console.log(completed.toIndices()); // [0, 31, 32, 129]

completed.remove(31);
console.log(completed.toIndices()); // [0, 32, 129]

const second = new FixedBitSet(130);
second.add(32);
second.add(64);

const both = completed.intersection(second);
const either = completed.union(second);

console.log(both.toIndices());   // [32]
console.log(either.toIndices()); // [0, 32, 64, 129]
console.log(completed.has(64));  // false: union does not mutate completed
```

With `capacity = 130`, there are five 32-bit words; index `129` lives in the fifth word, second bit. For an **empty** domain (`capacity = 0`), `count()` and `toIndices()` return `0`/`[]`, while `add(0)` must throw because no valid index exists.

**Why does `toIndices()` scan the whole domain?** It is a simple illustrative implementation, costing **O(N)** even when only one bit is set. In an implementation that enumerates set bits over a sparse domain, you can iterate only non-zero words and extract the lowest set bit to skip empty positions; that is a separate optimization that leaves the contract unchanged.

### 5.3. Immutability Boundaries and Versioning

`union`/`intersection` produce new values, whereas `add`/`remove` mutate the instance in place. When multiple parts of a program hold **the same instance**, they all observe mutations. Decide explicitly:

- **Exclusive write ownership:** only the current processing step holds a mutable reference.
- **Returned snapshots:** use controlled copy constructors or methods returning fresh results, never sharing mutable buffers.
- **Read-only publication:** expose an API without write operations and do not leak the internal mutable `Uint32Array`; TypeScript `readonly` does not enforce runtime immutability.

The example uses private field `#words` to stop callers from directly accessing the buffer via a public property; write methods are still intentionally exposed. If you need a **fully immutable** API, separate a read-only type from a mutable builder or return copies on every update.

## 6. Choosing a Representation by Size and Density

Do not pick BitSet purely because of its small theoretical bit count. Know **how large the domain is**, **how many elements are actually present**, and **which operations occur most often**.

| Representation | Suitable when | Caveats |
| --- | --- | --- |
| Individual `boolean` / named property | Very few independent flags, readability matters | Increases fields and metadata as flag count grows |
| `enum` / sealed type | One of a few mutually exclusive states | Does not replace sets of simultaneously active flags |
| Single integer bitmask | Small flag set, fixed domain | Must handle width, bit 31, and versioning properly |
| Dense `Uint32Array` BitSet | Small/medium domain or many set bits; frequent union/intersection/scans | Consumes memory proportional to **domain size**, even with few 1s |
| `Set<number>` or `Set<string>` | Changing or very sparse ID domain, key-based add/delete needed | Hash table overhead; iteration order is not business order |
| Sorted list of indexes | Few elements present, mostly read/serialization | Binary search for fast lookup; insert/modify shifts elements |
| Compressed bitmap (e.g., run/container-based techniques) | Wide domain, data distribution compresses well | Higher algorithmic, memory, and implementation complexity than a flat bitset |

For example, a **1,000,000-objective** domain needs `ceil(1_000_000/32) = 31,250` words = **125,000 bytes** of bit data per BitSet, even if only one objective is completed. If storing only 3 small indexes, an index list or `Set` may fit better. Conversely, with 128 fixed objectives and most marked, a 16-byte BitSet payload can be very efficient.

**Approximate complexity** with `N` bits and `W = ceil(N/32)` words:

| Operation | Flat BitSet as shown | Notes |
| --- | --- | --- |
| `has/add/remove` by index | `O(1)` | Excludes contract checks and cache misses |
| Union/intersection creating new set | `O(W)` time and `O(W)` output space | Iterates all words, including all-zero words |
| `count()` with shown algorithm | `O(W + K)` | `K` is set-bit count; faster popcount options depend on platform |
| Illustrative `toIndices()` | `O(N)` | Simple implementation scans every bit |
| Initialize BitSet | `O(W)` memory zero-fill | Allocating a new array can be a noticeable cost |

Comparison against `Set` depends on the actual number of present elements `K`. `Set` can be convenient for very sparse sets, though union/intersection typically iterate and probe keys; do not claim BitSet or Set is always faster without measuring on real data distributions.

## 7. Same Data: Row-Oriented or Column-Oriented Bitmaps?

Suppose there are 20,000 students and 128 objectives. Two valid layouts exist:

1. **By student (row-oriented):** each student has a 128-bit BitSet. Useful when screens frequently ask "Which objectives has Student A completed?" or compute per-student completion rates.
2. **By objective (column-oriented):** each objective has a 20,000-bit BitSet where bit `i` indicates whether student `i` completed that objective. Useful when asking "Who completed objective 17?" or intersecting sets of students across multiple objectives.

Logically, both forms hold `20,000 × 128` boolean values. Yet **memory access order** and the cost of fetching a slice differ; using separate BitSet objects per row/column also incurs metadata, fragmentation, and 32-bit boundary padding.

```text
Row-oriented:                       Column-oriented:
student0 -> [128 objective bits]    objective0 -> [20,000 student bits]
student1 -> [128 objective bits]    objective1 -> [20,000 student bits]
...                                 ...
```

This is an **access-pattern-driven data layout** choice, related to *array of structures* (AoS) and *structure of arrays* (SoA), though not strictly synonymous with those terms. A system can maintain both indexes to speed up two-way queries, trading off update synchronization cost. If a column-oriented bitmap cache is derived from row-oriented bitmaps, enforce a **snapshot/version** so two mismatched versions are never combined.

Crucial: mapping students from `studentId` to integer `0..19999` must remain **stable within each snapshot**. If a student is deleted and the old index reused without updating related bitmaps, a bit can silently represent someone else. Use a versioned ID–index map, avoid arbitrary index reuse, or rebuild bitmaps under a fresh mapping.

## 8. Serialization Contracts and Schema Evolution

BitSets are compact, yet bare bits **are not self-describing**. When persisting to disk, caching, or sending over the network, include at least:

- `schemaVersion` or mapping-version identifier: which business item corresponds to each index.
- `capacity`: how many indexes are valid; check compatibility before union/intersection.
- **Bit-ordering convention** within a word: e.g., low index corresponds to low bit.
- **Byte-order (endianness) convention** when transmitting raw bytes: an in-memory `Uint32Array` is not a platform-independent byte contract. Standardize via `DataView` with explicit little-endian or big-endian choice.
- Policy for **unknown bits** or trailing unused bits in the final word: reject, ignore under controlled rules, or migrate schema; never silently accept unknown bits if they represent access permissions.

An illustrative JSON record:

```json
{
  "schemaVersion": 3,
  "capacity": 64,
  "words": [2147483649, 1]
}
```

Under the convention that bit 0 is the lowest bit, the first word `2147483649` sets bits 0 and 31; the second word `1` sets index 32. This JSON is meaningful only when both sides agree on the schema and verify that `words.length === ceil(capacity/32)`, every element is an unsigned 32-bit integer, and unused trailing bits in the last word are 0. **Never** take external `words` data and assume it is already well-typed or safely decoded.

If release 1 has 32 flags and a later release adds a 33rd flag, you must decide how older clients handle the new bit. Specifically for **permissions**, "ignore unknown bits" can be dangerous if it alters authorization semantics; rejecting or checking by version is safer when no compatibility agreement exists.

## 9. BitSets in Hot Loops, ECS, and SIMD

A bitset is both a data structure and a **memory layout** choice. When many operations compute intersections/unions, running OR/AND across contiguous words leverages locality. When an algorithm looks up random elements from a huge, ultra-sparse domain, random access and zero-initializing all words can be less efficient than a sparse structure.

Application cases:

**ECS (Entity Component System).** Each entity or entity group can carry a mask indicating which component types are present. A system requiring `Position` and `Velocity` can check component membership via `(entityMask & requiredMask) === requiredMask` when component types fit within the mask width. With more than 32 component types or many archetypes, the mask/index design must adapt; a bitmask **does not replace** packing components contiguously for efficient CPU processing.

**Batch processing.** Receive a batch of learning states, decode/resolve index mappings, build bitmaps inside an **exclusively owned mutable builder**, then publish an immutable snapshot for concurrent readers. When unioning/intersecting many bitmaps, process word-by-word to avoid per-element branches—provided all share the same schema version and are valid to combine.

**SIMD.** 32/64-bit words can be processed in bulk with vector instructions on capable platforms. However, `&` in TypeScript **does not guarantee** the runtime emits SIMD instructions. Claiming SIMD speedup requires measuring on the specific runtime, data, and implementation; contiguous bitmap layout is an enabling condition, not a guarantee.

**Parallelism and shared memory.** Two workers reading an immutable bitmap avoid write contention. If memory is shared and a worker mutates bits, ordinary read–modify–write operations are not atomic; with `SharedArrayBuffer`, use `Atomics` and a consistent protocol. An atomic update on **a single word** does not automatically guarantee atomicity across **an entire multi-word bitmap** or related business state.

### Measure Before Optimizing

Define at least two representative workloads:

1. **Dense:** 128 objectives, many completed; frequent union/intersection or popcount.
2. **Sparse:** 1,000,000 possible indexes, each record holding only a few; frequent key add/remove/lookup.

Measure per-operation time, throughput, bytes allocated, live memory retained after GC, bitmap creation cost, cache misses if tooling exists, and latency when the working set exceeds cache size. A benchmark testing only `has(0)` cannot select a representation for an entire system.

## 10. Testing: Values, Boundaries, and Ownership

| Case | Expected outcome |
| --- | --- |
| `capacity = 0` | Empty set created; `count() = 0`, adding index 0 throws |
| `capacity = -1`, fractional, `NaN`, over limit | Constructor throws `RangeError` |
| Add indexes 0, 31, 32, 63, 64, 129 in 130-bit set | Each bit lands in the right word/offset without touching neighbors |
| Add the same index twice | Element counted only once |
| Remove a set bit, then remove it again | Bit returns to 0 and stays 0 |
| Index `-1`, `capacity`, fractional, or unsafe integer | `has/add/remove` throws |
| Union/intersection of two sets with same domain & mapping | Correct set operation; neither input set mutated |
| Union/intersection of sets with different `capacity` | Throws `RangeError` |
| Two sets with equal capacity but **different ID mappings** | Disallowed by business contract; higher layer must validate schema |
| External payload with wrong word length or dirty trailing bits | Boundary decoder rejects or handles per versioning policy |

Quick test snippet for `FixedBitSet` from Section 5:

```ts
function assert(ok: boolean, message: string): void {
  if (!ok) throw new Error(message);
}

const a = new FixedBitSet(130);
for (const bit of [0, 31, 32, 63, 64, 129]) a.add(bit);
a.add(31); // duplicate add does not increment count
assert(a.count() === 6, "Wrong bit count");
assert(a.has(129) && !a.has(128), "Wrong final-word boundary");

const b = new FixedBitSet(130);
b.add(31);
b.add(100);
const u = a.union(b);
const i = a.intersection(b);

assert(u.count() === 7, "Union must have 7 elements");
assert(i.count() === 1 && i.has(31), "Intersection has only bit 31");
assert(!a.has(100), "union must not mutate a");
assert(!b.has(0), "union must not mutate b");

const empty = new FixedBitSet(0);
assert(empty.count() === 0, "Empty set must have count 0");
```

For *property-based testing*, use `Set<number>` as a **reference model** over small domains and compare the BitSet's `toIndices()` against the sorted indexes of `Set` across random add/remove sequences. Also verify set identities: `A ∪ B = B ∪ A`, `A ∩ B = B ∩ A`, `A ∪ A = A` by **value**. For mutable types, do not confuse set equality with object reference equality.

## 11. Common Mistakes

1. **Using a bitmask for mutually exclusive states:** permits invalid combinations; use `enum` or a sum type when only one state is active.
2. **Leaving ID → index mapping undefined:** bit `5` does not self-describe its meaning. Version the mapping when persisting or transmitting bitmaps.
3. **Assuming JavaScript `number` bitwise operators are 64-bit:** standard bitwise operators truncate to 32 bits; `1 << 32` wraps back to bit 0.
4. **Forgetting bit 31 is signed:** `1 << 31` is negative in intermediate expressions, though stored accurately into `Uint32Array`; use `>>> 0` when an unsigned number is needed.
5. **Using `~mask` without masking to the domain:** can turn on unused trailing bits in the last word or undefined bits.
6. **Counting elements by counting non-zero words:** one word can hold 1–32 set bits; use popcount or bit iteration.
7. **Assuming bitsets store order or multiplicity:** they only track presence/absence; other attributes must be stored separately.
8. **Using dense bitsets for ultra-sparse domains:** memory scales with domain size, not active element count.
9. **Exposing a mutable buffer and calling it immutable:** callers can mutate the data; enforce ownership contracts or copies/snapshots.
10. **Treating word-level bitwise ops as guaranteed SIMD or lock-free:** SIMD requires execution verification, and concurrent shared writes require synchronization protocols.
11. **Unioning/intersecting bitmaps from different schemas just because bit lengths match:** results are meaningless even though the bit arithmetic succeeds.

## 12. Applied Exercise

A training platform has **512 skills** with stable numbering within each curriculum version. Learners can hold multiple skills; reports need the number of achieved skills, common skills between two learners, and missing skills relative to a job role's requirements.

1. Define the `SkillBitSet` contract: index domain, `skillId → index` mapping, mapping version, write ownership, and invalid-index handling.
2. Calculate the payload size of one bitmap for 512 skills; how many minimum bytes of bit data do 100,000 learners need, **excluding metadata and indexes**?
3. Write `missingSkills(required, achieved)` word-by-word using `required & ~achieved`, returning a new bitmap and leaving both inputs untouched. Ensure trailing bits of the last word are masked off if the domain is not divisible by 32.
4. Design an API decoder for bitmap payloads with `schemaVersion`, `capacity`, and `words`. Describe behavior when receiving an unsupported mapping version or words containing invalid bits.
5. If 99.9% of learners hold only 1–3 skills out of a 1,000,000-skill domain, compare a dense BitSet against a sorted index list or `Set<number>`.
6. When reports frequently ask "Which learners hold skill X?", should you prioritize per-learner bitmaps, per-skill bitmaps, or maintain both? Explain the benefits, update costs, and how to ensure a consistent snapshot.
7. Propose benchmarks for union, intersection, count, and bit enumeration on **dense** and **sparse** sets. Explain why fewer bytes does not automatically optimize every operation.

**Self-check hint:** with 512 bits, `512 / 8 = 64` payload bytes per learner; 100,000 learners need `6,400,000` payload bytes, excluding overhead. If using a 32-bit-word BitSet for a 35-element domain, allocate a second word and **never** use `1 << 34` to set index 34.

**Takeaway:** BitSets and bitmasks exploit small or finitely indexed domains to represent flags and sets as bits. Their biggest benefits come from **explicit mapping contracts**, convenient set operations, and layouts matched to access patterns. Optimizing bit counts alone is not enough: validate external data, manage write ownership and versioning, consider element density, and measure performance before adopting them in batch, ECS, or SIMD pipelines.
