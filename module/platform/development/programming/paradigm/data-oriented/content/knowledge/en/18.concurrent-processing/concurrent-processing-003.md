# Partitioning by Index Range, Key, or Work Batch

When processing must run over hundreds of thousands or millions of elements, asking "can we use multiple workers?" is only the starting point. The more important design questions are: **which data is each worker allowed to process, by what criteria is the work split, do workers depend on one another, and how are results combined?** Splitting work without a contract can look faster on sample data while dropping records, double-processing items, violating ordering, or introducing race conditions in production.

In **Data Oriented Programming (DOP)**, we start from the data and the transformations to perform. A collection of elements can be split into **index ranges** for independent scanning; events can be partitioned by **business key** to keep the same key at a single processor; or tasks with uneven runtimes can be grouped into **work batches** and dynamically dispatched to workers. Each strategy addresses a different kind of dependency and carries trade-offs in locality, load balance, memory, ordering, and synchronization overhead.

This lesson belongs to the **Concurrent Processing** chapter in the **DATA_ORIENTED_PROGRAMMING** module. Following the module's focus, we need explicit data contracts, controlled mutation, and separation of processing from data representation, while understanding the impact of memory layout, locality, ECS, batch processing, and SIMD. This topic focuses on **choosing work-partitioning boundaries** so both correctness and performance can be verified independently.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **concurrency**, **parallelism**, batching, and **SIMD** without conflating them.
2. Partition a dataset into non-overlapping half-open intervals `[begin, end)` covering all elements.
3. Use a stable key to route related records to **the same partition**, and state the conditions required to preserve per-key ordering.
4. Design work batches and a **bounded-concurrency queue** when per-item costs vary.
5. Explain **data ownership**, local results, merge phases, snapshots, backpressure, retries, and idempotency.
6. Recognize **skew/hot keys**, memory contention, false sharing, changing worker counts, and distributed state issues.
7. Write TypeScript code illustrating splitting, routing, and checked aggregation without mistaking `Promise.all` for parallel CPU execution.
8. Measure end-to-end speed and correctness using representative data, key distributions, and update rates.

## 2. Separating Four Frequently Confused Concepts

| Concept | Meaning | Example |
|---|---|---|
| **Concurrency** | Managing multiple tasks so their lifetimes interleave or overlap in time. | Handling many I/O requests asynchronously. |
| **Parallelism** | Actually executing multiple tasks simultaneously on separate compute units. | Multiple CPU threads or worker processes processing array segments. |
| **Batching** | Grouping multiple elements/tasks to cut overhead and leverage nearby data. | One batch of 10,000 elements instead of 10,000 tiny calls. |
| **SIMD** | A single vector instruction applying the same operation across multiple data lanes. | Adding four or eight pairs of numbers in one vector operation. |

One program can use **all four**: receiving requests asynchronously, splitting an array into chunks across multiple threads, processing in batches per thread, and having the compiler emit SIMD. However, using `async` or `Promise.all` in JavaScript **does not create CPU parallelism on its own**: ordinary synchronous compute callbacks still run on the main JavaScript thread unless offloaded to workers/threads/processes.

### Illustrating the Two Stages of Organization

~~~mermaid
flowchart TD
    A["Input: dataset with contract"] --> B["Partition / dispatch"]
    B --> C["Worker 0: private data"]
    B --> D["Worker 1: private data"]
    B --> E["Worker N: private data"]
    C --> F["Partial result 0"]
    D --> G["Partial result 1"]
    E --> H["Partial result N"]
    F --> I["Validate + merge + publish"]
    G --> I
    H --> I
~~~

The **partitioning** stage handles ownership and distribution; **workers** perform the transformation; the **merge** stage ensures results satisfy the contract. These are three distinct responsibilities.

## 3. Determine Independence Before Partitioning

A unit of work can only run independently once its read and write data have been clearly identified.

Example:

~~~text
out[i] = input[i] * gain + bias
~~~

Each `out[i]` needs only `input[i]` and immutable parameters. If workers write **non-overlapping slices of `out`**, computation can be split by index without locking every element.

Conversely:

~~~text
balance = balance + event.amount
if balance < 0: reject event
~~~

Two events on the same account can be **order-dependent** and mutate the same balance. Splitting them arbitrarily across two workers without coordination lets both see the same old balance and make wrong decisions.

### Starting with a Read/Write Matrix

| Operation | Reads | Writes | Potential independence |
|---|---|---|---|
| Normalize numbers in array | `input[i]`, params | `out[i]` | Independent per `i` if write regions are disjoint. |
| Sum by group | Rows in a group | Local totals | Can be partitioned, provided merge obeys aggregation rules. |
| Update device state | Events for `deviceId`, device state | Device state | Independent across keys; usually needs ordering within a key. |
| Process money transfer | Two accounts and ledger | State of both accounts | Not automatically independent just by partitioning on one key. |
| Collision simulation | Nearby entities | Collision state/pairs | Cross-partition interaction; requires exchange phase or coordination. |
| Generate independent thumbnails | Each file and config | Each output file | Can be split into tasks; task durations vary widely. |

A partitioning contract should explicitly state the **unit of ownership**, **whether inputs are immutable or mutable**, **ordering constraints**, and **how results are published**.

## 4. Comparing Three Partitioning Approaches

| Criterion | **Index range** | **By key** | **Work batch** |
|---|---|---|---|
| Unit of split | Positions in an ordered collection. | All records sharing a logical key. | Tasks/batches with individual execution costs. |
| Primary goal | Sequential scans and writing private output slices. | Co-locating data/state for the same key. | Load balancing and bounding in-flight work. |
| Best suited for | Arrays, tensors, columns, uniform ECS chunks. | Account/device event streams, per-key state. | Files, I/O requests, uneven jobs. |
| Key risks | Load skew if element costs differ. | Hot keys, rebalancing, per-key ordering. | Queue overhead, retries, duplicate tasks, out-of-order arrivals. |
| Merge approach | Reassemble by range or original index. | Combine partitions / persist per-key state. | Collect by task ID, check errors, and commit. |
| Locality | Usually good on contiguous data. | Depends on hashing and state layout. | Depends on task size and per-task locality. |

