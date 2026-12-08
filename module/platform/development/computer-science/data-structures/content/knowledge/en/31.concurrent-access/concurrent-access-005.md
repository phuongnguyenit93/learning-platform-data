# Atomic Operations and Linearization Points

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we build data structures using arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. When multiple threads access a structure concurrently, each operation can interleave with operations from other threads. A seemingly simple read, compute, and write sequence can produce wrong results if two threads execute it concurrently on shared state.

To design concurrent data structures, we must determine which operations must be treated as indivisible actions and at what point those operations take effect in the shared history. **Atomicity** describes an effect that cannot be observed as partially completed; the **linearization point** identifies the logical moment at which a concurrent operation is considered to have occurred. Together, these two concepts help us verify whether a concurrent data structure can be understood as a valid sequential structure.

## 1. Problems When Multiple Threads Update Data Concurrently

Suppose a shared counter has an initial value of 0. Two threads concurrently perform an increment by one:

~~~text
Thread A                 Thread B
--------                 --------
read count = 0
                         read count = 0
compute 0 + 1
                         compute 0 + 1
write count = 1
                         write count = 1
~~~

We expect the final result to be 2, yet the actual result can be 1. An increment usually involves three steps: reading the value, computing the new value, and writing it back. When the steps of two threads interleave, one update can overwrite the other. This phenomenon is called a **lost update**.

Another issue is that a thread may observe an invalid intermediate state. For example, a money transfer operation must decrease account A's balance and increase account B's balance. If the two updates are not protected as a single logical transaction, another thread can read the state after A has been debited but before B is credited.

Common bugs include:

- **Race condition:** the outcome depends on the interleaving order of concurrent operations.
- **Data race:** two threads access the same memory region, at least one access is a write, without proper synchronization; in C++, this is undefined behavior.
- **Lost update:** one update overwrites the result of another update.
- **Reading inconsistent state:** a thread sees partial changes of a multi-step operation.

Not every race condition is a data race under a language's formal definition. For example, two operations on separate atomic variables may have no data race and yet produce an incorrect logical result if the data structure's invariant is not protected.

## 2. What Is Atomicity?

An operation is **atomic** when, to observing threads, its effect appears as if the operation happened at a single moment in time. No thread can observe half of that operation's update.

For example, an atomic counter increment has an effect equivalent to reading the current value, adding one, and publishing the result in a single step that cannot be interrupted by another increment.

Three levels must be distinguished:

1. **Atomic machine instruction:** the processor provides an indivisible operation on a given memory location.
2. **Atomic operation on a variable:** the API or language guarantees that reads, writes, or read-modify-write operations on the variable are synchronized by defined rules.
3. **Atomic data structure operation:** an abstract-level operation such as `push`, `pop`, `enqueue`, or `remove` has a single logical effect visible to all threads.

An atomic machine instruction does not automatically make an entire multi-instruction algorithm atomic. Similarly, using an atomic variable as an index is not enough to ensure all invariants of an array or queue are preserved.

For instance, if a hash table stores keys in one array and slot states in another array, updating each field individually with atomics can still let a reader observe an "occupied" state before the key is initialized. One must design the publication order or synchronize the entire state transition.

## 3. Linearization Points

A concurrent operation typically spans a time interval from when it is called to when it returns a result:

- **Invocation:** the thread begins calling the operation.
- **Response:** the operation finishes and returns a result.
- **Linearization point:** a point in time between invocation and response at which the operation is considered to take effect in the sequential model.

A linearization point may be an atomic instruction, a pointer update, a state change under a mutex, or a read confirming a condition. It does not have to be when the function starts, when it ends, or when the thread is scheduled on a CPU.

For example, in a stack push using CAS, the linearization point is typically the successful compare-and-swap that updates the stack top pointer. Before that CAS, the new node is not yet part of the stack; after that CAS, the node is published and other operations must treat it as part of the stack.

Linearization points help turn a complex execution history into a logical order. Even when two operations overlap in time, we can order them by their linearization points to verify the results.

## 4. Linearizability

A data structure is **linearizable** if every concurrent execution history of it can be explained by a valid sequential history while preserving the real-time relationship between non-overlapping operations.

There are two core requirements:

1. **Conform to the sequential specification:** when operations are ordered by their linearization points, the results must match a valid sequential sequence of operations for that data structure.
2. **Respect real-time order:** if operation A returns before operation B begins, A must appear before B in the corresponding sequential order.

If two operations overlap, their logical order may be chosen according to their linearization points, provided the results match the specification.

