# Returning New Values vs. Mutating Caller-Owned Data

In **DATA_ORIENTED_PROGRAMMING**, an API is the boundary through which data enters and results leave a computation. Two function signatures can perform the exact same calculation yet carry very different ownership contracts: **returning a new value** versus **mutating caller-owned data directly**. That choice affects program understandability, risk of unintended state changes, testability, memory locality, and allocation cost.

This lesson belongs to the **Data APIs** chapter. We focus on writing explicit contracts: who holds references, who has write authority, whether old values remain intact, what happens on error, and when in-place mutation is a sound choice. Data-oriented thinking does not require every operation to copy; it demands that **ownership and the effects of every transformation be visible at the interface**. From there, we evaluate performance trade-offs around batch processing, contiguous data, ECS, and SIMD.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **return-new-value** APIs from **in-place mutation** APIs by their observable behavior.
- Explain bugs caused by *aliasing* when multiple references point to the same mutable object or memory region.
- Write input, output, ownership, precondition, and post-error state contracts for both API styles.
- Implement both versions of the same transformation on `Float64Array` in TypeScript; verify that the copy version leaves input unchanged and the in-place version writes only when data is valid.
- Evaluate the benefits and limits of structural sharing, copy-on-write, ownership transfer, and immutable data.
- Choose a design based on real access patterns, element counts, and performance measurements.

## 2. One Calculation, Two Kinds of Guarantees

Suppose we have sensor readings `[10, 20, 30]` and need to multiply every value by a factor of `2`.

**API returning a new result**:

```text
input  = [10, 20, 30]
output = scaledCopy(input, 2)  -> [20, 40, 60]

input remains [10, 20, 30]
output is an independent data region
```

**API mutating in place**:

```text
input = [10, 20, 30]
scaleInPlace(input, 2)

input becomes [20, 40, 60]
no separate result array is created
```

Both APIs compute the multiplication correctly. The difference is **the effect on data owned by the caller**. If another step still needs `[10, 20, 30]`, calling `scaleInPlace` can break that step's assumptions. If only the new result is needed across millions of readings, `scaledCopy` may allocate large buffers unnecessarily.

Therefore, when designing an API, answer two separate questions:

1. **How must the return value or post-call state be correct?** This is the computation contract.
2. **Which values are permitted to change as a result of this call?** This is the ownership and side-effect contract.

You cannot infer the second question from the type name `number[]` alone. It must be stated explicitly in documentation, signatures, function names, and tests.

## 3. Aliasing: The Root of Hidden Mutation

In JavaScript and many other languages, variables hold references to objects, arrays, or buffers. Two variables can point to **the exact same data**:

```ts
const measurements = [10, 20, 30];
const cached = measurements; // Does not create a copy

measurements[0] = 99;
console.log(cached[0]); // 99
```

`cached` is not a snapshot. If an API retains a reference to an array and the caller later modifies that array, the API sees its data change without any update call through its interface. Conversely, if an API returns an internal array directly, the caller can mutate module state while bypassing validation rules.

```mermaid
flowchart LR
    A["Caller variable"] --> B["Mutable array /<br/>buffer"]
    C["Module variable"] --> B
    D["Another consumer"] --> B
```

Aliasing **is not inherently a bug**. Sharing references is normal when data is genuinely immutable, when only one owner has write authority, or when proper synchronization exists. Bugs arise when **write authority is unclear**, leading to unexpected updates.

| Ownership Contract | Who may write? | Safety Condition |
| --- | --- | --- |
| **Independent new value** | Caller may mutate result without changing input or old state | API returns no writable alias to original data |
| **Read-only input** | Nobody mutates input during processing; function only reads | Other parties also honor the contract or hold an immutable snapshot |
| **Exclusive caller write-owned input** | API is authorized by caller to mutate the designated region | No other consumer relies on seeing old values during/after mutation |
| **Ownership transfer** | Receiver takes over usage rights under a transfer mechanism | Sender stops accessing/writing when disallowed by protocol |
| **Synchronized shared data** | Multiple parties may write under coordination rules | Consistency protection and contention resolution required; clear API alone is not enough |

