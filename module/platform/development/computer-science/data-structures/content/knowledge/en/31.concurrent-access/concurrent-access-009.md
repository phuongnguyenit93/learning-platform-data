# Distinguishing Blocking, Lock-Free, and Wait-Free

> **Chapter:** Concurrent Access
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

When multiple threads access a data structure concurrently, the question is not only "is the result correct?" but also "how long might one thread have to wait for another thread?" A stack protected by a mutex is typically simple and easy to verify, yet a thread acquiring the lock can be blocked. A lock-free stack uses atomic operations such as compare-and-swap (CAS) so the system as a whole keeps making progress even if one thread is paused. A wait-free algorithm provides an even stronger guarantee: every operation finishes within a bounded finite number of steps.

These three terms describe **progress guarantees**. They do not by themselves state whether the algorithm returns elements in the right order, whether it is fair across threads, or whether it runs faster on every workload. An algorithm must simultaneously have a valid data contract, proper synchronization rules, and progress guarantees suited to the application.

Module description: Build a foundation in data structures across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time and memory complexity to select the right structure for each problem. This lesson examines how those structures are shared across multiple threads, distinguishes blocking, lock-free, and wait-free, and shows how to choose a mechanism for real-world requirements.

## 1. Concurrent Access and Progress Guarantees

A *concurrent data structure* lets multiple threads invoke operations on the same state over overlapping time intervals. Examples:

- Multiple workers pushing/popping a shared stack.
- Multiple requests reading and updating a hash table.
- A producer adding items to a queue while a consumer removes items.
- Multiple threads updating an in-memory index tree or graph.

An implementation must address at least two separate problems:

1. **Correctness:** concurrent operations must obey the data contract, such as never losing elements and never returning the same element twice.
2. **Progress:** when a thread wants to perform an operation, does the system continue completing operations, or can a thread end up waiting forever?

Progress guarantees answer the second problem.

### 1.1. Execution Steps vs. Wall-Clock Time

Definitions of lock-free and wait-free normally speak in terms of a thread's execution steps, not wall-clock time. A thread might not be scheduled by the operating system for a long period; an algorithm cannot force the CPU to run that thread.

Thus, "completes in a finite number of steps" means that once a thread continues running and executing the algorithm's steps, it does not have to wait indefinitely on the progress of another thread. Actual latency is still affected by the scheduler, caches, page faults, memory allocation, and system I/O.

### 1.2. Blocking and Non-Blocking

- **Blocking:** an operation can hang or sleep waiting until a lock or resource becomes available.
- **Non-blocking:** algorithmic progress does not depend on a specific thread releasing a lock for another thread to continue. Lock-free and wait-free are two common non-blocking guarantees.

An API named `try_pop` is not necessarily non-blocking: if it must acquire and wait for a mutex, the operation can still block. A function name describes only whether it waits for an element; you must inspect the internal synchronization mechanism too.

## 2. Blocking: Using Locks to Protect Critical Sections

Blocking is a familiar way to organize concurrency. Before reading or modifying shared state, a thread acquires a *lock*. While holding the lock, the thread executes the *critical section*. Once finished, it releases the lock so another thread can proceed.

### 2.1. Example: Stack Using a Mutex

A stack has two basic operations:

- `push(x)`: places `x` onto the top of the stack.
- `pop()`: removes and returns the top element if the stack is non-empty.

A simple implementation can lock the entire operation:

```cpp
#include <memory>
#include <mutex>
#include <optional>
#include <utility>

template <class T>
class BlockingStack {
    struct Node {
        T value;
        std::unique_ptr<Node> next;

        explicit Node(T item) : value(std::move(item)) {}
    };

    std::mutex mutex_;
    std::unique_ptr<Node> head_;

public:
    void push(T value) {
        auto node = std::make_unique<Node>(std::move(value));

        std::lock_guard<std::mutex> guard(mutex_);
        node->next = std::move(head_);
        head_ = std::move(node);
    }

    std::optional<T> pop() {
        std::lock_guard<std::mutex> guard(mutex_);

        if (!head_) {
            return std::nullopt;
        }

        T result = std::move(head_->value);
        head_ = std::move(head_->next);
        return result;
    }
};
```

`std::lock_guard` holds the mutex for the block's scope and automatically unlocks when leaving scope, even if an exception occurs. Only one thread can modify `head_` at a time, so `push`/`pop` operations do not interleave and corrupt node links.

This example uses C++17 or newer because of `std::optional`. It demonstrates mutex-based synchronization and is not intended to replace a battle-tested stack library.

