# Data Contention and Conditions for Lock-Free Concurrent Execution Across Tasks

> **Chapter:** Concurrent Processing  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Focus:** Distinguishing data races from logical races and *false sharing*; designing data, write-region ownership, and publication points so multiple tasks process in parallel without locks during the **compute phase**, while understanding the limits of atomics, barriers, message passing, and lock-free algorithms.

A system processing millions of records often wants to split work across multiple CPU cores. An intuitive idea is letting four workers access one large array and each process a portion. Yet if two workers accidentally update the same slot, if one reads while another mutates, or if a record moves to another chunk while a system is iterating, results can go wrong and become notoriously hard to reproduce.

A common reaction is wrapping the shared data in a **lock (mutex)**. Locks can be correct and necessary, but they also bring contention overhead, waiting, deadlock risks, and reduced parallel scaling if protected regions are too coarse.

A stronger **Data-Oriented Programming (DOP)** mindset designs data and task boundaries so **workers do not contend for write access in the first place**:

- Each worker writes only to an **exclusively owned** data region.
- Multiple workers may read the **same stable snapshot**.
- Private results are assembled at an **explicit synchronization point**.
- Operations that genuinely mutate shared state are moved to a coordination phase, message passing, or appropriate synchronization primitives.
- Entity IDs, storage locations, and publication points are separated so the system is not "correct per loop yet broken across the pipeline."

**Not needing locks in a phase** does not mean **needing no synchronization anywhere**. And **lock-free** in concurrent-algorithm terminology is a far stricter technical guarantee than "code that does not mention `mutex`." This lesson clarifies both.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **race conditions**, **data races**, **false sharing**, and **contention** using concrete examples.
2. Identify the **read** and **write** address sets of each task to prove when tasks can run concurrently.
3. Design **non-overlapping data partitions**, stable inputs, and per-worker outputs to avoid locks during processing.
4. Explain why **a single atomic write** does not automatically turn multiple writes into a transaction.
5. Distinguish **happens-before**, barriers, publication, and visibility from observed program order.
6. Write TypeScript and Node.js `worker_threads` examples using `SharedArrayBuffer` with exclusive output ranges.
7. Apply `Atomics` appropriately and recognize atomic limits on different data types.
8. Handle **reductions** via per-worker partial results, accounting for numerical precision and reproducibility.
9. Connect partitioning design to **SoA, ECS chunks, structural barriers, batching, cache locality, and SIMD**.
10. Test and measure to prove a design is both **race-free by contract** and beneficial on real workloads.

## 2. Core Concepts: Concurrency, Parallelism, and Sharing

**Concurrency** is the ability to manage multiple tasks whose lifetimes overlap logically. Tasks may interleave on one core or execute across multiple cores.

**Parallelism** is actually executing multiple pieces of work simultaneously, such as across distinct CPU cores.

**Shared memory** is a data region accessible to multiple tasks/workers. If all tasks only read a completed snapshot, that shared region generally needs no locks during reads. If any task writes, you must specify who reads/writes when and via which mechanism.

**Synchronization** refers to mechanisms establishing ordering and coordination across tasks: mutexes, semaphores, atomics, barriers, messages, queues, or joins.

| Term | Question to ask | Example |
|---|---|---|
| Concurrency | Can tasks interleave? | Two requests accessing an account concurrently |
| Parallelism | Do they execute simultaneously on multiple cores? | Four workers processing four chunks |
| Ownership | Who is allowed to write this data region? | Worker 2 owns rows 20,000–29,999 |
| Data race | Is there an unsynchronized conflicting memory access under the memory model? | Two C++ threads writing a plain `counter` |
| Logical race | Does the outcome depend improperly on event order? | Two check-and-deduct balance commands |
| False sharing | Do two private write regions share a cache line? | Two workers updating adjacent counters |
| Publication | When is the output considered complete? | Parent reads only after joining all workers |

### 2.1. Do Not Equate "Lock-Free" with "Zero Shared State"

A task can use a `SharedArrayBuffer` and still need no mutex if it writes only to a **non-overlapping range**. Conversely, an application using only message passing can still exhibit **logical races** if two requests update the same external resource in uncontrolled order.

### 2.2. Thread Diagrams Alone Do Not Prove Correctness

A diagram splitting data into four parts is only a proposal. To prove safety, identify the **actual memory addresses read and written**, including auxiliary buffers, lookup maps, counters, caches, allocators, logging, and hidden operations inside called functions.

## 3. How Do Race Conditions and Data Races Differ?

A **race condition** is a situation where the output depends on the relative timing or ordering of tasks, and that dependency violates the contract.

A **data race** has a strict language memory-model definition. In C++, for example, two concurrent accesses to the same memory location—at least one a write—without proper synchronization and not appropriate atomic operations form a data race; program behavior becomes **undefined behavior**.

Not every race condition is a data race.

### 3.1. Logical Bug Even When Every Access Is Atomic

Suppose 1 ticket remains. Both tasks execute:

```text
A: read tickets = 1
B: read tickets = 1
A: sees >0, confirms order
B: sees >0, confirms order
A: writes tickets = 0
B: writes tickets = 0
```

Even if every read and write of `tickets` uses individual atomic operations, avoiding a low-level data race, **both orders get confirmed for one ticket**. The invariant "never oversell tickets" is still broken.

This is a **check-then-act** bug: checking the condition and applying the state change must form a single logical atomic unit. It can be solved via database transactions, a CAS loop with proper semantics, or a single owner serializing commands.

### 3.2. Classic Data Race Example in C++

```cpp
#include <thread>

int counter = 0;

void increment() {
    for (int i = 0; i < 100000; ++i) {
        ++counter; // Unsynchronized.
    }
}

int main() {
    std::thread a(increment);
    std::thread b(increment);
    a.join();
    b.join();
}
```

Two threads modify a non-atomic `counter`, creating a **C++ data race**. Do not assume the effect is merely "sometimes less than 200,000"; because it is undefined behavior, the compiler can produce unpredictable results. Calling `join` at the end only waits for threads to finish—**it does not repair conflicting accesses that already happened**.

A correct fix for a **single counter**:

```cpp
#include <atomic>
#include <thread>

std::atomic<int> counter{0};

void increment() {
    for (int i = 0; i < 100000; ++i) {
        counter.fetch_add(1, std::memory_order_relaxed);
    }
}

int main() {
    std::thread a(increment);
    std::thread b(increment);
    a.join();
    b.join();
    const int result = counter.load(std::memory_order_relaxed);
    // result == 200000 assuming no other logical errors.
}
```

`memory_order_relaxed` suffices here when only **atomicity of the counter** is needed and it is not publishing other data. If the counter acts as a "data is ready" signal, use **release/acquire or equivalent synchronization**.

## 4. Reasoning with Read Sets and Write Sets

For two tasks `A` and `B`, define:

- \(R_A\): set of locations A reads.
- \(W_A\): set of locations A writes.
- \(R_B\): set of locations B reads.
- \(W_B\): set of locations B writes.

For two tasks to run concurrently **with zero conflicting read/write accesses on the data under consideration**, we can require:

\[
W_A\cap W_B=\varnothing,
\]

\[
W_A\cap R_B=\varnothing,
\]

\[
W_B\cap R_A=\varnothing.
\]

Both tasks **are allowed to read the same data**:

\[
R_A\cap R_B
\]

may be non-empty, provided shared data is never written during the read phase.

This is an intuitive sufficient condition for **address-level independence**. It does not suffice to prove the entire program correct if there is I/O, clocks, allocators, exceptions, event ordering, or external resources.

### 4.1. Geometric Example on Arrays

```text
Input A: [0 ................................ N-1]
             both workers only read

Output B:
  Worker 0 writes [0 ........ M-1]
  Worker 1 writes [M ........ N-1]
               non-overlapping boundary
```

With **unmodified** input `A` and output `B` **not yet exposed to consumers**, two workers can compute independently. The parent waits for both to finish before publishing `B`.

### 4.2. Access Conflict Table

| Task A | Task B | Safe without mutex? | Condition |
|---|---|---|---|
| Read X | Read X | Yes | X is a stable snapshot |
| Write X | Read Y | Yes | X and Y do not alias |
| Write range X[0..99] | Write range X[100..199] | Potentially | No cross-access, clear ownership |
| Write X[i] | Write X[i] | Not by default | Needs coordination or redesign |
| Read X[i] | Write X[i] | Not by default | Needs ordering/snapshot/appropriate atomic |
| Write two areas on same cache line | Write two distinct slots | Can be correct yet slow | See false sharing |
| Two DB statements on two rows | Two DB statements on a shared index | Must check | Constraints/transactions can interact |

