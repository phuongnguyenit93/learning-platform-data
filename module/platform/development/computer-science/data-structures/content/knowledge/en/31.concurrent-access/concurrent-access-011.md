# Choosing Structures by Read-Write Ratio and Consistency Requirements

A data structure that performs well in a single-threaded program is not necessarily suitable when accessed concurrently by multiple threads. Under concurrency, cost is not just comparison counts or storage bytes: the program must also coordinate operations, avoid race conditions, decide whether readers may see stale data, and ensure updates are not lost. **The read-write ratio is the starting point for choosing a structure, while the consistency contract dictates the required synchronization.**

For read-heavy and write-light workloads, read-write locks, immutable snapshots, or copy-on-write can let multiple readers proceed in parallel. For write-heavy workloads, a simple mutex, sharding, or fine-grained locking is often easier to control. For mixed workloads, a concurrent hash map, synchronized tree, skip list, or specialized queue may fit depending on operations and key distribution. There is no single best structure for every read-write ratio.

This lesson belongs to the **Concurrent Access** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/space complexity to select appropriate structures. This lesson focuses on **choosing structures by read-write ratio and consistency requirements**, covering workload modeling, synchronization primitives, immutable snapshots, sharding, contention, and benchmarking.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Measure read-write ratios and identify actual operations in a workload.
2. Distinguish throughput, latency, contention, and fairness.
3. Determine required consistency levels before selecting a structure.
4. Compare mutexes, read-write locks, and per-shard locks.
5. Choose copy-on-write or persistent snapshots for read-heavy workloads.
6. Choose structures and synchronization for write-heavy or mixed workloads.
7. Explain linearizability, sequential consistency, and eventual consistency.
8. Identify race conditions, lost updates, deadlocks, and starvation.
9. Understand false sharing and cache-line synchronization costs.
10. Distinguish lock-based, lock-free, and wait-free designs.
11. Design benchmarks incorporating read-write ratios, key skew, and tail latency.
12. Make structural decisions grounded in measured data and product requirements.

## 2. What Is the Read-Write Ratio?

Let `R` be the number of read operations and `W` be the number of write operations in a measurement window. The read and write ratios are:

\[
r=\frac{R}{R+W},\qquad
w=\frac{W}{R+W}=1-r.
\]

Examples:

| Workload | Reads | Writes | Read ratio |
|---|---:|---:|---:|
| Lookup cache | 990,000 | 10,000 | 99% |
| Profile API | 900,000 | 100,000 | 90% |
| Status table | 600,000 | 400,000 | 60% |
| Event counter | 100,000 | 900,000 | 10% |

Operations must be defined according to the real workload. A read might be an `O(1)` lookup, a long range scan, or a full tree traversal; a write might be updating one value or rebuilding an index. Two systems both having a 90% read ratio can have completely different costs.

## 3. Measure More Than the R/W Ratio

The read-write ratio does not fully describe contention levels. Before choosing a structure, measure:

- **Operation mix:** lookup, insert, update, delete, range scan, iteration.
- **Critical-section duration:** lock hold time per operation.
- **Key distribution:** uniform, heavily skewed toward a hot key, or grouped by tenant.
- **Burstiness:** steady writes or arriving in bursts.
- **Concurrency:** number of concurrent threads, processes, or clients.
- **Payload size:** value size and copying cost.
- **Latency target:** p50, p95, p99, and wait-time bounds.
- **Memory budget:** whether enough RAM exists for snapshots, copies, or secondary indices.
- **Failure semantics:** whether operations can be retried or require exactly-once outcomes.

A 99%-read workload where every reader hits one hot key can still bottleneck on a single lock or cache line. A 50/50 workload with evenly distributed keys can scale well with sharding.

## 4. Throughput, Latency, and Contention

**Throughput** is the number of operations completed per unit of time. **Latency** is how long a single operation waits and executes. Increasing average throughput does not guarantee better p99 latency.

When multiple threads contend for one lock:

1. One thread holds the lock.
2. Other threads must wait.
3. The thread scheduler may context-switch.
4. The cache line holding lock state can bounce between CPU cores.
5. Long wait queues inflate latency, especially p95/p99.

If critical sections are very short and contention is low, a mutex can outperform a read-write lock because reader-tracking overhead exceeds parallelism gains. If read critical sections are long with many readers, a read-write lock can improve concurrency.

## 5. Define the Consistency Contract First

