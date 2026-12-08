# Protecting Invariants When Multiple Threads Read or Update Concurrently

A data structure often consists of multiple fields that must jointly satisfy certain rules. For a queue, the head pointer, tail pointer, and element count must remain consistent. For a hash table, the buckets, element count, and resizing state must match one another. For a search tree, parent-child relationships and key ordering must be maintained after every insertion or deletion.

When there is only a single thread, we can finish an operation and then check the invariants. When multiple threads read and update concurrently, one thread may observe the structure mid-modification or overwrite another thread's result. Therefore, concurrent data structure design must clearly identify **which state is shared, which invariants must be preserved, and which operations must be observed as a single atomic action**.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we choose structures based on operations, invariants, and time and space costs. For concurrent access, we must also consider synchronization overhead, lock contention, and the ability for multiple threads to make progress simultaneously.

## 1. What Is a Data Structure Invariant?

An invariant is a condition that must hold for any valid state of a data structure. It usually relates multiple fields to one another rather than checking a single variable in isolation.

| Structure | Example invariants |
|---|---|
| Queue | Element count equals number of nodes; head and tail match empty state |
| Doubly linked list | If node x's `next` points to y, then y's `prev` points to x; both ends of the list accurately reflect the nodes |
| Hash table | Each key resides in the appropriate bucket; element counter matches actual key count |
| Search tree | All keys in the left subtree are smaller than the node's key; all keys in the right subtree are larger than the node's key |
| Heap | The key at each parent node is no larger than the keys at its child nodes, for a min-heap |
| Resource pool | Allocated resources do not exceed the limit; a single resource is not granted to two owners simultaneously |

Suppose a queue uses three fields: `head`, `tail`, and `size`. When adding an element to an empty queue, the operation may need to update all three fields. If thread A has set `head` but has not yet updated `tail` and `size`, thread B reading the state at that moment could observe an invalid queue.

Consequently, we must define the **invariant boundary**: which fields must be treated as a single consistent unit. If multiple fields together form one logical state, protecting each field individually may not be enough.

## 2. Distinguishing Concurrent Reads, Concurrent Writes, and Data Races

### 2.1. Multiple Readers Only

Multiple threads can generally read the same structure if the structure is not modified during that time. For example, multiple threads can look up values in an immutable lookup table after the table has been built.

The "read-only" condition must hold across the entire call path. A function that looks like a query on the surface might still mutate statistics counters, a lazy cache, a recently-accessed pointer, or other internal state. If those mutations are not synchronized, read operations can still cause a data race.

### 2.2. At Least One Updating Thread

When one thread writes while another thread reads the same data, or two threads write to the same location, the program needs an appropriate synchronization mechanism. Otherwise, execution order may cause lost updates or cause a reader to see an inconsistent state.

For example, the ordinary increment expression:

~~~cpp
count = count + 1;
~~~

actually consists of reading the value, computing the new value, and writing it back. If two threads execute it concurrently, both may read the same old value and write the same new value; one increment is lost.

### 2.3. Data Race and Race Condition

These two concepts are related but not synonymous:

- A **data race** occurs when multiple threads access the same memory location, at least one access is a write, the accesses are not ordered by an appropriate synchronization mechanism, and not all of them are atomic operations. In C++, a data race leads to undefined behavior.
- A **race condition** is a logic bug in which the outcome depends on the order or timing of thread execution. A program can have no data races and still have a race condition, such as checking a condition and then performing an action later in two separate locked regions.

For instance, checking that `available` is greater than `0` under a lock, releasing the lock, and then acquiring a resource under the lock again can still be wrong: another thread may take the resource between the two steps. The entire "check-then-acquire" operation must be protected as a single logical transaction.

## 3. Atomicity and Linearizability

An operation is **atomic** in an abstract sense if other threads observe it as though the operation occurred entirely at a single point in time. For concurrent data structures, this property is commonly described by **linearizability**.

A linearizable operation can be viewed as having a single point at which it takes effect, lying between when the call starts and when it returns. For example:

- A queue push takes effect at the moment the new node is linked into the structure.
- A pop takes effect at the moment the head element is removed and the queue state is updated.
- A reservation takes effect at the moment the available count is decremented within the same protected region.

Linearizability allows us to reason about a data structure as though operations occurred sequentially in a valid order, even though multiple threads may actually run concurrently.

