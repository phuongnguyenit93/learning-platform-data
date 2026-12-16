# Buffer Reuse Under Explicit Ownership Scopes

## Lesson Objectives

A batch data-processing application can allocate thousands of temporary arrays every second: input-reading arrays, normalization arrays, computation buffers, intermediate result regions, and buffers passed to the next stage. Those arrays may live only a few milliseconds yet still generate **allocation, initialization, garbage collection, or memory management** work. *Buffer reuse* can reduce part of that overhead.

However, if a memory region is reused while the previous task is still reading from it, the results will be corrupted. If a buffer is returned to a pool while a `subarray()` or direct reference is still held, the next task may accidentally read another task's data. If a pool retains too many buffers, the system saves no memory and merely shifts from **short-lived allocations** to **long-lived retained memory**.

In the **Memory Management** chapter of **Data Oriented Programming**, this technique rests on one principle: **a workspace can be mutable, provided ownership and publication timing are explicit**. Domain data retains verifiable contracts; operations use private buffers; state is mutated in a controlled way within a scope; and published outputs have independent lifecycles.

After this lesson, you can:

1. Distinguish **allocate-once-and-reuse**, **buffer pooling**, **copy-on-write**, and **double buffering**.
2. Describe the `free → leased → processing → returned` lifecycle and invariants for **owner**, **capacity**, and **logical length**.
3. Identify **use-after-return**, **double-release**, aliasing, stale leftover data, and leaked usage rights.
4. Build a **bounded `Float64Array` pool** in TypeScript that issues a *lease* instead of returning raw mutable arrays directly.
5. Process batches safely, returning buffers even on errors and preserving stable snapshots across async boundaries.
6. Apply the same ideas in Java using `long[]` and `try-with-resources`.
7. Design memory bounds, backpressure, measurements, and correctness tests, and connect them to SoA, ECS, batching, and SIMD.

> **Scope:** examples primarily use TypeScript/JavaScript and Java. An in-memory pool inside one process is **not** a safe sharing mechanism across workers/processes. The sample code establishes clear contracts and basic checks; production systems also require error policies, observability, synchronization, and resource bounds suited to the real infrastructure.

## 1. The Issue Is Not "Forbidding Allocations," but Understanding Data Lifecycles

Consider a telemetry-processing pipeline:

~~~mermaid
flowchart LR
    A["Data source"] --> B["Validate and normalize"]
    B --> C["Allocate numeric compute space"]
    C --> D["Compute by batch"]
    D --> E["Aggregated results"]
    E --> F["Storage / API / reports"]
~~~

If at step C every batch creates a fresh `Float64Array` and discards it after step D, the runtime must allocate many numeric buffers. JavaScript engines or the JVM already optimize short-lived allocations in many cases; **never assume every allocation is slow**. Still, for large batches, high frequency, or GC pressure, reuse can be worth testing.

Before building a pool, distinguish four strategies:

| Strategy | Idea | When suitable | Watch out for |
| --- | --- | --- | --- |
| **Fresh allocation per use** | Create buffer, let GC/memory manager reclaim after use | Low volume, simple, not on the hot path | Allocation rate and memory peaks |
| **Single owner holds buffer long-term** | Allocate one buffer per system, clear logical data after each pass | Only one task reuses the same workspace sequentially | Never expose buffer to readers still using it |
| **Bounded pool** | Multiple tasks borrow/return a bounded set of similar buffers | Bounded concurrent work, relatively stable sizes | Exhaustion, aliasing, stale data, lease leaks |
| **Double buffering / snapshot** | One read buffer, one write buffer; publish or swap after processing phase | Render/simulation, versioned pipelines | Never write to a buffer still held by readers |

**Buffer reuse is not immutability.** It is a way to manage a **mutable** region within an owned scope, while external outputs can still remain immutable by contract.

### Fresh Allocation Example

~~~ts
function sumBatchFresh(values: readonly number[]): number {
  const scratch = Float64Array.from(values);
  let total = 0;

  for (let i = 0; i < scratch.length; i++) {
    total += scratch[i]!;
  }

  return total;
}
~~~

This example is easy to follow, yet creating `scratch` just to sum once is unnecessary if the inputs are already valid numbers. You can sum directly over `values`. **The first optimization is eliminating an unnecessary buffer**, not immediately building a pool for it.

Pooling makes more sense when an operation truly requires a private workspace: decoding data, in-place sorting, multi-phase transforms, FFTs, image processing, building numeric batches for repeated scans, or preparing fixed-size result regions.

## 2. Memory Can Have Many References, but Should Have a Defined Owner

In JavaScript, a `Float64Array` owns a view over an `ArrayBuffer`. Multiple views can point to the same byte region:

~~~ts
const source = new Float64Array([10, 20, 30, 40]);

const borrowedView = source.subarray(1, 3);
const independentCopy = source.slice(1, 3);

borrowedView[0] = 999;

console.log(source[1]);          // 999: shared memory region
console.log(independentCopy[0]); // 20: unchanged copy
~~~

`subarray()` returns a **shared view** over the buffer; `slice()` creates an **element copy**. Once a buffer is returned to a pool, a surviving `subarray()` can read or overwrite data used by the next borrower. Marking a variable `readonly` in TypeScript does not change this runtime behavior.

**Ownership** must answer:

- Who is permitted to write to the buffer right now?
- Who is permitted to read while someone is writing?
- When is the buffer allowed to return to the `free` set?
- What constitutes a "result" that must outlive a single borrow?
- If a task cancels, throws, times out, or returns early, who is responsible for returning the buffer?
- When the next task receives the same memory region, how is stale data prevented from leaking?

A simple model is **exclusive ownership within a lease scope**: the pool owns the buffer when idle; while leased, only the current lease may access it; upon release, the lease becomes invalid and can no longer access that region.

## 3. Lease Lifecycle and Mandatory Invariants

~~~mermaid
stateDiagram-v2
    [*] --> Free
    Free --> Leased: acquire
    Leased --> Processing: read / write within scope
    Processing --> Leased: complete an internal step
    Leased --> Free: release when done
    Processing --> Free: release in finally
    Free --> [*]: destroy pool / free resources
