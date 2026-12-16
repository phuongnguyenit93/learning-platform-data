# Synchronization Barriers and Ordering Between Processing Stages

In the **Concurrent Processing** chapter of **Data-Oriented Programming (DOP)**, multiple workers can process different slices of data simultaneously. Yet an even more important question than how many workers to use is: **when are the previous stage's results actually ready for the next stage to read?**

Consider a tick-based simulation:

1. Receive control commands and freeze input data.
2. Update entity positions across slices.
3. Detect collisions using the **new positions**.
4. Aggregate results, update state, and emit data to the renderer.

If collision detection starts before half the movement workers finish, it can read **half old positions, half new positions**. Even though every worker wrote only to its assigned slice and no two workers wrote the same element, the system-wide outcome is wrong because of **stage ordering**.

A **synchronization barrier** is a coordination point: tasks belonging to a stage must meet a completion condition before dependent tasks proceed to the next stage. Used properly, barriers pair with **data ownership**, **snapshots/double buffering**, and **read/write contracts** to guarantee no system reads an incomplete version.

This lesson links DOP—explicit contracts, minimized shared mutable state, separating processing from data models—with Data-Oriented Design (DOD): contiguous layouts, locality, ECS, batching, and SIMD. The goal is not inserting barriers everywhere, but **placing the minimal synchronization points needed to stay correct while preserving parallel throughput**.

**After this lesson, you will be able to:** distinguish barriers from mutexes, latches, and queues; build a stage dependency graph; identify RAW/WAR/WAW hazards; apply snapshots and double buffering; write TypeScript/Node.js examples with real barriers; understand publication rules with `SharedArrayBuffer`/`Atomics`; handle failures, cancellation, and slow workers; and test stage ordering.

## 1. What Problem Does a Barrier Solve?

Suppose `Position` for eight entities updates across two partitions:

```text
MOVE stage (tick t):

Worker A writes nextPosition[0..4)
Worker B writes nextPosition[4..8)

At an intermediate moment:
  A: [0,1,2,3] finished
  B: [4,5] finished; [6,7] not yet computed

If COLLISION reads nextPosition[0..8) right now:
  [0,1,2,3,4,5] are new
  [6,7] remain stale or uninitialized
  → Output does not represent a consistent tick.
```

A barrier enforces the rule:

> `COLLISION` may read `nextPosition` only after **every** required `MOVE` task has succeeded and results have been published under the runtime's synchronization model.

```mermaid
flowchart TD
    S["Snapshot tick t"] --> A["Move partition A"]
    S --> B["Move partition B"]
    S --> C["Move partition C"]
    A --> X["Barrier: all Move complete"]
    B --> X
    C --> X
    X --> V["Validate and publish nextPosition"]
    V --> D["Collision reads new positions"]
    D --> E["Render / events / tick t+1"]
```

Notice the difference between **workers signaling done** and **publishing valid results**. A worker may write 90% and crash; a Promise may reject while sibling workers remain active. Define the contract: the barrier opens only when all required tasks **succeed**, or errors are handled explicitly per policy.

## 2. Barriers vs. Mutexes, Semaphores, Latches, and Messages

Synchronization primitives serve different roles:

| Mechanism | Question answered | Use when |
|---|---|---|
| **Barrier** | "Have all tasks of this phase reached the sync point?" | Phase B depends on the complete output of Phase A |
| **Mutex/lock** | "Who may enter this mutually exclusive state right now?" | Multiple threads mutate the same resource |
| **Semaphore** | "How many resource permits remain available?" | Bounding connections or concurrent jobs |
| **Countdown latch** | "Have N tasks signaled completion?" | Waiting on a batch of work, usually single-use |
| **Future/Promise** | "Has this async task succeeded or failed?" | Composing results from calls or workers |
| **Message/queue** | "Has data or a command been sent/received?" | Communicating across owner boundaries |
| **Atomic operation** | "What atomicity/ordering applies to one shared cell?" | Flags, counters, synchronized state machines |

A barrier can be built out of latches, Promises, messages, or atomic primitives; the concept does not map to a single API. **A barrier is not a lock**: past a barrier, many tasks can run concurrently if their write sets do not conflict. Conversely, wrapping one write in a mutex **never guarantees** all tasks of the prior stage finished.

**Distinguish barriers from hardware memory fences:** a memory fence enforces visibility/ordering of memory reads and writes, whereas a stage barrier **waits for all workers**. In shared-memory runtimes, a proper barrier generally requires **both completion tracking and memory-visibility publication**. Never use the word "barrier" as an excuse to skip memory-ordering details.

## 3. RAW, WAR, and WAW Dependencies Dictate Stage Order

To decide which stages can run concurrently, list **read sets (R)** and **write sets (W)**. Three classic hazard dependencies:

- **RAW — Read After Write:** B reads data written by A. If B needs the **new value**, A must finish and publish before B starts.
- **WAR — Write After Read:** B overwrites a region while A still needs to read the **old version**. B must wait for A, or A must read a separate snapshot.
- **WAW — Write After Write:** A and B write the same region. Assign explicit ordering or ownership so results never depend on schedule timing.

| Example | Dependency | Risk if misordered |
|---|---|---|
| Move writes `nextPosition`, Collision reads `nextPosition` | RAW | Collision reads incomplete positions |
| Render reads `currentPosition`, next tick overwrites `currentPosition` | WAR | Renderer sees torn half-old/half-new frames |
| Two systems both write `Health` | WAW | Lost updates or non-deterministic outcome |
| Two workers read `currentPosition`, write disjoint `nextPosition` slices | None on those regions | Can run concurrently over immutable snapshot |
| Damage reads `HealthSnapshot`, Movement writes `NextPosition` | None across outputs | Can run concurrently if no hidden side effects exist |

A simple condition for two tasks A and B to have zero conflicting mutable accesses:

\[
W_A\cap W_B=\varnothing,\quad
W_A\cap R_B=\varnothing,\quad
W_B\cap R_A=\varnothing.
\]

In real programs, also check **aliasing** and side effects: two variables can point to one backing buffer, a system may mutate a logger/index/queue, or two entities may reference one shared child object. This formula holds only when **R/W sets are completely declared** and snapshots are properly published.

## 4. Build a DAG Instead of Placing a Barrier After Every Function

