# Partitioning Datasets into Independently Owned Segments

In the **Concurrent Processing** chapter of **Data-Oriented Programming (DOP)**, one way to reduce the risk of data contention is to **partition data into segments where each worker has exclusive write ownership**. Instead of letting multiple threads simultaneously read from and write to a global state array and guarding every operation with locks, we define upfront **who is allowed to write to which region, which data is read-only, and when results are combined**.

For example, consider a simulation system that needs to update the positions of 1,000,000 entities. If the computation step for each entity is independent, the array can be split into index ranges `[0, 250000)`, `[250000, 500000)`, `[500000, 750000)`, and `[750000, 1000000)`. Each worker reads positions and velocities from a shared snapshot, then **writes only the new positions for the range it owns**. Once all workers finish, the system publishes the state for the next tick.

This is an example of **partitioned ownership**. It aligns with DOP's goals: explicit input/output contracts, minimizing shared mutable state, and separating processing algorithms from data representation. It also supports **Data-Oriented Design (DOD)** through contiguous memory layouts, ECS, batch processing, and kernels that can leverage SIMD. However, splitting an array into segments **does not automatically create concurrency safety**; write boundaries, aliases pointing to the same memory, dependencies between elements, synchronization mechanisms, and data lifetimes must still be controlled.

**After this lesson**, you will be able to: identify read/write sets; create non-overlapping partitions; enforce a single write owner per segment; understand the difference between copying, transferring buffer ownership, and sharing a `SharedArrayBuffer`; apply snapshots/double buffering, reduction, and message queues; test for missing or duplicate elements; and evaluate load balancing, false sharing, overhead, and actual performance gains.

## 1. Ownership Is an Access Rule, Not Just a Data Location

**Independent ownership** means that at a specified phase or point in time, each mutable state region has **one entity responsible for writing to it**. Other workers may read immutable state or a published snapshot, but must not arbitrarily modify a segment that does not belong to them.

Suppose a dataset has four partitions:

```text
Dataset of 16 elements:
index:     00 01 02 03 | 04 05 06 07 | 08 09 10 11 | 12 13 14 15
partition:       P0   |       P1    |       P2    |       P3
owner:        Worker 0 |    Worker 1 |    Worker 2 |    Worker 3

Permissions in the compute phase:
  Worker 0: write output[0..4)
  Worker 1: write output[4..8)
  Worker 2: write output[8..12)
  Worker 3: write output[12..16)

Reading input: allowed if input is a stable snapshot.
Reading complete output: only after all workers have finished.
```

**Not sharing write permissions** matters more than how many threads are used. Splitting data into contiguous segments helps locality, but only works when each worker **strictly writes only to its own segment** and no secondary access path mutates another worker's region.

| Component | Can it be shared? | Condition |
|---|---|---|
| Immutable input snapshot | Yes, many workers read | Not modified during the phase; snapshot published safely |
| Partitioned output buffer | Can share backing store | Write ranges do not overlap; read only after barrier |
| Mutable global total counter | Must not be written arbitrarily | Use reduction, locks, or atomics by design |
| Shared cache/Map with mutation | Risky | Must define owner, synchronization mechanism, or sharding |
| Entity ID and component mapping | Can read snapshot | Structural changes must be controlled |
| Logs, DB transactions, shared files | External resources | Requires transaction contracts, idempotency, and ordering |

**Key definition:** *logical* partitioning does not mean workers already have separate memory regions. Two `TypedArray.subarray` views can share the same backing buffer; two distinct objects can hold references to the same child object; two processes can mutate the same database record. Ownership must account for **every write path**, not just variable names.

## 2. Three Common Dataset Partitioning Strategies

### 2.1. By Contiguous Index Range

If the input is an array/typed array and each element has roughly equal processing cost, splitting by half-open intervals `[start, end)` is an intuitive choice:

```text
N = 10, desired workers = 3

P0: [0, 4)  → indices 0,1,2,3
P1: [4, 8)  → indices 4,5,6,7
P2: [8,10)  → indices 8,9
```

Contiguous ranges reduce task-description overhead, favor cache/prefetching, and make it easy to reassemble results into the right positions. With SoA arrays, all columns share **a single index range** to preserve the alignment across fields of the same record.

### 2.2. By Key or Object

If the system continuously receives commands keyed by `accountId`, `customerId`, or `entityId`, a key-based partitioning function can be used:

```text
owner(key) = hash(key) modulo partitionCount

account-17 → P2
account-18 → P0
account-19 → P2
```

As a result, **every update command for the same key** is routed to the same owner. This is useful in the actor model or sharded state. However:

- `hash(key) % P` can distribute unevenly under hot keys;
- changing the partition count can reassign owners for many keys;
- updates involving multiple keys across different owners require a dedicated protocol;
- the chosen hash must be stable within the required scope; do not rely on a randomized hash that changes across runs if routing must be reproducible.

### 2.3. By Chunk/Component in ECS

An archetype-based ECS can store `Position` and `Velocity` in dense chunks. A system can be granted write access to disjoint chunks while reading only the components it declares:

```text
MovementSystem
  READ:  Position, Velocity
  WRITE: NextPosition

Worker A: chunks 0..3
Worker B: chunks 4..7
Worker C: chunks 8..11
```

Structural changes must be avoided while workers are using offsets: adding/removing components can move an entity to another archetype or shift dense array positions. Chunk partitioning is only safe if **mappings/lifetimes are kept stable during the phase**, or structural changes are queued and applied at a synchronization point.

## 3. From Read/Write Sets to Proving No Overlapping Writes

To decide whether two tasks can execute concurrently, write down the **read set** `R` and **write set** `W` of each task.

Two tasks `A` and `B` have no conflicting mutable data accesses if:

\[
W_A\cap W_B=\varnothing,\qquad
W_A\cap R_B=\varnothing,\qquad
W_B\cap R_A=\varnothing
\]

