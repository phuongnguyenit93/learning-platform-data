# Concurrent Access

## Thread-Safe Structures and Interleavable Operations

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we learn how to organize data using arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Each structure maintains its own invariants so that operations such as search, insert, delete, and traversal produce correct results. When multiple threads access a structure concurrently, operations can interleave in many different orders. An operation that is correct when executed in isolation is not necessarily correct when executed concurrently.

A **thread-safe data structure** allows multiple threads to use it concurrently according to a defined contract while still preserving correctness. To design such a structure, we must understand which operations can interleave, which state is shared, which invariants must be protected, and when an operation is considered to take effect.

## 1. Why Does Interleaving Change the Result?

A thread executes instructions in its own order, but the scheduler can switch the CPU between threads at many points. The instructions of two threads can therefore interleave. Even a single line of source code can be compiled into multiple machine instructions.

Consider a shared counter initially equal to `0`. Two threads both execute `count = count + 1`:

| Step | Thread A | Thread B | Value in memory |
|---:|---|---|---:|
| 1 | Read `count`, getting `0` | | 0 |
| 2 | | Read `count`, getting `0` | 0 |
| 3 | Compute `0 + 1`, prepare to write `1` | | 0 |
| 4 | | Compute `0 + 1`, prepare to write `1` | 0 |
| 5 | Write `1` | | 1 |
| 6 | | Write `1` | 1 |

The final result is `1`, whereas if the two increments were executed sequentially, the result would have to be `2`. This is a **lost update**. The cause is that reading, computing, and writing do not form a single atomic operation.

In this example, the increment is a read-modify-write operation. Ensuring only that each individual read and write is safe is not enough to protect the entire increment. An API-level operation may consist of multiple machine steps and requires a synchronization mechanism so that another thread cannot interfere between those steps and alter the result.

### 1.1. Data Race and Race Condition

Two concepts are often confused:

- A **data race** is a conflict between operations on the same memory location: there are at least two operations that can occur concurrently, at least one is a non-atomic write, and there is no *happens-before* relationship ordering them. In C++, a data race causes undefined behavior.
- A **race condition** is a logic bug in which the outcome depends on the order or timing of operations. A race condition can exist even when every individual variable is accessed atomically and there is no language-level data race.

For example, check-then-act: a thread checks `queue.empty()` and then calls `pop()`. If another thread removes the last element after the check, the first thread may call `pop()` on an empty queue. Each individual operation may be protected, but the "check then pop" sequence is still unsafe if it is not executed as a single synchronized unit.

## 2. Invariants and the Contract of a Thread-Safe Structure

An invariant is a condition that must hold for a valid state of a data structure. A few examples:

- **Stack:** elements are added and removed according to the last-in, first-out (LIFO) principle; `pop` must not remove an element when the stack is empty.
- **Queue:** removal order follows insertion order (FIFO); the head and tail indices must be consistent with the element count.
- **Linked list:** `next` and `prev` links must point to valid nodes; the head node, tail node, and size must remain in sync.
- **Hash table:** keys must reside in the bucket matching the hash function; the element count and bucket states must reflect the same table version.
- **Search tree:** the ordering relationship between a parent node and its subtrees must be maintained; balanced trees must update heights or balance factors properly after rotations.
- **Heap:** each parent node must satisfy the priority relationship with its child nodes; element positions and indices must be updated together.

When an operation modifies multiple fields, those fields usually form a shared invariant. If a thread observes the state mid-update, it may see the structure in an invalid state. The synchronization mechanism must prevent unsafe observation or modification during that state transition.

A thread-safe API needs to state clearly:

1. Which methods may be called concurrently?
2. Can multiple threads read or modify concurrently?
3. Which operations are guaranteed atomic at the API level?
4. When the structure is empty, full, or closed, what do methods return or how do they wait?
5. Do returned iterators, pointers, or references remain valid when another thread updates the structure?

One should not conclude that an entire structure is safe just because a single method uses an atomic or a mutex. The contract must cover the combinations of operations that callers actually use.

## 3. Atomicity, Visibility, and Memory Ordering

### 3.1. Atomicity