Not every stage needs to stall the whole application. Model tasks as a **directed acyclic graph (DAG)** where edge `A → B` means B starts only after A fulfills its contract.

Example:

```mermaid
flowchart TD
    I["Input snapshot"] --> M["Movement"]
    I --> H["Damage"]
    I --> U["UI metadata lookup"]
    M --> X["Collision"]
    X --> P["Commit simulation snapshot"]
    H --> P
    P --> R["Render"]
    U --> R
```

Here `Movement` and `Damage` run concurrently when their write sets are independent. `Collision` waits on `Movement`, yet **does not need to wait on `UI metadata lookup`**. `Render` waits on both `Commit` and metadata.

### Rules for Constructing the Graph

1. List **meaningful outputs** of each task, not just function names.
2. Document R/W sets, input versions, and side effects.
3. Add edges wherever a downstream task needs fresh writes or ordering from an upstream task.
4. Let nodes lacking shared dependencies run concurrently within resource limits.
5. Check for cycles: if A waits on B and B waits on A, change how stages or ownership split.
6. Define the **commit point** for shared snapshots so consumers never read half-built state.

A global barrier after every step is simple to explain, yet forces independent systems to wait unnecessarily. A DAG scheduler **synchronizes only at real dependencies**, though its coordination cost should also be measured.

## 5. Contract for a Processing Stage

To make a stage run concurrently and predictably, document:

| Property | Example (`MOVE` stage) |
|---|---|
| **Phase ID** | `MOVE` |
| **Tick/epoch** | `t = 104` |
| **Input version** | `Position@104`, `Velocity@104` |
| **Read set** | `current.x/y/vx/vy` |
| **Write set** | `next.x/y` in assigned partition |
| **Ownership** | One writer per output slice |
| **Precondition** | Equal column lengths, valid `dt`, no mid-phase topology changes |
| **Completion** | All partitions succeed, full output populated |
| **Publish** | After barrier, publish `Position@105` |
| **Failure policy** | Do not publish new tick if any required partition fails |

**Version/epoch** prevents stale replies from an earlier tick from corrupting the current barrier. A bare `done(partition=2)` message is ambiguous if the scheduler already moved to the next tick; identify `phaseId`, `tick`, and `partitionId` whenever queues, retries, or overlapping requests exist.

This puts DOP into practice: data, ownership, and results form an **explicit contract**, instead of relying on developers "remembering" which function must run before another.

## 6. Counterexample: In-Place Updates Create Schedule Dependencies

Suppose we smooth a 1D array:

\[
\operatorname{next}[i]=
\frac{\operatorname{current}[i-1]+\operatorname{current}[i]+\operatorname{current}[i+1]}{3}.
\]

At boundaries, reuse the boundary element itself when no neighbor exists. **Every element of `next` must derive from the exact same `current` snapshot.**

### 6.1. Wrong When Writing Directly Into the Read Array

```ts
function smoothInPlaceIncorrectly(values: Float64Array): void {
  const n = values.length;
  for (let i = 0; i < n; i++) {
    const left = values[i === 0 ? 0 : i - 1];
    const center = values[i];
    const right = values[i === n - 1 ? n - 1 : i + 1];
    values[i] = (left + center + right) / 3;
  }
}

const wrong = Float64Array.from([3, 6, 9, 12]);
smoothInPlaceIncorrectly(wrong);
console.log(Array.from(wrong));
// Not [4,6,9,11]: later elements read already-updated values.
```

At `i = 1`, `values[0]` has already changed to `4` instead of the old snapshot's `3`. Across multiple workers, interleaved reads and writes make results even less predictable. **Per-element mutexes cannot fix this semantic flaw**: the algorithm requires reading one consistent snapshot version.

### 6.2. Better: Read Snapshot and Separate Output Buffer

```ts
function smoothOwnedRange(
  current: Float64Array,
  next: Float64Array,
  start: number,
  end: number
): void {
  const n = current.length;
  if (next.length !== n ||
      !Number.isSafeInteger(start) ||
      !Number.isSafeInteger(end) ||
      start < 0 || start > end || end > n) {
    throw new Error("Invalid range or buffer");
  }
  if (current.buffer === next.buffer) {
    throw new Error("Input and output must have separate backing buffers");
  }
  for (let i = start; i < end; i++) {
    const left = current[i === 0 ? 0 : i - 1];
    const center = current[i];
    const right = current[i === n - 1 ? n - 1 : i + 1];
    next[i] = (left + center + right) / 3;
  }
}

function smoothSnapshot(current: Float64Array): Float64Array {
  const next = new Float64Array(current.length);
  smoothOwnedRange(current, next, 0, current.length);
  return next;
}

console.log(Array.from(
  smoothSnapshot(Float64Array.from([3, 6, 9, 12]))
));
// [4,6,9,11]
```

With unmodified `current` and separate `next`, every output element reads the exact old values. Workers may read **neighbors across partition boundaries (halos)**, as long as they belong to the same old snapshot. Write ownership on `next` remains strictly partitioned.

**Warning:** TypeScript's `Readonly` does not freeze `Float64Array` contents at runtime. The snapshot model holds only when ownership/scheduling truly blocks writers from modifying `current` during the read phase.

## 7. Range Partitioning and End-of-Phase Barrier

An easy-to-verify kernel processes each partition over half-open intervals `[start, end)`. Intervals never overlap and sum to total length.

```ts
type Range = Readonly<{ start: number; end: number }>;

function splitRanges(n: number, requestedWorkers: number): Range[] {
  if (!Number.isSafeInteger(n) || n < 0 ||
      !Number.isSafeInteger(requestedWorkers) ||
      requestedWorkers <= 0) {
    throw new Error("Invalid size or worker count");
  }
  if (n === 0) return [];

  const count = Math.min(n, requestedWorkers);
  const base = Math.floor(n / count);
  const remainder = n % count;
  const ranges: Range[] = [];
  let start = 0;
  for (let i = 0; i < count; i++) {
    const length = base + (i < remainder ? 1 : 0);
    const end = start + length;
    ranges.push({ start, end });
    start = end;
  }
  return ranges;
}

function smoothPartitionedSequential(
  current: Float64Array,
  workerCount: number
): Float64Array {
  const next = new Float64Array(current.length);
  for (const range of splitRanges(current.length, workerCount)) {
    smoothOwnedRange(current, next, range.start, range.end);
  }
  // All ranges completed in sequential execution:
  // safe to publish next here.
  return next;
}

const source = Float64Array.from([3, 6, 9, 12, 15]);
console.log(Array.from(smoothPartitionedSequential(source, 3)));
// [4,6,9,12,14]
```