This is a simple sufficient condition for concurrent execution without synchronizing reads/writes in those sets, **provided all memory regions and side effects that could alias have been accounted for**. If both only read an immutable snapshot, the intersection of `R_A` and `R_B` may be non-empty without causing issues.

| System | Reads | Writes | Can run in parallel with |
|---|---|---|---|
| Movement P0 | Input Position/Velocity | NextPosition of P0 | Movement P1 writing P1 |
| Movement P1 | Input Position/Velocity | NextPosition of P1 | Movement P0 writing P0 |
| Damage P0 | Health snapshot | NextHealth of P0 | Damage P1 writing P1 |
| Render | Current Position | Dedicated RenderCommands | Movement writing NextPosition, if reading old snapshot |
| Inventory | Inventory | Current Inventory | Not implicitly parallel with another task also writing Inventory |

Do not simply write "each worker processes a different `i`" and consider it done. For instance, if a kernel computes `next[i]` while also incrementing a global `totalProcessed`, writing logs to a shared buffer, or updating an index `Map` elsewhere: **those side effects also belong to the write set**.

### Tasks Reading Shared Input and Writing Output: Under What Condition?

In the movement example, all workers can read immutable Position/Velocity inputs; each worker writes its own output segment. Independence comes from **disjoint write sets**, not from forbidding every worker from reading another segment's data.

If computing element `i` requires reading element `i-1`, partitions can still be designed safely using an **input snapshot and shared read-only halo region**; Section 10 covers this in detail.

## 4. Creating Non-Overlapping Partitions That Cover All Data

A range-splitting function should explicitly handle `n=0`, more workers than elements, and invalid worker counts.

```ts
type Partition = Readonly<{
  id: number;
  start: number; // Inclusive.
  end: number;   // Exclusive.
}>;

function makePartitions(
  total: number,
  maxWorkers: number
): Partition[] {
  if (!Number.isSafeInteger(total) || total < 0 ||
      !Number.isSafeInteger(maxWorkers) || maxWorkers <= 0) {
    throw new Error("total >= 0 and maxWorkers > 0 required");
  }
  if (total === 0) return [];

  // Do not create empty tasks when there are more workers than elements.
  const workerCount = Math.min(total, maxWorkers);
  const base = Math.floor(total / workerCount);
  const remainder = total % workerCount;
  const parts: Partition[] = [];
  let start = 0;

  for (let id = 0; id < workerCount; id++) {
    const size = base + (id < remainder ? 1 : 0);
    const end = start + size;
    parts.push({ id, start, end });
    start = end;
  }
  if (start !== total) {
    throw new Error("Did not cover all data");
  }
  return parts;
}

console.log(makePartitions(10, 3));
// [0,4), [4,7), [7,10) with sizes 4,3,3.
console.log(makePartitions(0, 4)); // []
console.log(makePartitions(2, 8)); // Two partitions, one item each.
```

When dividing 10 elements across three workers, multiple valid splits exist. The code above **distributes the remainder across the first workers** (`4,3,3`), unlike using a fixed maximum chunk size (`4,4,2`). Both cover all elements without overlapping.

### Partition Invariants

Given the output `P_0, P_1, ..., P_{m-1}`:

1. `P_0.start = 0` when `total > 0`.
2. `P_j.end = P_{j+1}.start` for every adjacent pair.
3. `0 <= P_j.start < P_j.end <= total`.
4. The sum of all partition sizes equals `total`.
5. Each index `i` belongs to **exactly one** partition.

Choosing **half-open intervals** reduces off-by-one errors: a partition's element count is always `end - start`. This is a small data contract, but a highly valuable one when dispatching work to multiple workers.

## 5. Kernel Example: Reading a Snapshot, Writing Only Owned Segments

We simulate a position-update step using the formula:

\[
\text{nextX}[i]=x[i]+v_x[i]\cdot dt,\qquad
\text{nextY}[i]=y[i]+v_y[i]\cdot dt
\]

Every calculation at element `i` depends only on the data **of that exact element in the current snapshot**, making it easy to partition.

```ts
type MotionInput = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

type MotionOutput = Readonly<{
  nextX: Float64Array;
  nextY: Float64Array;
}>;

function validateMotion(
  data: MotionInput,
  dt: number
): void {
  const n = data.x.length;
  if (data.y.length !== n ||
      data.vx.length !== n ||
      data.vy.length !== n) {
    throw new Error("Columns do not have the same length");
  }
  if (!Number.isFinite(dt) || dt < 0 || dt > 1) {
    throw new Error("dt must be finite in [0,1]");
  }
}

// Must only be called after caller has validated data and write ownership.
function advanceOwnedRange(
  input: MotionInput,
  output: MotionOutput,
  part: Partition,
  dt: number
): void {
  for (let i = part.start; i < part.end; i++) {
    const nextX = input.x[i] + input.vx[i] * dt;
    const nextY = input.y[i] + input.vy[i] * dt;
    if (!Number.isFinite(nextX) || !Number.isFinite(nextY)) {
      throw new Error("Motion result is not finite");
    }
    output.nextX[i] = nextX;
    output.nextY[i] = nextY;
  }
}

function advancePartitioned(
  input: MotionInput,
  dt: number,
  workers: number
): MotionOutput {
  validateMotion(input, dt);
  const output: MotionOutput = {
    nextX: new Float64Array(input.x.length),
    nextY: new Float64Array(input.x.length),
  };
  const parts = makePartitions(input.x.length, workers);
  for (const part of parts) {
    advanceOwnedRange(input, output, part, dt);
  }
  return output;
}
```

**Important note:** the `for (const part of parts)` loop here executes **sequentially**. It demonstrates how to establish write ownership and test the algorithm before moving to multiple workers. **Partitioning does not automatically mean the CPU is executing in parallel.** When replacing the runner with real workers, the input/output contract and partitions can remain unchanged.

### Testing with a Snapshot