An atomic operation is observed as an indivisible unit by competing operations according to its contract. For example, an atomic counter can be incremented without losing updates:

```cpp
#include <atomic>

std::atomic<int> count{0};

void worker() {
    count.fetch_add(1, std::memory_order_relaxed);
}
```

`fetch_add` performs the increment as an atomic operation. `memory_order_relaxed` still guarantees that updates to `count` itself are atomic and follow a single consistent modification order for that variable. It does not establish a synchronization relationship to publish other data.

If a counter is used only for counting occurrences and does not control reads/writes of other data, relaxed ordering may suffice. If a thread uses an atomic variable to signal that other data is ready, an appropriate synchronization mechanism and memory order must be chosen; merely incrementing or writing an atomic variable does not automatically make all related data safe.

### 3.2. Visibility

A thread writing data and another thread reading that data need an appropriate synchronization relationship to ensure the reading thread sees the published data under the language's memory model. A mutex typically provides this relationship: an unlock operation and the subsequent successful lock on the same mutex establish a *happens-before* relationship for the protected operations.

Thus, a mutex both prevents multiple threads from modifying the state region inside a critical section simultaneously and ensures that threads observe updates in a guaranteed order. One should not try to replace a mutex with an ordinary boolean flag; that flag may be non-atomic and fail to establish the required visibility relationship.

### 3.3. Serializability and Linearizability

A concurrent execution history is considered **linearizable** if every completed operation can be viewed as having occurred at a single point in time between when the operation started and when it returned its result, while preserving the real-time order of non-overlapping operations.

That abstract point in time is called the **linearization point**. For example, with a queue protected by a mutex, `push` can be considered to take effect when the element is added to the queue inside the locked region; `pop` takes effect when the element is retrieved and removed from the queue inside the locked region.

Linearizability is a strong and useful way to specify shared data structures: callers can reason about results as if operations occurred sequentially in a valid order. A structure that only guarantees memory safety without clearly defining observation order can still surprise the application.

## 4. Protection with a Mutex

A mutex (mutual exclusion) allows at most one thread to hold the lock at a time. The code accessing shared state lies inside the **critical section**. While one thread holds the mutex, other threads attempting to acquire the same lock must wait.

```cpp
#include <mutex>

class Counter {
public:
    void increment() {
        std::lock_guard<std::mutex> lock(mutex_);
        ++value_;
    }

    int get() const {
        std::lock_guard<std::mutex> lock(mutex_);
        return value_;
    }

private:
    mutable std::mutex mutex_;
    int value_ = 0;
};
```

`std::lock_guard` locks the mutex upon construction and automatically unlocks it when the object goes out of scope, even if an exception is thrown. This is the RAII technique, which helps avoid forgetting to unlock. The `mutable` keyword allows the logically `const` `get()` method to still lock the mutex to read state safely.

Important rules when using a mutex:

- Every access to the same protected state must follow the same locking protocol. A reading thread that bypasses the mutex can still create a data race.
- Keep critical sections short and perform only the necessary work while holding the lock.
- Avoid calling external code, untrusted callbacks, or slow I/O operations while holding a lock if possible, because they prolong wait times and may call back into the structure.
- Use RAII (`lock_guard`, `unique_lock`) instead of manual lock/unlock across complex exit paths.
- Do not return pointers or references to internal data after unlocking if another thread can delete or move that data.

A single mutex for the entire structure is easy to prove correct, but it also serializes operations. As thread count grows, lock contention can become a bottleneck.

## 5. Example: Thread-Safe Queue

A queue is a suitable structure for illustration because both basic operations, `push` and `pop`, mutate state. The version below uses a mutex to protect the queue and a condition variable so that a consuming thread can wait when the queue is empty.