### 4.3. Hidden Shared Memory Breaks the Proof

If workers A and B receive disjoint output slices, yet both update:

```text
globalProcessedCount++
globalErrors.push(...)
sharedScratchBuffer[0] = ...
```

then partitioning output **is no longer sufficient**. Replace those shared structures with:

- Per-worker local counters, summed after join.
- Per-worker error lists, merged in deterministic order.
- Per-worker private scratch buffers.
- Atomic counters if live progress really must be exposed mid-run.

## 5. Five Conditions for a Lockless Compute Phase

A partitioned design requiring no mutexes during the **compute phase** typically needs all five conditions simultaneously:

1. **Exclusive write ownership:** each mutable location is written by exactly one worker in that phase, or shared operations are synchronized separately.
2. **Stable inputs:** workers do not read data being mutated concurrently by another worker outside the contract.
3. **No unexpected aliasing:** views, slices, or components do not overlap regions thought to be independent.
4. **No order-dependent side effects:** or side effects are deferred/collected into a separate phase.
5. **Clear completion and publication point:** no consumer treats output as complete before all relevant workers finish.

These conditions let you **avoid mutexes inside every loop**. Waiting on workers, exchanging data, transferring ownership, and publishing results still rely on coordination mechanisms.

### 5.1. A Memorable Formula

**Shared immutable reads + private partitioned writes + post-sync merge** is a strong pattern:

```mermaid
flowchart TD
    A["Validated input snapshot"] --> B["Partition work"]
    B --> C["Worker 0: output region 0"]
    B --> D["Worker 1: output region 1"]
    B --> E["Worker 2: output region 2"]
    C --> F["Join/barrier"]
    D --> F
    E --> F
    F --> G["Verify postconditions"]
    G --> H["Publish snapshot"]
```

Do not turn this diagram into an algorithmic claim of "lock-free": workers may wait at join, and the runtime may use mutexes inside schedulers or allocators.

## 6. Partitioning Non-Overlapping Ranges

For \(N\) elements and \(P\) workers, a simple formula for nearly equal ranges:

\[
start_w=\left\lfloor \frac{wN}{P}\right\rfloor
\]

\[
end_w=\left\lfloor \frac{(w+1)N}{P}\right\rfloor,\quad 0\le w<P.
\]

Each worker owns the half-open interval `[start,end)`. These intervals:

- Do not overlap.
- Cover all of `[0,N)`.
- Can be empty if `P>N`.
- Differ in length by at most 1.

Example \(N=10\), \(P=3\):

| Worker | `start` | `end` | Element count |
|---|---:|---:|---:|
| 0 | 0 | 3 | 3 |
| 1 | 3 | 6 | 3 |
| 2 | 6 | 10 | 4 |

### 6.1. TypeScript Range-Partitioning Function

```typescript
type Range = Readonly<{
  start: number;
  end: number;
}>;

function partitionRanges(
  length: number,
  workerCount: number
): readonly Range[] {
  if (
    !Number.isSafeInteger(length) ||
    length < 0 ||
    !Number.isSafeInteger(workerCount) ||
    workerCount < 1
  ) {
    throw new RangeError("Invalid length/workerCount");
  }

  const ranges: Range[] = [];

  // Avoid multiplying length * workerCount in the formula.
  for (let w = 0; w < workerCount; w++) {
    ranges.push({
      start: Math.floor(w * (length / workerCount)),
      end: Math.floor((w + 1) * (length / workerCount)),
    });
  }

  return ranges;
}
```

**Precision note:** the TypeScript formula above uses floating-point division and multiplication to avoid naive integer multiplication overflow, though it is not guaranteed exact for arbitrarily huge safe integer pairs. For practical arrays bounded by allocation limits, always verify ranges **cover everything without overlap**. If auditing up to `Number.MAX_SAFE_INTEGER`, use integer quotient/remainder division rather than floating-point rounding.

An exact quotient–remainder implementation:

```typescript
function partitionExactly(
  length: number,
  workerCount: number
): readonly Range[] {
  if (
    !Number.isSafeInteger(length) ||
    length < 0 ||
    !Number.isSafeInteger(workerCount) ||
    workerCount < 1
  ) {
    throw new RangeError("Invalid parameters");
  }

  const base = Math.floor(length / workerCount);
  const extra = length % workerCount;
  const ranges: Range[] = [];

  let cursor = 0;

  for (let w = 0; w < workerCount; w++) {
    const size = base + (w < extra ? 1 : 0);
    const start = cursor;
    cursor += size;
    ranges.push({ start, end: cursor });
  }

  if (cursor !== length) {
    throw new Error("Partitioning failed to cover length");
  }
  return ranges;
}
```

This version gives every worker shares differing by at most 1; the order of longer vs. shorter slices differs from the floor formula above, and both are valid when the goal is simply partitioning.

### 6.2. Testing Partitioning

```typescript
import { strict as assert } from "node:assert";

const ranges = partitionExactly(10, 3);

assert.deepEqual(ranges, [
  { start: 0, end: 4 },
  { start: 4, end: 7 },
  { start: 7, end: 10 },
]);

const visited = new Uint8Array(10);
for (const { start, end } of ranges) {
  for (let i = start; i < end; i++) {
    assert.equal(visited[i], 0); // No overlap.
    visited[i] = 1;
  }
}
assert.ok(visited.every(x => x === 1));
assert.deepEqual(partitionExactly(0, 4), [
  { start: 0, end: 0 },
  { start: 0, end: 0 },
  { start: 0, end: 0 },
  { start: 0, end: 0 },
]);
```

## 7. Range-Processing Loop: Pure at Boundaries, Locally Mutable Inside

Suppose each input element is a `float64` value; computation:

\[
out[i] = input[i]\times scale + bias.
\]

Each `out[i]` depends solely on `input[i]` and two stable parameters. Different indices clearly **have no data dependencies between outputs**.

```typescript
function transformRange(
  input: Float64Array,
  output: Float64Array,
  start: number,
  end: number,
  scale: number,
  bias: number
): void {
  if (
    !Number.isSafeInteger(start) ||
    !Number.isSafeInteger(end) ||
    start < 0 ||
    start > end ||
    end > input.length ||
    output.length !== input.length ||
    !Number.isFinite(scale) ||
    !Number.isFinite(bias)
  ) {
    throw new RangeError("Invalid range or parameters");
  }

  for (let i = start; i < end; i++) {
    output[i] = input[i] * scale + bias;
  }
}

function transformSequential(
  input: Float64Array,
  scale: number,
  bias: number
): Float64Array {
  const output = new Float64Array(input.length);
  transformRange(
    input, output, 0, input.length, scale, bias
  );
  return output;
}
```

**Parallel execution contract:** workers read the same unmodified `input`; each receives disjoint output slices; `output` does not alias `input` in a way that mutates source values before other workers read them; nobody reads `output` as complete before join.

### 7.1. Why `Readonly` Alone Is Not Enough

TypeScript's `Readonly<...>` does not prevent runtime mutation of `Float64Array` elements. If a worker keeps a reference to the input typed array with write access, the "read-only" contract is merely a promise, not an enforced boundary.

Options:

- Copy the input and withhold writable references from others.
- Transfer ownership using a transferable `ArrayBuffer`.
- Use a `SharedArrayBuffer` with a phase contract: **no worker writes input during the compute phase**.
- Use a language ownership/borrowing type system with static checking and proper synchronization primitives.

### 7.2. Do Not Alias Input and Output In-Place When Aliases Exist

If one worker uses the same buffer for input/output while another worker reads a **completely disjoint** range of that buffer, addresses may not conflict if there are never halo/cross-range reads. However, this becomes hard to prove once algorithms use neighbors or multiple passes. Keeping input and output separate is a safer, easier-to-verify default.

## 8. Moving from One Loop to Many Workers Does Not Automatically Speed Up Execution

Total time can consist of:

\[
T_{\mathrm{total}}
=
T_{\mathrm{startup}}
+
T_{\mathrm{partition}}
+
T_{\mathrm{compute}}
+
T_{\mathrm{join}}
+
T_{\mathrm{publish}}.
\]