### 2.2. Why Can Blocking Stall?

Suppose thread A acquires the mutex and is paused before releasing the lock. Thread B wanting to `push` or `pop` must wait for A. If A hangs indefinitely, B cannot proceed even while the CPU continues running other threads.

Common scenarios:

- **Deadlock:** two or more threads hold locks and wait for each other's locks.
- **Priority inversion:** a high-priority thread waits on a lock held by a low-priority thread.
- **Lock convoy:** multiple threads queue behind the same lock; when the lock is released, they contend and repeatedly rebuild the wait queue.
- **Stalled owner:** the thread holding the lock is paused, crashed, or descheduled.

Mutexes can be implemented very efficiently when contention is low. The OS can put waiting threads to sleep instead of spinning and wasting CPU. Hence blocking does not mean slow; it simply means a waiting thread's progress depends on the lock being released.

### 2.3. Pros and Cons

**Pros**

- Easy-to-understand model: only one thread executes a critical section at a time.
- Easy to protect multiple fields that must change together.
- Easy to combine with condition variables to wait on conditions.
- Usually easier to test and maintain than complex non-blocking algorithms.

**Cons**

- One thread holding a lock for a long time blocks other threads.
- Risk of deadlock and priority inversion.
- Coarse locks can limit parallelism.
- Harder to satisfy systems requiring an operation not to depend on a lock owner.

## 3. Lock-Free: System-Wide Progress Always Continues

A **lock-free** algorithm guarantees progress at the system-wide level. If multiple threads continuously perform operations and have enough CPU steps to run, the system keeps completing operations: one thread may fail and retry, yet contention cannot bring all operations to a permanent halt.

Key distinctions:

- Lock-free **does not guarantee every individual thread** completes its own operation.
- One thread may repeatedly lose CAS races and have to retry.
- A paused thread does not hold a lock blocking all other threads.
- System-wide progress is not synonymous with *fairness*.

### 3.1. What Is CAS?

Compare-and-swap (CAS) is an atomic operation of the conceptual form:

`CAS(location, expected, desired)`

It reads the value at `location`. If the current value equals `expected`, CAS replaces it with `desired` and reports success. If not equal, it leaves the value unchanged and reports failure.

The comparison and update occur as an atomic operation with respect to other threads. CAS is typically the foundation for updating a shared pointer or state without a mutex.

### 3.2. Example: Treiber Stack Using CAS

The Treiber stack is a classic lock-free stack. The stack maintains an atomic `head` pointer. Each node has `value` and `next`.

**Push:**

```text
push(value):
    node = allocate_node(value)

    repeat:
        old_head = atomic_load(head)
        node.next = old_head
    until CAS(head, old_head, node)

    return
```

**Pop:**

```text
pop():
    repeat:
        old_head = atomic_load(head)

        if old_head == null:
            return EMPTY

        next_node = old_head.next
    until CAS(head, old_head, next_node)

    value = old_head.value
    retire(old_head)
    return value
```

Each thread prepares a change to `head` based on the value it read. If another thread swaps `head` first, CAS fails and the current thread reloads and retries. If CAS succeeds, the change to `head` takes effect atomically.

This pseudocode illustrates the algorithmic idea, not complete memory-safe code. Before reading `old_head.next`, a real implementation must protect `old_head` using hazard pointers or an equivalent lifetime mechanism, and verify `head` is still the protected node. If a node can be reclaimed between reading the pointer and dereferencing it, the program can suffer use-after-free. Implementations must also define memory ordering and a node reclamation strategy; you cannot take this pseudocode and immediately free nodes.

### 3.3. Linearization Points

A concurrent data structure typically requires **linearizability**: each operation can be viewed as taking effect at a single point in time between invocation and return such that the observed order matches a valid sequential history.

In the Treiber stack, the successful CAS updating `head` is the linearization point for `push` or `pop`. For a `pop` seeing `head == null`, the atomic load confirming the stack is empty acts as the linearization point for the empty result.

Linearizability and lock-free are two distinct properties:

- Linearizability concerns correctness and observation order.
- Lock-free concerns system-wide progress guarantees.

An algorithm can have progress guarantees and still return items in the wrong order; likewise, it can be completely linearizable while using a mutex and blocking.

## 4. Risks When Writing Lock-Free Code

Using CAS does not automatically produce a correct, safe, lock-free data structure. Subtle bugs appear when multiple threads manipulate pointers concurrently.

### 4.1. The ABA Problem

