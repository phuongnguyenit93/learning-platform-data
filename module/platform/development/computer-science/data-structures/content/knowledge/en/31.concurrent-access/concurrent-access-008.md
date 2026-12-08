# Concurrent Access

## Introduction to CAS and Memory Visibility Requirements

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we learn how to organize data using arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. When multiple threads update a structure concurrently, we must protect invariants and clearly define when changes take effect. A mutex is one common way to do that. Another way is using atomic operations such as **compare-and-swap (CAS)** to update state conditionally.

CAS frequently appears in atomic counters, status flags, and lock-free stacks and queues. However, atomically updating a single variable is not enough to ensure other data becomes visible to other threads. Concurrent design must also specify **memory ordering**: which operations are allowed to observe which other operations, and when a write establishes a synchronization relationship with a read on another thread.

## 1. What Is CAS?

Compare-and-swap is a conditional atomic operation. It compares the current value at a location with an expected value:

- If the current value equals the expected value, CAS writes the new value to that location and reports success.
- If the current value differs from the expected value, CAS does not write the new value and reports failure; the `expected` variable is updated with the observed current value.

You can think of CAS as an update "only if the state is still what I read." The comparison and write execute as an atomic unit, so two threads cannot both succeed based on the same stale value at the same linearization point.

```text
CAS(location, expected, desired)
    if location == expected:
        location = desired
        return SUCCESS
    else:
        expected = location
        return FAILURE
```

For example, a task's status may transition from `PENDING` to `RUNNING` exactly once. Multiple threads may try to transition the state, yet only one thread can replace `PENDING` with `RUNNING`; the remaining threads observe that the state has changed and fail.

### 1.1. CAS in C++

`std::atomic` provides two primary CAS methods:

- `compare_exchange_strong(expected, desired)`: not allowed to fail spuriously. If it returns `false`, the atomic value did not equal `expected` at the comparison.
- `compare_exchange_weak(expected, desired)`: may suffer spurious failure, meaning it can return `false` even when the current value still equals `expected`. Thus, it is normally used inside a retry loop.

Example of a one-time state transition:

```cpp
#include <atomic>

enum class State { pending, running, finished };
std::atomic<State> state{State::pending};

bool try_start() {
    State expected = State::pending;
    return state.compare_exchange_strong(
        expected,
        State::running,
        std::memory_order_acq_rel,
        std::memory_order_acquire
    );
}
```

If CAS succeeds, the state transitions from `pending` to `running`. If it fails, `expected` is overwritten with the state observed by CAS. The example uses `acq_rel` on success and `acquire` on failure; later sections explain what these orderings mean.

### 1.2. CAS Loops

When an update depends on the current value, a thread typically reads the value, computes the new value, and attempts CAS. If another thread changed it first, CAS fails; the thread must recompute based on the new value.

```cpp
#include <atomic>

std::atomic<unsigned> counter{0};

void increment() {
    unsigned expected = counter.load(std::memory_order_relaxed);

    while (!counter.compare_exchange_weak(
        expected,
        expected + 1,
        std::memory_order_relaxed,
        std::memory_order_relaxed
    )) {
        // On failure, expected is updated with the current value.
        // The loop will recompute expected + 1 and try again.
    }
}
```

In this example, `expected + 1` is recomputed on each iteration. If another thread incremented the counter, CAS fails and updates `expected`; the next attempt uses the new value. `memory_order_relaxed` is sufficient because the counter only needs atomic updates to itself, not to publish other data.

Never ignore the update to `expected`. If after a CAS failure the program keeps retrying with an old value saved in another variable, it can loop uselessly or overwrite logic based on stale state.

### 1.3. CAS Is Not Free

CAS is an atomic operation at the memory-model level, yet its cost depends on hardware architecture, data type, and contention level. Many threads continuously updating the same variable can bounce the cache line containing that variable back and forth between cores. Under high contention, a CAS loop may retry many times and burn more CPU than a mutex.

Not every `std::atomic<T>` type is implemented lock-free on every platform. If an application depends on that property, check `is_lock_free()` or `std::atomic<T>::is_always_lock_free` where appropriate. Using CAS does not automatically mean the entire algorithm is lock-free.