```ts
const motion: MotionInput = {
  x: Float64Array.from([0, 10, 20, 30, 40]),
  y: Float64Array.from([5, 6, 7, 8, 9]),
  vx: Float64Array.from([2, 2, -2, 0, 4]),
  vy: Float64Array.from([0, -2, 2, 4, 0]),
};

const result = advancePartitioned(motion, 0.5, 3);
console.log(Array.from(result.nextX)); // [1,11,19,30,42]
console.log(Array.from(result.nextY)); // [5,5,8,10,9]
```

Because each element is processed independently, changing how partitions are split does not alter the order of operations within each element. With `Float64Array` and this small sample input, results can be compared for exact equality. Reduction kernels, on the other hand, can change floating-point addition order; Section 11 clarifies this distinction.

**Limitation of this example:** TypeScript's `Readonly` on object properties does not prevent mutating typed array elements at runtime. Callers must enforce ownership rules; with real multi-worker execution, separate buffers or explicitly designed shared-memory/synchronization mechanisms are required.

## 6. Ownership Invariants Must Live Alongside the Data

A safe partitioned design must answer at least six questions:

1. **Who allocates the data region?** The caller, the worker, or a buffer pool?
2. **Who is allowed to read?** All workers, only the owning worker, or consumers after completion?
3. **Who is allowed to write?** A single worker during the compute phase, or a specific lock/atomic protocol?
4. **When is write ownership transferred?** Upon task dispatch, on worker ACK, or upon result commit?
5. **When can results be read?** After `Promise.all`, a barrier, or a guaranteed completion message?
6. **What happens if a worker fails or is cancelled?** Is there a snapshot to retry, rollback, or verify no partial writes occurred?

In particular, **partition indices are not a sandbox mechanism**. A worker that receives a `Float64Array` view over `[start,end)` while still holding a reference to the backing buffer or original array can intentionally or accidentally write outside that range. Access discipline is enforced by architecture and object access control.

### Ownership Across Phases

```mermaid
flowchart TD
    A["Prepare input snapshot"] --> B["Partition data"]
    B --> C["Assign each partition to an owner"]
    C --> D["Worker writes only its assigned range"]
    D --> E["Barrier: wait for all to finish"]
    E --> F["Validate, combine, and publish output"]
    F --> G["Start next phase/tick"]
```

When using `SharedArrayBuffer`, **publishing** requires real synchronization and data-race-free design—not just a promise in a comment. When transferring `ArrayBuffer` ownership, the sender is detached from the transferred buffer, preventing one class of concurrent writes, but the system must still manage data held in other objects or outside the worker.

## 7. Differences Between Copy, Transfer, and Shared Memory

In JavaScript/Node.js, there are three common ways to pass data between workers that must be distinguished:

| Mechanism | What happens? | Write permissions and lifetime |
|---|---|---|
| **Structured clone** of regular data | Creates an appropriate copy for supported types | Each side has its own copy; clone cost depends on data size |
| **Transfer `ArrayBuffer`** | Transfers backing-buffer ownership to receiver; sender is detached | Sender's access paths to the old buffer are no longer valid for transferred contents |
| **Shared `SharedArrayBuffer`** | Workers can hold views into the same shared memory | No detach; write sets must be controlled and synchronized as needed |

Example with views:

```ts
const original = Float64Array.from([10, 20, 30, 40]);
const left = original.subarray(0, 2);
const right = original.subarray(2, 4);

left[0] = 99;
console.log(original[0]); // 99: subarray does not copy.

const independent = original.slice(0, 2);
independent[0] = 123;
console.log(original[0]); // Still 99: slice copied the data.
```

`left` and `right` in the example cover **non-overlapping element ranges**, yet both reference the **same underlying ArrayBuffer**. Do not pass `left.buffer` in a transfer list assuming only the first two elements are transferred: `left.buffer` is the backing buffer for **all of original**, and transferring it will detach `original`/`right` on the sender. To transfer an independent partition, **copy the exact slice first**, then transfer its own buffer.

`SharedArrayBuffer` also carries environment support and security requirements (especially in browsers); do not assume this API is available in every runtime. It is **not placed in a transfer list** like a regular `ArrayBuffer`; it is shared.

## 8. Parallel Execution Example with Node.js Worker Threads

The following snippet is a **runnable Node.js ESM JavaScript** example demonstrating ownership transfer. You can save it as `partition-workers.mjs` and run `node partition-workers.mjs` in an environment supporting `worker_threads`. This is **illustrative code**, not a request to create a file in this lesson.

Each worker receives **an independent copy of a chunk** via transfer, doubles the values, and transfers the result buffer back to the main thread. The main thread reassembles results by `start` only after all workers finish.

```js
import {
  Worker,
  isMainThread,
  parentPort,
  workerData,
} from "node:worker_threads";

if (!isMainThread) {
  const { start, buffer } = workerData;
  const numbers = new Float64Array(buffer);

  // Worker owns the transferred buffer.
  for (let i = 0; i < numbers.length; i++) {
    numbers[i] *= 2;
  }

  // Transfer buffer back to main; worker no longer uses it.
  parentPort.postMessage(
    { start, buffer },
    [buffer]
  );
} else {
  function runChunk(source, start, end) {
    // slice creates a separate buffer. Do not transfer source.buffer!
    const ownedChunk = source.slice(start, end);
    const ownedBuffer = ownedChunk.buffer;

    return new Promise((resolve, reject) => {
      const worker = new Worker(new URL(import.meta.url), {
        workerData: { start, buffer: ownedBuffer },
        transferList: [ownedBuffer],
      });

      let received = false;
      worker.once("message", (message) => {
        received = true;
        resolve({
          start: message.start,
          values: new Float64Array(message.buffer),
        });
      });
      worker.once("error", reject);
      worker.once("exit", (code) => {
        if (!received) {
          reject(new Error("Worker exited before result: " + code));
        }
      });
    });
  }

  const source = Float64Array.from([1,2,3,4,5,6,7,8]);
  const chunkSize = Math.ceil(source.length / 3);
  const tasks = [];

  for (let start = 0; start < source.length; start += chunkSize) {
    const end = Math.min(start + chunkSize, source.length);
    tasks.push(runChunk(source, start, end));
  }

  const completed = await Promise.all(tasks);
  const output = new Float64Array(source.length);
  for (const part of completed) {
    output.set(part.values, part.start);
  }

  console.log(Array.from(output));
  // [2, 4, 6, 8, 10, 12, 14, 16]
  console.log(Array.from(source));
  // Source remains [1,2,3,4,5,6,7,8]
}
```

