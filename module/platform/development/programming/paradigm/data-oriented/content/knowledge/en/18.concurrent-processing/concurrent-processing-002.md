# Shared Read-Only Data and Task-Private Write Data

## 1. Why Separating Read Data from Write Data Matters

In **Data Oriented Programming (DOP)**, data has explicit contracts, processing is separated from state, and mutations are placed behind controlled boundaries. When multiple tasks run concurrently across CPU threads or cores, those principles do more than make programs easier to understand: they prevent **data races**, reduce lock contention, and enable batching, locality, SIMD, and multi-threading.

Imagine a learning platform that needs to recompute progress for one million learners. If every worker reads the same rule table and input data while simultaneously mutating the same result array without coordination, workers can overwrite one another. A clearer design is:

1. **Capture a stable input dataset** and share it read-only across workers.
2. **Partition work into independent regions** (by rows, IDs, shards, or chunks).
3. **Each worker writes only to its owned output region** or a local scratch buffer.
4. **Wait for all workers to finish**, then merge results under a deterministic contract.
5. **Publish or persist the final result** across a controlled boundary.

~~~text
                SNAPSHOT INPUT (read-only)
                        |
            +-----------+-----------+
            |           |           |
            v           v           v
         Worker A     Worker B     Worker C
            |           |           |
         output A    output B    output C
         [0..99]     [100..199]  [200..299]
            |           |           |
            +-----------+-----------+
                        |
                        v
           Join + validate + merge
                        |
                        v
             Published result version
~~~

The core idea is not "all data must be immutable." A worker can still compute and **mutate its own private memory** very efficiently. What must be avoided is multiple tasks mutating shared state without a consistent protocol.

### Lesson Objectives

You will be able to:

- Distinguish shared read-only data, single-worker mutable data, and synchronized shared state.
- Understand why `const`, `readonly`, or `Object.freeze()` do not automatically guarantee thread safety for memory.
- Design non-overlapping write partitions for arrays, data columns, ECS, and batch processing.
- Use local results and reductions to reduce lock or atomic contention.
- Recognize false sharing, data races, stale references, aliasing, and snapshot publication issues.
- Write a multi-threaded C++17 example with clear ownership contracts, verify correctness, and know how to benchmark it.
- Know when mutexes/atomics/message passing are necessary instead of trying to eliminate all synchronization.

## 2. Four Categories of Data in a Concurrent Pipeline

Before writing threads or tasks, classify all data by **who reads, who writes, and over what time window**.

| Data category | Who reads? | Who writes? | Examples |
|---|---|---|---|
| **Shared immutable snapshot** | Many workers | No worker writes during the run | Source rows, price arrays, rule table version 12 |
| **Task-local scratch** | Owning worker | Only owning worker | Temporary buffers, counters, per-task aggregation space |
| **Disjoint output partition** | Owning worker or readers after join | One worker per region | Dedicated `output[begin:end)` slice per worker |
| **Shared mutable coordination** | Many workers | Many workers per protocol | Queues, checkpoints, progress counters, cancellation flags |

The easiest designs to reason about keep the first three categories on the **hot processing path**, restricting the fourth to **coordination boundaries**. This minimizes locks and atomic operations per element.

### 2.1. Read-Only Is a Behavioral Contract

A buffer can be shared safely when all tasks only read **and no other writer modifies it during that window**. For example, a `std::vector<float>` read across multiple threads can be a sound foundation when:

- The vector is fully built and no longer undergoes `resize`, `push_back`, or content modification.
- Workers use only valid indices.
- The vector's lifetime lasts at least until all workers finish.
- No pointer, reference, or alias elsewhere writes into the same memory.

Passing `const std::vector<float>&` to every worker **is not enough** if another thread still holds a mutable reference and writes to the vector.

### 2.2. Task-Local Does Not Have to Be on the Stack

A heap-allocated buffer that **only one worker owns and is allowed to write to** is still task-local. Conversely, a field inside a shared object named `localCounter` does not become local if multiple threads can write to it.

Ownership and access scope matter more than variable names or allocation location.

## 3. Share for Reading, Partition for Writing: A Simple Rule

Suppose elements `input[i]` are independent and we need to compute:

\[
\text{output}[i] = f(\text{input}[i],\text{config})
\]

With stable `config` and `input`, workers can process disjoint ranges:

\[
P_0=[0,b_1),\quad
P_1=[b_1,b_2),\quad
\ldots,\quad
P_{K-1}=[b_{K-1},N).
\]

Conditions:

\[
P_a \cap P_b = \varnothing
\quad\text{when } a\ne b,
\qquad
\bigcup_{k=0}^{K-1}P_k=[0,N).
\]

Thus, each destination element is **written exactly once** by one worker, and no element is skipped.

~~~text
input (shared read-only)
  [i0 i1 i2 i3 i4 i5 i6 i7 i8 i9]
     |  |  |  |  |  |  |  |  |  |
  +------------+ +------------+
  | worker 0   | | worker 1   |
  | rows 0..4  | | rows 5..9  |
  +------------+ +------------+
     |  |  |  |  |  |  |  |  |  |
output
  [o0 o1 o2 o3 o4 o5 o6 o7 o8 o9]
~~~

**You do not have to allocate a separate output vector per worker.** You can pre-allocate one result vector and assign **disjoint element ranges** of that vector to each worker. The conditions are that no worker resizes/reallocates the vector while others are writing, and writes truly do not touch the same elements.

### 3.1. Half-Open Boundaries Prevent Off-By-One Bugs

Using `[begin, end)` intervals makes it unambiguous whether the final element belongs to the partition. For `N=10`, `[0,5)` and `[5,10)` cover everything without overlap. If worker A uses `i <= 5` and worker B starts at `i = 5`, both write `output[5]` and cause a race.

### 3.2. The Output Contract Must Be Deterministic

If each row depends only on its corresponding input row and fixed configuration, whether one worker finishes before another does not change `output[i]`. This enables:

- Testing against a sequential version as a **reference**.
- Reproducing results across 1, 2, 4, or 8 workers.
- Retrying a single partition if results have not been published yet.
- Changing AoS/SoA layout without changing business semantics.

If the calculation depends on neighboring rows, a halo region or shared snapshot may be needed; never assume every index-based loop is independent.

## 4. Data Races, Race Conditions, and Synchronization: Distinguish Them Properly

A **data race** in the C++ memory model occurs when threads perform conflicting accesses to the same memory location (at least one write, not an appropriate atomic operation) without a protecting *happens-before* relationship. In C++, a data race causes **undefined behavior**.

A **race condition** is broader: program correctness depends erroneously on the timing or ordering of tasks. A program using only atomic variables can still have a business-level race condition even with zero C++ data races.

Example:

~~~cpp
// Unsafe if executed from multiple threads:
int completed = 0;
void onTaskFinished() {
    ++completed; // Non-atomic read-modify-write
}
~~~

Two workers can both read `completed=10` and both write 11, losing an increment. In C++, this is also a data race and undefined behavior.

### 4.1. Atomics Cannot Fix Every Invariant

~~~text
if (availableSeats > 0):
    availableSeats -= 1
~~~

`availableSeats` may be atomic, yet the **check-then-decrement** sequence can still interleave across workers. You need an atomic protocol **covering the entire condition**, such as a compare-and-swap loop, a mutex/transaction, or a conditional UPDATE in the database.

For two fields `balance` and `version` that must change together, making each field atomic individually does not guarantee readers observe a consistent pair. You must either lock or publish an immutable snapshot as a single unit.

### 4.2. Memory Ordering and Happens-Before

A writer may build new data and then signal "ready." Readers may only use that data when **publishing and observing the signal** through proper synchronization. In C++, mutexes, thread joins, and atomic acquire/release establish *happens-before* relationships; a plain `bool ready` cannot reliably replace them when accessed from multiple threads.

~~~text
Worker:
  write task-local / assigned output
  finish thread
           |
           v
Main:
  join worker
  read completed output
~~~

After `join()` returns, writes performed by the finished worker happen-before subsequent reads in the joining thread under the C++ memory model. This fits the **shared read, private write, merge-after-join** model cleanly.

Other runtimes have different memory models: do not mechanically copy C++ atomic syntax into JavaScript, Java, or GPU code.

## 5. Ownership Diagram for a Large Batch

Example: building a learner progress projection:

~~~text
                  Input snapshot version 12
           completed[], total[], active[], ids[]
                     read-only
                         |
       +-----------------+-----------------+
       |                 |                 |
       v                 v                 v
     Task 0            Task 1            Task 2
   [0, 1000)         [1000, 2000)      [2000, 3000)
       |                 |                 |
       v                 v                 v
   Write only        Write only        Write only
 result[0..999]   result[1000..1999] result[2000..2999]
   localSum0          localSum1          localSum2
       |                 |                 |
       +-----------------+-----------------+
                         |
                     join all
                         |
                         v
           merge(localSum0,localSum1,localSum2)
                         |
                         v
             Validate + publish version 13
~~~

Keep responsibilities separated:

- **Input:** source of truth for the computation, stable throughout the batch.
- **Output:** initially an unpublished buffer, one writer per row.
- **Partial results:** such as sums and counts, each written privately per worker.
- **Commit/publish:** performed only after the output is complete and validated.

If each worker updates the live production table row-by-row for other readers to see, partitioning may prevent low-level data races but **fails to guarantee downstream readers see a complete snapshot**. Distinguish memory-access correctness from business-level consistency.

## 6. C++17 Example: Shared Snapshot, Partitioned Output, Local Sums

We write a **self-contained** example computing course completion rates. Each input row has `completed`, `total`, and an `active` flag. Output is in basis points (`0..10000`) for active learners; inactive learners produce `active=false` and are excluded from totals.

Contract:

1. Input data is fully constructed before spawning threads.
2. `completed <= total`; counters and arithmetic stay within safe bounds.
3. Each worker reads the same `const` input and writes only a contiguous range of output.
4. Each worker has its own partial-result slot; only the main thread aggregates after `join`.
5. Per-row values and final totals must match the sequential version.

### 6.1. Complete Source Code

~~~cpp
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <thread>
#include <vector>

struct Progress {
    std::uint32_t completed;
    std::uint32_t total;
    bool active;
};

struct Projection {
    bool active = false;
    std::uint16_t completionBps = 0; // 0..10000
};

struct alignas(64) LocalResult {
    std::uint64_t sumBps = 0;
    std::uint64_t activeCount = 0;
};

std::uint16_t toBps(const Progress& p) {
    if (p.completed > p.total) {
        throw std::invalid_argument("completed > total");
    }
    if (p.total == 0) return 0;

    // Integer division after rounding: no floating point.
    const std::uint64_t numerator =
        std::uint64_t{p.completed} * 10000 + p.total / 2;
    return static_cast<std::uint16_t>(numerator / p.total);
}

void validateInput(const std::vector<Progress>& input) {
    for (const auto& p : input) {
        if (p.completed > p.total) {
            throw std::invalid_argument("INVALID_PROGRESS");
        }
    }
    // Example bound on N so partial sums cannot overflow.
    const std::uint64_t maxN =
        std::numeric_limits<std::uint64_t>::max() / 10000;
    if (input.size() > maxN) {
        throw std::overflow_error("Too many rows");
    }
}

struct RunOutput {
    std::vector<Projection> rows;
    std::uint64_t sumBps = 0;
    std::uint64_t activeCount = 0;
};

RunOutput computeSequential(const std::vector<Progress>& input) {
    RunOutput r;
    r.rows.resize(input.size());
    for (std::size_t i = 0; i < input.size(); ++i) {
        const auto& p = input[i];
        if (!p.active) continue;
        const auto bps = toBps(p);
        r.rows[i] = {true, bps};
        r.sumBps += bps;
        ++r.activeCount;
    }
    return r;
}

RunOutput computeParallel(
    const std::vector<Progress>& input,
    std::size_t requestedWorkers
) {
    const std::size_t n = input.size();
    RunOutput result;
    result.rows.resize(n); // Allocate before spawning workers.
    if (n == 0) return result;

    const std::size_t workers =
        std::max(std::size_t{1},
                 std::min(requestedWorkers, n));

    std::vector<LocalResult> partials(workers);
    std::vector<std::thread> threads;
    threads.reserve(workers);

    const std::size_t base = n / workers;
    const std::size_t remainder = n % workers;
    std::size_t begin = 0;

    for (std::size_t w = 0; w < workers; ++w) {
        const std::size_t width = base + (w < remainder ? 1 : 0);
        const std::size_t end = begin + width;

        threads.emplace_back([&, w, begin, end] {
            std::uint64_t localSum = 0;
            std::uint64_t localCount = 0;

            for (std::size_t i = begin; i < end; ++i) {
                const Progress& p = input[i]; // Read-only.
                if (!p.active) continue;
                const auto bps = toBps(p);
                result.rows[i] = {true, bps}; // Private write.
                localSum += bps;
                ++localCount;
            }

            partials[w].sumBps = localSum;
            partials[w].activeCount = localCount;
        });

        begin = end;
    }

    // Do not read result.rows or partials until all threads join.
    for (auto& thread : threads) {
        thread.join();
    }

    for (const auto& p : partials) {
        result.sumBps += p.sumBps;
        result.activeCount += p.activeCount;
    }
    return result;
}

