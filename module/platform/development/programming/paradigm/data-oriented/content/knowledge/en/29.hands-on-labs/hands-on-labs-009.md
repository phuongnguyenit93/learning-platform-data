# Chunked Processing of Large Datasets and Parallel Aggregation

One million learning-progress records are not necessarily hard to process if you only need to sum one numeric column. However, as scale rises to tens of millions of records, a single aggregation pass can consume considerable CPU time and memory bandwidth, or slow down other requests. "Spinning up many threads" does not automatically deliver high speed either: if every worker writes to one shared accumulator variable, locking and contention can erase the gains; if chunks are split improperly, records can be **skipped or double-counted**.

The hands-on lab **"Chunked Processing of Large Datasets and Parallel Aggregation"** guides you in building a pipeline using **Data Oriented Programming (DOP)**: describe inputs using data columns with explicit contracts, separate **processing a range of records** from storage layout, partition work into *chunks*, compute independent **partial aggregates**, and merge results under deterministic rules. The core implementation uses **Node.js 20+** and `worker_threads`, with no external dependencies required.

We will also analyze **batch size**, memory ownership, locality, inter-thread communication, floating-point summation order, CPU oversubscription, fair benchmarking, and extensions to **AoS, SoA, AoSoA, ECS, and SIMD**. The goal is to build a runnable program yourself, understand **why it is correct**, measure **when parallelism helps**, and recognize limitations that must be handled before production deployment.

> **Expected Outcome:** After completing this lab, learners will be able to cleanly partition `[0,n)` into disjoint chunks, compute per-chunk local aggregates, prove merge correctness, verify parallel results against a serial oracle, and explain why more workers are not always faster.

## 1. Lab Problem and Completion Criteria

Suppose a system stores learning-progress records, each containing:

- `courseCode`: small integer course code.
- `secondsSpent`: study duration in seconds, non-negative integer.
- `completed`: 0 or 1 flag indicating completion status.

Given a `targetCourse`, compute four statistics:

| Name | Meaning | Value when no matching records exist |
|---|---|---:|
| `matched` | Count of records belonging to the target course. | 0 |
| `completedCount` | Count of matching records with completed flag set. | 0 |
| `totalSeconds` | Total study seconds across matching records. | 0 |
| `maxSeconds` | Maximum study seconds among matching records. | 0 under **lab contract** |

The convention `maxSeconds=0` for an empty set is **valid only because** all `secondsSpent` values are non-negative. With negative data or domain requirements needing to distinguish "no value", use `null` or a dedicated result type rather than arbitrarily treating 0 as the maximum.

**Lab Acceptance Criteria**:

1. Identical inputs produce **strictly equal** serial and parallel results within the declared numeric domain.
2. Every index `i` in `[0,n)` is **visited exactly once**, even when `n` is not divisible by `chunkSize`.
3. Workers **never write to source data** and never contend on a shared total variable.
4. Works cleanly for `n=0`, a single record, one chunk, multiple chunks, and multiple workers.
5. Timings are reported alongside their **measurement scope**; do not extrapolate speedup from a single run.
6. Learners can explain tradeoffs between overly small chunks, overly large chunks, and worker counts exceeding CPU capacity.

## 2. Environment, File Layout, and Run Commands

Requires **Node.js 20+** and an environment permitting `Worker` in `node:worker_threads`. The lab uses two files created by the learner in a separate directory:

```text
parallel-aggregation-lab/
  aggregate.mjs         # Generate data, compute serial oracle, spawn workers, verify
  aggregate-worker.mjs  # Receive chunk assignment and compute partial aggregate
```

After copying the two program listings in sections 9–10, run:

```text
node --version
node aggregate.mjs
node aggregate.mjs 32 6 2
node aggregate.mjs 1000000 65536 4
node aggregate.mjs 3000000 131072 4
```

CLI arguments in order: `n` = record count, `chunkSize` = maximum records per chunk, `requestedWorkers` = desired worker count. The default is **3,000,000 records**, chunk size **65,536 records**, and up to **4 workers** if the machine supports sufficient parallelism; the program caps actual workers when there are fewer chunks.

**A multi-core machine is not required to test correctness.** On low-CPU machines, parallel execution may run slower; that is a valid observation. Concluding anything about performance requires controlled environments and multiple independent runs.

## 3. From AoS Records to Columns for Scanning

An easy-to-read logical representation:

```ts
type ProgressRow = Readonly<{
  courseCode: number;
  secondsSpent: number;
  completed: boolean;
}>;

type Aggregate = Readonly<{
  matched: number;
  completedCount: number;
  totalSeconds: number;
  maxSeconds: number;
}>;
```

Storing millions of objects as **AoS** means each scan may need to dereference each object and its fields. In this lab, we choose **SoA**:

```text
slot i:       0    1    2    3    4    ...    n-1
courseCode:   0    1    2    3    4    ...    ...
secondsSpent: 0   13   26   39   52    ...    ...
completed:    1    0    0    0    0    ...    ...

All three columns have length n.
courseCode[i], secondsSpent[i], completed[i] must belong to the same logical row.
```

Columns used:

| Column | Type | Bytes/element | Lab Contract Domain |
|---|---|---:|---|
| `courseCode` | `Uint8Array` | 1 | 0–15, via `i % 16` |
| `secondsSpent` | `Uint32Array` | 4 | 0–899, via `(i*13) % 900` |
| `completed` | `Uint8Array` | 1 | 0 or 1, via `i % 7 === 0` |
| **Total payload** | | **6 bytes/row** | Excludes wrappers/buffer metadata and runtime |

With `n=3,000,000`, the logical payload of the three columns is **18,000,000 bytes**, roughly **17.17 MiB**. That is not process `RSS` or total heap: there are also runtime structures, worker stacks, metadata, and auxiliary allocations.

**Note:** SoA is chosen to practice columnar access and avoid serializing individual objects to workers. It **does not automatically prove faster than AoS** on all workloads. If business logic reads all fields of every record and returns full objects, AoS or AoSoA can be a better fit.