### Why Does This Code Limit Contention?

- `source` on main is not transferred, so the original data remains intact.
- `slice(start,end)` allocates a **dedicated backing buffer per task**.
- `transferList` moves that buffer to the worker and revokes valid access to the old contents on the sender.
- Each worker processes in place on **the buffer it owns**, without touching any other worker's buffer.
- Results return to main paired with `start` to reassemble at the right offset, independent of worker completion order.
- Main publishes `output` only after `Promise.all`.

**Trade-offs:** copying chunks, spawning workers, message passing, and transferring buffers all have cost. For eight numbers in this example, parallel execution is almost certainly slower than a sequential loop; the goal is demonstrating ownership safety. In real applications, consider a **worker pool** and datasets large enough to amortize overhead. Buffer transfer reduces copying at the **handoff stage**, though the example **still copies the source once via `slice`**.

**Error-handling limitations:** the example rejects the Promise when a worker errors or exits before sending a result, but lacks timeouts, cancellation, retry logic, and full resource cleanup when one worker in a group fails. These must be designed for production deployments.

## 9. SharedArrayBuffer: Disjoint Write Ranges, Not Physical Isolation

When workers share a `SharedArrayBuffer`, each worker can hold a view into the same memory region. You can assign **non-overlapping output ranges** to each worker, but **no automatic hardware or language boundary stops** out-of-range writes if a worker keeps access to the entire buffer.

```js
// Illustration for environments supporting SharedArrayBuffer.
const n = 1000;
const shared = new SharedArrayBuffer(
  Float64Array.BYTES_PER_ELEMENT * n
);
const output = new Float64Array(shared);

// Logical description of two write regions:
// Worker A only writes output[0..500)
// Worker B only writes output[500..1000)
// Main does not read output until the completion barrier.
```

Non-overlapping output partitions ensure no two workers write to **the same element** during this phase. Still, you must check:

1. **Can the input source be mutated while workers read it?** If so, output may mix values from multiple points in time.
2. **Does a worker retain a view beyond the phase?** It could write after main has published or reused the buffer.
3. **Is any other global variable being mutated?** Counters, indices, queues, or error states can introduce races.
4. **Does the barrier truly signal completion of all workers?** Partial results must not be read as if complete.
5. **Which values require atomic operations?** If multiple workers mutate the same variable, disjoint partitioning is no longer enough.

### Shared Counters and Atomics

Incrementing `counter++` on shared memory does not automatically become an atomic increment. If multiple workers add to **a `SharedArrayBuffer`-backed `Int32Array`**, use `Atomics.add` for the supported counter type:

```js
const counterBuffer = new SharedArrayBuffer(
  Int32Array.BYTES_PER_ELEMENT
);
const counters = new Int32Array(counterBuffer);

// Can be called from multiple workers on the same shared buffer:
Atomics.add(counters, 0, 1);

// Read a counter value atomically:
const seen = Atomics.load(counters, 0);
```

`Atomics.add` ensures atomicity of the addition itself on supported elements. It **does not** make multi-step operations in a transaction atomic, does not prevent `Int32` overflow, and does not replace ownership rules for data buffers. `Atomics` functions cannot be used on `Float64Array` as general floating-point operations.

If you only need to count elements processed by each worker, a simpler approach is letting each worker track a **localCount**, and having main sum those counts once at the combine point. This avoids contention on a single shared counter.

## 10. Cross-Partition Dependencies: Halos and Shared Read Snapshots

Not every algorithm only needs data from element `i` itself. A 1D filter, for instance, may require:

\[
\text{next}[i] =
\frac{\text{current}[i-1]+\text{current}[i]+\text{current}[i+1]}{3}
\]

For elements at **partition boundaries**, a worker must read one or two elements belonging to an adjacent partition. The common pattern is a **halo/ghost region**: the worker reads an extended neighborhood from the source snapshot while **still writing only to the core region it owns**.

```text
Input snapshot:
index:     0 1 2 3 | 4 5 6 7 | 8 9 10 11
core P0:  [0..4)
core P1:           [4..8)
core P2:                     [8..12)

Worker P1:
  WRITE next[4..8)
  READ current[3..9)  (includes halo indices 3 and 8)
```

If a worker writes directly into `current` while another worker still uses it as input, results depend on scheduling order. Therefore **double buffering** is very effective:

```text
Tick t:
  current = immutable snapshot
  next    = partitioned output buffer

Workers 0..P:
  READ current (including halo as needed)
  WRITE next (core region only)

Barrier: all workers finish
  current ↔ next
Tick t+1 begins
```

### TypeScript Illustration of Neighbor Updates

```ts
function averageNeighborsOwned(
  current: Float64Array,
  next: Float64Array,
  part: Partition
): void {
  const n = current.length;
  if (next.length !== n) {
    throw new Error("Both buffers must have the same length");
  }
  if (part.start < 0 || part.end > n ||
      part.start > part.end) {
    throw new Error("Invalid partition");
  }

  for (let i = part.start; i < part.end; i++) {
    // Boundary contract: use the boundary element itself when
    // there is no neighbor outside the array.
    const left = current[i === 0 ? 0 : i - 1];
    const center = current[i];
    const right = current[i === n - 1 ? n - 1 : i + 1];
    next[i] = (left + center + right) / 3;
  }
}

function stepStencil(
  current: Float64Array,
  workers: number
): Float64Array {
  const next = new Float64Array(current.length);
  for (const part of makePartitions(current.length, workers)) {
    averageNeighborsOwned(current, next, part);
  }
  return next;
}

console.log(Array.from(stepStencil(
  Float64Array.from([3, 6, 9, 12]), 2
)));
// [4, 6, 9, 11]
```

