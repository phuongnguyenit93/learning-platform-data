# Object Allocation Costs and Live Set Size

> **Chapter:** Memory Management  
> **Module:** DATA_ORIENTED_PROGRAMMING — data-centric programming mindset: explicit representation contracts, reducing unnecessary mutable state, and separating processing from the data model. This lesson situates memory management in relation to layout, cache locality, ECS, batch processing, and SIMD; every choice must be evaluated against a real workload.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **object allocation cost**, **allocation rate**, **live set**, **retained set**, and **peak memory**.
2. Identify temporary allocations from objects, arrays, closures, buffers, `map`/`filter` operations, and serialization/deserialization.
3. Explain why many short-lived objects can put pressure on the garbage collector (GC), while long-lived references can retain data that is no longer needed.
4. Estimate allocation traffic and live set size from record size, event rate, and lifetime, while distinguishing assumptions from measured numbers.
5. Determine data ownership and lifecycle across function, request, batch, frame, session, cache, and durable state scopes.
6. Apply projection, streaming, batching, buffer reuse, SoA/typed arrays, cache bounds, and backpressure.
7. Distinguish independent copies, shared-memory views, ownership-transferred buffers, and shared memory.
8. Design benchmarks to measure allocation pressure, heap/RSS, GC time, p95 latency, and end-to-end cost.
9. Identify pooling and allocation optimizations that increase complexity without delivering clear benefits.
10. Decide whether to keep or remove an optimization based on correctness, budgets, and representative workloads.

## 2. Two Questions: How Much Is Allocated and How Long Is It Kept Alive?

In a data processing system, two questions must be separated:

- **How much data or how many new objects does the program create over a period of time?**
- **At any given moment, how much data is the program forced to keep alive to continue fulfilling its contract?**

Suppose a service receives 50,000 events per second. There are two ways to organize it:

**Approach A:** Parse the event, compute the required metrics, and do not keep the record. Many objects may be created, but their lifetimes are short.

**Approach B:** Parse and store every record in an unbounded global array. The number of created objects is similar, but the live set grows over time.

Both involve allocations, but their risks differ:

- Approach A can produce a high **allocation rate** and significant GC work.
- Approach B can produce **unbounded retention**, growing the heap and eventually running out of memory.

The goal is not to eliminate every allocation. The goal is to **allocate only what is necessary and keep data alive only for as long as the contract requires**.

### 2.1. Quick Example

```ts
type Event = Readonly<{
  id: string;
  timestampMs: number;
  amountVnd: number;
}>;

// No bounding policy: keeps all events.
const history: Event[] = [];

function receive(event: Event): void {
  history.push(event);
}
```

If `history` remains alive and only grows, the GC cannot automatically know which events are no longer needed by the business logic. Shrinking the size of each event does not eliminate this unbounded growth characteristic.

## 3. Memory Concepts to Distinguish

| Concept | Definition used in this lesson | Question to answer |
| --- | --- | --- |
| **Allocation** | The act of reserving memory for an object/structure | How much is created per request? |
| **Allocation rate** | Bytes or number of objects allocated per unit of time | Does it cause GC pressure? |
| **Business live set** | Data actually still needed to produce committed results | Which fields/events can be dropped? |
| **Reachable/retained set** | Data that still has a reference path from runtime roots | Who is holding onto the data? |
| **Working set** | Data frequently accessed during a processing phase | Is cache/locality good? |
| **Capacity** | Number of elements a buffer can hold before growing | Is too much being reserved? |
| **Peak memory** | Maximum memory level during the measurement interval | Does it exceed process/container limits? |
| **Memory footprint** | Total memory used by the program under the chosen metric | Which regions are included? |
| **GC pressure** | Workload placed on the GC to track and reclaim memory | What is the frequency and cost of GC? |

### 3.1. Reachability Does Not Mean Necessity

An object can remain reachable if a Map, closure, listener, or queue still holds onto it:

```ts
const pending: Array<{ id: string; payload: string }> = [];

function receive(id: string, payload: string): void {
  pending.push({ id, payload });
}
```

If `pending` is never cleaned up, the records remain reachable. Even after the business logic finishes processing them, the GC still cannot reclaim them on its own.

### 3.2. Minimum Live Set Is Not Always Small

Some systems genuinely must retain history for audit, replay, or incident recovery. In that case, the design can store history in durable storage and keep only the working set in RAM. You must not reduce memory by deleting information required by the contract.

### 3.3. Peak Can Be Much Higher Than Steady State

Some peak moments:

- Holding both JSON bytes and the materialized object tree at the same time.
- Converting from AoS to SoA while both layouts are still alive.
- Growing a buffer: old and new memory coexist during copying.
- Sorting that creates temporary permutations or clones.
- Many concurrent requests each holding their own buffers.

Observing memory only at the end of a task can miss a mid-task spike that causes an OOM.

## 4. The Cost of an Allocation

An allocation does not consist solely of its payload:

| Component | Meaning | Example |
| --- | --- | --- |
| Requesting/selecting space | Runtime reserves space for the object/buffer | Creating an object or typed array |
| Initialization | Writing fields, references, and metadata | Constructor, object literal |
| Structural overhead | Header, alignment, capacity, and internal indices | Map, object, collection |
| Access/movement | Memory traffic, copying, cache misses | Grow, serialize, clone |
| GC work | Tracking and reclaiming unreachable regions | Temporary objects across many requests |
| Retention | Data continues to occupy memory | Queue, cache, session |
| Tail latency | Allocation or GC affects response time | Request p95/p99 |

These are **potential sources of cost**, not a rule that every object triggers an OS allocation or that every object creation causes a GC cycle. Runtimes have region allocators, heap segments, and internal optimizations.

### 4.1. There Is No Fixed JavaScript Object Size

```ts
const sample = { x: 1, y: 2, vx: 3, vy: 4 };
```

The ECMAScript specification does not guarantee the byte size of this object. Actual size can depend on the engine, version, hidden classes/shapes, padding, number representation, property storage strategy, and GC.

Do not claim the object above is "exactly 32 bytes" just because it has four numbers. If an estimate is needed, state explicitly that it is an assumption and then verify with a profiler on the target runtime.

### 4.2. Creating an Object Does Not Mean Physical Allocation

The engine may optimize away certain objects that do not escape a function scope, or reuse memory regions in ways not observable from JavaScript. Therefore, the number of object literals in source code is not a counter of actual allocations.

### 4.3. Optimizing Allocation Can Increase Retention

An object pool reduces new creations but intentionally keeps a number of objects alive long-term. If a pool reserves 50,000 objects to serve a rarely occurring peak, live memory can increase substantially. Both dimensions must be measured separately.

## 5. Estimation Model for Allocation Rate and Live Set

Let:

- `R` = number of events/second.
- `A` = average bytes allocated/event.
- `L` = average duration an event needs to stay alive, in seconds.

Rough allocation rate:

\[
\text{Allocation rate} \approx R \times A
\]

If the system is in steady state, with no auxiliary caches and a simple lifetime distribution, rough live payload:

\[
\text{Live payload} \approx R \times A \times L
\]

This is an assumption-based planning model, not a formula for measuring actual heap usage. Object overhead, buffer reserves, GC, traffic bursts, varying lifetimes, and native memory can all affect measurements.

