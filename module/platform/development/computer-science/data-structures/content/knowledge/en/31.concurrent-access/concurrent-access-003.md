# Whole-Structure Locking, Region Locking, and Contention Trade-offs

## Why Do Data Structures Need Locks?

A data structure typically maintains multiple invariants simultaneously. A linked list must ensure every link points to a valid node; a queue must maintain the proper relationship between head and tail; a hash table must place each item into the appropriate bucket; a search tree must preserve key ordering and parent-child links.

When multiple threads read and update a structure concurrently, operations can interleave. If one thread is modifying a link while another thread reads that link, the reader may observe a half-finished state. If two threads read a value together and both write a new value, an update can be lost.

For example, an element counter is updated by reading, adding one, and writing back. If two threads both read `10`, both compute `11` and write `11`; the final result is `11` even though two insertions occurred. This is a race condition.

A lock allows one thread to enter the critical section at a time. A thread must acquire the lock before accessing protected state and release it after completing the operation. How locks are organized determines the degree of parallelism a data structure can achieve.

Two basic options are:

- **Coarse-grained locking (whole-structure locking):** a single lock protects the entire data structure.
- **Fine-grained locking (region locking):** multiple locks protect independent parts, such as individual buckets, nodes, array segments, or tree regions.

Coarse-grained locking is usually easier to design and verify. Fine-grained locking can allow multiple operations to proceed concurrently, but increases complexity in preserving invariants and coordinating across regions.

## Locks Must Protect Invariants

Before placing locks, identify which state needs protection and which invariants must always hold once an operation completes. The lock scope must cover the entire sequence of reads and writes required to maintain those invariants.

For example, when inserting a node into a singly linked list, the operation may update `prev.next` and `newNode.next`. If we only lock when writing `prev.next` without protecting the identification of `prev` and `newNode.next`, another deletion or insertion could alter the structure between steps.

Similarly, updating a hash table may affect a bucket, the global element count, and the resize state. Locking only the bucket may suffice for modifying the bucket's chain, yet may not suffice for updating a shared counter or replacing the entire bucket array.

An operation is considered atomic at the structure level when other threads observe results as if that operation occurred at a single point in time between invocation and return. This property is commonly called **linearizability**. Using a mutex does not automatically guarantee linearizability: the critical section must cover the exact state changes and the point where the operation takes effect.

## Coarse-Grained Locking

With coarse-grained locking, the data structure has one shared mutex. Every public operation acquires the lock, performs all necessary work, and releases the lock.

Example with a stack:

~~~
push(value):
    lock(mutex)
    items.append(value)
    unlock(mutex)

pop():
    lock(mutex)
    if items is empty:
        unlock(mutex)
        return EMPTY

    value = items.remove_last()
    unlock(mutex)
    return value
~~~

In real code, use automatic unlocking mechanisms such as RAII or `try/finally` so the lock is always released even when errors or exceptions occur.

### Advantages

- **Easy to protect invariants:** all internal state sits under the same lock, so an operation can update multiple fields without coordinating multiple mutexes.
- **Easy to reason about ordering:** two structure-mutating operations cannot run concurrently inside the critical section.
- **Easy to support global operations:** hash table resizing, consistent traversal, or multi-node modifications can run inside a single critical section.
- **Low lock management overhead:** only one lock needs to be created, stored, and managed for the structure.

### Limitations

While one thread holds the lock, every other thread wanting to access the structure must wait, even if they operate on completely independent parts. Therefore, coarse-grained locking can become a bottleneck.

For instance, two threads inserting elements into two different buckets of a hash table still have to queue up for the same mutex. Even a multi-core CPU cannot let these two operations run in parallel inside the critical section.

Coarse-grained locking is usually a reasonable choice when the structure is small, access traffic is low, operations frequently update multiple parts simultaneously, or correctness outweighs parallel scalability.

## Fine-Grained Locking

Fine-grained locking divides a structure into parts that can be accessed independently. Each part has its own lock; an operation acquires only the locks of the regions it needs to modify.

For example, a hash table has multiple buckets. If two keys fall into two different buckets, two threads can update concurrently when each thread holds only the lock for its respective bucket.

~~~
Hash table
+----------+----------+----------+----------+
| Bucket 0 | Bucket 1 | Bucket 2 | Bucket 3 |
| Lock 0   | Lock 1   | Lock 2   | Lock 3   |
+----------+----------+----------+----------+

