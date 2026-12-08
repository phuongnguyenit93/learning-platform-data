# CAS, Atomic Updates, and the Limits of Lock-Free Approaches

## 1. Why Are Atomic Updates Needed?

In a multithreaded program, multiple threads may concurrently read and modify a variable. An operation that looks as simple as incrementing a counter typically consists of three steps:

1. Read the current value.
2. Compute the new value.
3. Write the new value back.

If two threads execute concurrently in an interleaved fashion, both may read the same value and write the same result. One increment is lost even though each thread executed all three steps. This is a **race condition**.

For example, suppose a counter starts at 10. Threads A and B both read 10, both compute 11, and both write 11. The final result is 11, whereas if the two increments had executed sequentially, the result would be 12.

An **atomic operation** makes an operation observable as if it occurred completely at a single point in the execution order, without other threads seeing intermediate states of that operation itself.

A general way to construct atomic updates is **compare-and-swap (CAS)**: compare the current value with an expected value; if they are equal, replace it with a new value in the same atomic operation.

CAS is the foundation of many lock-free data structures, concurrent counters, synchronization algorithms, and runtime state management mechanisms. However, CAS does not solve all synchronization problems by itself. One must also understand memory ordering, retry loops, cache contention, the ABA problem, and memory reclamation.

In **Computer Science System Foundations**, this topic bridges threads, synchronization, memory models, cache coherence, and multicore architecture. It explains why an atomic instruction can be data-wise valid while the overall algorithm may still be incorrect or lack progress.

## 2. Atomicity and Read-Modify-Write

A **read-modify-write (RMW)** operation reads a value, computes based on it, and writes the new result. If the RMW sequence is not atomic, threads can interleave between the read and write steps.

Unsafe example:

~~~cpp
int counter = 0;

// Two threads call this function concurrently:
void increment() {
    counter = counter + 1;
}
~~~

In C++, if multiple threads access the same ordinary variable and at least one writes without proper synchronization, the program has a **data race**. A data race on a non-atomic object leads to undefined behavior, not merely the risk of losing one increment.

A mutex can protect the entire read-update-write segment. An atomic RMW can perform the increment on an atomic object without a program-level mutex:

~~~cpp
#include <atomic>
#include <cstdint>

std::atomic<std::uint64_t> counter{0};

void increment() {
    counter.fetch_add(1, std::memory_order_relaxed);
}
~~~

Each `fetch_add` call increments the value by exactly one in the object's atomic modification order. `memory_order_relaxed` is used in this example because the counter only requires atomicity; it is not used to publish other data.

Atomicity of a single variable does not automatically turn a group of multiple variables into an atomic transaction. If an invariant depends simultaneously on an account balance and a transaction history, per-variable atomics alone can still expose invalid intermediate states.

## 3. How Does Compare-and-Swap Work?

CAS is typically described using three values:

- **Object address:** the location to update.
- **Expected:** the value the thread believes is currently at that location.
- **Desired:** the new value to write if `expected` still holds.

Conceptual semantics:

~~~text
CAS(address, expected, desired):
    atomically:
        current = *address
        if current == expected:
            *address = desired
            return success
        else:
            return failure
~~~

Crucially, the comparison and the write execute as a single atomic operation. There is no gap between "checking the value" and "changing the value" for another thread to interleave.

Example with a counter currently at 10:

- Thread A calls `CAS(expected=10, desired=11)`.
- If the value is still 10 at the instant of CAS, CAS writes 11 and succeeds.
- If Thread B already changed the value to 12, A's CAS fails and does not write 11.

CAS does not mean "write if the value looked right when read earlier." The condition is rechecked at the exact moment the atomic operation takes place.

### 3.1. Linearization Points

A concurrent operation is often analyzed using **linearizability**. Every operation must be viewable as taking effect at a single instant between its invocation and its return.

For a successful CAS, the instant of the atomic update is the linearization point. For a failed CAS, the instant the mismatch is checked and confirmed is the point at which the operation's failure is determined.