### 5.1. Example: 50,000 Events/Second

Suppose by design each event creates 200 bytes of data—**an assumption only, not a measured object size**:

\[
50{,}000 \times 200 = 10{,}000{,}000\ \text{bytes/s}
\]

That is roughly 10 MB/s of assumed allocation traffic.

If the data lives for 0.1 seconds, the live payload is approximately 1 MB. If it must be kept for 60 seconds, the payload can approach 600 MB, excluding overhead. Lifetime can matter more than saving a few bytes per object.

### 5.2. Retention Growing Over Time

If `R` items are added every second and never removed:

\[
N_{\mathrm{retained}}(T) \approx R \times T
\]

In that case, the storage structure exhibits unbounded growth over time. A GC or a larger heap limit cannot fix this behavior; it only delays running out of resources.

### 5.3. Per-Request Cost and Concurrency

If one request temporarily holds 20 MB of data, 100 concurrent requests can hold roughly 2 GB of payload, even if every request eventually releases properly. Never calculate a memory budget based on a single isolated request alone.

## 6. Classifying Data by Lifecycle

A data-oriented problem requires a contract defining **which values are still needed at which points in time**.

| Scope | Example | Ending event |
| --- | --- | --- |
| Single function call | Intermediate record | Function returns and reference does not escape |
| Single batch | 1,000-row buffer | Batch commits or is aborted cleanly |
| Single request | DTO, validation errors | Response sent / aborted |
| Single frame | Temporary collision list | Frame/barrier ends |
| Single session | Selection, subscriptions | Logout/timeout |
| Time window | Last 60 minutes of metrics | Bucket expires |
| Cache | Query result | Evict/TTL/invalidate |
| Application lifecycle | Config, shared dictionary | Reload or shutdown |
| Durable | Audit log, order records | Storage retention policy |

The critical question: **Who owns the data, and what event terminates the right to retain that data?**

If the answer is "no event," check whether infinite retention is truly required.

### 6.1. Temporary Data Should Have a Temporary Scope

If a function creates a buffer for a transform and accidentally puts it into a global cache, its lifetime expands from a single request to the entire application. Refactoring code without ownership boundaries can introduce leaks even after the computation finishes.

### 6.2. Durable Data Does Not Have to Stay in RAM

If data must survive a restart, store it in a database/file/log with a clear contract. RAM can hold a snapshot or active index, but it is not automatically the sole source of truth.

## 7. Garbage Collection: What Can It Reclaim?

JavaScript uses garbage collection to manage most objects. Engines use different GC strategies; generational partitioning, compaction, and collection schedules are implementation details, not language contracts.

At a conceptual level:

1. The program creates an object.
2. While the object remains reachable, it is not reclaimed merely because business logic no longer needs it.
3. Once the object becomes unreachable, the runtime may reclaim it later.
4. GC consumes resources and can affect CPU or latency.
5. Reclaiming objects does not guarantee that RSS drops immediately in the same proportion.

### 7.1. Many Short-Lived Objects

Operations like `map`/`filter` or building temporary DTOs can create many objects and arrays. Runtimes typically optimize for short-lived data, so there is no rule that "creating new objects is always slow."

However, if a profiler shows high allocation volume and GC appearing on the hot path, reducing intermediate objects or reusing buffers judiciously can help.

### 7.2. Long-Lived Data

An unbounded cache holds references to data, preventing that data from being freed. This is a lifecycle design issue, not merely a GC configuration issue.

### 7.3. Memory Leaks in Business Terms

In a GC-managed system, a leak is usually **unintended retention**: references still exist to data that is no longer needed. For example, a Map that grows forever by old request IDs is a leak candidate even though every object in the Map is validly reachable according to the runtime.

A bounded cache fulfilling a product requirement is not a leak simply because it holds long-lived data.

## 8. A Pipeline Creating Many Intermediate Objects

Suppose the input is:

```ts
type RawOrder = Readonly<{
  id: string;
  quantity: number;
  priceVnd: number;
}>;

// Example dependency: function fetching data from a validated source.
declare function fetchOrders(): RawOrder[];

const raw: RawOrder[] = fetchOrders();

const valid = raw.filter((row) =>
  row.quantity > 0 && row.priceVnd >= 0
);

const normalized = valid.map((row) => ({
  id: row.id.trim(),
  amountVnd: row.quantity * row.priceVnd
}));

const total = normalized.reduce(
  (sum, row) => sum + row.amountVnd,
  0
);
```

This pipeline can allocate the `valid` array, the `normalized` array, and a new object per normalized element. This can be a very readable design and fast enough for small workloads.

### 8.1. Single-Pass Version When Only the Total Is Needed

```ts
function totalAmountVnd(
  rows: readonly RawOrder[]
): number {
  let total = 0;

  for (const row of rows) {
    if (row.quantity <= 0 || row.priceVnd < 0) {
      continue;
    }

    const amount = row.quantity * row.priceVnd;
    if (!Number.isSafeInteger(amount)) {
      throw new RangeError("Line amount exceeds safe integer range");
    }

    total += amount;
    if (!Number.isSafeInteger(total)) {
      throw new RangeError("Total exceeds safe integer range");
    }
  }

  return total;
}
```

This function allocates no intermediate arrays or records to compute the total. However, it no longer returns the normalized list or process `id`. **Only treat the two approaches as equivalent when the caller's contract genuinely requires only the total.**

If detailed output is also required, you can store output in a pre-sized buffer/array and compute the total in the same pass, while still preserving all required data.

### 8.2. Trade-off Between Readability and Performance

For a few hundred records, declarative `filter`/`map`/`reduce` chains can be clearer and fast enough. For millions of records per second, intermediate allocations can become significant. Profiling must demonstrate the bottleneck before changing code style.

## 9. Projection: Keep Only the Fields Needed

An event might contain:

```ts
type EventRecord = Readonly<{
  id: string;
  userId: string;
  timestampMs: number;
  category: string;
  amountVnd: number;
  rawPayload: Record<string, unknown>;
  debugInfo: string;
}>;
```

If a dashboard only needs totals by category over 5 minutes, the internal structure can be:

```ts
type CompactMetric = Readonly<{
  timestampMs: number;
  categoryCode: number;
  amountVnd: number;
}>;
```

Projection can reduce both the number of retained fields and the volume of data touched on the hot path. Still, you must retain enough to:

- Compute metrics according to the contract.
- Handle late events, duplicates, or corrections if required.
- Reconcile/replay when needed.
- Comply with data retention and privacy rules.
- Decode category codes with the matching schema/version.

**Projection is a decision about which data truly needs to stay alive; it is not trimming required output just to make benchmarks look better.**

### 9.1. Using Category Codes

If categories have a small set of values, dictionary encoding can replace repeated strings with numeric codes. You must maintain the dictionary and version, ensuring codes are never misinterpreted after a schema change.

### 9.2. Pushing Projection Early

You can query only the needed columns from the database or select specific fields at the API boundary. This reduces network bytes, parsing, and live set size. However, the decoder must still validate properly at untrusted data boundaries; do not skip validation just to reduce allocations.

## 10. AoS, SoA, Typed Arrays, and Per-Entity Objects

**AoS — Array of Structures:**