## 4. Two Core Steps: Map Per Chunk and Reduce Results

We partition a dataset into non-overlapping chunks. Each chunk yields a local aggregate:

```text
Input columns of length n
       |
       v
 +-----------+-----------+-----------+-------+
 | Chunk 0   | Chunk 1   | Chunk 2   | ...   |
 +-----------+-----------+-----------+-------+
       |           |           |
       v           v           v
   partial 0   partial 1   partial 2
       \           |           /
        \          |          /
         +---------+---------+
                   |
                   v
            merge partials
                   |
                   v
            Final Aggregate
```

This is a **chunked map/reduce** pattern:

- **Map:** scan an index range and return `{matched, completedCount, totalSeconds, maxSeconds}`.
- **Reduce:** merge partials by summing the three counters/totals and taking `max`.

There is no need to send filtered records back to the main thread. Each worker scans hundreds of thousands of elements and posts back **one small statistics object**. This cuts communication overhead and decouples the kernel from final aggregation.

## 5. Proving Chunk Partitioning Has No Overlap and No Gaps

Index rows from `0` to `n-1`. Each chunk has maximum size `C = chunkSize > 0`. Chunk `j` covers a **half-open** interval:

```text
start(j) = j × C
end(j)   = min(n, (j+1) × C)

Chunk j processes all i such that:
    start(j) <= i < end(j)

Total chunks:
    ceil(n / C) when n > 0
    0 when n = 0
```

Example with `n=17`, `C=6`:

| Chunk | Inclusive start | Exclusive end | Row count |
|---:|---:|---:|---:|
| 0 | 0 | 6 | 6 |
| 1 | 6 | 12 | 6 |
| 2 | 12 | 17 | 5 |
| **Total** | | | **17** |

**Why use `i < end` instead of `i <= end`?** Adjacent chunks share a **boundary index** without sharing any element: the preceding chunk stops before `end`, and the next chunk begins at `end` itself. Using `<=` double-counts boundary elements; forgetting the trailing partial chunk drops 5 records in this example.

With `W` workers, we distribute **chunks** by modulo arithmetic:

```text
worker 0 gets chunks: 0, W, 2W, ...
worker 1 gets chunks: 1, W+1, 2W+1, ...
...
worker r gets chunks: r, r+W, r+2W, ...
```

Every non-negative chunk index `j` has a unique remainder `r = j mod W`, so it belongs to exactly one worker. This assignment balances **chunk counts** when per-row work is fairly uniform; if chunk costs vary sharply, a **dynamic work queue** can balance load better.

## 6. Why Can Partial Aggregates Be Merged?

A partial aggregate has the form:

```ts
type Partial = Readonly<{
  matched: number;
  completedCount: number;
  totalSeconds: number;
  maxSeconds: number;
}>;
```

Given two results `A` and `B`, define:

```text
merge(A, B) = {
  matched:        A.matched + B.matched,
  completedCount: A.completedCount + B.completedCount,
  totalSeconds:   A.totalSeconds + B.totalSeconds,
  maxSeconds:     max(A.maxSeconds, B.maxSeconds)
}

identity = {
  matched: 0, completedCount: 0,
  totalSeconds: 0, maxSeconds: 0
}
```

With **non-negative inputs** and totals staying within the exact integer range, `merge` satisfies:

- **Identity element:** merging `identity` leaves the result unchanged.
- **Associativity:** `merge(merge(A,B),C)` yields the same value as `merge(A,merge(B,C))`.
- **Commutativity** under this integer contract: partial merge order does not alter the value.

Hence workers can run independently, and main can merge partials in arbitrary completion order. **Not every aggregation has these properties**:

| Operation | Directly mergeable from partials? | Correct approach |
|---|---|---|
| `COUNT` | Yes | Sum counts. |
| Non-overflowing integer `SUM` | Yes | Sum subtotals. |
| Non-negative `MAX` | Yes | Take max with identity 0. |
| `AVG` | Yes via intermediate state | Keep **sum and count**, divide once after merging. |
| `COUNT DISTINCT` | **No** by summing per-chunk distinct counts | Merge ID sets or use a suitable distinct sketch. |
| Exact median | Not from local medians alone | Retain data or use a proper quantile algorithm. |
| Floating-point `SUM` in arbitrary order | May differ at bit level | Define numeric policy, merge order, or tolerance clearly. |

`AVG` must never average per-chunk averages when chunk sizes differ. The final chunk may be far smaller; an unweighted average of local averages is **wrong**.

## 7. SharedArrayBuffer: Sharing Payload Without Sharing Totals

In Node.js, `worker_threads` lets multiple workers execute JavaScript on separate threads. Sending a large `Array` object in messages incurs non-trivial structured-clone copying overhead. For numeric columns, `SharedArrayBuffer` lets main and workers create views over **one shared byte region**.

```mermaid
flowchart TD
    A[Main: create three SharedArrayBuffers] --> B[Populate columns, data immutable during processing]
    B --> C[Spawn W workers]
    C --> D[Worker 0: chunks 0, W, 2W]
    C --> E[Worker 1: chunks 1, W+1]
    C --> F[Worker W-1: corresponding chunks]
    D --> G[Partial aggregate 0]
    E --> H[Partial aggregate 1]
    F --> I[Partial aggregate W-1]
    G --> J[Main: merge]
    H --> J
    I --> J
    J --> K[Compare against serial oracle]
```

**Lab Safety Contract**:

1. Main **finishes filling all columns** before spawning workers.
2. While workers read, **nobody mutates** the three source buffers.
3. Each worker writes only to its **local variables**.
4. Partials are sent back to main via `postMessage`; main merges **after** workers finish computing.

Because there is no shared mutation during computation, this lab **does not need `Atomics.add` on totals**. If source data were updated concurrently, a true snapshot/double-buffer/version protocol or synchronization mechanism would be required; `SharedArrayBuffer` by itself **never guarantees** that a reader observes a consistent snapshot across multiple columns.