~~~

This diagram describes the **logical** lifecycle, not an automatically thread-safe state machine. `release` can happen from any valid exit path once the task no longer needs the buffer; starting processing does not mean wiping every byte immediately.

| Invariant | Meaning |
| --- | --- |
| **One buffer, at most one active lease** | Never reissue the same memory before the previous borrower returns it |
| **A lease may be released only once** | Detect double-return so the same buffer is never added to the free list twice |
| **Using a lease after release is rejected** | Prevent use-after-return at the API boundary |
| **Logical length never exceeds capacity** | Never process stale data outside the valid range |
| **Published results have independent lifecycles** | Readers hold no aliases to buffers that will be reused |
| **Pool has a bounded buffer/byte count** | Never turn the pool into an unbounded memory retainer |
| **No missing release on error paths** | Use `finally`, `close`, or an equivalent scoping mechanism |
| **Write rights per worker/task are explicit** | Never allow two uncoordinated writers on the same memory |

### Three Easily Confused Sizes

- **Capacity:** maximum number of elements the allocated region can hold.
- **Logical length / used length:** number of elements containing valid data for the current borrow.
- **Pool budget:** maximum buffer count or bytes the pool may create or keep; distinct from the valid element count of one lease.

Suppose a buffer holds 4,096 `Float64` elements (8 bytes/element); the payload capacity is:

\[
4{,}096\times8 = 32{,}768\ \text{bytes} = 32\ \text{KiB}.
\]

If a batch writes only 100 elements, **logical length = 100**, not 4,096. If an algorithm sums the entire capacity without clearing stale data, results can be polluted by numbers from the previous batch.

**Do not use `0` as an end-of-data sentinel** because `0` can be valid data. Use a `length` variable or validity flag/bitmap per the contract.

## 4. Reuse Does Not Mean Uncontrolled Sharing

Consider a classic bug:

~~~ts
const buffer = new Float64Array(3);

// Task A
buffer.set([10, 20, 30]);
const resultA = buffer; // Bug: returning the raw buffer as a snapshot

// Task B reuses the buffer
buffer.set([1, 2, 3]);

console.log(Array.from(resultA)); // [1, 2, 3], no longer Task A's result
~~~

`resultA` and `buffer` are **the same array**, not two versions of data. If a UI or worker reads `resultA` after B begins writing, it receives B's data.

Related bugs include:

1. **Use-after-return:** code holds a view after the buffer returned to the pool.
2. **Double-release:** the same buffer appears twice in the free list; two tasks can borrow the same region.
3. **Premature release:** a function starts an async operation still using the buffer yet returns it immediately.
4. **Forgotten release:** an exception or cancellation prevents returning the buffer, gradually exhausting the pool.
5. **Stale length:** a new borrow forgets to reset logical length; old data leaks into the result.
6. **Data remanence:** a previous user's information remains in the buffer and is accidentally read later.
7. **Unbounded retention:** the pool keeps rarely used large buffers, inflating resident memory and GC pressure.

Guiding rule: **never expose raw mutable buffers outside the scope if you still plan to reuse them**. If ownership must cross a boundary, provide an explicit transfer/receive/return protocol; if an independent snapshot is needed, make a copy or return a value-based result.

## 5. TypeScript Example: A Bounded `Float64Array` Pool

We build a simple pool under these rules:

- Each buffer has a **fixed capacity**.
- The pool creates at most `maxBuffers` regions; it can return nothing when none are free.
- A lease exposes only `append`, `at`, `sum`, `snapshot`, and `release`; **it never exposes the raw buffer**.
- `snapshot()` returns a copy of currently valid elements.
- `release()` invalidates the lease and optionally zeroes the entire buffer before re-lending.
- A second `release()` or any access via a returned lease throws an error.
- The demo code assumes the pool is accessed within a **single JavaScript agent/event loop**. Cross-worker use requires separate shared-memory and synchronization design.

### Defining the Contract

~~~ts
type NumberLease = Readonly<{
  readonly length: number;
  readonly capacity: number;
  append(value: number): void;
  at(index: number): number;
  sum(): number;
  snapshot(): Float64Array;
  release(): void;
}>;

type PoolStats = Readonly<{
  created: number;
  active: number;
  idle: number;
}>;

class Float64BufferPool {
  private readonly idle: Float64Array[] = [];
  private created = 0;
  private active = 0;

  constructor(
    private readonly capacity: number,
    private readonly maxBuffers: number,
    private readonly clearOnRelease: boolean
  ) {
    const maxPayload = capacity * 8 * maxBuffers;

    if (
      !Number.isSafeInteger(capacity) || capacity <= 0 ||
      !Number.isSafeInteger(maxBuffers) || maxBuffers <= 0 ||
      !Number.isSafeInteger(maxPayload)
    ) {
      throw new Error("Invalid pool configuration");
    }
  }

  acquire(): NumberLease | undefined {
    let selected = this.idle.pop();

    if (selected === undefined) {
      if (this.created >= this.maxBuffers) {
        return undefined; // Quota reached; do not allocate without bound.
      }
      selected = new Float64Array(this.capacity);
      this.created++;
    }

    const data = selected;
    const owner = this;
    let live = true;
    let used = 0; // Logical length is always reset on acquire.

    const requireLive = (): void => {
      if (!live) throw new Error("Lease already released");
    };

    this.active++;

    return Object.freeze({
      get length(): number {
        requireLive();
        return used;
      },

      get capacity(): number {
        requireLive();
        return data.length;
      },

      append(value: number): void {
        requireLive();
        if (!Number.isFinite(value)) {
          throw new Error("Value must be finite");
        }
        if (used >= data.length) {
          throw new Error("Buffer is full");
        }
        data[used] = value;
        used++;
      },

      at(index: number): number {
        requireLive();
        if (!Number.isSafeInteger(index) ||
            index < 0 || index >= used) {
          throw new RangeError("Index outside valid data range");
        }
        return data[index]!;
      },

      sum(): number {
        requireLive();
        let result = 0;
        for (let i = 0; i < used; i++) {
          result += data[i]!;
        }
        if (!Number.isFinite(result)) {
          throw new Error("Sum exceeds finite number range");
        }
        return result;
      },

      snapshot(): Float64Array {
        requireLive();
        return data.slice(0, used); // Copy, never return a view.
      },

      release(): void {
        requireLive();
        live = false;
        if (owner.clearOnRelease) {
          data.fill(0);
        }
        owner.idle.push(data);
        owner.active--;
      },
    });
  }