```ts
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const particles: Particle[] = [
  { x: 0, y: 0, vx: 1, vy: 2 },
  { x: 5, y: 6, vx: 3, vy: 4 }
];
```

**SoA — Structure of Arrays:**

```ts
type ParticleColumns = {
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
  count: number;
};

const columns: ParticleColumns = {
  x: new Float32Array([0, 5]),
  y: new Float32Array([0, 6]),
  vx: new Float32Array([1, 3]),
  vy: new Float32Array([2, 4]),
  count: 2
};
```

SoA with typed arrays can reduce per-entity object count and keep numeric data contiguous. It can also improve spatial locality for systems that read only a few columns.

### 10.1. Additional Costs of SoA

- Columns must stay synchronized in active element count and entity order.
- Insert/delete/sort must update all columns together.
- Stable IDs must be decoupled from physical positions when slots can be reused.
- Optional columns require a validity bitmap or contracted sentinel.
- Growing buffers incurs copy cost and peak memory.
- AoS ↔ SoA conversion has CPU, GC, and memory costs.
- Typed arrays have fixed numeric ranges; `Float32Array` can introduce rounding.

### 10.2. Raw Numeric Capacity

Four `Float32Array` columns for `N` entities:

\[
M_{\mathrm{numeric}} = 4 \times 4 \times N = 16N\ \text{bytes}
\]

With one million entities, the four numeric backing buffers take about 16,000,000 bytes, roughly 15.26 MiB, excluding view objects, IDs, indices, spare capacity, and other data.

You cannot compare this against a single generic JavaScript object size without measuring on the actual engine.

### 10.3. SoA and SIMD

SoA can support sequential-access loops and create favorable conditions for the compiler/JIT or SIMD libraries. However, merely using `Float32Array` **does not prove the CPU is executing SIMD instructions**. If parsing/packing/serialization dominates total time, optimizing the compute kernel may have little end-to-end impact.

## 11. Optimize Data Lifetime Before Object Count

Suppose there are two directions:

- **Direction A:** keep one million events in RAM, but replace objects with smaller numeric columns.
- **Direction B:** keep only per-minute aggregates in RAM, while storing raw events in durable storage when needed.

If the dashboard contract only requires aggregates, Direction B can reduce the live set by orders of magnitude. Direction A still exhibits unbounded growth over time if there is no eviction.

Here is a useful priority order:

1. Identify what data truly needs to be kept alive.
2. Establish a lifetime/retention policy.
3. Bound concurrency and backlogs.
4. Choose a layout that fits the access pattern.
5. Only then optimize temporary allocations on the hot path.

**Reducing unnecessary long-lived retention usually matters more than counting individual temporary objects; however, only profiling reveals the real bottleneck.**

## 12. Cache: Retain Data Within Limits and With Reason

A cache trades memory for time. A good cache must specify **what to keep, how much at most to keep, and when to evict**.

### 12.1. Unbounded Cache

```ts
const cache = new Map<string, object>();

function remember(requestId: string, value: object): void {
  cache.set(requestId, value);
}
```

If `requestId` is always new, the Map grows with every request. The GC does not collect values in the Map because they remain reachable.

### 12.2. Entry-Bounded Cache

```ts
class BoundedCache<K, V> {
  private readonly data = new Map<K, V>();

  constructor(private readonly maxEntries: number) {
    if (!Number.isSafeInteger(maxEntries) ||
        maxEntries <= 0) {
      throw new RangeError("maxEntries must be positive");
    }
  }

  get(key: K): V | undefined {
    if (!this.data.has(key)) return undefined;

    const value = this.data.get(key) as V;

    // Move the recently read entry to the end of the Map.
    this.data.delete(key);
    this.data.set(key, value);
    return value;
  }

  set(key: K, value: V): void {
    this.data.delete(key);
    this.data.set(key, value);

    while (this.data.size > this.maxEntries) {
      const oldest = this.data.keys().next().value as K;
      this.data.delete(oldest);
    }
  }

  delete(key: K): boolean {
    return this.data.delete(key);
  }

  clear(): void {
    this.data.clear();
  }

  size(): number {
    return this.data.size;
  }
}
```

This is an LRU model based on Map insertion order. The cache bounds entry count, **not byte count**, because a single value might contain a very large payload.

### 12.3. Byte Budget, TTL, and Invalidation

A production cache may need:

- `maxEntries` and `maxBytes`.
- Weighted size per value, with a defined estimation rule.
- TTL based on data source and access time.
- Invalidation when config/schema/records change.
- Partitioning by user/session/tenant if access control requires it.
- Metrics for hit/miss, evictions, and peak retained bytes.

TTL alone does not guarantee a small cache if expired entries are not purged or if keys arrive faster than the eviction policy removes them.

### 12.4. Cache Versioning

If a cache stores data decoded under a schema, keys should include a version or be invalidated when the schema changes. Otherwise, stale data could be served as current data just to save a few parses.

## 13. Closures, Event Listeners, and Hidden Reference Retention

Not every reference sits visibly inside a Map. Closures, subscriptions, timers, queues, or callbacks can also retain data.

### 13.1. Long-Lived Listeners Retaining Objects

```ts
type Listener<T> = (value: T) => void;

class Emitter<T> {
  private readonly listeners = new Set<Listener<T>>();

  subscribe(listener: Listener<T>): () => void {
    this.listeners.add(listener);

    return () => {
      this.listeners.delete(listener);
    };
  }

  emit(value: T): void {
    for (const listener of this.listeners) {
      listener(value);
    }
  }
}
```

Callers should retain the unsubscribe function and invoke it when the session/component ends:

```ts
const unsubscribe = emitter.subscribe((event) => {
  consume(event);
});

// When the session or component lifecycle ends:
unsubscribe();
```

If a listener closes over a large object, a long-lived emitter can keep that object alive. Clearing a local variable in the caller is not enough while the callback remains in `listeners`.

### 13.2. Timers and Pending Promises

Timers, pending Promises, and event queues can keep closures and data alive until callbacks run or are cancelled. Determine:

- Is there a cancel or unsubscribe API?
- What are the deadline and retry limits?
- Does the closure need the full data object, or can it hold just an ID?
- Does session teardown clean up all associated callbacks?

### 13.3. Legitimate Retention Differs From a Leak

A subscription belonging to an active session is legitimate retention. A listener from an expired session still held by the emitter is unintended retention.

## 14. Sliding Window: Ring Buffer Instead of Storing All History

If only the most recent 60 samples are needed, keeping the entire history serves no part of the contract.

```ts
class RingOfSamples {
  private readonly values: Float64Array;
  private next = 0;
  private used = 0;

  constructor(capacity: number) {
    if (!Number.isSafeInteger(capacity) || capacity <= 0) {
      throw new RangeError("capacity must be positive");
    }
    this.values = new Float64Array(capacity);
  }

  push(value: number): void {
    if (!Number.isFinite(value)) {
      throw new RangeError("Value must be finite");
    }

    this.values[this.next] = value;
    this.next = (this.next + 1) % this.values.length;
    this.used = Math.min(this.used + 1, this.values.length);
  }

  snapshotOldestFirst(): number[] {
    const result: number[] = [];
    const start = (
      this.next - this.used + this.values.length
    ) % this.values.length;

    for (let i = 0; i < this.used; i++) {
      result.push(
        this.values[(start + i) % this.values.length]
      );
    }
    return result;
  }

  size(): number {
    return this.used;
  }
}
```

