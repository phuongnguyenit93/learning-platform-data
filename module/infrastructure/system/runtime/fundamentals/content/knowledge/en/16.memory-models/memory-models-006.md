# Atomic Read, Write, Update, and Compare-and-Exchange Operations

## 1. Why Are Atomic Operations Important?

When there is only one execution thread, a program can usually read a value, compute, and write back the result without worrying about another thread altering the data midway. In multithreaded or multi-core programs, multiple threads can access the same memory region concurrently. If one operation interleaves with another, the result may differ from what each thread thought it performed.

For example, two threads increment a counter:

~~~text
counter = 10

Thread A: read counter -> 10
Thread B: read counter -> 10
Thread A: compute 10 + 1, write 11
Thread B: compute 10 + 1, write 11
~~~

The final result is 11, even though two threads requested two increments. An ordinary increment can consist of separate read, compute, and write steps; if unprotected, those steps can interleave.

An **atomic operation** provides an operation unit that other threads observe as an indivisible action under the memory model contract. Atomic operations are commonly used to read, write, update, or conditionally modify a shared value.

In the **RUNTIME_FUNDAMENTALS** module, runtime refers to the mechanisms and services supporting the execution of **programs and software in general**, not specific to any single programming language. This lesson presents atomicity and memory coordination rules conceptually. Specific API names, CPU instruction sets, and exact guarantees depend on the runtime, operating system, architecture, and platform memory model.

### Learning Objectives

After this lesson, you will be able to:

1. Explain atomicity and distinguish it from ordinary read/write operations.
2. Distinguish atomic load, atomic store, read-modify-write, and compare-and-swap.
3. Describe the role of memory ordering in synchronizing data between threads.
4. Recognize data races, lost updates, tearing, and common memory coordination bugs.
5. Explain lock-free, wait-free, contention, and ABA conceptually.
6. Choose the appropriate atomic operation or synchronization mechanism for program requirements.

## 2. What Is Atomicity?

An operation is called **atomic** when it is treated as a unit that cannot be observed in a partially completed state under the system contract. Other threads observe the operation as if it occurred at a single point in the execution order permitted by the memory model.

This does not mean the CPU always executes a single machine instruction. An atomic API may be implemented using one or more hardware instructions, an internal lock, or a runtime protocol. What matters is that observable behavior satisfies the advertised atomic guarantee.

### 2.1. Example: Writing an Atomic Value

Suppose a shared variable is updated via atomic store:

~~~text
atomicStore(sharedState, READY)
~~~

Another thread reading the same variable with atomic load observes a valid value per the specified atomic order. It will not see half of the old value combined with half of the new value if that operation and width are guaranteed atomic by the API.

### 2.2. Atomicity Does Not Mean Multi-Step Transactions

An atomic update generally protects one operation or one memory location within its defined scope. It does not automatically turn a group of operations into a transaction:

~~~text
atomicStore(accountA, accountA - 100)
atomicStore(accountB, accountB + 100)
~~~

Each of the two operations above can be individually atomic, yet another thread can still observe a state where money has been subtracted from A without yet being added to B. When preserving invariants across multiple variables, a suitable synchronization or transaction mechanism is required.

### 2.3. Linearization Point

In many concurrent algorithms, we need to identify the logical instant at which an atomic operation is considered to have taken effect. That instant is called the **linearization point**. It may lie inside a hardware instruction or a synchronized implementation block.

This concept helps reason that multiple concurrent operations can be arranged into a valid order where each operation appears to occur atomically at a single moment, even though the operations actually overlap in time.

## 3. Atomic Load

**Atomic load** reads a value from a memory location declared or handled under atomic rules. The result is a complete value per the width and contract of the operation.

~~~text
value = atomicLoad(sharedCounter)
~~~

If multiple threads read and write that location using compatible atomic operations, each load observes a value belonging to the valid modification order of that location. It does not necessarily receive the latest value by wall-clock time; that also depends on memory ordering and cross-thread synchronization.

### 3.1. Atomic Read Does Not Automatically Ensure Related Data Is Ready

Suppose one thread writes data into a buffer and updates a `ready` flag. If another thread reads the flag atomically using too weak a memory order, it may lack the guarantee needed to see the buffer contents.