void assertEquivalent(const RunOutput& a, const RunOutput& b) {
    if (a.rows.size() != b.rows.size() ||
        a.sumBps != b.sumBps ||
        a.activeCount != b.activeCount) {
        throw std::runtime_error("Summary mismatch");
    }
    for (std::size_t i = 0; i < a.rows.size(); ++i) {
        if (a.rows[i].active != b.rows[i].active ||
            a.rows[i].completionBps != b.rows[i].completionBps) {
            throw std::runtime_error("Row mismatch");
        }
    }
}

int main() {
    const std::vector<Progress> input = {
        {0, 8, true}, {4, 8, true}, {8, 8, true},
        {3, 10, false}, {1, 4, true}, {0, 0, true},
        {7, 10, true}
    };
    validateInput(input);

    const RunOutput reference = computeSequential(input);
    for (std::size_t workers : {
        std::size_t{1}, std::size_t{2},
        std::size_t{3}, std::size_t{8}
    }) {
        const RunOutput actual = computeParallel(input, workers);
        assertEquivalent(reference, actual);
    }

    std::cout << "PASS; activeCount="
              << reference.activeCount
              << ", sumBps=" << reference.sumBps << "\n";
}
~~~

This can be compiled on a system with a C++17-compatible compiler and threading library:

~~~bash
g++ -std=c++17 -O2 -pthread concurrent.cpp -o concurrent
./concurrent
~~~

**Interpreting the example accurately:**

- `input` is a `const std::vector<Progress>`, allocated and validated before spawning workers.
- `result.rows` is resized via `resize(n)` **before** threads start; no thread calls `push_back`, `resize`, or mutates vector metadata while threads write.
- Ranges `[begin, end)` are computed via `base + remainder`, non-overlapping and covering all `N` rows.
- Each worker writes only to `result.rows[i]` in its range and its corresponding `partials[w]`. Distinct `Projection` slots are independent objects; we avoid bit-packed `std::vector<bool>`, where multiple bits share a single machine word on writes.
- `LocalResult` uses `alignas(64)` to illustrate separating hot partial counters from sharing a cache line on common CPUs. 64 bytes **is not a universal cache line size across all architectures**.
- `join()` guarantees the main thread reads results only after workers finish.
- Totals use integer arithmetic, avoiding floating-point summation-order differences. `validateInput` bounds N so `sumBps` cannot overflow `uint64_t` in this illustrative model.

### 6.2. Limitations to Understand Before Reusing

This is an example teaching **ownership**, not a production thread-pool library:

- `toBps` validates arguments and can throw exceptions, though pre-validation before spawning threads ensures that condition holds. **Never let an uncaught exception escape a thread entry function**, as C++ calls `std::terminate`; with real data sources, validate upfront or catch/capture errors back to the owning coordinator.
- If constructing a `std::thread` fails after earlier threads have started, lifecycle management must guarantee already-created threads are joined. C++20 `std::jthread` or a thread pool handles errors better in production.
- Spawning threads per batch incurs overhead; for small batches, use a thread/worker pool.
- A `Projection` element has two fields; the compiler may place elements near partition boundaries in the same cache line as adjacent elements. There is no data race when threads write **distinct elements** here, yet **false sharing** can still occur at partition boundaries and reduce performance.
- For very large inputs, define memory limits, worker caps, and allocation-failure handling policies.

**Do not treat "runs without crashing" as proof of no data races.** Design the memory model properly, add reference tests, and use race detectors when available.

## 7. Why Not Use a Single Shared Sum Variable for All Workers?

A tempting shortcut is:

~~~cpp
// WRONG when run across multiple threads without synchronization:
std::uint64_t globalSum = 0;

// Inside each worker:
// globalSum += contribution;
~~~

`+=` is a read–add–write sequence. Multiple workers can overwrite each other's updates and cause a data race. There are three common solutions:

| Approach | Correctness | Cost / caveats |
|---|---|---|
| `mutex` around every addition | Correct if lock is used and managed consistently | Frequent lock acquisition, potential serialization |
| `std::atomic` with atomic addition | Correct for compatible counters and proper memory ordering | One address updated by many cores causes cache contention |
| **Local accumulation then reduce after join** | Correct if each worker writes only its own slot and merges properly | Minimal contention in hot loop; requires extra partial storage/merge |

The third approach fits computations structured as **map → reduce** especially well. It separates work into local per-partition calculations and a final merge step.

### 7.1. Merging Results with the Right Operation

For each worker `w`, we have a partial:

\[
P_w = (\mathrm{sumBps}_w,\mathrm{count}_w).
\]

Final result:

\[
P = \bigoplus_w P_w
\quad\text{where}\quad
(a_s,a_c)\oplus(b_s,b_c)=(a_s+b_s,a_c+b_c).
\]

The average basis points, when count is non-zero, is then `sumBps / count`. **Never take the unweighted average of worker averages** when workers process different numbers of rows.

For floating-point values, changing merge order can alter low-order bits due to rounding. If bit-for-bit reproducibility is required, enforce a fixed merge order or a deterministic/higher-precision summation algorithm.

### 7.2. Operations That Do Not Merge Easily

Not every problem has trivially mergeable partial results:

- Prefix sum/scan requires carrying totals from preceding segments.
- Top-K requires tie-breaking rules and a candidate-merge structure.
- Distinct count may require sets, bitmaps, or an approximate sketch with documented error bounds.
- Writing directly into a shared dictionary may require locks, key partitioning, or deduplication.

Identify **independent map**, **reduce**, **scan**, and **shared state update** operations before choosing how to split tasks.

## 8. False Sharing: Slow Even Without a Data Race

Suppose two workers write two separate counters:

~~~text
Illustrative 64-byte cache line:
+------------------------+------------------------+
| worker A's counter     | worker B's counter     |
+------------------------+------------------------+
       Core 0                         Core 1
~~~

Logically, neither worker writes the other's counter. Because both variables sit on the **same cache line**, the cache coherence protocol may still transfer line ownership back and forth whenever both cores repeatedly write. This phenomenon is **false sharing**.

**Distinctions:**

- **Data race:** unsynchronized conflicting accesses to the same memory location; can cause correctness failures.
- **False sharing:** **distinct** locations residing on the same cache line, causing coherence traffic/overhead; data values can still remain correct.
- **True sharing:** workers genuinely must coordinate on the same logical state; padding does not solve the underlying domain coordination problem.

### 8.1. Separating Hot Counters

In the C++17 example, `alignas(64) LocalResult` generally keeps `partials[w]` elements off the same cache line on platforms with 64-byte lines. C++ also provides `std::hardware_destructive_interference_size` on supporting standard libraries, though values and support depend on the implementation.

However, **padding increases memory footprint**; do not slap `alignas(64)` onto every struct. If a partial slot is written **once after processing finishes**, false sharing on the partial is negligible. If every loop iteration repeatedly increments `partials[w].sum`, cache-line bouncing becomes a real risk.