Properties:

- Backing buffer memory is `O(capacity)`, independent of total `push` calls.
- Appending a value takes `O(1)` time.
- Snapshotting creates a new array containing valid values.
- When full, the oldest value is overwritten.

If a **time-based** window is required rather than a sample-count window, timestamps and an expiration policy for out-of-window samples must be added. A count-based ring buffer does not do this automatically.

### 14.1. Ring Buffers Still Need a Memory Budget

Never use an untrusted capacity from a request to allocate an enormous buffer. Validate against product limits, such as max samples per session and max concurrent sessions.

## 15. Streaming and Batch Processing With Backpressure

An approach prone to high peaks:

```ts
async function collectBeforePersist<T>(
  source: AsyncIterable<T>,
  persistRows: (rows: readonly T[]) => Promise<void>
): Promise<void> {
  const allRows: T[] = [];

  for await (const row of source) {
    allRows.push(row);
  }

  await persistRows(allRows);
}
```

If the source is large or unbounded, `allRows` grows without limit.

### 15.1. Processing in Batches

```ts
async function processInBatches<T>(
  source: AsyncIterable<T>,
  batchSize: number,
  persist: (batch: readonly T[]) => Promise<void>
): Promise<void> {
  if (!Number.isSafeInteger(batchSize) || batchSize <= 0) {
    throw new RangeError("Invalid batchSize");
  }

  let batch: T[] = [];

  for await (const item of source) {
    batch.push(item);

    if (batch.length === batchSize) {
      const ready = batch;
      batch = [];
      await persist(ready);
    }
  }

  if (batch.length > 0) {
    await persist(batch);
  }
}
```

This approach:

- Pulls further from the iterator only after `await persist` completes at each full batch.
- Avoids materializing the entire stream into an array.
- Holds at most `batchSize` items in the consumer batch, plus any other data already referenced.

However, it **does not guarantee constant memory across the entire pipeline**. Upstream producers, network libraries, intermediate queues, and sinks can still buffer without bounds. You must verify end-to-end.

### 15.2. Batch Size and Trade-offs

| Small batch | Large batch |
| --- | --- |
| Smaller working set | Can improve throughput |
| Faster response/abort | Lower function-call/transaction overhead |
| More I/O calls | Higher memory peak and batch latency |
| Can incur orchestration overhead | Can hit GC spikes or OOM |

There is no universally optimal default batch size. Measure throughput, p95 latency, peak heap/RSS, and recovery behavior when the sink is slow.

### 15.3. Retries Must Have a Quota

If `persist` fails, specify:

- Is the batch kept in RAM while retrying?
- Maximum pending batches?
- Retry count, deadline, and backoff?
- Is there an idempotency key so retries do not write duplicates?
- How is uncommitted data handled on shutdown?

An unbounded retry queue can undo all benefits of streaming.

### 15.4. Backpressure and Admission Control

When input rate exceeds sustained processing rate, queues grow. Options:

- Pause/slow upstream reads.
- Limit concurrent consumers.
- Return overload/retry-after per the API contract.
- Spill pending items to quota-bounded storage.
- Sample or drop data according to policy if business requirements permit.

Never fix overload with an unbounded pending array.

## 16. Ownership: Who May Hold, Mutate, and Release a Buffer?

A memory management design must answer:

1. Who allocates the buffer?
2. Who has read access, and who has write access?
3. May the caller retain a view after the callback returns?
4. When is the buffer recycled, detached, or grown?
5. When is an independent copy required?
6. Can ownership be transferred across workers?

### 16.1. `subarray` and `slice`

```ts
const bytes = new Uint8Array([10, 20, 30, 40]);

const view = bytes.subarray(1, 3);
const copy = bytes.slice(1, 3);

view[0] = 99;

console.log(bytes[1]); // 99: shares backing buffer
console.log(copy[0]);  // 20: independent copy
```

- `subarray` creates a view sharing the backing buffer without copying payload.
- `slice` copies element data into a separate buffer.
- A view can read overwritten data if a workspace reuses buffers.
- Long-lived snapshots should copy or follow an ownership contract guaranteeing immutability.

### 16.2. `Readonly` Does Not Make a Typed Array Immutable

```ts
const state: Readonly<{ values: Float32Array }> = {
  values: new Float32Array([1, 2])
};

state.values[0] = 7; // Elements can still be mutated.
```

`Readonly` restricts property reassignment at the type level; it does not prevent element mutation in typed arrays. Encapsulation, copying, or an explicit ownership protocol is needed.

### 16.3. Defining the Release Point

Valid termination events include:

- Batch persisted successfully.
- Request completed or aborted.
- Frame render finished and barrier passed.
- Session logout/timeout.
- Job completed or cancelled.
- Cache entry expired/invalidated.

Without an explicit termination point, retention can silently stretch indefinitely.

## 17. Buffer Reuse, Preallocation, and Capacity

If a system needs a buffer of the same shape across many frames, it can keep a workspace and reuse it.

```ts
class SumWorkspace {
  private scratch = new Float64Array(0);

  ensureCapacity(size: number): Float64Array {
    if (!Number.isSafeInteger(size) || size < 0) {
      throw new RangeError("Invalid size");
    }

    if (this.scratch.length < size) {
      const capacity = Math.max(
        size,
        this.scratch.length * 2,
        4
      );
      this.scratch = new Float64Array(capacity);
    }

    return this.scratch.subarray(0, size);
  }
}
```

Benefit: when `size` is smaller than capacity, allocating a new backing buffer can be avoided. Trade-offs:

- Large buffers stay alive between runs even when unused.
- Callers retaining a view too long may read overwritten data.
- Two concurrent tasks can overwrite each other's workspace.
- Growing allocates a new buffer while old views still point to the old buffer.

**Contract:** views from the workspace are valid only during the published compute phase; callers needing long-term retention must copy.

### 17.1. Capacity Differs From Active Length

\[
\text{utilization} =
\frac{\text{active elements}}{\text{capacity}}
\]

A store with capacity for one million elements but only 100,000 active elements may still retain the full backing buffer. Over-reserving avoids reallocation but consumes RAM; measure peak active count and growth frequency.

### 17.2. Growing Has a Memory Peak

When growing a typed array:

1. Allocate the new backing buffer.
2. Copy the old data.
3. Update the active reference.
4. The old buffer is reclaimed only once it is no longer reachable.

If the old buffer is 200 MB and the new one is 400 MB, copying may require at least 600 MB for the two buffers combined, excluding other data. That peak can trigger OOM even though steady-state memory after growth is only 400 MB.

### 17.3. Growing Capacity by a Factor

Allocating space for just one extra element each time capacity runs out can cause massive total copied bytes. A growth factor reduces copy frequency at the cost of reserved spare memory. Choose the factor based on growth patterns and real memory budgets, rather than assuming one magic constant.

## 18. Object Pooling: Requires Evidence, Not Reflex

An object pool retains objects for reuse instead of creating new ones. It can reduce allocation rate while increasing live set size and lifecycle complexity.

### 18.1. When Pooling Can Help