In TypeScript, `readonly` and `ReadonlyArray` express read-only intent **at type-check time**, but do not make JavaScript arrays immutable at runtime. With typed arrays like `Float64Array`, parameter signatures likewise do not prevent other references from mutating the same memory region.

## 4. Business Data APIs: New Value vs. Updating an Object

Consider a task with an ID, title, and priority. To change its title, we can build the API in two ways.

```ts
type Task = Readonly<{
  id: string;
  title: string;
  priority: number;
}>;

function withTitle(task: Task, rawTitle: string): Task {
  const title = rawTitle.trim();
  if (title.length === 0) {
    throw new RangeError("Title cannot be empty");
  }
  return { ...task, title }; // creates a new record
}

type MutableTask = {
  id: string;
  title: string;
  priority: number;
};

function setTitleInPlace(task: MutableTask, rawTitle: string): void {
  const title = rawTitle.trim();
  if (title.length === 0) {
    throw new RangeError("Title cannot be empty");
  }
  task.title = title; // mutates the object passed by caller
}

const oldTask: Task = { id: "T-1", title: "Old", priority: 2 };
const newTask = withTitle(oldTask, "New");
console.log(oldTask.title); // "Old"
console.log(newTask.title); // "New"

const ownedTask: MutableTask = { id: "T-2", title: "Old", priority: 2 };
const alias = ownedTask;
setTitleInPlace(ownedTask, "New");
console.log(alias.title); // "New": alias observes the change
```

`withTitle` composes cleanly in transformation chains and preserves prior records for undo/redo or comparison. `setTitleInPlace` fits when the caller holds exclusive update authority over the object, wants to preserve reference identity, and knows aliases will observe the mutation.

This example contains only primitive fields. For a `Task` containing `labels: string[]` or `metadata: { ... }`, `{ ...task }` performs only a **shallow copy**: the new record continues sharing mutable sub-branches. If the contract requires completely independent values, defensively copy or use immutable sub-structures; when updating a nested branch, copy **every level along the update path**. Returning a new root object **does not guarantee** nested data is independent.

## 5. Complete Example: Two APIs for `Float64Array`

With contiguous numeric data, the cost difference is especially visible. We write two functions performing `x → x × factor`:

- `scaledCopy(input, factor)` returns a **new buffer**, leaving input unchanged.
- `scaleInPlace(input, factor)` mutates **the input buffer itself**, returning no copy.

Illustrative contract: the factor and all elements must be finite numbers; **every multiplication result** must also be finite within JavaScript's `number` range. On error, both APIs return structured errors. For `scaleInPlace`, the function checks **all** elements before writing, so expected data errors do not leave partially transformed results.

### 5.1. Result Definition and Shared Validation

```ts
type ScaleError = Readonly<{
  code: "INVALID_FACTOR" | "INVALID_READING" | "NON_FINITE_RESULT";
  index?: number;
}>;

type ScaleCopyResult =
  | Readonly<{ ok: true; value: Float64Array }>
  | Readonly<{ ok: false; error: ScaleError }>;

type ScaleMutationResult =
  | Readonly<{ ok: true }>
  | Readonly<{ ok: false; error: ScaleError }>;

function validateScale(
  input: Float64Array,
  factor: number
): ScaleError | null {
  if (!Number.isFinite(factor)) {
    return { code: "INVALID_FACTOR" };
  }

  for (let i = 0; i < input.length; i++) {
    const value = input[i];
    if (!Number.isFinite(value)) {
      return { code: "INVALID_READING", index: i };
    }
    if (!Number.isFinite(value * factor)) {
      return { code: "NON_FINITE_RESULT", index: i };
    }
  }
  return null;
}
```

In this example, the `Float64Array` has already been created with the typed-array shape required by the function. When receiving external JSON/CSV, decoding from `unknown` and structural validation must occur at the boundary before building the typed array. Constructing a `Float64Array` from invalid values can sometimes **coerce types or lose information**; external APIs must define that policy clearly.

### 5.2. Returning a New Buffer