That is why Section 6 intentionally uses **stack-local variables** in the hot loop and writes to `partials[w]` only once upon completion. This is usually better than blindly adding padding.

### 8.2. Boundary False Sharing in Output

Two workers writing adjacent elements across a partition boundary can touch the same cache line. If workers frequently write right near the boundary, false sharing can happen even with disjoint partitions. With large enough chunks where each worker writes mostly inside its interior, the proportion of boundary elements is typically tiny.

Before adding padding or adjusting partitions:

1. Confirm a performance problem using a profiler or multi-threaded benchmark.
2. Check for cache-line contention on target hardware.
3. Experiment with cache-line-aligned partitions or private scratch buffers.
4. Weigh any gains against increased footprint and extra copies.

## 9. Shared Snapshots Must Be Published Consistently

Sharing a snapshot for all workers to read is safe **only if the snapshot is fully built and published before being read**. A common bug occurs when a writer updates two columns `positions` and `velocities` while a reader reads them one after another:

~~~text
Writer: positions <- version 13
Reader: reads positions v13
Writer: velocities <- version 13
Reader: reads velocities v12      <-- mixed-version snapshot
~~~

Even if each column is valid memory individually, the reader observes a state that **never existed in the domain**.

### 9.1. How to Publish a Snapshot

A DOP-friendly workflow:

1. Readers currently using snapshot `v12` are never disturbed.
2. Writer builds snapshot `v13` in private memory (it may share unchanged immutable components).
3. Writer validates all invariants: matching column lengths, valid IDs and offsets, matching index versions.
4. Writer uses an appropriate synchronization mechanism to **publish the new snapshot reference**.
5. New readers pick up the complete `v13` snapshot; older readers can finish on `v12`.
6. The old snapshot is freed only after no readers remain on it.

~~~text
Readers:
  snapshot v12 ----------------------> finish

Writer:
          build v13 -> validate -> publish
                                   |
New readers:                       v
                            snapshot v13
~~~

In C++, you can use `std::shared_ptr<const Snapshot>` combined with publishing under a mutex or an atomic `shared_ptr` matching the standard and compiler. **The type `shared_ptr<const T>` itself does not make concurrent assignment/reads of the same `shared_ptr` variable thread-safe** without synchronization; reference ownership and synchronizing the publication slot are separate concerns.

### 9.2. An Immutable Snapshot Does Not Automatically Mean Deeply Immutable

If `Snapshot` holds a pointer to a mutable buffer that another worker keeps writing into, the snapshot is only **shallowly immutable**, while underlying data changes. Ownership must be verified across all nested references.

When using copy-on-write, ensure the new version **never mutates parts shared with the old version**. Reusing the same buffer is only safe when both versions treat it strictly as read-only.

## 10. Controlling Lifetime and Completion Events

Input memory can be shared for reading, provided it lives long enough:

~~~text
Unsafe:
  allocate buffer inside a function
  pass raw pointer to background task
  function returns / buffer freed
  task keeps reading stale pointer

Safer:
  keep ownership alive until tasks finish
  or transfer ownership to the task
  or use a snapshot with managed lifetime
~~~

Typical bugs:

- **Use-after-free:** worker reads memory that has already been deallocated.
- **Dangling reference:** lambda captures a reference to a local variable that goes out of scope.
- **Reallocation invalidation:** one thread calls `push_back`, triggering vector reallocation while another thread holds an old pointer.
- **Stale index/handle:** output was compacted/sorted, yet a worker uses indices from an earlier version.
- **Premature publication:** reader observes output before all rows are written.

### 10.1. Cancellation and Individual Worker Failures

A batch can be cancelled mid-flight. If a worker stops after writing partial output, **that output must not be published as complete**.

Options:

- Workers write to staging output; publish only after every worker succeeds.
- Each worker writes to private scratch; upon success, the coordinator merges/commits.
- For independent batches, tag partial writes with `(jobId, partitionId, inputVersion)` and use transactions/idempotency to confirm completed segments.

In a production thread pool, tasks should report results or exceptions back to the coordinator. The coordinator must:

1. Track which tasks succeeded or failed.
2. Wait for or safely cancel running tasks.
3. Never free buffers while workers might still access them.
4. Never publish a new snapshot unless global invariants hold.

If output has already been written directly to an external system, cancellation cannot automatically roll back that side effect. You need transactions or compensating recovery workflows.

## 11. Partitioning by Row, by Key, and by Component

Not every workload should be divided into equal index ranges.

| Partitioning method | Best suited when | Risks |
|---|---|---|
| **Range of rows** | Map operations over contiguous arrays/columns | Variable per-row cost causes load imbalance |
| **Fixed-size chunks** | Batch/SoA/ECS, bounded working set | Scheduling overhead if chunks are too small |
| **Shard by hash(key)** | Same key needs single-owner updates | Skew / hot keys |
| **Partition by tenant** | Data isolation and authorization boundaries | Large tenants / uneven load |
| **Partition by component/archetype** | ECS systems iterating over matching entities | Entities move archetypes when components change |
| **Work stealing** | Per-task cost is unpredictable | Output ownership must stay clear when tasks move |

### 11.1. Key Ownership

Suppose every event adds points to a learner. If multiple workers update `scores[learnerId]`, partitioning by event index **is not enough** to avoid colliding on the same learner. One strategy is:

\[
\operatorname{owner}(\text{learnerId})
=
\operatorname{hash}(\text{learnerId})\bmod K.
\]

All events for the same `learnerId` route to the same owner, where they execute sequentially or under a defined protocol. Multiple workers then never race to write the same learner's score.

However, if one learner generates massive event volume, that partition becomes a **hotspot**. You can compute partials and reduce, or split into stages, while preserving correctness and ordering wherever domain rules require it.

### 11.2. ECS and Component Ownership

In ECS, a movement system may read `Velocity` and write `Position`, while a rendering system reads `Position`. If they run simultaneously on the same entities, the reader can observe half-updated state or data races.

A valid plan:

~~~text
Phase A:
  read Position_v12, Velocity_v12
  worker 0 -> write NextPosition[chunk 0]
  worker 1 -> write NextPosition[chunk 1]

Barrier / join:
  all NextPosition complete

Phase B:
  publish Position_v13
  render system reads Position_v13
~~~

This is a form of **double buffering** or snapshot update: read one version, write the next, then swap after a barrier. The cost is extra memory and writes; the benefit is shielding readers from in-flight mutations and keeping workers independent.

## 12. Neighbor Reads and Halos: Not Strictly Independent Partitions

In image processing, matrices, or simulations, output at position `i` may read neighboring cells:

\[
\text{next}[i]
=
\frac{\text{current}[i-1]+\text{current}[i]+\text{current}[i+1]}{3}.
\]

When splitting by range, the worker handling `i=100` needs `current[99]` from the previous worker's range. This is **completely fine if `current` is a read-only snapshot**.