## 2. Why Is Atomicity Not Enough?

Suppose thread A writes an object and then sets a flag `ready = true`; thread B waits for the flag and then reads the object. We want to guarantee that when B sees `ready == true`, it also sees the data fields A wrote earlier.

If the flag is updated only with a relaxed atomic operation, the flag itself creates no synchronization relationship to publish the other writes. The CPU and compiler are allowed to reorder certain operations within the rules of the memory model; hence, atomicity of the flag alone does not guarantee visibility of accompanying data.

We must distinguish three properties:

- **Atomicity:** an operation on an atomic object is never observed as a half-completed update. Threads never see a torn value produced by a partial write of that operation.
- **Visibility:** when one thread publishes data, another thread can observe the published writes according to the synchronization relationships guaranteed by the memory model.
- **Ordering:** specifies which operations must be observed before or after other operations. This ordering constrains compiler and processor reordering within the bounds of the memory model.

An atomic variable can be updated atomically without properly publishing other non-atomic variables. To use an atomic as a synchronization signal, select the proper memory order.

## 3. The C++ Memory Model and Happens-Before

C++ specifies synchronization via relationships in an abstract memory model rather than forcing programmers to rely on cache details or machine instructions of a specific CPU.

### 3.1. Sequenced-Before and Happens-Before

Within a single thread, execution order is described by the **sequenced-before** relationship. If operation A is sequenced before operation B in the same thread, A is sequenced-before B.

Across threads, certain atomic operations or locks can establish a **synchronizes-with** relationship. This combines with sequenced-before to form **happens-before**. If a write to ordinary data happens-before the corresponding read, the reading thread is guaranteed to observe the data per memory model rules.

Example of publishing a read-only object after initialization:

```cpp
#include <atomic>
#include <string>

struct Payload {
    int id;
    std::string message;
};

Payload payload;
std::atomic<bool> ready{false};

// Thread A: writer
void publish() {
    payload.id = 42;
    payload.message = "initialized";
    ready.store(true, std::memory_order_release);
}

// Thread B: reader
void consume() {
    while (!ready.load(std::memory_order_acquire)) {
        // Wait for writer to publish data.
    }

    // Read payload after acquire observes the released true value.
    use(payload.id, payload.message);
}
```

This example assumes a one-time publication: the writer completes all writes to `payload` before storing `true` and does not modify `payload` afterward; the reader reads only after the loop observes `true`. The release `store` synchronizes-with the acquire `load` that reads the published value. The writes to `payload` are sequenced-before the release store, so they happen-before the reads of `payload` after the acquire load. Therefore, the non-atomic fields can be safely read in this one-time publication protocol.

If the writer continues modifying `payload` while readers read, or if multiple writers/readers follow a different protocol, the above example is no longer enough. In that case, locks, immutable versions, or a complete atomic protocol are required to protect lifecycles and updates.

### 3.2. Release and Acquire

**Release** is typically used on the publishing side. Operations before the release in the same thread cannot be observed as occurring after the publication under the guaranteed synchronization relationship.

**Acquire** is typically used on the receiving side. Operations after the acquire cannot be observed as occurring before the acquire if the acquire synchronizes-with the corresponding release.

When an acquire operation reads the value written by a release operation (or belonging to an appropriate release sequence), the two operations form a synchronizes-with relationship. This is the link that makes ordinary data written before the release visible after the acquire.

```mermaid
sequenceDiagram
    participant A as Thread A (writer)
    participant B as Thread B (reader)
    A->>A: Write payload.id and payload.message
    A->>B: ready.store(true, release)
    B->>B: ready.load(acquire) reads true
    Note over A,B: Release synchronizes-with acquire
    B->>B: Read published payload
```

Release/acquire does not mean "flush the entire cache to RAM" or "read directly from RAM." It is a synchronization rule of the memory model; hardware may implement it via appropriate instructions, memory barriers, or other mechanisms depending on the architecture.

## 4. Memory Orders in C++

