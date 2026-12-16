# How Data Partitioning Differs from Simply Adding More Threads

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **data partitioning** from **thread-level parallelism**, and explain why neither replaces the other.
- Select partition boundaries by **index range**, **business key**, **shard**, **spatial region**, or **component group** based on access patterns.
- Establish **data ownership**, read/write scopes, ordering requirements, and synchronization points to prevent data races, lost updates, and inconsistent reads.
- Understand costs of locks, memory contention, false sharing, NUMA, memory bandwidth, scheduling, and skewed partitions.
- Design array processing over non-overlapping ranges using **Java 17 `ForkJoinPool`**, comparing against a sequential version.
- Know when ordered key partitioning is needed instead of array-index slicing, and when an algorithm needs **halo/border data** or an aggregation phase.
- Connect these concepts to **Data-Oriented Programming**, SoA, ECS, chunks, SIMD, and batch processing without conflating optimization strategies.
- Plan concurrency testing and end-to-end benchmarks before concluding that adding threads or changing layouts pays off.

This lesson belongs to the **Concurrent Processing** chapter of **DATA_ORIENTED_PROGRAMMING**. The module centers on data-first thinking: explicit contracts, controlled mutation boundaries, separating processing from data models, and optimizing for locality, ECS, batching, and SIMD. In concurrent processing, one question is paramount: **who owns which data at what time?** Without answering that, simply spawning more threads can make a system slower or corrupt data.

## 1. An Example: Eight Threads Can Still Be Slower Than One

Suppose a service updates state for one million entities. Version one uses a single loop:

~~~text
for entity in all_entities:
    update(entity)
~~~

The team switches to eight threads calling **update** concurrently on a shared list. Immediately, problems appear:

- Two threads can grab **the same entity**, causing overwrites or lost updates.
- Every step has to lock the whole list or shared object, making threads **wait on each other**.
- Objects are scattered across the heap; CPUs stall on **cache misses**.
- Threads read unused fields together, causing **memory-bandwidth contention**.
- Threads create tiny tasks, burning time on queues, scheduling, and synchronization.
- One cluster of entities holds heavy work, leaving other threads waiting idle after finishing early.

Thus, **adding threads only adds actors trying to perform work**. It does not decide which actor reads or writes which slice of the dataset, does not improve locality, and does not lower synchronization overhead.

Instead of starting from thread count, data-first design asks:

1. Can the dataset be split into **non-overlapping parts**?
2. Does processing one item depend on data in another part?
3. Can **one actor own write access** to each part during a phase?
4. Can data be laid out contiguously or grouped by the fields a system actually uses?
5. Once parts finish, how are results **merged and published**?

Only after answering these clearly do you have a sound basis for choosing one, four, eight, or more threads.

## 2. Precise Definitions of Both Concepts

### 2.1. Data Partitioning

**Data partitioning** splits a logical dataset into regions with clearly defined boundaries. Example:

~~~text
Dataset D with 12 elements:

D = [0 1 2 3 4 5 6 7 8 9 10 11]

P0 = [0 1 2 3]
P1 = [4 5 6 7]
P2 = [8 9 10 11]
~~~

For element-independent operations, we typically want:

\[
D=P_0\cup P_1\cup\cdots\cup P_{k-1},
\]

with **non-overlapping** parts:

\[
P_i\cap P_j=\varnothing\quad\text{when }i\ne j.
\]

This is the set model for primary element ownership. In algorithms needing neighbor values, **read** regions may overlap across parts; what must stay controlled are **write regions** and consistency of read data.

Partitioning is a decision about **data and scope of responsibility**. It remains meaningful even if the program executes on a single thread.

### 2.2. Adding More Threads

**Thread-level parallelism** uses multiple threads capable of progressing work. Depending on runtime and OS, threads may run across multiple cores or time-slice on one core.

~~~text
One dataset D
        |
  many threads call update(...)
        |
  Thread 1, Thread 2, Thread 3, ...
~~~

Without work-splitting rules, threads compete for the same locks, queues, cache lines, and memory controllers.

**Many threads do not mean many independent data regions.** A program can run 32 threads while all wait on one mutex; performance can easily drop below single-threaded execution due to overhead.

### 2.3. Four Axes to Keep Separate

| Design axis | Core question | Example |
|---|---|---|
| **Data partition** | Which data domain belongs where? | Entity IDs A–M, N–Z; hash by account ID |
| **Task/chunk** | How much data goes into one unit of work? | Process 8,192 elements at a time |
| **Worker/thread** | Who executes tasks and how many actors exist? | `ForkJoinPool` with 4 workers |
| **Physical layout** | Where do bytes live and how are they read? | SoA, AoS, contiguous chunks, NUMA node |

One partition may be processed by multiple tasks **if the contract permits**. One worker may process many partitions over time. One task may run under different worker counts without altering the data contract.

### 2.4. Direct Comparison

| Question | Only adding threads | Intentional data partitioning |
|---|---|---|
| Who may write element `i`? | May be unclear | Defined by partition/phase |
| Could two tasks overwrite each other? | Must be checked/guarded at runtime | Prevented structurally by disjoint write bounds |
| Preserves per-key ordering? | Not guaranteed | Routes all events for a key to the same domain |
| Memory locality? | Not improved automatically | Data can match access patterns |
| Load balance? | More workers may just contend harder | Can size chunks/schedule by work cost |
| Works single-threaded? | Not the point | Yes; partitions remain useful |
| Speed guaranteed to rise? | No | Also no; must be measured |

**Initial takeaway:** partitioning defines **how data and ownership are divided**; thread count defines **execution capacity**. Safe, fast parallelism connects both through an explicit schedule.

## 3. Data Ownership Matters More Than Spawning Threads

Suppose element **x[i]** updates from velocity **v[i]**:

\[
x_i'=x_i+v_i\Delta t.
\]

If each index `i` is assigned to exactly one writer task in a phase, tasks can update non-overlapping ranges without per-element locks.