With `current = [3,6,9,12]`, the boundary rule uses `[3,3,6]` for the first element and `[9,12,12]` for the last element. The kernel may read inputs outside its core, while write permission remains strictly bounded to `next[part.start..part.end)`.

**Critical requirement:** for single-worker and multi-worker results to match, every worker must compute over **the exact same input snapshot**. This clearly illustrates **separating read permissions from write permissions**: read access can be wide, while write access must have explicit owners.

## 11. Combining Results: Reduction and Arithmetic Order

When multiple workers compute subtotals over partitions, **reduction** can combine them:

```ts
function sumPart(
  values: Float64Array,
  part: Partition
): number {
  let sum = 0;
  for (let i = part.start; i < part.end; i++) {
    sum += values[i];
  }
  return sum;
}

function sumPartitioned(
  values: Float64Array,
  workers: number
): number {
  const partials = makePartitions(values.length, workers)
    .map((part) => ({
      id: part.id,
      value: sumPart(values, part),
    }));

  // Combine by id so the result does not depend on worker
  // completion order in a parallel implementation.
  partials.sort((a, b) => a.id - b.id);
  let result = 0;
  for (const item of partials) result += item.value;
  return result;
}
```

Each worker writes only **its own subtotal**. Main combines the partials after all workers complete, avoiding concurrent increments to `globalSum`.

### Be Careful with Operation Associativity

For small, non-overflowing integers, summing subtotals is straightforward. For **floating-point** numbers, addition is not strictly associative:

\[
(a+b)+c\ \ne\ a+(b+c)
\]

For example, very large and very small numbers can round differently when addition order changes. Therefore:

- If **bit-for-bit reproducibility** is required, fix the partitioning scheme and reduction order, or use an arithmetic algorithm with explicit rules.
- If small error is acceptable, specify the tolerance and test on realistic data distributions.
- Do not dismiss small order-dependent differences if the data involves currency or scientific quantities requiring strict exactness.
- `BigInt` supports large integers but cannot be mixed directly with `number`; serialization also requires explicit rules.

More complex reductions such as histograms, top-K, or state merges also require defining an **identity element**, merge semantics, and idempotency on retry.

## 12. Key-Based Sharding: Related Data Must Reach the Right Owner

Index-based splitting works well for array computations. However, applications often receive updates keyed by identity:

```text
Command:
  Debit(account-A, 100)
  Credit(account-B, 100)

Owner(account-A) = Worker 1
Owner(account-B) = Worker 3
```

If each worker owns the state for a group of accounts, mutations across **two different owners** do not automatically form an atomic transaction. An operation spanning multiple partitions needs an explicit contract: transaction coordination, intermediate states/compensation, or redesigned boundaries so entities requiring atomic updates share an owner when feasible.

### Benefits of Key Partitioning

- All commands for a given key are processed sequentially by one owner.
- Datasets can stay co-located with the relevant kernel, reducing contention.
- Scaling by adding workers is possible when key distribution is favorable.
- It is straightforward to designate **the authority deciding record versions**.

### Costs and Risks

- **Hot keys:** an account or entity receiving disproportionate updates turns its owner into a bottleneck.
- **Cross-partition operations:** require coordination protocols rather than invoking two independent functions and assuming consistency.
- **Rebalancing:** migrating a key from an old owner to a new owner requires a handoff point, versioning, and handling late messages.
- **Idempotency:** retries or redelivered messages must not cause unintended duplicate effects.
- **Ordering:** does the queue guarantee per-key ordering or partition-wide ordering? This must be specified explicitly.

Key partitioning is **a technique for reducing shared mutable state**, not a replacement for transactions or business consistency.

## 13. Rebalancing and Ownership Transfer

When the system scales workers up/down or a partition becomes overloaded, **transferring ownership** may be necessary. This process is more involved than changing a hash function:

```mermaid
flowchart TD
    A["Old owner is processing partition"] --> B["Pause new writes or mark epoch"]
    B --> C["Drain commands before handoff point"]
    C --> D["Transfer snapshot + version + required state"]
    D --> E["New owner confirms readiness"]
    E --> F["Switch routing for new commands"]
    F --> G["Handle late commands by epoch/version"]
```

An implementation may use a log/stream to catch up on changes that occurred during handoff. Regardless of the workflow chosen, ensure:

1. **No two owners accept writes** to the same state at the same logical time.
2. Accepted but unprocessed commands are not dropped.
3. Stale messages carrying an old epoch/version are not erroneously applied by the new owner.
4. If the transfer fails, there is a way to determine the authoritative owner and recover.

One technique is attaching a **partition epoch** or lease to ownership. When the epoch advances, commands from the previous owner are rejected by rule. **This is only a design outline**; real distributed systems require protocols suited to their consistency guarantees and failure modes.

## 14. Load Balancing: Equal Element Counts Do Not Guarantee Equal Work

If each element requires roughly the same number of operations, splitting into equal contiguous ranges makes sense. However, workloads can have variable costs:

| Work distribution | Problem | Consideration |
|---|---|---|
| Roughly equal cost per element | Low imbalance | Static equal partitions |
| Some elements are much heavier | Worker with heavy elements finishes late | Split into more chunks than workers |
| A few hot keys | Hot-key owner becomes bottleneck | Optimize hot-key path; adjust partition strategy if domain allows |
| Unpredictable work duration | Fixed ranges balance poorly | Task queue / work stealing with explicit ownership |
| Kernel requires a large halo | Increases redundant reads/data exchange | Choose chunks large enough to amortize halo overhead |
| Continuous updates change topology | Partitions must be rebuilt repeatedly | Schedule by epoch/tick |

### Work Stealing Does Not Mean Two Workers Write the Same Region