## 8. Designing a Deterministic Generator and Serial Oracle

For reproducibility, we synthesize data deterministically via formulas rather than `Math.random()`:

```text
For each i in [0, n):
  courseCode[i]   = i % 16
  secondsSpent[i] = (i * 13) % 900
  completed[i]    = (i % 7 === 0) ? 1 : 0

targetCourse = 3
```

Values are small enough that integer overflow cannot happen within the lab's **n ≤ 8,000,000** bound. Maximum total seconds is below `8,000,000 × 899 = 7,192,000,000`, far below `Number.MAX_SAFE_INTEGER`. Therefore JavaScript integer addition is exact and `assert.deepStrictEqual` applies cleanly.

With `n=32`, the only rows matching `courseCode === 3` are **i=3** and **i=19**:

```text
i=3:   secondsSpent = 39,  completed = 0
i=19:  secondsSpent = 247, completed = 0

Expected result:
  matched        = 2
  completedCount = 0
  totalSeconds   = 286
  maxSeconds     = 247
```

This is a **small golden fixture** independent of the implementation to catch basic logic bugs. At larger sizes, an easy-to-read sequential loop acts as a **reference oracle**. The two checks complement each other: if both serial and parallel code share a bug, the independent fixture can still catch it.

## 9. Main Program: `aggregate.mjs`

Copy **all** of the code below into `aggregate.mjs`. It constructs SoA columns backed by three `SharedArrayBuffer`s, computes the serial oracle, spawns workers according to chunk count, merges partials, and verifies the result.

```js
// aggregate.mjs — Node.js 20+, standard library only.
import assert from "node:assert/strict";
import { availableParallelism } from "node:os";
import { performance } from "node:perf_hooks";
import { Worker } from "node:worker_threads";

const MAX_ROWS = 8_000_000;
const COURSE_COUNT = 16;
const TARGET = 3;

const n = Number(process.argv[2] ?? 3_000_000);
const chunkSize = Number(process.argv[3] ?? 65_536);
const requestedWorkers = Number(
  process.argv[4] ?? Math.min(4, availableParallelism())
);

function checkNonnegativeInteger(value, label, max) {
  if (!Number.isSafeInteger(value) || value < 0 || value > max) {
    throw new Error(label + " must be an integer in [0, " + max + "]");
  }
}

checkNonnegativeInteger(n, "n", MAX_ROWS);
checkNonnegativeInteger(chunkSize, "chunkSize", MAX_ROWS);
checkNonnegativeInteger(requestedWorkers, "requestedWorkers", 32);
if (chunkSize === 0 || requestedWorkers === 0) {
  throw new Error("chunkSize and requestedWorkers must be > 0");
}

function makeColumns(rowCount) {
  // SharedArrayBuffer is shared payload, not copied per message.
  const courseBuffer = new SharedArrayBuffer(
    rowCount * Uint8Array.BYTES_PER_ELEMENT
  );
  const secondsBuffer = new SharedArrayBuffer(
    rowCount * Uint32Array.BYTES_PER_ELEMENT
  );
  const completedBuffer = new SharedArrayBuffer(
    rowCount * Uint8Array.BYTES_PER_ELEMENT
  );

  const course = new Uint8Array(courseBuffer);
  const seconds = new Uint32Array(secondsBuffer);
  const completed = new Uint8Array(completedBuffer);

  for (let i = 0; i < rowCount; i++) {
    course[i] = i % COURSE_COUNT;
    seconds[i] = (i * 13) % 900;
    completed[i] = i % 7 === 0 ? 1 : 0;
  }
  return {
    course, seconds, completed,
    courseBuffer, secondsBuffer, completedBuffer
  };
}

function serialReference(data, target) {
  let matched = 0;
  let completedCount = 0;
  let totalSeconds = 0;
  let maxSeconds = 0;

  for (let i = 0; i < data.course.length; i++) {
    if (data.course[i] !== target) continue;
    matched++;
    if (data.completed[i] === 1) completedCount++;
    const value = data.seconds[i];
    totalSeconds += value;
    if (value > maxSeconds) maxSeconds = value;
  }
  return { matched, completedCount, totalSeconds, maxSeconds };
}

function identity() {
  return {
    matched: 0, completedCount: 0, totalSeconds: 0,
    maxSeconds: 0, visitedRows: 0, chunks: 0
  };
}

function merge(a, b) {
  return {
    matched: a.matched + b.matched,
    completedCount: a.completedCount + b.completedCount,
    totalSeconds: a.totalSeconds + b.totalSeconds,
    maxSeconds: Math.max(a.maxSeconds, b.maxSeconds),
    visitedRows: a.visitedRows + b.visitedRows,
    chunks: a.chunks + b.chunks
  };
}

function launchWorker(data, workerIndex, workerCount, totalRows, size) {
  return new Promise((resolve, reject) => {
    const worker = new Worker(
      new URL("./aggregate-worker.mjs", import.meta.url),
      {
        workerData: {
          courseBuffer: data.courseBuffer,
          secondsBuffer: data.secondsBuffer,
          completedBuffer: data.completedBuffer,
          n: totalRows,
          chunkSize: size,
          targetCourse: TARGET,
          workerIndex,
          workerCount
        }
      }
    );

    let received = false;
    let partial;
    let settled = false;

    worker.once("message", message => {
      partial = message;
      received = true;
    });
    worker.once("error", error => {
      if (settled) return;
      settled = true;
      reject(error);
    });
    worker.once("exit", code => {
      if (settled) return;
      settled = true;
      if (code !== 0 || !received) {
        reject(new Error(
          "Worker " + workerIndex + " exited: code=" + code +
          ", received=" + received
        ));
      } else {
        resolve(partial);
      }
    });
  });
}

async function parallelAggregate(data, totalRows, size, count) {
  if (count === 0) return identity(); // n=0: spawn no workers.
  const jobs = Array.from(
    { length: count },
    (_, workerIndex) =>
      launchWorker(data, workerIndex, count, totalRows, size)
  );
  const partials = await Promise.all(jobs);
  return partials.reduce(merge, identity());
}

const totalChunks = Math.ceil(n / chunkSize);
const workerCount = Math.min(requestedWorkers, totalChunks);

const buildStarted = performance.now();
const data = makeColumns(n);
const buildMs = performance.now() - buildStarted;

const serialStarted = performance.now();
const expected = serialReference(data, TARGET);
const serialMs = performance.now() - serialStarted;

// Golden fixture independent of the oracle for tiny input.
if (n === 32) {
  assert.deepStrictEqual(expected, {
    matched: 2, completedCount: 0,
    totalSeconds: 286, maxSeconds: 247
  });
}
// Independently verify matching row count via closed-form formula.
const expectedMatched = n <= TARGET
  ? 0 : Math.floor((n - 1 - TARGET) / COURSE_COUNT) + 1;
assert.equal(expected.matched, expectedMatched);

const parallelStarted = performance.now();
const partial = await parallelAggregate(data, n, chunkSize, workerCount);
const parallelMs = performance.now() - parallelStarted;

// Must neither skip nor double-scan any index.
assert.equal(partial.visitedRows, n);
assert.equal(partial.chunks, totalChunks);
const actual = {
  matched: partial.matched,
  completedCount: partial.completedCount,
  totalSeconds: partial.totalSeconds,
  maxSeconds: partial.maxSeconds
};
assert.deepStrictEqual(actual, expected);
assert.ok(Number.isSafeInteger(actual.totalSeconds));

console.log(JSON.stringify({
  input: { n, targetCourse: TARGET, chunkSize,
           totalChunks, workerCount },
  aggregate: actual,
  verification: "PASS",
  payloadBytes: n * 6,
  timingsMs: {
    build: Number(buildMs.toFixed(3)),
    serialKernel: Number(serialMs.toFixed(3)),
    parallelWithWorkerStartup: Number(parallelMs.toFixed(3))
  },
  observedSpeedup: parallelMs > 0
    ? Number((serialMs / parallelMs).toFixed(3))
    : null
}, null, 2));
```