~~~text
                   Array x
       +-------------+-------------+-------------+
       |    P0       |    P1       |    P2       |
       +-------------+-------------+-------------+
          Worker A      Worker B      Worker C
          write [0,4)   write [4,8)   write [8,12)

Velocity array is read-only during this phase.
~~~

Conditions for safety:

1. **Non-overlapping write regions** across concurrent tasks.
2. **Read data** is not mutated out-of-contract by another thread during reads.
3. All tasks agree on **element counts, order, and ID → index mappings**.
4. Consumers read results only after an appropriate **publication/happens-before** point.
5. Structural changes (adds/deletes/sorts) never run concurrently to invalidate index ranges.

No per-element mutex is needed when ownership guarantees Task A mutates `[0,4)` and Task B mutates `[4,8)`. Yet if both also mutate **sharedTotal**, disjoint `x` ranges do not eliminate the data race on that shared total.

### 3.1. Read Partitioning Differs from Write Partitioning

Reads can view the same immutable data simultaneously without exclusive ownership. For instance, multiple workers can share a configuration table:

~~~text
Shared immutable configuration
       /        |        \
 Worker A   Worker B   Worker C
~~~

Partitioning is critical specifically for **writes**. For read-only data, you can split work by operation and let reads overlap freely once publication guarantees stable contents.

### 3.2. Single-Writer Per Element Does Not Guarantee Safe Readers

If Task A updates `[0,4)` while the UI scans all of `x` concurrently, the UI can observe half old state and half new state. Zero data races among **writers** does not mean readers see a consistent snapshot.

Solutions based on requirements:

- **Phase barrier:** wait for the entire write phase to finish before reading.
- **Double buffering:** read the old version, write the new buffer, publish upon completion.
- **Snapshot/versioning:** build a consistent versioned snapshot with managed lifetime.
- **Explicit synchronization:** locks, message passing, or atomics matching the contract.

This links straight to DOP: in-place mutation can make sense **inside an owned region**, while external readers only observe contract-valid snapshots.

## 4. Common Data Partitioning Strategies

### 4.1. Contiguous Range Partitioning

~~~text
Index 0 ....................................... N-1
      | P0 | P1 | P2 | P3 |
~~~

Best suited when:

- Elements are stored contiguously.
- Each element requires similar work.
- Processing does not jump randomly across unrelated sections.
- Work splits cleanly into **[begin,end)** intervals running the same kernel.

Benefits: minimal metadata, easy non-overlapping write guarantees, cache- and batch-friendly.

Risks: if per-element cost varies, equal-length ranges finish at different times. If neighbors are needed, boundary read regions must be designed.

### 4.2. Key Partitioning

Example: **(tenant_id, account_id)** as the ordering domain key. Events for the same account route to one partition/queue, while other accounts execute concurrently.

~~~text
Events
   |
   +--> key=A --> Partition 0 --> ordered queue
   +--> key=B --> Partition 1 --> ordered queue
   +--> key=C --> Partition 0 --> ordered queue
~~~

Best suited when:

- A key's state must update sequentially.
- Per-key event ordering must hold.
- Each key owns indexed state or resources.

Drawbacks: hot keys can overload one partition. **Routing all events of a key to one partition does not automatically ensure order** if multiple workers pull from that partition concurrently; you need an ordered queue, sequential ownership, or sequence/version checks.

### 4.3. Hash Partitioning

Mapping keys into `P` partitions:

\[
p=\operatorname{floorMod}(h(\text{key}),P).
\]

With a stable hash and fixed `P`, identical keys route to the same partition. Specify key encoding and hash algorithm explicitly whenever multiple services must compute identical routes.

Changing `P` from 8 to 9 remaps many keys. If order matters, design **key handoff, routing versions, and checkpoints** for rebalancing. Hash partitioning alone does not solve access control, deduplication, or multi-key transactions.

### 4.4. Time or Storage-Shard Partitioning

In log analytics:

~~~text
2026-12-10 → day 10 data
2026-12-11 → day 11 data
2026-12-12 → day 12 data
~~~

Time partitioning streamlines range scans and retention pruning, though multi-day queries still scan multiple partitions and merge.

In sharded storage, grouping operations per shard reduces cross-shard traffic, yet does not make cross-shard transactions atomic.

### 4.5. Spatial Partitioning

Physics simulations or maps can divide space into grid cells:

~~~text
 +-------+-------+-------+
 | Cell0 | Cell1 | Cell2 |
 +-------+-------+-------+
 | Cell3 | Cell4 | Cell5 |
 +-------+-------+-------+
~~~

Entities inside the same cell interact frequently. Co-locating them cuts remote lookups. However, algorithms checking neighbors in adjacent cells must handle **boundaries/halos** to avoid reading torn state.

### 4.6. Component or Archetype Partitioning in ECS

In **Entity-Component-System (ECS)**, a `MovementSystem` needs only entities possessing `Position` and `Velocity`. Data can be partitioned into matching component chunks:

~~~text
Archetype Position + Velocity
    |
    +--> Chunk 0: Position[] + Velocity[]
    +--> Chunk 1: Position[] + Velocity[]

Archetype Position + Velocity + Health
    |
    +--> Chunk 2: Position[] + Velocity[] + Health[]
~~~

Component-set partitioning skips irrelevant data, boosts locality, and avoids per-entity lookups. Conversely, adding/removing components moves entities across archetypes/chunks and requires updating mappings.

### 4.7. Boundary Selection Table

| Strategy | Optimizes for | Invariants to maintain |
|---|---|---|
| Contiguous range | Numeric array scans, uniform work | Non-overlapping writes, valid index bounds |
| Key/hash | Per-entity/account state and order | Stable routing, per-key order, hot-key handling |
| Time | Historical scans, retention | Cross-range queries and late data |
| Storage shard | Co-located data access | Cross-shard transactions/indices |
| Spatial tile | Neighbor queries, simulation | Halos/boundaries and entity migration |
| ECS archetype/chunk | Systems reading uniform components | ID mappings, archetype moves, per-system write rights |