Suppose thread A reads `head = P` and pauses. Meanwhile:

1. Thread B pops node P.
2. Thread B pops the next node Q.
3. Another node is reallocated at the exact address P, or the stack is updated so `head` returns to the same pointer value P.
4. Thread A resumes, and CAS sees `head` still equals P, assuming the state has not changed.

The pointer value returned to A, yet the structure changed in between. CAS compares only the current value with `expected`; it has no knowledge of intermediate history.

This is ABA: state follows A → B → A. Remedies include:

- Using pointers tagged with a version/tag incremented on each update.
- Using hazard pointers to prevent a node currently being read from being reclaimed/reused.
- Using epoch-based reclamation or read-copy-update (RCU) suited to the workload.
- Designing the structure and node lifecycles so addresses are not reused during the vulnerable window.

Tagged pointers need enough version bits and wraparound handling; hazard pointers primarily protect lifetime/reuse and do not replace all ABA analysis in every structure.

### 4.2. Safe Memory Reclamation

In `pop`, after CAS succeeds, the old node is no longer `head`. However, another thread may have already read a pointer to that node and still be accessing `next`. If `pop` immediately calls `delete` on the node, that other thread can read freed memory (*use-after-free*).

Common techniques:

- **Hazard pointers:** threads publish the nodes they are accessing; a node is reclaimed only when no hazard pointer points to it.
- **Epoch-based reclamation:** defers freeing until all threads have left epochs that could reference the node.
- **RCU:** readers execute inside read-side critical sections; writers defer reclamation until after a grace period.

Each technique has its own costs and prerequisites. Memory management is part of a lock-free algorithm, not an ignorable detail.

### 4.3. CAS Retries and Starvation

A thread may read `head`, prepare a node, and have another thread swap `head` before its CAS runs. It must retry. If it keeps losing, other threads succeed and the system remains lock-free, yet the losing thread might never complete.

Therefore:

- Lock-free guarantees the system keeps completing operations.
- Lock-free does not guarantee finite wait time for every individual thread.
- Lock-free does not guarantee fairness or low tail latency.

### 4.4. Auxiliary Operations Must Also Qualify

If `push` uses CAS yet calls an allocator that can block, or invokes an arbitrary callback that might acquire a mutex, the entire public operation is no longer guaranteed lock-free. Check the entire execution path:

- Node allocation and memory reclamation.
- Whether atomic primitives are genuinely lock-free on the target platform.
- Logging, tracing, callbacks, and exception paths.
- Lazy initialization or runtime helpers.
- Operations on payloads.

In C++, `std::atomic<T>` is not always lock-free across all platforms and all types `T`. Check `is_lock_free()` or `is_always_lock_free` when the implementation contract demands it. These checks indicate lock-free properties, not that an atomic operation has a wait-free step bound. An API name or the presence of CAS in source code is insufficient to prove an entire operation is lock-free or wait-free.

## 5. Wait-Free: Every Operation Has a Bounded Step Count

A **wait-free** algorithm provides a stronger guarantee than lock-free: every operation of every thread finishes within a bounded finite number of steps. The bound may depend on thread count, structure size, or input parameters, but never depends on whether another thread releases a lock or succeeds first.

In other words:

- Lock-free: under contention, at least one operation in the system continues completing.
- Wait-free: every invoked operation has its own upper bound on steps.

Wait-free does not mean wall-clock time is always bounded if the scheduler does not run the thread. It is a guarantee on algorithmic steps once the thread receives CPU time.

### 5.1. Example: Bounded SPSC Ring Queue

An accessible example is a fixed-capacity ring queue with one producer and one consumer (*single-producer single-consumer*, SPSC). The queue does not allocate nodes on `push`/`pop`. The producer writes only into free slots; the consumer reads only published slots.

We use two monotonically increasing atomic counters:

- `tail`: next position the producer will write.
- `head`: next position the consumer will read.
- `capacity`: fixed number of slots in the buffer.

Pseudocode with memory ordering rules:

```text
try_push(item):                 # called by one producer only
    t = tail.load(relaxed)
    h = head.load(acquire)

    if t - h == capacity:
        return FULL

    buffer[t % capacity] = item
    tail.store(t + 1, release)
    return SUCCESS


try_pop():                      # called by one consumer only
    h = head.load(relaxed)
    t = tail.load(acquire)

    if h == t:
        return EMPTY

    item = buffer[h % capacity]
    head.store(h + 1, release)
    return item
```