  stats(): PoolStats {
    return {
      created: this.created,
      active: this.active,
      idle: this.idle.length,
    };
  }
}
~~~

**Why use a closure for the lease?** `data`, `live`, and `used` live inside the lease-creation scope and are never returned directly. `Object.freeze` only locks the **wrapper object holding methods/getters**; safety here comes from **never publishing the mutable reference** and checking `live` on every access. It does not make the underlying `Float64Array` immutable memory.

`acquire()` can return `undefined` when all buffers are leased and `maxBuffers` is reached. This is a **signal for backpressure**: the caller must wait, reject, or reduce in-flight work per the contract—never spin up another unbounded pool to hide the failure.

### Using and Verifying Reuse

~~~ts
const pool = new Float64BufferPool(
  4,    // Each buffer holds 4 elements.
  2,    // At most 2 buffers created.
  true  // Zero elements before returning to free list.
);

const first = pool.acquire();
if (!first) throw new Error("Failed to acquire buffer");

first.append(10);
first.append(20);
first.append(30);

console.log(first.length); // 3
console.log(first.capacity); // 4
console.log(first.sum()); // 60

const saved = first.snapshot();
first.release();

console.log(Array.from(saved)); // [10, 20, 30] – independent snapshot.

const second = pool.acquire();
if (!second) throw new Error("Failed to acquire buffer");

console.log(second.length); // 0: logical length was reset.
second.append(5);
console.log(second.sum());   // 5, none of 20/30 from old batch.

second.release();
console.log(pool.stats());
// { created: 1, active: 0, idle: 1 }
~~~

Seeing `created: 1` tells us the pool reused one backing buffer; it does not prove that the **entire application** allocated only one object. Each lease still creates a wrapper/closure object, and `snapshot()` allocates a new array. The pool is designed to **reuse costly numeric backing buffers**, not eliminate every single allocation.

### Floating-Point Note

`sum()` over `Float64Array` can suffer rounding error even when all elements are finite. If the data represents money requiring exactness in minor units, use an appropriate numeric type/contract (overflow-checked integers, `BigInt`, or decimals) instead of defaulting to `number` addition. If bitwise reproducibility across reduction orders is required, control the summation algorithm as well.

## 6. Ownership Scopes in Asynchronous Flows

In a purely synchronous compute function, `try/finally` is usually enough to return the buffer on completion or error:

~~~ts
function computeBatch(
  pool: Float64BufferPool,
  input: readonly number[]
): Readonly<{ count: number; sum: number }> {
  const lease = pool.acquire();
  if (!lease) {
    throw new Error("POOL_EXHAUSTED");
  }

  try {
    for (const value of input) {
      lease.append(value);
    }

    return {
      count: lease.length,
      sum: lease.sum(),
    };
  } finally {
    lease.release();
  }
}

console.log(computeBatch(pool, [7, 8, 9]));
// { count: 3, sum: 24 }
~~~

`computeBatch` returns **two numeric values** rather than the buffer, so the result remains valid after the lease is returned. If `input.length > capacity`, `append` throws; `finally` still calls `release`. For larger batches, the caller must **chunk the input** or pick a pool with adequate capacity.

### Async: Do Not Release Before the Task Finishes Using It

A helper that guarantees the borrow scope spans `await` operations:

~~~ts
async function withLease<T>(
  pool: Float64BufferPool,
  work: (lease: NumberLease) => Promise<T>
): Promise<T> {
  const lease = pool.acquire();
  if (!lease) throw new Error("POOL_EXHAUSTED");

  try {
    return await work(lease);
  } finally {
    lease.release();
  }
}
~~~

Used as follows:

~~~ts
const total = await withLease(pool, async (lease) => {
  lease.append(2);
  lease.append(3);

  // Safe to await if work still needs the lease afterward.
  await Promise.resolve();

  return lease.sum();
});

console.log(total); // 5
~~~

**Condition:** the callback must **await every piece of work still using the lease**. Spawning a background task and returning from the callback causes `finally` to release while that task is still running; lease methods will then throw when called late. A leaked raw view would be even more dangerous because it could read or overwrite a reused buffer without triggering `live` checks.

### Hold Leases for as Short a Time as Possible

When a worker only needs the buffer to **compute a numeric summary**, release the lease **before awaiting I/O**:

~~~ts
type Summary = Readonly<{
  count: number;
  sum: number;
}>;

async function calculateAndSend(
  pool: Float64BufferPool,
  values: readonly number[],
  send: (summary: Summary) => Promise<void>
): Promise<void> {
  const result = computeBatch(pool, values);
  // Buffer already returned; not holding a slot during slow network I/O.
  await send(result);
}
~~~

If the sink needs the **entire sequence of values** instead of a summary, there are two main options:

- Keep the lease until the sink has **finished reading the data**, with a clear ownership contract and release inside `finally`.
- Copy via `snapshot()`, release the pool buffer early, and let the sink own the copy—trading extra allocation/copying for shorter pool hold time.

**Do not** do this:

~~~ts
// Lifecycle counterexample:
async function badPipeline(
  raw: Float64Array,
  send: (data: Float64Array) => Promise<void>
): Promise<void> {
  const pending = send(raw); // Unknown whether sink has finished reading.
  // Returning raw to the pool here would be premature if sink still reads it.
  await pending;
}
~~~

Note: `badPipeline` illustrates a dangerous *release timing* mistake, not a function that automatically returns to a pool. The bug occurs if the caller assumes **calling `send` means the sink has already finished consuming the buffer**.