- The system creates/destroys huge numbers of uniformly shaped objects.
- A profiler proves allocation or GC is genuinely the bottleneck.
- State reset is simple and tested.
- No references escape the lease after release.
- The pool has bounded capacity.
- There are no isolation issues when data belongs to different users/tenants.

### 18.2. When Pooling Can Hurt

- Small, short-lived objects are already handled efficiently by the GC.
- The pool retains many objects after a rare peak.
- Reset misses a reference field.
- Async callbacks retain references to released objects.
- The pool is used concurrently without synchronization.
- Objects retain sensitive data from a previous request.

### 18.3. Passing a Scratch Output Instead of Allocating Temporaries

```ts
type Vec2 = { x: number; y: number };

function scaleInto(
  input: Readonly<Vec2>,
  factor: number,
  output: Vec2
): void {
  output.x = input.x * factor;
  output.y = input.y * factor;
}

const scratch: Vec2 = { x: 0, y: 0 };

scaleInto({ x: 2, y: 3 }, 5, scratch);
console.log(scratch); // { x: 10, y: 15 }
```

This example illustrates an API accepting a caller-owned output buffer. It does not prove a speedup without measurement; moreover, the input object literal is still created in the example. A hot loop could accept two numeric columns instead of creating per-element objects.

### 18.4. Stale References on Pool Reuse

If a callback retains a reference to a released object and the pool issues it to a new request, the old callback can read the new data. This is the same class of lifetime bug as slot reuse in ECS.

Solutions: scope leases tightly, forbid references from escaping, use handles + generation, copy when long-lived retention is needed, or drop pooling if lifecycle cannot be enforced.

## 19. ECS and Slot/Entity Lifecycles

An ECS can use handles combining `index` and `generation` to distinguish two lifetimes sharing the same slot.

```text
T1: entity A = (index=12, generation=4)
T2: destroy A, clear component/index
T3: slot 12 is reused
T4: entity B = (index=12, generation=5)

Old handle A is invalid for entity B.
```

When reusing a slot:

- Old component data must be cleared.
- Sparse/dense indices and mappings of moved entities must be updated.
- The free list must contain only slots whose cleanup is complete.
- Command buffers must store the full handle, not just the index.
- Do not retain component views across structural changes if storage can move.
- If generation has a finite bit width, define a wrap/retire/epoch strategy.

Slot reuse limits creating new structures, but lifecycle invariants must never be sacrificed just to reduce allocations.

## 20. Copy, Transfer, and Shared Memory

When passing buffers across workers or subsystems, three models have distinct semantics:

| Model | Is data copied? | Ownership |
| --- | --- | --- |
| **Copy** | Copy has separate backing memory | Both sides independent |
| **Transfer ArrayBuffer** | Backing store can move without copying payload | Sender is detached after successful transfer |
| **SharedArrayBuffer** | Multiple parties access the same region | Requires synchronization protocol and memory ordering |

### 20.1. Transferring an ArrayBuffer

In an environment with Worker APIs:

```ts
const buffer = new ArrayBuffer(1024);
const values = new Float32Array(buffer);

worker.postMessage({ buffer }, [buffer]);

// After a successful transfer, the sender's buffer is detached.
// Do not continue using values as a valid data buffer.
```

Other metadata in the message may still undergo structured cloning. Transferring a buffer does not automatically make the entire payload zero-copy if other objects or intermediate steps exist.

### 20.2. SharedArrayBuffer Is Not Automatically Safe

Sharing memory across workers requires:

- Write permissions by phase/partition or locks.
- Atomic operations/barriers where needed.
- Data-readiness signaling.
- Data format/versioning.
- Lifetime rules and handling worker crashes.
- Partitioning to avoid contention where workload permits.

Do not pick shared memory solely to avoid copying; synchronization can cost more than copying at small sizes.

## 21. Case Study: Aggregating Events by Minute

Requirement: display count and total amount by category for the **last 60 minutes**, with late-arrival and deduplication policies defined separately.

Input data:

```ts
type MetricEvent = Readonly<{
  id: string;
  timestampMs: number;
  category: string;
  amountVnd: number;
  rawPayload: unknown;
}>;
```

### 21.1. Retaining Full History

```ts
const history: MetricEvent[] = [];

function onMetricEvent(event: MetricEvent): void {
  history.push(event);
}
```

Problems:

- `history` has no eviction.
- Retains `rawPayload` even though the dashboard may only need totals.
- Queries easily end up rescanning the entire history.
- No policy for future timestamps, late events, or duplicates.

### 21.2. Aggregating Into Buckets

```ts
type Bucket = {
  count: number;
  totalAmountVnd: number;
};

type MinuteIndex = Map<string, Bucket>;
const buckets = new Map<number, MinuteIndex>();

const MILLIS_PER_MINUTE = 60_000;

function addMetricEvent(event: MetricEvent): void {
  if (
    !Number.isSafeInteger(event.timestampMs) ||
    !Number.isSafeInteger(event.amountVnd) ||
    event.amountVnd < 0 ||
    typeof event.category !== "string" ||
    event.category.length === 0
  ) {
    throw new RangeError("Invalid metric");
  }

  const minute = Math.floor(
    event.timestampMs / MILLIS_PER_MINUTE
  );

  let byCategory = buckets.get(minute);

  if (byCategory === undefined) {
    byCategory = new Map<string, Bucket>();
    buckets.set(minute, byCategory);
  }

  const current = byCategory.get(event.category) ?? {
    count: 0,
    totalAmountVnd: 0
  };

  const nextCount = current.count + 1;
  const nextTotal =
    current.totalAmountVnd + event.amountVnd;

  if (!Number.isSafeInteger(nextCount) ||
      !Number.isSafeInteger(nextTotal)) {
    throw new RangeError("Bucket exceeds safe integer range");
  }

  byCategory.set(event.category, {
    count: nextCount,
    totalAmountVnd: nextTotal
  });
}
```

This is a conceptual example. Production requires adding **timestamp validation against the current window and lateness bounds**, ID-based deduplication if contracted, category versioning, and handling multi-bucket updates if transactions are needed.

### 21.3. Evicting Expired Buckets

```ts
function evictOldMinutes(nowMs: number): void {
  if (!Number.isSafeInteger(nowMs)) {
    throw new RangeError("Invalid timestamp");
  }

  const currentMinute = Math.floor(
    nowMs / MILLIS_PER_MINUTE
  );
  const oldestAllowed = currentMinute - 59;

  for (const minute of buckets.keys()) {
    if (minute < oldestAllowed) {
      buckets.delete(minute);
    }
  }
}
```

This function must be called on a schedule or at appropriate boundaries; if sources are allowed to send arbitrary future timestamps, the Map can still grow without bound. Validate timestamps before inserting and bound the number of categories/buckets.

### 21.4. What Data Must Persist Outside RAM?

If audit/replay or correcting old events is required, keeping only aggregates in RAM is insufficient. Raw events can be written to durable storage under a retention policy, while the heap keeps only buckets serving live queries. Define the source of truth and backfill/reconciliation mechanisms accordingly.

### 21.5. Memory Management Implications

Aggregation may still allocate a new bucket object on each update, but the retained set scales with minutes × categories rather than total events ever received. That can be a massive improvement in **live set size**, even before optimizing temporary objects.