Atomic load solves the atomicity of reading the flag variable itself. For the flag to also synchronize other data, an appropriate memory order is needed—typically acquire on the read side paired with release on the write side.

### 3.2. Reading Multiple Variables Does Not Form an Atomic Snapshot

If you read A and then read B with two separate atomic loads, another thread can update between the two reads. The result can combine A from an earlier state and B from a later state. If you need a consistent snapshot of multiple values, you need a synchronization protocol, versioning, seqlock, lock, or wider atomic structure if supported by the platform.

## 4. Atomic Store

**Atomic store** writes a new value into an atomic location such that other atomic operations observe it as a complete update:

~~~text
atomicStore(sharedState, STOPPING)
~~~

Atomic store is useful for status flags, simple configuration values, or publishing a new state. However, an atomic store does not automatically guarantee that other data written earlier has also been published in order to reading threads.

### 4.1. Store Is Not a Conditional Update

If two threads both store to a variable, the final value depends on the order of the stores in the modification order established by the system. A store does not inspect the prior value. If the requirement is "change only if the current value is still X," a read-modify-write operation such as compare-and-exchange is needed.

### 4.2. Atomic Store and Overwritten Values

Atomic store prevents the write from tearing per its guarantee, but does not stop one thread from overwriting another thread's result. If two threads write two different states, both stores can succeed and one value will supersede the other. A conflict policy must be designed if overwriting is unacceptable.

## 5. Read-Modify-Write: Reading, Computing, and Writing as One Operation

**Read-modify-write (RMW)** is a class of atomic operations that read the current value, compute a new value, and write it back as a single atomic unit. Common operations include:

- Atomic increment/decrement.
- Atomic add/subtract.
- Atomic exchange.
- Atomic bitwise AND, OR, XOR.
- Compare-and-exchange.

### 5.1. Atomic Counter Increment

~~~text
atomicFetchAdd(counter, 1)
~~~

This operation reads the current value, adds 1, and updates the location as an atomic operation. If two threads execute it concurrently, both increments are ordered; the counter increases by two in total.

If the initial value is 10, after two atomic increments the result is 12. This differs from separate unsynchronized load, add, and store steps.

### 5.2. Atomic Exchange

~~~text
oldValue = atomicExchange(state, NEW_VALUE)
~~~

Exchange replaces the current value with a new value and returns the old value in the same atomic operation. It is useful when replacing a state while simultaneously learning what the prior state was.

### 5.3. Atomic Bit Updates

Some states are stored as bit flags. Atomic OR/AND/XOR operations allow setting, clearing, or toggling a set of bits without losing another thread's updates at the same location, within the operation's guaranteed scope.

~~~text
atomicFetchOr(flags, READY_BIT)
atomicFetchAnd(flags, NOT_READY_MASK)
~~~

If multiple threads update different bits concurrently, atomic RMW combines updates in a valid order. However, you must clearly define which bits belong to which component and which operations have authority to clear a flag.

## 6. Compare-and-Swap and Compare-and-Exchange

**Compare-and-swap (CAS)** or **compare-and-exchange (compare-exchange)** is a conditional atomic operation:

1. Read the current value.
2. Compare with the expected value.
3. If equal, replace with the desired value.
4. If unequal, leave the current value unchanged and report failure, usually accompanied by the observed value.

Pseudocode:

~~~text
success = compareExchange(
    location,
    expectedValue,
    desiredValue
)
~~~

CAS is commonly used to construct lock-free update algorithms, such as updating a list head pointer, transitioning states, or implementing complex counters.

### 6.1. Conditional Update Example

Suppose a state may transition from IDLE to RUNNING only if no other thread has claimed the work:

~~~text
success = compareExchange(state, IDLE, RUNNING)

if success:
    performTask()
else:
    reportAlreadyClaimed()
~~~

Only one thread can successfully change IDLE to RUNNING if other threads also use the matching atomic protocol. Remaining threads observe the changed state and do not claim that job.

### 6.2. CAS Loop

If the new value depends on the current value, the program can use a loop:

~~~text
while true:
    oldValue = atomicLoad(counter)
    newValue = calculateNext(oldValue)

    if compareExchange(counter, oldValue, newValue):
        break