Thread A: lock Bucket 0 ---- update ---- unlock
Thread B: lock Bucket 2 ---- update ---- unlock

Both operations can proceed concurrently.
~~~

The benefit appears only when operations are genuinely independent. If many threads access a single hot bucket, they still contend for the same lock. If an operation requires multiple regions, it must acquire multiple locks and follow a consistent coordination order.

### Advantages

- **Increased parallelism:** operations on different regions can run concurrently.
- **Reduced unnecessary waiting:** a thread updating one bucket does not have to wait for a thread updating another bucket.
- **Scalable with load:** the number of lock regions can be chosen based on core count, structure size, and access distribution.

### Limitations

- **More locks:** requires allocating, managing, and maintaining many mutexes.
- **Harder cross-region invariants:** moving elements or changing structure may require locking multiple regions.
- **Deadlock risk:** two threads may hold different locks and wait for each other's lock.
- **Harder consistent traversal:** a loop spanning multiple regions may observe state at different points in time.
- **Coordination overhead:** acquiring and releasing multiple locks can cost more than the protected work itself, especially when each operation is tiny.

## Comparing the Two Locking Levels

| Criterion | Coarse-grained locking | Fine-grained locking |
|---|---|---|
| Number of locks | Typically one lock | Multiple locks per bucket, node, or segment |
| Parallelism | Operations needing the lock are serialized | Can run concurrently on independent regions |
| Design and verification | Simpler | More complex |
| Deadlock | Low risk if only one lock is used | Requires lock-ordering rules |
| Multi-region operations | Easy to protect with one lock | Must coordinate multiple locks |
| Bottleneck | One shared lock | Can concentrate at hot regions |
| Best suited for | Low load, small structures, global operations | High load, distributed accesses, independent regions |

There is no single best locking granularity for every structure. Finer locks do not always translate to higher performance. The goal is to choose a scope broad enough to protect invariants, yet not so wide as to block independent operations from running concurrently.

## Example: Bucket-Level Locking in a Hash Table

Suppose a hash table has `C` buckets. The simplest approach is one mutex protecting the entire bucket array. Every lookup, insertion, or deletion acquires this mutex.

With region locking, we can assign one mutex per bucket:

~~~
get(key):
    i = hash(key) mod C
    lock(bucketLock[i])
    result = search(buckets[i], key)
    unlock(bucketLock[i])
    return result

put(key, value):
    i = hash(key) mod C
    lock(bucketLock[i])
    insert_or_update(buckets[i], key, value)
    unlock(bucketLock[i])
~~~

If two keys map to two different buckets, operations can run concurrently. If they map to the same bucket, they must wait for each other to avoid corrupting the bucket's chain or entry list.

### Bucket Locking vs. Lock Striping

A more memory-efficient variant is **lock striping**. Instead of having one mutex per bucket, we maintain `L` locks shared across groups of buckets:

`stripe(key) = hash(key) mod L`

All buckets with the same stripe index share one mutex. This reduces the number of locks when a table has millions of buckets, but can cause contention between two different buckets if they fall into the same stripe.

For example, a table has `1024` buckets and `64` stripes. Each stripe protects `16` buckets on average. Two operations on two different buckets may still wait on each other if both buckets belong to the same stripe.

Increasing `L` generally lowers lock collision probability while increasing memory and management overhead. If key distribution is heavily skewed, certain stripes can become hot even when the total number of stripes is large.

### Hash Table Resizing

Resizing is a global operation: creating a new bucket array and redistributing entries. While migrating data, ordinary operations cannot arbitrarily access half of the old array and half of the new array.

A simple strategy is:

1. Every regular operation acquires exactly one stripe lock before accessing a bucket.
2. Resize acquires all stripe locks in ascending index order.
3. Once all locks are held, allocate or switch to the new bucket array and redistribute entries.
4. Update the reference to the new array.
5. Release the stripe locks in reverse order.

Because resize acquires all locks in the same order, it does not create wait cycles from differing lock orders. Regular operations must acquire their stripe lock before reading the bucket array reference to avoid accessing the structure while resize is replacing it.

This approach is easy to understand, though it can pause all operations during resizing. Implementations requiring higher throughput may use incremental rehashing, versioning, or specialized synchronization mechanisms; these techniques require stricter consistency rules and memory lifecycle management.

## Example: Per-Node Locking in a Linked List