This runs **sequentially** to validate splitting and correctness. It does not automatically utilize multiple cores. When replacing the outer loop with real workers, **the point after all workers finish** acts as the barrier.

### Invariants to Maintain

- Every output index lies in **exactly one** range.
- All workers read **the same `current` snapshot**, including halos.
- Each worker writes only its `next[start..end)`.
- No system treats `next` as complete before the barrier.
- If any worker fails, the tick must not silently publish partial data.

## 8. Double Buffering: Separating Read Version from Write Version

A common pattern in simulations, ECS, and batch processing:

```text
Tick t:
  current  ── READ ONLY ──► Workers A, B, C
  next     ◄── WRITE ───── disjoint A, B, C regions

  BARRIER: all workers succeed
  VALIDATE: output complete and valid
  COMMIT: current ↔ next

Tick t+1:
  current is the new version, next is reusable for writing
```

**Buffer swapping** avoids copying the entire dataset after every tick. However, it requires a lifetime contract:

1. No worker is still reading the **old version** when that buffer is reused for writing.
2. Renderers or consumers needing historical snapshots must keep a copy or valid ownership—never a view into a buffer about to be overwritten.
3. All required outputs are generated and validated before commit.
4. ECS structural changes (add/remove components, move entities) align cleanly with when workers use indices.

### Sequential Two-Tick Coordination Example

```ts
function simulateTicks(
  initial: Float64Array,
  ticks: number,
  workers: number
): Float64Array {
  if (!Number.isSafeInteger(ticks) || ticks < 0) {
    throw new Error("ticks must be a non-negative integer");
  }
  let current = initial.slice(); // Caller keeps original snapshot intact.
  let next = new Float64Array(current.length);
  const ranges = splitRanges(current.length, workers);

  for (let tick = 0; tick < ticks; tick++) {
    for (const part of ranges) {
      smoothOwnedRange(current, next, part.start, part.end);
    }
    // In sequential code, all slices have finished here.
    [current, next] = [next, current];
  }
  return current;
}

const initial = Float64Array.from([3, 6, 9, 12]);
const afterTwo = simulateTicks(initial, 2, 2);
console.log(Array.from(initial)); // [3,6,9,12], unmodified.
console.log(Array.from(afterTwo));
// Values after two smoothing passes over consecutive snapshots.
```

This illustrates the **data and ordering pattern** ready for swapping the sequential loop with a parallel scheduler. Helpers receive explicit buffers and slices. With `SharedArrayBuffer`, real barriers and memory ordering are required—never replace `for` with Promises that do not represent completed worker execution.

## 9. `Promise.all` Is a Task-Completion Gate, Not Automatic CPU Parallelism

In JavaScript, `Promise.all` resolves when **all input Promises fulfill**; if one rejects, the aggregate Promise rejects. It works well as an **async coordination barrier** when each Promise genuinely represents a worker's task.

```ts
type ResultChunk = Readonly<{
  start: number;
  values: Float64Array;
}>;

async function runPhase(
  jobs: ReadonlyArray<() => Promise<ResultChunk>>,
  total: number
): Promise<Float64Array> {
  // Each job must guarantee it never publishes partial results early.
  const chunks = await Promise.all(jobs.map((job) => job()));

  const result = new Float64Array(total);
  const touched = new Uint8Array(total);
  for (const chunk of chunks) {
    const end = chunk.start + chunk.values.length;
    if (!Number.isSafeInteger(chunk.start) ||
        chunk.start < 0 || end > total) {
      throw new Error("Chunk out of range");
    }
    for (let i = chunk.start; i < end; i++) {
      if (touched[i] !== 0) {
        throw new Error("Overlapping chunks");
      }
      touched[i] = 1;
    }
    result.set(chunk.values, chunk.start);
  }
  if (touched.some((flag) => flag !== 1)) {
    throw new Error("Missing results at some indices");
  }
  return result;
}
```

**Important:** this is only a **post-phase result assembler**. It does not spawn Worker Threads; if `job()` executes synchronously on the main JavaScript thread, `Promise.all` does not distribute CPU work across cores.

### When Failures Occur

`Promise.all` **rejects immediately on the first error**; it **does not cancel remaining running jobs**. If another job is still writing to a shared buffer, catching a rejection from `Promise.all` is not a safe signal to reuse memory.

A simple policy without explicit cancellation is **waiting for all jobs to settle** before deciding what to publish or clean up:

```ts
async function waitForCompletePhase(
  tasks: ReadonlyArray<Promise<unknown>>
): Promise<void> {
  const outcomes = await Promise.allSettled(tasks);
  const failures = outcomes.filter(
    (outcome) => outcome.status === "rejected"
  );
  if (failures.length > 0) {
    throw new Error(
      "Phase failed in " + failures.length + " task(s)"
    );
  }
}
```

Even `allSettled` tracks only the Promises **you actually await**. If a Promise resolves before a worker finishes writing, or a failed task leaves background threads running, the barrier is broken. **Completion signals must tie strictly to when tasks stop accessing shared buffers.**

## 10. Node.js Worker Threads Example with Two Real Stage Barriers

Suppose we need a transformation with a **global dependency**:

1. **Phase A:** double every value in each chunk and compute per-chunk sums.
2. **Barrier A:** wait for all chunks; compute the global mean.
3. **Phase B:** subtract the global mean from every doubled value.
4. **Barrier B:** wait for all chunks, then assemble and publish output.

Phase B **cannot compute correctly** from only a subset of chunks. This is where a barrier is genuinely required due to a **RAW dependency through the global reduction**.

The code below is a **self-contained Node.js ESM JavaScript** program using `worker_threads`. You can save it separately as `two-phases.mjs` and run `node two-phases.mjs` in a supporting environment. This is an educational example; the current task only produces this Markdown lesson without creating extra runnable files.