**Important Clarification:** `parallelWithWorkerStartup` measures **worker creation, module startup, execution, and result collection combined**. `serialKernel` times only the sequential loop once data is prepared. Therefore, the printed `observedSpeedup` is a **single-run observation**, **not** a proper benchmark comparing pure kernels under equal conditions. We still print it to discuss one-shot execution overhead, not to claim "parallel is X times faster".

In a long-running service, you can keep a **warmed fixed worker pool**; then you should benchmark throughput across many jobs rather than spawning new workers per call. Conversely, if the requirement is a one-shot CLI that runs once and exits, worker startup overhead **is a real cost** that must be counted.

## 10. Worker Code: `aggregate-worker.mjs`

Copy **all** of the code below into the second file in the same directory as `aggregate.mjs`. Workers receive only assignment metadata, **not per-row copies**. The three `SharedArrayBuffer`s passed via `workerData` reference the shared payload.

```js
// aggregate-worker.mjs — Node.js 20+
import { parentPort, workerData } from "node:worker_threads";

if (parentPort === null) {
  throw new Error("This file must run inside worker_threads");
}

const {
  courseBuffer, secondsBuffer, completedBuffer,
  n, chunkSize, targetCourse, workerIndex, workerCount
} = workerData;

const course = new Uint8Array(courseBuffer);
const seconds = new Uint32Array(secondsBuffer);
const completed = new Uint8Array(completedBuffer);

if (course.length !== n || seconds.length !== n ||
    completed.length !== n ||
    !Number.isSafeInteger(chunkSize) || chunkSize <= 0 ||
    !Number.isSafeInteger(workerCount) || workerCount <= 0 ||
    workerIndex < 0 || workerIndex >= workerCount) {
  throw new Error("Invalid worker parameters or column lengths");
}

const partial = {
  matched: 0,
  completedCount: 0,
  totalSeconds: 0,
  maxSeconds: 0,
  visitedRows: 0, // Used to verify partitioning.
  chunks: 0
};

const totalChunks = Math.ceil(n / chunkSize);

// Each worker handles chunks r, r+W, r+2W, ...
for (let chunkId = workerIndex;
     chunkId < totalChunks;
     chunkId += workerCount) {

  const start = chunkId * chunkSize;
  const end = Math.min(n, start + chunkSize);
  partial.chunks++;
  partial.visitedRows += end - start;

  for (let i = start; i < end; i++) {
    if (course[i] !== targetCourse) continue;
    partial.matched++;
    if (completed[i] === 1) partial.completedCount++;

    const value = seconds[i];
    partial.totalSeconds += value;
    if (value > partial.maxSeconds) partial.maxSeconds = value;
  }
}

// Send only one small summary. Never send full arrays back to main.
parentPort.postMessage(partial);
```

**No worker writes to the shared buffers**; `partial` is a thread-local object owned by each worker. Thus local updates create no races. `worker_threads` helps only when the CPU can execute multiple threads or offload heavy computation from the main event loop; it does not automatically speed up asynchronous I/O tasks.

If a worker errors or exits without delivering a result, main throws rather than returning a corrupt total from an **incomplete partial**. In real systems serving thousands of jobs, you also need timeouts, idempotent retries, queue bounds, worker caps, and shutdown/cleanup policies.

## 11. Running the Lab Milestone by Milestone

Once both files are created, run them sequentially:

### Milestone A — Verify Correct Logic on Small Inputs

```text
node aggregate.mjs 0 6 2
node aggregate.mjs 1 6 2
node aggregate.mjs 17 6 3
node aggregate.mjs 32 6 2
```

Expectations:

- `n=0`: zero workers, all stats 0, `visitedRows=0`, `chunks=0`.
- `n=1`: one chunk and one worker; since `course[0]=0`, course 3 has no records.
- `n=17`, `chunkSize=6`: **3 chunks**, with 5 rows in the tail; visited rows must equal 17.
- `n=32`: matches fixture `{matched:2, completedCount:0, totalSeconds:286, maxSeconds:247}`.

If assertions pass, the program prints `verification: "PASS"`. If an assertion fails, **do not treat timing outputs as valid**; fix partitioning, data types, or merge logic before discussing speed.

### Milestone B — Vary Chunk Size and Worker Count

```text
node aggregate.mjs 100003 1 1
node aggregate.mjs 100003 1024 2
node aggregate.mjs 100003 8192 4
node aggregate.mjs 100003 65536 8
node aggregate.mjs 100003 200000 8
```

Every run must yield the **exact same aggregate** despite differing `totalChunks` and `workerCount`. When `chunkSize > n`, only **1 chunk and 1 worker** are created, avoiding idle threads.

The `chunkSize=1` case creates 100,003 chunks, though each worker executes many tiny loop iterations; in this implementation, chunks are not sent via individual messages, so overhead **differs** from a one-message-per-chunk queue. Still, chunk-loop control overhead increases and locality drops, providing a useful comparison point.

### Milestone C — Scale Up Data Volume

```text
node aggregate.mjs 1000000 16384 2
node aggregate.mjs 3000000 65536 4
node aggregate.mjs 8000000 131072 4
```

Record `buildMs`, `serialKernel`, and `parallelWithWorkerStartup`. **Do not directly compare numbers from Machine A against Machine B**: CPU, core count, RAM, JIT, OS, GC, and background load vary widely. Always verify **correctness** across every configuration first.

## 12. Verification Table to Fill After Execution

| `n` | `chunkSize` | Actual `workerCount` | `totalChunks` | `visitedRows` | vs. Serial | Serial time | Parallel time |
|---:|---:|---:|---:|---:|---|---|---|
| 0 | 6 | 0 | 0 | 0 | Expected PASS | Fill after run | Fill after run |
| 17 | 6 | 3 | 3 | 17 | Expected PASS | Fill after run | Fill after run |
| 32 | 6 | 2 | 6 | 32 | Expected PASS | Fill after run | Fill after run |
| 1,000,000 | 65,536 | Per requested workers | 16 | 1,000,000 | Check on run | Fill after run | Fill after run |
| 3,000,000 | 65,536 | Per requested workers | 46 | 3,000,000 | Check on run | Fill after run | Fill after run |

**Timing cells are intentionally left blank**: they are empirical values to be observed on your real machine. The table deliberately distinguishes **mathematically derived configuration counts** from **empirical measurements**.

If two runs with identical `n` disagree, check in order:

1. Is `totalChunks = Math.ceil(n/chunkSize)` correct?
2. Does every chunk use `start <= i < end` and `end = min(n,start+C)`?
3. Does each worker scan chunks `workerIndex + k*workerCount`?
4. Did any worker error or fail to send a partial?
5. Did `merge` forget `maxSeconds` or `completedCount`?
6. Did main or another worker mutate source data mid-aggregation?

## 13. Why Not Have Every Worker Update One Shared Total Variable?

An error-prone approach:

```js
// ILLUSTRATIVE BUG ONLY — do not use in production.
// shared[0] resides in SharedArrayBuffer:
const oldValue = shared[0];
shared[0] = oldValue + localSum;
```

Two workers can read the same `oldValue` and write conflicting results, losing an addition (*lost update*). Using `Atomics.add` on certain typed arrays avoids races for simple sums, yet **does not solve the full design problem**:

- All workers contend on **one memory location**, causing contention and cache-line bouncing.
- A multi-field aggregate must publish **one consistent version**; four separate `Atomics.add` calls are not an atomic transaction.
- Operations like `max` or compound structs need custom atomic protocols rather than swapping operators.
- Integer overflow or `BigInt` ranges must be managed carefully.

In this lab, each worker keeps partials in local variables and posts once to main. This is far **easier to prove correct** and avoids synchronization inside hot loops. If partials must reside in shared memory, allocate a **dedicated slot per worker** plus a completion signal, while still ensuring proper memory ordering/lifetime and mitigating **false sharing** across cache lines.

## 14. When Is Round-Robin Chunking Unbalanced?

The lab assigns chunk `j` to worker `j mod W`. That works well when **per-row processing cost is roughly uniform**. In a real pipeline, however:

- Some chunks have only 1% matching records while others have 99%.
- Records contain JSON payloads or variable-length strings.
- Certain transforms trigger index lookups or I/O.
- A worker hits GC, OS preemption, or resource contention.

Then **equal chunk counts do not mean equal execution times**. A **task queue** can help:

```text
Main:
  pendingChunks = [chunk0, chunk1, chunk2, ...]
  When worker is idle: dispatch next chunk
  Receive partial -> merge or store by chunkId

Worker:
  receive [start,end) -> compute partial -> reply partial + chunkId
  then receive next chunk
```

The benefit is flexible load balancing; the cost is **message scheduling, queue contention, and task count**. With tiny chunks, scheduling overhead can outweigh computation. With huge chunks, a worker stuck on a heavy chunk becomes a *straggler* holding up the whole job.

In practice, you can benchmark **static partitioning**, **round-robin**, **work stealing**, or **dynamic queues**, always measuring on real data distributions and preserving the property "each chunk commits its result once".

## 15. Choosing Chunk Size for Overhead vs. Locality

There is no single universal optimal `chunkSize`:

| Chunk size | Potential benefits | Risks |
|---|---|---|
| Very small | Fine load balancing on skewed work, responsive progress/cancel | High task/message volume or loop-control overhead. |
| Medium | Amortizes overhead, leverages sequential scans and caches | Still requires tuning per hardware and data layout. |
| Very large | Minimal scheduling overhead, long sequential reads | Fewer chunks than workers, stragglers, higher memory/tail latency. |
| Equal to full n | Only one chunk | Zero effective parallelism. |