~~~text
current (read-only):  [... 98 99 |100 101 102 ...]
                               ^
                            boundary

worker B writes next[100..199)
but may read current[99] for neighbor computation.
~~~

The bug happens if updating **in-place** in `current`: worker A could overwrite `current[99]` before worker B reads it, making results schedule-dependent. Double buffering prevents this.

### 12.1. Halos Across Nodes/GPUs

When partitioning across processes or devices with separate memories, workers may need copies of boundary cells called **halo/ghost cells**. Workflow:

1. Identify internal regions and boundary regions that must be read.
2. Exchange halo data corresponding to the **exact same input version**.
3. Compute outputs for the owned region.
4. Synchronize before the next time step.

Partitioning does not mean a worker can only read inside its partition; it means **write ownership is explicit** and read data is consistent under the contract.

## 13. JavaScript/TypeScript: Readonly, Workers, and Ownership Transfer

In TypeScript:

~~~typescript
type ProgressRow = Readonly<{
  learnerId: string;
  completed: number;
  total: number;
}>;

function computeBps(row: ProgressRow): number {
  if (!Number.isSafeInteger(row.completed) ||
      !Number.isSafeInteger(row.total) ||
      row.total < 0 ||
      row.completed < 0 ||
      row.completed > row.total) {
    throw new Error("INVALID_PROGRESS");
  }
  return row.total === 0
    ? 0
    : Math.round(row.completed * 10000 / row.total);
}
~~~

`Readonly<T>` helps the TypeScript compiler prevent mutating properties through that typed reference. However:

- It **does not exist at runtime** after transpiling to JavaScript.
- Protection is **shallow**: nested arrays/objects can still be mutated.
- It does not stop another module from holding a mutable alias to the same object.
- It does not turn typed arrays or `SharedArrayBuffer` into immutable data.

### 13.1. Object.freeze Is Not Cross-Thread Synchronization

`Object.freeze()` restricts modifying an object's own properties at runtime, but only one level deep by default. Nested objects can stay mutable. Some typed array elements **cannot be frozen like ordinary objects**; this must not be treated as a shared-memory protection strategy.

When passing a JavaScript snapshot to a Web Worker via `postMessage` **without transferring** transferable buffers, structured cloning creates an appropriate copy for the worker; each worker then operates on its own copy (not "sharing one object in RAM").

### 13.2. Copy, Transfer, and Share Have Different Semantics

| Passing data to worker | Ownership / memory | Notes |
|---|---|---|
| **Structured clone** | Copies data according to clone rules | Costs copy time and memory, but eliminates shared mutable state |
| **Transfer ArrayBuffer** | Transfers buffer ownership; sender is detached | Avoids payload copy; sender must stop using that buffer |
| **SharedArrayBuffer** | Workers share backing memory | Requires synchronization protocol for writes, e.g., `Atomics` where appropriate |
| **Message passing** | Exchanges tasks/results via messages | Clear ownership boundaries, but has serialization/copy/queue costs |

Conceptual example of transferring ownership of an `ArrayBuffer`:

~~~typescript
// In an environment supporting workers + transferable ArrayBuffer.
const values = new Float32Array([1, 2, 3, 4]);
const buffer = values.buffer;
worker.postMessage(
  { kind: "PROCESS_CHUNK", buffer },
  [buffer]
);

// After a successful transfer, the original buffer is detached.
// Do not continue using "values" on the sender to read/write that payload.
~~~

With `SharedArrayBuffer`, reading/writing regular elements must respect the memory model and avoid races; `Atomics` provides synchronization on permitted typed array types. Never put a plain `ready` flag next to shared mutable bytes and assume other workers will always see all preceding updates.

### 13.3. DOP Does Not Mean "Freeze Every Object"

An effective TypeScript pattern combines **readonly API contracts** with:

- Creating independent snapshots when source data must be isolated.
- Passing workers data that is never mutated within the task scope.
- Writing outputs into dedicated buffers or transferred buffers.
- Never exposing internal mutable typed arrays directly across untrusted APIs.
- Validating data after crossing I/O boundaries; keeping write rights explicit per phase.

## 14. Double Buffering and Time-Stepped Updates

In simulations, rendering, image processing, and ECS, a powerful pattern uses two buffers:

~~~text
time step t:
  read current[]               (unchanging snapshot)
  write next[]                 (partitioned by worker)

join / barrier

time step t+1:
  swap(current, next)          (no mutation while readers use data)
~~~

### 14.1. Why Not Update In-Place?

If computing `nextPosition[i]` depends on `position[j]` from another row, updating `position[i]` directly allows other workers to read new values earlier than intended. A phase-immutable `current` buffer solves this by separating **before** and **after** states.

### 14.2. Swapping Is Also a Synchronization Boundary

Never swap while any worker is still writing `next` or while a reader holds an unmanaged reference. The coordinator needs a barrier/join and a unified publication mechanism. In systems with long-lived readers, versioned snapshot buffers can be safer than swapping and immediately overwriting the old region.

### 14.3. Trade-offs

- **Benefits:** preserves deterministic results, prevents write–read races across phases, favors batching/SIMD.
- **Costs:** requires at least one extra large buffer, increasing write bandwidth and memory footprint.
- **Variants:** double-buffer only columns with dependencies while referencing unchanged columns readonly; use chunk-level copy-on-write or version swaps if the contract allows.

Do not apply double buffering mechanically to every task. An in-place update over independent elements with clear ownership can be both safe and more memory-efficient.

## 15. Task-Local Scratch, Memory Pools, and Allocation Cost

In a kernel processing millions of elements, allocating a temporary array per element can cause severe overhead/GC pressure. One approach gives each worker a private **scratch buffer** reused across its entire partition:

~~~text
Worker 0:
  scratch0[fixed capacity]
  process many rows
  write output partition 0

Worker 1:
  scratch1[fixed capacity]
  process many rows
  write output partition 1
~~~

### 15.1. What Belongs in the Scratch Contract?

- Each worker owns its buffer and never writes to another worker's scratch.
- Never return views pointing into scratch if scratch can be reused.
- Reset necessary state before the next task; avoid reading leftover values.
- Cap scratch byte capacity; prevent a faulty task from growing buffers unboundedly.
- If a pool hands a buffer to another worker, transfer ownership **only after the prior worker finishes** and retains no aliases.

A pool can cut allocations, though allocating/reclaiming from a shared pool itself requires synchronization. Many pools mitigate contention using thread-local free-lists or batched reclamation.

### 15.2. NUMA and Memory Placement

On multi-NUMA-node machines, a CPU accessing local memory is generally faster than accessing memory on another node. If one thread allocates/initializes the whole buffer on one node while workers on other nodes continuously read/write it, performance can suffer.

Considerations:

- Partition output by NUMA node and let workers initialize the segments they own.
- Use appropriate thread affinity when workloads are large and the runtime supports it.
- Measure local/remote memory access instead of watching CPU utilization alone.
- Do not replicate a huge snapshot onto every NUMA node blindly hoping for speedup; replication carries memory and version-sync costs.

Optimize for NUMA only when profiling confirms it is a meaningful bottleneck.

## 16. Load Balancing: Separating Ownership from Scheduling Order

Equal **row counts** do not mean equal **execution time**. If some rows contain long lists or heavy logic, the worker assigned that range can take far longer.

~~~text
Static partition:
  Task A  [100 light rows] -> 1 ms
  Task B  [100 heavy rows] -> 90 ms
  Task C  [100 light rows] -> 1 ms

Total time is dictated by Task B.
~~~

One solution is creating **more chunks than workers**, pushing them to a queue, and letting idle workers pull the next chunk. Still, you need **one owner per chunk** and non-overlapping write regions.

### 16.1. When Can Work Stealing Be Safe?

Work stealing means an idle worker claims unstarted work from another queue. It is safe when:

- Tasks have **unique IDs** and only one worker holds ownership at a time.
- A task's output partition is predetermined or privately owned by the task.
- Workers never share another worker's scratch.
- On retry, task results cannot be committed twice.
- The coordinator tracks finished tasks so nothing is published missing segments.

Each task should carry minimal metadata like `jobId`, `snapshotVersion`, `chunkId`, `begin`, and `end`. Never let workers compute write offsets from an unsynchronized mutable global variable.

### 16.2. Scheduling Overhead Can Outweigh Benefits

If each chunk takes only a few microseconds, queue/lock/wakeup overhead can exceed the computation itself. For fast kernels, try larger chunks or static partitioning. For heavy, skewed tasks, dynamic scheduling can pay off.

**Measure total job duration**, not just how busy workers look.

## 17. When Must Locks or Atomics Be Used?

The shared-read / private-write model reduces synchronization **inside hot loops**, but does not eliminate mandatory synchronization points:

| Situation | Common strategy | Notes |
|---|---|---|
| Many workers reading a snapshot | No per-element locks if snapshot is stable | Lifetime and publication still need protection |
| Each worker writing its own range | No per-element locks | Guarantee non-overlap and no resizing |
| Workers incrementing a global progress counter | `atomic` or periodic aggregation | Progress is typically a metric, not authoritative state |
| Many workers updating a shared map | Mutex, sharding, key ownership, or thread-local map + merge | Choose based on contention |
| Bounded work queue | Mutex/condition variable or concurrent queue | Define shutdown/backpressure |
| Hot-reloaded configuration source | New snapshot + synchronized publish | Readers never observe half-updated config |
| Readers reading data mutated by writers | Locks, snapshot/version, RCU, or similar protocol | Must preserve consistency |
| Database writes on the same key | Transaction/CAS/unique constraint | In-RAM sync does not replace DB constraints |

### 17.1. Mutexes, Atomics, and Message Passing Solve Different Problems

- **Mutexes** guard a state region along with its invariants; straightforward when multiple fields must change together.
- **Atomics** suit small supported operations with properly designed memory ordering.
- **Message passing** routes update requests to a worker **that owns the state**, avoiding concurrent direct writes to the same structure.
- **Snapshot versioning** lets readers hold a stable state while writers build a new version.

Choose mechanisms based on the invariants to protect. Avoid making individual fields atomic if multi-field consistency is required.

## 18. Durable Writes and System-Wide Idempotency

Partitioning output in RAM only protects correctness during the compute phase. Persisting results to a database or emitting events introduces other challenges:

~~~text
Compute tasks
  -> outputs per chunk
  -> coordinator validates all chunks
  -> database transaction / conditional upsert
  -> checkpoint or published snapshot
  -> optional outbox events
~~~

If a worker crashes after writing half a page to a database before updating its checkpoint, retries can double-write. Options:

- **Write in the same transaction:** commit results and checkpoint/marker together.
- **Idempotent upsert:** identical `(jobId, chunkId, rowKey, inputVersion)` does not multiply domain side effects.
- **Staging + manifest:** write separate result chunks and publish the manifest only when the entire job completes.
- **Outbox/inbox:** when messaging downstream systems, persist event intent in the same transaction and deduplicate on consumers by event ID.

### 18.1. "One Owner in RAM" Does Not Automatically Yield Exactly-Once

A chunk may be computed once yet retried multiple times on write timeout. A row can be updated by two jobs from different versions. Distinguish:

1. **Compute ownership:** which worker writes which memory region.
2. **Write idempotency:** does replaying an intent repeat business effects?
3. **Conditional update:** can a result from an older input version overwrite a newer one?
4. **Publication:** which snapshot can downstream consumers see and when?

Every layer requires an explicit contract. Sound designs never assume networks, brokers, or databases execute everything exactly once.

## 19. Performance: How Much Faster Can It Get?

If a kernel is fully parallelizable, we hope more cores process more elements per second. Total time is still governed by:

- Task creation/scheduling, join waiting, and synchronization costs.
- Shared memory bandwidth across cores.
- Cache misses, false sharing, TLB/NUMA effects, and allocation costs.
- Sequential phases like data loading, parsing, merging, and writing.
- Load skew and the count of independent chunks.

### 19.1. Amdahl's Law

With parallelizable fraction `p` and `K` ideal workers:

\[
S(K) \leq \frac{1}{(1-p)+p/K}.
\]

If 80% of runtime is parallelizable with 4 ideal workers:

\[
S(4) \leq \frac{1}{0.2+0.8/4}=2.5.
\]

This is an **illustrative ideal upper bound**, ignoring contention, scheduling, memory, and I/O. Never treat "4 workers" as "always 4x faster."

### 19.2. Bandwidth Saturation

A simple kernel reading two arrays and writing one can become **memory-bandwidth-bound**. Adding cores raises throughput until the memory controller/DRAM approaches saturation; beyond that, extra workers may not help and can even increase contention.

Pointer-chasing workloads can be **latency-bound** rather than bandwidth-bound. Issuing independent queries across workers can increase memory-level parallelism, though too many workers can degrade cache/TLB and scheduler behavior.

### 19.3. Approximate Cost Model

\[
T_{\mathrm{parallel}}
\approx
T_{\mathrm{setup}}
+ \max_w(T_{\mathrm{task},w})
+ T_{\mathrm{join}}
+ T_{\mathrm{merge}}
+ T_{\mathrm{publish}}.
\]

In overlapped pipelines, end-to-end wall time can differ from a simple sequential sum. Use this expression to **form measurement hypotheses**, not as an exact guarantee.

Notably, `max_w(T_task,w)` shows **the slowest worker** can dictate when the entire batch finishes. Improving load balance sometimes beats adding cores.