A concurrent structure must define what readers are allowed to observe. Common contracts:

| Contract | Meaning | Example |
|---|---|---|
| Linearizable | Each operation can be treated as happening at a point between call and return while respecting real-time order | Balances or state requiring sequential updates |
| Sequentially consistent | A valid global order exists preserving each thread's program order; order need not match all real-time relationships | Certain simple synchronized structures |
| Snapshot consistency | Readers observe a consistent version at a point in time, even as writers create newer versions | Snapshot-reading reports |
| Eventual consistency | Once updates stop and the system converges, replicas eventually agree; reads may be temporarily stale | Distributed caches |
| Transaction serializability | Transaction outcomes match some sequential execution order | Transactions spanning multiple data structures |

These levels are not interchangeable. A consistent snapshot can be older than the current state; linearizability of a single operation does not automatically make a sequence of multiple operations an atomic transaction.

## 6. Linearizability and Atomic Operations

A linearizable operation can be viewed as taking effect at a single point within its call-and-return interval. For example, with a concurrent map:

- If `put(k, v)` returns before `get(k)` starts, `get` must observe the written value or a newer value in a valid order.
- If two writers update the same key, the outcome must match an acceptable sequential order.
- Readers must never see an allocated node with incomplete fields.

Reading or writing a single field may be atomic in the language/runtime, yet the combination "read, check, then update" is not automatically atomic. For example:

```text
Thread A:                 Thread B:
read balance = 100        read balance = 100
compute 100 - 30          compute 100 - 50
write 70                  write 50

The final result can be 50,
whereas two deductions together should have yielded 20.
```

This is a lost update. A lock or atomic primitive with suitable compare-and-set covering the whole state transition is required.

## 7. Eventual Consistency and Stale Reads

Eventual consistency lets a reader receive data that does not yet reflect the newest write. This can be a valid choice if the product tolerates convergence lag:

- Caches can return stale values for a short window.
- Search indices can update asynchronously after the database.
- Read replicas can lag behind write replicas.

However, do not apply eventual consistency to all data simply because it scales easily. For account balances, access permissions, or quotas, a stale read can violate business rules. Specify clearly which data may be stale, maximum staleness bounds, and which operations require read-your-writes or linearizability.

## 8. Mutexes: The Baseline Choice for Mutable Structures

A mutex protects a region of state: at most one thread enters the critical section at a time. For a mutable map, all operations can be locked:

```text
Thread A ----\
Thread B -----+----> [ MUTEX ] ----> shared map
Thread C ----/       one writer/reader at a time
```

Pros:

- Rules are easy to understand and verify.
- Can protect invariants spanning multiple fields or nodes.
- Prevents many classes of race conditions if every access path uses the same lock.

Trade-offs:

- Readers must wait for writers and vice versa.
- One global lock can cap throughput.
- Long critical sections increase latency for all threads.

A mutex is a strong baseline. Move to more complex structures only when benchmarks show lock contention is the bottleneck.

## 9. Read-Write Locks

A read-write lock (RW lock) distinguishes two modes:

- Multiple readers can hold a read lock simultaneously.
- A writer requires an exclusive write lock; while a writer holds the lock, no other reader or writer can enter the critical section.

```text
Reader A ----\
Reader B -----+----> [ READ LOCK ] ----\
Reader C ----/                          \
                                           > shared structure
Writer D ------------> [ WRITE LOCK ] --/
                         exclusive
```

RW locks help when:

- Reads account for a high proportion.
- Read critical sections are long enough for parallelization to matter.
- Writers are relatively infrequent or a sound fairness policy is used.
- Readers do not need to modify shared metadata.

RW locks are not free. They must track reader counts, manage waiting writers, and wake threads. For very short read operations, a plain mutex can be faster.

## 10. Writer Starvation and Fairness

A reader-preferred RW lock can let new readers enter continuously while a writer waits. Under nonstop read traffic, writers can suffer starvation.

A writer-preferred RW lock generally blocks new readers once a writer is waiting. This reduces writer starvation, though it can make readers wait longer.

When selecting an implementation, check:

- Can writers starve?
- Are there any FIFO or fairness guarantees?
- Is upgrading a read lock to a write lock supported?
- Are reentrant locks permitted?
- Can deadlock happen if a thread holds a read lock and then waits for a write lock?

Never assume all RW locks share the same semantics. Read the documentation of the runtime or library in use.

## 11. When Do RW Locks Fail to Help?