## 22. Memory Budget for Queues, Caches, and Concurrent Requests

Suppose:

- `C`: concurrent requests.
- `Q`: max pending batches per request.
- `B`: max payload bytes per batch.
- `K`: cache byte budget.
- `H`: baseline memory and shared data.

An assumption-based payload estimate:

\[
M_{\mathrm{payload}} \approx C \times Q \times B + K + H
\]

Add headroom for parsing, cloning, GC, native/external buffers, batch spikes, and fragmentation. A formula alone does not create an upper bound unless inputs and queues have enforced quotas.

### 22.1. Useful Limits

- Max request bytes and nesting depth.
- Max rows per batch.
- Max concurrent in-flight requests.
- Max queue length/bytes.
- Max retry attempts and backlog.
- Max cache entries/bytes/TTL.
- Max entities/components in the World.
- Max buffer capacity after preallocation.

### 22.2. Admission Control

When quotas are exceeded, the system can reject requests, throttle concurrency, apply backpressure, or spill to quota-controlled storage. Rejections/throttling must be part of the API contract and monitoring, never silent data loss.

**A limit written in documentation that is not enforced at the ingestion boundary creates no memory bound.**

## 23. Measuring the Right Kind of Memory: Heap, External, and RSS

Different metrics answer different questions:

- **Heap used:** bytes the runtime reports as actively used in its managed heap.
- **Heap total/capacity:** managed heap the runtime has reserved or is currently managing.
- **External/ArrayBuffer:** backing buffer memory or resources outside the managed heap as reported by the runtime.
- **RSS (resident set size):** process memory pages currently resident in RAM; not synonymous with live JavaScript objects alone.
- **Peak:** highest value during the measurement window; critical when containers or processes have memory limits.

In Node.js, `process.memoryUsage()` typically returns `rss`, `heapTotal`, `heapUsed`, `external`, and `arrayBuffers`. Exact meanings depend on runtime/version; it is not an API for counting allocated objects.

### 23.1. Node.js Sampling Example

```ts
type MemorySnapshot = Readonly<{
  label: string;
  timestampMs: number;
  rssBytes: number;
  heapUsedBytes: number;
  heapTotalBytes: number;
  externalBytes: number;
  arrayBufferBytes: number;
}>;

function memorySnapshot(label: string): MemorySnapshot {
  const memory = process.memoryUsage();

  return {
    label,
    timestampMs: performance.now(),
    rssBytes: memory.rss,
    heapUsedBytes: memory.heapUsed,
    heapTotalBytes: memory.heapTotal,
    externalBytes: memory.external,
    arrayBufferBytes: memory.arrayBuffers
  };
}
```

This example targets Node.js, not TypeScript running directly in arbitrary browsers. If the project needs type definitions, use the target environment's typings. `performance.now()` is suitable for monotonic elapsed timing, not wall-clock timestamps.

### 23.2. Why `heapUsed` Is Not Enough

A program can allocate large backing buffers for typed arrays or native modules. That capacity is not necessarily reflected as JavaScript object payload inside `heapUsed`. Depending on the runtime, `external`/`arrayBuffers` and RSS can tell a different story.

### 23.3. Why Before/After Snapshots Are Not Allocation Rate

Objects can be allocated, used, and reclaimed between two snapshots. A near-zero `heapUsed` delta does not prove the program performed no allocations. Measuring allocation rate requires an allocation profiler, instrumentation, or runtime-appropriate counters.

### 23.4. Why RSS May Not Drop After GC

The runtime or allocator may retain reserved memory for reuse; GC also does not always return pages to the OS immediately. Do not treat a single instance of RSS not dropping as sole proof of a leak.

## 24. Reading Memory Graphs Over Time

### 24.1. Sawtooth Around a Baseline

```text
Memory
   |
   |     /\       /\       /\
   |    /  \     /  \     /  \
   |___/    \___/    \___/    \___
   +--------------------------------> time
```

This can be normal behavior when allocations grow the heap and GC reclaims them. It is not enough by itself to conclude either excessive GC or the absence of issues.

### 24.2. Rising Baseline

```text
Memory
   |
   |                  /\   /\
   |              /\ /  \_/  \
   |         /\  /  \
   |    /\  /  \/
   |___/  \/
   +--------------------------------> time
```

If the post-collection floor rises with the number of completed requests, investigate unintended retention. However, cache warming, JIT compilation, or changing workloads can also raise the baseline temporarily before reaching a plateau.

### 24.3. Mid-Task Spike

```text
Memory
   |
   |          /\
   |         /  \
   |________/    \___________________
   +--------------------------------> time
```

A spike can come from a large batch, clone, sort, buffer growth, or concurrency burst. Low live memory afterward does not make a spike safe if it exceeds container limits.

### 24.4. Root-Cause Investigation Steps

1. Record workload size and concurrency over time.
2. Separate heap, RSS, and external memory.
3. Identify which object/type is growing.
4. Trace the root/reference path keeping those objects reachable.
5. Verify whether that data is truly still needed by the contract.
6. Locate allocation bursts, grows, or copies at peak moments.
7. Re-verify after fixing using the same workload.

## 25. Verified Allocation and Retention Benchmarks

A useful benchmark must compare identical semantics on identical data.

### 25.1. Variants to Test

| Variant | Hypothesis |
| --- | --- |
| A: `filter → map → reduce` | Readable baseline |
| B: Single-pass loop | Reduce intermediate arrays/objects |
| C: SoA for numeric columns | Reduce per-entity objects and improve locality |
| D: Reuse workspace | Reduce allocation rate |
| E: Small/large batches | Trade off throughput, latency, and peak |
| F: Bounded cache | Cap retention |
| G: Ring buffer | Live set does not grow with history |
| H: Streaming | Peak depends on batch/queue quotas |

Variants are not always interchangeable. Caches optimize repeated lookups; streaming handles large sources; SoA suits columnar loops. Benchmarks are meaningful only when comparing identical product contracts.

### 25.2. Measurement Checkpoints

1. Parse and validate.
2. Pack/allocate/grow buffers.
3. Compute.
4. Serialize/output/commit.
5. GC activity and allocation rate if supported by profiler.
6. Peak heap/RSS/external.
7. End-to-end p50/p95/p99 and throughput.
8. Retained memory after workload completion.
9. Output correctness and business invariants.

### 25.3. Before/After Time and Memory Measurement

```ts
async function measureEndToEnd(
  task: () => Promise<number>
) {
  const before = memorySnapshot("before");

  const startMs = performance.now();
  const checksum = await task();
  const elapsedMs = performance.now() - startMs;

  const after = memorySnapshot("after");

  return {
    elapsedMs,
    checksum,
    before,
    after
  };
}
```

This is a **two-snapshot** pattern; it does not measure true peak or total bytes allocated. Measuring peak requires sampling throughout the task or using dedicated profilers/telemetry.

### 25.4. Correctness Gate Before Timing

Before timing:

- Confirm both variants produce identical outputs under the contract.
- Compare aggregates, counts, IDs, and ordering when ordering matters.
- Check overflow, null/missing values, and partial failures.
- Verify no data is reused out of scope.
- If switching `Float64` to `Float32`, choose tolerance per business requirements.
- Never strip validation/serialization from production paths just to make benchmarks look good.