In this example, the three-column payload is **6 bytes/row**. A 65,536-row chunk spans **393,216 bytes of logical payload** per scan, excluding alignment, caches, and runtime. This **does not mean** the chunk "fits in L2 cache" or is guaranteed fast: columns live in three separate allocations, cache hierarchies differ per CPU, and multiple workers contend for memory bandwidth.

When benchmarking, test sizes such as `4,096`, `16,384`, `65,536`, and `262,144` while recording workers, chunks, and timings. Pick based on **whole-job metrics** and correctness, not merely because a number is a power of two.

## 16. Parallel Speedup: Amdahl's Law and Resource Limits

If the parallelizable fraction occupies proportion `p` of serial runtime across `W` ideal workers, **Amdahl's** speedup bound is:

\[
S(W) = \frac{1}{(1-p)+p/W}.
\]

As a **hypothetical illustrative example**, for `p=0.9` and `W=4`:

\[
S(4)=\frac{1}{0.1+0.9/4}
    =\frac{1}{0.325}\approx 3.08.
\]

That is an ideal-model upper bound, **excluding** worker startup, scheduling, serialization, contention, GC, and memory bandwidth. If computation accounts for only 20% of request latency because the rest waits on a database, speeding up computation 4x will not make the API 4x faster.

**Another constraint is memory bandwidth.** When multiple workers scan huge columns simultaneously, CPUs may be bottlenecked not by addition instructions but by bytes transferred across caches and DRAM. Adding workers past saturation can stall throughput or worsen it via bandwidth contention.

Distinguish clearly between:

- **Speedup** = serial algorithm time / parallel algorithm time **for identical work and measurement scope**.
- **Efficiency** = speedup / worker count, under a valid measurement model.
- **Throughput** = completed jobs/sec, suitable under sustained multi-job load.
- **Latency** = time to finish one job or request, including queueing if product-facing.

Never extrapolate all four metrics from a single log line `workerCount=4`.

## 17. Benchmarking Timing: One Run Is Never Enough

The main script prints `serialKernel` and `parallelWithWorkerStartup`. Drawing sound performance conclusions requires a more rigorous protocol:

1. **Measure multiple independent processes**, not just many iterations inside one process.
2. **Warm up kernels properly** in both main and workers, since V8 JIT goes through tiered optimization.
3. **Keep a persistent worker pool** if the real workload executes many jobs; separate startup from steady-state time.
4. **Alternate execution order** to mitigate cache, thermal, and background-load bias.
5. **Consume and verify outputs** so dead-code elimination does not make you time nothing.
6. **Measure allocations, GC, RSS, CPU utilization, and memory bandwidth** when diagnosing bottlenecks.
7. **Sweep across n, chunkSize, and workerCount** with fixed inputs and distributions.
8. **Measure end-to-end** from decode/validation through serialization or commit when that business path is the real target.

| Metric | Question Answered | What Cannot Be Inferred Directly |
|---|---|---|
| `ms/job` | How fast does one aggregation finish? | API latency if DB/network sit outside the scope. |
| `record/s` | How many records are scanned per second? | Correctness under skips/duplicates; must verify separately. |
| `allocated bytes/job` | How much temporary memory is allocated? | Live memory or RSS without further data. |
| `p95/p99` | Tail distribution across many jobs/requests | Strong conclusions from only a few dozen samples. |
| `GC pause` | Latency caused by garbage collection | Full root cause when I/O and contention also exist. |
| `worker CPU` | Are workers actually utilizing CPU cores? | Whether kernels are vectorized or cache-efficient. |

**Never sum individual step p95s and call it the whole-job p95.** When stages overlap (streaming, async pipelines), measure the end-to-end path directly or trace with aligned timestamps.

## 18. Integers, Floats, and Reproducibility

The core lab uses non-negative integers within the safe range, so `totalSeconds` **does not depend on merge order**. With floating-point numbers, bit-level invariance can break:

```js
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0, due to IEEE 754 rounding
```

Partitioning into chunks groups additions differently, so partial sums and the final result can differ by a few ULPs from a serial scan. This is not automatically a bug, yet it must be **specified in the contract**:

- If values are **money or exact counters**, prefer integer smallest-currency units or bounded decimals.
- If values are coordinates or float stats, define **absolute/relative tolerances** fitting the domain.
- If **bitwise reproducibility** is required, fix reduction order, choose suitable algorithms/types, and control compiler/FMA flags where applicable.
- If a `number` sum could exceed `Number.MAX_SAFE_INTEGER`, never keep adding silently: switch to `BigInt` or an explicit partitioning/overflow strategy.

**Not all reductions are associative**: subtraction, division, or order-dependent side-effect updates cannot be arbitrarily split and merged. Identify the **associative operator and identity element** before parallelizing.

## 19. Handling Datasets Too Large for RAM

`SharedArrayBuffer` fits when the whole dataset **already resides in RAM**. For datasets exceeding available memory, design **batched streaming**:

```text
Read from file / object storage / DB cursor
                 |
                 v
       Decode & Validate in batches
                 |
                 v
         Bounded work queue
          /      |      \
         v       v       v
       Worker  Worker  Worker
          \      |      /
           v     v     v
       Partial aggregates
                 |
                 v
           Final merge
```

Additional requirements:

1. **Backpressure:** when workers fall behind, the reader must slow down or pause rather than buffering unbounded batches in RAM.
2. **Record boundaries:** reading a byte chunk from a JSON/CSV file does not guarantee it ends on a record boundary; parsers must stitch records split across reads.
3. **Validation/Schema:** never pass unnormalized data into numeric kernels if doing so alters contract semantics.
4. **Ownership:** when transferring an `ArrayBuffer` via *transfer list*, the sender loses access; when using `SharedArrayBuffer`, enforce clear lifetime and synchronization rules.
5. **Checkpoints and retries:** how are failed chunks reprocessed, and can their results be merged twice?
6. **Error policy:** does one malformed record abort the job, get skipped and counted, or go to a dead-letter queue?
7. **Consistency:** if the source mutates during reads, which snapshot does the job process?