```cpp
#include <condition_variable>
#include <mutex>
#include <queue>

class ConcurrentQueue {
public:
    void push(int value) {
        {
            std::lock_guard<std::mutex> lock(mutex_);
            queue_.push(value);
        }
        condition_.notify_one();
    }

    int wait_pop() {
        std::unique_lock<std::mutex> lock(mutex_);
        condition_.wait(lock, [this] {
            return !queue_.empty();
        });

        int value = queue_.front();
        queue_.pop();
        return value;
    }

    bool try_pop(int& value) {
        std::lock_guard<std::mutex> lock(mutex_);
        if (queue_.empty()) {
            return false;
        }

        value = queue_.front();
        queue_.pop();
        return true;
    }

private:
    std::mutex mutex_;
    std::condition_variable condition_;
    std::queue<int> queue_;
};
```

In this example:

- `push` locks the mutex before adding the element, then unlocks before calling `notify_one()` to wake one waiting thread.
- `wait_pop` uses `unique_lock` because `condition_variable::wait` needs to temporarily release the lock while waiting and reacquire it before continuing.
- The wait condition is written as the predicate `!queue_.empty()`. The predicate is rechecked after waking up because a thread may experience a spurious wakeup or another thread may have already taken the element.
- `try_pop` does not wait; it returns `false` if the queue is empty at the time of checking under the lock.

The mutex protects the queue's invariant: checking emptiness, reading the front element, and removing the element are performed within the same locked region. If `empty()` and `pop()` were split into two independent calls, another thread could modify the queue between the two calls.

This is an unbounded queue and does not yet have a shutdown protocol. In a real application, one must also define what happens when the system stops: having a `closed` flag, notifying all waiting threads with `notify_all`, and defining whether `wait_pop` returns a completion status or throws an exception. Threads should not be left waiting indefinitely when no producers remain.

## 6. Lock Granularity and Performance Impact

### 6.1. Whole-Structure Locking

One mutex protecting the entire structure simplifies correctness proofs. For example, a hash table only needs to lock one mutex for `find`, `insert`, `erase`, and `resize`. This approach works well when load is not too high or operations inside the locked region are very short.

The downside is that independent operations also have to wait for each other. Two threads looking up two different keys in the hash table can still be serialized even though they do not logically conflict.

### 6.2. Bucket-Level or Region-Level Locking

A structure can be partitioned into multiple regions with separate locks for each region. For example, a hash table can use one mutex per bucket group; operations on different buckets can proceed concurrently. A linked list can use per-node or per-segment locking (lock coupling / hand-over-hand locking).

Finer-grained locks increase parallelism, but make the design more complex:

- An operation may need multiple locks, introducing the risk of deadlock.
- Resizing a hash table may have to coordinate across multiple buckets and block other operations while moving data.
- Deleting a node in a list may invalidate a pointer that another thread is reading.
- A balanced tree may have to update multiple nodes during rotations, so lock boundaries must protect both parent-child relationships and balance invariants.

Lock granularity should be chosen based on measured access patterns. Starting with simple locking usually helps verify correctness, and only afterward splitting locks when contention actually impacts performance.

### 6.3. Read-Write Lock

A read-write lock allows multiple threads to read concurrently, while requiring an exclusive lock for writes. It is useful when reads vastly outnumber writes and read operations are long enough to offset lock management overhead.

However, a read-write lock is not always faster than a mutex. If operations are very short, read-locking overhead can exceed the parallelism benefit. Reader-preference or writer-preference policies can also cause one side to wait a long time (starvation). One must check the fairness guarantees of the library being used.

## 7. Common Synchronization Bugs

### 7.1. Deadlock

Deadlock occurs when threads wait for each other in a cycle. For example:

1. Thread A locks `mutexA`, then waits for `mutexB`.
2. Thread B locks `mutexB`, then waits for `mutexA`.
3. Neither thread can proceed to release its lock.

One prevention method is to establish a global lock order: all threads always acquire `mutexA` before `mutexB`. With multiple mutexes, `std::scoped_lock` or `std::lock` can help acquire multiple locks in a deadlock-avoidance manner in appropriate situations.

### 7.2. Starvation and Livelock

- **Starvation:** a thread is repeatedly denied CPU time or fails to acquire a lock because other threads are always given priority.
- **Livelock:** threads remain active and continuously react to each other, yet make no useful progress. For example, two threads repeatedly release locks and retry in lockstep.

Backoff, fair scheduling policies, or changing the synchronization protocol can mitigate these issues, though no single solution fits every system.