## 7. Bounded Memory: Calculate the Budget Before Optimizing

A pool with `capacity = 4,096` `Float64` numbers and `maxBuffers = 32` has a maximum numeric payload of:

\[
4{,}096 \times 8 \times 32
= 1{,}048{,}576\ \text{bytes}
= 1\ \text{MiB}.
\]

This is only the **raw buffer payload**, excluding headers, lease wrappers, free lists, source data, snapshots, objects, and runtime overhead.

If each concurrent batch needs one buffer, this configuration supports at most **32 active leases**. When the 33rd batch arrives before a buffer returns, `acquire()` returns `undefined`.

A simple bounding model:

\[
M_{\text{pool}} \lesssim
\text{capacity}\times\text{bytesPerItem}\times\text{maxBuffers}
+ \text{overhead},
\]

and:

\[
\text{maxConcurrentLeases} \leq \text{maxBuffers}.
\]

In practice, also account for **waiting queues**, **input/output buffers**, retries, caches, and tasks that hold multiple buffers simultaneously.

### What Should Happen When the Pool Runs Out?

| Policy | Meaning | When to consider |
| --- | --- | --- |
| **Explicit rejection** | Return `POOL_EXHAUSTED`/`503` or a retryable status per API | Cannot accept more work |
| **Bounded wait** | Place request in a queue with timeout/cancellation | Waiting is tolerable and queue is bounded |
| **Throttle concurrency** | Stop starting new batches when active slots are full | Pipeline has a worker scheduler |
| **Pause reading source** | Backpressure to broker/stream/producer | Source supports pause/demand |
| **Shorten lease hold time** | Hold only during numeric compute, release before network I/O | Can return scalars/independent snapshots |
| **Increase budget after measuring** | Raise `maxBuffers`/capacity if RAM and throughput allow | Measurements confirm bottleneck and headroom |

**Never solve exhaustion by spawning another unbounded pool.** That only pushes total RAM out of control.

### Waiting Queues Must Also Be Bounded

If there are 32 buffers yet 100,000 requests waiting on Promises in RAM, the pipeline can still run out of memory. Bound all of the following together:

- **Active buffers** limit.
- **Waiting jobs/messages** limit.
- **Total payload bytes** limit.
- Timeout or cancellation for waiting requests.
- Policies for client disconnects, retries, and system shutdown.

Distinguish *buffer pool capacity* from *queue depth*. An empty pool might mean buffers are held too long even while the queue is small; a full queue might indicate a slow sink or retry storm rather than a buffer shortage.

## 8. Fixed Size, Size Classes, and Fragmentation

A single-capacity pool is easy to reason about. Real workloads, however, may have batches of 50 elements, 4,000 elements, or one million elements.

Three options:

1. **Single fixed capacity:** every lease has the same size; simple, wastes memory on small batches, and forces chunking large ones.
2. **Multiple size classes:** separate pools for sizes like 256, 1,024, and 4,096 elements; manage per-class or shared quotas.
3. **Dedicated allocation for outlier batches:** pool only common sizes, letting GC/memory management reclaim exceptional buffers.

For instance, size classes can round requested capacities up to discrete tiers:

~~~text
Request 120 values   -> 256-value class
Request 900 values   -> 1024-value class
Request 2500 values  -> 4096-value class
Request 2 million    -> handle separately or split into chunks
~~~

Each choice trades **fewer allocations** for **retained memory** and **internal fragmentation** (allocated capacity left unused). Never keep a 100 MiB buffer permanently idle just because one unusually large batch arrived once.

A production pool may need:

- A **global byte limit** across all size classes, not just per-class limits.
- An **eviction policy** for long-idle or oversized buffers.
- Ability to return RAM to the runtime during low traffic.
- `allocated/retained/borrowed/highWatermark` stats in bytes.
- Handling when allocations fail or the runtime refuses oversized regions.

Sizing a pool to a one-time peak and holding it forever can lower GC activity while inflating **resident memory**, hurting co-located services on the same host.

## 9. Resetting State and Protecting Data Between Uses

There is no universal rule like "always `fill(0)`" or "never clear." Check the **data contract and sensitivity level**.

### Stale Data Can Still Remain

~~~text
Borrow A: capacity = 8, used = 6
  [10, 20, 30, 40, 50, 60, ?, ?]

Borrow B: capacity = 8, used = 2
  [ 1,  2, 30, 40, 50, 60, ?, ?]
          ↑ region beyond used is invalid for Borrow B
~~~

If Borrow B's loop only reads `[0, used)`, values at indices 2–5 are **not B's data**. If B loops up to `buffer.length` instead of logical length, the result is wrong.

### Three Common Clearing Policies

| Policy | Benefit | Cost/risk |
| --- | --- | --- |
| **Reset logical length** | Very cheap, no element writes | Stale bytes remain; every reader must obey length |
| **Clear used portion** | Removes stale bytes written by previous borrow | Must track used region; may not clear full capacity |
| **Clear full capacity** | Guarantees no old elements remain in the buffer | Costs write bandwidth and CPU; still not cryptographic erasure |

For multi-tenant data or sensitive information, enforce explicit isolation policies. Calling `fill(0)` on the current buffer **does not guarantee wiping secrets across all runtime/GC/OS copies**; it only overwrites elements in the buffer the program currently holds. Also guard against leaks via logs, caches, snapshots, and serialization.

The TypeScript pool in Section 5 includes `clearOnRelease` to illustrate this choice. Even when clearing is disabled, the design remains valid only because new leases start with `used = 0` and never expose the raw buffer. If the system strictly forbids any possibility of reading old bytes through lower-level APIs, do not rely solely on logical length—revisit the isolation architecture.

## 10. Concurrency: A Buffer Cannot Be Simultaneously "Free" and "Being Read"

A pool that works correctly in one event loop does not automatically become thread-safe when accessed by multiple workers. Separate two concerns:

1. **Pool structure safety:** are the `free` list, active counter, and borrow/return operations synchronized?
2. **Data safety within a lease:** who is reading/writing the bytes of a borrowed buffer?