A linked list can be partitioned per node. A common technique is **lock coupling** (or hand-over-hand locking).

When traversing from the current node to the next node, the thread locks the next node first before unlocking the current node. Thus, the next node cannot be deleted or have its link altered in the gap between reading the pointer and protecting that node.

Search pseudocode in a list with a sentinel node:

~~~
search(target):
    lock(head)
    current = head.next

    if current is not null:
        lock(current)
    unlock(head)

    while current is not null:
        if current.key == target:
            unlock(current)
            return FOUND

        next = current.next
        if next is not null:
            lock(next)

        unlock(current)
        current = next

    return NOT_FOUND
~~~

This example assumes all modify/delete operations follow the same locking protocol and that a protected node is not freed before the thread holding its lock finishes accessing it. In garbage-collected languages, object lifecycles still require proper design; in C/C++, locking alone does not solve memory reclamation when another thread still holds a pointer.

### On Insertion or Deletion

To link a new node between `prev` and `current`, the operation must protect both involved nodes and update the links while holding sufficient locks. On deletion, it must prevent other threads from relying on the old link while changing `prev.next`.

Lock coupling can reduce contention compared to a single list-wide lock, yet nearby operations may still wait for one another. A long traversal can also hold a chain of locks for a significant duration if locks are not released properly.

## Other Structures and Lock Scopes

| Structure | Coarse-grained locking | Fine-grained locking |
|---|---|---|
| Stack | One mutex protecting `top` and push/pop operations | Can be sharded, each shard with its own stack; requires coordination when popping across shards |
| Queue | One mutex protecting `head`, `tail`, and empty/full state | Can use separate locks for head and tail in an appropriate design; must carefully handle transitions from empty to non-empty |
| Dynamic array | One mutex protecting data, size, and resize operations | Segment or shard locking; resize still needs global coordination |
| Search tree | One mutex protecting the entire tree | Node or subtree locking; insert/delete and tree rotations require ordered locking |
| Heap | One mutex protecting heap array and element positions | Split into multiple local heaps; extracting the global extremum requires coordination |
| Hash table | One mutex protecting the entire table | Bucket or stripe locking; resize must synchronize multiple regions |

Not all structures are as easy to partition as a hash table. For instance, balancing tree rotations can change parent-child relationships of multiple nodes; popping from a heap can swap element positions from root to leaf. Locking per node without clearly specifying order and the set of protected nodes can leave the structure in an invalid state.

With a queue, separate locks for head and tail can allow enqueue and dequeue to run concurrently in certain designs. However, removing the last element when only one node remains can touch both ends. Size counters and empty/non-empty state transitions also require synchronization. Splitting locks helps only when shared invariants are handled explicitly.

## Contention Trade-offs

**Lock contention** occurs when multiple threads need the same lock at the same time. Threads failing to acquire the lock must wait, yield the CPU, or retry depending on the implementation.

Contention depends on several factors:

- **Concurrent thread count:** the more threads accessing the same region, the higher the wait probability.
- **Critical section length:** the longer a lock is held, the longer other threads must wait.
- **Access distribution:** data concentrated in one bucket or node creates hot spots.
- **Read/write ratio:** read-mostly workloads can benefit from read-write locks if management overhead is not excessive.
- **Cost inside the locked region:** I/O, memory allocation, external function calls, or waiting on events while holding a lock can prolong waiting for all threads.

We can model an operation's time as:

`T_total = T_work + T_lock + T_wait`

Here `T_work` is useful work, `T_lock` is lock acquire/release overhead, and `T_wait` is lock wait time. When critical sections are very short, lock overhead can account for a noticeable share. When a lock is heavily contended, `T_wait` can dwarf `T_work`.

### One Hot Lock Caps Throughput

Suppose every operation needs the same lock and holds it for `t` seconds on average. Even with many CPU cores, the protected region permits only one operation to run at a time. The ideal maximum throughput of this region is bounded by roughly `1/t` operations per second, before accounting for lock overhead and other bottlenecks.

If partitioned into `L` independent regions with uniformly distributed load, multiple regions can serve operations concurrently. Yet if most requests hit a single region, throughput remains capped by that hot lock. Thus, the number of locks alone cannot predict performance; access distribution must be observed.

### Read-Write Lock

A read-write lock permits multiple threads to read concurrently while writes require exclusive access. This mechanism helps when reads are frequent and writes are rare, such as looking up a configuration table or a rarely updated index.