`release` when publishing `tail` ensures the slot write happens before the consumer observes the new `tail` via `acquire`. Likewise, the consumer publishes `head` with `release`; the producer reads `head` with `acquire` before reusing the newly freed slot.

### 5.2. Why Can This Example Be Wait-Free?

Each `try_push` or `try_pop` executes a fixed number of atomic load/store operations, condition checks, and a single slot access. There is no retry loop, no waiting for another thread to release a lock, and no node allocation. Thus, the number of steps per call is bounded.

However, this guarantee rests on explicit conditions:

- Strictly one producer and one consumer.
- Preallocated buffer with fixed capacity.
- Atomic loads/stores used in the real implementation guarantee a bounded step count on the target platform; knowing they are lock-free alone is not enough to infer wait-freedom.
- Payload copy/move operations do not invoke code that can block or run unboundedly.
- Counters use sufficiently wide unsigned types; `capacity` is less than half the counter range so modular subtraction still distinguishes queued element counts upon counter wraparound.
- `try_push` returns `FULL` when the queue is full; `try_pop` returns `EMPTY` when the queue is empty.

This is wait-free for try operations returning success or failure. Turning `try_push` into a `push` that loops continuously until space opens can loop forever if the consumer stops taking elements; that blocking API is no longer wait-free.

### 5.3. Is Wait-Free Always Faster?

No. To ensure every thread completes within a step bound, wait-free algorithms often require extra metadata, atomic operations, fallback memory, or inter-thread helping/coordination. Per-operation cost can exceed a simpler lock-free algorithm.

Wait-free shines when an application requires bounded step counts for every operation, such as real-time systems, control threads with strict deadlines, or components that cannot tolerate starvation. For many ordinary applications, lock-free or mutexes can be simpler and faster.

## 6. Comparing the Three Guarantees

| Criterion | Blocking | Lock-free | Wait-free |
|---|---|---|---|
| Common mechanisms | Mutex, lock, condition variable | CAS, atomic read-modify-write | Non-blocking algorithm with per-operation step bound |
| Progress guarantee | May wait for lock/resource | System-wide operations continue completing | Every operation finishes in bounded steps |
| One thread paused | Can block all threads waiting for that lock | Holds no mandatory lock blocking other threads | Does not break step bounds of other operations |
| Per-thread starvation | Possible | Possible | None, in terms of algorithmic steps executed |
| Worst-case single operation | Potentially unbounded | One thread may retry indefinitely | Bounded finite step count |
| Implementation complexity | Usually lower | High; must handle CAS/reclamation | Usually highest |
| Example | Mutex-protected stack | Treiber stack | Bounded SPSC queue with try operations |
| When to use | Simplicity needed, clear critical sections | Avoiding dependency on lock owners | Per-operation progress guarantees required |

You can remember the hierarchy of non-blocking guarantees:

```text
Wait-free
    |
    v
Lock-free
    |
    v
Obstruction-free
```

Wait-free implies lock-free under standard progress definitions; lock-free is stronger than obstruction-free. Blocking sits outside this hierarchy of non-blocking guarantees. A mutex can be fair or have timeouts, yet those properties belong to a different contract.

## 7. Linearizability, Memory Ordering, and Correctness

Progress guarantees alone do not prove a data structure is correct. A concurrent implementation must specify how operations are observed and how data is published across threads.

### 7.1. Linearizability Is a Separate Property

A queue can be lock-free yet return elements out of FIFO order if the algorithm updates `head`/`tail` wrongly. Conversely, a mutex-based queue can be completely linearizable while blocking.

When designing, identify the linearization point of every operation:

- Push: the moment the element becomes part of the structure.
- Pop: the moment the element is removed from the structure.
- Empty/full: the moment the state is confirmed.
- Map update: the moment the new key/value pair takes effect.

In lock-based structures, the critical section usually induces a sequential order among operations. In lock-free structures, the linearization point is typically an atomic CAS or atomic store/load established in the proof.

### 7.2. Memory Ordering

Atomic operations govern not only whether an access is atomic, but also how other reads and writes are ordered and made visible between threads.

Common concepts:

- `relaxed`: ensures atomicity of the atomic object itself; creates no synchronization with other data.
- `release`: publishes preceding operations to properly synchronized readers.
- `acquire`: upon reading a value published by `release`, operations before `release` become visible after `acquire`.
- `seq_cst`: provides a global sequentially consistent total order across `seq_cst` operations, usually easier to reason about though potentially carrying overhead.