### 7.3. Holding Locks Too Long or Invoking Callbacks While Locked

A slow operation inside a critical section forces all threads needing the same lock to wait. A callback may call back into the structure itself or acquire another lock, creating hard-to-detect deadlocks. If external code must be executed, it is usually best to copy the necessary data inside the locked region, unlock, and then invoke the callback.

### 7.4. Returning References After Unlocking

Suppose `find(key)` locks a hash table, finds the element, and returns a pointer to the value. After the function unlocks, another thread may delete the element or resize the table, invalidating the pointer. Safer APIs can return a copy, a lifecycle-managed handle, or provide a callback executed within the lock scope under a clear contract.

## 8. Lock-Free Data Structures

Some structures use atomics and compare-and-swap (CAS) to update state without using conventional mutexes. CAS checks the current value; if it still equals the expected value, it replaces it with the new value as an atomic operation; otherwise it reports failure so the thread retries.

```cpp
#include <atomic>

std::atomic<unsigned> value{0};

void add_one() {
    unsigned expected = value.load();
    while (!value.compare_exchange_weak(expected, expected + 1)) {
        // On failure, expected is updated to the current value.
        // Retry with the new value.
    }
}
```

This snippet illustrates a CAS loop for a counter. `compare_exchange_weak` can fail spuriously, so the loop must retry. Default overloads use sequentially consistent memory ordering; when optimizing, only change memory ordering after proving the synchronization requirements.

Using `std::atomic` does not automatically guarantee that operations are implemented purely with lock-free hardware instructions on every platform. If an application depends on that property, check `is_lock_free()` or the characteristics of the atomic type on the target deployment platform.

Lock-free does not mean immune to slowdowns or bugs. A CAS loop may have to retry many times under high contention. Distinguish:

- **Obstruction-free:** an operation can complete if executed in isolation for long enough.
- **Lock-free:** within a finite period, the system guarantees at least one thread completes an operation; an individual thread may still have to retry indefinitely.
- **Wait-free:** every operation completes within a bounded finite number of steps, regardless of how other threads behave.

Wait-free is generally harder to design than lock-free. One should not call a structure lock-free merely because it uses CAS; the progress property of the entire algorithm must be proven.

### 8.1. The ABA Problem

In pointer- and CAS-based algorithms, a thread may read pointer `A` and pause, while another thread changes the structure from `A` to `B` and back to an address with value `A`. When the first thread resumes, CAS only sees that the pointer value is still `A` and may falsely conclude that the state has not changed. This is the ABA problem.

Techniques to reduce ABA risk include attaching a version counter to the pointer, using a tagged pointer, or designing an appropriate ownership protocol. Yet another problem remains: a node must not be freed while another thread may still read it. Hazard pointers, epoch-based reclamation, and similar lifecycle management mechanisms defer deallocation until no thread can access the node.

Therefore, a lock-free stack or queue does not just need correct CAS; it also needs safe pointer handling, node lifecycles, ABA handling, memory ordering, and algorithmic progress. For most applications, a mutex is easier to verify and fast enough.

## 9. Concurrency Strategies by Structure

| Structure | Contention-prone state region | Safe starting point | Optimization considerations |
|---|---|---|---|
| Array / dynamic vector | Size, allocated buffer, elements during updates | One mutex protecting structural changes and conflicting accesses | Writes to different elements can be independent if structure does not change and no special representation is used; resize/reallocate needs coordination |
| Linked list | `next`/`prev` pointers, head, tail, size | Lock the entire list | Per-node locking needs lifecycle protection and lock acquisition ordering |
| Stack | Top and link of the top node | Mutex around `push` and `pop` | Lock-free stack needs ABA handling and node reclamation |
| Queue | Head, tail, element count, or buffer region | Mutex and condition variable | Multi-producer/consumer queues need clear queue closing and waiting behavior |
| Hash table | Buckets, element count, resize state | Whole-table mutex | Bucket locking and resize protocol must be consistent |
| Search tree | Parent-child links, keys, height/balance | Mutex around tree operations | Tree rotations modify multiple links; hierarchical locking needs care |
| Heap | Element array, element positions, priority relation | Mutex around insert/pop operations | One operation often modifies multiple positions along a path in the heap |
| Graph | Adjacency lists, vertex/edge sets, and indices | Graph-level or region-level lock | Must define whether edge add/remove updates both endpoints |