Even if the `free` list is protected by a mutex or atomics, **two tasks can still race** if a caller shares a raw view of a lease and one task releases it prematurely.

### Simpler Safe Strategies Often Work Best

- Give each worker a **private pool** for scratch buffers, avoiding contention on a global free list.
- Have a coordinator split work into **disjoint chunks**, with each worker owning a local result buffer.
- Have workers return **small results** or explicitly transfer buffer ownership on completion.
- Have a single reducer merge results after a barrier/`await`, rather than having all workers write to one shared total.
- For long-running pipelines, use **double buffering** so readers consume a stable version while writers prepare the next.

### Transfer Differs From Copy

JavaScript supports moving `ArrayBuffer` across workers:

- **Copy:** sender and receiver hold independent data after copying.
- **Transfer ownership:** the memory region transfers to the receiver and the sender's buffer becomes **detached**; the sender must stop treating it as a usable buffer.
- **SharedArrayBuffer:** multiple workers access the same region; requires designing access rights and synchronization per environment rules.

If a pooled buffer is **transferred** to a worker, the sender's pool cannot simply place a detached buffer onto its free list as if it still had capacity. You need a protocol where the worker transfers a valid buffer back, or use a different allocation model.

**Cache coherence does not replace synchronization.** On multi-core CPUs, two uncoordinated writers modifying the same data still cause races or undefined results. Conversely, two workers writing disjoint regions can run in parallel once sharing/synchronization invariants are met.

## 11. Combining With Data Oriented Programming: Mutable Inside, Snapshot Outside

DOP does not demand creating immutable objects and allocating copies after every single addition. It encourages **controlled mutation boundaries**.

A clean split:

~~~mermaid
flowchart LR
    A["Contractually immutable input snapshot"] --> B["Worker borrows scratch buffer"]
    B --> C["Local / batch transformation"]
    C --> D["Create summary or independent snapshot"]
    D --> E["Publish output"]
    C --> F["Release scratch buffer"]
    F --> G["Pool: free"]
~~~

Rules:

- **Input:** has an explicit schema, validated at trust boundaries; never mutated behind aliases.
- **Scratch:** mutable, reusable workspace with a single owner and explicit logical length.
- **Output:** outlives the scratch scope, so it is represented as values, an independent copy, or a buffer whose **ownership is genuinely transferred**.
- **Publication point:** only after transformation finishes and invariants are verified.
- **Reader:** must not hold references to regions the pool will reuse, unless the contract assigns a dedicated reader lease that prevents re-lending.

This reconciles **clear design** with **performance**: internal processing can mutate in place, while external APIs observe consistent versioned results.

### Copy-on-Write and Double Buffering

If a renderer needs frame N while simulation computes frame N+1:

~~~text
Frame N:     buffer A → renderer reads only
Frame N+1:   buffer B → simulation owns write rights

After B completes:
  - Publish B as the new frame.
  - Do not return A to the pool before the renderer stops reading A.
  - Begin overwriting A only after confirmation that readers have finished.
~~~

**Double buffering is not "call `swap` and it is automatically safe."** It requires completion boundaries, ownership transfer, and proper synchronization. With multiple readers, lease or reference tracking may be needed; reference counts must also be updated safely if multiple threads participate.

## 12. Connecting SoA, AoS, ECS, Batching, and SIMD

In many data pipelines, the best buffer is a **primitive/typed array**:

- `Float64Array` for floating-point values requiring 64-bit precision.
- `Float32Array` when rounding error is acceptable and memory savings matter.
- `Int32Array`, `Uint32Array` for integers/IDs within range.
- `byte[]`, `int[]`, `long[]` in Java for primitive types.
- Byte buffers for binary encoding/decoding or I/O when contracted.

### How AoS and SoA Relate

**Array of Structures (AoS)** groups fields by record, convenient when handling a whole entity. **Structure of Arrays (SoA)** groups each field into columns; systems scanning only a few columns can benefit from locality.

Example simulation system:

~~~text
Hot data in SoA:
  positionX: Float32Array
  positionY: Float32Array
  velocityX: Float32Array
  velocityY: Float32Array

Cold metadata:
  id -> label, debugNote, sprite

MovementSystem:
  reads velocity, reads/writes position by chunk

Renderer:
  reads published position snapshot
~~~

Each column can use a buffer managed by an owner. However, **re-borrowing the same capacity** does not guarantee columns stay aligned with entities; every column must align by `slot`, `id`, and version. Adding or removing entities requires maintaining mappings or generations so data never attaches to the wrong entity.

### ECS and Phase-Based Write Rights

In **Entity–Component–System (ECS)**, a scheduler can use `reads`/`writes` sets so a system writes only authorized components. A system's scratch pool should belong to that system or an explicitly assigned job; never return a component buffer to a pool mid-frame while another system is reading it.

**Batch processing** groups uniform operations over contiguous memory. **SIMD** can work efficiently on homogeneous numeric arrays if supported by runtime/CPU and suited to the algorithm. Yet borrowing/returning buffers or using `TypedArray` **does not guarantee vectorization**; layout, alignment, branching, and data dependencies still matter.

An oversized pool can even **worsen cache locality** if idle buffers hold cold memory regions or alternating tasks sweep huge buffers. Always measure working set size, not just allocation count.

## 13. Java 17 Example: Reusable `long[]` With `AutoCloseable`

In Java, a pool can hold `long[]` arrays to avoid repeatedly allocating new arrays. `try-with-resources` ensures the **borrow scope ends even when an exception occurs**, provided `close()` is implemented properly.

The following example is a **standalone Java file** named `LongArrayPool.java`, compilable on Java 17. It uses `synchronized` to protect the **free list and counters**; a single lease must still follow a single-owner contract and must not be shared freely across threads.

~~~java
import java.util.ArrayDeque;
import java.util.Arrays;

public final class LongArrayPool {
    private final ArrayDeque<long[]> idle = new ArrayDeque<>();
    private final int capacity;
    private final int maxBuffers;
    private final boolean clearOnRelease;