**Work stealing** usually means an idle worker claims an **unclaimed task** from another worker's queue. Once claimed, **write ownership for the region tied to that task transfers exclusively**. It must never mean a second worker starts processing a chunk that the first worker is already halfway through writing.

For element-independent problems, 1,000,000 elements can be split into 1,000 chunks, letting 8 workers pull chunks from a queue. Each chunk is assigned to only one worker at a time; results carry `chunkId`/`start` for later assembly. This can balance load better than 8 static chunks, at the expense of higher coordination overhead.

When a task times out or a worker dies, you must know whether it **already committed**. Otherwise, replaying the task can overwrite output or duplicate side effects. Kernels writing to an unpublished result region are easier to retry because old outputs were never committed; external transactions require idempotency/transactions.

## 15. False Sharing: Disjoint Logical Write Regions Can Still Contend on a Cache Line

Two workers can write to two **different elements** that happen to reside on the **same cache line**. Cache coherence protocols may bounce the line back and forth between cores; this is **false sharing**.

```text
Illustrative cache line:
+------------------+------------------+
| worker A counter | worker B counter |
+------------------+------------------+

A and B write two distinct logical variables,
but both reside in the same cache line.
```

Partitioning by contiguous index ranges usually avoids this **for most elements inside each region**, yet **partition boundaries** can still straddle a cache line. If multiple workers repeatedly update adjacent counters, false sharing can be far more noticeable than in a kernel that writes each element only once.

Options to measure:

- Place per-worker counters on separate cache lines if profiling actually reveals contention.
- Keep subtotals in registers or worker-private storage, reducing shared-memory writes.
- Align chunk boundaries where layout and hardware permit.
- Use post-completion reduction instead of updating a global counter.

**Warning:** padding every data structure increases memory footprint, harms spatial locality, and reduces effective bandwidth. Do not assume false sharing is the culprit merely because multiple threads exist. Use profilers/hardware counters and benchmarks on target hardware to verify.

## 16. Phased Synchronization and Double Buffering

For independent systems, a **barrier** rule prevents consumers from reading output when only some partitions are finished:

```text
Phase 1: Receive input snapshot version = t
  Worker 0 processes P0
  Worker 1 processes P1
  Worker 2 processes P2

Barrier: all workers finish and report status

Phase 2: Validate results → publish version = t+1

Phase 3: Systems read the new version
```

If a worker fails during Phase 1, the system must choose a policy:

- **Fail whole batch:** do not publish output; retry from the stable snapshot.
- **Retry a single partition:** only if the task is idempotent and the partition output can be safely overwritten before commit.
- **Return partial results:** only if the business contract allows partial results and consumers know which parts remain incomplete.

### Double Buffering

In simulations, using two buffers `current` and `next` keeps the contract crystal clear:

1. All workers read `current` for tick `t`.
2. Worker `i` writes only the portion of `next` it owns.
3. Barrier and validate results.
4. Swap the `current` and `next` references; zero copying if ownership allows.
5. Tick `t+1` starts only after the new snapshot is published.

Once swapped, the buffer becoming `next` will be **overwritten on the next tick**; no external code may retain an old view if the application promised immutability. If historical snapshots are needed, copy, reference-count, use copy-on-write, or establish a dedicated lifetime protocol.

**Principle:** atomicity of publishing results is separate from each worker safely writing a region. Never announce "the entire tick is complete" when only some partitions finished.

## 17. Queues, Backpressure, and Resource Bounds

Even when data is partitioned properly, the system can overload if producers enqueue tasks faster than workers process them:

```text
Producer → queue → Worker pool → result queue → Consumer
             ^                          |
             |-------- backpressure ----|
```

An **unbounded** queue can balloon RAM usage, retain thousands of stale snapshots, or spike waiting latency. Therefore, define:

- **Maximum pending and active tasks.**
- **Batch/chunk capacity** and the total buffer memory allowed in flight concurrently.
- **Full-queue policy:** wait, throttle producer, reject, coalesce, or drop per domain rules.
- **Cancellation:** do cancelled requests stop workers, and when can buffers be reclaimed?
- **Deadlines:** is the result of a stale snapshot still meaningful?
- **Ordering:** must ordering hold globally, per partition, or per key?
- **Retries:** failed tasks must carry IDs and idempotency/commit rules.

For data pipelines and ECS, batch processing often reduces coordination overhead and improves locality. However, overly large batches increase how long a single task occupies a worker, hurting fairness, tail latency, and cancellation responsiveness. Batch size and queue depth must be tuned against real workloads.

## 18. Performance Model: Parallel Does Not Mean N-Times Faster

An approximate model for total execution time:

\[
T_P \approx T_{\mathrm{prepare}}
 + T_{\mathrm{partition}}
 + \max_j T_{\mathrm{work},j}
 + T_{\mathrm{sync}}
 + T_{\mathrm{combine}}
\]

Here `T_work,j` is the completion time of worker `j`. The model highlights that **the slowest worker dictates the compute phase duration**, and preparation/dispatch/combine costs can be substantial.

If the sequential portion accounts for fraction `s`, Amdahl's Law bounds the ideal speedup with `P` workers as:

\[
S(P) \le \frac{1}{s + (1-s)/P}
\]

For example, if `s = 0.2` and `P = 4`:

\[
S(4) \le \frac{1}{0.2 + 0.8/4} = 2.5
\]

This is a simplified model that **excludes** overhead, contention, memory bandwidth, and load imbalance. Real-world results may be lower—or even **slower than a single thread**.

### Memory Bandwidth Is a Shared Resource

Suppose we scan one million `Float64Array` numbers; the raw payload to read is roughly **8,000,000 bytes (~7.63 MiB)**. Splitting across four workers **does not eliminate total bytes read**. If each worker processes a quarter, each handles about 2,000,000 bytes, but all workers still share RAM/cache bandwidth and the memory controller.

If buffers are also copied before sending to workers or full outputs are written back, actual bytes transferred increase further. For bandwidth-bound workloads, adding cores beyond a threshold may yield zero throughput gain.