For example, a stack is initially empty. Thread A calls `push(5)`, while thread B calls `pop()` and receives 5. If the two operations overlap, we can place the linearization point of `push` before the linearization point of `pop`. The history is then equivalent to:

~~~text
push(5)
pop() -> 5
~~~

This is a valid sequential history.

Conversely, if `push(5)` has already returned and another thread subsequently starts `pop()`, yet `pop()` returns empty, that history cannot be linearized under a standard stack specification. No sequential order both respects real-time order and explains this result.

Linearizability is a **safety** property: it states that no observed result violates the sequential specification. It does not by itself guarantee that operations will complete; an algorithm can be linearizable and still leave a thread waiting indefinitely.

## 5. Example: Atomic Counter

In C++, ordinary increments on a shared integer variable are not automatically atomic. One can use `std::atomic` and a read-modify-write operation:

~~~cpp
#include <atomic>

std::atomic<int> count{0};

int increment() {
    int previous = count.fetch_add(1, std::memory_order_relaxed);
    return previous + 1;
}
~~~

`fetch_add` reads the old value, adds one, and updates the variable as an atomic operation. If two threads call `increment` concurrently, each `fetch_add` receives a distinct old value according to the atomic variable's modification order.

The **linearization point** of `increment` is the `fetch_add` operation. Before that point, the increment has not taken effect; after that point, the counter value has increased by exactly one.

In this example, `memory_order_relaxed` ensures operations on `count` are atomic and modifications of `count` itself have a consistent order. It creates no synchronization ordering for other data. If the counter is used solely to tally occurrences, `relaxed` is usually sufficient. If incrementing the counter also publishes other data to reading threads, the synchronization relationship must be analyzed separately.

An atomic increment also does not automatically protect an invariant spanning multiple variables. For instance, if an operation must simultaneously update `count` and a total sum, two separate `fetch_add` calls still allow another thread to observe the state between the two updates. When atomicity across a group of fields is required, we must use a mutex, a packed representation with CAS, or an appropriate synchronization protocol.

## 6. Example: Stack Using a Mutex

A simple way to build a linearizable stack is to protect its operations with a mutex. Only one thread executes the critical section at a time.

~~~cpp
#include <deque>
#include <mutex>
#include <optional>

class ConcurrentStack {
private:
    std::mutex mutex_;
    std::deque<int> items_;

public:
    void push(int value) {
        std::lock_guard<std::mutex> guard(mutex_);
        items_.push_back(value);
    }

    std::optional<int> pop() {
        std::lock_guard<std::mutex> guard(mutex_);

        if (items_.empty()) {
            return std::nullopt;
        }

        int value = items_.back();
        items_.pop_back();
        return value;
    }
};
~~~

When `push` succeeds, the linearization point is when the element is appended to the back of the deque inside the critical section. When `pop` succeeds, the linearization point is when the top element is removed. If `pop` returns empty, the linearization point is when the stack is observed to be empty while still holding the mutex.

Because the mutex makes critical sections mutually exclusive, operations are ordered into a non-overlapping sequence at the point of state updates. That order corresponds to a valid sequential stack history.

The advantage of this approach is that it is easy to understand and verify. The cost is that threads may wait on the mutex, and a thread stalled while holding the lock can block other threads. Nevertheless, for many applications, a simple lock-based design is the right choice before turning to lock-free algorithms.

## 7. Example: Linearization Points in a Lock-Free Stack

A lock-free stack typically uses an atomic pointer pointing to the top node. `push` allocates a new node, sets its `next` pointer to the current top, and uses compare-and-swap (CAS) to update the top.

~~~cpp
#include <atomic>

struct Node {
    int value;
    Node* next;
};

std::atomic<Node*> top{nullptr};

void push(int value) {
    Node* node = new Node{value, nullptr};

    node->next = top.load(std::memory_order_relaxed);

    while (!top.compare_exchange_weak(
        node->next,
        node,
        std::memory_order_release,
        std::memory_order_relaxed
    )) {
        // On failure, node->next is updated to the current top.
        // Retry with the new top.
    }
}
~~~

If two threads push concurrently, both may read the same old top. Only one CAS can succeed with that expected value. The other thread's CAS fails, receives the new `top` value, and retries. Thus, both threads' nodes are eventually linked into the stack without overwriting one another.

**The linearization point of each `push` is the successful CAS.** Failed CAS attempts do not alter `top` and are not linearization points of the push operation.

This example illustrates only the `push` part of a stack. A complete stack implementation also needs `pop` and safe node lifecycle management. A node cannot be arbitrarily freed right after being popped if another thread might still be reading it. Techniques such as hazard pointers, epoch-based reclamation, or suitable reference-counting schemes are used to avoid accessing freed memory.