    private int created = 0;
    private int active = 0;

    public LongArrayPool(
        int capacity,
        int maxBuffers,
        boolean clearOnRelease
    ) {
        if (capacity <= 0 || maxBuffers <= 0 ||
            (long) capacity > Long.MAX_VALUE / Long.BYTES / maxBuffers) {
            throw new IllegalArgumentException("Invalid configuration");
        }
        this.capacity = capacity;
        this.maxBuffers = maxBuffers;
        this.clearOnRelease = clearOnRelease;
    }

    public synchronized Lease tryAcquire() {
        long[] buffer = idle.pollFirst();

        if (buffer == null) {
            if (created >= maxBuffers) {
                return null; // Quota reached; caller decides backpressure.
            }
            buffer = new long[capacity];
            created++;
        }

        active++;
        return new Lease(this, buffer);
    }

    private synchronized void recycle(long[] buffer) {
        if (clearOnRelease) {
            Arrays.fill(buffer, 0L);
        }
        idle.addFirst(buffer);
        active--;
    }

    public synchronized int activeCount() {
        return active;
    }

    public synchronized int createdCount() {
        return created;
    }

    public static final class Lease implements AutoCloseable {
        private final LongArrayPool owner;
        private final long[] values;

        private int length = 0;
        private boolean open = true;

        private Lease(LongArrayPool owner, long[] values) {
            this.owner = owner;
            this.values = values;
        }

        private void requireOpen() {
            if (!open) {
                throw new IllegalStateException("Lease already closed");
            }
        }

        public int length() {
            requireOpen();
            return length;
        }

        public void append(long value) {
            requireOpen();
            if (length >= values.length) {
                throw new IllegalStateException("Buffer is full");
            }
            values[length++] = value;
        }

        public long sumExact() {
            requireOpen();
            long sum = 0L;
            for (int i = 0; i < length; i++) {
                sum = Math.addExact(sum, values[i]);
            }
            return sum;
        }

        public long[] snapshot() {
            requireOpen();
            return Arrays.copyOf(values, length);
        }

        @Override
        public void close() {
            requireOpen(); // Double-close is a contract error in this example.
            open = false;
            owner.recycle(values);
        }
    }

    public static void main(String[] args) {
        LongArrayPool pool = new LongArrayPool(4, 2, true);
        long[] saved;

        try (Lease lease = pool.tryAcquire()) {
            if (lease == null) {
                throw new IllegalStateException("POOL_EXHAUSTED");
            }

            lease.append(10);
            lease.append(20);
            lease.append(30);

            System.out.println(lease.sumExact()); // 60
            saved = lease.snapshot(); // Independent copy.
        } // close() runs automatically even if try block throws.

        System.out.println(Arrays.toString(saved));
        // [10, 20, 30]

        try (Lease reused = pool.tryAcquire()) {
            if (reused == null) {
                throw new IllegalStateException("POOL_EXHAUSTED");
            }
            System.out.println(reused.length()); // 0
            reused.append(5);
            System.out.println(reused.sumExact()); // 5
        }

        System.out.println(pool.createdCount()); // 1
        System.out.println(pool.activeCount());  // 0
    }
}
~~~

**What this code guarantees within the model's scope:**

- The pool has at most `maxBuffers` arrays, and an active lease is never in the free list.
- Every lease operation checks `open`; calling `close()` twice throws instead of returning the same array twice.
- `snapshot()` returns a copied `long[]` that shares no elements with the reused array.
- `Math.addExact` detects `long` overflow during summation rather than wrapping silently.
- `synchronized` protects the free list and counters when multiple threads **borrow/return**.

**Limitations that must not be overlooked:** `Lease` and its inner array are **not designed for multiple threads sharing one lease**. `open` and `length` are unsynchronized; callers must confine a lease to one owner/thread or design an explicit handoff protocol. `clearOnRelease` runs inside the pool lock, which can create heavy contention for very large arrays; production code may need different locking and clearing boundaries, provided a buffer is never placed in the free list before clearing finishes if zeroing is contracted.

### Java: Do Not Infer Element Immutability From `final`

~~~java
final long[] values = new long[] {10L, 20L};
values[0] = 999L; // Valid: final does not lock elements.
~~~

A Java `record` holding a `final` array reference also does not automatically copy or freeze array contents. When publishing snapshots, use `clone()`/`Arrays.copyOf` or restricted read-only APIs depending on caller lifetime and trust level.

## 14. Buffer Pools and the Garbage Collector: Know What Is Being Optimized

In a GC-managed runtime, a pool alters object lifecycles:

~~~text
Without pool:
  allocate -> process -> unreachable -> GC may reclaim

With pool:
  initial allocate -> process -> retained in free list
                      ↑                 |
                      └───── reuse ─────┘
~~~

A pool can cut **large-buffer allocations**, yet it keeps those buffers **reachable** longer. The GC does not reclaim buffers held by a pool even while idle. Consequently:

- **Allocation rate** can decrease.
- **Live heap** or RSS can increase.
- The GC may have to scan/manage more long-lived regions.
- If batch sizes fluctuate constantly, the pool may hold many unused buffers.
- If most buffers are used once and dropped, the pool adds management overhead without paying off.

Modern JVMs and JavaScript engines have fast allocation paths for many object types; never claim "one allocation always triggers one GC cycle." A fair comparison must measure **total time, p95/p99 latency, allocation/GC, and live memory**.

### Never Use Finalizers to Guarantee Release

A finalizer or GC cleanup callback has no timing guarantee suitable for backpressure. Relying on GC to return leases can exhaust the pool before GC ever runs. Post-mortem cleanup hooks may be used for **leak warnings**, never as a replacement for `try/finally`, `try-with-resources`, or explicit ownership protocols.

## 15. Observing a Pool: Which Metrics Show Reuse Is Working?

A pool can "look like it saves allocations" while degrading tail latency due to buffer starvation or long lease hold times. Observe multiple signals together.