However, read-write locks carry higher overhead than simple mutexes in some environments. If read operations are very short or the write ratio is high, coordination overhead can outweigh the benefit. Reader-preference or writer-preference policies can also cause starvation for the other side. Measure the actual workload before choosing.

## Deadlock and Common Synchronization Bugs

### Deadlock from Wrong Lock Order

Suppose thread A acquires lock `L1` and waits for `L2`, while thread B acquires `L2` and waits for `L1`. Each thread holds one lock and cannot proceed:

~~~
Thread A: lock(L1) ---- wait L2
Thread B: lock(L2) ---- wait L1
             DEADLOCK
~~~

A simple rule is to enforce a **total order** on locks: always acquire the lower-ordered lock first. For example, if both `L2` and `L5` are needed, acquire `L2` before `L5`. All execution paths must follow the same rule, including resize and maintenance operations.

### Holding Locks Too Long

Avoid holding locks while waiting for I/O, network, user input, or calling uncontrolled callbacks. Such tasks take unpredictable amounts of time and block other threads.

Prepare needed data beforehand, hold the lock briefly to check and update state, and release the lock before doing slow work if invariants allow.

### Failing to Release Locks on All Paths

If an early return or exception occurs before unlocking, other threads may remain blocked forever. Use RAII, `defer`, `finally`, or the language's equivalent construct to release locks automatically.

### Reading Data Outside the Protection Scope

If a field is written under a mutex while another thread reads it without acquiring the lock or using a compatible synchronization mechanism, the program still has a data race. All read/write paths must obey the same protection protocol, or use atomic data types with clearly designed memory ordering rules.

### Traversing a Structure While It Changes

An iterator may read a deleted link or pointer. There are three common policies:

- **Hold the lock during the entire traversal:** gives a consistent snapshot but blocks updates for the duration of traversal.
- **Use a snapshot/copy:** iterates over a copy, costing memory and copying overhead while reducing lock hold time on the original structure.
- **Use weakly consistent iterators:** allows observing partial changes over time; the API must clearly document how elements may be skipped or appear.

Do not promise a consistent iterator if the locking design does not guarantee it.

## How to Choose a Locking Granularity

You can start with the following process:

1. **List invariants:** identify which fields and links must change together.
2. **Identify independent access regions:** see whether two operations can run concurrently without touching the same invariants.
3. **Choose the simplest lock scope meeting requirements:** use one lock if operations frequently span multiple regions or load is low.
4. **Measure contention:** record wait times, lock hold times, collision rates, and load distribution across regions.
5. **Split locks at measured bottlenecks:** choose appropriate buckets, nodes, or data segments.
6. **Verify cross-region operations:** define lock acquisition order, resizing, traversal, and error handling.
7. **Test under concurrent load:** verify invariants across many threads performing interleaved insertions, deletions, lookups, and traversals.

If there are only a few concurrent operations, a whole-structure mutex is usually a good starting point. If thread counts are high and operations mostly touch independent regions, region locking can improve throughput. If the workload is read-heavy, consider read-write locks or snapshots after measuring overhead.

## Verifying Correctness

Concurrency testing must verify both results and invariants, because race bugs may surface only under specific execution schedules.

For a region-locked hash table, one can run multiple threads inserting distinct keys and verify:

- Every successfully inserted key appears exactly once.
- Every key can be found via its hash function and corresponding bucket.
- The table-wide element count matches the number of unique keys.
- After resizing, no key is lost or placed in the wrong bucket.
- No thread hangs due to deadlock.

For a queue, if multiple threads push and pop elements, verify that each validly inserted element is popped exactly once and ordering relationships satisfy the queue's contract. For a tree, verify key order, parent-child links, and height/balance according to the tree type after concurrent operations.

Race detectors, stress tests, and repeated runs under varying schedules help uncover bugs. However, running tests multiple times does not prove a program is always correct; synchronization must be designed around clear invariants and operation models.

## Conclusion

Coarse-grained locking reduces design complexity by protecting all state under a single mutex, yet independent operations must wait for one another. Fine-grained locking expands parallelism by letting threads work on different parts, at the cost of managing more locks and carefully protecting cross-region operations.

When choosing lock granularity for arrays, linked lists, stacks, queues, hash tables, or trees, start from the structure's invariants, determine which operations are genuinely independent, and measure contention. The right lock scope is one wide enough to keep the structure valid while allowing independent work to run concurrently.