Not every concurrent API promises linearizability. An API might allow approximate queries or return a snapshot from an earlier point in time. The contract must state clearly what is guaranteed: the latest value, a consistent state at some point in time, or a potentially stale yet safe result.

## 4. Using a Mutex to Protect a Group of State Fields

A mutex (mutual exclusion) allows only one thread into a critical section at a time. Other threads must wait until the lock is released.

A basic pattern in C++ is using RAII: the lock is acquired when the lock-guard object is created and automatically released when the object leaves scope, even if an exception occurs.

The C++ examples in this lesson use synchronization utilities from C++17 and later.

~~~cpp
#include <mutex>

std::mutex mutex;
int count = 0;

void increment() {
    std::lock_guard<std::mutex> lock(mutex);
    ++count;
}

int read_count() {
    std::lock_guard<std::mutex> lock(mutex);
    return count;
}
~~~

In this example, both reads and writes use the same mutex. No thread can read `count` while another thread is updating it under the same lock. Unlocking and reacquiring the same mutex also creates the synchronization relationship needed for the subsequent thread to see changes published by the previous thread.

### 4.1. Protecting a Multi-Field Invariant

Consider an inventory tracking quantities per SKU and the total units stored. The invariant is:

\[
\text{total} = \sum_{\text{sku}} \text{stock[sku]}
\quad\text{and}\quad
\text{stock[sku]} \ge 0.
\]

A reservation operation must check the quantity and then update both the SKU's stock and the total inventory. If the two fields were protected separately, a reading thread might observe one field changed while the other had not yet changed. We use a single shared mutex for all related state:

~~~cpp
#include <mutex>
#include <shared_mutex>
#include <string>
#include <unordered_map>
#include <utility>

class Inventory {
public:
    // Initialize an empty inventory; methods serve as the state access gates.
    bool add(std::string sku, int quantity) {
        if (sku.empty() || quantity <= 0) {
            return false;
        }

        std::unique_lock lock(mutex_);
        stock_[std::move(sku)] += quantity;
        total_ += quantity;
        return true;
    }

    bool reserve(const std::string& sku, int quantity) {
        if (quantity <= 0) {
            return false;
        }

        std::unique_lock lock(mutex_);
        auto it = stock_.find(sku);
        if (it == stock_.end() || it->second < quantity) {
            return false;
        }

        // Check and both updates happen within the same critical section.
        it->second -= quantity;
        total_ -= quantity;
        return true;
    }

    int available(const std::string& sku) const {
        std::shared_lock lock(mutex_);
        auto it = stock_.find(sku);
        return it == stock_.end() ? 0 : it->second;
    }

    int total() const {
        std::shared_lock lock(mutex_);
        return total_;
    }

private:
    mutable std::shared_mutex mutex_;
    std::unordered_map<std::string, int> stock_;
    int total_ = 0;
};
~~~

Updating methods acquire an exclusive lock using `std::unique_lock`. The two query methods `available` and `total` acquire a shared lock using `std::shared_lock`, so multiple queries can run concurrently. When an updating thread holds the exclusive lock, all other queries and updates must wait.

This example assumes quantities and total stock do not exceed `int` limits; production systems need overflow checks and appropriate numeric types. The class does not return references or iterators into `stock_`, as they could be used after the lock is released. If multiple elements need to be traversed, provide a copy/snapshot operation under the lock or a traversal API with a clearly specified lock-holding duration.

### 4.2. Why Not Lock Each Variable Separately?

If `stock_` and `total_` had two separate mutexes, a reading thread could lock `stock_` after it was updated but lock `total_` before the total was updated. The combined read result would not reflect any valid state.

A single shared lock reduces parallelism, but it keeps the invariant simple and easy to prove. One should split locks only after identifying independent parts of state and having a clear strategy for operations that update multiple parts simultaneously.

## 5. When to Use Atomics?

Atomics fit an independent variable or a small state that can be updated with library-supported atomic operations. For example, a request counter:

~~~cpp
#include <atomic>
#include <cstdint>

std::atomic<std::uint64_t> request_count{0};

void record_request() {
    request_count.fetch_add(1, std::memory_order_relaxed);
}

std::uint64_t requests_seen() {
    return request_count.load(std::memory_order_relaxed);
}
~~~

`fetch_add` guarantees that each increment is an atomic read-modify-write, so increments do not overwrite one another. `memory_order_relaxed` is appropriate here because the counter is used solely for statistics; it does not publish other data and is not used to coordinate access.