A variant that is "faster" because it silently drops events or fields is not an equivalent optimization.

### 25.5. Warm-Up and Multiple Samples

JIT, GC, CPU scaling, caches, and OS schedulers introduce noise. You should:

- Warm up with the same data types and distributions.
- Run multiple samples; never conclude from a single run.
- Report median and relevant percentiles for your goals.
- Alternate baseline/optimized ordering when possible.
- Measure on production-like runtime/hardware.
- Record commit, runtime version, dataset size, and seed.
- Separate cold-start and steady-state if the application cares about both.

### 25.6. Note on Forced GC

Some environments allow forcing GC for testing. This is an isolated diagnostic experiment that alters timing; do not treat forced-GC results as a production latency model. There is no universal standard manual GC API across all JavaScript runtimes.

### 25.7. Long-Running Stream Tests

A streaming pipeline may look fine after 30 seconds yet climb in memory after hours due to uncleaned retries or listeners. Run long workloads with slow sinks and injected failures to verify memory plateaus within quota.

## 26. Testing Memory Lifecycles and Retention

| Scenario | Expectation |
| --- | --- |
| Empty input | Does not allocate large regions unnecessarily |
| Small batch | Correct output; batch is not retained after commit |
| Batch exceeding quota | Rejected before dangerous allocation |
| Long stream | Backlog stays bounded; memory does not grow indefinitely |
| Cache with all-new keys | Eviction honors capacity/byte budget |
| Session ends | Listeners/timers/state are cleaned up |
| Buffer view | `subarray` is not mistaken for a snapshot |
| Buffer grow | Stale views are not used beyond lifetime |
| Pool reuse | Data from released leases is never read |
| Multi-tenant | Old data never leaks to a new tenant/request |
| ECS destroy/reuse | Generation and component cleanup work properly |
| Retry queue | Has quota, deadline, and idempotency |
| Concurrent tasks | Scratch buffers are not concurrently written against contract |
| Overflow | Out-of-range values are handled properly |
| End-to-end | Baseline and optimized variants are equivalent |

### 26.1. Property-Based Testing

For caches/pools/ECS, generate sequences of add, get, update, delete, release, reuse, and expire operations. After each operation verify:

- Entry count does not exceed published quotas.
- Deleted IDs are no longer accessible.
- Released data is never read as live data.
- Independent snapshots do not change when source buffers are written.
- All auxiliary Maps/indices remain consistent with the live set.
- Query results match a reference oracle.

Log the seed and operation sequence on failure for reproducibility.

### 26.2. Reference Model

Use a simple implementation as an oracle, and compare the same event stream across baseline and optimized variants. For example, a counting Map can serve as an oracle for an aggregating ring buffer/SoA; do not forget late events or duplicates if covered by the contract.

### 26.3. Testing Retention Over Time

Run a repeating workload with a fixed seed, periodically recording logical live entity/record counts, cache/queue entry counts, and memory snapshots. If logical record counts remain bounded while live heap climbs steadily, take heap snapshots to trace reference paths.

Do not conclude a leak from a single heap increase, nor conclude no leak just because one GC cycle dropped `heapUsed`.

## 27. Decision Matrix: How to Optimize?

| Observed symptom | Priority direction | Risk to check |
| --- | --- | --- |
| High GC time from intermediate objects | Reduce temp arrays/objects, fusion, reuse | Semantic/aliasing changes |
| Heap grows with completed requests | Check Maps, listeners, queues, snapshots | Unintended retention |
| High peak during parse/convert | Streaming/chunking, limit concurrency | Backpressure, retries |
| Fast SoA compute, slow pack | Keep SoA across systems or skip conversion | Layout/copy cost |
| Low cache hit rate, high memory | Shrink size, TTL, change policy | Cache miss latency |
| Typed array grows repeatedly | Preallocate/growth factor | Copy peak, idle capacity |
| Pool reduces GC but raises live set | Shrink pool or drop pooling | Stale references |
| Old subscriptions still hold data | Lifecycle-tied unsubscribe | Potential loss of needed events |
| Workers copy large buffers | Consider transfer or partitioning | Buffer detachment/races |
| Heavy ECS entity churn | Free lists, batch structural changes | Generation and cleanup |
| CPU profiler shows I/O bottleneck | Optimize I/O/pipeline | Pointless micro-allocations |

An optimization can improve throughput while worsening p95, increasing peak, or hurting maintainability. Decisions must be grounded in product budgets rather than a single metric.

## 28. Misconceptions to Avoid

1. **"Zero allocation guarantees speed."** False: reuse can increase branching, synchronization, and cache misses.
2. **"GC will clean up a growing Map."** False if the Map holds references and has no eviction.
3. **"Typed arrays are always smaller than objects."** No universal conclusion holds without considering engine, layout, and capacity.
4. **"JavaScript objects have a fixed size."** The language specification makes no such guarantee.
5. **"Lower `heapUsed` means RSS must drop."** They measure different things.
6. **"Before/after snapshots show the peak."** The peak may happen in between.
7. **"Non-copying views are automatically safe."** Aliasing and reuse can mutate observed data unexpectedly.
8. **"Object pooling is always better than new objects."** Pools keep data alive longer and increase lifetime risks.
9. **"Streaming always uses constant memory."** Upstream producers, retry queues, or sinks can buffer without bound.
10. **"Caches with TTL cannot leak."** TTL does not replace quotas and active expiry/invalidation.
11. **"A single loop is always equivalent to `map`/`filter`."** Only when all semantics and outputs are preserved.
12. **"SoA means SIMD is enabled."** Not automatically.
13. **"Raising the heap limit fixes retention bugs."** It only delays failure if data grows without bound.
14. **"Fewer objects means optimal performance."** You must measure CPU, GC, memory, and correctness.
15. **"Low average memory is enough."** Peaks and tail latency may be the real product limits.

## 29. Practice Exercises

### Exercise 1 — Allocation Rate

A pipeline processes 80,000 events/s. Each event by assumption creates 160 bytes of object data and 40 bytes of metadata. Estimate bytes/s. If the rate doubles, how does the magnitude change? Why is this not yet an actual measurement?

### Exercise 2 — Live Set Over Time

Events are retained on average for 3 seconds at 20,000 events/s, with an assumed 128 bytes/event payload. Estimate live payload and list omitted overheads.

### Exercise 3 — Finding Closure Retention

```ts
const listeners: Array<() => void> = [];

function startSession(data: object): void {
  listeners.push(() => console.log(data));
}
```

Why might `data` not be reclaimed after the session? Design an unsubscribe mechanism.

### Exercise 4 — Projection

Records have 18 fields, but a dashboard only displays daily order count and total amount. What minimum fields might be needed to aggregate accurately? When must raw records still be kept in durable storage?

### Exercise 5 — View or Copy?

Compare typed array `subarray` and `slice` in terms of allocation, backing buffer sharing, and safety when a caller retains data across batches.

### Exercise 6 — Ring Buffer

A system only needs the latest 500 temperature samples. Design a bounded structure and explain why active memory does not grow with total sample count. If querying by timestamp, what else is needed?

### Exercise 7 — Cache Byte Budget