An RW lock can underperform a mutex when:

- A read operation is merely reading a tiny field.
- Reader count or contention is already low.
- Reader lock/unlock causes cache-line contention on the lock word itself.
- Writers appear frequently, forcing readers to wait.
- Multiple structures must be locked together with complex lock ordering.

A single-threaded throughput benchmark does not prove an RW lock is better. Increase concurrency gradually and measure p99 latency under realistic read/write workloads.

## 12. Immutable Snapshots and Copy-on-Write

With immutable structures, readers never modify the nodes they read. Writers construct a new version and publish a new root. Readers holding the old root continue reading the old snapshot without mid-read mutations.

```text
                 current root
                      |
                    V0
                   /  \
                  A    B

Writer creates V1:
                 new root
                     |
                    V1
                   /  \
                 A'    B

Old readers still hold V0; new readers receive V1.
Subtree B is shared because it did not change.
```

Copy-on-write fits read-heavy, update-light workloads where snapshots can be held briefly. Updates typically allocate `O(h)` new nodes in persistent trees or copy `O(n)` data in simple maps.

Trade-offs:

- Writers pay allocation/copy costs.
- Many concurrent live snapshots increase memory usage.
- Root publication and snapshot lifecycles must be managed safely.
- Nested values must also be immutable or copied; an immutable container holding mutable objects can still be mutated indirectly.

## 13. Persistent Data Structures and Structural Sharing

Persistent structures preserve old versions after updates. Path copying recreates only the path from the root to the modified location; unchanged subtrees are shared. In a balanced tree of height `h = O(log n)`, an update typically allocates `O(log n)` new nodes.

This is useful for:

- Long-running read snapshots.
- Undo/redo and history branching.
- Concurrent readers needing a consistent view.
- Infrequently changing configuration or metadata read very frequently.

Persistent does not mean data automatically survives restarts. It describes multiple coexisting versions inside the structure; durable storage requires separate serialization or logging.

## 14. RCU and Read-Mostly Workloads

Read-Copy-Update (RCU) is a synchronization pattern for very read-heavy workloads:

1. A reader loads a pointer to the current version.
2. The reader accesses immutable data without holding a long mutex.
3. A writer constructs a private update.
4. The writer publishes the new pointer.
5. The writer waits for a grace period ensuring old readers have exited their read regions.
6. Only then is the old version reclaimed.

RCU cuts synchronization on the read path, yet complicates version publication and reclamation. It fits systems with very frequent reads, rare writes, and a runtime/kernel providing reliable RCU primitives.

Never implement homegrown RCU with a plain pointer variable without understanding memory ordering and lifetimes. A reader may have loaded the old pointer without having dereferenced it yet when the writer attempts to free the node.

## 15. Sharding: Splitting Data into Multiple Lock Regions

Sharding divides a map or table into `S` shards. Each shard has its own lock; operations on different shards can run in parallel.

```text
                 key
                  |
               hash(key)
                  |
             shard = h % S
          /       |       \
       lock 0   lock 1   lock S-1
         |        |         |
       map 0    map 1     map S-1
```

Pros:

- Reduces contention compared to one global mutex.
- Operations on keys in different shards can proceed concurrently.
- Scales with shard count and CPU core count up to a limit.

Trade-offs:

- Range scans or full iterations must coordinate multiple shards.
- A single hot key still hits a single shard.
- Resizing, global snapshots, and multi-shard transactions become more complex.
- Hash function quality and shard count affect load distribution.

Sharding does not parallelize operations on the same key; it increases concurrency across independent regions.

## 16. Lock Striping and Per-Bucket Locking

Lock striping uses a lock array smaller than the bucket count. Multiple buckets share a single stripe. When operating on key `k`, compute the stripe from `hash(k)` and lock that stripe.

Compared to a single mutex:

- Less contention when keys are distributed.
- Avoids allocating a lock object per key.
- Reduces memory overhead compared to overly fine-grained locks.

Compared to one lock per bucket:

- Stripe collisions can happen between two different buckets.
- Requires consistent locking rules when resizing or migrating buckets.

If an operation needs two stripes, lock them in ascending ID order or use a deadlock-safe multi-lock primitive. Never lock in arbitrary key order.

## 17. Choosing Structures for Read-Heavy Workloads