This concept helps prove that a concurrent data structure behaves like a valid sequence of sequential operations, even though threads actually execute interleaved.

## 4. CAS in C++

C++ provides CAS through member functions of `std::atomic`:

- `compare_exchange_strong(expected, desired)`
- `compare_exchange_weak(expected, desired)`

Both compare the atomic value with `expected`. If equal, the object is updated to `desired` and the function returns `true`. If not equal, the function returns `false` and `expected` is updated with the actual observed value.

Example:

~~~cpp
#include <atomic>
#include <iostream>

int main() {
    std::atomic<int> value{10};

    int expected = 10;
    bool changed = value.compare_exchange_strong(expected, 25);

    std::cout << "changed = " << changed << '\n';
    std::cout << "value = " << value.load() << '\n';
}
~~~

If no other thread changes `value` before CAS, the result is `changed=true` and `value=25`. If the value has already changed from 10, CAS returns `false` and `expected` receives the currently observed value.

### 4.1. `expected` Is an Input/Output Parameter

`expected` is not just an input value. When CAS fails due to a mismatch, the function writes the observed value into `expected`. CAS loops typically leverage this to recompute the new value without performing a separate load after each failure.

~~~cpp
std::atomic<int> value{10};

void add_five() {
    int expected = value.load(std::memory_order_relaxed);

    while (!value.compare_exchange_weak(
        expected,
        expected + 5,
        std::memory_order_relaxed,
        std::memory_order_relaxed
    )) {
        // On mismatch failure, expected has already been updated.
        // The loop retries with the newly observed value.
    }
}
~~~

In this example, each successful CAS adds 5 to the value at the time of success. If another thread updates first, CAS fails, `expected` is replaced with the new value, and the computation is retried.

### 4.2. How Do `weak` and `strong` Differ?

- **`compare_exchange_strong`:** fails only when the actual value does not equal `expected`.
- **`compare_exchange_weak`:** in addition to mismatches, may suffer a *spurious failure* even when the value still equals `expected`.

Weak CAS is useful in retry loops. On architectures using load-linked/store-conditional, an operation can fail because another event affected the memory region or the store-conditional reservation was lost. Strong CAS may have to handle retries internally.

Do not use weak CAS as a one-shot check and conclude a failure means the value changed. Inside a loop, always handle spurious failures too.

## 5. CAS Loops

CAS only updates if `expected` still holds. When another thread updates first, the operation fails and the algorithm usually must retry. This pattern is called a CAS loop.

~~~mermaid
flowchart TD
    A["Read current value into expected"]
    B["Compute desired from expected"]
    C["Execute CAS(expected, desired)"]
    D{"CAS succeeded?"}
    E["Update complete"]
    F["expected updated with observed value"]
    A --> B --> C --> D
    D -->|"Yes"| E
    D -->|"No"| F --> B
~~~

Example incrementing a variable with CAS:

~~~cpp
#include <atomic>

void increment(std::atomic<int>& counter) {
    int old_value = counter.load(std::memory_order_relaxed);

    while (!counter.compare_exchange_weak(
        old_value,
        old_value + 1,
        std::memory_order_relaxed,
        std::memory_order_relaxed
    )) {
        // old_value was updated when CAS mismatched.
    }
}
~~~

A CAS loop has one advantage: a thread does not need an exclusive lock around the entire read-compute-write sequence. However, it also has costs:

- A failed CAS still consumes time and cache-coherence resources.
- Multiple threads can repeatedly contend for the same cache line.
- One thread may fail many times while other threads repeatedly succeed.
- The algorithm can burn CPU while looping under high load.

Therefore, "using CAS" does not mean "faster than a mutex" in every case.

## 6. Built-in Atomic Operations

Many common needs do not require writing a custom CAS loop. `std::atomic` provides built-in RMW operations:

| Operation | Effect |
|---|---|
| `fetch_add` | Adds and returns old value |
| `fetch_sub` | Subtracts and returns old value |
| `fetch_or` | Atomic bitwise OR |
| `fetch_and` | Atomic bitwise AND |
| `fetch_xor` | Atomic bitwise XOR |
| `exchange` | Writes new value and returns old value |
| `compare_exchange` | Conditional update |

Example using `exchange` to claim ownership of a state:

~~~cpp
#include <atomic>

std::atomic<bool> initialized{false};

bool claim_initialization() {
    return !initialized.exchange(true, std::memory_order_acq_rel);
}
~~~

Only the first thread that observes the old value as `false` receives `true` from `claim_initialization`. Subsequent threads receive `false`. However, this example only illustrates claiming a one-time execution right; if initialization can fail, dedicated states such as `uninitialized`, `initializing`, `ready`, and `failed` must be designed.

For a flag that only transitions from `false` to `true`, `compare_exchange` or `atomic_flag` can be used. Choose the simplest operation that accurately expresses the invariant to protect.

## 7. Atomicity Does Not Imply Memory Ordering

An atomic operation guarantees atomicity for the target object. It does not by default force all reads/writes of other objects to be observed in a specific order.

To understand this, distinguish:

- **Atomicity:** an operation on an atomic object is not observed in a half-completed state.
- **Visibility and ordering:** rules determining when one thread's operations become visible and what ordering is guaranteed between operations across objects.
- **Synchronization:** inter-thread synchronization relations that can establish `happens-before` relations.

The C++ memory model lets you choose memory orders to balance guarantee strength and overhead.

## 8. Memory Ordering Levels in C++

Common `memory_order` values:

| Memory order | Primary guarantee | Common use cases |
|---|---|---|
| `relaxed` | Atomicity and object modification order; creates no synchronization with other data | Independent statistics counters |
| `acquire` | Operations after acquire cannot move before it per model rules; can receive data from matching release | Reading data-publication flag |
| `release` | Operations before release are published to a matching acquire reading the value | Publishing prepared data |
| `acq_rel` | Combines acquire and release on RMW | State exchange needing both directions |
| `seq_cst` | `seq_cst` operations share an additional consistent total order | When an easier-to-reason-about model is needed |

`memory_order_relaxed` still ensures every atomic read/write is atomic and operations on the same object follow a consistent modification order. It does not ensure other ordinary variables are published in the desired order.

`memory_order_seq_cst` is the default for many atomic operations in C++, though not mandatory for every case. Optimizing down to `relaxed`/`acquire`/`release` should only be done after understanding and proving the required synchronization relations.

### 8.1. Acquire and Release for Data Publication

Suppose one thread prepares data and sets a `ready` flag. Another thread waits for the flag and then reads the data.

~~~cpp
#include <atomic>

int payload = 0;
std::atomic<bool> ready{false};

// Producer thread:
void produce() {
    payload = 42;
    ready.store(true, std::memory_order_release);
}

// Consumer thread:
int consume() {
    while (!ready.load(std::memory_order_acquire)) {
        // Wait for producer to publish.
    }

    return payload;
}
~~~

If the acquire load reads the value published by the release store (in this case `true`), release `synchronizes-with` acquire. Operations before release `happen-before` operations after acquire. Thus, the consumer sees `payload=42`.

This example assumes a single producer writes `payload` once and then publishes `ready`; the consumer only reads `payload` after observing `ready=true`. If there are multiple producers, consumers, or `ready` resets, a complete state protocol is needed to avoid data races and premature data reuse.

### 8.2. Why Is `relaxed` Insufficient in the Publication Example?

If `release`/`acquire` are replaced with `relaxed`, `ready` is still read and written atomically, yet no synchronization relation exists to publish `payload`. The consumer has no `happens-before` guarantee for the `payload` write. If `payload` is an ordinary variable read/written concurrently without other synchronization, the program can have a data race.

An atomic flag does not automatically make all related data atomic.

## 9. Memory Order with `compare_exchange`

`compare_exchange` can take two memory orders:

- `success` order: applied when CAS succeeds.
- `failure` order: applied when CAS fails and only reads the value.

A failed operation does not write to the object, so the failure order cannot be `memory_order_release` or `memory_order_acq_rel`. It is usually `relaxed` or `acquire` depending on the algorithm.

Example:

~~~cpp
std::atomic<int> state{0};

bool transition_to_ready() {
    int expected = 0;

    return state.compare_exchange_strong(
        expected,
        1,
        std::memory_order_acq_rel,
        std::memory_order_acquire
    );
}
~~~

Here, success has both acquire and release; failure only needs acquire to observe the current state with appropriate ordering for what follows. Do not copy memory orders from examples without analyzing which data needs publishing or receiving.

## 10. Lock-Free, Wait-Free, and Obstruction-Free

Non-blocking algorithms are classified by **progress guarantees**. Three common terms:

- **Obstruction-free:** an operation completes if it eventually runs in isolation long enough without interference from other operations.
- **Lock-free:** the system guarantees that at least one operation among concurrent operations completes in a finite number of steps. An individual thread may still starve.
- **Wait-free:** every individual operation completes in a finite number of steps, regardless of whether other threads continue running.

Increasing strength of guarantees can be pictured as:

~~~text
Obstruction-free
    |
    v
Lock-free
    |
    v
Wait-free
~~~

Each stronger level places tighter bounds on individual operation progress. Not every algorithm using CAS is lock-free. A CAS loop can be lock-free if it is proven that every failure means the state advanced and another operation completed; yet the algorithm may still not be wait-free because one thread can continuously lose contention.

Lock-free also does not mean latency is always low or strictly bounded in real time. A thread might retry many times before succeeding.

## 11. Spinlocks Are Not Lock-Free Algorithms

A spinlock is a type of lock. Waiting threads repeatedly check a lock variable until they acquire the lock. It can be implemented using atomic `exchange` or CAS, yet remains a locking mechanism.

If the thread holding a spinlock is paused or preempted, other threads may burn CPU waiting. Spinlocks are only suitable for very short critical sections in well-controlled environments, typically in the kernel or where sleeping while holding a lock is impossible.

A lock-free algorithm does not rely on one thread holding lock ownership while the entire system waits. When one thread stops, other threads can still progress according to the algorithm's design.

Using atomics to implement a spinlock does not make that code lock-free.

## 12. The ABA Problem

A well-known issue when using CAS with pointers is **ABA**.

Suppose Thread A reads pointer `head` pointing to node A. Before Thread A executes CAS:

1. Thread B removes node A from the structure.
2. B modifies the structure, detaching or freeing node A.
3. Another node is allocated and its memory address happens to be reused.
4. `head` eventually ends up with the same original address A.

When Thread A executes CAS, it sees `head` still has the exact same address value as when first read, so it may falsely conclude the structure did not change. In reality, the state went through B and returned to A.

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant H as head
    A->>H: Read head = A
    B->>H: Replace A with B
    B->>B: Remove / reuse node
    B->>H: head holds address A again
    A->>H: CAS(expected=A, desired=C)
    H-->>A: Address comparison sees A so CAS succeeds
~~~

CAS only compares the current value against `expected`. If `expected` contains only an address, it knows nothing about the intervening history.

### 12.1. Why Does ABA Cause Bugs?

In a lock-free stack, Thread A may read `head=A` and `next=B`. Meanwhile, Thread B pops A and then pops B, then pushes A back. When A performs CAS on `head` from A to B, CAS can succeed even though B was already removed from the stack. After the update, `head` may point to a node no longer in the structure or already reused.

The result is corrupted links, skipped nodes, or pointers referencing invalid memory.

ABA is especially dangerous when structures use pointers and nodes are freed/reused concurrently.

## 13. Handling ABA and Memory Reclamation

Common techniques include:

### 13.1. Tagged Pointers or Version Counters

Combine the pointer with a version counter:

~~~text
(expected_pointer, expected_version)
          |
          v
CAS(pointer + version, new_pointer + version + 1)
~~~