```ts
function scaledCopy(
  input: Float64Array,
  factor: number
): ScaleCopyResult {
  const error = validateScale(input, factor);
  if (error !== null) return { ok: false, error };

  const value = new Float64Array(input.length);
  for (let i = 0; i < input.length; i++) {
    value[i] = input[i] * factor;
  }

  return { ok: true, value };
}
```

`scaledCopy` computes element-wise into a separate buffer. The caller retains ownership of the input; the receiver of the result can mutate the output buffer without altering the input. The function can be treated as a pure transformation **in terms of observable behavior** when input is not concurrently mutated elsewhere, even though the function internally uses local variables and a mutable buffer to construct the output.

### 5.3. Mutating a Caller-Provided Buffer

```ts
function scaleInPlace(
  input: Float64Array,
  factor: number
): ScaleMutationResult {
  // Validation phase: no elements written yet.
  const error = validateScale(input, factor);
  if (error !== null) return { ok: false, error };

  // Update phase: caller granted permission to mutate this buffer directly.
  for (let i = 0; i < input.length; i++) {
    input[i] *= factor;
  }
  return { ok: true };
}
```

The function allocates no result buffer, yet has a **documented side effect**: every reference holding the same memory region sees the new values. Hence the API's precondition is that the caller **controls write access** and ensures no other consumer needing the old snapshot reads/writes the buffer during execution. If another view or worker can modify memory between the two phases, pre-validation alone cannot guarantee consistent results. Concurrent sharing requires synchronization protocols or separate snapshots.

### 5.4. Testing Both Contracts on the Same Data

```ts
const source = new Float64Array([1, 2, 3]);
const copied = scaledCopy(source, 2);

if (copied.ok) {
  console.log([...copied.value]); // [2, 4, 6]
  console.log([...source]);       // [1, 2, 3]
  copied.value[0] = 99;
  console.log(source[0]);        // 1: output does not alias input
}

const owned = new Float64Array([1, 2, 3]);
const borrowedView = owned.subarray(0, 2);
console.log(scaleInPlace(owned, 2)); // { ok: true }
console.log([...owned]);            // [2, 4, 6]
console.log([...borrowedView]);     // [2, 4]: view sees the mutation

const risky = new Float64Array([1, Number.MAX_VALUE]);
const before = [...risky];
const failed = scaleInPlace(risky, 2);
console.log(failed);
// { ok: false, error: { code: "NON_FINITE_RESULT", index: 1 } }
console.log([...risky]); // equals before: no partial update
```

Validating the entire array before writing is a deliberate choice to guarantee **data is not modified upon expected validation errors**, assuming no other agent alters the buffer during the call. When maximum speed is required and input is already pre-validated, a specialized API that skips re-validation can be designed; its preconditions and validity responsibilities must then be exposed publicly.

## 6. Designing Function Signatures So Callers Rarely Misunderstand

| Property | Return-new-value API | In-place mutation API |
| --- | --- | --- |
| Typical signature | `transform(input): Result<Output>` | `transformInPlace(buffer): Result<void>` |
| Effect on input | Guarantees input is not mutated | Allowed to mutate specified fields/buffer |
| Output identity | New value or buffer; may share **immutable** branches per contract | Still the original object/buffer |
| Who owns the result? | The caller owns the returned result | The caller continues owning the mutated memory |
| Behavior with aliases | Does not alter old values seen by aliases unless mutable branches leak | All aliases to the same memory observe the mutation |
| Error during processing | Never publishes a half-finished result | Must document whether **partial mutation** is possible or no mutation on error |
| Temporary memory | Usually requires extra space for output | Can save allocations by mutating existing memory |
| Testing approach | Compare output and assert input stays intact | Compare buffer before/after and check mutation scope |

Naming and documentation guidelines:

- Use names that clearly imply side effects, e.g., `sortedTasks`/`sortTasksInPlace`, `withTitle`/`setTitleInPlace`. Naming conventions vary across languages and projects; what matters is **consistency and explicit documentation in the contract**.
- For in-place APIs, specify which data region may change: element values only, ordering as well, or list length too. For example, `sort` changes **element order** without necessarily mutating the referenced objects.
- Distinguish returning **data** from returning **success/error status**. A `void` function in TypeScript can still mutate data; lacking a return value does not make a function pure.
- Document the scope of `readonly` or `const`: neither guarantees deep immutability nor proves exclusive ownership.