~~~

If another thread changes `counter` after the load, CAS fails. The loop re-reads the new value and recomputes. This guarantees the update is applied only when the current value still matches the value the computation was based on.

The loop may retry many times under high contention. It does not automatically guarantee each thread completes within a bounded number of steps.

### 6.3. Weak and Strong Compare-Exchange

Some APIs offer two forms:

- **Strong compare-exchange:** fails only when the current value does not match `expected` per comparison rules.
- **Weak compare-exchange:** may suffer spurious failure even when the value matches, depending on the platform.

The weak form is typically used inside a retry loop, where a spurious failure simply triggers another iteration. The strong form is convenient when a single failure must be interpreted directly as the value no longer matching expectations. Exact naming and guarantees depend on the API.

### 6.4. Expected Value May Be Updated on Failure

Some compare-exchange APIs write the actual observed value back into the `expected` variable when comparison fails. When using a specific API, read its contract carefully so you do not inadvertently continue with a stale expected value.

## 7. Atomicity and Memory Ordering Are Two Different Issues

An atomic operation can guarantee its own value will not tear or lose updates. In concurrent programs, however, you also need to know **in what order other read/write operations may appear and when one thread's data becomes visible to another thread**.

That is the role of **memory ordering**.

For example, Thread A writes data and sets a flag:

~~~text
payload = prepareData()
atomicStore(ready, true)
~~~

Thread B waits for the flag and reads the data:

~~~text
if atomicLoad(ready):
    consume(payload)
~~~

Knowing only that `ready` is read/written atomically is insufficient to conclude `payload` is always published properly. An appropriate synchronization relationship between store and load is needed.

## 8. Acquire and Release

Two concepts commonly used to publish data across threads are **release** and **acquire**.

- **Release:** a write operation publishing state after prior operations in the thread per memory model rules.
- **Acquire:** a read operation receiving published state; when it synchronizes with a matching release, operations before the release become visible per the happens-before relationship.

Example:

~~~text
Thread A:
    payload = prepareData()
    atomicStoreRelease(ready, true)

Thread B:
    if atomicLoadAcquire(ready):
        consume(payload)
~~~

If the acquire load reads the value published by the corresponding release store, the memory model establishes a synchronization relationship so Thread B can read the `payload` prepared before `ready` was published.

### 8.1. Acquire/Release Is Not an Exclusive Lock

Acquire/release does not automatically prevent multiple threads from entering a processing region concurrently. They establish ordering and visibility when paired properly. If only one thread may modify a structure at a time, CAS, a mutex, or another protocol may be needed.

### 8.2. Release Does Not Mean Data Was Written to Storage Devices

Memory ordering concerns ordering and observability across threads in the memory model. It does not mean flushing to disk, sending over a network, or synchronizing with peripheral devices. Those requirements need dedicated I/O APIs and persistence guarantees.

## 9. Common Memory Ordering Levels

Some memory models offer multiple ordering levels. Exact names and details vary by API, yet can be understood conceptually:

| Level | General Guarantee | Common Use Case |
| --- | --- | --- |
| **Relaxed** | Operation remains atomic and has its own per-location modification order, without creating synchronization to publish other data | Statistics counters or independent values when no related data needs synchronization |
| **Acquire** | Prevents subsequent operations from being reordered before the acquire point per model rules; can receive data published by release | Reading flags or state used to receive published data |
| **Release** | Ensures prior operations are published before the release operation per synchronization relationship | Writing data then publishing readiness |
| **Acquire-release** | Combines acquire and release for a single RMW operation | Exchanging state where a thread both receives and publishes an update |
| **Sequentially consistent** | Adds a consistent global total order for `seq_cst` operations per model | When a simpler reasoning model is needed and overhead is acceptable |

Not every operation allows every ordering level. For instance, a pure store has no acquire meaning; a pure load has no release meaning. RMW operations can support both sides.

### 9.1. Relaxed Is Still Atomic

Relaxed does not mean the operation is non-atomic or allowed to read torn values. It preserves atomicity and modification order of the targeted location. What it does not provide is a synchronization relationship to publish other memory accesses.