A cache holds 100 entries, where an entry ranges from 1 KB to 20 MB. Why is a 100-entry limit insufficient? Propose a byte budget and handling for an entry larger than the entire budget.

### Exercise 8 — Pooling and Stale References

An object pool reissues an object right after release. An async callback still holds that object. Describe the bug and two ways to prevent it.

### Exercise 9 — Peak During Growth

A buffer currently uses 240 MB and needs to grow to 480 MB. Estimate the minimum peak for both buffers alive during copying, excluding overhead. How can OOM risk be reduced?

### Exercise 10 — End-to-End Benchmark

Compare `filter → map → reduce` against a single loop. Design fixed inputs, a correctness gate, warm-up, sample counts, GC/heap/RSS metrics, and a fair way to include parse/serialize costs.

### Exercise 11 — Streaming and Retries

A consumer uses 1,000-record batches. The sink loses connectivity for 10 minutes while the producer keeps pushing data. Why can the consumer OOM despite a streaming design? Propose backpressure, quotas, and a retry policy.

### Exercise 12 — Optimization Decision

A new variant cuts temporary objects by 40%, yet increases live heap by 30%, does not improve p95, and makes code more complex. Should it be kept? List missing information needed to decide.

<details>
<summary>Answer Hints</summary>

**Exercise 1.** 200 bytes/event × 80,000 events/s = 16,000,000 bytes/s (~16 MB/s); doubling yields ~32 MB/s. This is based on assumed sizes; it does not reflect actual engine allocation behavior and overhead.

**Exercise 2.** 20,000 × 3 × 128 = 7,680,000 bytes payload, roughly 7.32 MiB. Excludes object headers, references, capacity, Maps/indices, temporary buffers, and runtime memory.

**Exercise 3.** The global array retains the closure, which retains `data`. The registration function should return an unsubscribe handle or use a session registry to clean up callbacks when sessions expire.

**Exercise 4.** You may need date/timestamp with timezone, amount, status, currency, and deduplication rules. Raw records are needed in storage when audit, correction, drill-down, reconciliation, or retention compliance is required.

**Exercise 5.** `subarray` creates a shared view without copying payload; `slice` copies elements into an independent buffer. Long-lived callers should copy or follow an ownership contract preventing reuse of the source region.

**Exercise 6.** Use a ring of capacity 500, overwriting oldest elements when full; memory is `O(500)`. For timestamp queries, store timestamps with values and evict by time or use time buckets.

**Exercise 7.** 100 × 20 MB can reach ~2 GB payload. Require max bytes/weighted size and evict when exceeding budget; do not cache entries larger than the budget or use alternative storage.

**Exercise 8.** The old callback can observe data from the new request. Scope leases strictly, forbid escaping references, use handles+generations, copy retained data, or remove pooling.

**Exercise 9.** Both buffers occupy at least 720 MB during copy, excluding overhead. You can chunk/stream, limit concurrency and growth policy, preallocate carefully, and avoid retaining old views.

**Exercise 10.** Use identical inputs and output contracts, verify output/overflow first; warm up, collect multiple samples, measure compute-only and end-to-end, GC/peak RSS/heap. Parsing/serialization must be accounted symmetrically.

**Exercise 11.** If upstream/retry queues hold pending batches without bounds, memory grows. Pause reads when the sink stalls, cap backlog and concurrency, persist pending batches to quota-bounded storage, and set deadlines and idempotency.

**Exercise 12.** Do not keep it merely for fewer temporary objects. Need throughput, GC time, peak RSS, p95/p99, real workload, memory budget, and maintenance cost. Without tangible benefit, the clearer baseline is preferable.

</details>

## 30. Checklist Before Changing a Memory Strategy

### Data Contract

- [ ] Identify what data must stay alive, who owns it, and when it expires.
- [ ] Caches, queues, buffers, and subscriptions have retention policies.
- [ ] Bounds exist on element count, bytes, or time where needed.
- [ ] Distinguish regenerable data from data requiring durable storage.
- [ ] Correctness/ordering/overflow verified after projection/batching.
- [ ] Copy, view, transfer, and shared memory have clear ownership.

### Allocation Path

- [ ] Actually profiled temporary objects/arrays/buffers.
- [ ] Have a baseline with identical semantics.
- [ ] Did not drop required outputs just to reduce allocations.
- [ ] Did not keep temporary buffers alive longer than needed.
- [ ] Pools/workspaces have bounds and reuse policies.
- [ ] Tested stale references, double-release, and use-after-reuse.

### Operational Observability

- [ ] Measured heap used, RSS, and external/ArrayBuffer where appropriate.
- [ ] Accounted for peak memory and container headroom.
- [ ] Have allocation profiles or equivalent metrics.
- [ ] Tracked GC time and p50/p95/p99 latency.
- [ ] Tested long streams, slow sinks, and backlogs.
- [ ] Enforced concurrency, batch, cache, and retry quotas.
- [ ] Compared compute-only against end-to-end.

### Decision

- [ ] Benefits are clear on target runtime/hardware.
- [ ] Added complexity and lifetime bug risks are acceptable.
- [ ] Memory lifecycle regression tests are in place.
- [ ] Documentation states when buffers/views become invalid.
- [ ] Variants without demonstrated benefit have been removed.

## 31. Glossary and Summary

- **Allocation:** reserving memory for a new object or structure.
- **Allocation rate:** amount of memory allocated per unit of time.
- **Live set:** dataset still needed/alive within a defined scope.
- **Retained set:** data still referenced and kept alive.
- **Reachability:** ability to reach an object from runtime roots.
- **Garbage collection (GC):** mechanism reclaiming unreachable objects.
- **Memory pressure:** memory/GC strain from allocation, retention, or peaks.
- **Heap used:** portion of the managed heap the runtime reports as in use.
- **RSS:** resident set size; not synonymous with live JS heap alone.
- **External memory:** data regions outside the managed heap.
- **Peak memory:** highest memory level observed during the measurement window.
- **Capacity:** number of elements a structure can hold before growing.
- **Active length:** number of meaningful elements within capacity.
- **Object pool:** store of reusable objects governed by a lifecycle.
- **Scratch buffer:** temporary memory region used for computation.
- **Copy:** duplicate in an independent memory region.
- **View:** window into a potentially shared memory region.
- **Transfer:** transferring ownership of a backing buffer.
- **Backpressure:** throttling upstream rate when downstream is slow.
- **Retention policy:** rules bounding which data must be kept.
- **Projection:** keeping only fields required by the contract.
- **SoA:** Structure of Arrays, storing each field in a separate column.
- **ECS:** Entity–Component–System.
- **SIMD:** processing multiple data lanes of the same type via one instruction.
- **Lifetime contract:** contract defining when a value, view, or handle remains valid.

**Conclusion:** Object allocation cost and live set size are two distinct axes of memory management. Reducing temporary objects can ease GC pressure, but it will not fix an unbounded cache or queue. Conversely, projection, retention policies, and streaming can dramatically shrink the live set even when every event still creates objects. Define lifecycles and ownership, bound retained data, verify outputs, and then measure allocation rate, heap, RSS, peak, and end-to-end latency. Keep optimizations such as SoA, buffer reuse, or pooling only when benefits are verified and do not introduce correctness risks or unnecessary complexity.