## 20. Benchmarking on the Same Workload Before Choosing Worker Counts

A fair benchmark suite compares:

1. **Sequential scalar** on the exact same input data.
2. **Single worker** using the parallel code path to measure framework overhead.
3. **2/4/8/... workers** matching physical cores and SMT on the machine.
4. Multiple sizes `N`: tiny, cache-fitting, exceeding LLC, and exceeding DRAM working sets.
5. Partitioning schemes: static ranges, fixed-size chunks, dynamic task queues.
6. Where applicable, cache-friendly AoS/SoA or batched SIMD comparing **identical outputs**.

| Metric | Meaning |
|---|---|
| `elapsed_ms` (whole job) | Actual time the user waits |
| `rows_per_second` | Useful throughput |
| `worker_compute_ms` | Compute duration on each worker |
| `max/min_worker_time` | Load imbalance |
| `queue_wait_ms` | Time spent waiting to claim work |
| `join_ms` / `merge_ms` | Coordination overhead |
| `peak_memory_bytes` | Input + output + scratch + temporary buffers |
| `cache_miss / bandwidth` | Evidence of locality/bandwidth limits via profiler |
| `NUMA_local/remote` | Ratio of memory accesses across nodes |
| `correctness_status` | Outputs must be verified before evaluating speedup |

### 20.1. An Unpopulated Results Table

| Variant | Median (ms) | Throughput (rows/s) | Peak RAM | PASS correctness? |
|---|---:|---:|---:|---|
| Sequential | Measure on machine | Measure on machine | Measure on machine | Test |
| 1 worker | Measure on machine | Measure on machine | Measure on machine | Test |
| 2 workers | Measure on machine | Measure on machine | Measure on machine | Test |
| 4 workers | Measure on machine | Measure on machine | Measure on machine | Test |
| 8 workers | Measure on machine | Measure on machine | Measure on machine | Test |

Never fabricate benchmark numbers. Record CPU/NUMA topology, RAM, OS, compiler, flags, dataset, seed, iterations, and batch size.

### 20.2. Common Benchmarking Mistakes

- **Measuring only the kernel:** ignoring thread creation, input copying, merging, and writes, then claiming end-to-end speedup.
- **Not resetting data:** later runs execute on outputs of earlier runs, altering workload behavior.
- **Measuring only once:** noise from turbo boost, thermals, background load, or cold caches.
- **Using all cores by default:** if bandwidth saturates early, extra workers only increase contention.
- **Skipping output validation:** a broken parallel run skipping partitions looks "fast" because it did less work.
- **Using CPU time instead of wall-clock time:** total CPU time across workers can grow while job wall time shrinks; these answer different questions.
- **Tasks too small:** scheduling overhead exceeds computation.
- **Ignoring allocation/GC costs:** especially when allocating temporary outputs or cloning inputs per worker.

Run repeated iterations with warm-ups, alternate configuration order, and report medians/p95 where meaningful.

## 21. Testing Correctness, Concurrency, and Failure Modes

An ownership-based design still needs data and boundary testing.

### 21.1. Partition Testing

For `N=0,1,2,3,7,1001` and `K=1,2,3,4,8`:

- Every index in `[0,N)` is assigned exactly once.
- No two partitions overlap.
- No index lies out of range.
- When `K > N`, active worker count does not exceed row count if required by policy.

### 21.2. Comparing Against a Sequential Reference

Verify both `rows[i]` and merged partial aggregates. Do not rely solely on a checksum that stays equal if two rows swap. Use domain-appropriate tolerances for floating point; check exact equality for non-overflowing integers.

### 21.3. Testing Ownership Violations

Write intentional failure tests in test environments:

- Have two workers write the same `output[i]` and run a race detector to observe it.
- Have one worker `resize` a vector while another accesses it (never in production).
- Have a writer mutate an input while readers read it without synchronization.
- Use a view/alias pointing to a freed or transferred buffer.

Tools like ThreadSanitizer can catch some C/C++ data races on supported platforms, though "no warnings" never proves absolute safety. Combine ownership modeling, integration tests, and code review.

### 21.4. Task Cancellation and Crashes

Simulate a worker failing at 50% of partitions:

1. Never publish output while any partition remains unfinished.
2. Wait for or cancel remaining workers before freeing input/scratch.
3. Mark the failed chunk with an error code and input version.
4. Retry a chunk only if writes are idempotent.
5. After all chunks succeed, verify checksums/counts before publishing the snapshot/version.

### 21.5. Edge-Case Testing

- Empty input, all inactive rows, all active rows.
- Last element of one chunk and first element of the next.
- Every worker processing a different row count.
- Uneven task costs; one worker significantly heavier.
- Null/malformed values from untrusted sources.
- Stale indices when entities are deleted or compacted between phases.
- Changing worker count does not change outputs under the contract.
- NaN/infinity/overflow as permitted or rejected by arithmetic rules.

## 22. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Passing one vector to threads and all call `push_back` | Concurrent metadata mutation/reallocation, data race | Pre-size and split ranges or use separate buffers |
| Sharing a single `sum += value` | Lost updates / data race | Local partials then merge; or atomic if appropriate |
| Adding `const` in only one place | Another alias still mutates the same buffer | Ownership and lifetime contract across all memory |
| Confusing `Readonly<T>` with runtime immutability | Objects/typed arrays remain writable | Clone/transfer, encapsulate, version snapshots |
| Two workers overlap by one element | Concurrent writes to same index | Use `[begin,end)` and test partitions |
| Treating `vector<bool>` like independent byte slots | Multiple bits can share a machine word | Use byte/word per element or proper synchronization |
| Reading output before `join` | Sees incomplete rows | Join/barrier before publishing |
| Writer mutates input while readers scan | Data race or mixed old/new snapshot | Publish new snapshot; never mutate live read version |
| Worker holds pointer to freed buffer | Use-after-free | Enforce lifetime, ownership, and cancellation |
| Writing to the same cache line and watching speed only | False sharing hurts scaling | Task-local accumulation, profile, pad if justified |
| Treating atomic counters as multi-field transactions | Invariant races remain | Mutex / CAS transaction / snapshot |
| Splitting by event index when events share a key | Multiple workers write the same aggregate | Key ownership or local reduction |
| Publishing after partial chunks | Downstream sees missing data | Staging + validate + commit manifest/version |
| Retrying DB-writing tasks without idempotency | Duplicate side effects | Conditional upsert / dedup marker / checkpoint |
| Double buffering but swapping before barrier | Reader sees unfinished data | Join/barrier before publish |
| Too many workers | Overhead, NUMA, and bandwidth contention | Benchmark from 1 worker upward |
| Equal row counts with skewed per-row cost | Slowest worker stretches job | Bounded chunks, ownership-safe work stealing |
| Claiming app speedup from microbenchmarks | Ignores I/O, copies, merge, publish | Benchmark end-to-end on full workload |
| Assuming clean race detector runs mean total safety | Rare schedules/logic bugs can remain | Review design, memory model, and stress test |