For example, a retry counter may only need relaxed atomic increments if the goal is statistics and the counter is not used as a signal to read other data.

### 9.2. Sequential Consistency

Sequential consistency (`seq_cst`) lets you reason with a total order in which `seq_cst` operations appear consistent across threads. This is often easier to reason about, though it may restrict certain optimizations or increase cost depending on the platform.

`seq_cst` does not turn a sequence of multiple operations into a transaction and does not automatically protect other non-atomic data if the program still contains a data race.

### 9.3. Choose Minimal Yet Correct Ordering

Too weak an ordering can create hard-to-reproduce bugs; stronger ordering than needed can reduce performance. Start with a clear protocol, identify data relationships needing publication, then choose the weakest guarantee that remains correct. If you cannot yet prove a weaker ordering is safe, use a simpler mechanism or stronger ordering as recommended by the platform.

## 10. Data Races and Atomic Operations

A **data race** is a situation where multiple threads access the same data location concurrently, with at least one write and lacking synchronization per memory model rules. Depending on the platform, a data race can cause the program to have unguaranteed behavior.

Example:

~~~text
sharedValue = 0

Thread A: sharedValue = 1
Thread B: print(sharedValue)
~~~

If the two operations are unprotected and can execute concurrently, the program has a data race in models requiring synchronization for conflicting accesses.

### 10.1. Using Atomics for the Same Location

~~~text
atomicStore(sharedValue, 0)

Thread A: atomicStore(sharedValue, 1)
Thread B: value = atomicLoad(sharedValue)
~~~

Operations on the same location use a compatible atomic interface. The load receives a valid value per atomic order, though it may see 0 or 1 depending on order.

### 10.2. Do Not Mix Atomic and Non-Atomic Accesses Arbitrarily

If one thread uses an atomic store while another thread reads the same location with an unsynchronized ordinary operation, the program may still violate the memory model. Maintain a consistent contract: all conflicting concurrent accesses must be protected by the same appropriate synchronization protocol.

### 10.3. Atomics Do Not Replace Every Lock

Atomics suit small state and simple operations. When a structure has multiple fields that must change together, a mutex or transaction is usually easier to prove correct. Trying to use multiple separate atomic variables to replace one lock can expose invalid intermediate states.

## 11. Tearing and Operation Width

**Tearing** is the phenomenon where a read observes part of old data and part of new data because a write was split into multiple parts that a reader can interleave with.

Conceptual example with a wide value:

~~~text
Old value: [ high part A ][ low part A ]
New value: [ high part B ][ low part B ]

If the write is split and a read interleaves:
           [ high part B ][ low part A ]
~~~

An atomic API guarantees atomic operations within the width and conditions it advertises, preventing tearing at that location.

### 11.1. Do Not Assume Every Size Is Lock-Free or Atomic

Platforms typically have directly supported atomic widths. For larger widths, improper alignment, or special data types, the runtime may use internal locks or not support that operation.

Therefore:

- Check widths guaranteed by the API.
- Obey alignment requirements.
- Do not assume a large data type is always handled by a single CPU instruction.
- Distinguish "atomic by contract" from "lock-free by implementation."

### 11.2. Alignment

Some architectures require addresses to be aligned to the operation width to support atomic operations efficiently or validly. Unaligned atomic accesses can be slow, require special mechanisms, or be unsupported.

Follow alignment requirements of the API and platform rather than guessing from how a variable is laid out in memory.

## 12. Lock-Free, Wait-Free, and Progress Guarantees

Atomic operations are often used to build non-blocking data structures, yet not all atomic operations carry the same progress guarantee.

- **Blocking:** a thread may have to wait for another thread to release a lock or finish an operation.
- **Lock-free:** the system guarantees that within a finite number of steps, at least one thread in the group completes an operation; an individual thread may still retry repeatedly.
- **Wait-free:** every operation of every thread completes within a bounded number of steps, regardless of whether other threads make progress.
- **Obstruction-free:** a thread can complete if run alone long enough without contention interfering.

These are progress guarantees, not simple measures of speed. A lock-free algorithm can be slower than a mutex under real workloads, especially under high contention.

### 12.1. Atomic Does Not Mean Lock-Free