Operations on `std::atomic` can specify a memory order. Weaker choices often allow more optimization, but require the author to understand the exact relationships needed.

| Memory order | Main meaning | Common use cases |
|---|---|---|
| `memory_order_relaxed` | Guarantees atomicity and the atomic object's own modification order; creates no synchronization with other operations | Statistics counters, sequence numbers not used to publish data |
| `memory_order_release` | Publishes prior operations in the thread | Storing a flag signaling data is ready |
| `memory_order_acquire` | Receives data published by a matching release | Loading a flag and then reading published data |
| `memory_order_acq_rel` | Combines acquire and release on an atomic read-modify-write operation | CAS or `fetch_add` that both consumes prior state and publishes new state |
| `memory_order_seq_cst` | Has appropriate acquire/release semantics and participates in a single consistent total order for `seq_cst` operations | Safe, easy-to-reason default when there is no reason for weaker optimization |

`memory_order_consume` exists in the standard, yet practical implementation and usage are complex; modern code generally prefers `acquire` when receiving published data.

### 4.1. Relaxed Is Still Atomic

With `memory_order_relaxed`, every atomic read/write still obeys atomicity and the object's own modification order. Two threads will never see an atomic write torn into pieces. However, `relaxed` creates no happens-before relationship for other variables.

For example, the counter in the CAS section validly uses `relaxed` if the count is used strictly for statistics and never as a signal that other data is ready. If a thread reads a counter and relies on it to access a data region initialized by another thread, an additional synchronization protocol is required.

### 4.2. Acquire and Release Need Not Match on the Same Statement

A release store typically pairs with an acquire load on the same atomic object. The acquire must read the published value or a value in its corresponding release sequence to form the synchronization relationship. Simply placing an acquire somewhere in the program without the matching read/write relationship is insufficient.

A read-modify-write operation like CAS can both consume old state via acquire and publish new state via release. When both directions are needed, use `memory_order_acq_rel` on the successful CAS. When CAS fails, it only performs a read; the failure branch's memory order cannot be `release` or `acq_rel`.

### 4.3. Sequential Consistency

`memory_order_seq_cst` provides a single total order across all `seq_cst` operations, in addition to appropriate acquire/release guarantees. This makes reasoning easier in many concurrency examples. It does not mean every operation in the entire program is automatically sequentially ordered; non-atomic operations and operations using weaker memory orders still require separate analysis under their own rules.

Atomic functions without an explicit memory order default to `memory_order_seq_cst`. This is an easy-to-understand starting default, and if optimization is needed, relax the ordering only after identifying which data is published and which happens-before relationships must hold.

## 5. Memory Orders in CAS

CAS overloads let you specify memory orders for success and failure:

```cpp
bool compare_exchange_weak(
    T& expected,
    T desired,
    std::memory_order success_order,
    std::memory_order failure_order
);
```

The two branches have distinct meanings:

- **Success:** CAS performs a read-modify-write operation. You may use `relaxed`, `release`, `acquire`, `acq_rel`, or `seq_cst` as needed.
- **Failure:** no write occurs; CAS only loads the current value into `expected`. Therefore, `failure_order` can only be `relaxed`, `acquire`, or `seq_cst`; it cannot be `release` or `acq_rel`, and cannot be stronger than `success_order` under standard constraints.

Some common pairs:

| Success order | Valid, commonly used failure orders |
|---|---|
| `relaxed` | `relaxed` |
| `release` | `relaxed` |
| `acquire` | `relaxed` or `acquire` |
| `acq_rel` | `relaxed` or `acquire` |
| `seq_cst` | `relaxed`, `acquire`, or `seq_cst` |

Example updating a state and consuming data published by a prior operation:

```cpp
std::atomic<int> state{0};

bool try_claim() {
    int expected = 0;
    return state.compare_exchange_strong(
        expected,
        1,
        std::memory_order_acq_rel,
        std::memory_order_acquire
    );
}
```

Here success uses `acq_rel` so the operation can both receive previously published state and publish new state. Failure uses `acquire` because the failing thread may need to read state just published by another thread. If the failure branch only needs to know CAS failed without reading accompanying data, `relaxed` can suffice.