These are three **work-distribution strategies**, not mutually exclusive choices: you can **hash by key → batch queues → dispatch batches to workers**, or slice an ECS chunk by index range inside a single worker.

## 5. Approach 1 — Partitioning by Half-Open Index Range

For a collection of `n` elements indexed `0..n-1`, create ranges:

\[
[b_0,e_0),\ [b_1,e_1),\ldots,[b_{k-1},e_{k-1}).
\]

A **half-open interval** `[begin, end)` includes `begin` and **excludes `end`**. It reduces off-by-one (`+1/-1`) mistakes and matches standard array iteration:

~~~typescript
for (let i = begin; i < end; i++) {
  // Process element i.
}
~~~

### Four Invariants of Range Splitting

1. **In bounds:** `0 <= begin <= end <= n`.
2. **Non-overlapping:** each index belongs to at most one range.
3. **Complete coverage:** every index from `0` to `n-1` belongs to a range (unless the contract intentionally filters).
4. **Explicit order:** if index order is needed, merging uses `begin` or original indices rather than worker completion order.

Example with `n=10` and three workers:

~~~text
Worker 0: [0, 4)  -> 0,1,2,3
Worker 1: [4, 7)  -> 4,5,6
Worker 2: [7,10)  -> 7,8,9
~~~

There are no gaps or duplicate indices; range lengths differ by at most one element.

### Balanced Split Formula by Element Count

With `k = min(n, requestedWorkers)` (when `n > 0`):

\[
q=\left\lfloor\frac{n}{k}\right\rfloor,\quad
r=n\bmod k.
\]

The first `r` ranges have length `q+1`, and the remaining ones have length `q`. This balances **element counts**, not necessarily **compute time**.

## 6. TypeScript: Planning Index Ranges and Verifying Coverage

The examples in this section only generate a **data-splitting plan** and sample output. They **do not spawn threads on their own**; a real runtime must hand the ranges to actual workers.

~~~typescript
type IndexRange = Readonly<{
  begin: number;
  end: number;
}>;

function splitIndexRanges(
  count: number,
  requestedWorkers: number
): readonly IndexRange[] {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new Error("count must be a non-negative safe integer");
  }
  if (!Number.isSafeInteger(requestedWorkers) ||
      requestedWorkers < 1) {
    throw new Error("requestedWorkers must be a positive integer");
  }
  if (count === 0) return [];

  const k = Math.min(count, requestedWorkers);
  const base = Math.floor(count / k);
  const remainder = count % k;
  const ranges: IndexRange[] = [];
  let cursor = 0;

  for (let worker = 0; worker < k; worker++) {
    const size = base + (worker < remainder ? 1 : 0);
    ranges.push({ begin: cursor, end: cursor + size });
    cursor += size;
  }
  return ranges;
}

console.log(splitIndexRanges(10, 3));
// [{begin:0,end:4}, {begin:4,end:7}, {begin:7,end:10}]
console.log(splitIndexRanges(2, 5));
// [{begin:0,end:1}, {begin:1,end:2}]
console.log(splitIndexRanges(0, 4)); // []
~~~

### Verifying Full Range Coverage

~~~typescript
function checkRangeCoverage(
  count: number,
  ranges: readonly IndexRange[]
): void {
  let cursor = 0;
  for (const range of ranges) {
    if (!Number.isSafeInteger(range.begin) ||
        !Number.isSafeInteger(range.end) ||
        range.begin !== cursor ||
        range.end <= range.begin ||
        range.end > count) {
      throw new Error("Invalid, overlapping, or gapped range");
    }
    cursor = range.end;
  }
  if (cursor !== count) {
    throw new Error("Dataset not fully covered");
  }
}

checkRangeCoverage(10, splitIndexRanges(10, 3));
checkRangeCoverage(0, []);
~~~

This function expects ranges **ordered by contiguous start**, matching the plan generated by `splitIndexRanges`. If receiving unordered ranges, normalize and check for overlaps before using them.

### Why `workers > n` Should Not Create Empty Ranges

With two elements and eight workers, create only two non-empty ranges and leave the remaining workers idle. A million empty workers will not make computation faster; they only add overhead if spawned.

When `n=0`, the result is an empty range list and no worker needs to run on nonexistent elements.

## 7. Processing Ranges and Merging Results in Order

With the formula:

\[
\operatorname{out}[i]=\operatorname{input}[i]\cdot a+b,
\]

each worker can produce an independent output segment. Below is a **synchronous kernel** illustrating the task interface; a separate dispatch mechanism can offload it to real workers.

~~~typescript
type RangeResult = Readonly<{
  range: IndexRange;
  values: Float64Array;
}>;

function calculateRange(
  input: Float64Array,
  range: IndexRange,
  gain: number,
  bias: number
): RangeResult {
  if (!Number.isFinite(gain) || !Number.isFinite(bias) ||
      !Number.isSafeInteger(range.begin) ||
      !Number.isSafeInteger(range.end) ||
      range.begin < 0 ||
      range.end > input.length ||
      range.end <= range.begin) {
    throw new Error("Invalid input or range");
  }

  const values = new Float64Array(range.end - range.begin);
  for (let i = range.begin; i < range.end; i++) {
    const value = input[i];
    if (!Number.isFinite(value)) {
      throw new Error("Non-finite input value");
    }
    const computed = value * gain + bias;
    if (!Number.isFinite(computed)) {
      throw new Error("Non-finite output value");
    }
    values[i - range.begin] = computed;
  }
  return { range, values };
}