Another option is **immutability**: once created, the structure is not modified. Multiple threads can read the same version without needing write locks. When an update is needed, the program creates a new version and publishes a reference to it using an appropriate synchronization mechanism. This approach is useful for configuration, lookup tables, and read-heavy, write-rare data; in exchange, it can cost memory and copying or structural-sharing overhead.

## 10. Testing Thread-Safe Structures

Ordinary sequential testing is not enough to catch all interleaving bugs. Some useful testing approaches:

1. **Invariant checking:** after each operation, verify that size, links, key ordering, or heap properties remain valid. In test environments, a `validate()` function can be provided.
2. **Stress testing:** run multiple producer and consumer threads with a large number of operations, record the total elements inserted and removed, and compare the results.
3. **Schedule control:** use barriers, latches, or test hooks to force two threads to pause at specific points, reproducing check-then-act or deadlock scenarios.
4. **ThreadSanitizer:** a tool that detects many data races in C/C++ programs when run with an instrumented build.
5. **Linearizability checking:** record the start/end timestamps and results of operations, then check whether the history can be explained by a valid sequential order.
6. **Load benchmarking:** measure throughput, latency, lock wait times, and CAS retry rates across different thread counts.

Stress tests do not prove a structure is always correct, because they explore only a tiny fraction of possible execution schedules. Data-race detectors also do not catch every logical race condition. One must combine invariant checking, synchronization protocol analysis, and controlled testing.

## 11. Complexity with Multiple Threads

In the sequential model, we usually analyze time in terms of the number of elements `n`. For concurrent structures, we must also consider thread count `p`, lock hold duration, contention, retry counts, and synchronization overhead.

| Organization | Correctness and performance characteristics |
|---|---|
| Single mutex for whole structure | Easy to protect invariants; competing operations are serialized; throughput may be bounded by the critical section |
| Bucket/region locking | Allows non-conflicting operations to run concurrently; increases management overhead and complexity when operations span multiple regions |
| Read-write lock | Allows multiple readers; writers need exclusive access and may starve depending on policy |
| Atomic/CAS | Avoids mutual exclusion locks for specific operations; incurs retry and cache-coherence costs and requires memory/lifecycle proofs |
| Immutable structure | Multiple readers are simple and safe; updates create new versions, potentially increasing memory cost |

One cannot deduce throughput by taking sequential complexity and dividing by the number of threads. If all threads must pass through the same mutex, work inside the critical section still executes sequentially. If operations frequently touch the same cache line, cache coherence mechanisms can also degrade performance even without a mutex.

A useful mental model is separating time into parallelizable work and work that must be sequential. When the sequential portion accounts for a large fraction, adding threads yields diminishing returns. Therefore, good design must minimize shared regions, keep critical sections short, and choose a data partitioning scheme suited to the access pattern.

## 12. Design Process

When turning a sequential data structure into a shared one, follow this sequence:

1. Write down the invariants and valid states of the structure clearly.
2. List the public operations and the state each operation reads and modifies.
3. Identify which operation combinations must be atomic at the API level, such as checking emptiness and popping an element.
4. Choose the simplest mechanism that can be proven correct: mutex, read-write lock, atomic, or immutable structure.
5. Identify linearization points and inter-thread visibility rules.
6. Define lifecycles: iterators, pointers, references, closing operations, and behavior when a queue is empty.
7. Check for deadlock, starvation, livelock, exceptions, and early exit paths.
8. Test across many interleaving schedules, check invariants, and benchmark under representative load.

A thread-safe data structure must preserve its invariants even when operations from multiple threads interleave. A mutex is usually a good starting point because it provides clear critical sections and synchronization relationships. Atomics, partitioned locking, and lock-free algorithms can increase parallelism, but require stricter contracts and proofs. Choose the design based on actual operations, contention levels, and the application's progress requirements.