Choosing a weaker memory order than necessary can cause data races or reading unpublished data. Choosing `seq_cst` everywhere simplifies reasoning yet may not be optimal. Start from a correct model, then optimize with proof.

### 7.3. Atomic Does Not Mean Lock-Free

An atomic operation guarantees no torn read/write state per the atomic contract. Yet the atomic implementation may use an internal lock if hardware does not support that type lock-free.

Therefore:

- Atomic is a property of an access operation.
- Lock-free is a progress guarantee of an algorithm/implementation.
- Linearizable is a guarantee on the observed history of operations.

These three concepts are related, not interchangeable.

## 8. Additional Progress Levels

Beyond the three main terms, literature often describes **obstruction-free**:

An obstruction-free algorithm guarantees an operation completes if that thread runs in isolation long enough without interference from other threads. If multiple threads contend continuously, obstruction-free does not guarantee the overall system continues making progress like lock-free.

This concept helps distinguish:

- One thread can finish when uncontended.
- The system as a whole is guaranteed to complete operations even under contention.
- Every operation has its own step bound regardless of contention.

These are distinct guarantee levels, not three names for the same thing.

## 9. Choosing a Mechanism by Workload

Do not pick lock-free merely because it sounds advanced. Start from progress requirements and workload characteristics.

### 9.1. When a Mutex Is a Good Choice

Use blocking/mutexes when:

- Critical sections are short and contention is low.
- Multiple fields must be updated together.
- The team prioritizes easily verifiable code.
- Waiting on locks is acceptable.
- Coordination with condition variables or blocking operations is needed.

A good mutex typically has a very cheap uncontended fast path; it also avoids CAS loops continuously burning CPU under high contention.

### 9.2. When Lock-Free Helps

Consider lock-free when:

- A stalled thread must not hold a lock blocking other threads.
- System-wide progress under contention is needed.
- Operations can be expressed via a few clear atomic updates.
- Safe strategies exist for ABA and memory reclamation.
- Atomic primitives and the allocator can be verified on the target platform.

Lock-free is particularly useful in queues, stacks, free lists, and certain concurrent hash tables, though each structure requires its own proof.

### 9.3. When Wait-Free Is Worth Investing In

Consider wait-free when:

- Every operation requires an explicit step-count bound.
- Starvation of an individual thread is unacceptable.
- The system has strict deadlines or tail-latency requirements.
- Sizes and thread counts are bounded clearly enough to design the algorithm.
- Higher metadata, memory, and complexity costs are acceptable.

A fixed-capacity SPSC ring queue is a favorable case because there is only one writer per counter. Extending to MPMC (*multi-producer multi-consumer*) requires a different algorithm; one cannot simply remove the thread-count restriction from the SPSC example.

## 10. Testing and Evaluation

Concurrent algorithms are harder to test than sequential code because bugs may surface only under rare schedules.

### 10.1. Verifying Correctness

- Check structural invariants after many operations.
- Compare results against a sequential reference model.
- Record invocation/response histories to test linearizability where needed.
- Test empty, full, duplicate, wraparound, and allocation-failure edge cases.
- Use stress tests across varying thread counts and interleavings.

### 10.2. Verifying Progress

- Pause one thread immediately after it reads shared state.
- Check whether other threads still complete operations.
- For lock-free, measure CAS retry counts and check whether any thread suffers prolonged starvation.
- For wait-free, verify step bounds of each operation against algorithmic assumptions.
- Verify that the allocator, atomic primitives, and memory reclamation do not reintroduce blocking.

Stress tests do not prove wait-freedom or lock-freedom. Progress guarantees require algorithmic reasoning; tests only help uncover implementation bugs.

### 10.3. Proper Benchmarking

Measure separately:

- System-wide throughput.
- Latency p50, p95, p99, and worst observed.
- CAS retry counts.
- Contention levels and work distribution across threads.
- CPU time, context switches, and memory footprint.
- Performance when one thread is paused or load shifts.

A lock-free stack with high throughput in a balanced benchmark may still starve one thread. Wait-free may have steadier per-operation latency yet lower throughput due to extra coordination. Evaluate against actual application metrics.

## 11. Common Pitfalls