| Structure / synchronization | When suitable | Trade-offs |
|---|---|---|
| Hash map + RW lock | Frequent lookups, rare updates, distributed keys | Writers wait on readers; RW lock carries overhead |
| Immutable map snapshot | Long read snapshots, rare updates | Copying whole map can be expensive |
| Persistent tree/map | Many snapshots, version history needed | New nodes and metadata per update |
| RCU + immutable nodes | Extremely high read rate, rare writers | Complex reclamation and memory ordering |
| Read-through cache | Expensive source data, staleness acceptable | Invalidation and consistency |
| Precomputed index | Repeated queries on rarely changing data | Rebuild index when data changes |

If a reader needs to see the exact same version across multiple accesses, acquire the snapshot once and reuse that root for the entire task. If every lookup fetches the current root independently, a single task can read two different versions.

## 18. Choosing Structures for Write-Heavy Workloads

When writers make up a large fraction, RW locks are not necessarily beneficial. Common directions:

- **Single mutex:** suitable when critical sections are short, data is small, and global invariants are required.
- **Sharded map:** suitable when writes distribute across keys.
- **Append-only log:** suitable when operations mainly append events and can be read via an index.
- **Batching:** group multiple writes to reduce lock acquisitions, flushes, or fsyncs.
- **Concurrent queue:** suitable when producers hand work to consumers.
- **Partition ownership:** each shard has a dedicated owner thread processing writes sequentially, avoiding multi-writer contention.

If all writes hit one hot key, key-based sharding does not help. Use local counters merged periodically if eventual consistency is permitted, or use atomics/locks on a central value if linearizability is required.

## 19. Choosing Structures for Mixed Workloads

For moderate read-write ratios, the choice depends on operation dispersion:

| Workload | Initial suggestion |
|---|---|
| Independent per-key lookup/update | Concurrent hash map or sharded map |
| Ordered lookup and range query | Concurrent tree/skip list or latched B-tree |
| Multiple producers, multiple consumers | Concurrent queue |
| Snapshot reads, batched writes | Immutable snapshot / copy-on-write |
| Multiple operations on the same invariant | Mutex protecting the entire invariant |
| Multi-key read/write in one transaction | Higher-level transaction/locking protocol |

A concurrent map does not automatically provide an atomic transaction for a get, compute, then put sequence. If an invariant spans multiple keys, locks or transactions covering all involved keys are needed.

## 20. Arrays, Linked Lists, Hash Maps, and Trees Under Concurrency

| Structure | Sequential strength | Concurrency challenge | Common choices |
|---|---|---|---|
| Array/vector | `O(1)` indexed access, good cache locality | Resizing and shifting move many elements | Read-only snapshots, mutex for resize/writes |
| Linked list | Local insert/delete given a node | Mutating pointers, traversal can hit reclaimed nodes | Mutex, immutable list, or specialized lock-free algorithms |
| Hash map | Average `O(1)` lookup | Resizing, bucket mutation, hot keys | RW lock, striping, concurrent hash map |
| BST | Ordered lookup, range traversal | Rotations and multi-node pointer updates | Tree lock, latch coupling, persistent tree |
| B-tree | Good for pages/blocks and range queries | Page splits/merges need lock coordination | Page latches, optimistic latches, or transactions |
| Heap | `O(log n)` push/pop | Root and heap array are contention spots | Mutex or multiple local heaps merged together |

Do not choose a structure solely on sequential Big-O complexity. Cache locality, critical section size, and synchronization overhead can dominate performance.

## 21. Queues and the Producer-Consumer Model

Concurrent queues are commonly used when producers generate tasks and consumers process them:

```text
Producer A ----\
Producer B -----+----> Concurrent queue ----> Consumer 1
Producer C ----/                          \-> Consumer 2
```

Choose the queue by topology:

- SPSC: single producer, single consumer; can use a simple ring buffer with atomic indices.
- MPSC: multiple producers, single consumer.
- SPMC: single producer, multiple consumers.
- MPMC: multiple producers and multiple consumers; requires more complex coordination.

A mutex-protected queue is usually a strong baseline. Lock-free queues can reduce blocking but are hard to implement correctly, especially memory reclamation and the ABA problem. Choose them only after measuring that the queue lock is a bottleneck.

## 22. Lock-Free, Wait-Free, and Obstruction-Free

Three distinct progress properties:

- **Obstruction-free:** an operation completes if run alone for long enough without interference from other threads.
- **Lock-free:** the system as a whole guarantees at least one operation completes in a finite number of steps; an individual thread may still retry or starve.
- **Wait-free:** every operation of every thread completes within a bounded finite number of steps.