```js
import {
  Worker,
  isMainThread,
  parentPort,
  workerData,
} from "node:worker_threads";

if (!isMainThread) {
  const { phase, start, buffer, globalMean } = workerData;
  const values = new Float64Array(buffer);
  let localSum = 0;

  if (phase === "SCALE_AND_SUM") {
    for (let i = 0; i < values.length; i++) {
      values[i] *= 2;
      localSum += values[i];
    }
  } else if (phase === "CENTER") {
    for (let i = 0; i < values.length; i++) {
      values[i] -= globalMean;
    }
  } else {
    throw new Error("Unknown phase");
  }

  // Signal completion only after all writes finish.
  parentPort.postMessage(
    { phase, start, buffer, localSum },
    [buffer]
  );
} else {
  function runWorker({ start, values }, phase, globalMean = 0) {
    // Each values typed array has its own backing buffer.
    // Transfer detaches ownership from the sender.
    const buffer = values.buffer;

    return new Promise((resolve, reject) => {
      const worker = new Worker(new URL(import.meta.url), {
        workerData: { phase, start, buffer, globalMean },
        transferList: [buffer],
      });
      let gotMessage = false;
      worker.once("message", (message) => {
        gotMessage = true;
        resolve({
          start: message.start,
          values: new Float64Array(message.buffer),
          localSum: message.localSum,
        });
      });
      worker.once("error", reject);
      worker.once("exit", (code) => {
        if (!gotMessage) {
          reject(new Error("Worker exit before result: " + code));
        }
      });
    });
  }

  async function runCompleteStage(tasks, phase, globalMean = 0) {
    // Wait for every task to settle, even if one fails.
    const outcomes = await Promise.allSettled(
      tasks.map((task) => runWorker(task, phase, globalMean))
    );
    const failure = outcomes.find((item) => item.status === "rejected");
    if (failure) throw failure.reason;
    return outcomes.map((item) => item.value);
  }

  const source = Float64Array.from([1, 2, 3, 4, 5, 6, 7, 8]);
  const initialTasks = [];
  for (let start = 0; start < source.length; start += 3) {
    const end = Math.min(start + 3, source.length);
    // Slice makes an independent chunk. Do not transfer source.buffer.
    initialTasks.push({ start, values: source.slice(start, end) });
  }

  // PHASE A: workers run concurrently.
  const scaled = await runCompleteStage(
    initialTasks, "SCALE_AND_SUM"
  );
  // BARRIER A crossed: all localSums and scaled chunks are ready.
  const total = scaled.reduce((s, item) => s + item.localSum, 0);
  const globalMean = total / source.length; // 9 in this example.

  // PHASE B begins only after Barrier A.
  const centered = await runCompleteStage(
    scaled.map(({ start, values }) => ({ start, values })),
    "CENTER",
    globalMean
  );
  // BARRIER B crossed.
  const output = new Float64Array(source.length);
  for (const part of centered) {
    output.set(part.values, part.start);
  }

  console.log(Array.from(output));
  // [-7,-5,-3,-1,1,3,5,7]
  console.log(Array.from(source));
  // [1,2,3,4,5,6,7,8]: source remains unchanged.
}
```

### Analyzing Barriers in the Example

- **Before Phase A:** main creates private chunks via `slice` and transfers ownership via `transferList`.
- **During Phase A:** each worker mutates **only its owned buffer** and computes a subtotal.
- **Barrier A:** `runCompleteStage` awaits all settled Promises; on failure, Phase B never runs. On success, the global mean uses all subtotals.
- **During Phase B:** each worker receives a transformed chunk and the finalized `globalMean`.
- **Barrier B:** main assembles/publishes `output` only after all chunks return.
- **Completion order:** workers can finish in any order; `start` ensures assembly at exact source indices.

**Transferring private buffers** eliminates shared-memory races between workers. In exchange, this demo spawns fresh workers per phase and copies chunks upfront, incurring steep overhead—for eight elements, it will never pay off for speed. Real systems use **worker pools**, sizable batches, and timeouts/cancellation.

**Error limits:** the demo shows the happy path and settles pending Promises, without handling hung workers, deadlines, cancellation, or memory budgets. Long-lived worker pools need correlation IDs (`phase/tick/partition`) so late replies from old tasks never satisfy new tasks.

## 11. Memory Ordering: Observing Results at the Right Time on Shared Memory

With private buffers and message/transfer passing, lifecycles follow message protocols. When workers share a `SharedArrayBuffer`, **two questions** separate:

1. **Is the work done?** Stage completion condition.
2. **Are writes before signaling done visible in the right order to readers?** Memory synchronization condition.

Never spin-read a plain boolean in shared memory without an atomic protocol. Unsynchronized shared accesses cause races; reading a `Float64Array` while a writer mutates the same element can observe torn/invalid states.

In JavaScript shared memory, `Atomics.store`, `Atomics.load`, and `Atomics` on supported integer typed arrays establish defined synchronization and visibility ordering. **Payloads can still live in `Float64Array`**, safe as long as writers finish writing before publishing and never write again while consumers read.

### 11.1. Single-Use Producer–Consumer Sketch

Below is an **illustrative skeleton** for two workers sharing two `SharedArrayBuffer`s. It is not meant to run `producer` and `consumer` sequentially on one thread because `Atomics.wait` blocks.

```ts
// Allocated by coordinator, then shared to producer and consumer
// via the runtime's worker mechanism.
const payloadBuffer = new SharedArrayBuffer(
  Float64Array.BYTES_PER_ELEMENT
);
const stateBuffer = new SharedArrayBuffer(
  Int32Array.BYTES_PER_ELEMENT
);

const payload = new Float64Array(payloadBuffer);
const state = new Int32Array(stateBuffer);
// state[0]: 0=empty, 1=ready, 2=consumed.

function producer(): void {
  // Only producer writes payload while state is empty.
  payload[0] = 42;
  Atomics.store(state, 0, 1); // Publish ready.
  Atomics.notify(state, 0);

  // Producer never reuses payload until ACK arrives.
  while (Atomics.load(state, 0) !== 2) {
    Atomics.wait(state, 0, 1);
  }
}

function consumer(): number {
  while (Atomics.load(state, 0) !== 1) {
    Atomics.wait(state, 0, 0);
  }
  const value = payload[0]; // Read only after ready.
  Atomics.store(state, 0, 2); // ACK: done reading.
  Atomics.notify(state, 0);
  return value;
}
```

**Why is ACK needed?** If the producer overwrites `payload[0]` for the next round right after signaling ready, the consumer can read mid-overwrite. State `2` signals the consumer finished; this is **handing back memory ownership**, not just a one-way notification.