| Misconception | What to understand |
|---|---|
| Lock-free means every thread always progresses | Only guarantees system-wide progress; an individual thread can starve |
| Wait-free means operations are always instantaneous | Only bounds step count; wall-clock time still depends on scheduler and hardware |
| Having CAS makes it lock-free | Atomic primitives, allocators, and all auxiliary paths must also satisfy progress |
| Atomic means linearizable | Atomicity of one variable does not prove the whole structure correct |
| Non-blocking means never retrying | Lock-free commonly retries; wait-free adds per-operation step bounds |
| Without mutexes there are no deadlocks or memory bugs | Can still hit ABA, use-after-free, livelock from bad design, and memory-order bugs |
| Mutexes are always slow | Under low contention, mutexes can be fast and easy to maintain |
| An SPSC queue works for multiple producers | Additional producers/consumers break index ownership and algorithm correctness |
| Wait-free guarantees wall-clock deadlines | The scheduler may not run a thread; the guarantee covers algorithmic steps |
| Lock-free is automatically fair | No fairness guarantee exists unless explicitly designed and specified |

## 12. Practice Exercises and Hints

**Exercise 1 — Blocking.** A thread holds a mutex and gets paused. What happens to other threads needing the same mutex?

*Hint:* They may have to wait until the owner runs again and releases the lock.

**Exercise 2 — Lock-free.** Why does lock-free not guarantee every thread completes?

*Hint:* One thread can repeatedly lose CAS races; it suffices that the system as a whole keeps completing operations.

**Exercise 3 — Wait-free.** What is the most important difference between lock-free and wait-free?

*Hint:* Wait-free bounds the step count of each operation; lock-free guarantees only system-wide progress.

**Exercise 4 — CAS.** When does CAS succeed?

*Hint:* When the current value at `location` equals `expected`; it then atomically replaces it with `desired`.

**Exercise 5 — Treiber push.** Why must the new node update `next` to the newly read `head` on every attempt?

*Hint:* `head` may have changed since the previous read; on CAS failure, the link must be rebuilt against the new `head`.

**Exercise 6 — Linearization point.** In Treiber push, what moment makes the new node become `head`?

*Hint:* The successful CAS updating `head`.

**Exercise 7 — ABA.** Why can a pointer equal an old value even though the structure changed?

*Hint:* A node can be removed, state altered, and the address reused; CAS compares only the current value.

**Exercise 8 — Memory reclamation.** Why can `pop` not always delete a node immediately after CAS?

*Hint:* Another thread might still be reading that node; freeing early causes use-after-free.

**Exercise 9 — Starvation.** Can a lock-free algorithm leave one thread retrying forever while other threads succeed?

*Hint:* Yes; that is why lock-free does not imply wait-free or fair.

**Exercise 10 — SPSC.** Why does the example ring queue allow only one producer and one consumer?

*Hint:* Only one thread writes `tail` and one thread writes `head`; adding writers creates contention over indices and slots.

**Exercise 11 — Wait-free try operation.** Why can `try_push` returning `FULL` be wait-free, while a `push` waiting until space opens may not be?

*Hint:* `try_push` takes a finite number of steps and returns; `push` can loop indefinitely if the consumer stops taking data.

**Exercise 12 — Memory ordering.** The producer writes a slot and publishes `tail` with `release`. Where must the consumer use `acquire`?

*Hint:* When reading `tail` to observe the newly published element.

**Exercise 13 — Atomics.** Is an atomic type using an internal lock enough to prove an algorithm lock-free?

*Hint:* No; check that the atomic implementation is genuinely lock-free on the target platform.

**Exercise 14 — Linearizability.** Is a lock-free algorithm whose `pop` returns the wrong element considered a correct data structure?

*Hint:* No; progress guarantees do not replace correctness/linearizability proofs.

**Exercise 15 — Choosing a mechanism.** A queue has one producer, one consumer, fixed capacity, and requires bounded-step operations. What direction fits?

*Hint:* Bounded SPSC ring queue with `try_push`/`try_pop` and atomic loads/stores verified lock-free.

**Exercise 16 — Choosing a mechanism.** A structure updates multiple fields together, has low contention, and no strict latency requirements. Why can a mutex be a good choice?

*Hint:* It protects multi-field invariants simply, has low uncontended overhead, and is easy to verify.

---

**Key takeaways:** Blocking lets threads wait for locks or resources; mutexes are usually simple, though a stalled owner can block other threads. Lock-free guarantees the system as a whole keeps completing operations, yet an individual thread can still starve and CAS requires handling ABA and memory reclamation. Wait-free is stronger: every operation has a bounded finite step count, as in try operations on a bounded SPSC queue under explicit assumptions. Linearizability, memory ordering, and progress guarantees are separate properties that each require proof. Choose mechanisms based on progress needs, workload, fairness, latency, memory management, and maintenance complexity.