Lock-free is not synonymous with faster than lock-based. CAS loops can retry heavily under high contention; locks can sleep and yield the CPU during long waits. Wait-free is usually harder to design and carries higher per-operation cost.

## 23. Atomic Operations and Compare-and-Set

Atomic primitives let a value be updated as an uninterruptible operation:

```text
old = atomic_load(counter)
new = old + 1
compare_exchange(counter, expected=old, desired=new)

If the value changed:
    CAS fails
    reload and retry
```

CAS is useful for stacks, queues, counters, and state machines. However, a CAS on a pointer does not automatically protect the pointed object from reclamation. Ownership or reclamation protocols are required.

For operations involving multiple variables, atomics on individual fields may not preserve invariants. For instance, updating `balance` and `transaction_count` needs an atomic protocol covering both if readers must observe a consistent pair of values.

## 24. Deadlocks and Lock Ordering

Deadlock can occur when:

1. Thread A holds lock X and waits for lock Y.
2. Thread B holds lock Y and waits for lock X.
3. Neither can proceed.

```text
Thread A: lock X ---- wait Y
                         ^
                         |
Thread B: lock Y ---- wait X

Wait cycle: A -> B -> A
```

Common countermeasures:

- Establish a global order for locks and always acquire them in that order.
- Minimize the number of locks held concurrently.
- Use try-lock with timeouts and roll back if all required locks are not acquired.
- Avoid invoking external callbacks while holding a lock if the callback could acquire another lock.
- Keep critical sections short and avoid slow I/O inside locks.

RW locks can also deadlock when one thread holds a read lock and tries to upgrade to a write lock while another thread attempts the same.

## 25. Starvation and Lock Convoys

**Starvation** occurs when a thread is continually denied resources even though the system makes progress. A **lock convoy** occurs when many threads queue behind one lock; when released, the scheduler wakes threads one after another, creating extra context switches.

Symptoms:

- Throughput stops scaling even as threads are added.
- p99 latency spikes sharply.
- Threads spend substantial time blocked or runnable without executing.
- A writer waits indefinitely in a reader-preference RW lock.

Solutions can include fairness policies, sharding, batching, shortening critical-section duration, or changing the ownership model. Fairness sometimes lowers peak throughput; balance according to SLAs.

## 26. False Sharing and Cache Lines

Two independent variables can sit on the same cache line. If different CPU cores continuously write to those two variables, the cache-coherence protocol still transfers ownership of the entire cache line. This phenomenon is called **false sharing**.

For instance, each thread increments its own counter, yet the counters sit adjacent in an array. Even without a data race, the cache line ping-pongs between cores.

Countermeasures:

- Pad or align counters to separate cache lines when the runtime permits.
- Use per-thread/per-core counters and aggregate periodically.
- Avoid updating shared metadata on every operation if batching is possible.
- Measure with profilers/performance counters before optimizing.

Padding increases memory usage and is not always needed. Never assume cache lines have one fixed size across all architectures.

## 27. Memory Reclamation and ABA

In pointer-based lock-free structures, a thread can read pointer A and pause while another thread removes and frees node A. The allocator later reassigns the same address to node B. When the first thread resumes, it sees the address is still A and assumes the structure did not change. This is one form of the **ABA problem**.

Common techniques:

- Hazard pointers: readers publish nodes in use; writers defer reclaiming those nodes.
- Epoch-based reclamation: reclaim nodes only after all readers of the old epoch have exited.
- RCU: wait for a grace period after publishing a new version.
- Tagged/versioned pointers: attach a counter/version to the pointer to detect changes, while still requiring lifetime management.

Garbage-collected runtimes reduce some use-after-free risks, but do not automatically solve atomicity, memory ordering, or logical ABA in every structure.

## 28. Quick Decision Table by Workload

| Workload characteristics | Starting point to try | Contract to check |
|---|---|---|
| 99% reads, rare updates, consistent snapshot needed | Immutable snapshot or persistent map | Snapshot lifetime and publication |
| 95% reads, short lookups, moderate updates | Hash map + RW lock or concurrent map | Linearizability, writer fairness |
| Write-heavy, distributed keys | Sharded map / striped locks | Atomicity within each shard |
| Write-heavy on a single hot key | Atomic/lock for that key or batch aggregation | Lost updates, write ordering |
| Ordered range queries, read-heavy | Persistent tree or tree with RW lock | Snapshot consistency |
| Producer–consumer | Queue matching SPSC/MPSC/MPMC topology | Ordering and delivery semantics |
| Many transactions updating multiple keys | Transaction/locking protocol | Serializability or invariants |
| Short-term stale data acceptable | Eventually consistent cache/replica | Staleness bound and read-your-writes |