If the kernel takes 0.1 ms while spawning four new workers takes more, parallel execution slows things down. For kernels reading/writing huge arrays with minimal math, all workers may **contend on the same DRAM bandwidth**, preventing linear scaling with cores.

### 8.1. Speedup Depends on More Than Worker Count

\[
Speedup(P)=\frac{T(1)}{T(P)}
\]

Speed can be bottlenecked by:

- Inherently sequential portions.
- Worker creation/wakeup, scheduling, and join overhead.
- Memory bandwidth, cache/TLB, NUMA, and data placement.
- Uneven load distribution.
- False sharing and cache-coherence traffic.
- I/O tasks limited by external services or databases.
- GC/allocator overhead and runtime contention.

Eliminating lock contention is valuable, yet **if the bottleneck shifts to memory bandwidth, adding more workers will not help**.

## 9. Node.js Practice: SharedArrayBuffer with Exclusive Write Ranges

This is a runnable Node.js **ES module** JavaScript program demonstrating a real parallel phase. We use a single file `disjoint-workers.mjs`:

- Parent allocates `SharedArrayBuffer`s for input and output.
- Workers read input and write only their assigned half-open output range.
- Parent waits for **completion of all workers** before reading results.
- **No `Atomics` are used to write each `float64`**, because no two workers write the same element and output is not published mid-run.

```javascript
// disjoint-workers.mjs
import { Worker, isMainThread, workerData } from "node:worker_threads";
import assert from "node:assert/strict";

const N = 10_001;
const SCALE = 2.5;
const BIAS = 7;

function runWorker() {
  const {
    inputBuffer,
    outputBuffer,
    start,
    end,
    scale,
    bias,
  } = workerData;

  const input = new Float64Array(inputBuffer);
  const output = new Float64Array(outputBuffer);

  if (
    !Number.isInteger(start) ||
    !Number.isInteger(end) ||
    start < 0 ||
    end < start ||
    end > input.length ||
    output.length !== input.length
  ) {
    throw new Error("Invalid worker range");
  }

  for (let i = start; i < end; i++) {
    output[i] = input[i] * scale + bias;
  }
}

function startRangeWorker(data) {
  return new Promise((resolve, reject) => {
    const worker = new Worker(
      new URL(import.meta.url),
      { workerData: data }
    );

    worker.once("error", reject);
    worker.once("exit", (code) => {
      if (code === 0) resolve();
      else reject(new Error("Worker exit code: " + code));
    });
  });
}

async function runParent() {
  const inputBuffer = new SharedArrayBuffer(
    Float64Array.BYTES_PER_ELEMENT * N
  );
  const outputBuffer = new SharedArrayBuffer(
    Float64Array.BYTES_PER_ELEMENT * N
  );

  const input = new Float64Array(inputBuffer);
  const output = new Float64Array(outputBuffer);

  for (let i = 0; i < N; i++) {
    input[i] = i / 4;
  }

  const middle = Math.floor(N / 2);

  // Ranges [0,middle) and [middle,N) do not overlap.
  // Wait for all workers to finish, even if one fails.
  const outcomes = await Promise.allSettled([
    startRangeWorker({
      inputBuffer,
      outputBuffer,
      start: 0,
      end: middle,
      scale: SCALE,
      bias: BIAS,
    }),
    startRangeWorker({
      inputBuffer,
      outputBuffer,
      start: middle,
      end: N,
      scale: SCALE,
      bias: BIAS,
    }),
  ]);

  const failure = outcomes.find(
    (item) => item.status === "rejected"
  );
  if (failure !== undefined && failure.status === "rejected") {
    throw failure.reason;
  }

  // Only after both workers exit cleanly:
  for (let i = 0; i < N; i++) {
    assert.equal(
      output[i],
      input[i] * SCALE + BIAS
    );
  }

  console.log("PASS:", N, "elements");
}

if (isMainThread) {
  await runParent();
} else {
  runWorker();
}
```

Run with:

```text
node disjoint-workers.mjs
```

This is a Node.js demonstration, not automatic multi-CPU browser execution. **Browsers and the Web Worker API** have different worker creation patterns and `SharedArrayBuffer` prerequisites, such as cross-origin isolation security headers.

### 9.1. Why Is No Mutex Needed for Output?

Each output index belongs to exactly one worker during this phase. Workers never write the same slot, never read each other's output, and never modify input. The parent awaits `Promise.allSettled` for **both workers** to exit, checks for failures, and only then reads output to verify. On error, the partial buffer is not published.

Still, there is **completion synchronization** via worker exit/join. If parent read `output` before both workers finished, it would observe incomplete data.

### 9.2. Are There Hidden Locks in the Runtime?

Node.js and the OS may use synchronization internally inside the worker runtime, scheduler, and allocator. Saying **"lockless in the data kernel"** is far more accurate than claiming **"the whole program is lock-free."**

### 9.3. What If Two Ranges Accidentally Overlap?

If worker 0 writes `[0, 7000)` and worker 1 writes `[5000, N)`, both write `[5000,7000)`. Even if both happen to compute the same value with the same formula here, **the ownership contract is broken**. With differing formulas or accumulation, outputs become schedule-dependent; fix the partitioning rather than relying on coincidental identical writes.

## 10. SharedArrayBuffer Does Not Make Every Update Atomic

A `SharedArrayBuffer` lets workers share memory. It **does not make** an expression like:

```javascript
counter[0] = counter[0] + 1;
```

an atomic update. That is a **read → compute → write** sequence that can interleave. Multiple workers incrementing one slot can lose increments.

For supported integer typed arrays, JavaScript provides **`Atomics`**.

```javascript
const buffer = new SharedArrayBuffer(4);
const counter = new Int32Array(buffer);

// Assuming multiple workers hold references to this buffer:
Atomics.add(counter, 0, 1);

// Atomically read the value:
const current = Atomics.load(counter, 0);
```

**Limits:** `Atomics.add`/`load` do not work directly on `Float32Array` or `Float64Array`. Supported integer typed arrays depend on the operation per spec, such as `Int32Array` and `BigInt64Array`. Using `Int32Array` carries a signed 32-bit range; counters can **wrap around on overflow**, so enforce bounds or select appropriate types/strategies.

### 10.1. What Can Atomics Do?

An atomic read-modify-write on **a single location** prevents lost updates on that location under its memory semantics. It also participates in runtime ordering/synchronization rules.

Atomics **do not make** a multi-step sequence atomic:

```text
read balance
check sufficient funds
write new balance
record transaction
emit notification
```

That spans multiple steps with cross-cutting invariants, requiring transactions, properly designed CAS loops, single-owner serialization, or similar designs.

## 11. Do Not Confuse Data Races with False Sharing

Two workers can write **two independent variables** with zero data races, yet cache coherence still manages the same **cache line**.

Suppose a 64-byte cache line on the target CPU holds two 8-byte counters side by side:

```text
Cache line:
+-----------------------------------------------------+
| counterA | counterB | other data ...                |
+-----------------------------------------------------+

Worker A writes only counterA
Worker B writes only counterB
```

Logically, workers A and B write distinct addresses. Because both sit in one cache line, cores repeatedly transfer line ownership, causing **false sharing** and hurting throughput.

### 11.1. Sensible Mitigations

- Partition work into **sufficiently large ranges/chunks**.
- Place frequently updated per-worker counters in separate regions, considering padding/alignment if profiling confirms false sharing.
- Keep partial counters in worker-private memory and merge only at phase end.
- Avoid multiple workers writing metadata on the same cache line.
- Inspect profiler/coherence events when tooling is available.

**Not all adjacent elements cause severe false sharing.** When each worker writes a large contiguous slice once, only a few boundary lines overlap and overhead is small. False sharing hurts most when adjacent slots/counters are updated repeatedly on the same line.

### 11.2. Fix Data Races for Correctness; Fix False Sharing for Performance

A C++ data race is a correctness bug. A race-free program with false sharing produces right answers slowly.

Never try to "fix" a data race with padding: if two threads write **the same variable**, change ownership or synchronization rather than merely moving addresses apart.

## 12. Use Partial Results Instead of Hot Shared Counters

One way to eliminate global counter contention:

**Shared counter approach:**

```text
Worker 0 ── Atomics.add(counter,1) ─┐
Worker 1 ── Atomics.add(counter,1) ─┼── same cache line
Worker 2 ── Atomics.add(counter,1) ─┘
```

**Partial counter approach:**

```text
Worker 0 → localCount0
Worker 1 → localCount1
Worker 2 → localCount2
                   ↓
              Join / reduce
                   ↓
               totalCount
```