## 6. CAS as a Linearization Point

In a concurrent data structure, we must identify the **linearization point**: the moment an operation is considered to take effect in the structure's abstract history.

For a CAS counter, the linearization point is the successful CAS. Failed CAS attempts do not change the value and simply cause the thread to retry. For transitioning a task from `PENDING` to `RUNNING`, the successful CAS is the moment one worker claims the task.

Linearization points help prove that concurrent operations can be treated as having occurred in a valid sequential order. Yet they do not solve every auxiliary data issue automatically. If CAS swaps a stack's head pointer, the algorithm must also ensure the pointed node still exists and its fields were properly published.

## 7. ABA and Data Lifecycles

A well-known bug in pointer-based CAS algorithms is **ABA**. Suppose thread A reads the stack head pointer having address `A`. Thread B pops that node, frees it, and another allocation creates a new node at the exact same address `A`. When thread A resumes, the pointer comparison sees that the address is still `A` and can succeed even though the object at that address has changed.

Example state sequence:

```text
Thread A: read head = A, pause
Thread B: head A -> B -> A (address A is reused)
Thread A: CAS(head, A, old_next) succeeds
          yet old_next may no longer be valid
```

Ways to handle this:

- **Tagged pointer / version counter:** pair the pointer with a version number incremented on each change; CAS compares both address and version. Check counter width and wraparound risks.
- **Hazard pointer:** threads publish nodes they might access; a node is freed only when no hazard pointer points to it.
- **Epoch-based reclamation:** defer freeing nodes until threads in old epochs have exited the access region.
- **Reference counting:** manage reference counts to defer object destruction, though increments/decrements and potential reference cycles must be handled safely.

ABA and use-after-free are related yet distinct problems. Tagged pointers help detect certain state changes; they do not by themselves guarantee memory has not been freed while a thread is reading. Object lifecycle management remains mandatory in lock-free structures.

## 8. From CAS to Lock-Free Data Structures

CAS is a tool for building lock-free structures, yet a CAS loop alone is not enough to conclude an algorithm has lock-free progress.

- **Obstruction-free:** an operation completes if run alone for long enough.
- **Lock-free:** within a finite interval, the system guarantees at least one thread completes an operation; a specific thread may still retry many times.
- **Wait-free:** every operation of every thread completes within a bounded number of steps, regardless of how other threads behave.

A CAS loop can starve a thread if other threads continually win. Under high contention, backoff, data partitioning, or a mutex may yield better overall throughput. Some atomic types may also not be lock-free on the target platform.

### 8.1. Example: Updating Elements in a Stack

A simple stack can keep a `head` pointer. On `push`, a thread creates a new node, sets `next` to the observed `head`, and uses CAS to swap `head`. If CAS fails, `head` has changed; the thread updates `next` and retries.

```cpp
struct Node {
    int value;
    Node* next;
};

std::atomic<Node*> head{nullptr};

void push(Node* node) {
    Node* expected = head.load(std::memory_order_relaxed);
    do {
        node->next = expected;
    } while (!head.compare_exchange_weak(
        expected,
        node,
        std::memory_order_release,
        std::memory_order_relaxed
    ));
}
```

The successful CAS is the linearization point of `push`. `release` publishes `node`'s contents and `next` link written before `node` became `head`. A thread reading `head` with `acquire` can observe the published fields.

This illustrates only `push`, not a complete stack safe for production use. `pop` must handle ABA and node reclamation; one must never `delete` a node while another thread could still be reading it. Node ownership rules, exception handling, and memory ordering across the entire algorithm must also be specified.

## 9. Choosing CAS, Atomics, or Mutexes?

| Need | Suitable option | Rationale and limits |
|---|---|---|
| Independent counter, publishing no other data | `fetch_add` or CAS with `relaxed` | Only needs atomic updates to the counter |
| Publishing data initialized once | Store-release and load-acquire | Establishes synchronization so readers see published data |
| Transitioning state if old state unchanged | Strong or weak CAS | Compares and swaps as an atomic operation |
| Update depending on current value | CAS loop | Reloads and recomputes under competition |
| Protecting multiple fields that must change together | Mutex is usually easier to verify | One lock protects the overall invariant and multiple data fields |
| Lock-free pointer-based structure | CAS with lifecycle management | Must solve ABA, node reclamation, memory ordering, and progress |