function mergeRangeResults(
  count: number,
  parts: readonly RangeResult[]
): Float64Array {
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new Error("Invalid count");
  }
  const output = new Float64Array(count);
  const written = new Uint8Array(count);

  for (const part of parts) {
    const { begin, end } = part.range;
    if (!Number.isSafeInteger(begin) ||
        !Number.isSafeInteger(end) ||
        begin < 0 || end > count ||
        end <= begin || part.values.length !== end - begin) {
      throw new Error("Invalid RangeResult");
    }
    for (let i = begin; i < end; i++) {
      if (written[i]) {
        throw new Error("Two results wrote to the same index");
      }
      output[i] = part.values[i - begin];
      written[i] = 1;
    }
  }

  for (let i = 0; i < count; i++) {
    if (!written[i]) throw new Error("Missing result at " + i);
  }
  return output;
}

const input = new Float64Array([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
const ranges = splitIndexRanges(input.length, 3);
const parts = ranges.map(r => calculateRange(input, r, 2, 1));
const result = mergeRangeResults(input.length, parts);
console.log(Array.from(result));
// [3,5,7,9,11,13,15,17,19,21]
~~~

`ranges.map(...)` here **runs synchronously on the same JavaScript thread**, not across three CPU workers. The key takeaway is that **the partitioning plan, pure per-range calculation, and verified merge** are cleanly separated; the runtime can swap the dispatch layer without changing the output contract.

### Writing to a Shared Buffer or Returning Local Results?

Both strategies can be valid:

- **Private results:** each worker owns a slice buffer, then the controller copies it into `[begin,end)`. Easy to verify, at the cost of copying and temporary allocations.
- **Shared output buffer:** worker `j` writes only `out[begin_j..end_j)`, touching nothing else. Eliminates copies, but requires environment-appropriate shared memory and publication synchronization.

In JavaScript, transferring an `ArrayBuffer` passes ownership and detaches the buffer on the sender; `SharedArrayBuffer` lets multiple workers access the same memory, requiring explicit write boundaries, publication order, and environment capability checks. In browsers, `SharedArrayBuffer` also depends on security headers / cross-origin isolation. Never assume visibility of a shared buffer guarantees concurrent updates are safe.

## 8. When Is Index-Range Partitioning a Good Choice?

**Favorable candidates** typically have:

- Data stored in contiguous arrays/columns.
- Roughly uniform work per element.
- Independent iterations or reads against an immutable snapshot.
- Each worker writing to a non-overlapping output region.
- Simple index-based reassembly with no order-dependent side effects.

Examples: tiled image transforms, numeric column filtering, computing positions from velocities for independent entities, vector feature extraction, and array normalizations.

### When Element Counts Are Equal but Work Is Unequal

~~~text
10,000 elements:
  9,999 elements take 1 unit of work
  1 special element takes 10,000 units of work
~~~

If split into four equal ranges by **element count**, the range containing the special element still takes much longer than the others. Total time is usually dictated by the slowest worker. Solutions include **smaller chunks or a dynamic work queue**, rather than adding workers or keeping a few huge ranges.

## 9. Approach 2 — Partitioning by Logical Key

In event streams, records belonging to the same entity often need to **read and write shared state**.

~~~text
device-01: event seq=101, 102, 103
device-02: event seq=8, 9
device-03: event seq=27
~~~

If all events for `device-01` are routed to **the same partition**, the worker owning that partition can update the device's state without other workers writing concurrently.

The goal of key partitioning is a **placement constraint**:

\[
\operatorname{partition}(key) =
\operatorname{hash}(key)\bmod P.
\]

With fixed `P` and a stable hash function, records with the same key land in the same partition index.

**Landing in the same partition does not automatically guarantee correct order.** Ordering must be preserved from source into the partition queue and through the worker; if network events arrive out of order, the system also needs sequence numbers, buffering, or late-event rules.

### Keys Must Reflect the Invariant Scope

| Key | Suitable operation | When insufficient |
|---|---|---|
| `deviceId` | Independent per-device state updates. | Rules spanning multiple devices concurrently. |
| `accountId` | Sequential commands within one account. | Transfers between two accounts needing cross-key consistency. |
| `customerId` | Per-customer profiles and statistics. | Organization-wide shared quotas. |
| `sessionId` | Preserving event order within a session. | Global constraints across sessions. |

**Never pick a key just because it exists in the JSON.** Ask: "which piece of state must be owned and updated consistently as a unit?"

## 10. TypeScript: Stable Hash Routing

The following example illustrates **logical partitioning**, not parallel worker execution yet. The hash operates on string code units deterministically so identical keys/code versions map identically; this is **not a cryptographic hash**.

~~~typescript
type DeviceEvent = Readonly<{
  deviceId: string;
  sequence: number;
  temperatureC: number;
}>;

function hashDeviceKey(key: string): number {
  // 32-bit FNV-1a over UTF-16 code units of a JS string.
  let hash = 2166136261;
  for (let i = 0; i < key.length; i++) {
    hash ^= key.charCodeAt(i);
    hash = Math.imul(hash, 16777619) >>> 0;
  }
  return hash >>> 0;
}

function partitionDeviceEvents(
  events: readonly DeviceEvent[],
  partitionCount: number
): readonly (readonly DeviceEvent[])[] {
  if (!Number.isSafeInteger(partitionCount) ||
      partitionCount < 1) {
    throw new Error("partitionCount must be a positive integer");
  }
  const queues: DeviceEvent[][] = Array.from(
    { length: partitionCount },
    () => []
  );

  for (const event of events) {
    if (event.deviceId.trim() === "" ||
        !Number.isSafeInteger(event.sequence) ||
        event.sequence < 0 ||
        !Number.isFinite(event.temperatureC)) {
      throw new Error("Invalid device event");
    }
    const partition = hashDeviceKey(event.deviceId) % partitionCount;
    queues[partition].push(event);
  }
  return queues;
}

const events: readonly DeviceEvent[] = [
  { deviceId: "D-A", sequence: 1, temperatureC: 21 },
  { deviceId: "D-B", sequence: 7, temperatureC: 19 },
  { deviceId: "D-A", sequence: 2, temperatureC: 22 },
  { deviceId: "D-C", sequence: 3, temperatureC: 25 },
  { deviceId: "D-B", sequence: 8, temperatureC: 20 }
];

const queues = partitionDeviceEvents(events, 4);
console.log(queues.reduce((n, q) => n + q.length, 0)); // 5
~~~

Routing all events of a device by the same `deviceId` sends them to the same queue as long as `partitionCount` and the hash algorithm stay fixed. Hash collisions can place **multiple distinct deviceIds** in the same partition; this **does not merge the keys** because state is still keyed by individual ID.

**Key canonicalization contract:** `"D-A"` and `"d-a"` are treated as the same device only if the decoder/domain specifies canonicalization rules. Changing string encoding or the hash algorithm can alter mappings. Do not rely on this sample hash against adversarial inputs crafting hash collisions; production systems must assess DoS risk and hash policy.

## 11. Per-Key State, Ordering, and Late Events

A simple aggregation keeps the **latest value by sequence** for each device:

~~~typescript
type LatestDevice = Readonly<{
  sequence: number;
  temperatureC: number;
}>;

function latestPerPartition(
  queue: readonly DeviceEvent[]
): ReadonlyMap<string, LatestDevice> {
  const latest = new Map<string, LatestDevice>();
  for (const e of queue) {
    const old = latest.get(e.deviceId);
    if (old === undefined || e.sequence > old.sequence) {
      latest.set(e.deviceId, {
        sequence: e.sequence,
        temperatureC: e.temperatureC
      });
    } else if (e.sequence === old.sequence &&
               e.temperatureC !== old.temperatureC) {
      throw new Error("Same sequence but different payload");
    }
  }
  return latest;
}

function mergeDistinctDevicePartitions(
  partials: readonly ReadonlyMap<string, LatestDevice>[]
): ReadonlyMap<string, LatestDevice> {
  const all = new Map<string, LatestDevice>();
  for (const partial of partials) {
    for (const [id, state] of partial) {
      if (all.has(id)) {
        throw new Error("A deviceId appeared in multiple partitions");
      }
      all.set(id, state);
    }
  }
  return all;
}

const latestByDevice = mergeDistinctDevicePartitions(
  queues.map(latestPerPartition)
);
console.log(latestByDevice.get("D-A"));
// {sequence: 2, temperatureC: 22}
~~~

This example tolerates older events arriving late because the contract only asks for **the value with the highest sequence**. This is **not** a universal algorithm for every kind of state:

- A state machine processing `open → close → reopen` may need every event applied in **exact sequence order**, not just keeping the highest sequence.
- Missing sequences or duplicates with conflicting payloads need a reject, buffer/wait, or source-reconciliation policy.
- If multiple producers emit events, sequence assignment and uniqueness scopes must be defined.
- A FIFO queue per partition still cannot fix **ordering that was already scrambled before entering the queue**.

### Keeping One Key on One Worker Is Not Exactly-Once

Routing all events of a key to one partition controls state ownership. It **does not guarantee** events are processed exactly once: retries, replays, or commit failures can cause duplicate processing. For side-effecting tasks, event IDs, idempotency, and checkpoints/transactions are still required.

## 12. Hot Keys, Skew, and Changing Partition Counts

Key partitioning does not guarantee balanced load. Example:

~~~text
D-A: 2,000,000 events/minute
D-B:       500 events/minute
D-C:       200 events/minute
...
~~~

If all of `D-A` must be handled sequentially by a single worker, that worker becomes a bottleneck even while all other workers sit idle. This is a **hot key**.

### Mitigations Depending on Semantics

1. **Optimize the hot-key kernel:** batch updates, reduce allocations, keep state close to the worker.
2. **Scale up the owning worker:** if the bottleneck is an indivisible sequential update chain, adding more workers elsewhere will not help.
3. **Split associative/mergeable transforms:** if the output is a commutative sum/count, sub-shards can be merged at the end; verify deduplication and order independence.
4. **Separate work types:** keep stateful per-key updates in one place, and push pure independent calculations out to multiple workers.
5. **Redefine key scope when the domain permits:** only if consistency constraints remain intact.

**Never "salt" a key to scatter one account randomly across workers** if balance rules, ordering, or transactions require sequential updates. You can resolve skew in mergeable aggregation layers, but never break invariants for throughput.

### Partition Count and Worker Count Are Separate Concepts

Instead of `hash(key) % workerCount`, you can map keys to **P stable logical partitions** and assign those partitions onto **W physical workers**:

~~~text
Key --hash--> 32 logical partitions
                 |
                 +--> Worker 0: partitions 0..7
                 +--> Worker 1: partitions 8..15
                 +--> Worker 2: partitions 16..23
                 +--> Worker 3: partitions 24..31
~~~

When `W` changes, the system can reassign **partition ownership** without changing the `key → logical partition` hash mapping. Rebalancing state still requires:

- Pausing or coordinating updates on the old owner.
- Transferring snapshots/checkpoints and unprocessed events.
- Ensuring only **one valid owner** can commit at a time, e.g., via epochs/fencing tokens.
- Resuming from committed offsets/sequences while handling retries and duplicates.

Changing `P` or the hash function moves many keys between partitions; consistent hashing or rendezvous hashing can reduce the number of moved keys in some designs, yet **does not automatically solve in-flight state or active transactions**.

## 13. Approach 3 — Partitioning by Work Batch

Not all workloads are elements of a uniform array or keyed events. Suppose you need to generate thumbnails for 200 files, each differing in size, format, and complexity.

~~~text
Task 1: small file   ->  10 ms
Task 2: huge file    -> 800 ms
Task 3: medium file  ->  60 ms
Task 4: corrupt file -> processing fails
...
~~~

Giving each worker a fixed list of equal file counts risks handing all heavy tasks to one worker and stalling the entire batch. A **dynamic work queue** or cost-weighted task batching usually performs better.

### Two Scheduling Strategies

**Static assignment:** pre-assign groups to workers. Simple, low runtime contention, good locality on fixed datasets; prone to load imbalance when task durations vary.

**Dynamic assignment:** idle workers pull the next task from a queue. Balances variable durations well, but incurs coordination/synchronization overhead and can hurt data locality.

~~~mermaid
flowchart LR
    Q["Task queue / backlog"] --> A["Worker 0: pull task"]
    Q --> B["Worker 1: pull task"]
    Q --> C["Worker 2: pull task"]
    A --> O["Results with taskId"]
    B --> O
    C --> O
    O --> M["Validate + commit + metrics"]
~~~

Work batches should be large enough that **dispatch overhead is small compared to processing time**, yet not so large that one heavy batch keeps a worker busy long after others finish.

## 14. TypeScript: Bounding Concurrent Asynchronous Tasks

The following example limits concurrent in-flight asynchronous calls to `limit` while preserving results by **input index**. This targets I/O concurrency (network calls, async reads). **It does not create CPU parallelism** if `work` performs synchronous math on the same JavaScript thread.

~~~typescript
async function mapBounded<T, R>(
  items: readonly T[],
  limit: number,
  work: (item: T, index: number) => Promise<R>
): Promise<readonly R[]> {
  if (!Number.isSafeInteger(limit) || limit < 1) {
    throw new Error("limit must be a positive integer");
  }

  const result = new Array<R>(items.length);
  const failures: Array<{ index: number; error: unknown }> = [];
  let nextIndex = 0;

  async function lane(): Promise<void> {
    while (true) {
      // In a single JS event loop, this runs synchronously
      // until await; each item gets a distinct index.
      const index = nextIndex++;
      if (index >= items.length) return;

      try {
        result[index] = await work(items[index], index);
      } catch (error) {
        failures.push({ index, error });
      }
    }
  }

  const active = Math.min(limit, items.length);
  await Promise.all(
    Array.from({ length: active }, () => lane())
  );

  if (failures.length > 0) {
    throw new Error(
      "Tasks failed at indices: " +
      failures.map(f => f.index).join(",")
    );
  }
  return result;
}

// Illustration with a mocked async I/O API.
async function mockLookup(id: string): Promise<string> {
  return "result:" + id;
}

const ids = ["A", "B", "C", "D", "E"];
// In TS files using top-level await or wrapped in an async function:
async function demoBounded(): Promise<void> {
  const output = await mapBounded(
    ids, 2, async id => mockLookup(id)
  );
  console.log(output);
  // ["result:A", "result:B", "result:C", "result:D", "result:E"]
}
~~~

**What this example guarantees:** at most two calls to `work` are awaiting completion at once, and `result[index]` is assigned by input index rather than completion order.

**What it does not guarantee:**

- No timeouts, cancellation, or protection against `work` hanging forever.
- If `work` has side effects, one failed task **does not roll back** previously succeeded tasks.
- Tasks can still read/write external shared state; `mapBounded` does not add locks or transactions.
- Results are returned only after all tasks finish, and errors are aggregated as an index list; per-error handling requires extending the return type.
- `Promise` coordinates asynchronous tasks—**it does not offload CPU work to worker threads**.

For true parallel CPU-bound work in JavaScript, you need mechanisms like **Web Workers**, **Node.js `worker_threads`**, separate processes, or distributed services. A controller sends task descriptions and data to workers; the code above can bound concurrent requests to an executor, but is not a multi-threaded executor itself.

## 15. Work Stealing and Cost-Weighted Batching

If tasks have estimated durations or costs, you can group them by **weight** rather than raw task count.

Example:

~~~text
Tasks:
  A(9), B(8), C(2), D(2), E(1), F(1)

Equal count split:
  Worker 0: A, B, C -> total 19
  Worker 1: D, E, F -> total 4

Estimate-based split:
  Worker 0: A, C, D -> total 13
  Worker 1: B, E, F -> total 10
~~~

This is an illustration, not an optimal algorithm. A practical heuristic **sorts heavy tasks first**, placing each into whichever group currently has the smallest total load. When estimates are unreliable, dynamic queues or **work stealing** (idle workers pulling work from busy workers when supported by the runtime) can work better.

**Arbitrary redistribution can hurt locality and ordering.** If a task reads a large chunk already warm in one worker's cache, moving it to another worker incurs cost. If a task carries per-key state, moving between workers requires safe ownership handoff and checkpoints. Apply work stealing only to **independent work units or with full handoff protocols**.

### Do Not Create One Task per Addition

To add a million pairs of numbers, do not spawn a million scheduler tasks by default. Queueing, dispatch, allocation, and synchronization costs can dwarf one addition. Usually you should **chunk many elements into one task**, choosing chunk size via benchmarks.

## 16. Combining All Three Strategies in One Pipeline

A data processing system may combine steps as follows:

~~~mermaid
flowchart TD
    A["External events: decode / validate"] --> B["Route by deviceId"]
    B --> C["Logical partitions + private state"]
    C --> D["Extract pure compute into batches"]
    D --> E["Split batch by index range"]
    E --> F["CPU workers / SIMD kernel"]
    F --> G["Return results with deviceId and version"]
    G --> H["Partition owner validates and commits"]
    H --> I["Projection / output"]
~~~

In this design:

1. **By key:** keeps state updates for each device in one place.
2. **By work batch:** groups events/tasks to cap in-flight work and improve throughput.
3. **By index range:** runs pure arithmetic over contiguous numeric columns across CPU workers.
4. **Commit to owner:** checks versions to reject stale results before updating authoritative state.

This is one viable option, not a mandatory architecture. If computations are trivial or datasets are small, round-trip handoff costs can outweigh parallel gains.

## 17. Data Ownership: What Can Be Written vs. Read-Only?

Before running multiple workers, classify every dataset:

| Data kind | Recommended ownership rule |
|---|---|
| Read-only snapshot | Can be shared or copied; never mutated mid-run without a versioning protocol. |
| Private output slice `[begin,end)` | Only the owning worker writes until publication. |
| Per-key state | One owner commits at a time; other workers send commands/results. |
| Task queue | Dispatcher hands out tasks by ID; retries/dedup must follow policy. |
| Local aggregation | Workers maintain private accumulators; merge in a governed phase. |
| External resources (DB/files/network) | Require transactions, idempotency, locks, or proper connection limits. |

**Reducing shared mutable state** makes concurrent systems far easier to reason about. That does not mean every byte must be immutable: workers can mutate **private buffers** or exclusively owned ranges while keeping contracts crisp.

### Snapshots and Versioning

Suppose a worker receives `Position` data at version `v=10`, while the world advances to `v=11`. Results computed from `v=10` have no automatic right to overwrite `v=11`. Options include:

- **Version checks** on commit.
- **Double-buffering** per tick/frame.
- **Commands/results tagged with snapshot IDs**.
- **Compare-and-set or transactions** when multiple sources update state.

No single protocol fits every system; decide explicitly what consistency level is needed and how late results are handled.

## 18. Merging, Reduction, and Output Determinism

Splitting work only solves execution. **Combining results** is a separate transformation needing its own contract.

### 18.1. Index-Based Assembly

When each worker produces output for an index range, assembling by `begin` preserves exact order. Whether one worker finishes before another **must never alter output positions**.

### 18.2. Merging Per-Key State

If each key exists in only one partition, per-key maps can be merged directly while **rejecting unexpected duplicate keys**. If multiple partitions produce partial aggregates for the same key, a valid merge operation must be defined.

### 18.3. Reduction Must Account for Associativity

For mathematical integers, addition is associative. In computer systems, fixed-width integers can overflow; **floating-point** numbers do not guarantee identical results when addition order changes.

~~~text
Order 1: (1e16 + -1e16) + 1 = 1
Order 2: (1e16 + 1) + -1e16 = 0  (due to rounding)
~~~

If merge order depends on worker completion timing, final floats can fluctuate across runs. For reproducible/bitwise-identical requirements, fix a **deterministic reduction order** or an appropriate numerical algorithm. For currency or exact quantities, use contract-appropriate numeric types and units—never convert blindly to `float32` just for SIMD.

### A Merge Decision Table

| Result type | Appropriate merge | Warning |
|---|---|---|
| Equal-length vectors | Assemble by `begin/end` | Never let two workers write the same index or skip an index. |
| `count` / exact integer sum | Sum partial counts/sums | Check overflow, deduplication, and key scopes. |
| Floating-point sum | Specify order and error tolerance | Addition order changes rounding. |
| Top-K | Merge candidates, then re-select Top-K | Must define stable tie-breaking. |
| Logs/events | Merge by authoritative sequence | Completion time is not business order. |
| Multi-key transactional state | Commit via transaction mechanism | Single-key partitioning does not ensure cross-key atomicity. |

## 19. Backpressure, Queues, and Resource Bounds

Suppose input generates **10,000 tasks per second** while workers complete only **8,000 tasks per second**. Without limits, backlog grows by ~2,000 tasks/sec, increasing RAM usage, latency, and failure risk.

**Bounded concurrency** caps active tasks but **does not bound queued waiting tasks**. A real pipeline also needs:

1. **Bounded queue:** maximum queue size and overflow policy.
2. **Backpressure:** signaling producers to slow down, pause reading, or rate-limit.
3. **Timeouts/cancellation:** handling hung tasks and late results.
4. **Governed retries:** backoff, max attempts, and separating transient errors from data errors.
5. **Idempotency:** avoiding unsafe re-execution of side effects on retry.
6. **Dead-letter/quarantine:** routing unprocessable tasks per operational policy.
7. **Metrics:** queue depth, wait time, processing time, error rate, and data age.

Never handle overload by silently dropping records if the contract requires zero data loss; equally, never infinitely retry schema-invalid events.

### Mid-Batch Failure Policies

A batch has 100 tasks: 99 succeed, 1 fails. The system must explicitly choose:

- Return **partial results** plus an error list, if consumers accept them.
- **Publish only as a whole** once all succeed (atomicity requires appropriate mechanisms).
- Retry failed tasks with stable IDs and protect already-executed side effects.
- Halt, quarantine, or escalate depending on severity.

`Promise.all`, worker pools, and index partitioning **do not provide automatic rollback**. "Running concurrently" is an execution detail; "all-or-nothing vs. partial commit" is a data/domain contract.

## 20. ECS, Cache Locality, and False Sharing

### ECS Chunk Partitioning

In ECS, a system operating on entities with `Position` and `Velocity` can receive chunks sharing that component archetype. If each chunk is written by only one worker in a phase, ownership is relatively clear.

However, when entities **add/remove components**, migrate archetypes, or undergo swap-remove, physical positions shift. Never mutate structure while workers are iterating without synchronization; defer structural changes to a **safe barrier** or operate on a separate snapshot/version.

### Cache Locality

Splitting arrays by `[begin,end)` helps each worker scan contiguous memory. With SoA, each worker scans `x[]` and `vx[]` within its range, giving compilers opportunities to emit SIMD inside each worker.

However, multiple workers reading huge arrays concurrently can saturate **RAM bandwidth**, preventing linear scaling with core count.

### False Sharing

**False sharing** happens when workers write to **different** variables/elements that sit on the same cache line. Cache coherence may continuously transfer that line between cores, degrading performance even without logical element overlap.

Example:

~~~text
Cache line containing out[14], out[15], out[16], out[17], ...

Worker 0 writes only out[0..15]
Worker 1 writes only out[16..31]

Workers write disjoint indices, yet the boundary can
share the same cache line depending on element size/alignment.
~~~

For `float64`, a 64-byte cache line holds eight elements when aligned; actual line sizes and alignment depend on hardware. Picking sensible chunk boundaries, isolating hot counters, or padding structs can sometimes reduce false sharing; always benchmark before complicating layouts.

**False sharing is a performance issue**, distinct from a **data race**: races break correctness/synchronization under unsynchronized conflicting accesses; false sharing can occur even when write sets are completely disjoint.

## 21. Estimating Load and Expected Speedup

A simple cost model:

\[
T_{\text{total}}
\approx T_{\text{partition}}
+ \max_j(T_{\text{worker},j})
+ T_{\text{merge}}
+ T_{\text{sync}}.
\]

Runtime is governed by **the slowest worker**, plus partitioning, data transfer, synchronization waiting, and merging overhead. This is an idealized model; in practice communication, I/O waiting, and worker execution may overlap.

### Load Balancing Example

Two workers receive loads with estimated durations:

~~~text
Plan 1:
  Worker 0: 90 ms
  Worker 1: 10 ms
  Makespan: 90 ms (excluding overhead)

Plan 2:
  Worker 0: 50 ms
  Worker 1: 50 ms
  Makespan: 50 ms (excluding overhead)
~~~

Hence **splitting task counts evenly** does not mean **splitting execution cost evenly**. Rebalancing must also respect locality, ordering, and ownership constraints.

### Amdahl

If 80% of a program's runtime scales perfectly across four workers while the rest stays unchanged:

\[
S=\frac{1}{(1-0.8)+0.8/4}
=\frac{1}{0.4}=2.5.
\]

Theoretical maximum speedup under Amdahl is **2.5x**, not 4x; real speedup is usually lower due to overhead, contention, bandwidth, and skew.

## 22. Benchmarking Both Performance and Correctness

An experiment should compare:

- **Single-threaded baseline:** same logic and contract.
- **Static index ranges:** uniform data, few dependencies.
- **By key:** uniform vs. skewed key distributions, including hot keys.
- **Dynamic task queue:** mixed short/long tasks, bounded in-flight count.
- **Hybrid approach:** key partitioning, batching, and splitting pure compute by range if needed.

### Variables to Fix or Document

| Variable | Why it matters |
|---|---|
| Element count and size | Working set and bytes moved change. |
| Worker/partition count | Impacts scheduling, queues, and cache. |
| Work cost distribution | Skew impacts the slowest worker. |
| Key distribution | Hot keys and collisions lengthen queues. |
| Batch/chunk size | Too small adds dispatch overhead; too large hurts balance/locality. |
| Error/retry rate | Idempotency, backoff, and state churn costs. |
| Numeric precision and order | Different merges can alter outputs. |
| Buffer passing method | Copy, transfer, and shared memory have different costs. |
| Runtime/CPU and environment | Core count, bandwidth, NUMA, JIT, GC affect numbers. |

### Metrics to Measure

| Metric | Meaning |
|---|---|
| Throughput (elements or tasks/sec) | Sustained processing capacity. |
| End-to-end latency p50/p95/p99 | Time from arrival to result publication. |
| Worker utilization and idle time | Are workers balanced or waiting? |
| Queue depth and queue wait | Is input outpacing capacity? |
| Partition/merge duration | Organization and aggregation overhead. |
| Cache misses / bandwidth | Locality and hardware bottlenecks. |
| Allocations, GC, peak memory | Copy/buffer/queue footprint. |
| Duplicate/missing results | Partition and retry correctness contract. |
| Result drift, event ordering | Determinism and consistency. |

**Never benchmark only the kernel.** If worker math runs twice as fast while data copying takes longer, the whole pipeline slows down. For very short tasks, dispatch overhead can dominate total runtime.

## 23. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Using `Promise.all` and calling it multi-threading | Misunderstands parallelism | Distinguish I/O concurrency from real workers/threads. |
| Inconsistent inclusive end ranges | Duplicate or skipped elements | Use `[begin,end)` and verify coverage. |
| Equal element counts with one huge task | Slowest worker dictates makespan | Smaller chunks or dynamic queues when possible. |
| Same key across multiple write owners | Races and state/order violations | Stable routing, single commit owner per policy. |
| Choosing keys that don't match invariants | Cross-entity consistency breaks | Pick proper ownership scope or transactions. |
| Adding workers while ignoring hot keys | Hot key remains the bottleneck | Measure skew, optimize/split mergeable parts. |
| Changing partition count without migrating state | Keys change owners, lost/duplicate events | Logical shards, checkpoints, fencing, and rebalancing. |
| Retrying side effects without idempotency | Duplicate writes, emails, or debits | Task/event IDs and governed commits. |
| Merging in completion order | Non-deterministic order/floats | Merge by index/sequence and arithmetic policy. |
| Shared buffers without write ownership | Data races or torn state | Private write ranges, snapshots, synchronized publication. |
| Assuming zero data race means zero false sharing | Cache contention still slows runs | Measure cache lines; align chunks/pad when needed. |
| Unbounded backlogs | Memory spikes and latency collapse | Backpressure, bounded queues, and monitoring. |
| Treating command buffers or Promises as transactions | Partial side effects don't roll back | Design transactions, checkpoints, or compensation. |
| Comparing worker times only | Ignores copy, queue, partition, merge, retry | Measure end-to-end on representative workloads. |

## 24. Exercises and Guided Solutions

### Exercise 1 — Disjoint Array Partitioning

Given `n=11` elements and `k=4` workers, use the element-balanced split from Section 5. List the half-open intervals.

**Answer:** `q=2`, `r=3`, so the first three ranges have length 3 and the last has length 2:

~~~text
[0,3), [3,6), [6,9), [9,11)
~~~

Every index `0..10` appears exactly once.

### Exercise 2 — More Workers Than Elements

There are three records and ten requested workers. Why not create ten empty tasks?

**Guidance:** Only three ranges have work; the remaining workers stay idle. Spawning/dispatching empty tasks speeds nothing up; `splitIndexRanges(3,10)` returns three ranges.

### Exercise 3 — Choosing a Partition Key

A system ingests device temperature events and must keep the latest state per `deviceId`. Should it partition by `eventId` or `deviceId`?

**Answer:** `deviceId` matches state ownership. Picking `eventId` scatters events for the same device across owners. You must still define sequence, retry, and late-event handling.

### Exercise 4 — Transfer Between Two Accounts

A system partitions events by `accountId`, yet a transfer touches both accounts A and B. Does routing each leg separately guarantee atomicity?

**Answer:** No. Invariants spanning **two keys** need coordination/transactions or a ledger model, idempotency, and a commit protocol. Never treat single-owner-per-key as a cross-key transaction.

### Exercise 5 — One Hot Key

90% of events belong to one `deviceId`; the remaining 10% spread evenly across 99 keys. Will scaling from 4 to 16 workers guarantee a 4x throughput increase?

**Guidance:** No. The hot key still serializes on one partition while other workers sit idle. Consider batching, optimizing the state owner, or splitting pure parallelizable work without breaking key update ordering.

### Exercise 6 — Uneven Task Durations

Six tasks have estimated durations `[9,8,2,2,1,1]` units across two workers. Why is giving the first three to worker 0 and last three to worker 1 poor?

**Answer:** Loads are 19 and 4, giving a static makespan of 19. Better splits yield totals around 12 and 11 or 13 and 10 depending on grouping. Actual runtime also includes scheduling overhead and locality.

### Exercise 7 — Out-of-Order Completion

Two workers process `[0,5)` and `[5,10)`. The second worker finishes first. Is appending results by completion time valid?

**Answer:** No if output must keep index order. Merge by `begin/end`; arrival order must not alter output placement.

### Exercise 8 — Floating-Point Reduction

One worker sums the first half and another sums the second half of `[1e16, 1, -1e16]`. Why can merging partial sums differ from scalar execution?

**Guidance:** Floating-point rounds and is not strictly associative. If bitwise reproducibility is needed, enforce a fixed reduction tree or numerical algorithm; if using tolerance, document error bounds.

### Exercise 9 — Bounded Concurrency and Backlog

A producer emits 1,200 tasks/sec, the worker pool finishes 1,000 tasks/sec, and the queue is unbounded. After 60 seconds at steady rate, roughly how much backlog accumulates?

**Answer:** Roughly `(1200 - 1000) × 60 = 12,000` tasks. Bounding active workers alone is insufficient; add backpressure, bounded queues, or higher capacity.

### Exercise 10 — ECS Chunk Partitioning

An ECS system processes `Position + Velocity` by chunk. While workers iterate, another system performs swap-remove and moves entities across archetypes. What can go wrong?

**Guidance:** Rows/indices shift, iterators/spans invalidate, `Position` and `Velocity` mismatch entities, or workers read torn snapshots. You need a structural-change phase, chunk ownership, snapshot/versioning, and synchronized mappings.

## 25. Pre-Implementation Checklist

1. **What is the input contract?** Numeric types, IDs, keys, order, missing values, counts, and units.
2. **What is the independent processing unit?** Index, key, task, or dependent group?
3. **What does each worker read/write?** Private buffers, snapshots, or single owner per key?
4. **Does the split cover everything?** Could any index/key/task be dropped or duplicated?
5. **Which ordering matters?** Index order, per-key order, event order, or order-independent?
6. **Are unit costs balanced?** Are there hot keys or long-tail tasks idling other workers?
7. **What happens when worker/partition counts change?** Are state migration, checkpoints, epochs, and retries defined?
8. **How are failures/timeouts handled?** Retries, idempotency, partial results, dead-letter, and backpressure.
9. **Does merging preserve meaning?** Determinism, floating-point error, overflow, and cross-key transactions.
10. **Have you benchmarked end-to-end?** Including partition, copy, queue, kernel, sync, merge, and output.

If these remain unanswered, **do not scale up workers before defining ownership and merge semantics**. A clear sequential version is usually the best baseline to validate correctness.

## 26. Summary

- **Index-range partitioning** fits ordered data and element-independent math. Use half-open ranges, verify zero gaps/overlaps, and reassemble by original index.
- **Key partitioning** fits state with **per-entity or business-key ownership**. Same keys reach the same partition, though ordering, retries, idempotency, and rebalancing still require explicit contracts.
- **Work-batch partitioning** helps when task durations vary. Dynamic scheduling and bounded concurrency balance load, yet do not automatically create CPU parallelism or transactions.
- **All three can combine:** hash by key, batch events, split arithmetic kernels by index range across CPU workers, and commit back to owners after version checks.
- **Ownership and mutation boundaries decide correctness.** Private buffers, single writers, snapshots, and explicit merge phases are easier to verify than many workers mutating one object graph.
- **Load balance is more than equal record counts.** Hot keys, heavy tasks, cache locality, false sharing, memory bandwidth, and transfer overhead cap speed.
- **Correctness first, measure second:** verify coverage, ordering, IDs, outputs, and error policies; keep a partitioning strategy only when full-pipeline benchmarks confirm a win.

**Closing question:** For a workload you want to run across workers, can you point out **which data unit is truly independent, why index/key/batch splitting fits best, who owns the state, how merging preserves correctness, and which measurement proves the split pays off**?