## 7. Intermediate Variants: Views, Copy-on-Write, and Ownership Transfer

Not every API sits strictly at one of the two extremes "copy everything" or "mutate a shared object".

### 7.1. Shared-Memory Views Differ from Independent Copies

```ts
const all = new Float64Array([10, 20, 30, 40]);

const view = all.subarray(1, 3);
view[0] = 99;
console.log(all[1]); // 99 — same buffer

const copy = all.slice(1, 3);
copy[0] = 7;
console.log(all[1]); // 99 — copy has its own buffer
```

A function returning `subarray` can be very fast because it creates only a **view**. But if the API advertises it as an "independent snapshot", the contract is broken. For typed arrays with elements, `Object.freeze` is generally not the right mechanism to make the underlying memory immutable; you must rely on ownership, returning copies, or controlled read-only APIs.

### 7.2. Sharing Immutable Parts and Copy-on-Write

A *persistent* data structure can return a new root while sharing genuinely immutable branches with prior versions. This is still a **return-new-value API**, even though it does not copy the whole object graph. *Copy-on-write* defers copying until a shared part actually needs to be modified. Both approaches require mechanisms ensuring nobody mutates branches still referenced by older versions.

For trees containing mutable nested objects, copying only the root via spread is unsafe. You must recreate nodes along the update path and prevent nested elements from being mutated via other aliases.

### 7.3. Ownership Transfer

Some runtimes support **transferring buffer ownership** to a worker or another component without copying all bytes. For example, passing an `ArrayBuffer` in `postMessage`'s transfer list detaches the source buffer from the sender under API semantics; the sender must stop using it. This is not "share and both mutate": ownership is **transferred**.

Conversely, `SharedArrayBuffer` enables genuine shared memory between workers and requires appropriate access coordination. Never treat labeling a parameter `readonly` as proof against data races on shared memory.

## 8. Errors and Atomicity of Mutation

With return-new-value APIs, catching an error before returning usually leaves the old value untouched naturally. With in-place APIs, if an error occurs after several updates, the caller may end up with **half-old, half-new** data. That is a major contract difference.

Consider a normalization function on an array: after modifying 999 elements, the 1,000th element is invalid. If the function wrote 999 elements and then threw an exception, the caller needs to know whether that array is still usable.

Design options:

1. **Validate first, write second:** like `scaleInPlace` in the example; suitable when validation cost is reasonable and input is exclusively owned during the call.
2. **Compute into a temporary buffer, then publish/swap:** increases memory cost and can simplify error behavior; the publish step must still be designed consistently for concurrent readers.
3. **Allow partial mutation:** useful in long streaming/batch tasks, provided the API clearly returns the processed count, error position, and retry policy.
4. **Transactions or rollback mechanisms:** when updating multiple related structures, validating data alone is insufficient; a protocol is needed to preserve consistency across all changes.

"Check then write" **does not automatically provide multi-threaded atomicity**. If another agent concurrently modifies memory or observes elements mid-update, readers can still observe intermediate states. System-level atomicity must be defined explicitly using locks, versions, snapshot publication, or corresponding synchronization primitives.

## 9. Separating Transformation APIs from I/O and Orchestration

A telemetry service may ingest external payloads, decode them, run transformations, and persist results. If file reading, type conversion, scaling readings, and database writes are all packed into one `processAll()` function, it becomes very hard to tell which data can be mutated.

```mermaid
flowchart LR
    A["HTTP / CSV<br/>unknown"] --> B["Decode and validate"]
    B --> C["Readings snapshot"]
    C --> D{"Ownership"}
    D -->|"Need to keep original"| E["scaledCopy<br/>new buffer"]
    D -->|"Exclusive and old copy unneeded"| F["scaleInPlace<br/>mutate buffer"]
    E --> G["Orchestrate persist / export"]
    F --> G
```

Choosing `scaledCopy` vs. `scaleInPlace` depends on the **snapshot's ownership contract**, not on the read/write technology. Once I/O is separated, the transformation can be reused across HTTP, file processing, batch jobs, or tests without opening connections.