When the address returns to A, the version has incremented, so the pair no longer matches the earlier read. However, a finite counter can wrap around to an old value; this approach requires analyzing version bit width, update rate, and allocation model.

Not every platform supports atomic CAS on a pointer + version pair in a single lock-free instruction. Larger atomic widths, hardware support, or alternative designs may be required.

### 13.2. Hazard Pointers

Hazard pointers allow a thread to publish which nodes it is currently accessing. Another thread may only reclaim a node once it is certain no hazard pointer references that node.

This mechanism requires publication and scanning procedures with proper ordering; if done wrong, a node can still be freed while another thread is reading it.

### 13.3. Epoch-Based Reclamation and RCU

Epoch-based reclamation defers freeing nodes until all threads that might still reference them have passed a safe milestone. Read-Copy-Update (RCU) uses a similar principle: update structures by creating new versions, then reclaim old data only after no readers from the prior phase remain.

These techniques solve the memory-lifetime problem. Merely using CAS to update `head` without a node-reclamation strategy can still cause use-after-free bugs.

## 14. CAS and Cache Coherence on Multicore CPUs

On multicore CPUs, an atomic RMW typically needs to coordinate ownership of the cache line containing the variable. If multiple cores repeatedly update the same variable, the cache line can bounce back and forth between cores.

Consequences can include:

- Increased cache-coherence protocol traffic.
- Failed CAS attempts because the value changed before the operation executed.
- Reduced throughput as thread count grows.
- Increased tail latency due to contention and retries.
- Independent variables sharing the same cache line causing false sharing.

Thus, CAS can avoid software locks while still requiring hardware synchronization. "Lock-free" does not mean "contention-free."

### 14.1. False Sharing

If two independent atomic variables sit on the same cache line and two cores continuously update their respective variables, cache coherence must still coordinate the entire cache line. The two threads do not logically contend on the same variable yet still generate traffic by sharing a cache line.

False sharing can be mitigated through data layout or appropriate alignment, though cache line sizes and actual gains depend on the CPU. Optimize only after measuring.

### 14.2. Backoff

A CAS loop can use backoff to reduce retry rates under high contention. For example, a failing thread can wait briefly or gradually increase wait intervals before retrying.

Backoff can lower interconnect traffic and improve overall throughput, though it may increase single-operation latency. Backoff policies must fit the workload and scheduling environment.

## 15. CAS and Hardware Primitives

Language-level CAS maps to various hardware mechanisms:

- **x86/x86-64:** instructions like `CMPXCHG` combined with the `LOCK` prefix when cross-core atomicity is needed.
- **AArch64:** can use `CAS` instructions from Large System Extensions (LSE) or load-exclusive/store-exclusive pairs like `LDXR`/`STXR` depending on CPU and compilation flags.
- **RISC-V:** has atomic memory operations (AMO) and `LR`/`SC` pairs; direct CAS availability depends on supported extensions.

LL/SC (Load-Linked/Store-Conditional) operates differently from CAS: a thread reads a location via load-linked, then store-conditional succeeds only if the memory region has not lost its reservation according to architecture rules. It can fail even if the read value and current value appear identical, making retry loops necessary.

The compiler and standard library are responsible for selecting an implementation matching the target. Do not assume one line of C++ always corresponds to exactly one machine instruction.

## 16. Language Atomics Are Not Always Hardware Lock-Free

The C++ standard allows some atomic types to be implemented using internal locks if the architecture lacks suitable atomic instructions for that size or data type.

You can check:

~~~cpp
#include <atomic>
#include <iostream>

int main() {
    std::atomic<int> a{0};
    std::atomic<long long> b{0};

    std::cout << a.is_lock_free() << '\n';
    std::cout << b.is_lock_free() << '\n';
}
~~~

Results depend on the platform and data type. C++ also provides compile-time properties such as `is_always_lock_free` for some cases.