### NUMA and Data Placement

On multi-NUMA-node machines, a worker accessing memory allocated on a remote node can experience different latency/bandwidth than local access. Pinning threads and placing data locally can help some workloads, though it adds complexity. **Do not assume NUMA-aware partitioning is required from theory alone** unless measurements on the target environment show it is a bottleneck.

## 19. Benchmarking Properly to Compare Ownership Strategies

To know whether partitioning improves performance, compare **the exact same task** with identical inputs, identical outputs, and identical memory limits.

| Measurement | What to observe |
|---|---|
| **Sequential baseline** | Time for one worker to process the entire dataset |
| **Partitioned sequential** | Chunk-splitting/reassembly overhead before parallelizing |
| **Actual parallel** | Startup, queuing, transfer/clone/shared memory, worker execution, barrier |
| **Batch size** | Chunks of 1K, 10K, 100K, or workload-specific sizes |
| **Worker count** | 1, 2, 4, 8... based on cores and memory limits |
| **Density/skew** | Uniform elements, hot keys, variable-cost chunks |
| **Tail latency** | p50/p95/p99, queue wait latency, and worker failures |
| **Memory and GC** | Peak RAM, copies, allocations, retained buffers |
| **Correctness** | Equivalence to baseline across various partition counts |
| **Concurrency** | Races, double writes, stale snapshots, false sharing, idempotency |

A worker test can have a **fast kernel** yet slow end-to-end time due to thread startup and chunk copying. Always clarify whether you are measuring **kernel-only** or **end-to-end**, and for end-to-end include prepare → dispatch → compute → merge → publish.

### Measure Across Multiple Sizes

```text
N:             100      10,000     1,000,000     10,000,000
1 worker:      measure  measure    measure       measure
2 workers:     measure  measure    measure       measure
4 workers:     measure  measure    measure       measure
8 workers:     measure  measure    measure       measure
Peak memory:   measure  measure    measure       measure
Correctness:   PASS/FAIL for every configuration
```

Never fill in predicted numbers in place of actual measurements. Speed varies by dataset size, data distribution, runtime/JIT, GC, scheduler, turbo/throttling, and hardware. Benchmarks must be repeatable; never claim "4 workers are 4x faster" without supporting measurements.

## 20. Testing Invariants and Handling Concurrency Errors

Partition-access bugs are often hard to reproduce because they depend on scheduling. Therefore, **design invariants that can be tested** even when running sequentially:

### Checking Coverage and No Duplicates

```ts
function assertPartitionCoverage(
  total: number,
  parts: ReadonlyArray<Partition>
): void {
  const visits = new Uint8Array(total);

  for (const part of parts) {
    if (part.start < 0 ||
        part.end > total ||
        part.start >= part.end) {
      throw new Error("Invalid partition range");
    }
    for (let i = part.start; i < part.end; i++) {
      if (visits[i] !== 0) {
        throw new Error("Element assigned twice");
      }
      visits[i] = 1;
    }
  }

  for (let i = 0; i < total; i++) {
    if (visits[i] !== 1) {
      throw new Error("Missing element to process");
    }
  }
}

for (let n = 0; n <= 100; n++) {
  for (let p = 1; p <= 12; p++) {
    assertPartitionCoverage(n, makePartitions(n, p));
  }
}
```

This test proves the partition structure neither drops nor overlaps indices for all tested sizes. It **does not prove real workers obey write boundaries**: integration, stress, and concurrency tests are still needed.

### Additional Test Cases

| Test case | What to verify |
|---|---|
| `n=0`, `n < workers` | No invalid tasks created, no division by zero |
| N not divisible by P | Remainder assigned exactly once |
| Out-of-order worker completion | Results merged by partition ID/range, not completion time |
| Mid-run worker failure | Incomplete output is not published |
| Partition retry | No duplicate side effects and no writes to stale snapshots |
| Halo at chunk boundary | Matches single-worker output on the same snapshot |
| In-place versus double buffer | Catches differences caused by cross-element dependencies |
| `subarray` and transfer | Does not accidentally transfer/detach entire backing buffer |
| Shared counter | Uses atomics or reduction; no lost increments |
| ECS structural change | Entities/offsets are not misread after compact/move |
| Key-based rebalance | No two owners commit concurrently and no commands are lost |
| Cancellation | Buffers are reused only after workers have truly stopped |

**Stress tests do not replace sound design.** A data race may stay hidden across millions of runs on one machine yet trigger on another. Design ownership, synchronization, and memory ordering first, then use tests to verify those invariants.

## 21. Common Pitfalls

**"Splitting an array into four segments means it is already parallel."** No. Workers/threads must actually run concurrently in a supporting runtime; code iterating over partitions sequentially is still sequential.

**"Two non-overlapping `subarray` views mean two independent buffers."** No. They can share the same backing `ArrayBuffer`; ownership is an access contract, not a physical copy.

**"Transferring `view.buffer` only transfers the elements in the view."** No. `view.buffer` may back the entire array; transferring it strips the sender's access to that whole backing store.

**"If workers write to different indices, there cannot be a race."** Not sufficient. There may be shared counters, maps, side effects, or a mutating source; check full read/write sets.

**"All related data can only be read by a single worker."** No. **Immutable** data can be shared for reading; multiple workers only need independence on writes.

**"An immutable snapshot is just a mutable array everyone promises not to modify."** Promises must be enforced via ownership, APIs, buffer transfer, or synchronization; TypeScript's `Readonly` does not freeze typed arrays at runtime.

**"Atomic counters solve all races."** No. Atomics apply to supported operations and data types; multi-field transactions still need dedicated designs.

**"Work stealing lets a worker grab a chunk currently being processed by another worker."** No. It is only safe when the task has not been claimed or ownership is transferred cleanly under control.

**"Adding workers scales throughput linearly."** No. Coordination overhead, skew, bandwidth, NUMA, and sequential portions cap speedup.