Atomics do not automatically protect an invariant spanning multiple variables. Suppose we have two atomic variables, `available` and `reserved`. Each variable is updated safely on its own, yet a thread reading between the two updates can still observe their sum mismatching. If a consistent snapshot of the pair is needed, use a shared mutex, a state representation packed into a single sufficiently wide atomic, or a separately designed and proven snapshot protocol.

Do not use `volatile` as a substitute for `atomic` or `mutex`. In C++, `volatile` provides no atomicity, does not eliminate data races, and creates no synchronization relationship between threads.

### 5.1. Memory Ordering at the Necessary Level

Atomic operations can specify different memory ordering levels:

- `relaxed`: ensures the operation on the atomic variable itself is atomic, creating no synchronization ordering for other variables.
- `release` on write and `acquire` on reading the corresponding published value: can establish a synchronization relationship, allowing the reading thread to see operations prior to the release write.
- `seq_cst`: adds a single total consistent order across sequentially consistent operations, generally easier to reason about but potentially higher cost depending on the platform.

Do not choose `relaxed`, `acquire`, or `release` purely for speed without determining which data is being published and what happens-before relationship is needed. For many data structures, a mutex is simpler and less error-prone.

## 6. Avoiding Deadlock When Multiple Locks Are Needed

Deadlock occurs when threads wait for each other in a cycle and no thread can proceed. For example:

1. Thread A holds `mutex_x`, then waits for `mutex_y`.
2. Thread B holds `mutex_y`, then waits for `mutex_x`.
3. Neither A nor B can acquire the remaining lock to finish.

There are two common ways to prevent this:

- Establish a global lock order, such as always acquiring the lock with the smaller ID before the lock with the larger ID.
- Use `std::scoped_lock` to acquire multiple mutexes simultaneously via the standard library's deadlock-avoidance mechanism.

Example:

~~~cpp
#include <mutex>

std::mutex account_a_mutex;
std::mutex account_b_mutex;

void update_both_accounts() {
    std::scoped_lock lock(account_a_mutex, account_b_mutex);
    // Update both accounts within the same critical section.
}
~~~

Avoid calling callbacks with unknown behavior, performing slow I/O, or waiting on another task while holding a lock whenever possible. These actions prolong lock-holding times or introduce hard-to-control wait orders. If external code must be called, consider snapshotting the needed data under the lock, releasing the lock, and then invoking it.

## 7. Using Condition Variables for Structures That Must Wait

A queue may need consuming threads to wait when the queue is empty, or producing threads to wait when the queue reaches capacity. `condition_variable` allows a thread to sleep until the condition has potentially changed.

The actual condition lives in the state protected by the mutex; the condition variable is merely a wake-up mechanism. The wait pattern must recheck the predicate because of possible spurious wakeups or another thread taking the element before the current thread resumes:

~~~cpp
#include <condition_variable>
#include <mutex>
#include <optional>
#include <queue>

class BlockingQueue {
public:
    std::optional<int> pop() {
        std::unique_lock lock(mutex_);
        not_empty_.wait(lock, [this] {
            return closed_ || !items_.empty();
        });

        if (items_.empty()) {
            return std::nullopt; // Queue is closed and no elements remain.
        }

        int value = items_.front();
        items_.pop();
        return value;
    }

    void push(int value) {
        {
            std::lock_guard lock(mutex_);
            if (closed_) {
                return;
            }
            items_.push(value);
        }
        not_empty_.notify_one();
    }

    void close() {
        {
            std::lock_guard lock(mutex_);
            closed_ = true;
        }
        not_empty_.notify_all();
    }

private:
    std::mutex mutex_;
    std::condition_variable not_empty_;
    std::queue<int> items_;
    bool closed_ = false;
};
~~~

In this example, `items_` and `closed_` are always read and written under the same mutex. `wait` temporarily releases the lock while sleeping and reacquires it before checking the predicate. `push` updates the state under the lock and notifies after releasing it; `close` wakes all waiting threads so they can exit.

This is an unbounded queue. If a bounded queue is required, one must add a `not_full` condition, wait when full, and wake producing threads after an element is removed. One must not merely check the queue size outside the lock before inserting, because another thread can alter the size between the two steps.

## 8. Other Strategies for Read-Heavy Data

A shared exclusive lock is usually easy to implement, but can limit parallelism. Several other strategies suit specific access patterns:

### 8.1. Read-Write Lock