If a database supports aggregate queries, **pushing `GROUP BY`/`SUM` down to the DB** is often far more efficient than shipping millions of rows over the network to aggregate in Node. Choose architecture based on data locality and real cost rather than defaulting to worker threads.

## 20. Batch Scheduling and Preventing Duplicate Aggregation on Retry

In the in-memory program, each worker processes each chunk once and main receives one partial. In distributed or streaming pipelines, a chunk may be **retried** after a timeout:

```text
chunk 7 -> worker A finishes -> sends result
                          \
                           ACK lost

Scheduler times out -> re-dispatches chunk 7 to worker B

If main merges both results:
  Total double-counts chunk 7.
```

One approach tags every result with **`jobId + chunkId + inputVersion`** and performs an **idempotent commit**:

- Accept at most **one committed result** per `(jobId, chunkId)` pair within the same input version.
- If a retry delivers the same chunk and version, detect the duplicate rather than adding again.
- If `inputVersion` changes, never merge partials from two snapshots into one calculation.
- If checkpointing is needed, persist the aggregate state or committed partial set with appropriate atomicity.

This is an **exactly-once effect** problem, not merely "each worker runs once". Over unreliable transport, computation may run multiple times while **merge side effects remain strictly controlled**. Do not rely solely on message counts or timestamps to infer uniqueness.

## 21. Connections to ECS, AoSoA, and SIMD

Chunked partitioning is widely used in **Entity Component Systems (ECS)**. A system can scan chunks containing `Position`, `Velocity`, and `Mass`, computing a per-chunk partial such as total kinetic energy or active entity count.

| Layout / Technique | Work Partitioning Unit | Key Risks to Watch |
|---|---|---|
| **AoS** | Contiguous row ranges | Objects/structs can be bloated; cold fields get loaded. |
| **SoA** | Shared index ranges across columns | All columns must remain **aligned to the same entity/ID**. |
| **AoSoA** | Fixed-width chunks B | Partially filled tail lanes, chunk capacity, and padding. |
| **ECS archetype** | Chunks sharing a component signature | Entities can switch chunks on structural change; snapshot/query consistency. |
| **SIMD kernel** | Vector lanes inside a chunk | Iteration dependencies, tail masking, aliasing, and float precision. |

In this lab, `course[i]`, `seconds[i]`, and `completed[i]` must belong to **one logical row**. If a worker reads `course` from snapshot S1 and `seconds` from S0, computation can appear syntactically fine while producing **corrupted results**. Likewise, in ECS, swap-and-pop removal must update the ID→slot mapping, and entity relocation must never race concurrently with reading systems without synchronization.

**SIMD and multithreading are orthogonal axes**: SIMD processes multiple lanes per instruction on **one core**, whereas threads split work across **multiple threads/cores**. They combine well when kernels are independent and layouts align, yet both can hit memory-bandwidth walls. Never multiply "cores × SIMD lanes" to predict speedup.

## 22. Common Mistakes in This Lab

| Mistake | Symptom | Fix |
|---|---|---|
| Using `i <= end` | Double-counts chunk boundary rows. | Use half-open `[start,end)`. |
| Forgetting `Math.min(n, start+C)` | Out-of-bounds read on the last chunk. | Clamp `end` at `n`. |
| Computing chunks via `Math.floor(n/C)` | Skips incomplete trailing chunk. | Use `Math.ceil(n/C)`. |
| Spawning more workers than chunks | Idle workers wasting startup cost. | Cap `W <= totalChunks`. |
| Workers writing to one shared sum | Lost updates or contention. | Accumulate locally, merge later. |
| Averaging per-chunk averages | Wrong final mean when chunk sizes differ. | Merge `sum` and `count`, divide once. |
| Summing per-chunk distinct counts | IDs across chunks get double-counted. | Merge sets or proper distinct sketches. |
| Workers reading while main writes | Mixed-version output. | Snapshots, ownership, versioning/locks. |
| Using `Float32Array` for large IDs/counters | Rounding or precision loss. | Match numeric type to contract; validate before write. |
| Claiming speedup from a single run | JIT, startup, GC, and scheduling noise. | Warm-up, multi-process, matched scopes. |
| Tiny chunks sent one message each | Message overhead dwarfs computation. | Larger chunks or multiple chunks per worker. |
| Huge chunks relative to worker count | Underutilized CPUs or stragglers. | Increase chunk count and tune balance. |
| Missing `chunkId` on retry | Duplicate partial merges, wrong sums. | Idempotent commit per job/chunk/version. |
| Silently dropping invalid rows | Fast aggregation, wrong business metrics. | Explicit validation and error policy. |

## 23. Extension Exercises for Learners

### Exercise A — Switch to a Correct Average

Add `averageSeconds` to output without **sending local averages** from workers. Maintain `sum` and `count`, computing only after merging:

```text
averageSeconds =
  matched === 0 ? null : totalSeconds / matched
```

Explain why given a chunk with 100 matching records and a chunk with 1 matching record, taking an unweighted average of the two local means produces the wrong answer.

### Exercise B — Multi-Course Group Aggregation

Replace `targetCourse=3` with simultaneous aggregation across **all 16 course codes**. Each worker can use `Uint32Array` for matched counts and `Float64Array` for second sums, assuming no precision overflow. Workers send **small partial arrays** or stats objects back, and main merges **per matching course code**.

Verify that:

- Total `matched` across all 16 courses equals `n`.
- Every row belongs to exactly one `courseCode`.
- Non-existent codes yield 0.
- The `completed` column stays aligned to the exact same slot.

To keep results order-independent, do not let course order depend on encounter order in each worker; use a fixed public catalog/mapping.