During computation, each worker updates only its private variable. The parent sums partials after join.

### 12.1. Range-Counting Example

```typescript
type CountResult = Readonly<{
  range: Range;
  positive: number;
  nonPositive: number;
}>;

function countRange(
  input: Float64Array,
  range: Range
): CountResult {
  let positive = 0;
  let nonPositive = 0;

  for (let i = range.start; i < range.end; i++) {
    if (input[i] > 0) positive++;
    else nonPositive++;
  }

  return { range, positive, nonPositive };
}

function countAll(
  input: Float64Array,
  workerCount: number
): Readonly<{ positive: number; nonPositive: number }> {
  const ranges = partitionExactly(
    input.length, workerCount
  );

  // Illustrates splitting/merging algorithm sequentially.
  const partials = ranges.map(r => countRange(input, r));

  let positive = 0;
  let nonPositive = 0;

  for (const part of partials) {
    positive += part.positive;
    nonPositive += part.nonPositive;
  }

  return { positive, nonPositive };
}
```

This code intentionally **does not spawn real workers yet**; it establishes the data contract and merge logic. In parallel execution, each worker produces its own `CountResult` and sends it back to the parent. `number` counts must stay within safe integer bounds, or use a wider type for massive datasets.

### 12.2. Merging Is Not Always Trivial

If outputs are ID sets, specify ordering and deduplication rules. If outputs are histograms, workers can build local tables and merge, though with millions of buckets `workers × buckets` memory may blow the budget. In that case, shard by key or use an appropriate concurrent structure.

## 13. Floating-Point Reduction and Determinism

A parallel sum is typically computed as:

\[
S=\sum_{w=0}^{P-1}S_w,
\]

where \(S_w\) is the sum over worker \(w\)'s range. Binary floating-point is not strictly associative:

\[
(a+b)+c \neq a+(b+c)
\]

at the bit level due to rounding.

If ranges are split and merged in worker order, results can differ from a single sequential pass over the input. That is not necessarily a bug if the contract allows **numerical tolerance**, though you cannot claim both versions are always bit-for-bit identical.

### 13.1. Reproducibility Rules

If stable repeatable results are needed in the same environment:

1. Choose fixed partitioning and element traversal order within each range.
2. Each worker computes partials under fixed rules.
3. Merge partials in a fixed worker order.
4. Pin numeric types and floating-point arithmetic settings.
5. Verify compiler/runtime and hardware differences if cross-platform reproducibility is needed.

A fixed reduction tree is far more stable than merging in worker completion order. Still, it **does not automatically guarantee bit-for-bit parity across all architectures**.

### 13.2. Order-Dependent Numeric Example

```typescript
const values = [1e16, 1, -1e16];

const leftToRight = (values[0] + values[1]) + values[2];
const anotherOrder = (values[0] + values[2]) + values[1];

// In JavaScript Number (IEEE-754 double):
// leftToRight may equal 0.
// anotherOrder may equal 1.
```

For currency, properly scaled integers/decimals and range bounds may be required. Never put large financial totals into a `Float64Array` just to vectorize easily.

## 14. Using Message Passing to Transfer Ownership

An alternative to shared mutable memory gives **each worker its own data** and passes results via messages:

```text
Parent:
  split work → send to Workers 0/1/2

Worker:
  receive private input
  compute into private buffer
  send result or transfer buffer

Parent:
  receive all messages
  check indices/IDs
  assemble results
  publish
```

In Node.js `worker_threads` and similar JS environments, `postMessage` uses structured clone; `ArrayBuffer`s can be **transferred** instead of cloned. Once transferred, the sender's `ArrayBuffer` is detached, revoking prior access.

**`SharedArrayBuffer` does not transfer ownership via detaching like `ArrayBuffer` does**; multiple workers continue sharing access and require synchronization rules.

### 14.1. Message Passing Does Not Eliminate All Logical Races

Two workers can send two "decrement inventory" messages concurrently. If the parent violates invariants or callbacks update external storage in uncontrolled order, the system can still oversell.

Message passing **narrows shared scope and clarifies coordination points**. It does not replace transactions or domain invariants.

### 14.2. Preserve IDs When Returning Results

When splitting ranges and receiving results out of order, messages should carry:

```typescript
type PartitionResult<T> = Readonly<{
  partitionId: number;
  start: number;
  end: number;
  values: readonly T[];
}>;
```

The parent must verify ranges, total element count, zero overlaps, and matching input version before assembling. Never assume worker 0's message arrives before worker 1's.

## 15. Atomic Publication and Completion Points

If a worker populates `payload` and sets a `ready` flag, the consumer must know **when reading payload is legal** and **how writes become visible**.

```text
Producer:
  write payload[0..N)
  publish ready

Consumer:
  wait for ready
  read payload[0..N)
```

If `ready` is a plain unsynchronized variable, the consumer can observe inconsistent data under the language memory model.

### 15.1. C++ Release/Acquire Illustration

```cpp
#include <atomic>

struct Slot {
    int payload = 0;
    std::atomic<bool> ready{false};
};

void produce(Slot& slot) {
    slot.payload = 42;
    slot.ready.store(true, std::memory_order_release);
}

int consume(Slot& slot) {
    while (!slot.ready.load(std::memory_order_acquire)) {
        // Demo: busy-spin. Production needs backoff/wait.
    }
    return slot.payload;
}
```

When the consumer reads `true` via acquire load from a matching release store, writes before the release are published under a **synchronizes-with/happens-before** relationship. This example holds only when:

- The producer alone writes payload and does not mutate it while the consumer reads.
- There is a protocol for **single-shot publication** or explicit slot reuse.
- The consumer never reads payload before seeing `ready`.
- No other task violates ownership.
- The slot stays alive throughout the access window.

If the producer resets `ready=false` and overwrites payload for a second round while an old consumer still reads, **a single boolean flag is no longer enough**. You need multi-state protocols, sequence numbers, double buffering, or a synchronized queue.

### 15.2. "Finished Writing" and "Visible" Are Different

A worker may finish computing, yet another consumer still needs an **ordering and synchronization relationship** to read safely. `join`, message delivery, mutexes, or release/acquire establish publication boundaries in their respective APIs and memory models.

**Never use `setTimeout` or a fixed sleep** to assume a worker finished; scheduling never guarantees completion within a guessed duration.

## 16. Memory Ordering: Atomics Are Not Only "Atomic Reads/Writes"

When multiple threads share memory, besides "could updates be lost?", ask **how ordering across reads and writes is guaranteed**.

In C++, common memory orders include:

| Order | Main meaning | Typical use case |
|---|---|---|
| `memory_order_relaxed` | Atomicity on the atomic location only; no publication ordering for other data | Counting independent events |
| `memory_order_release` | Signals after preparing data so a matching acquire observes it | Producer publishing a slot |
| `memory_order_acquire` | Pairs with release to observe published data | Consumer reading slot after ready flag |
| `memory_order_acq_rel` | Both acquires and releases in a read-modify-write | CAS or queue protocols |
| `memory_order_seq_cst` | Adds a single total modification order across seq_cst atomics | Simpler reasoning, still requires sound protocol |

Never say "release/acquire is faster than seq_cst so always pick it" without proving the protocol. Wrong memory ordering lets consumers read partially published data.

### 16.1. Relaxed Counters and Publication Flags Are Different Problems

A counter tracking completed requests needs no ordering guarantees for companion payloads if used purely as a metric. `fetch_add(relaxed)` may fit.

However, if a consumer reads `completedCount == N` and proceeds to read **non-atomic result buffers**, a proper synchronizing publication mechanism is mandatory. Never assume "atomic counter reaches N" automatically publishes unrelated memory unless the memory-ordering protocol and writes were explicitly designed for it.

### 16.2. Do Not Copy C++ Rules Verbatim to JavaScript

In C++, non-atomic data races cause undefined behavior. JavaScript with `SharedArrayBuffer` defines its own memory model and `Atomics` in ECMAScript; do not import "every race is C++ UB" directly into JS.

Still, **logical hazards**—reading torn state, lost updates, missing cross-task ordering—still occur. Use the right primitives and test under the target language/runtime model.

### 16.3. Publication Timing Must Be Part of the Contract

A result slot may follow states:

```text
UNINITIALIZED → WRITING → READY → CONSUMED
```