| Metric | Meaning |
| --- | --- |
| **Created buffers** | Total buffers created; are limits being hit? |
| **Active leases** | How many buffers are currently borrowed? |
| **Idle buffers** | How many idle buffers are still held by the pool? |
| **Peak active / high-water mark** | Peak concurrent buffers needed |
| **Acquire wait/reject count** | Are exhaustion and backpressure occurring? |
| **Lease duration p50/p95/p99** | How long do tasks hold buffers; are they held across I/O? |
| **Buffer bytes retained** | How much payload is retained, broken down by size class |
| **Allocation rate / GC activity** | Does reuse actually reduce allocations/GC? |
| **Throughput and end-to-end latency** | Does the pool actually make the pipeline faster? |
| **Error/double-return/use-after-return** | Contract violations being caught |
| **Clear/zeroing cost** | Does wiping buffers consume significant CPU/memory bandwidth? |
| **Data correctness** | Are results still right across interleaved borrows? |

**Never treat pool cache hit rate as the sole success metric.** Retaining buffers to maximize reuse can yield a high "reuse rate" while bloating RSS or stretching request wait times.

### A Cost Model for Forming Hypotheses

Let:

- `N`: number of batches in the measurement window.
- `A`: average cost to allocate/initialize a new buffer.
- `R`: cost to borrow/return, reset state, and possibly zero one borrow.
- `W`: wait cost due to pool exhaustion.
- `P`: actual computation cost (kept identical between approaches).

A very rough model:

\[
T_{\text{fresh}} \approx N(A + P)
\]

\[
T_{\text{pooled}} \approx A_{\text{warmup}} + N(R + P + W).
\]

Pooling has a chance to win when saved allocation cost exceeds borrow/return, zeroing, waiting, and memory-retention costs. **This is not a formula predicting exact milliseconds**, because caches, GC, runtime behavior, and concurrency shift these costs under load.

## 16. Proper Benchmarking: Compare Equal Work and Full Lifecycles

A minimal experiment needs at least three baselines:

1. **No scratch:** if the algorithm can operate directly, this may be best.
2. **Fresh scratch per batch:** semantically clean, easy to verify.
3. **Bounded scratch pool:** identical algorithm, capacity/shape, proper reset, and concurrency bounds.

Then measure **two scopes**:

- **Compute microbenchmark:** timing only the operation on prepared buffers, to understand the hot path.
- **End-to-end:** receiving input → normalizing → acquire/allocate → computing → publishing output → release → sink or response.

### Experiment Matrix

| Dimension | Cases |
| --- | --- |
| Buffer size | 128, 4,096, 65,536, 1,048,576 elements where relevant |
| Frequency | 1 batch/s, 100 batch/s, bursty load |
| Concurrency | 1, 2, 8, 32 active tasks |
| Pool budget | Smaller than, equal to, larger than observed concurrency |
| Zeroing | Reset length, clear used region, clear full capacity |
| Capacity utilization | 5%, 50%, 100% |
| Lifecycle | Sync compute; hold buffer across I/O; release before I/O |
| Workload | Single scan; multiple scans; columnar vector ops |
| Error paths | Exceptions, timeouts, cancellations, retries |
| Metrics | CPU, GC/allocations, RSS, throughput, p95/p99 latency, exhaustion |

Keep inputs, calculations, outputs, and error policies identical. If the unpooled version returns an independent snapshot while the pooled version returns a mutable alias, the two variants **do not have identical semantics** and cannot be compared as equivalents.

### Reading Results

- A pool running faster with large buffers and heavy reuse may warrant further testing.
- If a pool speeds up the inner loop yet hurts p99 latency due to slot contention, tune concurrency/lease lifetime or drop the pool.
- If a pool holds excessive memory after bursts, add eviction or a different size tier.
- If zeroing dominates CPU time, revisit isolation contracts and output structures; **never disable sensitive-data clearing just to win a benchmark**.
- If the "no scratch" option is both correct and fastest, delete the buffer instead of tuning the pool.

**No measurement in this lesson was executed on real hardware.** Byte counts and timings in tables are solely formulas or experimental setups.

## 17. Testing Invariants Before Benchmarking

The cases below are the minimum for a buffer-owning pool:

| Scenario | Expected outcome |
| --- | --- |
| Borrow a buffer then release | `active` decreases; region returns to idle |
| Re-borrow a released region | `length = 0`; old values outside `used` are never read |
| Borrow again after `maxBuffers` reached | Returns `undefined`/`null`, waits, or rejects per contract |
| Release twice | Throws or behaves idempotently **per stated policy**, never adds to free list twice |
| Call `sum()` after release | Throws; never reads a reused buffer |
| `append` beyond capacity | Rejects, never writes out of bounds |
| `append` receives `NaN` or `Infinity` | Rejects per the example data contract |
| Exception mid-batch | `finally`/`close` returns buffer |
| Snapshot taken before release | Unchanged when buffer is later reused |
| Two active leases | Never share the same physical buffer |
| Async callback holds a lease | Does not release before callback truly completes |
| Buffer holds sensitive metadata | Never leaks to next tenant per defined policy |
| Multi-threaded/multi-worker | Pool and data follow ownership/synchronization rules |
| Ordered data pipeline | Never mixes data across versions, batches, or entities |

### Testing Use-After-Release

~~~ts
const testPool = new Float64BufferPool(2, 1, true);
const item = testPool.acquire();
if (!item) throw new Error("Failed to acquire buffer");

item.append(1);
const beforeRelease = item.snapshot();
item.release();

let rejected = false;
try {
  item.append(2); // Invalid: lease has expired.
} catch {
  rejected = true;
}

if (!rejected) {
  throw new Error("Pool allowed use-after-return");
}

const reused = testPool.acquire();
if (!reused) throw new Error("Pool failed to reuse buffer");

reused.append(5);
console.log(reused.sum());              // 5
console.log(Array.from(beforeRelease)); // [1]: snapshot remains independent.
reused.release();
~~~

The test needs no knowledge of physical memory addresses. Correctness is verified through the **public contract**: the old lease no longer works, the new lease has fresh logical state, and the old snapshot stays untouched.