An API may ensure atomicity using an internal lock if hardware does not directly support that width or operation. The operation is still atomic by contract, yet not lock-free.

If a system strictly requires lock-free or wait-free behavior, check the guarantees of the type and API on the target platform. Do not conclude it merely from the word `atomic` in a function name.

### 12.2. Why Might Lock-Free Have to Retry?

In a CAS loop, if multiple threads update the same location concurrently, one thread can succeed first and make the other threads' `expected` values stale. Those threads must re-read, recompute, and try again.

The system can still be lock-free because some thread is making progress, yet there is no guarantee each thread finishes within a fixed number of attempts.

## 13. The ABA Problem

The **ABA problem** can occur in a CAS algorithm when one thread reads value A, gets paused, and another thread changes the value from A to B and back to A. When the first thread resumes, the comparison sees the current value is A again and assumes nothing changed.

~~~text
Thread A: read pointer = A
Thread A: paused

Thread B: A -> B
Thread B: B -> A

Thread A: CAS(expected = A, desired = C)
          comparison sees A and can succeed
~~~

The value matches, yet history and associated state may have changed. With pointers to nodes, the old memory region may have been freed and reused for a different object at the same address.

### 13.1. Ways to Mitigate ABA Risk

- Attach a version counter or tag to the compared value.
- Use tagged pointers if width and platform support it.
- Defer memory reuse using hazard pointers, epoch-based reclamation, or an equivalent mechanism.
- Use locks if the protocol does not require a lock-free algorithm.

Versions/tags help detect that a value changed and returned, though you must also account for version counter overflow and atomic representation. Safe memory reclamation must match the data structure.

## 14. Contention, Cache Coherence, and False Sharing

When multiple cores continuously update the same atomic variable, cores must coordinate cache-line ownership. This can create **contention**, lowering throughput even though each individual operation is very short.

### 14.1. Contention on One Variable

A global counter incremented continuously by many threads can become a hotspot. Every core must contend to update the same location. If only the final sum is needed, use per-thread local counters and aggregate periodically, or partition data.

### 14.2. False Sharing

**False sharing** occurs when threads update logically distinct variables that sit on the same cache line. Hardware manages coherence at cache-line granularity, so updates can still bounce the cache line back and forth between cores.

Mitigations include aligning or padding data structures, separating hot variables onto different cache lines, or changing aggregation strategies. Cache-line size depends on architecture; do not hardcode assumptions if platforms can vary.

### 14.3. Stronger-Than-Needed Atomics Can Increase Cost

An atomic operation with strong ordering may require additional constraints for the CPU or compiler. On hot execution paths, ordering and data placement affect performance. Optimize only after the protocol is correct and representative measurements exist.

## 15. When to Use Atomics, When to Use Mutexes?

Atomics and mutexes solve related problems with different scopes:

| Need | Atomics Typically Fit | Mutex / Lock Typically Fits |
| --- | --- | --- |
| Read/write a simple state | Yes | Usable, but adds lock overhead |
| Increment a counter or update bit flags | Yes, via RMW | Usable if tied to other multi-field state |
| Transition state if value still matches expectation | Yes, via CAS | Usable inside a critical section |
| Update multiple fields consistently at once | Hard using separate atomics alone | Usually easy to prove correct |
| Perform a long sequence possibly waiting on I/O | Unsuitable for keeping an atomic protocol prolonged | Lock can protect state, though avoid holding locks across long I/O if possible |
| Wait on conditions or complex queues | Requires specialized structures | Mutex paired with condition variable is usually easier to understand |

### 15.1. Start from Data Invariants

Before picking a primitive, define what must always remain true. For example, two fields `balance` and `version` must change together; or only one worker may claim a job. If an invariant spans multiple fields, a lock around the update region can be simpler than multiple atomic operations.

### 15.2. Atomics for Small State, Protocols for Large Structures

Atomics fit when you can clearly specify a single atomic update point and required memory order. A lock-free queue or linked list is not just a few CAS calls; it requires rules for nodes, ownership, memory reuse, ABA, and progress.

Without measured performance necessity, mutex-based structures are usually easier to maintain and test.

## 16. What Atomics Do Not Guarantee

An atomic operation does not automatically provide every concurrency property an application might need.