If consumers may read only in `READY`, proper synchronization signals must guard entering that state and associated data. Reusing slots also requires preventing producers from overwriting before consumers finish. **One ready flag alone cannot manage multi-round lifecycles.**

## 17. Lock-Free, Wait-Free, and "Lockless" Are Different

This is one of the most important terminological distinctions.

**Lock avoidance / lockless in a phase:** designing tasks so mutexes are unnecessary during processing, typically via ownership and partitioning. E.g., each worker exclusively writes an output slice.

**Lock-free (progress guarantee):** a concurrent algorithm guaranteeing **system-wide progress** even if some threads stall or pause, under the algorithm's model assumptions. It does not mean every thread always finishes fast, nor does it simply mean "code without `mutex`."

**Wait-free:** every operation by every thread finishes in a bounded number of steps under the model's assumptions. This is strictly stronger than lock-free.

**Obstruction-free:** an operation finishes if it eventually runs in isolation without contention.

| Concept | Typical guarantee | Common misconception |
|---|---|---|
| No mutex in kernel | No locks on partitioned data | Barriers/joins still exist |
| Lock-free | At least one operation makes progress under contention | Individual threads can still starve |
| Wait-free | Every operation has a bounded step count | Much harder to design |
| Obstruction-free | Progress when uncontended | Can livelock under contention |
| Mutex-based | Protects critical sections | Threads wait for lock holder, but complex invariants are easier to prove |

### 17.1. A CAS Loop Does Not Automatically Prove Lock-Freedom

`compare_exchange` is a useful building block for mutex-free algorithms. Yet overall algorithm correctness and progress also involve:

- Memory allocation and reclamation.
- The ABA problem.
- Multi-field and multi-node updates.
- Retry loops and failure paths.
- Callbacks or hidden blocking steps.
- Platform support for lock-free atomic primitives.

**Never claim a queue is lock-free just because a snippet uses `CAS`.**

### 17.2. When to Use Locks

If multiple threads must update a complex structure under tight multi-field invariants, a mutex with a **short, easy-to-audit critical section** can be the right choice. Avoiding locks is not an absolute goal; the goal is **correctness and appropriate performance**.

Sometimes a better architectural move is **routing commands to one owner** instead of forcing a complex mutable tree to be lock-free at any cost.

## 18. CAS Example: Reserving a Finite Resource

Suppose `remaining` seats exist; each task attempts to reserve one seat. We want to succeed only if `remaining > 0` and never go negative.

C++ code:

```cpp
#include <atomic>

std::atomic<int> remaining{2};

bool tryReserveOne() {
    int oldValue =
        remaining.load(std::memory_order_relaxed);

    while (oldValue > 0) {
        if (remaining.compare_exchange_weak(
                oldValue,
                oldValue - 1,
                std::memory_order_relaxed,
                std::memory_order_relaxed)) {
            return true;
        }

        // On CAS failure, oldValue updates to the newly
        // observed value; retry if > 0.
    }

    return false;
}
```

Here, atomics protect **a single counter**, and every reservation follows the same rule. `memory_order_relaxed` suffices for the count invariant because the counter does not publish another payload.

**However:** upon success, if the task must also insert a DB record, send an email, or append transaction history, those steps **do not become part of one transaction** with the CAS. If an external step fails after decrementing, you need compensation/retry and idempotency. For real inventory in a database, a conditional UPDATE inside a transaction is usually where the invariant belongs—not merely an in-RAM C++ counter.

### 18.1. The ABA Problem and Lifetime Changes

In a lock-free queue/stack, thread 1 reads pointer to node A, then other threads pop A, push B, and reuse A's old address for a new node A'. When thread 1 runs CAS, bits look unchanged (A == A), yet the object's lifecycle changed.

That is the **ABA problem**. Mitigations include tagged/versioned pointers, hazard pointers, epoch-based reclamation, or controlled memory management.

Generational entity handles in ECS share a **similar idea about identity lifetimes**, though they do not automatically solve memory reclamation in general lock-free structures.

## 19. Race Conditions Can Happen Even on a Single Event Loop

In Node.js, a single JavaScript event loop runs synchronous callbacks sequentially. However, `async` functions can **interleave across `await`**. Two CPU threads are not needed to create a logical race.

Example:

```typescript
type AccountRepo = {
  getBalance(id: string): Promise<number>;
  setBalance(id: string, balance: number): Promise<void>;
};

async function unsafeWithdraw(
  repo: AccountRepo,
  accountId: string,
  amount: number
): Promise<boolean> {
  const oldBalance = await repo.getBalance(accountId);

  if (oldBalance < amount) return false;

  await repo.setBalance(
    accountId,
    oldBalance - amount
  );

  return true;
}
```

Two requests both read balance 100, each withdraws 80, and both write 20 and return success. A program needs zero shared-memory data races to break business logic.

### 19.1. Push the Invariant into Atomic Storage Operations

A database-level pattern uses a conditional update under the database's concurrency control:

```sql
UPDATE accounts
SET balance_minor = balance_minor - :amount_minor
WHERE account_id = :account_id
  AND balance_minor >= :amount_minor;
```

The application checks the affected row count. Across database engines, also account for isolation levels, constraints, transactions, and multi-table rules. This UPDATE **does not mean the database avoids locks**; it may use locks or MVCC to enforce correctness.

Key takeaway: **you cannot fix logical races by partitioning in-memory arrays** if the source of truth lives in a database updated concurrently by multiple requests.

### 19.2. Idempotency Solves a Different Problem from Locks

A withdrawal or order request may be retried after a timeout. An **idempotency key** prevents applying the exact same request twice, yet it does not stop two distinct valid requests **with different keys** from racing over the same balance. Both contracts are needed when workloads require them.

## 20. ECS: Ownership-Based Chunk Partitioning and Deferred Structural Changes

In ECS, a `MovementSystem` reads `Velocity` and writes `Position` per entity. If entities are stored in **non-overlapping chunks**, each worker can exclusively update positions within its assigned chunks.

```text
Archetype {Position, Velocity}

Chunk 0: E1..E1024  → Worker 0 writes Position in chunk 0
Chunk 1: E1025..    → Worker 1 writes Position in chunk 1
Chunk 2: ...         → Worker 2 writes Position in chunk 2

All can read immutable dt configuration.
```

This is a classic **disjoint mutable access** pattern, subject to conditions:

- Chunks are never reallocated or compacted while workers hold views.
- No other system writes `Position` for the same entities concurrently without coordination.
- Position/Velocity columns stay aligned with **the same entity at the same row**.
- Shared inputs like `dt` or lookup tables stay stable during the phase.
- Results are published after all chunks finish.

### 20.1. Adding/Removing Components Is a Structural Change

If a worker decides an entity should lose `Velocity` and removes it immediately while other workers iterate:

- The entity may move archetypes.
- The last row swaps into the vacated slot.
- Other entities' location mappings change.
- Other workers' iterators/views can invalidate.

Therefore, workers should **enqueue structural commands** during the compute phase and apply them at a **structural barrier** once all iterators finish.

```mermaid
flowchart TD
    A["Stable ECS layout"] --> B["Workers process exclusive chunks"]
    B --> C["Each worker writes private command buffer"]
    C --> D["Join/barrier"]
    D --> E["Check duplicate and conflicting commands"]
    E --> F["Commit structural changes"]
    F --> G["Publish new layout"]
```

### 20.2. Command Buffers Also Need Deterministic Merging

Two systems might emit:

```text
Worker A: add Velocity(E, V1)
Worker B: destroy(E)
```

Without ordering rules, outcomes depend on whichever worker finishes first. Use phase order, priorities, sequence numbers, or explicit conflict-resolution rules; **never merge by message arrival order when determinism matters**.

### 20.3. ECS Archetypes Do Not Automatically Guarantee Race Freedom

Even if two systems read two distinct component types, they could touch shared chunk metadata, entity tables, or shared resources. A sound ECS scheduler analyzes each system's **component read/write sets** **and** external side effects.

## 21. Stencils, Halos, and "Disjoint Writes with Cross-Reads"

In grid simulations, an output cell depends on its neighbors:

\[
out[r,c]=\frac{in[r,c]+in[r-1,c]+in[r+1,c]}{3}
\]

(a vertical example, requiring boundary rules).

We can split output into row bands where each worker writes distinct rows, yet reads **inputs from adjacent bands** at borders.

### 21.1. When Is Halo Reading Safe?

With an **immutable input snapshot** and output in a separate buffer:

```text
Worker 0:
  reads input rows 0..100, including halo row 100
  writes output rows 1..99

Worker 1:
  reads input rows 99..200, including halo row 99
  writes output rows 100..199
```

Overlapping input reads are **permitted** because nothing writes `input` during the phase. Output ranges do not overlap, so write ownership stays clean.

### 21.2. In-Place Writes Break the Condition

If worker 0 overwrites `input[100]` while worker 1 needs old `input[100]`, workers are no longer independent. Results become schedule-dependent.

You need:

- Double buffering: `old` is read-only, `next` is partitioned for writes.
- Or an in-place algorithm with explicit dependency ordering and synchronization.
- Or domain decomposition with phased halo exchanges per time step.

Never assume "each worker writes different rows" makes a stencil safe **if neighbor reads hit memory being mutated by another worker**.

## 22. Dynamic Scheduling: Claiming Work Atomically, Processing Disjointly

Static range splitting is simple, yet if some elements cost far more than others, the worker stuck with a heavy range lags behind. One strategy is **dynamic chunk claiming**:

1. An atomic counter tracks the next unclaimed index.
2. Workers use atomic fetch-add to claim an unclaimed index range.
3. Each worker processes **only its claimed range** and writes matching output slots.
4. Workers repeat until no ranges remain.

```javascript
// Illustrates workers sharing an Int32Array next over SharedArrayBuffer;
// N must fit safely within Int32 bounds.
const CHUNK = 256;
const N = 100_000;

function claimChunk(next) {
  const start = Atomics.add(next, 0, CHUNK);
  if (start >= N) return null;

  return {
    start,
    end: Math.min(start + CHUNK, N),
  };
}
```

Because `Atomics.add` returns the previous value and updates atomically, no two workers receive the same `start` as long as the counter does not overflow and the protocol is respected.

**Important caveats:**

- This code only illustrates claiming; `next` must be a properly initialized shared `Int32Array`.
- Keep `N`, `CHUNK`, and claim count well away from `Int32` overflow/wrap-around.
- The atomic counter can become a **contention hotspot** if chunks are too small.
- Claiming work does not prove results committed successfully. If a worker dies mid-chunk, the claimed chunk remains **incomplete**.
- If recovery/retries are needed, maintain task status metadata or idempotency so side effects are not duplicated.

### 22.1. Why Atomic Claiming Does Not Make Everything Lock-Free

The system still has join/barriers, potential I/O or worker failures, and internal runtime scheduling. An atomic primitive allocates disjoint ranges cleanly; it does not prove lock-free progress for the **entire pipeline**.

### 22.2. Choosing Chunk Size

Too small: high atomic overhead and scheduler traffic. Too large: load imbalance when item costs vary. Test representative sizes and measure:

- Claim count.
- Completion-time spread across workers.
- End-of-phase wait time.
- Cache locality and memory bandwidth.
- Queue synchronization overhead.
- Cancellation or per-chunk retry latency.

## 23. Barriers, Failures, and Task Cancellation

An often-overlooked scenario: **one worker fails while others are still writing**.

If the parent immediately publishes output when one worker errors, it exposes partially written data. If the parent frees or reuses shared buffers while other workers remain running, it violates lifetimes and ownership.

### 23.1. Safer Failure Workflow

```text
Parent:
  allocate workspace
  partition and launch workers
  wait for all to succeed or fail
  if any failed:
      request cancel/drain or join all running workers
      do not publish partial buffer
      evaluate retry or discard workspace
  if all succeeded:
      verify postconditions
      publish snapshot
```

In Node.js, `Promise.all` **rejects immediately** on the first rejection; it does not automatically stop other in-flight promises or workers. To ensure all workers settle before cleanup, use `Promise.allSettled` or an explicit cancel + join protocol.

### 23.2. Cancellation Connects to Ownership

If a consumer cancels a request, workers can check a cancellation flag at chunk boundaries. Upon seeing it, they stop and discard partial workspace state. If a worker holds external resources or locks, cancellation must also clean them up safely.

An atomic shared cancellation flag coordinates cancel intent, yet does not replace joining and resource cleanup.

### 23.3. Retryability Does Not Imply Idempotency

A pure calculation reading an input snapshot and writing private output is easy to rerun. A worker that already sent emails, updated DB rows, or triggered payments cannot safely "rerun the chunk" without idempotency/transactions.

**Separating pure computation from side effects** makes concurrent systems far easier to test, retry, and recover.

## 24. Publishing a Consistent Snapshot Instead of Exposing In-Progress Buffers

Imagine a dashboard reading simulation positions every frame while workers update `Position` continuously.

**Avoid:** letting the dashboard hold views into the live `next` buffer being written by workers and reading mid-frame as if it were complete.

**Consider double buffering:**

```text
Buffer A = published state (read-only during phase)
Buffer B = workspace for next frame

Workers:
  read Buffer A
  write disjoint ranges of Buffer B

Barrier:
  all workers finish
  validate B
  switch published version to B
  A becomes reusable workspace only once no readers remain
```

### 24.1. Pointer Swaps Also Require a Protocol

If a reader still holds a reference to buffer A when the parent flips "current buffer," the engine must define when A can safely be overwritten. Flipping a pointer alone is unsafe if slow readers remain active.

Reference counting, epochs, reader quiescence, or RCU can handle this in complex systems. RCU carries strict memory-reclamation and progress rules; **do not label every double-buffering scheme "RCU."**

### 24.2. Versions and Snapshot Identity

Include metadata:

```typescript
type SnapshotMeta = Readonly<{
  frame: number;
  inputVersion: number;
  completedPartitions: number;
  partitionCount: number;
}>;
```

Publish only when `completedPartitions===partitionCount` **and proper completion synchronization has occurred**. Counts act as validation metadata; never poll a plain unsynchronized counter to infer data visibility.

## 25. Memory Locality, SoA, and SIMD Across Multiple Workers

Safe partitioning is not automatically fast. **Data-Oriented Programming** examines memory access patterns as well.

### 25.1. SoA and Write Ownership

With SoA:

```text
posX: [x0,x1,x2, ...]
posY: [y0,y1,y2, ...]
velX: [v0,v1,v2, ...]
velY: [w0,w1,w2, ...]
```

One worker owns entity range `[start,end)` and updates `posX[pos]`, `posY[pos]` within that slice; other workers write disjoint slices.

Contiguous layout enables:

- Sequential row/column loops.
- Predictable CPU prefetching with unit stride.
- Compiler auto-vectorization or explicit SIMD where supported.
- Chunk sizing tuned to cache budgets and worker count.

### 25.2. AoS Still Fits Other Workloads

When tasks touch every field of a compact record, AoS also achieves good locality. There is no universal law that "SoA is always faster." Choose layouts from which columns hot kernels actually read and write.

### 25.3. SIMD Does Not Remove Write-Ownership Boundaries

A vector store updating 4 or 8 lanes at once must still stay inside the worker's owned slice. Handle chunk tails properly; never read or write past slice boundaries into another worker's region because of vector width.

If vector stores could touch bytes beyond the logical range, align boundaries and handle tails so no memory conflicts arise. Never rely on "workers handle different indices" while ignoring physical access widths at the native layer.

## 26. Partitioning by Key Instead of Index

Not every workload is independent by array position. Consider an event stream updating accounts, carts, or sessions: one key can appear at many indices.

Splitting indices evenly across workers when **the same account ID appears in two slices** causes two workers to update the same state. Index partitioning alone does not guarantee domain independence.

An alternative is **partition by key**:

```text
accountId → hash(accountId) mod P → worker owning that account
```

Every event for a key goes to one owner, which processes them in **defined order**. Distinct keys can execute concurrently if they share no cross-key invariants.

### 26.1. Clarify Independent Key Scope

For a transfer between accounts A and B, one event touches **two keys**. Giving each account its own owner does not solve a two-account transfer automatically. You need transactions/coordination or explicit handoff protocols preserving invariants.

Similarly, two separate orders can compete for **the same SKU inventory**. Partitioning by order ID does not isolate shared stock.

### 26.2. Skewed Keys and Load Balance

If 90% of events hit one hot key, naive hash partitioning overloads one worker. You can batch per key, split mergeable aggregates, or optimize the serial owner—never **split one invariant across concurrent owners** just to even out CPU graphs.

## 27. Testing Concurrent Correctness

Concurrency bugs vanish when enabling logging, running debug builds, or switching machines. Never rely on "ran it a few times and it looked fine."