**Important warnings:**

- `Atomics.wait` **blocks the thread**; use it on Worker Threads or allowed contexts—never call it casually on UI/main threads. Some environments forbid it or provide async alternatives.
- This sketch handles **one exchange round**; reuse requires epochs/generations and reset rules.
- If either side crashes or misses ACK, the other can wait forever. Production code needs timeouts, cancellation, or lifecycle management.
- An atomic flag does not make other structures thread-safe automatically. **No worker may mutate payload while consumers read**, unless using a proven concurrent algorithm.

## 12. Reusable Barriers: Why Generation/Epoch Matters

A barrier can be **one-shot** or **reused every tick**. For reusable barriers, merely counting "P workers arrived" is unsafe: a fast worker can race into the next tick while a slow worker is still exiting the previous tick's barrier.

Hence we add a **barrier generation (epoch)**:

```text
Barrier generation = 7
  Worker A arrives → arrivals = 1
  Worker B arrives → arrivals = 2
  Worker C arrives → arrivals = 3 = P
  → reset arrivals and increment generation to 8
  → all workers waiting on generation 7 may proceed

Barrier generation = 8
  New arrivals belong to the next tick and cannot
  mix into generation 7.
```

This is standard in *cyclic barriers* or *sense-reversing barriers*. **Barrier generation** separates sync rounds—distinct from ECS entity handle generations.

### 12.1. Atomic Sketch

This conceptual sketch assumes **fixed P workers, no failures, no cancellation, and a runtime permitting `Atomics.wait`**. State holds `arrivals` and `epoch` inside a `SharedArrayBuffer`-backed `Int32Array`:

```ts
// Created once at coordinator, shared with workers.
const barrierCells = new Int32Array(
  new SharedArrayBuffer(2 * Int32Array.BYTES_PER_ELEMENT)
);
// barrierCells[0] = arrivals; barrierCells[1] = epoch.

function awaitCyclicBarrier(
  state: Int32Array,
  participants: number
): void {
  if (!Number.isSafeInteger(participants) || participants <= 0) {
    throw new Error("participants must be positive");
  }
  const epoch = Atomics.load(state, 1);
  const before = Atomics.add(state, 0, 1);

  if (before === participants - 1) {
    // Last arrival opens the barrier for this round.
    Atomics.store(state, 0, 0);
    Atomics.add(state, 1, 1);
    Atomics.notify(state, 1);
  } else {
    // Wait until epoch advances; always re-check.
    while (Atomics.load(state, 1) === epoch) {
      Atomics.wait(state, 1, epoch);
    }
  }
}
```

What **this sketch does not solve**:

- If one worker never reaches the barrier, others **deadlock/hang forever**.
- If participant count changes mid-phase, the threshold breaks.
- Finite `Int32` epochs wrap around after huge counts; manage wrap policy for long-lived processes.
- Cancellation, timeouts, hung workers, memory reclamation, reuse, and recovery are omitted.
- One worker entering the barrier twice before peers finish round one breaks the protocol unless prevented by task structure.

This is a **conceptual illustration**, not a production-ready primitive for fault-prone systems. Prefer runtime/library primitives with explicit semantics, cancellation, and testing.

## 13. DAG Barriers and ECS Schedulers

ECS architectures typically have multiple **systems** with distinct read/write sets. A scheduler uses those sets to decide when systems may run:

```text
InputCommands
    |
    v
Movement (READ Position, Velocity; WRITE NextPosition)
    |
    +---- Barrier Move / publish NextPosition
    |
    v
Collision (READ NextPosition; WRITE CollisionEvents)
    |
    +---- Barrier Collision
    |
    v
Damage (READ Health, CollisionEvents; WRITE NextHealth)
    |
    +---- Commit Health + Position
    |
    v
Render (READ committed Position, Health, Appearance)
```

Not every system belongs in one linear chain. For example, `Animation` reading immutable metadata and writing a separate output can run concurrently with `Movement`. Schedulers should **wait only on real dependencies** instead of stalling the whole pipeline with redundant barriers.

### Structural Changes and Epochs

In archetype/chunk ECS, **adding/removing components or entities** shifts positions inside dense arrays. If one worker iterates a chunk while another swap-removes an entity, stale offsets point to the wrong entity.

A common strategy:

1. At tick start, freeze the structure/query views of chunks to process.
2. Systems execute within declared read/write permissions without mutating topology mid-phase.
3. Structural changes are **recorded into private command buffers**.
4. A barrier guarantees no worker still holds query views/offsets from the old layout.
5. Command buffers apply in deterministic order; update `entity ID → offset` mappings.
6. Increment the epoch/query version and build fresh views for the next phase or tick.

**Entity generations** stay unchanged when an entity survives a component move; hence **logical identity** cannot replace **storage/query-view versions**. Barriers mark when it is safe to transition from one layout version to the next with zero stale readers.

## 14. Global Reductions, Prefix Sums, and Multi-Stage Compaction

Barriers are not just for separating "physics" from "rendering." Some numeric/data-pipeline algorithms **inherently require multiple phases**:

### 14.1. Reduction

```text
Phase A: each partition computes subtotal
Barrier A: all subtotals ready
Phase B: compute globalTotal or globalMean
Barrier B (if needed): publish global value
Phase C: all partitions use globalMean
```

If any worker subtracts the mean before all subtotals arrive, outputs depend on completion order. The Node.js demo in Section 10 modeled this exact dependency.

### 14.2. Chunked Stream Compaction

```text
Phase 1: count valid elements per chunk
Barrier 1: all chunkCounts ready
Phase 2: exclusive prefix sum over chunkCounts
Barrier 2: non-overlapping destination offsets ready
Phase 3: each worker scatters its chunk's elements into output
Barrier 3: publish complete output of k elements
```

**Why wait for the prefix sum?** A worker cannot write elements to final dense slots until it knows how many items earlier chunks kept. Splitting output into non-overlapping slices via prefix offsets lets workers scatter in parallel without a shared per-element atomic counter.

### 14.3. Batching and SIMD

Within each phase, kernels scan contiguous columns, reduce branches, and enable vectorization/SIMD. Intermediate barriers add overhead and can sacrifice some cache warmth across loops. Typed arrays **do not guarantee SIMD automatically**; verify vector instruction generation on target runtimes.