| Guaranteed by Atomics per Contract | Not Automatically Guaranteed |
| --- | --- |
| Operation on the location is handled atomically | A group of multiple locations is updated as a transaction |
| Avoids lost updates when using RMW properly | Multi-field business state is always consistent |
| Modification order for the atomic location | All other data automatically becomes visible at the right time |
| No tearing within supported width | Arbitrary widths or all data types are lock-free |
| Conditional CAS on compared value | Absence of ABA or safe memory reuse |
| Can support non-blocking algorithms | Every thread always finishes quickly without retrying |
| Synchronization between threads per memory ordering | Synchronization with disk, network, or peripheral devices |

### 16.1. Volatile Does Not Replace Atomics

A `volatile` attribute or keyword in some environments can affect access optimizations or observability of a variable. However, it does not inherently turn an increment into an atomic operation and does not fully replace inter-thread synchronization protocols.

The meaning of `volatile` differs across languages, compilers, and APIs. For multithreaded synchronization, use atomic primitives or locks with clear contracts.

### 16.2. Atomics Are Not General Memory Fences

Some platforms provide fences/barriers to constrain the ordering of memory accesses. A fence does not automatically make an ordinary access atomic; it must be used within a synchronization protocol defined by the memory model.

### 16.3. Atomics Do Not Synchronize Devices in the Usual Way

Memory regions used for memory-mapped I/O or devices may have separate rules for ordering, cacheability, and access width. Do not blindly apply atomics intended for ordinary RAM to device registers. Use APIs and barriers specified by the platform/driver.

## 17. End-to-End Examples: Publishing Data and Claiming Work

### 17.1. Publishing an Initialized Structure

Thread A creates data and publishes the pointer:

~~~text
Thread A:
    object = allocateObject()
    initializeAllFields(object)
    atomicStoreRelease(sharedPointer, object)

Thread B:
    object = atomicLoadAcquire(sharedPointer)
    if object != null:
        useFields(object)
~~~

Release/acquire establishes a publication relationship if the load reads the value stored by the matching release. Thread B can observe fields initialized before the pointer was published, under the memory model contract.

The example assumes the object's lifetime is preserved while Thread B uses it. If Thread A or another thread can free the object concurrently, ownership, reference counting, hazard pointers, epochs, or locks are still required to keep the object alive.

### 17.2. Claiming a Job Exactly Once

~~~text
if compareExchange(jobState, PENDING, CLAIMED):
    processJob()
else:
    anotherWorkerHasClaimedOrFinished()
~~~

CAS lets one worker transition state from PENDING to CLAIMED. Yet if processing the job requires updating multiple fields, writing durable results, or handling mid-flight failures, the application still needs a full state protocol, potentially involving locks, transactions, or intermediate states.

### 17.3. Statistics Counter

~~~text
onRequestCompleted():
    atomicFetchAdd(completedRequests, 1, RELAXED)
~~~

If the counter serves purely for statistics and is not used as a signal publishing other data, relaxed ordering may suffice under supported models. If another thread reads the counter and relies on it to access another structure, re-evaluate the synchronization relationship.

## 18. Testing and Debugging Atomic Operations

Concurrency bugs are often hard to reproduce because they depend on scheduling, core counts, and timing. A program passing repeatedly does not prove the protocol is correct.

Verification practices:

1. Identify all memory locations shared between threads.
2. List reads, writes, and updates on each location.
3. Confirm every conflicting access uses atomics or suitable synchronization.
4. Explicitly document release/acquire relationships or required event orderings.
5. Check CAS algorithms under failure and retry.
6. Check ABA and memory reuse timing.
7. Run under multi-thread and multi-core load.
8. Use race detectors, sanitizers, or analysis tools if supported by the platform.
9. Measure contention, cache-line bouncing, and false sharing.
10. Verify actual lock-free guarantees of types and APIs on the target architecture if required.

### 18.1. Do Not Check Only the Final Result

A counter test might verify the final sum is right while missing a publication ordering bug in another structure. Check invariants, observable intermediate states, and behavior when a thread stalls between steps.

### 18.2. Reason with Small Models