### 27.1. Testing Ranges and Identity

For disjoint output algorithms:

- Every output index is written **exactly once**.
- No index is skipped or double-written.
- All ranges lie inside `[0,N)`.
- Input data remains unchanged throughout the phase.
- Results assemble by proper index/ID.
- No consumer observes partial output as complete.

Test helper checking coverage sequentially:

```typescript
function assertExactCoverage(
  length: number,
  ranges: readonly Range[]
): void {
  const visited = new Uint8Array(length);

  for (const { start, end } of ranges) {
    if (
      !Number.isSafeInteger(start) ||
      !Number.isSafeInteger(end) ||
      start < 0 ||
      start > end ||
      end > length
    ) {
      throw new Error("Invalid range");
    }

    for (let i = start; i < end; i++) {
      if (visited[i]) {
        throw new Error("Output index written twice");
      }
      visited[i] = 1;
    }
  }

  for (let i = 0; i < length; i++) {
    if (!visited[i]) {
      throw new Error("Output index missed");
    }
  }
}
```

This is a **test assertion**, not runtime overhead for production requests. It only verifies declared ranges, so integration tests must still verify workers actually **respect those ranges**.

### 27.2. Comparing Against a Sequential Reference

Use identical inputs and a clear sequential reference function. Compare all output elements, not just a single summary checksum. Use contract-defined tolerances for floats; assert exact equality for indices/IDs.

### 27.3. Stress Testing and Schedule Diversity

- Run with 1, 2, 3, 4, and 8 workers where supported.
- Test empty inputs, 1 element, and N not divisible by worker count.
- Repeat across varied task orderings.
- Inject worker failures, timeouts, and cancellations.
- Force workers to complete out of order.
- Test skewed payloads and very small/large chunks.
- Verify ECS structural changes occur strictly at barriers.
- Test stale entity handles and duplicate keys.
- In C++/native code, run ThreadSanitizer or suitable race detectors.

Passing tests **do not prove** data-race freedom across every interleaving, especially for lock-free structures. Combine **invariant proofs, memory-model reasoning, and tooling**.

### 27.4. Testing Linearizability for Shared Concurrent Objects

When a concurrent object exposes `enqueue/dequeue`, `reserve/release`, or `get/set`, you can inspect invocation/response histories to see if operations can be ordered into a valid sequential history respecting real-time ordering—**linearizability**.

Not every system needs linearizability; eventually consistent systems follow different contracts. Yet if an API promises operations appear atomic at a single point in time, linearizability testing catches subtle bugs that final totals miss.

## 28. Lockless Benchmarking: What to Measure to Verify Gains

Eliminating shared writes via partitioning can drive mutex waits to zero, yet the program may still be slow due to memory traffic, startup overhead, or imbalance.

### 28.1. Variants to Compare

1. **Sequential baseline:** single thread over full dataset.
2. **Parallel disjoint:** exclusive ranges, read-only input.
3. **Parallel with shared atomic:** shared counter/histogram where applicable to expose contention.
4. **Per-worker partial + merge:** eliminates hot shared writes.
5. **Static partition vs. dynamic chunk claiming:** compare balance vs. atomic claiming cost.
6. **AoS vs. SoA or chunked layout:** measure locality when worth optimizing.

### 28.2. Suggested Workload Matrix

| Case | N | Work per element | Workers | What to observe |
|---|---:|---|---|---|
| A | 1,000 | Simple multiply-add | 1–8 | Worker startup overhead |
| B | 1,000,000 | Simple multiply-add | 1–8 | Memory bandwidth |
| C | 1,000,000 | CPU-heavy formula | 1–8 | Compute scalability |
| D | 1,000,000 | A few unusually heavy items | 1–8 | Load imbalance |
| E | 1,000,000 | Increment shared counter per item | 1–8 | Atomic contention |
| F | 1,000,000 | Per-worker count + merge | 1–8 | Benefit of local state |
| G | Many ECS chunks | Structural changes between frames | 1–8 | Barriers, migration |
| H | Keyed event stream | 90% skew on one key | 1–8 | Hot-key bottleneck |

### 28.3. Metrics to Collect

| Metric | Meaning | Notes |
|---|---|---|
| Wall-clock latency | How long users wait | Include prepare/join/publish |
| Throughput | Elements or tasks/sec | All variants must do identical work |
| CPU utilization | Are cores doing useful work? | High CPU does not prove efficiency |
| Worker startup | Spawn/wakeup cost | Worker pools help amortize this |
| Barrier waiting | Load skew and wait time | Adding workers may not shrink this |
| Cache/LLC misses | Locality signal | L1 miss differs from DRAM access |
| DRAM bandwidth | Data transfer ceiling | Workers can saturate early |
| Coherence traffic | Suggests true/false sharing | Needs hardware profiler |
| Allocation/GC | Temporary buffers and objects | Crucial in JS/TS |
| Correctness | Complete, accurate, non-partial | Non-negotiable prerequisite |

### 28.4. Reading Hypothetical Numbers

Suppose:

- Sequential: 100 ms.
- Two workers: 60 ms.
- Four workers: 42 ms.
- Eight workers: 40 ms.

Speedups are roughly 1.67x, 2.38x, and 2.5x. The workload may be hitting memory bandwidth, barrier overhead, or sequential portions.

**These are illustrative numbers**, never measured results on your machine. Do not extrapolate universal laws from four made-up figures; profile real components.

## 29. When Should Locks Still Be Used?

A mutex is not a sign of bad design. Consider locks or transactions when:

- Multiple workers must mutate **one shared invariant** that cannot be partitioned.
- A large mutable structure requires multi-field consistency.
- Actual contention is low and critical sections are tiny.
- Auditable simplicity beats hard-to-prove lock-free code.
- External resources or libraries mandate serialized access.
- Transactions span databases, files, or devices.

### 29.1. Rules to Shrink Contention Scope

Before replacing a mutex with a complex CAS loop, try:

1. **Shorten the lock scope:** prepare computations outside the critical section.
2. **Partition by owner:** give workers local state and merge later.
3. **Read snapshots:** avoid holding locks across large reads.
4. **Batch mutations:** reduce critical-section entries.
5. **Single command owner:** replace shared mutable state with messages.
6. **Reduce false sharing:** check layout/counters, not just lock waits.
7. **Measure:** verify time is genuinely spent blocked on contention.

A design that stays lockless inside compute kernels with a clear barrier and single-coordinator commit is usually far easier to maintain than a general-purpose lock-free structure.

## 30. Common Pitfalls and Misconceptions

**"Two workers handling two halves of an array is guaranteed safe."** Not enough. Verify full read/write sets, aliases, halos, auxiliary state, side effects, and publication timing.

**"Shared reads always require locks."** Not necessarily. Many workers can read a stable snapshot concurrently without read-phase mutexes.

**"Writing `counter++` on a SharedArrayBuffer is automatically atomic."** No. Read–modify–write needs `Atomics` or explicit coordination.

**"Using `Atomics` eliminates all race conditions."** No. Single-slot atomics do not protect multi-variable invariants or I/O workflows.

**"Calling `join` at the end fixes data races that happened earlier."** No. It only waits for completion; earlier unsynchronized conflicting accesses remain bugs.

**"No mutex in code means the algorithm is lock-free."** No. Lock-free is a formal progress guarantee; runtimes and other calls may still block.

**"CAS always beats mutexes."** No. CAS brings retries, contention, ABA, and reclamation complexity; mutexes can be simpler, safer, and faster under low contention.

**"If two workers write different variables, they cannot slow each other down."** False. False sharing and shared memory bandwidth still contend.

**"More workers always means faster."** No. Startup, bandwidth, scheduling, and barriers can dominate.

**"SharedArrayBuffer lets you share data without defining ownership."** No. Shared memory makes explicit ownership even more critical.

**"TypeScript `Readonly` makes typed arrays immutable across workers."** No. It does not block writes via other views at runtime.

**"One atomic ready flag gives you multi-round double buffering."** No. Buffer reuse requires knowing readers finished and preventing writes mid-read.

**"Single-threaded Node.js event loop requests cannot race."** No. `await` creates interleaving and logical races on DBs or state.

**"No shared memory means no business races."** No. Two workers can still race on the same DB row, inventory, or external resource.

**"Parallel reductions always produce bit-identical results to sequential execution."** Not for floats, where summation order alters rounding.