When two operations touch the same data without needing a barrier between them, **loop fusion** can eliminate a memory pass. Conversely, when step two needs a batch-wide aggregate, keeping phases separated by a barrier is a correctness requirement, not an optional cache trade-off.

## 15. Failures, Cancellation, and Timeouts: A Barrier Might Never Open

A robust barrier defines the **failure path**, not only the happy path.

| Situation | Risk | Mitigation |
|---|---|---|
| One worker throws before signaling done | Peers wait forever | Abort/cancellation or failure-aware barrier |
| Worker signals done too early | Consumer reads unfinished buffer | Signal done only after all writes/transfers finish |
| One Promise rejects in `Promise.all` | Sibling jobs keep running | Drain/wait for all workers before reusing buffers |
| Very slow worker | P99/tail latency spikes | Deadlines, instrumentation, re-partitioning, skew reduction |
| Request cancelled mid-phase | Writes continue into reused buffer | Propagate cancel state and await stop ACK |
| Late reply from an old tick | Corrupts current epoch | Correlation IDs, epochs/versions, reject stale messages |
| Barrier counts wrong participant count | Deadlocks or opens prematurely | Derive count from dispatched tasks; update on topology change |
| Retrying partially written task | Overwrites or duplicates side effects | Idempotency, unpublished staging buffers, explicit commits |

### All-or-Nothing Batch Commit Principle

A clean policy when products require intact snapshots:

```text
Prepare private output
    ↓
Dispatch partitions
    ↓
Wait for all results / errors
    ├── Any failure → do not publish; cancel/drain safely
    └── All succeed → validate → commit new version
```

If the product allows **partial results**, publish per chunk labeled with `phase/tick/chunkId` and completion status. Downstream contracts must then explicitly forbid treating missing chunks as zero or "done."

## 16. Deadlocks, Starvation, and Stragglers

**Deadlock** occurs when tasks wait on each other circularly and none can advance. Example:

```text
Worker A holds lock X, waiting at Barrier 1.
Worker B needs lock X to finish its work and reach Barrier 1.

→ A never releases lock X while stuck at the barrier.
→ B never reaches the barrier while waiting for lock X.
```

Even without locks, a barrier with a mismatched participant count or a crashed worker leaves remaining workers stuck forever.

**Starvation** differs from deadlock: a task repeatedly fails to obtain resources while others progress. A **straggler** is a worker running much slower than peers, stretching barrier wait times.

Design rules:

1. Never hold locks across a barrier when another worker needs that lock to reach the barrier.
2. Track exact participants for **each barrier round**.
3. Never mutate participant counts mid-round.
4. Set timeouts/deadlines and clean failure exits rather than waiting forever.
5. Log wait times and slow partition IDs; tune load balance using measurements.
6. Split uneven workloads into smaller chunks where appropriate, keeping write ownership disjoint.

If tasks perform I/O or remote service calls, network tail latency can stall global barriers. Often an event/message dependency model outperforms a **global barrier** so independent work is not held hostage by distant calls.

## 17. Determinism and Output Assembly Order

A barrier enforces **causal ordering across stages**, not **identical operation order inside a stage**. Workers inside a stage still finish in arbitrary order.

For chunked results, assemble by `chunkId` or `start`, never message arrival order.

```ts
type Chunk = Readonly<{
  start: number;
  values: Float64Array;
}>;

function mergeChunks(
  total: number,
  completed: ReadonlyArray<Chunk>
): Float64Array {
  const output = new Float64Array(total);
  const written = new Uint8Array(total);
  for (const chunk of completed) {
    const end = chunk.start + chunk.values.length;
    if (!Number.isSafeInteger(chunk.start) ||
        chunk.start < 0 || end > total) {
      throw new Error("Chunk out of bounds");
    }
    for (let i = chunk.start; i < end; i++) {
      if (written[i]) throw new Error("Overlapping write");
      written[i] = 1;
    }
    output.set(chunk.values, chunk.start);
  }
  if (written.some((value) => value !== 1)) {
    throw new Error("Missing part of output");
  }
  return output;
}
```

### Floating-Point Numbers Are Not Strictly Associative

A parallel reduction can sum subtotals in a different order:

\[
(a+b)+c \neq a+(b+c)
\]

for floating-point numbers due to rounding. Therefore:

- For **bit-for-bit** reproducibility, fix partitions and merge order, or use a defined reproducible arithmetic algorithm.
- When error tolerance is acceptable, set **domain-appropriate tolerances**; never widen tolerances just to hide algorithmic bugs.
- When event order matters (transactions, combat events, logs), order explicitly—e.g., by sequence numbers—never worker completion order.
- Barriers do not automatically provide event exactly-once semantics; retries, idempotency, and commits are separate concerns.

## 18. Barrier Performance: Parallel Gains vs. Wait Overhead

A directional model for a stage with `P` workers:

\[
T_{\mathrm{phase}} \approx
T_{\mathrm{dispatch}}
+\max_{1\le j\le P} T_{\mathrm{worker},j}
+T_{\mathrm{barrier}}
+T_{\mathrm{commit}}.
\]

The `max` term reminds us **the slowest worker** sets the stage completion time. `T_barrier` also captures coordination and waiting costs; increasing `P` can cause overhead to outweigh splitting gains.

### Amdahl and Sequential Fraction

With sequential fraction `s` and ideally parallelizable remainder across `P` workers:

\[
S(P)\le\frac{1}{s+(1-s)/P}.
\]

For `s = 0.25`, `P = 4`:

\[
S(4)\le\frac{1}{0.25+0.75/4}\approx 2.286.
\]

This is a **model upper bound** before counting copies, worker startup, memory bandwidth, contention, barriers, or skew. Real speedups are lower and extra workers can sometimes make programs slower.

### Barrier Placement Trade-offs

| Choice | Potential benefit | Cost/risk |
|---|---|---|
| Global barrier after every step | Easy reasoning about order and versions | Stalls independent tasks waiting on peers |
| Fine-grained DAG dependencies | Keeps independent tasks running concurrently | More complex scheduling and debugging |
| Large batches/chunks | Fewer tasks, less dispatch/barrier traffic | Load skew, worse p99, slower cancellation |
| Small batches/chunks | Good load balance | More tasks, queue/coordination overhead |
| Double buffering | Clean snapshots, clear commit/rollback | Double buffer memory cost |
| Buffer ownership transfer | Eliminates shared-memory races | Copy/transfer overhead and lifetime management |
| Shared memory + atomics | Avoids copies in some workloads | Sync bugs, races, false sharing, memory ordering |