### Checks That Unit Tests Alone Cannot Cover

Some bugs surface only under load or system integration:

- Pool exhaustion after hours due to a missing release branch.
- Holding buffers across slow I/O inflating p99.
- Performance regressions under skewed size-class distributions.
- Buffers transferred to a Worker that the sender still tries to touch.
- Native code, Java NIO, or third-party libraries holding references longer than callers expect.
- Engine/JVM upgrades invalidating assumptions about GC/allocation behavior.

For these, use **integration tests, fault injection, profiling, and live inspection**; never let clean microbenchmark numbers hide lifecycle bugs.

## 18. Common Mistakes

1. **Using a pool to fix every performance issue.** Without proving allocation is the bottleneck, an algorithm needing no temporary buffer might exist.
2. **Returning raw buffers from a pool.** Readers can keep aliases past release and observe another batch.
3. **Assuming `Object.freeze` or `readonly` locks the whole buffer.** Neither freezes `TypedArray` elements across all references.
4. **Forgetting to reset logical length.** Subsequent batches accidentally read stale data past valid bounds.
5. **Releasing before `await` actually finishes using the buffer.** Async work continues writing to a region about to be reused.
6. **Releasing twice.** One region can be handed to two consumers simultaneously if the free list does not guard against duplicates.
7. **Unbounded byte capacity in a pool.** Retaining many large buffers spikes RSS after traffic bursts.
8. **Skipping data clearing against contract.** Zeroing costs time, yet cannot be skipped when cross-tenant data leakage is a risk.
9. **Letting multiple workers mutate one buffer.** "A lock around the free list" does not make buffer contents thread-safe.
10. **Mixing scratch space with long-lived data.** Published snapshots must be independent or receive true ownership transfer.
11. **Ignoring boundary costs.** Copying, buffer transfers, and updating ID/slot indices can outweigh allocation savings.
12. **Measuring only throughput, ignoring tail latency.** Small pools can turn allocations into queueing delays.
13. **Keeping a pool larger than needed.** High reuse rate alongside high live memory signals suboptimal sizing.
14. **Ignoring cancellation/shutdown.** Leases leak or buffers fail to return to owners.
15. **Equating memory safety with data correctness.** Absence of races is not enough: you still need proper versioning, units, ordering, and entity mapping.

## 19. Practice Exercises

**Exercise 1 — Capacity Calculation.** A pool uses 4,096-element `Float64` buffers and creates up to 32 buffers. Calculate max payload in bytes and MiB. *Reference answer:* 1,048,576 bytes = 1 MiB, excluding overhead. If each batch uses on average only 100 elements, what does the spare capacity imply?

**Exercise 2 — Lifecycle.** Draw the `free → leased → processing → returned` diagram. State who owns the memory at each step, the condition for returning to the pool, and two bugs caused by double-release or premature release.

**Exercise 3 — Aliasing.** Create a `Float64Array`, then take `subarray(0, 2)` and `slice(0, 2)`. Mutate an element of the original array and explain the behavior of both views. Why does only `slice` provide an independent snapshot after pool return?

**Exercise 4 — Logical Length.** A buffer has capacity 8; batch A uses 6 values, batch B only 2. Write a function summing batch B accurately when the pool does not zero stale data. Show why iterating over `buffer.length` fails.

**Exercise 5 — TypeScript Tests.** Given `Float64BufferPool(4, 2, true)`, acquire two leases; what should a third acquire return? After releasing one lease, what is the next lease's logical length? Write tests for double-release, capacity overflow, and independent snapshots.

**Exercise 6 — Async Ownership.** An API `send(data)` returns `Promise<void>` and may read `data` throughout the pending Promise's lifetime. Design two valid buffer-handling strategies: holding the lease past `await`, or copying data and releasing early. Compare memory, latency, and copy count.

**Exercise 7 — Java `try-with-resources`.** Use `LongArrayPool` to sum `[10, 20, 30]`. Trigger an exception after appending the second element. Check `activeCount()` after the `try` block; explain why `close()` must run and why raw `long[]` must not escape outside.

**Exercise 8 — Size Classes.** A system sees 80% 128-value batches, 15% 1,024-value batches, and 5% 65,536-value batches. Propose a pool configuration or separate allocation strategy; calculate retained payload for a sample config and describe an eviction policy for rare large buffers.

**Exercise 9 — ECS/Simulation.** `MovementSystem` updates `positionX[]`, `positionY[]`; `RenderSystem` needs the previous frame's snapshot. Design double buffering, read/write rights, and swap timing. If a renderer lags behind, under what condition may the old buffer return to the pool?

**Exercise 10 — Benchmark.** Compare no scratch, fresh scratch, and pooled scratch across 1,000–1,000,000 elements and 1–32 concurrent tasks. Measure allocations, GC, active/idle buffers, p95/p99 latency, RSS, and calculation correctness. What measurements would convince you to remove the pool?

**Exercise 11 — Cross-Tenant Data Leak.** Tenant A uses a buffer containing sensitive data; Tenant B borrows the buffer next. Describe the required safeguards against leaks: logical length reset, no raw-view exposure, clearing policy, write rights, and output validation. Why is `fill(0)` insufficient to claim secure erasure across all runtime layers?

## Key Takeaways

**Effective buffer reuse does not start with a pool—it starts with defining who owns data and how long it must live.** A mutable workspace can be borrowed, modified in place, and returned; however, published outputs must be independent values or have ownership genuinely transferred. `capacity` differs from `logical length`; once `release` is called, a region must never be accessed through the old lease.

Use **bounded** pools, handle exhaustion with backpressure, avoid holding buffers across I/O unnecessarily, and guard every exit path with `finally`/`try-with-resources`. In ECS, batching, SoA, or SIMD, buffer reuse can cut allocations and preserve locality; nevertheless, it never replaces checking versions, column alignment, synchronization, and arithmetic correctness. **Measure allocations, retained memory, GC, latency, and correctness**, then pick the simplest solution that delivers real value.