This is a list of starting points for benchmarking, not rigid rules. Select a structure with the right semantics first, then optimize performance.

## 29. Python Illustration: Mutex Protecting a Mutable Map

This example uses a single lock to protect all read-write operations. It demonstrates a simple contract: every public operation is serialized through the same mutex.

```python
from threading import Lock


class LockedMap:
    def __init__(self):
        self._lock = Lock()
        self._data = {}

    def get(self, key, default=None):
        with self._lock:
            return self._data.get(key, default)

    def set(self, key, value):
        with self._lock:
            self._data[key] = value

    def get_or_create(self, key, factory):
        with self._lock:
            if key not in self._data:
                self._data[key] = factory()
            return self._data[key]

    def delete(self, key):
        with self._lock:
            return self._data.pop(key, None)
```

`factory` executes inside the lock to prevent two threads from concurrently creating and writing two distinct values for the same key. If `factory` is slow or calls back into `LockedMap`, the critical section can lengthen or deadlock in other lock designs; separating construction and using a dedicated protocol may be needed if `factory` has side effects.

In Python, do not rely on the GIL to assume a read-check-write sequence is atomic. Explicit locks clarify invariants and remain meaningful on GIL-free runtimes or when calling extensions/native code.

## 30. Python Illustration: Writer-Preferred RW Lock

The example below is a simple RW lock, non-reentrant and without support for upgrading a read lock to a write lock. When a writer is waiting, new readers must wait to avoid writer starvation.

```python
from contextlib import contextmanager
from threading import Condition


class WriterPreferredRWLock:
    def __init__(self):
        self._condition = Condition()
        self._readers = 0
        self._writer_active = False
        self._waiting_writers = 0

    @contextmanager
    def read_lock(self):
        with self._condition:
            while self._writer_active or self._waiting_writers > 0:
                self._condition.wait()
            self._readers += 1

        try:
            yield
        finally:
            with self._condition:
                self._readers -= 1
                if self._readers == 0:
                    self._condition.notify_all()

    @contextmanager
    def write_lock(self):
        with self._condition:
            self._waiting_writers += 1
            try:
                while self._writer_active or self._readers > 0:
                    self._condition.wait()
                self._writer_active = True
            finally:
                self._waiting_writers -= 1

        try:
            yield
        finally:
            with self._condition:
                self._writer_active = False
                self._condition.notify_all()


class RWLockedMap:
    def __init__(self):
        self._rw = WriterPreferredRWLock()
        self._data = {}

    def get(self, key, default=None):
        with self._rw.read_lock():
            return self._data.get(key, default)

    def set(self, key, value):
        with self._rw.write_lock():
            self._data[key] = value
```

This is a teaching example illustrating writer-preference policy, not a replacement for battle-tested standard library or system RW locks. Stress testing, cancellation/exception handling, and shutdown rules must be added before production use. Do not nest `read_lock` calls or attempt to upgrade `read_lock` to `write_lock` in this implementation.

## 31. Python Illustration: Immutable Snapshot Map

When reads dominate and writes are rare, a new `dict` can be created per write and published as a read-only mapping. Readers grab the snapshot reference under a brief lock, then access the snapshot outside the lock. The underlying `dict` is never modified after publication.

```python
from threading import Lock
from types import MappingProxyType


class SnapshotMap:
    def __init__(self, initial=None):
        self._publish_lock = Lock()
        self._snapshot = MappingProxyType(dict(initial or {}))

    def snapshot(self):
        with self._publish_lock:
            return self._snapshot

    def get(self, key, default=None):
        view = self.snapshot()
        return view.get(key, default)

    def set(self, key, value):
        with self._publish_lock:
            updated = dict(self._snapshot)
            updated[key] = value
            self._snapshot = MappingProxyType(updated)

    def delete(self, key):
        with self._publish_lock:
            if key not in self._snapshot:
                return False
            updated = dict(self._snapshot)
            del updated[key]
            self._snapshot = MappingProxyType(updated)
            return True
```