Do not use CAS just because it looks faster than a mutex. If an operation updates multiple fields or calls functions that can throw exceptions, a mutex is usually simpler. When using CAS, specify precisely which atomic object is the canonical source of truth, where the linearization point lies, how auxiliary data is published, and who owns memory deallocation.

## 10. Common Mistakes with CAS and Memory Orders

1. **Thinking CAS protects all related data:** CAS is atomic only on the operated-upon atomic object. Other variables need their own synchronization protocol.
2. **Using `relaxed` to publish data:** `relaxed` creates no synchronizes-with edge with readers; non-atomic data can still suffer data races.
3. **Forgetting `expected` updates on failure:** the next attempt must use the new value, not a stale copy.
4. **Ignoring spurious failure of weak CAS:** `compare_exchange_weak` must sit in a loop when failure does not mean the state definitively changed.
5. **Using `release` or `acq_rel` as failure order:** the failure branch only reads, so those orderings are invalid.
6. **Assuming `acquire` always synchronizes with any `release`:** `acquire` must read the published value or a corresponding release sequence on the same atomic object.
7. **Ignoring ABA and use-after-free:** pointer CAS does not automatically protect node lifecycles.
8. **Assuming atomics are always lock-free:** verify type and platform properties if that is a design requirement.
9. **Prematurely optimizing memory orders:** choosing the wrong order can introduce hard-to-reproduce bugs. Start with `seq_cst` or simple protocols, then relax only after proving and measuring.
10. **Spin-looping indefinitely in every case:** if another thread is stalled or contention is high, loops can burn CPU. Consider backoff or lock-based waiting.

## 11. How to Test and Reason

When reviewing CAS code, verify layer by layer:

1. **Values:** under what conditions does CAS succeed? On failure, what value does `expected` receive? Are there overflow or invalid-state edge cases?
2. **Linearization point:** at which successful CAS does the operation take effect? Is there any exit path reporting success when CAS failed?
3. **Synchronization:** which data is written before release? Which readers acquire? Does acquire actually read a value in the required release sequence?
4. **Lifecycle:** where are objects allocated, published, unlinked, and freed? Can any thread hold a pointer when an object is destroyed?
5. **Progress:** can a thread retry forever? Are there deadlocks, starvation, or excessive spinning?
6. **Performance:** measure retry counts, throughput, and latency across thread counts; compare with a mutex on realistic load.

ThreadSanitizer can catch many data races, yet it does not prove memory orders are right or that a lock-free algorithm always makes progress. Stress tests also do not cover every interleaving. For complex structures, check operation histories, model states, and consider linearizability proofs.

## 12. Design Process

When using CAS in a data structure, follow this sequence:

1. Identify which atomic variable represents which state and its associated invariants.
2. Write the desired sequential operation first, then define the condition allowing an update to proceed.
3. Identify which successful CAS is the linearization point.
4. Explicitly specify handling of CAS failures, updated `expected` values, and spurious failures of weak CAS.
5. List auxiliary data to publish; pick `relaxed`, `release`/`acquire`, `acq_rel`, or `seq_cst` based on required happens-before edges.
6. Check object lifecycles, ABA, and memory reclamation if using pointers.
7. Evaluate lock-free properties and starvation risk; do not infer progress merely from CAS presence.
8. Test and benchmark under representative load, comparing against a mutex-based solution.

CAS solves conditional updates on a single atomic object. Memory ordering solves how threads publish and observe related changes. Both parts must be designed together: value-wise correct CAS can still sit inside a broken publication protocol, and a proper release/acquire protocol cannot rescue a structure with lifecycle or ABA bugs. Only by understanding invariants, linearization points, and happens-before relationships can we apply CAS safely to concurrent data structures.