Proper barriers can also unlock **optimizations**: inside a phase free of structural changes, ECS kernels scan contiguous SoA/chunks without per-entity lookups or locks. Still, never claim a speedup without benchmarking representative workloads.

## 19. Measurable Factors and Necessary Benchmarks

To evaluate a scheduler, measure **end-to-end across the full stage pipeline**, not just one parallel kernel.

| Metric | Why it matters |
|---|---|
| **Per-partition execution time** | Detects skew/stragglers |
| **Barrier wait time** | Exposes coordination cost |
| **Dispatch and queue time** | Overhead from too many small chunks |
| **Transfer/copy time** | Worker Threads are not automatically zero-copy end-to-end |
| **Commit/validate time** | Snapshot publication can become a bottleneck |
| **p50/p95/p99** | Tail latency driven by slow workers |
| **Pipeline throughput** | Distinguishes single-tick latency from ticks/sec |
| **Allocations, GC, peak memory** | Double buffers, clones, and queues cost RAM |
| **CPU/bandwidth/NUMA** | Adding cores never shrinks mandatory bytes read/written |
| **Errors, retries, cancellations** | Speed means nothing if data is lost |

### Configurations to Test

```text
Elements N:     1K       100K       1M        10M
Workers:        1          2        4           8
Chunk size:   small     medium    large      mixed
Scheduler:    global barrier / DAG
Memory:       transfer / shared + ownership
Failures:     none / slow / error / cancel

Measure: CPU, stage times, wait times, p95/p99, RAM,
         correctness, and committed snapshot versions.
```

Never fabricate benchmark numbers. To claim "switching from a global barrier to a DAG improved throughput," cite **runtime version, hardware, workload size/distribution, run counts, and measurement methodology**. Never treat configured worker count as guaranteed physical cores running at 100%.

## 20. Testing Stage Ordering, Not Just Final Values

Ordering bugs rarely surface if Worker A consistently beats Worker B on a dev laptop. Explicitly test **ordering and invariants**.

### 20.1. Unit Tests for Partitioning and Algorithm Equivalence

```ts
function assertSameNumbers(
  left: ArrayLike<number>,
  right: ArrayLike<number>,
  epsilon = 1e-12
): void {
  if (left.length !== right.length) {
    throw new Error("Lengths differ");
  }
  for (let i = 0; i < left.length; i++) {
    if (!Number.isFinite(left[i]) ||
        !Number.isFinite(right[i]) ||
        Math.abs(left[i] - right[i]) > epsilon) {
      throw new Error("Non-equivalent result at " + i);
    }
  }
}

for (let n = 0; n <= 100; n++) {
  const input = new Float64Array(n);
  for (let i = 0; i < n; i++) input[i] = (i % 17) - 8;

  const reference = smoothSnapshot(input);
  for (let workers = 1; workers <= 10; workers++) {
    const candidate = smoothPartitionedSequential(input, workers);
    assertSameNumbers(reference, candidate);
  }
}

const snapshot = Float64Array.from([3, 6, 9, 12]);
const a = simulateTicks(snapshot, 3, 1);
const b = simulateTicks(snapshot, 3, 4);
assertSameNumbers(a, b);
```

This verifies that **partitioning does not alter outputs** across input sizes. Because it runs single-threaded, it cannot catch `SharedArrayBuffer` races. Treat it as a first sanity check, not the final concurrency test.

### 20.2. Testing Scheduler with Out-of-Order Completion

Simulate or inject delays:

```text
Phase A, tick 7:
  Partition 0 completes after Partition 2.
  Partition 1 completes after Partition 0.

Invariants:
  Phase B of tick 7 MUST NOT start
  until 0, 1, 2 all complete successfully.

  All Phase B results must carry inputVersion = 7.
  Commit version = 8 occurs only after Barrier B.
```

Add tests where one partition fails, one is cancelled, and a stale reply from tick 6 arrives after tick 7 starts. Stale replies must **never count toward** the new tick's barrier.

### 20.3. Critical Test Matrix

| Case | Invariant to prove |
|---|---|
| Zero elements | Barrier handles empty task sets or special rules cleanly |
| N not divisible by P | Every element processed exactly once |
| Skewed worker speeds | Dependent stage waits properly |
| Worker throws error | Incomplete snapshot is never committed |
| Worker dies mid-write | Buffers are never reused until safe |
| Late reply from old tick | Cannot falsely satisfy current tick |
| Dropped or duplicate done message | Tasks are never double-counted |
| ECS structural change | No shifted offsets kept across barriers |
| Halo at partition boundary | Matches sequential snapshot output |
| Shared flag | Reader never reads before publish; writer never reuses before ACK |
| Reusable barrier | Old round epoch never opens new round early |
| Retries | Side effects never duplicate against contract |

**Stress tests are necessary but insufficient:** a data race may stay hidden across millions of runs on one system. Design write ownership, publication order, and memory ordering properly first, then validate with tests, profilers, and concurrency tools.

## 21. Common Misconceptions

**"Each worker writes a different index, so no barrier is needed."** False if the next stage reads **all new outputs**; disjoint writes prevent write races, while stage ordering is a separate dependency.

**"`Promise.all` makes CPU code run in parallel."** No. It awaits already-created Promises; true multi-core CPU work needs workers/threads/processes.

**"`Promise.all` rejecting means all workers stopped."** No. Sibling jobs keep running; drain/cancel safely before reclaiming buffers.

**"A mutex can replace a barrier."** No. Mutexes guard exclusive access; they do not ensure all partitions of an earlier stage finished.

**"Just put `done = true` in a shared buffer."** No. Shared memory needs defined publication and visibility primitives, typically `Atomics` or proper synchronization.

**"Using `Atomics` on a flag makes all application data thread-safe."** No. Payloads, lifetimes, and other write paths must still be governed.

**"A reusable barrier just counts to P and resets."** Unsafe without distinguishing rounds and handling failures; cyclic barriers need epochs/generations or equivalent tracking.

**"Component indices stay valid across a barrier."** Not by default. ECS can compact or migrate archetypes; validate offsets against storage/query versions.