**"One passing test proves there are no races."** No. Races depend on scheduling; prove invariants and use stress tests and sanitizers.

## 31. Checklist for Designing a Parallel Processing Phase

| Area | Questions before running multiple workers |
|---|---|
| **Inputs** | Is the snapshot validated? Can any writer mutate it mid-phase? |
| **Read/write sets** | What memory do workers actually read/write, including metadata and external resources? |
| **Partitions** | Do ranges cover all items without overlaps or out-of-bounds access? |
| **Aliases** | Can two views overlap the same buffer and byte range? |
| **Ownership** | Who writes each chunk? Who owns freeing/transferring buffers? |
| **Lifetimes** | Do inputs/outputs outlive all workers? |
| **Publication** | Is there a join/barrier or message/atomic protocol matching the memory model? |
| **Business order** | Are tasks truly independent, or must they run per key/sequence? |
| **Reductions** | Are partial states private, with merge order and tolerances defined? |
| **Atomics** | If used, are types, ordering, value bounds, and invariants sound? |
| **Failure/cancel** | If one worker fails, are partial publications blocked and other workers drained? |
| **ECS** | Are structural changes deferred to barriers, keeping ID/chunk mappings intact? |
| **Performance** | Measured on large enough workloads, checking bandwidth, false sharing, and barriers? |
| **Testing** | Sequential reference, coverage checks, stress runs, and failure tests? |
| **Operations** | Metrics, timeouts, backpressure, and resource caps in place? |

## 32. Practice Exercises

### Exercise 1: Distinguish Three Types of Contention

One worker increments a non-atomic `counter`, two others update adjacent slots on the same cache line, and two banking requests both read a balance and write a new balance.

**Task:** Classify data race, false sharing, and logical race. Point out cases belonging to multiple categories and why.

**Hint:** Shared non-atomic `counter` in C++ is a data race. Two independent slots on one cache line can false share. Two banking requests have a logical race even across separate threads/memories.

### Exercise 2: Prove Partition Coverage

Given \(N=23\), \(P=4\), use the quotient–remainder split of `partitionExactly`.

**Task:** Write the four half-open intervals, prove lengths sum to 23, and verify zero overlap.

**Hint:** \(23=4\times5+3\), so lengths are 6, 6, 6, 5.

### Exercise 3: Read/Write Set Analysis

Worker A reads `input[0..100]` and writes `output[0..99]`; worker B reads `input[99..200]` and writes `output[100..199]`.

**Task:** Can both run concurrently if `input` is an immutable snapshot? What changes if `output` is `input`?

**Hint:** Overlapping halo reads are safe on stable input. In-place writes can make one worker read data just modified by the other.

### Exercise 4: Atomic Balance/Ticket Update

Two threads both execute:

```text
if (tickets > 0) {
  tickets = tickets - 1
  confirmBooking()
}
```

**Task:** Explain why separate atomic reads/writes are insufficient, and state how to prevent overselling.

**Hint:** Use a CAS loop/atomic reservation with proper protocol, or a conditional UPDATE inside a transaction at the source of truth.

### Exercise 5: Synchronized Publication

Producer writes payload then sets `ready=true`. Consumer waits for ready then reads payload.

**Task:** Write the C++ release/acquire pattern; identify why a single ready flag fails when reusing the buffer.

**Hint:** Producer must not overwrite payload while consumer reads; you need a consumption acknowledgment protocol before reusing the slot.

### Exercise 6: Atomic Counter Contention

Each worker processes one million elements and calls `Atomics.add(globalCount,0,1)` per element.

**Task:** Propose partial counters and explain how they cut coherence traffic and merge cost.

**Hint:** Keep one local counter per worker; emit one partial at phase end. Parent sums partials after join.

### Exercise 7: Floating-Point Sum Determinism

Given `[1e16, 1, -1e16]`.

**Task:** Evaluate two summation orders in JavaScript `Number` and explain why parallel reductions need error contracts.

**Hint:** Evaluate \((1e16+1)-1e16\) and \((1e16-1e16)+1\).

### Exercise 8: Testing Worker Failure

One of four workers fails at 50% progress while others keep running.

**Task:** Design a workflow that avoids publishing partial output, drains resources, and handles retries. Why does `Promise.all` rejecting not cancel remaining workers?

**Hint:** Join/cancel running workers before cleanup; pure compute retries far more cleanly than tasks that sent emails or wrote DB records.

### Exercise 9: ECS Structural Barrier

`MovementSystem` scans `Position + Velocity`. One entity needs `Velocity` removed during this phase.

**Task:** Why should you avoid removing directly if iterators are not safe? List command buffer + barrier steps and which mappings update.

**Hint:** Entity may change archetype and swap another row. Enqueue commands and commit after iterators/workers complete.

### Exercise 10: Dynamic Work Claiming

You have \(N=100000\) items; workers claim ranges of 256 via `Atomics.add`.

**Task:** Compute the number of non-empty claims, describe the final range, and explain handling a worker dying mid-range.

**Hint:** \(\lceil100000/256\rceil=391\) non-empty ranges; the last has 160 items. Claiming does not prove commit success.

### Exercise 11: Mitigating False Sharing

Two workers update two different `int64` counters millions of times; both counters sit in the same cache line.

**Task:** Propose two ways to cut false sharing without changing counter semantics, and distinguish them from fixing a data race.

**Hint:** Local counters + merge, or separate counters onto distinct cache lines if measurements justify it. Sharing a cache line alone is not a data race.

### Exercise 12: Key-Based Partitioning

A stream carries events for accounts A, B, and C. Each account must preserve its own event order.

**Task:** Propose partitioning by account ID, and explain what an A→B transfer additionally needs.

**Hint:** Hash by account ID for stable ownership; multi-key transfers require coordination/transactions.

### Exercise 13: Exclusive Output with Shared Auxiliary Data

Two workers write disjoint output slices, yet both run `sharedErrors.push(error)` and `globalTotal += value`.

**Task:** Identify remaining conflicts and replace them with local scratch/partial results.

**Hint:** Errors and total sit in shared state. Give each worker a local error array and local sum, merging at the barrier.

### Exercise 14: Worker Pool Architecture

An app runs at 60 frames/sec, processing hundreds of thousands of entities per frame.

**Task:** Compare spawning workers each frame vs. a long-lived worker pool; state constraints for reusing shared buffers and publishing snapshots.

**Hint:** Pools cut startup overhead, yet require lifecycle, queues, barriers, ownership, and preventing consumers from reading live write buffers.

### Exercise 15: When Avoiding Locks Is the Wrong Goal

A critical cache holds multiple linked fields with low write rate and tiny lock hold times. The team wants to swap the mutex for a complex CAS loop.

**Task:** List the added risks and criteria favoring keeping the mutex.

**Hint:** Correctness proof burden, ABA/memory reclamation, retries, maintainability, and actual contention metrics.

## 33. Key Takeaways

**Multiple tasks can process shared data without mutexes inside hot loops** when phases are designed with **stable inputs, exclusive write regions, zero conflicting side effects, and a synchronized publication point**. This is data organization and ownership discipline—not a trick for deleting the word `lock`.

Core principles:

- **Separate concepts properly:** data races violate language memory models; logical races break order invariants; false sharing is performance contention.
- **Partition by real read/write sets:** multiple workers may share reads, never overlapping writes or mutating reads without a protocol.
- **Local state before shared state:** partial counters, scratch buffers, and private output slices are easier to prove and contend less than hot shared atomics.
- **Atomics have scope:** one atomic operation does not become a multi-step transaction; memory ordering and publication must still be right.
- **Barriers serve a purpose:** joins, command buffers, structural barriers, and snapshot versions define when outputs are safe to read.
- **Lock-free is a formal progress guarantee:** avoiding mutexes via ownership is not algorithmic lock-freedom; for complex shared invariants, mutexes or transactions may be best.
- **Connect to DOP:** SoA, ECS chunks, batching, and SIMD boost locality and clarity only when IDs, write permissions, and neighbor reads remain intact.
- **Measure both correctness and speed:** verify ranges, read/write sets, bandwidth, false sharing, error recovery, and reduction determinism.

In **DATA_ORIENTED_PROGRAMMING**, the real question is not "how do we make everything lock-free?", but **"how do we structure data and assign ownership so most work never contends, while mandatory coordination sits at explicit, verifiable boundaries?"** Answer that, and systems can scale across cores, preserve locality, and trim synchronization cost without sacrificing data correctness.