Old snapshots stay valid because their backing `dict` is never mutated. A `set`/`delete` copies `O(n)` entries, so this example fits moderately sized maps with low write rates. Persistent hash tries/trees can cut update costs via structural sharing. In Python, a brief lock when acquiring/publishing the snapshot avoids assuming pointer assignment alone provides sufficient synchronization across all runtimes.

## 32. Benchmarking to Choose a Structure

Benchmarks must simulate real workloads instead of calling a single method in a tight loop:

1. Populate data near production scale.
2. Create both uniform key distributions and a separate hot-key scenario.
3. Test multiple read-write ratios, such as 99/1, 90/10, 50/50, and 10/90.
4. Test multiple concurrency levels, from one thread up to target load.
5. Measure throughput and p50/p95/p99 latencies.
6. Measure lock wait time, retry counts, context switches, and CPU utilization.
7. Measure memory allocation, GC pressure, and snapshot retention.
8. Run warm-ups and multiple iterations; separate setup time from measurement time.
9. Verify correctness under load, not just speed benchmarks.
10. Report machine specs, runtime, library versions, and data seeds.

Never draw conclusions about tail latency from a short benchmark. Run long enough to observe bursts, compaction, resizing, GC, and load cycles.

## 33. Interpreting Benchmark Results

Common indicators:

| Observation | Likely cause | Investigation direction |
|---|---|---|
| Throughput plateaus as threads increase | Lock contention or hot key | Shard, shorten critical sections |
| p99 spikes while p50 stays flat | Queueing, lock convoy, or GC | Lock waits, scheduler, allocations |
| RW lock slower than mutex | Read section too short or high overhead | Measure lock hold duration |
| Snapshot reads fast but RAM grows | Many live versions retained | Retention, pinning, structural sharing |
| Sharding improves then plateaus | Hot shard or cross-shard overhead | Hash distribution and key skew |
| Lock-free queue retries heavily | CAS contention / ABA protocol | Compare against mutex queue or batching |
| High throughput but wrong results | Synchronization fails to preserve invariants | Stress tests and linearizability tests |

Speed never compensates for broken semantics. Any structural change must preserve the chosen invariants and consistency contract.

## 34. Decision-Making Examples

**Scenario A: configuration cache.** 99% reads, 1% updates; readers need a consistent snapshot for an entire request; map has a few thousand entries. Immutable snapshot/copy-on-write is a reasonable starting point. Measure copy cost on updates and live snapshot counts.

**Scenario B: per-tenant counters.** 20% reads, 80% writes; tenants evenly distributed. Sharded counters or a sharded map can reduce contention. If short-term approximate counts suffice, per-thread counters merged periodically can work well; if immediate exact counts are required, use atomics/locks per counter.

**Scenario C: pricing table with range queries.** Many readers, few writers, requiring ordered range scans. Persistent B-tree or tree with an RW lock fits to test. If snapshots must stay consistent across multiple range queries, hold one root/version for the entire task.

**Scenario D: job queue.** Multiple producers and multiple consumers. Start with a mutex-protected queue; switch to lock-free MPMC only after measuring that the lock is a bottleneck and verifying memory reclamation.

## 35. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Picking RW lock solely because reads dominate | Overhead may outweigh benefit | Benchmark against a mutex |
| Looking only at R/W ratio | Misses hot keys, range scans, and critical-section duration | Measure operation mix and key skew |
| Relying on GIL for read-modify-write | Lost updates or races on other runtimes | Use explicit locks/atomics |
| Returning snapshot with mutable values inside | Readers see data mutate mid-read | Deep immutability or payload copying |
| Using copy-on-write on huge, frequently written maps | `O(n)` copy per update | Persistent structures, sharding, or mutable maps |
| Sharding by key when all traffic hits one key | One shard still bottlenecks | Hot-key strategies or batching |
| Acquiring multiple shard locks in arbitrary order | Deadlock | Global lock ordering |
| Treating atomic fields as transactions | Multi-field invariants break | Locks/transactions covering invariants |
| Claiming lock-free is always faster | Retries and cache contention can rise | Benchmark on target workload |
| Freeing nodes right after publishing new root | Old readers suffer use-after-free | Refcounts, epochs, hazard pointers, or RCU |
| Ignoring writer starvation | Writes can wait indefinitely | Pick fairness policies and measure wait times |
| Measuring only throughput | Misses p99 spikes and starvation | Measure tail latency and fairness |
| Benchmarking without correctness checks | High speed with corrupt data | Stress tests and invariant checks |