**"More barriers always make programs safer."** Barriers cannot replace validation, ownership, or invariant checks; redundant barriers cut concurrency and add latency.

**"More workers are always faster."** No. Startup, memory bandwidth, load skew, synchronization, and sequential sections limit scaling.

**"Whichever worker finishes first goes first in output."** No. Completion order is scheduling noise; business order uses IDs, start offsets, or sequences.

**"Barriers guarantee bit-identical floating-point results."** No. Reduction order inside phases can still vary; define summation order and error contracts.

## 22. Exercises and Applied Scenarios

### Scenario A — Physics Half-Done, Collision Already Reading

Four workers update `nextPosition` by partition. `CollisionSystem` starts as soon as the first worker finishes and occasionally detects bogus collisions. Fix the ordering.

> **Hint:** Wait at a barrier until **all required partitions** succeed; then validate and publish the new snapshot. Collision reads only committed versions, never partial outputs.

### Scenario B — Two Independent Systems

`Movement` updates Position/Velocity, while `AudioMetadata` reads immutable metadata and generates a separate sound list. The scheduler puts a global barrier between them even though they share no mutable state. Can this be optimized?

> **Hint:** Build a DAG from read/write sets. Both systems can run concurrently, synchronizing only at consumers needing both outputs. Still check hidden side effects like shared loggers or queues.

### Scenario C — `Promise.all` Errors and Buffer Gets Reused

One Promise in `Promise.all` rejects, and the scheduler immediately returns the output buffer to a pool. Another worker is still writing into that buffer. What goes wrong?

> **Hint:** Rejection does not stop sibling workers. Two requests can corrupt the same buffer concurrently. Cancel and confirm stop, or await settlement before reclaiming; commit only on full-phase success.

### Scenario D — Stencils and Halos

A worker handling `[100,200)` needs to read `current[99]` and `current[200]`. Must we widen the worker's write range?

> **Hint:** No. **Read** permission includes halos over an immutable snapshot; **write** permission stays bounded to `next[100..200)`. Use double buffering and a barrier before swapping.

### Scenario E — Shared Memory and Ready Flag

Producer writes `Float64` values then sets `flag = 1` with an ordinary write in shared memory. Consumer polls the flag and occasionally reads inconsistent numbers. How should you redesign this?

> **Hint:** Use atomic state and a publish/consume/ACK protocol with proper memory ordering. Never let the producer overwrite payload while the consumer reads. Consider messages/transfers if shared memory is unnecessary.

### Scenario F — Cyclic Barrier Without Tick Tracking

Three workers share an arrivals counter, resetting to 0 upon reaching 3. A fast worker starts the next tick while two slow peers are still leaving the old barrier. Why add an epoch?

> **Hint:** Epochs tie arrivals to a specific barrier generation, preventing cross-tick signal confusion. Also handle worker drop-outs/timeouts to avoid infinite waits.

### Scenario G — Parallel Compaction

Each chunk counts valid elements; workers want to write dense results into a contiguous output array. Can scattering start before all chunks report `chunkCount`?

> **Hint:** No, unless safe destination offsets are already known. Place a barrier after counting, compute a prefix sum, then scatter into disjoint slices. Publish output after the scatter barrier.

### Scenario H — Mid-Phase ECS Structural Change

One system scans Position chunks while another deletes an entity via swap-and-remove, shifting offsets. Why is a generational entity ID insufficient alone?

> **Hint:** Entity IDs track logical entity lifetimes, yet component offsets can still move while the entity lives. Defer structural changes to a barrier, keep query views/epochs stable, and rebuild mappings cleanly.

### Scenario I — Removing a Barrier Breaks Event Order

A team deletes a barrier to boost throughput. Combat events begin arriving out of order or applying healing before damage. How do you evaluate this change?

> **Hint:** Map RAW/WAR/WAW hazards and business ordering. Where dependencies exist, restore the barrier or an equivalent dependency mechanism. Never trade correctness for faster numbers.

## 23. Data-Oriented Barrier Design Checklist

1. **Define snapshot/tick:** which input version is read, and how is the new output version identified?
2. **List tasks and read/write sets:** include side effects, aliases, indices, and queues.
3. **Draw the dependency graph:** identify RAW/WAR/WAW edges that truly require ordering.
4. **Separate read and write rights:** readers can share snapshots; write regions need single owners.
5. **Identify barrier participants:** do not confuse worker count with assigned task/chunk count.
6. **Keep input buffers stable:** double buffering, copy/transfer, or explicit sync contracts.
7. **Design completion signals:** report done only after writes and transfers finish.
8. **Pick right primitives:** Promises/messages, latches, cyclic barriers, or `Atomics` per runtime.
9. **Never confuse task completion with memory publication:** shared memory requires proper ordering.
10. **Define epochs/correlation IDs:** prevent late old-tick replies from opening current barriers.
11. **Define commit/rollback:** if a partition fails, is the new snapshot withheld?
12. **Handle timeouts, cancellation, cleanup:** never reuse buffers while workers may still write.
13. **Block out-of-phase structural changes:** keep ECS offsets and query views valid for the phase.
14. **Preserve business order:** assemble outputs by ID/index/sequence, not completion timing.
15. **Test coverage:** each element written once, no gaps or overlapping partitions.
16. **Test varied schedules:** inject delays, failures, stale replies, and cancellations.
17. **Measure barrier cost and tail latency:** worker startup, waits, copies, skew, RAM, and GC.
18. **Keep scheduling as simple as possible:** global barriers for simple/small workloads; DAGs when measured wins justify the complexity.

## Conclusion

**Synchronization barriers and stage ordering** turn parallel computations into **meaningful, consistent outcomes**. Disjoint partitions protect write ownership; barriers protect **dependency order**; snapshots and double buffering keep inputs stable; epochs/versions and proper publication prevent stale or partial data from leaking.

In DOP, define every stage with explicit **read/write sets, input versions, outputs, and completion conditions**. In DOD, structure kernels over SoA/ECS chunks, batches, and SIMD to maximize locality without letting structural changes or shared state scramble stage ordering. **A sound barrier is more than counting workers; it guarantees all prerequisite data is complete, safely published, and version-matched before the next stage begins.** Place barriers at **real dependencies**, design failure paths, and balance correctness against synchronization cost using measurements.