## 8. CAS and Success/Failure States

CAS is usually described with three components:

- Expected value (`expected`): the value the thread believes the variable holds.
- Desired value (`desired`): the value to write if the expectation still holds.
- Result: succeeds if the current value equals `expected`; on failure, the operation usually updates `expected` with the current value.

CAS helps build read-modify-write operations without exclusive locks. However, a CAS loop must be designed to handle continuously changing state:

~~~text
repeat:
    read current state
    compute new state from current state
    if CAS(current state, new state) succeeds:
        complete operation
    if failed:
        refresh observation and retry
~~~

A successful CAS is typically the linearization point for an update operation. Yet not every CAS algorithm is correct merely because it uses CAS. One must prove that:

1. The new value is computed from a valid current state.
2. CAS publishes only state transitions permitted by the specification.
3. When CAS fails, the algorithm recomputes from the new state instead of using stale data.
4. Referenced nodes or objects remain alive throughout their usage window.

CAS can fail many times under high contention. That is not necessarily a logic bug; it is part of the retry mechanism. However, the loop can burn CPU and an individual thread can be delayed for a long time.

## 9. The ABA Problem

In pointer-based lock-free structures, a subtle bug is **ABA**. Suppose thread A reads `top` having address X and prepares a CAS. Meanwhile:

1. Thread B pops the node at X from the stack.
2. Node X is freed or reused.
3. Another node is allocated at the exact same address X.
4. `top` once again holds address X.

When thread A executes CAS, the pointer value is still X, so CAS can succeed even though the state changed through intermediate steps. Thread A mistakenly assumes the state never changed.

Some ways to handle this:

- **Tagged pointer:** pair the pointer with a version counter; increment the version on each update so CAS distinguishes old X from new X.
- **Hazard pointer:** threads publish the nodes they are currently using; a node is not freed while a hazard reference points to it.
- **Epoch-based reclamation:** defer freeing nodes until no thread can still hold references from an old epoch.
- **Reference counting:** track live reference counts, if the data model and overhead permit.

Even adding a version counter requires considering counter bit-width, pointer packing, and platform atomic support. Memory management is part of the correctness of lock-free structures, not an ignorable detail.

## 10. Linearization Points of a Queue

A queue has two basic operations: `enqueue` adds an element at the tail, and `dequeue` removes an element from the head. For a mutex-based queue, linearization points are clear:

| Operation | Case | Linearization point |
|---|---|---|
| `enqueue(x)` | Success | When `x` is appended to the queue tail inside the critical section |
| `dequeue()` | Element present | When the head element is removed |
| `dequeue()` | Queue empty | When the queue is observed empty while holding the mutex |
| `peek()` | Element present | When the head element is read under proper synchronization |
| `peek()` | Queue empty | When the queue is confirmed empty under proper synchronization |

A lock-free queue may have different linearization points than a mutex-based queue. For instance, a linked queue algorithm might use CAS to link a node at the tail; the successful linking CAS is the linearization point of `enqueue`. For `dequeue`, the algorithm might need CAS to advance the head pointer; the successful CAS logically removes the node from the queue.

One should not guess linearization points solely from an operation's name or the line of a read instruction. One must examine the entire algorithm, success/failure conditions, and the state observable by other threads.

## 11. The Linearization Point Is Not Necessarily the Final Instruction

A function may continue doing work after the operation has logically taken effect. For instance, an insertion may succeed at its CAS, then write logs, update statistics counters, or release auxiliary resources. As long as subsequent work does not alter the abstract result of the operation, the linearization point can still be that earlier CAS.

Conversely, a function may read multiple fields before deciding what to return. If there is no single point at which the read results can be explained as a single valid state, that function may not be linearizable even if every individual variable read is atomic.

For read-only operations, the linearization point is typically the read or state verification on which the result is based. However, if an operation reads multiple locations that can change concurrently, a snapshot technique or validation protocol is needed to prove that the values belong to the same logical state.

A useful sanity check is to ask: "Can we point to a moment within the call's interval such that if the operation occurred right then, all observed outcomes would be valid?" If not, we do not yet have a complete linearizability argument.

## 12. Linearizability and Related Concepts

Several concurrency properties are frequently confused:

| Concept | What it guarantees |
|---|---|
| Atomicity | An operation's effect is not observed as an incomplete state |
| Linearizability | Each operation can be placed at a point within its call interval, and the history obeys the sequential specification and real-time order |
| Sequential consistency | There exists a global order consistent with each thread's program order; it does not have to preserve all real-time relationships between non-overlapping operations |
| Thread safety | A structure has rules for safe concurrent use according to its contract; the exact guarantee level must be specified |
| Lock-free | System-wide progress guarantee: within a finite total number of steps, some operation completes, even if an individual thread may be delayed |
| Wait-free | Every operation completes within a bounded finite number of steps, independent of the speed of other threads |

Linearizability is stronger than sequential consistency because it requires respecting real-time order. A structure can be sequentially consistent under a global order and still violate linearizability if it reverses the order of two non-overlapping operations.

Linearizability is also independent of progress properties. A mutex-based structure can be linearizable without being lock-free. A lock-free algorithm still needs to be proven linearizable; lock-free speaks only to progress and does not automatically prove correctness.

## 13. How to Identify and Prove Linearization Points

When analyzing a concurrent operation, start from the data structure's sequential specification and locate the state transition that makes the operation take effect.

A practical process:

1. **Write the sequential specification.** Define `push`, `pop`, `enqueue`, `dequeue`, `insert`, `remove`, and results when the structure is empty or a key is missing.
2. **Identify the abstract state.** Point out which data determines the logical contents of the structure; distinguish auxiliary metadata from abstract state.
3. **Find candidate linearization points.** With a mutex, look for the update or check inside the critical section. With CAS, look for the successful CAS. With reads, look for the read confirming state.
4. **Verify points lie within call intervals.** Each point must occur after invocation and before response.
5. **Verify real-time ordering.** If A finishes before B starts, A's point must precede B's point.
6. **Simulate interleaved schedules.** Consider two concurrent updates, a reader overlapping a writer, failed CAS attempts, empty return cases, and high-contention cases.
7. **Check memory lifecycles.** For pointer-based structures, verify nodes are not freed or reused while threads can still access them.
8. **Check progress separately.** If lock-free or wait-free is required, prove progress guarantees independently from the linearizability argument.

A common proof method assigns each operation a linearization point, sorts operations by those points, and proves the resulting sequence is a valid sequential history. If operations overlap, their order is determined by their linearization points. If they do not overlap, real-time order must be preserved.

## 14. Testing Concurrent Data Structures

Ordinary tests typically run single-threaded and check outputs. Concurrency testing must generate diverse interleavings to catch bugs that appear only when operations overlap.

Useful techniques:

- **Stress testing:** run multiple threads executing `push`/`pop` or `insert`/`remove` a large number of times, verifying invariants once finished.
- **History checking:** record invocation timestamps, response timestamps, arguments, and results of each operation; check whether the history can be ordered into a valid sequential history.
- **Schedule exploration:** control pause or CPU-yield points at sensitive steps such as before/after CAS to explore diverse interleavings.
- **Sanitizers:** use tools that detect data races and memory errors when supported by the platform.
- **Boundary case testing:** empty/full queues, single-node stacks, two threads popping the last element simultaneously, hash table resizing, and node address reuse.

Stress testing does not prove linearizability. A bug may be extremely rare and fail to surface during test runs. A history checker can detect invalid histories, though it is only as reliable as the sequential specification and recorded data.

## 15. Common Design Mistakes

- **Assuming one atomic variable makes the entire structure atomic.** A structure with multiple fields or multi-step updates must protect invariants across the whole state.
- **Placing the linearization point at the return statement.** The logical effect usually occurs earlier; identify the exact state transition.
- **Ignoring failure branches.** `pop` on an empty stack or `dequeue` on an empty queue also needs a valid linearizable explanation.
- **Using CAS without handling ABA.** Comparing raw addresses may miss that state changed and returned to the same value.
- **Freeing nodes too early.** Another thread may still be reading a node after it has been unlinked from the logical structure.
- **Confusing correctness with progress.** Linearizable does not mean lock-free; lock-free does not mean wait-free.
- **Ignoring memory ordering.** Atomicity of one variable does not safely publish other data fields written earlier.

## 16. Conclusion

Atomicity ensures an operation's logical effect is not observed in a half-finished state. A linearization point identifies when that operation is considered to have taken effect in the shared history. A linearizable data structure can be understood as if concurrent operations occurred sequentially while still respecting real-time ordering of non-overlapping operations.

When designing concurrent arrays, linked lists, stacks, queues, hash tables, trees, heaps, or graphs, identify invariants first, then pinpoint linearization points for both success and failure branches. Mutexes usually yield straightforward proofs; CAS can reduce blocking but demands careful handling of contention, memory ordering, and node lifecycles. A sound design must prove both logical results and how threads observe and update shared state together.