If results must be persisted, database transaction boundaries still require separate design. Allocating a new array in RAM does not guarantee consistent persisted data when two requests concurrently update the same entity.

## 10. Performance and Data Layout

For `n` numeric elements, both scaling approaches traverse the data and perform roughly `n` multiplications. The main difference lies in allocation and memory traffic:

| Approach | Model time | Extra output memory | Practical consequences |
| --- | --- | --- | --- |
| `scaledCopy` | Typically `O(n)` | `O(n)` elements | Reads source and writes a separate buffer; preserves original easily |
| `scaleInPlace` | Typically `O(n)` | `O(1)` for the multiplication itself | Reads and writes the same buffer; requires appropriate write ownership |
| Using `subarray` | Typically `O(1)` to create view | `O(1)` metadata | Does not copy values; aliases still share memory |
| Persistent structure | Depends on structure and update | Only changed nodes, plus node overhead | Retains old versions without copying everything |

In the two illustrative functions, the **full validation pass** also traverses the data once before multiplication. Thus the actual pass count is two, not one. For workloads with pre-validated data and verified ownership, a specialized API that omits repeated validation can be considered if the contract change is clearly published.

Factors tied to data-oriented programming:

- **Locality:** `Float64Array` stores numbers contiguously in a buffer, favorable for sequential CPU scans. A pointer-heavy object tree can suffer cache misses even when updates avoid copying everything.
- **AoS vs. SoA:** when processing many `{ id, temperature, humidity }` records but modifying only `temperature`, storing the temperature column as a numeric array (*structure of arrays*) avoids touching unrelated fields. Converting between AoS and SoA also carries cost and requires index-consistency contracts.
- **Batch processing:** an exclusively owned batch can be mutated in place and then published as a snapshot. If every function in a pipeline copies the whole batch, allocation overhead can outweigh computation.
- **SIMD:** multiplying contiguous numeric arrays by a constant can suit vectorization, depending on runtime and compiler. Whether an API is in-place or copy does not **automatically** determine SIMD; data layout and execution matter too.
- **ECS:** in an Entity Component System, systems updating component columns need conventions for write permissions, update ordering, and when other systems may read. Immutable snapshots fit phase boundaries well; in-place mutation fits within a phase with exclusive data ownership.

To decide based on evidence, measure per-run duration, throughput, bytes allocated, GC pressure, cache misses, and p95/p99 latency at representative element counts. Do not benchmark just the multiply function: measure input normalization, copying, worker transfer, and downstream processing together.

## 11. Testing Both Results and Ownership

Tests must verify both **mathematical output** and **observable impact on input**. A function that computes `[2,4,6]` yet mutates the caller's array when the contract promises a new value is still a broken API.

| Scenario | `scaledCopy` | `scaleInPlace` |
| --- | --- | --- |
| Array `[1, 2, 3]`, factor `2` | Returns new array `[2, 4, 6]`; input unchanged | Input becomes `[2, 4, 6]` |
| Caller mutates output element | Does not affect input | No independent output buffer exists |
| Caller creates `subarray` before calling | View still sees old values | View sees new values |
| Factor is `NaN` or `Infinity` | Returns `INVALID_FACTOR`, produces no success output | Returns `INVALID_FACTOR`, input unchanged |
| Element is `NaN` or `Infinity` | Returns `INVALID_READING` | Returns `INVALID_READING`, input unchanged |
| Multiplication yields `Infinity` | Returns `NON_FINITE_RESULT` | Returns `NON_FINITE_RESULT`, no partial write |
| Empty array | Succeeds with an independent empty buffer | Succeeds, empty input buffer |
| Caller holds alias and mutates concurrently | No atomic snapshot guarantee if source mutates mid-call | Violates exclusive ownership or requires synchronization |

Example simple tests using the functions from Section 5:

```ts
function assert(ok: boolean, message: string): void {
  if (!ok) throw new Error(message);
}

const original = new Float64Array([3, 4]);
const copyResult = scaledCopy(original, 2);
assert(copyResult.ok, "Copy must succeed");
if (copyResult.ok) {
  assert(copyResult.value !== original, "Must return a new buffer");
  assert(copyResult.value[0] === 6, "Incorrect calculation result");
  assert(original[0] === 3, "Input was mutated");
  copyResult.value[0] = 100;
  assert(original[0] === 3, "Output must not alias input");
}

const target = new Float64Array([3, 4]);
const view = target.subarray(0, 1);
const mutateResult = scaleInPlace(target, 2);
assert(mutateResult.ok, "In-place must succeed");
assert(target[0] === 6 && target[1] === 8, "Not mutated correctly");
assert(view[0] === 6, "View must see the same buffer");

const invalid = new Float64Array([3, Number.MAX_VALUE]);
const before = [...invalid];
const failed = scaleInPlace(invalid, 2);
assert(!failed.ok, "Must detect numeric overflow");
assert(
  [...invalid].every((value, i) => value === before[i]),
  "Error must not leave a partial update"
);
```

For nested objects or Maps, add tests mutating **child objects** to catch aliasing from shallow copies. For batch APIs that deliberately allow partial updates, test that `processedCount` or `failedIndex` is reported accurately so callers know how to retry.

## 12. Common Design Mistakes

1. **Function name implies returning new data while actually mutating input:** e.g., `sorted(items)` calling `items.sort()` directly; either copy first or rename/specify the contract as `sortInPlace`.
2. **Treating a new reference to the original object as a new value:** `const result = input` does not separate ownership. Renaming a variable does not create a snapshot.
3. **Making a shallow copy and claiming deep immutability:** a shared `metadata.tags` branch can still mutate old values after return.
4. **Allowing in-place mutation without specifying the mutated region:** callers do not know if the function modifies fields, reorders items, adds/removes elements, or replaces buffers.
5. **Mutating halfway then throwing a generic error:** choose an explicit error policy and test post-failure behavior.
6. **Confusing `readonly` with runtime ownership:** static types do not block all aliases, especially when data comes from plain JavaScript, casts, or shared memory.
7. **Returning a shared view while describing it as a copy:** `subarray` and `slice` have different semantics on typed arrays.
8. **Excessive copying:** when data is already immutable and safely shared, copying at every boundary creates needless memory pressure.
9. **Optimizing in-place before designing data flow:** saving memory can trade away undo, traceability, and step isolation.
10. **Assuming in-place is automatically faster:** real gains depend on memory bandwidth, data size, cache, GC, runtime optimization, and full pipeline cost.

## 13. Practice Exercises

An order-analytics system receives `pricesVnd: Int32Array` containing prices in dong and needs to apply a percentage price increase. Each batch can contain millions of elements. Results are used in reports; sometimes users must inspect prior prices before editing.

1. Propose **two API signatures**: one returning new prices to preserve the old version and one mutating a caller-owned buffer. Specify rounding policies and safe numeric bounds, especially when writing back to `Int32Array`.
2. Identify what conditions must be checked **before writing** if the in-place version must avoid partial updates on error.
3. Write tests that detect aliasing when the caller creates a view via `subarray` versus receiving a copy via `slice`.
4. Design a processing path covering JSON ingestion, validation, numeric conversion, price scaling, summation, and persistence. Keep I/O outside pure computations.
5. Compare temporary memory, pass count, and SIMD suitability between copying and in-place mutation across 5 million values. Propose concrete measurements rather than drawing conclusions from `O(n)` notation alone.
6. If reports must retain the last three versions intact, at which boundaries would you use independent snapshots, persistent structures, copy-on-write, or ownership transfer? Explain the trade-offs.

**Self-check:** an API is well designed when callers know **which values stay intact**, **which memory regions can be mutated**, **who owns the result**, and **what state remains after an error**. Using typed arrays or optimized structures is no substitute for that contract.

**Key takeaway:** returning new values isolates inputs, makes transformations composable, and preserves older versions; mutating caller-owned data can reduce allocations and suits hot processing loops. Choose based on ownership, sharing needs, error policies, and real access patterns, then measure before optimizing with batching, locality, ECS, or SIMD.