**"Partitioning by entity ID means multi-ID commands are automatically consistent."** No. Cross-partition transactions must be handled explicitly.

**"Once a kernel is half-written, consumers can treat it as the full batch result."** Only if the contract explicitly supports partial results and marks completed segments; never mispublish an unsynchronized snapshot.

**"Two parallel reductions always produce identical floating-point results to sequential execution."** No. Different summation orders change rounding; define accuracy and reproducibility contracts explicitly.

## 22. Exercises and Practical Scenarios

### Scenario A — Updating Positions of One Million Entities

A game has 1,000,000 entities, where each entity updates `x/y` solely from its own `x/y/vx/vy`. How would you partition data ownership across four workers?

> **Hint:** Split into non-overlapping half-open ranges; each worker reads the snapshot and writes only `nextX/nextY` for its range. Use a barrier before swapping buffers. Test cases where N is not divisible by P and where a worker fails.

### Scenario B — Stencil Filtering with Neighbors

A smoothing filter reads `current[i-1]` and `current[i+1]`. The worker handling `[100,200)` needs to read `current[99]` and `current[200]`. Does this violate ownership?

> **Hint:** No, provided `current` is an immutable snapshot and the worker only **writes** `next[100..200)`. That is a halo read. A violation occurs if a worker mutates inputs that neighbors are using or writes outside its core.

### Scenario C — Two Accounts on Two Shards

An application transfers funds from account A on shard 1 to B on shard 3. The team wants to run debit and credit concurrently since each shard has its own owner. Is that safe enough?

> **Hint:** Not yet. Separate owners prevent concurrent overwrites on each individual account, but do not make the transfer atomic. You need a transaction/coordinator or a suitable distributed domain contract, plus idempotency and failure recovery.

### Scenario D — Shared Counter Losing Updates

Eight workers process eight distinct segments and concurrently execute `counter[0]++` on a shared buffer. The final count is smaller than the total element count. How do you fix this?

> **Hint:** Avoid plain increments on shared state. Compute `localCount` and reduce on main, or use `Atomics.add` on a supported integer typed array when a shared counter is truly required. Measure contention.

### Scenario E — Slow Worker Due to Skewed Data

Across eight partitions with equal entity counts, one partition contains many complex AI entities, forcing the other workers to wait at the barrier. What can you do?

> **Hint:** Split into more chunks than workers, use a task queue/work stealing with exclusive write ownership, or weight chunks by estimated cost. Never assign the same in-progress chunk to two workers simultaneously.

### Scenario F — Passing `subarray.buffer` to a Worker

Main has a 1,000,000-element `Float64Array`, creates `subarray(0, 1000)`, and transfers `subarray.buffer`. Afterward, main accesses `source` and finds the buffer detached. Why?

> **Hint:** `subarray` is a view sharing the backing store; `.buffer` is the entire buffer. Copy the exact chunk using `slice` before transferring, or redesign ownership/controlled shared memory.

### Scenario G — Cancellation Mid-Write

A worker is writing `next` for partition P2 when the request is cancelled. Main wants to immediately reuse the buffer for a new request. Is this safe?

> **Hint:** No, if the worker might still be writing. Cancel and wait for the worker to confirm stopping, or allocate a new buffer generation; only reclaim memory once ownership has truly returned.

### Scenario H — More Workers Runs Slower

A loop scanning a typed array runs fast on one worker; eight workers run slower despite a multi-core CPU. What could be the cause?

> **Hint:** Dataset too small, expensive worker startup/clone/transfer, saturated memory bandwidth, false sharing, overly small chunks, or scheduler overhead. Measure worker startup, kernel-only, and end-to-end across sizes.

## 23. Implementation Checklist for Independently Owned Partitions

1. **Identify what must mutate:** read/write sets of each system, including every side effect.
2. **Choose the right partition axis:** index ranges, business keys, ECS chunks, or independent tasks.
3. **Define owners:** who can write each region, in which phase, and when ownership transfers?
4. **Verify partition integrity:** no overlaps, no gaps, valid half-open intervals.
5. **Publish read snapshots:** inputs are not mutated while workers read; halos use the same version.
6. **Choose memory mechanism:** copy, transfer, or shared; understand exact buffer/view lifetimes.
7. **Define outputs:** where each worker writes, how results merge, and output versioning.
8. **Enforce barriers:** do not read or swap outputs until all required workers finish.
9. **Handle cross-partition data:** halo reads, cross-key transactions, reductions, and ordering.
10. **Control structural changes:** ECS components/offsets and indices do not shift mid-phase unless allowed.
11. **Design failure and cancellation:** partial outputs, retries, idempotency, timeouts, buffer reclamation.
12. **Bound queues and batches:** backpressure, memory budgets, and inter-task latency.
13. **Check false sharing and load balance:** optimize only when profiling confirms a bottleneck.
14. **Benchmark with a baseline:** include partitioning, transfer/copy, execution, sync, and combine.
15. **Keep APIs explicit:** offset, thread, and storage details should not leak unnecessarily into domain logic.

## Conclusion

**Partitioning a dataset into independently owned segments** turns a hard-to-reason concurrent problem into operations with **clear read/write scopes**. Each partition can be processed as a task that consumes a snapshot, writes strictly to its assigned output range, and publishes after a synchronization point. For contiguous data and independent kernels, this pairs naturally with SoA, ECS, batching, and multi-core execution when workloads are large enough.

Still, **ownership is a contract that must be enforced**, not an automatic property of a sliced array. `subarray` views can share backing buffers; shared counters still race; halos require snapshots; failed workers require rollback/retry; cross-partition operations need synchronization or dedicated protocols. Always measure task dispatch, copy/transfer, load balancing, bandwidth, and sequential work instead of assuming more workers mean faster execution. In DOP, explicit data representation and ownership make mutable state easy to reason about; in DOD, layout and scheduling matched to access patterns optimize where it actually matters. **A strong result is a system that is both correct and maintainable, with proven performance on real workloads.**