`std::shared_mutex` allows multiple threads to hold a shared lock concurrently and requires an exclusive lock for updates. It is helpful when reads are frequent, updates are rare, and read durations are long enough to offset lock management overhead. If critical sections are very short or write thread counts are high, a read-write lock may not outperform a regular mutex. Reader/writer priority policies depend on the implementation; one should not assume writers are always served fairly.

### 8.2. Immutable Data and Snapshots

If data changes in batches but is read heavily, one can build a new version and publish it to readers. Each reader holds a reference to an immutable snapshot; the writer prepares a copy or new structure and swaps the current version. Readers do not lock per query, though writers may incur memory and copy overhead.

### 8.3. Sharding and Region Locking

A hash table can be split into multiple shards, each with its own mutex. Operations on different shards can execute in parallel. However, full-table iteration, resizing, or multi-shard updates require a coordination protocol and an explicit lock order. Splitting locks helps only when operations actually spread across multiple regions.

### 8.4. Lock-Free and Wait-Free

Lock-free algorithms use atomics and compare-and-swap operations to allow at least one thread to make progress under certain conditions; wait-free places a bound on the number of steps per thread. These algorithms can reduce lock waiting, though they are harder to design and verify. For pointer-based lists or trees, node deallocation timing must also be handled: a thread must not read a node already freed by another thread. Techniques such as hazard pointers or epoch-based reclamation solve memory lifecycle issues. Using compare-and-swap alone does not resolve memory safety or the ABA problem.

## 9. Costs and Limits of Synchronization

Synchronization protects correctness, but carries costs:

- **Lock contention:** multiple threads wanting the same mutex force some threads to wait.
- **Long critical sections:** the more work done inside a lock, the longer the wait times.
- **Lock granularity:** one lock for the whole structure is easy to prove but limits parallelism; multiple locks increase parallelism but complicate cross-region operations.
- **Cache coherence:** threads writing to the same variable or adjacent variables can cause cache lines to bounce between CPU cores.
- **Fairness and progress:** a thread can wait a long time if scheduling or lock policies do not ensure fairness.

Amdahl's Law reminds us that the inherently sequential portion limits overall speedup. If every operation must hold a shared mutex most of the time, adding threads will not scale performance proportionally; sometimes it even slows down due to contention.

Big-O complexity of data structure operations remains useful, but must be supplemented with wait costs and thread contention. An `O(1)` hash table lookup can still be slow if every query waits on a global lock. Conversely, an operation doing slightly more computation on immutable data may serve many readers more effectively.

## 10. Design and Verification Process

When making a data structure usable from multiple threads, follow these steps:

1. **List shared state:** data fields, pointers, counters, status flags, and memory accessible by multiple threads.
2. **Write down invariants:** define the relationships that must hold after every public operation.
3. **Identify protection groups:** fields participating in the same invariant generally need the same lock or a proven atomic protocol.
4. **Define the API contract:** which operations are linearizable, whether readers can see stale snapshots, and how long iterators or references live.
5. **Choose the simplest synchronization meeting the contract:** mutex first; read-write lock, atomic, sharding, or lock-free only when access patterns and measurements justify it.
6. **Control lock order and lifecycles:** define acquisition order for multiple locks, avoid external calls inside critical sections, and ensure nodes are not freed while readers still use them.
7. **Test diverse execution schedules:** run multiple readers/writers, test empty/full states and competing updates, and verify invariants after each batch or once threads stop.

Tools like ThreadSanitizer can help detect data races on executed paths. They do not prove the absence of race conditions, deadlocks, or logic errors across all schedules. Testing must be combined with reasoning about invariants and concurrency contracts.

## 11. Takeaways

To allow multiple threads to share a data structure, first identify which invariants must be preserved and which fields together form a valid state. A mutex protects a multi-field state region; a shared mutex permits concurrent readers when no writer is active; atomics suit independent variables and well-defined small state transitions.

A good concurrent operation needs a clear observation contract, such as linearizability or consistent snapshots. Condition variables must wait on predicates protected by a mutex. When multiple locks exist, a consistent lock order or deadlock-avoidance mechanism is required. For read-heavy structures, immutable snapshots and sharding can increase concurrency, while lock-free designs demand careful memory lifecycle management.

Synchronization is part of data structure design: it affects correctness, practical complexity, memory usage, and thread scalability. Start with invariants and a simple, provable mechanism, then measure contention before optimizing.