For critical protocols, write out each thread's operations and enumerate possible interleavings. Model checkers or stress tests can help uncover bugs, but do not replace understanding the memory model and API contract.

## 19. Common Misconceptions

**Misconception 1 — "Atomic means the whole function executes in one CPU instruction."**  
Atomic describes an observable guarantee. Implementations may involve multiple instructions or internal locks.

**Misconception 2 — "Atomic reads and writes automatically synchronize all other data."**  
Atomicity and memory ordering are two separate issues. Publishing data requires appropriate synchronization relationships.

**Misconception 3 — "Atomic increment is equivalent to load, add, then store."**  
Three separate operations can interleave and lose updates; RMW merges them into one atomic unit.

**Misconception 4 — "Relaxed means non-atomic."**  
Relaxed preserves atomicity for the accessed location, but provides no synchronization relationship for other data.

**Misconception 5 — "CAS never fails spuriously."**  
Some APIs provide weak compare-exchange allowing spurious failure; loops must handle retries.

**Misconception 6 — "Atomics are always lock-free."**  
The runtime may use internal locks to uphold atomic guarantees for types or widths not directly supported by hardware.

**Misconception 7 — "One atomic variable protects a multi-field structure."**  
An atomic only protects operations within its own scope. Multi-field invariants need a broader protocol.

**Misconception 8 — "Volatile is enough for multithreading."**  
Volatile does not inherently provide atomicity and synchronization relationships like atomics or mutexes.

**Misconception 9 — "CAS eliminates all races and ABA."**  
CAS only compares values per its rule. ABA and memory lifecycle still require handling.

**Misconception 10 — "Lock-free is always faster than mutexes."**  
Contention, retries, cache coherence, and complexity can make lock-free algorithms slower under real loads.

## 20. Knowledge Self-Check

### Scenario A: Lost Update

Two threads increment a counter via a sequence of load, add 1, and store. Why can the result increase by only one?

**Hint:** Both can read the same old value and write the same new value. Use atomic RMW to combine read-update into one operation.

### Scenario B: Publishing Data

Thread A initializes a structure then sets a `ready` flag. Thread B sees `ready` as true, yet the data is not guaranteed visible. What must be examined?

**Hint:** Use store release when publishing and load acquire when receiving the state; ensure the load reads the corresponding published value.

### Scenario C: CAS Loop

A CAS fails because another thread just updated the variable. Should you keep using the value computed from the old read?

**Hint:** No. Re-read the current value, recompute the new value, and attempt the next CAS.

### Scenario D: ABA

A pointer changes A to B and back to A before another thread executes CAS. Why might CAS fail to detect the change?

**Hint:** Comparison only sees the current value equals expected A; version/tags or memory reuse management mechanisms are needed.

### Scenario E: Atomic or Mutex?

An operation must update three fields simultaneously and keep them consistent. Which choice should you start from?

**Hint:** Define the invariants; a mutex around the update region is usually easier to prove correct than three separate atomics.

### Scenario F: Lock-Free

A CAS loop algorithm uses no mutexes, yet one thread can retry indefinitely under contention. Can it be lock-free without being wait-free?

**Hint:** Yes. Lock-free guarantees progress of at least one thread in the group; wait-free guarantees a bounded step count for every thread.

## 21. Core Takeaways

**Atomic operations provide indivisible units of reading, writing, or updating under the memory model contract.** They are foundational tools for coordinating shared data access across threads.

- Atomic load and store read/write a location under atomic guarantees.
- Read-modify-write combines read, compute, and write; CAS updates conditionally based on an expected value.
- Memory ordering specifies ordering and visibility of data; acquire/release is commonly used to publish data across threads.
- Relaxed remains atomic yet does not automatically establish synchronization for other data.
- Atomics do not automatically protect multi-variable transactions, eliminate ABA, or guarantee lock-free execution.
- Contention, cache coherence, and false sharing can impact performance.
- Mutexes usually fit protecting complex invariants; atomics fit small state and updates with clear protocols.
- Volatile, memory fences, and device I/O operations have their own contracts and cannot arbitrarily substitute for atomics.

Start from data invariants and required synchronization relationships, then choose primitives with matching contracts. This is foundational knowledge about **memory models of program runtimes and software in general**, independent of programming language.