## 23. Data-Oriented Concurrent Design Workflow

**Step 1 — Write the data contract.** Schema, IDs, valid values, uniqueness, and which versions are read/published?

**Step 2 — Classify every memory region.** Shared readonly, task-local scratch, output partitions, and shared mutable coordination.

**Step 3 — Draw an ownership diagram.** For every buffer/field, specify who reads, who writes, and when ownership can transfer.

**Step 4 — Identify cross-element dependencies.** Independent map, or reduction/scan/gather/scatter? Do rows read neighbors? Can we double-buffer?

**Step 5 — Choose partitioning.** By rows, chunks, keys, or components; prove zero overlap and zero gaps.

**Step 6 — Write a correct sequential baseline.** Use as reference and specify edge behaviors: null, zero, overflow, ordering, and errors.

**Step 7 — Implement local writes.** Pre-allocate output; workers write only assigned regions; store partial aggregates separately.

**Step 8 — Design join/merge/publish.** Prevent readers from observing unfinished outputs; handle failures and cancellation.

**Step 9 — Protect genuinely shared state.** Queues, checkpoints, hot-reloaded config, or global metadata need proper mutexes/atomics/message passing.

**Step 10 — Measure and optimize.** Compare one thread vs multiple; measure false sharing, bandwidth, NUMA, load balance, peak memory, and end-to-end time.

**Step 11 — Test hard cases.** Empty partitions, task failures, retries after commit, stale input versions, large datasets, and floating-point results.

## 24. Practice Exercises

### Exercise A — Identifying Owners

A job reads 1 million records and produces `scores[]`, `statuses[]`, and a course-wide total score. List which buffers should be shared readonly, which outputs can be range-partitioned, and which variables must be task-local partials. Explain when the coordinator may read/write each buffer.

**Success criteria:** no two workers write the same element; results merge after join and no half-finished snapshot is published.

### Exercise B — Range Splitting Without Gaps

Given `N=17` and `K=4`, compute four partitions using `base=floor(N/K)`, `remainder=N%K`, assigning one extra element to the first workers. Label which indices belong to which worker.

**Hint:** lengths are 5, 4, 4, 4; ranges `[0,5)`, `[5,9)`, `[9,13)`, `[13,17)`.

**Success criteria:** all 17 indices covered, zero overlaps, all intervals half-open.

### Exercise C — Data Races vs. False Sharing

Have two workers increment `globalSum`, then replace it with `partials[0]` and `partials[1]`. Explain which fix protects correctness and which avoids false sharing. Measure with and without task-local accumulation.

**Success criteria:** distinguish a race on one variable from cache-line bouncing across two variables; never claim padding replaces synchronization.

### Exercise D — Old Snapshot vs. New Snapshot

A worker computes `NextPosition` from `Position_v7` and `Velocity_v7` while a reader renders positions. Design double buffering and a barrier so the reader never sees mixed v7/v8 state. Include what happens if the writer fails mid-way.

**Success criteria:** v7 remains intact for active readers; v8 is published only when all output is complete and valid.

### Exercise E — Batched Aggregation

Three workers process 10, 20, and 70 learners respectively, producing partials `(sum,count)`. Compute the correct global average; explain why an unweighted average of the three averages can be wrong.

**Success criteria:** merge `sum` and `count` first, then divide, handling `count=0` per contract.

### Exercise F — Failure After Commit

A worker writes partition 5 to the database and then times out before sending its acknowledgment. The coordinator retries partition 5. Design a `(jobId, inputVersion, partitionId)` key along with an upsert/checkpoint policy to avoid duplicate business effects.

**Success criteria:** specify transaction boundaries and idempotency; never assume timeout means uncommitted.

### Exercise G — Key Ownership and Skew

One million events are split evenly across four workers by position, but 50% of events belong to one `learnerId`. Explain why index splitting still creates contention when updating total scores. Propose per-key ownership or local partials plus merge.

**Success criteria:** distinguish balancing row counts, balancing time, and write ownership; address hot-key handling.

### Exercise H — Worker-Count Benchmark

For a progress-calculation kernel over 10 million rows, benchmark 1, 2, 4, and 8 workers. Record median wall-clock time, throughput, peak memory, core busy ratio, and cache/bandwidth if available. Test small and large chunks.

**Success criteria:** every configuration uses the same snapshot and produces identical outputs; clearly report when speedup stalls due to scheduling overhead or saturated memory bandwidth.

## 25. Self-Assessment Checklist

- [ ] Distinguish shared readonly, task-local scratch, disjoint output, and shared mutable coordination.
- [ ] Do not treat `const`, `readonly`, or `Object.freeze()` as automatic synchronization.
- [ ] Understand how mutable aliases break snapshot immutability.
- [ ] Maintain a diagram of readers/writers and lifetimes for every buffer.
- [ ] Each worker owns an explicit, non-overlapping range/key/chunk.
- [ ] `[begin,end)` partitions cover all data without out-of-bounds reads.
- [ ] Never resize/reallocate a vector while workers write to its elements.
- [ ] Read outputs only after the appropriate worker join/barrier.
- [ ] Use partial results and proper merges instead of an unsynchronized global sum.
- [ ] Understand data races, race conditions, true sharing, and false sharing.
- [ ] Recognize neighbor-dependent inputs and the need for double buffering/halos.
- [ ] Know when mutexes, atomics, message passing, or transactions are needed.
- [ ] New snapshots are built, validated, and published cleanly at boundaries.
- [ ] Lifetimes of input/output/scratch extend beyond worker completion.
- [ ] Failed or cancelled tasks never cause incomplete results to be published.
- [ ] Durable retries have idempotency/conditional updates and proper checkpoints.
- [ ] Worker count, chunk size, NUMA, and queues are chosen from measurements.
- [ ] Tests compare against a sequential reference plus failure/contention cases.
- [ ] Distinguish kernel speed from end-to-end throughput and memory bandwidth costs.

## Conclusion

A core principle of data-oriented concurrency is **sharing stable data for reading and isolating write ownership per task**. Workers can read a shared snapshot without per-element locks while writing to private partitions or private scratch buffers. After joining, the coordinator validates, merges, and publishes the result with an explicit version.

This principle reduces data races and contention, yet **does not remove the need for synchronization** when updating shared coordination state, switching versions, managing queues, or writing to databases. Achieving both correctness and speed requires clear ownership contracts, lifetimes, publication ordering, recovery mechanisms, and representative benchmarks. Start with a correct sequential implementation, prove non-overlapping partitions, and only then scale workers, columnar layouts, chunking, and SIMD based on real measurements.