## 36. Practice Exercises

**Exercise 1 — Read ratio.** A system handles 800,000 reads and 200,000 writes. What is the read ratio?

**Hint:** 80%.

**Exercise 2 — Workload.** Why can two systems both at 95% reads still require different structures?

**Hint:** They can differ in critical-section duration, hot keys, payload sizes, range scans, and consistency requirements.

**Exercise 3 — Linearizability.** Can a `get` started after a `put` returned legally return an older value?

**Hint:** No, if both operations target the same linearizable object and no newer write occurred.

**Exercise 4 — RW lock.** Why can reader-preference starve writers?

**Hint:** New readers keep entering and the writer never sees the reader count reach 0.

**Exercise 5 — Copy-on-write.** For an `n`-entry map, what is the additional time/memory complexity order of an update that copies the entire map?

**Hint:** `O(n)` per update.

**Exercise 6 — Persistent tree.** If a balanced tree has height `O(log n)`, how many nodes does path copying typically allocate?

**Hint:** `O(log n)` nodes for a localized update.

**Exercise 7 — Sharding.** Why does sharding not help when all writes target one hot key?

**Hint:** All operations still land on the same shard/lock.

**Exercise 8 — Deadlock.** What can happen when two threads acquire two locks in opposite orders?

**Hint:** A wait cycle and deadlock.

**Exercise 9 — Queue.** One producer and one consumer need a simple queue. Which topology fits?

**Hint:** SPSC.

**Exercise 10 — False sharing.** Why can two separate counters still contend in cache?

**Hint:** They sit on the same cache line, so cache coherence bounces the line between cores.

**Exercise 11 — Benchmarking.** Why measure p99 latency in addition to throughput?

**Hint:** Some operations can wait very long on locks/GC even while average throughput looks good.

**Exercise 12 — Selection.** A configuration cache has 99% reads, rare updates, and needs a consistent snapshot per request. Which approach is worth testing?

**Hint:** Immutable snapshot/copy-on-write or persistent map; measure copy costs and snapshot lifetimes.

## 37. Concurrent Structure Selection Checklist

Before implementing, answer:

1. **Operation mix:** ratio of lookups, inserts, updates, deletes, and range scans?
2. **Key skew:** uniform load or hot keys?
3. **Concurrency:** how many concurrent threads/processes/clients?
4. **Critical section:** how long do operations hold locks?
5. **Consistency:** is linearizability, snapshot consistency, or eventual consistency needed?
6. **Invariants:** do operations update multiple fields/keys together?
7. **Read strategy:** mutex, RW lock, or immutable snapshot?
8. **Write strategy:** exclusive lock, sharding, batching, or ownership?
9. **Structure:** array, hash map, tree, queue, or persistent structure?
10. **Fairness:** is there reader/writer starvation risk?
11. **Lock order:** could acquiring multiple locks cause deadlock?
12. **Memory:** how much RAM do snapshots, copies, and new nodes need?
13. **Reclamation:** how long do old readers retain nodes?
14. **Atomicity:** do atomic primitives cover the required invariants?
15. **Cache behavior:** are there hot cache lines or false sharing?
16. **Benchmarking:** have p50/p95/p99, throughput, and lock waits been measured?
17. **Correctness:** have stress tests and invariant checks run under load?
18. **Fallback:** if complex optimizations cause bugs, does the mutex baseline meet SLAs?

## 38. Summary

**Choose concurrent structures from two requirements: the read-write workload and the consistency level the application demands.** A mutex is a simple baseline for mutable state. An RW lock can raise concurrency for long, frequent reads, yet introduces overhead and fairness concerns. Immutable snapshots, copy-on-write, persistent trees, or RCU fit read-mostly workloads when writer costs and snapshot management are acceptable. Sharding, lock striping, batching, and specialized queues help when writes distribute or data splits into independent regions.

The R/W ratio is only part of the picture. Hot keys, critical-section duration, payloads, thread counts, memory reclamation, and tail latency all shape the decision. Linearizability, snapshot consistency, and eventual consistency are also distinct contracts; throughput cannot be traded for them without defining exactly what readers are permitted to observe.

Start with an easily verifiable design, measure a representative workload, and optimize the actual bottleneck. **A good structure satisfies invariants and consistency contracts first, and then meets target throughput, latency, and memory budgets.**