An algorithm is truly lock-free only if the atomic operations it relies upon and every algorithmic path satisfy that progress guarantee. If internal atomics use a mutex, you cannot deduce lock-freedom simply because the source code does not call `std::mutex`.

## 17. When Should You Use CAS vs. a Mutex?

CAS is suitable when:

- Updating a simple state representable by a single atomic operation.
- Using an analyzed and tested lock-free data structure.
- Measurements show locks create a bottleneck in a specific workload.
- Retries, ABA, memory reclamation, and memory ordering can all be handled properly.

A mutex is usually more suitable when:

- An invariant spans multiple variables or multiple steps.
- Critical sections are long or have complex logic.
- Readability, maintainability, and ease of correctness proof are priorities.
- High contention causes CAS loops to retry continuously.
- Waiting threads can sleep instead of burning CPU.

| Criterion | CAS / atomic | Mutex |
|---|---|---|
| Protection scope | Usually a single object or specially designed state | Can protect multi-variable invariants |
| Under contention | May retry and consume CPU | Waiting threads may block |
| Complexity | Easy to get wrong due to memory order, ABA, and reclamation | Usually simpler |
| Progress | Can be lock-free if proven | Usually blocking |
| Performance | Good for short ops and moderate contention | May perform better for complex critical sections or high contention |

Do not pick CAS just because it sounds modern or faster. Pick the mechanism that clearly expresses the invariant, then measure on real workloads.

## 18. Common Mistakes When Writing CAS Algorithms

- **Not retrying when CAS fails:** silently dropping updates or returning wrong results.
- **Not using the updated `expected` value:** computing `desired` from a stale value.
- **Using weak CAS once:** mistaking a spurious failure for a definite mismatch.
- **Choosing too weak a memory order:** the atomic flag updates while related data is not yet published.
- **Assuming single-variable atomics protect multiple variables:** the overall invariant can still be violated.
- **Ignoring ABA:** a pointer can return to the same address after the structure changed.
- **Freeing nodes too early:** other threads may still be reading the node.
- **Using `volatile` instead of `atomic`:** `volatile` creates no inter-thread synchronization in C++.
- **Assuming atomics are always lock-free:** the implementation may use internal locks.
- **Not measuring contention:** repeated CAS failures can perform worse than a mutex.

## 19. Process for Designing a Lock-Free Update

When designing a CAS-based algorithm, follow these steps:

1. Identify the data structure's invariant and the state needing update.
2. Select the variable or pointer serving as the linearization point.
3. Define `expected`, `desired`, and retry conditions.
4. Prove each successful CAS preserves the invariant.
5. Prove progress: does one thread's failure mean another thread made progress?
6. Select memory orders and identify necessary `happens-before` relations.
7. Handle ABA and memory lifetimes if pointers are involved.
8. Verify whether the atomic type is lock-free on the target platform if required.
9. Test with multiple threads, diverse schedules, high load, and node allocation/reclamation scenarios.
10. Measure throughput, retry counts, CPU time, and tail latency; compare against a mutex.

Concurrent tests can uncover bugs but cannot replace proofs. A memory-ordering or ABA bug may only surface on specific architectures or rare schedules.

## 20. Key Takeaways

- Atomic RMW combines reading, computing, and writing into a single atomic operation.
- CAS updates only when the current value equals `expected` at the moment of execution.
- When CAS fails in C++, `expected` is updated with the observed value; weak CAS can also fail spuriously.
- CAS loops retry upon competing updates, though retries can consume CPU.
- Atomicity does not automatically provide ordering; acquire/release creates synchronization when read-write relationships align.
- Lock-free guarantees progress for the overall system, not that every thread wins; wait-free is stronger.
- Spinlocks remain locks even when implemented with atomics.
- ABA can make CAS accept a state that changed and returned to the same value; tagged pointers and memory reclamation help address this.
- Cache coherence and false sharing can make atomic operations expensive on multicore CPUs.
- Language atomics are not necessarily hardware lock-free.
- CAS fits simple state and proven algorithms; mutexes usually fit complex invariants.