Never partition on "whatever key happens to be handy" without checking whether it matches **dependency boundaries and ownership**.

## 5. Java 17 Example: Processing an Array Over Disjoint Ranges

We use **`ForkJoinPool`** to perform the update across slices. The example uses zero external dependencies and runs on Java 17.

**Contract:**

- Arrays **position** and **velocity** have identical lengths, with index `i` belonging to the same entity.
- **deltaTime** is finite and non-negative.
- While tasks run, no external thread mutates `position` or `velocity`.
- Each task writes only to `position` elements within its owned **[begin,end)**.
- Results are read only after pool **`invoke`** returns.
- If a task throws, `position` is not assumed rolled back; use another strategy if all-or-nothing semantics are required.

### 5.1. Complete Code

File **`PartitionVsThreadsDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveAction;

public final class PartitionVsThreadsDemo {
    private static final int MIN_CHUNK_SIZE = 16_384;

    private static void validate(
        float[] position, float[] velocity, float deltaTime
    ) {
        if (position == null || velocity == null) {
            throw new IllegalArgumentException("Arrays must not be null");
        }
        if (position.length != velocity.length) {
            throw new IllegalArgumentException("Lengths do not match");
        }
        if (!Float.isFinite(deltaTime) || deltaTime < 0.0f) {
            throw new IllegalArgumentException("Invalid deltaTime");
        }
    }

    static void advanceScalar(
        float[] position, float[] velocity, float deltaTime
    ) {
        validate(position, velocity, deltaTime);
        for (int i = 0; i < position.length; ++i) {
            position[i] += velocity[i] * deltaTime;
        }
    }

    private static final class MoveRange extends RecursiveAction {
        private final float[] position;
        private final float[] velocity;
        private final float deltaTime;
        private final int begin;
        private final int end;

        MoveRange(
            float[] position, float[] velocity,
            float deltaTime, int begin, int end
        ) {
            this.position = position;
            this.velocity = velocity;
            this.deltaTime = deltaTime;
            this.begin = begin;
            this.end = end;
        }

        @Override
        protected void compute() {
            if (end - begin <= MIN_CHUNK_SIZE) {
                for (int i = begin; i < end; ++i) {
                    position[i] += velocity[i] * deltaTime;
                }
                return;
            }

            int middle = begin + (end - begin) / 2;
            invokeAll(
                new MoveRange(
                    position, velocity, deltaTime, begin, middle
                ),
                new MoveRange(
                    position, velocity, deltaTime, middle, end
                )
            );
        }
    }

    static void advancePartitioned(
        float[] position, float[] velocity,
        float deltaTime, int workers
    ) {
        validate(position, velocity, deltaTime);
        if (workers <= 0) {
            throw new IllegalArgumentException("workers must be positive");
        }

        ForkJoinPool pool = new ForkJoinPool(workers);
        try {
            pool.invoke(
                new MoveRange(
                    position, velocity,
                    deltaTime, 0, position.length
                )
            );
        } finally {
            pool.shutdown();
        }
    }

    public static void main(String[] args) {
        int n = 131_072;
        float[] position = new float[n];
        float[] velocity = new float[n];
        for (int i = 0; i < n; ++i) {
            position[i] = i % 100;
            velocity[i] = (i % 7) * 0.25f;
        }

        float[] expected = position.clone();
        float[] actual = position.clone();
        advanceScalar(expected, velocity, 0.5f);
        advancePartitioned(actual, velocity, 0.5f, 4);

        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError("Results differ");
        }
        System.out.println("Results match, N = " + n);
    }
}
~~~

Compile and run with JDK 17:

~~~text
javac PartitionVsThreadsDemo.java
java PartitionVsThreadsDemo
~~~

No external libraries or incubator modules are required. This program demonstrates **splitting write ownership**, not a benchmark claiming 4 workers beat 1 worker.

### 5.2. Why Do Ranges Never Overlap on Writes?

When a task owns **[begin,end)**, it splits into:

~~~text
              [begin, end)
                  |
         middle = begin + (end-begin)/2
                  |
       +----------+----------+
       |                     |
 [begin, middle)       [middle, end)
~~~

The two subranges share zero indices. Recursion continues until chunks are small enough. Therefore, within one valid invocation, each `x[i]` is written by at most one leaf task.

**Condition for validity:** no external caller runs another `advancePartitioned` concurrently on the same `position` array, mutates array structure, or updates positions from a third thread.

### 5.3. Why Is a Synchronization Point Still Needed?

**`ForkJoinPool.invoke`** returns once the root task completes; subtasks synchronize via **`invokeAll`**. On the success path, the caller may safely read results after `invoke` returns.

That is a synchronization boundary. If the caller hands the array to another reader before completion, separate publication and synchronization rules are required.

### 5.4. Why Not Create One Task per Element?

Every task carries allocation, queuing, and scheduling overhead. For a tiny multiply-add, spawning 131,072 tasks costs far more than the math itself. Here, each leaf processes up to **16,384** elements to amortize task overhead.

The threshold 16,384 is an **illustrative parameter**, not a universal optimum. Small arrays run better in a scalar loop, while heavier per-element compute can justify smaller chunks.

### 5.5. Should You Create a `ForkJoinPool` on Every Call?

The demo creates and shuts down a pool for clear lifecycle boundaries. In real services, repeatedly creating pools adds overhead. Reuse a managed pool at the service layer, provided resource limits, ownership, and shutdown lifecycles are clearly defined.

### 5.6. What If All-or-Nothing Is Required?

The code above **updates in-place**. If a task or record fails mid-run, part of `position` has already changed.

For observable all-or-nothing publication:

1. Keep **position** as a read-only input snapshot.
2. Allocate a separate **nextPosition**.
3. Let tasks write non-overlapping slices of `nextPosition`.
4. Wait for all tasks to finish and validate results.
5. Publish `nextPosition` through proper synchronization; on failure, discard the unpublished buffer.

This costs extra memory and write bandwidth, while shielding readers from half-updated states.

## 6. Index Partitioning vs. Key Partitioning

The Java demo works because elements are **index-independent**. Now consider an event stream updating account balances:

~~~text
Account A:
  seq 1: +100
  seq 2: -40
  seq 3: +20

Account B:
  seq 1: +50
  seq 2: -10
~~~

Splitting events by input array index lets two tasks apply A's events out of order. Partitioning by **`account_id`** fits better because domain invariants require sequential updates per account.

### 6.1. A Simple Key Router in Java

~~~java
import java.util.Objects;

static int partitionFor(
    String tenantId, String accountId, int partitionCount
) {
    if (partitionCount <= 0) {
        throw new IllegalArgumentException("partitionCount must be positive");
    }
    int hash = Objects.hash(tenantId, accountId);
    return Math.floorMod(hash, partitionCount);
}
~~~

Given two `String` keys and a fixed partition count, this yields repeatable routes under the same hash convention. This is only a **routing example**, not a cryptographic hash, authorization check, or collision-free guarantee.

For durable routing across services or languages, standardize the **hash algorithm, key encoding, field order, and routing version**. Changing `partitionCount` remaps many keys.

### 6.2. From Correct Routing to Ordered Execution

~~~text
Event A/seq=1 ──┐
Event A/seq=2 ──┼──> Partition 2 -> ordered queue -> one active owner
Event A/seq=3 ──┘

Event B/seq=1 ──────> Partition 0 -> independent owner
~~~

To preserve order:

- Route all events of the same key into an **ordered domain**.
- Never let a worker complete `seq=3` before `seq=2` if semantics forbid it.
- Use **expected sequence/version** to detect gaps or late arrivals.
- Retrying `seq=2` can block key A without blocking key B.

**Multiple workers pulling concurrently from one partition** can still scramble order without a protocol. Partition placement organizes data; execution ordering requires its own contract.

### 6.3. Cross-Key Dependencies

Transferring funds from A to B touches both accounts. If A and B live on different partitions, processing each partition independently does not make the transfer atomic.

You need transactions, a coordinator protocol, or compensating sagas depending on system requirements. **Key partitioning alone cannot enforce cross-key constraints.**

## 7. Static Partitioning vs. Dynamic Work Distribution

### 7.1. Static Partitioning

Divide into `P` fixed slices, one per worker:

~~~text
Worker 0 -> [0, 25000)
Worker 1 -> [25000, 50000)
Worker 2 -> [50000, 75000)
Worker 3 -> [75000, 100000)
~~~

Pros: simple, low scheduling cost, predictable ownership. Works well when per-element cost is uniform.

Cons: a slice with heavy items becomes a **straggler**; other workers finish early and wait.

### 7.2. Dynamic Scheduling and Work Stealing

Split into many chunks and let idle workers take the next chunk:

~~~text
Chunks: C0 C1 C2 C3 C4 C5 C6 C7 ...
           |
       task queue
        /  |  \
       W0  W1  W2
~~~

This balances variable chunk costs better, at the expense of queue overhead and managing **chunk ownership**.

**Work stealing** lets an idle worker take tasks from another worker's queue. It suits independent tasks, yet requires care when tasks carry per-key state/sequences that cannot migrate mid-flight without handoff.

### 7.3. Partitions Are Not Tasks

One **logical partition** can split into many tasks over time. All events for Account A belong to partition P, yet only one task runs for A at a time; the next task picks up from the committed sequence.

Conversely, one worker can serve thousands of small partitions sequentially. Partition count need not match thread count. Forcing 1 partition = 1 thread can spawn too many threads or waste resources.

### 7.4. Granularity and Scheduling Overhead

Let `c` be the fixed cost per task and `t` be useful work per element. With one task per element, overhead scales with `N × c`.

With `B` elements per task, task count drops to roughly `N/B`, shrinking overhead proportionally. Yet overly large `B` hurts load balance and can exceed cache capacity.

Choose chunk sizes based on **compute time, byte footprint, cache size, and scheduling cost**, not just worker count.

## 8. Adding Threads Cannot Bypass Algorithmic Limits

### 8.1. Amdahl's Law

If fraction `s` of work is strictly sequential while `1−s` parallelizes ideally across `P` workers, the simple model bounds speedup by:

\[
S(P)\leq \frac{1}{s+\frac{1-s}{P}}.
\]

For example, with 20% sequential work:

\[
S(8)\leq\frac{1}{0.2+\frac{0.8}{8}}
       =\frac{1}{0.3}\approx 3.33.
\]

Even with eight workers, the theoretical ceiling here is **3.33x**, before counting task creation, locks, cache misses, data transfer, and synchronization.

**Note:** this models fixed-size workloads. When workloads scale with workers or algorithms change, different models apply. Never use Amdahl's Law to predict exact service throughput.

### 8.2. Memory Bandwidth Also Caps Throughput

Suppose each element reads 8 bytes and writes 4 bytes logically. Across `N` elements, minimum logical traffic is:

\[
12N\text{ bytes}
\]

ignoring cache reuse, metadata, and write-allocation. For 10 million elements, that is roughly **120 MB** of logical data traffic.

Once a few workers saturate available RAM bandwidth, adding more workers will not raise throughput proportionally and may worsen cache contention and latency.

**SIMD** processes multiple lanes per core; **multithreading** runs tasks concurrently; **partitioning** defines how data is split. None of the three breaks through memory bandwidth ceilings simply by switching execution models.

### 8.3. CPU-Bound vs. I/O-Bound

A **CPU-bound** task benefits from more cores when work is independent and free of other bottlenecks.

An **I/O-bound** task spends time waiting on network or disk; increasing concurrency hides latency up to connection pools, quotas, downstream limits, and backpressure.

In Java, threads waiting on I/O do not necessarily require contiguous array partitioning, yet still require write boundaries, ordering, concurrency caps, and idempotency.

## 9. Cache Locality, False Sharing, and NUMA

### 9.1. How Does Contiguous Partitioning Help?

Scanning a contiguous slice of a numeric array packs adjacent elements into the same cache lines. Hardware prefetchers bring upcoming data ahead of time, cutting stalls and wasted bytes.

~~~text
Array x:
  Cache line A | x0 x1 x2 ... x15 |
  Cache line B | x16 ...     x31 |
  ...
~~~

This illustration assumes **float32** and 64-byte cache lines; actual line sizes vary by CPU.

If elements are scattered heap objects connected by pointers, CPUs perform random pointer chases. Adding threads increases memory requests while raising contention.

### 9.2. False Sharing: Separate Elements on One Cache Line

Two threads write separate variables sitting on the same cache line. Cache coherence transfers line ownership across cores even though both variables are logically independent.

~~~text
One cache line:
  [counter_A | counter_B | ...]
       ^           ^
    Worker A    Worker B
~~~

That is **false sharing**. It is not a data race when each variable has an exclusive owner, yet it slows execution due to coherence traffic.

Mitigations when backed by measurements:

- Partition write regions into sizable chunks with clean boundaries.
- Use per-worker accumulators merged after the phase.
- Keep hot write variables off shared cache lines when warranted.

Never pad every field mechanically: padding inflates working sets, hurts read cache efficiency, and consumes RAM.

### 9.3. NUMA: Memory Placement Matters Too

On multi-socket or **NUMA** systems, cores access local RAM faster than RAM attached to a remote node.

When partitioning large datasets:

- Co-locate workers with memory on their node when justified by scale.
- Avoid migrating tasks across nodes constantly if it destroys locality.
- Pay attention to which node allocates or first-touches memory pages.

However, **NUMA-aware scheduling** is environment-specific; small single-socket applications do not need it. Apply only when profilers prove meaningful cost.

## 10. AoS, SoA, ECS, and Operation-Driven Partitioning

### 10.1. AoS: Grouping Fields by Entity

~~~cpp
struct Entity {
    float x, y, vx, vy;
    int id;
    bool active;
};

std::vector<Entity> entities;
~~~

In C++, a vector of structs keeps each entity's fields together. AoS suits operations reading most fields of an entity at once. Yet a `MovementSystem` needing only `x/y/vx/vy` drags unused fields into cache across the stride.

### 10.2. SoA: Grouping Fields by Processing Pattern

~~~text
ids[]        [id0  id1  id2  ...]
x[]          [x0   x1   x2   ...]
y[]          [y0   y1   y2   ...]
vx[]         [vx0  vx1  vx2  ...]
vy[]         [vy0  vy1  vy2  ...]
active[]     [a0   a1   a2   ...]
~~~

Each worker processes `[begin,end)` across only the needed columns, skipping cold metadata. Contiguous numeric columns and uniform math also favor **SIMD**.

SoA requires keeping columns aligned and maintaining `ID → index` mappings. **Equal column lengths are not enough** if rows drift out of alignment across entities.

### 10.3. ECS: Systems and Chunks as Boundaries

In ECS, a system selects chunks containing required components and dispatches chunks to a worker pool:

~~~text
MovementSystem
       |
       v
matching chunks with Position and Velocity
       |
       +--> Chunk 0 → worker
       +--> Chunk 1 → worker
       +--> Chunk 2 → worker
~~~

Each chunk can serve as a unit of write ownership when chunks do not overlap. Yet if another system also writes `Position` in the same phase, you must coordinate system dependencies—not just chunks.

For example, **`DamageSystem`** and **`HealingSystem`** both mutate `Health`. Partitioning entities does not stop two concurrent systems from racing on the same component for the same entities. Order the phases sequentially or define an explicit change-merging protocol.

### 10.4. Do Not Confuse SIMD with Thread Partitioning

SIMD runs multiple lanes **inside a single worker**; thread partitioning spreads disjoint regions across workers. Both can combine:

~~~text
Dataset of N elements
     |
  Split into disjoint chunks
     |
  Each chunk -> worker
     |
  Worker runs vector kernel + tail handling
~~~

Yet converting AoS → SoA or copying data before/after kernels adds cost. Benchmark end-to-end, not just kernel loops.

## 11. When Partitions Depend on Neighbors: Stencils and Halos

Some algorithms cannot update every element in isolation. For instance, computing a cell from both neighbors:

\[
next_i=\frac{old_{i-1}+old_i+old_{i+1}}{3}.
\]

If workers **write directly into `old`** while others still read `old`, results depend on update timing and violate "all cells read the previous state."

### 11.1. Partition Writes, Share Immutable Reads

~~~text
old (read-only, frozen during phase):
  ... [P0] [P1] [P2] ...
         ^     ^
      partition boundaries

next (write):
  Worker 0 writes only next in P0
  Worker 1 writes only next in P1
  Worker 2 writes only next in P2
~~~

Each worker reads neighbor values **across the border** in `old` to compute edge cells—**halo/border data**. Read ranges overlap safely while `next` write regions stay disjoint.

### 11.2. Why Double Buffering Is Needed

When all new values must derive from the previous step, **`old`** serves as the current-step snapshot and **`next`** holds outputs. Once every worker completes, publish `next` as the new state.

With a single in-place array, preserving snapshot semantics requires an equivalent synchronization scheme; never assume neighbors remain unmodified.

### 11.3. Partition Boundaries Have Overhead

Overly tiny partitions inflate the ratio of halo reads to core work, increasing redundant reads or inter-node transfers. Overly huge partitions limit core utilization and load balance.

This shows concurrency tuning is not just "add threads": **partition shape and size** govern inter-worker communication.

## 12. Reduction: Many Parallel Parts, One Result

Suppose we want total revenue across `N` line items. If every worker adds into a locked **`sharedTotal`**, workers stall waiting on each other every row.

A better approach:

1. Each partition computes a private **`localTotal`**.
2. Once tasks finish, a **reduce/merge** step combines partial totals.

~~~text
P0 -> total0 ─┐
P1 -> total1 ─┤
P2 -> total2 ─┼─> merge -> total
P3 -> total3 ─┘
~~~

### 12.1. Conditions to Specify

- Is the merge operation semantically associative?
- For floating-point, could changing addition order exceed acceptable tolerances?
- For fixed-width integers, could intermediate or final sums overflow?
- Does one failed partition invalidate the entire aggregate?
- Must results be published against a specific input revision?

Not every global metric reduces from simple scalars. Exact medians, global rankings, or cross-partition deduplication may require indices or multi-stage merges.

### 12.2. Shared Mutable Counters and Contention

An atomic counter prevents lost updates, yet updating it on every element across all workers causes severe cache contention. **Concurrency correctness does not equal performance.**

Whenever final semantics allow, keep per-partition counters and combine once after the phase to avoid hammering one cache line.

## 13. Skewed Partitions and Hot Data Groups

### 13.1. Equal Partitions Do Not Mean Equal Work

Suppose every worker gets 25,000 records, yet one slice contains payloads 100x heavier. Equal record splits produce a straggler worker.

Consider splitting by:

- Total **bytes** or payload size.
- Estimated compute cost.
- Operation complexity.
- Business key whenever ordering is mandatory.

Dynamic scheduling helps independent tasks. When per-key ordering forbids reordering, schedule by key while ensuring no two tasks own the same key simultaneously.

### 13.2. Hot Keys

An account or tenant sending 90% of events overloads its partition. Scaling from 4 to 16 threads will not help much when 90% of work serializes behind one key's ordering.

Domain-appropriate mitigations:

- If sub-entities are independent, partition by a **finer key** such as `(tenant, entity)`.
- If updates on the same key can combine, try **coalescing** per domain rules.
- When strict per-key serial order is mandatory, optimize the serial path or adjust the domain contract.
- Use quotas/fair scheduling so hot tenants do not starve others.

### 13.3. Never Rebalance by Breaking Integrity

Changing partition keys blindly for balance can scramble transaction order, corrupt index state, or give one entity two concurrent writers. Any rebalancing plan must cover **ownership handoff, drain points, checkpoints, and routing versions**.

## 14. Backpressure and Concurrency Limits

If a source emits 20,000 events/sec while workers handle only 8,000 events/sec, backlog grows at:

\[
20{,}000 - 8{,}000 = 12{,}000\text{ events/sec}.
\]

Without bounded queues, memory climbs until latency collapses or crashes occur.

**Backpressure** regulates upstream emission to match downstream capacity:

- Queues bounded by item count and total bytes.
- Throttling producers when queues fill.
- Pausing stream reads via demand-driven pull.
- Spilling to durable storage when appropriate.
- Shedding or coalescing events only if domain rules allow it.

### 14.1. Can Adding Threads Clear a Backlog?

Only if tasks are genuinely parallelizable and hardware headroom remains. If the database hits connection/I/O limits or one key serializes work, extra threads only increase contention.

### 14.2. Per-Partition Quotas

One shared queue can be monopolized by one huge tenant. Use per-tenant/partition bounded queues, priority tiers, or fair schedulers while keeping per-key order intact.

Measure **queue age**, **per-partition backlog**, and **p95/p99 latency**, not aggregate throughput alone.

## 15. Failures, Cancellation, and Incomplete Results

### 15.1. One Partition Failing Does Not Roll Back Others

If Partition A updates half its rows and throws, Partition B may already have finished. Define upfront:

- Is **partial success** permitted?
- Does the batch require all-or-nothing semantics?
- If rollback is needed, what mechanism actually provides it?
- On retry, how are already-completed operations identified?

A **`try/catch`** around a task does not turn multi-region memory writes into an atomic transaction.

### 15.2. Idempotency and Retries

For I/O or external side effects, a timeout does not prove the server never processed the request. Retrying a partition may replay already-executed operations.

Contracts may require:

- Stable operation/idempotency keys per event.
- Per-key/sequence processing state.
- Checkpoints persisted only after durable output writes.
- Bounded retries, backoff, and dead-letter policies for persistent errors.

**End-to-end exactly-once** never comes free just because one worker owns a partition. Define commit points, deduplication, and sources of truth explicitly.

### 15.3. Cancelling Work

When cancelling a parallel job, active tasks may have partially modified data. For safe cancellation:

1. Write to unpublished staging regions.
2. Check cooperative cancellation tokens at safe points.
3. Drain or manage lifetimes of running tasks before cleanup.
4. Publish only when the full phase is accepted.

In Java, cancelling or interrupting tasks **does not undo** memory writes already performed. Data consistency must be designed separately.

## 16. Testing Concurrency: Correctness First, Speed Second

A parallel routine may pass on one machine and fail intermittently on another. Test both **semantics** and **interleaving**.

### 16.1. Functional Test Suite

- Empty array, single element, smaller than chunk size.
- Sizes divisible and non-divisible by chunk size.
- Worker counts 1, 2, 4, 8.
- Negative values, zero, and valid boundary values.
- Missing inputs or mismatched column lengths.
- Element-independent outputs matching scalar baseline.
- Ordered per-key tasks never inverting sequences.
- Halo reads/writes across partition borders in neighbor algorithms.
- Failure/timeout handling obeys publication contract.

### 16.2. Schedule-Stress Testing

Design inputs and harnesses that surface timing bugs:

- Inject small artificial delays into specific tasks.
- Force tasks to finish out of start order.
- Repeat runs across varied worker counts.
- Inject hot keys, retries, and failures at partition boundaries.
- Assert no two writers ever touch the same ID out-of-contract.

Never accept "passed 10 runs" as proof of zero data races. Use sanitizers or concurrency checkers when your toolchain provides them.

### 16.3. Snapshot Consistency Tests

When readers consume snapshots:

1. Writers write only to private output areas.
2. Readers continuously scan the published version.
3. Assert readers never see half-updated state.
4. Ensure old buffers are never reused while readers still hold references.

Lifetime and publication bugs can occur even when every partition writes a disjoint region.

## 17. Benchmarking: When Do Extra Threads Truly Help?

### 17.1. Fair Baselines

Compare:

1. **Single-threaded scalar** over the exact same data.
2. **Single-threaded chunked** to separate cache/chunk gains from threading.
3. **Multi-worker chunked** to isolate parallel scaling.
4. **Multi-worker with optimized layout**, if evaluating SoA/SIMD.

Comparing an old scattered-object single-threaded version against a new SoA + SIMD + chunked + 16-worker version hides where gains actually came from.

### 17.2. Useful Metrics

| Metric | Meaning |
|---|---|
| End-to-end duration | Actual user-facing latency |
| Throughput (elements/sec) | Overall processing rate |
| Speedup = T1/TP | Speed gain over equal-work baseline |
| Efficiency = Speedup/P | Idealized worker utilization |
| p95/p99 latency | Tail latency and slow groups |
| Cache misses / bandwidth | Reveals memory-access limits |
| Lock contention | Workers blocked on shared locks |
| Task count, queue age | Dispatch overhead and queue skew |
| Peak memory / GC | Buffer, object, and allocation costs |
| Per-partition skew | Spots hot groups and stragglers |

In Java, use a proper JVM harness like **JMH** with warm-ups, multiple forks, and consumed return values to prevent dead-code elimination. Report kernel times alongside **pool creation, layout conversion, merging, and publication** whenever those occur in production.

### 17.3. Test Multiple Dataset Scales

Tiny cache-resident datasets rarely amortize thread-pool overhead. Huge datasets exceeding cache saturate RAM early. Measure across:

- Small datasets.
- Medium datasets.
- Large datasets near or past LLC/cache capacity.
- Skewed datasets or hot-key workloads.

Base "small/large" cutoffs on target hardware and workloads, never universal constants.

### 17.4. Controlled Worker Scaling

Example reporting table:

| Workers | Measured time | Throughput | Peak memory | Notes |
|---:|---:|---:|---:|---|
| 1 | measure on target | measure on target | measure on target | Baseline |
| 2 | measure on target | measure on target | measure on target | Check scaling |
| 4 | measure on target | measure on target | measure on target | Check bandwidth |
| 8 | measure on target | measure on target | measure on target | Check contention |

Never fabricate placeholder timings as real results. If throughput plateaus as workers grow, inspect bandwidth, locks, merge time, active partition count, and downstream ceilings.

## 18. Decision Table: Partition Data or Add Threads?

| Scenario | What to do first | Why |
|---|---|---|
| Large numeric array, independent elements | Partition write ranges, tune chunk size | Eliminates overlap, improves locality |
| Heavy updates to the same account | Enforce per-key order/owner | Extra threads cannot bypass sequential dependency |
| Many independent accounts | Route by account key, then assign workers | Parallel across keys while ordered within each |
| Data scan stalled waiting on RAM | Fix layout and bytes read/written | Extra workers saturate bandwidth early |
| All workers blocking on one mutex | Repartition ownership or use local aggregation | Eliminates shared hot writes |
| Each task processes one tiny number | Increase chunk/batch size | Cuts setup/scheduling overhead |
| One partition is super hot | Split finer key or optimize single-key path | Extra workers idle if one owner remains |
| Neighbor-dependent algorithm | Read-only old snapshot + halo + disjoint outputs | Prevents reading mid-phase mutations |
| Global reduction | Local reduce, then merge | Avoids per-element locking |
| Many I/O API calls | Bound concurrency and add backpressure | Protects upstream/downstream limits |
| Atomic cross-shard action | Transaction/coordination per contract | Partitioning alone gives no atomicity |
| Multi-component ECS | Split by archetype/chunk and system dependencies | Boosts locality, preserves write rights |

## 19. Common Misconceptions

### 19.1. "Giving each thread a list means good partitioning"

Not necessarily. Two lists can hold references to the same objects or shared nested state; writes still collide. Verify **actual memory ownership**, not list counts.

### 19.2. "More threads will automatically max out CPU"

Not if blocked by shared locks, I/O, lack of independent tasks, or RAM bandwidth. Extra threads can cause oversubscription, context switches, and contention.

### 19.3. "Data in separate partitions is automatically independent"

Not if calculations read neighbors, span multi-entity transactions, share aggregates, or mutate shared indices. Declare dependencies and sync points explicitly.

### 19.4. "No data race means no performance issues"

False sharing and memory-bandwidth contention still slow code even when threads mutate disjoint variables. Correctness and performance are separate requirements.

### 19.5. "Key partitioning already guarantees ordering"

Not enough. Multiple workers on one partition can still finish out of order. Use ordered queues/single owners, sequences/versions, and retry rules.

### 19.6. "Matching partition count to core count is optimal"

Not always. More tasks than cores often balance uneven workloads better, though too many tasks add overhead; I/O-bound concurrency obeys different sizing than CPU-bound work.

### 19.7. "One mutex around every update makes code both safe and fast"

Locks prevent races at the cost of serialization. Partitioning data so each worker owns its slice avoids most locking.

### 19.8. "Double buffering is free"

It requires double memory and extra write traffic in exchange for giving readers clean snapshots. Weigh against snapshot needs, cache pressure, and RAM limits.

### 19.9. "SoA or SIMD solves concurrency automatically"

SoA is a memory layout; SIMD is vector execution; neither establishes ownership, ordering, or transactions.

### 19.10. "Kernel benchmarks alone suffice for decisions"

When layout conversion, partition setup, task spawning, merging, or retries exist, benchmark **the full pipeline** to judge real gains.

## 20. Practical Design Workflow

A workflow for engineering teams:

1. **Describe invariants:** IDs, ordering, missing states, valid ranges, atomicity requirements.
2. **Identify dependency units:** element, business key, entity group, tile, or full dataset.
3. **Choose partitioning:** range, hash, time, shard, or ECS component preserving invariants.
4. **Specify write ownership:** who writes which elements/chunks in each phase?
5. **Specify shared reads:** immutable data, snapshots, or halo regions?
6. **Choose task granularity:** element counts, byte sizes, compute cost, and duration bounds.
7. **Configure worker pools:** worker count, queues, scheduler, and affinity only when justified.
8. **Define synchronization points:** barriers, local reductions, snapshot publication, or transactions.
9. **Design failure paths:** partial success, retries, idempotency, cancellation, checkpoints.
10. **Bound load:** backpressure, quotas, fairness across hot partitions.
11. **Test thoroughly:** against scalar baseline, skewed schedules, and boundary inputs.
12. **Benchmark:** scale from 1 worker upward across sizes, measuring end-to-end.

If speedup stalls, return to the profiler. Suspect bandwidth, lock contention, setup, allocations, skew, or insufficient algorithmic independence. **Never add threads merely because worker count looks low.**

## 21. Practice Exercises

### Exercise 1. Distinguish Partitions and Threads

A 1,200,000-element dataset is split into 12 chunks of 100,000 elements each. The system has only 4 workers.

**Question:** Must partition count equal thread count? How many chunks can one worker process?

**Answer:** No. With 12 chunks and 4 workers, each worker handles multiple chunks sequentially over time—averaging ~3 chunks/worker if costs are balanced.

### Exercise 2. Check Whether Two Write Regions Overlap

Worker A writes `[0,500)`, Worker B writes `[500,1000)`. Do they overlap? If B changes to `[499,1000)`, what happens?

**Answer:** The first pair does not overlap because ends are exclusive. If B starts at 499, both write element 499; fix boundaries or add write synchronization.

### Exercise 3. Compute Amdahl's Bound

A program spends 25% of its time in strictly sequential code and the rest scales ideally. With 6 workers, what is the Amdahl speedup ceiling?

**Answer:** \(S(6)=1/(0.25+0.75/6)=1/0.375\approx 2.67\). This is the ideal model ceiling excluding overhead.

### Exercise 4. Range vs. Key

One task updates entity positions independently of other entities. Another updates account balances from ordered per-account transactions.

**Question:** Choose the initial partition strategy for each and explain why.

**Hint:** Ranges/chunks for positions; per-account key for transactions. Never invert transaction order within an account.

### Exercise 5. Owners vs. Readers

Each worker writes its own position slice while `RenderSystem` scans all positions concurrently. Is the system guaranteed to render a consistent snapshot?

**Hint:** No. Disjoint writes among writers do not stop readers from seeing half-old, half-new positions. Use barriers, double buffering, snapshots, or proper synchronization.

### Exercise 6. Neighbor-Dependent Algorithm

Each cell's new value averages `old[i−1]`, `old[i]`, and `old[i+1]`. There are 4 partitions.

**Question:** Why must workers read across borders, and how do you avoid races?

**Hint:** Keep `old` read-only with halo reads; each worker writes its own `next` slice and publishes `next` only after all finish.

### Exercise 7. Hot Partition

Tenant A sends 80% of events; each tenant is processed sequentially by one worker. Why might adding 8 more workers fail to cut Tenant A's lag?

**Hint:** Most work remains serialized behind one owner. Partition finer by sub-entity if independent, or optimize the sequential path.

### Exercise 8. False Sharing

Two threads update separate counters located on the same cache line. What slows execution despite having zero data races?

**Hint:** Cache coherence bounces the line across cores. Try local accumulators plus merge; pad only when measured.

### Exercise 9. Reduction

A thousand workers update `sharedTotal` after every item; lock contention spikes.

**Question:** Redesign the summation.

**Hint:** Local totals per task/partition, merged upon completion; check overflow and floating-point drift.

### Exercise 10. Backpressure

Producers emit 20,000 events/sec while consumers process 8,000 events/sec. At steady rates, how much backlog grows in 30 seconds?

**Answer:** Net growth is 12,000 events/sec, adding **360,000 events** in 30 seconds. You need bounded queues plus throttling or genuine capacity scaling.

### Exercise 11. Threads and Bandwidth

A large array kernel scales well from 1 to 4 workers, yet barely improves from 4 to 16. Profiling shows RAM bandwidth near saturation.

**Question:** Why don't extra workers help, and what should you try next?

**Hint:** Bandwidth is the bottleneck. Cut redundant bytes read/written, reuse cache, apply SoA/hot-cold splitting, or improve the algorithm.

### Exercise 12. Changing Partition Count

A system routes via `hash(account_id) modulo 8`, then switches to `modulo 12` while old batches sit in queues.

**Question:** What risks arise for ordering and ownership?

**Hint:** The same account can exist in both old and new partitions simultaneously with two active writers. Use routing versions, checkpoints, and controlled handoffs.

### Exercise 13. Finding the Bug in Score Updates

Two workers add bonus points to one learner via `score = score + 10`. Sometimes the score rises by only 10 instead of 20.

**Question:** What bug is this, and how can it be fixed?

**Hint:** Lost update from unsynchronized read-modify-write. Use single ownership per `studentId`, atomic updates, or transactions; choose by contract and measure contention.

### Exercise 14. Designing a Fair Benchmark

A team claims an 8-worker version is 3x faster, measuring only the compute loop while omitting pool creation, AoS → SoA conversion, and result merging.

**Question:** What measurements must be added before shipping?

**Hint:** End-to-end duration, task count, allocations, pool/layout/merge costs, p99, cache misses, bandwidth; compare on identical datasets and verify equivalence against baseline.

## Summary

**Data partitioning** decides **data boundaries, ownership, and dependencies**, whereas **adding threads** decides **execution resource counts**. Spawning threads alone does not eliminate data races, shared locks, false sharing, scattered memory, or bandwidth limits. Conversely, purposeful partitioning lets workers operate on private data slices, preserve per-key order, and exploit locality, chunks, or ECS cleanly.

In **DATA_ORIENTED_PROGRAMMING**, design from contracts first: what is shared read-only, what only one actor mutates, which dependencies need barriers, and when new state publishes. Then pick task counts, worker counts, AoS/SoA layouts, SIMD, and backpressure from measurements on realistic load. **Get data and ownership right first; add concurrency only when work truly parallelizes and hardware headroom remains.**