### Exercise C — Replace Static Chunks with a Dynamic Task Queue

Design a worker pool receiving `{chunkId,start,end}` messages. Main dispatches the next task whenever a worker finishes. Log per-chunk durations to observe skew; simulate heavy chunks using **valid** multi-step work on chosen row ranges.

To merge accurately under retries/failures, track `partialByChunkId` and accept at most one partial per chunk per job. Explain when retries are safe and when checkpointing is required.

### Exercise D — Memory Bounds and Streaming

Switch from the in-memory generator to reading an NDJSON file or stream source. Use a **bounded queue** instead of holding all rows at once; process batches and merge partials. A JSON line can span two stream byte chunks, so the parser must **reassemble split records** rather than assuming one `read()` equals one row.

Measure peak memory, throughput, and behavior under slow workers. Pass criteria: memory scales with **queue/batch size**, not unboundedly with file size.

### Exercise E — Floating-Point Outputs and Reproducibility

Switch `secondsSpent` to `Float64Array` measurements combining very large, tiny, and opposite-signed numbers. Compare reduction outputs across chunk sizes. Define a tolerance rule and compare against a higher-stability reference summation (such as Kahan or pairwise summation).

Document your **acceptable error tolerance** and explain why differing reduction orders can alter low bits of a `double`.

### Exercise F — Benchmarking a Long-Lived Worker Pool

Keep workers alive in a pool, submit **100 consecutive jobs** of equal dataset size after warm-up, and measure median/p95 latency, throughput, and allocations. Compare against 100 sequential jobs with **identical inputs and workload**. Distinguish pool startup time from steady-state serving time.

If multiple jobs read shared memory concurrently, ensure an **immutable snapshot** holds across all active jobs so fast timings never hide inconsistent outputs.

## 24. Self-Check Questions and Guiding Answers

1. **Why use exclusive `end`?** — To abut adjacent ranges cleanly without double-counting any row.
2. **How many chunks for n=17 and C=6?** — 3 chunks, of lengths 6, 6, and 5.
3. **Why don't workers send matching rows back to main?** — Doing so inflates messaging/serialization cost and forfeits local reduction.
4. **How is `AVG` merged across chunks?** — Sum subtotals and counts; divide once after merging all partials.
5. **Why doesn't the lab program need `Atomics.add`?** — Workers only read shared buffers and accumulate into thread-local variables.
6. **When does `SharedArrayBuffer` violate safety contracts?** — When a writer modifies source buffers while readers lack snapshots or synchronization.
7. **Why might W=8 run slower than W=4?** — Startup, oversubscription, RAM bandwidth limits, scheduling, and GC overhead.
8. **What proves no rows were skipped?** — Proving partition formulas plus asserting `visitedRows=n` and `chunks=ceil(n/C)`; `visitedRows` **alone** does not rule out duplicates.
9. **Why can chunked floating-point sums differ from serial?** — IEEE 754 addition is not strictly associative due to rounding.
10. **How do streaming retries avoid double-counting?** — Idempotent partial commits keyed by `jobId,chunkId,inputVersion`.
11. **Do workers speed up the database automatically?** — No; DB queries/I/O can remain the bottleneck, so run aggregations where data lives.
12. **Why can spawning a new worker thread per job misrepresent real services?** — Long-lived worker pools amortize startup and maintain warm JIT/GC states.

## 25. Lab Acceptance Checklist

1. **Input/output contract:** three equal-length columns, aligned logical rows, explicit numeric bounds and flag meanings.
2. **Numeric safety:** valid `n`, `chunkSize`, `workerCount`; `number` sums stay within safe integers.
3. **Partitioning:** every chunk belongs to one worker, half-open intervals, trailing chunk fully covered.
4. **Partials:** each worker mutates only local accumulators, never source buffers.
5. **Merge:** identity element and associative operator match the statistic semantics.
6. **Empty cases:** `n=0` and zero-match runs return documented contract values.
7. **Golden fixture:** `n=32` produces `matched=2`, `completedCount=0`, `totalSeconds=286`, `maxSeconds=247`.
8. **Oracle:** parallel result equals serial reference and match count passes independent formula check.
9. **Tail chunk:** when `n` is not divisible by `C`, `visitedRows=n` still holds with zero out-of-bounds accesses.
10. **Worker cap:** no surplus idle workers spawned when `totalChunks < requestedWorkers`.
11. **Memory ownership:** main finishes populating buffers before workers read; zero concurrent mutation.
12. **Failure handling:** crashed or empty-exiting workers fail the run rather than returning silent partial results.
13. **Timings:** clearly separate data build time, serial kernel time, and parallel time with startup.
14. **Representative sweeps:** test varying `n`, chunk sizes, worker counts, and skewed distributions if extended.
15. **Extension safety:** with queues/retries, each chunk merges at most once per input version.

## 26. Summary and Practical Applications

This lab builds a testable parallel processing structure: **explicit input data contract → disjoint chunk partitioning → independent local partials → associative merge → verification against a serial oracle**. This pattern underpins many real systems: log aggregation, transaction reporting, learning-progress analytics, tiled image processing, event analytics, and ECS computation systems.

No single chunk size or worker count fits every machine. For small workloads, sequential loops often win by avoiding startup and messaging overhead. For large workloads, parallel aggregation exploits multi-core CPUs until memory bandwidth, GC, or contention becomes the ceiling. When data outgrows RAM, move to **backpressured streaming**; under concurrent writes, enforce snapshots; under retries, enforce idempotent merges.

**Takeaway:** **Chunked processing and parallel aggregation begin not by creating threads, but by proving data is partitioned cleanly and merges preserve semantics.** Following DOP, keep inputs, numeric contracts, and outputs explicit; pick SoA/AoSoA/ECS/SIMD to match access patterns; isolate worker state; measure communication alongside system overhead; and declare an optimization successful only when outputs match across every chunk, are reproducible, and truly improve the target workload.
