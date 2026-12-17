# Happens-Before Relationships and Safe Data Publication

## Learning Objectives

In the **Memory Models** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independent of Programming Languages**, this lesson helps you:

1. Explain why instruction order in source code is not always the order observed by other threads.
2. Understand **happens-before** as a partial order relationship used to reason about ordering and data visibility.
3. Distinguish program order, synchronization order, synchronizes-with, happens-before, and per-location memory consistency.
4. Recognize the roles of mutexes, atomic operations, release/acquire, thread start/join, and message passing.
5. Understand **safe publication**: how to publish an object or data structure so the receiver observes the initialized state per contract.
6. Analyze data races, visibility bugs, reordering, and common pitfalls when sharing data across threads.

> **Scope:** Runtime in this module means the execution environment of **programs and software in general**, not belonging to a single programming language. Happens-before is a common concept in concurrent memory models, though exact rules for data races, atomics, volatile, and synchronization vary across languages, runtimes, compilers, and operating systems. Examples below describe general principles; implementations must follow the contract of the platform in use.

## 1. Why Do We Need a Memory Model?

In a single-threaded program, we usually reason in statement order: step A executes then step B, so B uses A's result. When multiple threads run concurrently, however, each thread can observe data updated by another thread.

A concurrent program involves at least three operational layers:

- **Source code and compiler/runtime:** can optimize, reorder, or eliminate operations while preserving behavior permitted by the memory model.
- **CPU and memory subsystem:** can execute or make load/store operations observable in an order different from intuitive source order.
- **Other threads and processors:** can observe updates at different times depending on synchronization mechanisms and the memory model.

For instance, Thread A initializes a structure and writes a `ready` flag; Thread B sees `ready` and reads the structure. Without an appropriate synchronization relationship, B seeing the new flag **does not automatically guarantee** B also sees all data fields initialized earlier.

The memory model determines which behaviors are allowed and which ordering relationships a program can rely on. It helps answer:

- When is a thread guaranteed to observe data written by another thread?
- Which operation must occur before another operation?
- When are the compiler and CPU allowed to alter observation order?
- Where is synchronization needed to publish a data structure safely?

## 2. Order Within One Thread vs. Order Across Multiple Threads

Within the same thread, there is **program order**: the order guaranteed by the platform's model for operations of that thread. Yet program order does not mean every physical operation always executes strictly sequentially like reading source code; the compiler and CPU may optimize if doing so does not alter permitted observable behavior in that context.

Across two threads, simply looking at statement positions in two code blocks is insufficient to determine a global order.

~~~text
Thread A:                    Thread B:
    data = 42                    value = data
    ready = true                 seen = ready
~~~

Without synchronization, Thread B may read `ready` before seeing its new value, or see the new `ready` while still reading stale `data`, depending on the memory model and access types. A program cannot rely on a desired order merely because Thread A wrote `data` before `ready`.

### The Ordering Relationship Is a Partial Order

In a concurrent program, not every pair of operations has a defined before/after relationship. Two independent operations may remain unordered by the model. This is a **partial order**.

~~~mermaid
flowchart LR
    A1["A: initialize data"] --> A2["A: publish ready"]
    A2 -->|"synchronize"| B1["B: observe ready"]
    B1 --> B2["B: read data"]
    X["Independent task"]
~~~

Edges represent justified ordering relationships. Independent task `X` has no ordering relationship with the other steps if the program does not create one.

## 3. What Is Happens-Before?

**Happens-before (HB)** is a logical ordering relationship between operations. If operation A happens-before operation B, the memory model requires A's effects to be accounted for before B according to that model's observation and synchronization rules.

Happens-before is not a wall-clock timer, nor does it necessarily mean A finished earlier in physical time across all CPU cores. It is a relationship deduced from program rules and synchronization mechanisms.

In common formulations, HB is constructed from:

1. **Program order:** guaranteed order between operations within the same thread.
2. **Synchronization edge:** synchronization relationship defined by primitives or events in the memory model.
3. **Transitivity:** if A happens-before B and B happens-before C, then A happens-before C.

~~~text
A --program order--> B --synchronizes-with--> C --program order--> D

Therefore:
A happens-before D
B happens-before D
A happens-before C
~~~

Not every pair of operations occurring close together or on the same machine automatically creates a synchronization edge. There must be a recognized primitive, protocol, or platform rule.

### HB Is Not a Total Order Across All Operations

If A and B are not connected by program order, a synchronization edge, or transitivity, they may be unordered relative to each other. In that case, do not infer a global total order merely from printed log order or timestamps observed in a single run.

## 4. Program Order, Synchronizes-With, and Transitivity

Three concepts must be distinguished:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Program order** | Order of operations within the same thread per the model contract | Writing a structure then performing a publish operation in the same thread |
| **Synchronizes-with** | Synchronization edge between operations in different threads/contexts per primitive rules | Unlocking a mutex received by a matching lock |
| **Happens-before** | Relationship deduced from program order, synchronization edges, and transitivity | Initialization in A HB the read after B receives synchronization |

### Example Using a Mutex

~~~text
Thread A:
    lock(mutex)
    shared_data = 42
    unlock(mutex)

Thread B:
    lock(mutex)
    value = shared_data
    unlock(mutex)
~~~

When Thread B acquires the same mutex after Thread A's corresponding unlock per the mutex contract, the unlock and lock establish a synchronization relationship. Combined with program order:

- Writing `shared_data` occurs before unlock in Thread A.
- Unlock synchronizes-with the corresponding lock in Thread B.
- That lock occurs before the read in Thread B.

By transitivity, writing `shared_data` happens-before the read. The reader is guaranteed to see the state published through the mutex, provided the data is not mutated concurrently in violation of the rules.

### Transitivity Is Crucial

Suppose:

~~~text
Thread A: initialize config -> unlock(M1)
Thread B: lock(M1) -> update state -> unlock(M2)
Thread C: lock(M2) -> read config and state
~~~

If the lock/unlock pairs create valid synchronization relationships under the model, information can propagate through Thread B to Thread C. C does not need to synchronize directly with A; the HB relationship is deduced across the chain.

## 5. Visibility, Ordering, and Atomicity Are Three Distinct Issues

These terms are often used together, yet they answer separate questions:

| Property | Question | Typically Related Mechanisms |
| --- | --- | --- |
| **Visibility** | Does another thread observe the update? | Synchronization, release/acquire, locks |
| **Ordering** | Which operations are guaranteed to be ordered before/after others? | Happens-before, memory order, barriers |
| **Atomicity** | Is an operation observed as an indivisible unit per the contract? | Atomic operations, locks, or corresponding primitives |

A write may be atomic without publishing earlier writes before it. Conversely, a synchronization mechanism may ensure ordering and visibility for protected data without making every complex operation atomic if it falls outside the protected region.

For example, an atomic flag can be updated atomically, yet with too weak a memory order or without a proper protocol, it may fail to publish other data properly. **An atomic flag does not automatically make an entire data structure atomic.**

## 6. Safe Publication

**Safe publication** is the practice of passing an object or data structure from creator to consumer so the receiver observes the initialized state in accordance with the memory contract.

Conceptual workflow:

1. One thread creates the object.
2. That thread fully initializes all required fields and invariants.
3. That thread publishes the reference via an appropriate synchronization mechanism.
4. The receiving thread observes the reference with an operation matching the publication mechanism.
5. The receiving thread uses the object only after the ordering/visibility relationship has been established.

~~~mermaid
sequenceDiagram
    participant A as Thread A - publisher
    participant S as Synchronization mechanism
    participant B as Thread B - consumer
    A->>A: Allocate and initialize object
    A->>S: Publish reference via release/unlock
    S-->>B: Acquire/lock receives publication
    B->>B: Read reference and initialized fields
~~~

The essential point is that the publishing and receiving mechanisms must establish a synchronization relationship under the memory model in use. Merely storing a reference into a shared variable is insufficient.

### Example of Safe Publication Using a Mutex

~~~text
Publisher:
    object = create_object()
    object.field_a = 10
    object.field_b = 20

    lock(publication_mutex)
    shared_reference = object
    unlock(publication_mutex)

Consumer:
    lock(publication_mutex)
    local = shared_reference
    unlock(publication_mutex)

    if local != null:
        use(local.field_a, local.field_b)
~~~

The mutex protects publishing and reading the reference. Object initialization occurs before unlock in the same thread; the consumer acquires the matching lock before using the reference. If the object continues to be modified after publication, those modifications also require their own synchronization protocol.

## 7. Release/Acquire: Publishing via Atomic Operations

Some memory models provide **release** and **acquire** for atomic operations:

- **Release operation:** publishes operations before it per memory model rules.
- **Acquire operation:** when observing a value published by a release operation (or a corresponding model-defined relationship), establishes ordering so operations after the acquire can see the effects published by the release.

Conceptual example:

~~~text
Publisher:
    data = 42
    atomic_store(ready, true, release)

Consumer:
    if atomic_load(ready, acquire) == true:
        value = data
~~~

If the acquire operation reads the value published by the release store under the model's exact relationship, writing `data` before release happens-before reading `data` after acquire. The receiver can use the published data.

**Not every acquire load automatically synchronizes with every release store.** There must be a valid read/write relationship or release sequence per the specific model. If the acquire reads an older value, the synchronization condition may not be met.

### Release/Acquire Does Not Replace All Atomic Operations

Release/acquire establishes ordering and visibility through a protocol. It does not automatically:

- Protect multiple writers concurrently updating a complex structure.
- Prevent two threads from overwriting the same data without exclusion rules.
- Make non-atomic fields safe while a data race remains.
- Ensure an object is not freed while a consumer uses it.
- Ensure data is persisted to disk or a device.

To ensure lifetime, you need ownership/references or a safe reclamation mechanism; to protect concurrent updates, you may need mutexes, an atomic protocol, or message passing.

## 8. Thread Start, Join, and Lifecycle Synchronization Points

Certain thread lifecycle events can establish synchronization relationships:

- Initializations performed before creating/starting a thread can be published to the new thread per the API contract.
- When a thread terminates and another thread successfully joins/waits on it, operations before thread termination can be observed after the join point per the platform contract.

Example:

~~~text
Main thread:
    config = load_and_initialize()
    start(worker)
    join(worker)
    read_worker_result()

Worker:
    read(config)
    result = process(config)
~~~

A new thread should not assume all global data is automatically safe; the synchronization relationship stems from how the thread is created and how data is shared per the API. Similarly, `join` lets the main thread wait for the worker to finish and observe results per the synchronization contract.

Do not access results before the worker completes if the data is written by the worker without another synchronization mechanism.

## 9. Message Passing and Queues

Instead of sharing a mutable structure across multiple threads, a program can send messages through a queue or channel:

~~~mermaid
flowchart LR
    A["Producer thread"] -->|"send message"| Q["Queue / channel"]
    Q -->|"receive message"| B["Consumer thread"]
    B --> C["Process data"]
~~~

A properly implemented queue/channel can provide synchronization at send and receive points. Transferred data may be:

- An independent copy.
- A handle whose ownership is transferred.
- A reference to immutable data.
- A buffer from a pool with an explicit borrow/return protocol.

Message passing often reduces the need to share mutable state, yet does not eliminate all lifetime concerns. If a message only contains a pointer to a buffer that the producer frees too early, the consumer still hits a use-after-free. You must define whether messages transfer copies or transfer ownership.

## 10. Data Races and Unguaranteed Behavior

A **data race** usually refers to a situation where multiple threads access the same memory location, at least one access is a write, and the required synchronization relationship is absent between those accesses. The exact formal definition depends on the language/runtime memory model.

Example:

~~~text
Thread A: shared_counter = shared_counter + 1
Thread B: shared_counter = shared_counter + 1
~~~

An increment comprises read, compute, and write; without atomics or locks, two threads can overwrite each other's result. This is a lost update. In some memory models such as C/C++, a data race on non-atomic variables can lead to undefined behavior; other models may define different behaviors yet still fail to guarantee the expected result.

### Data Race vs. Race Condition

- **Data race** is a technical concept regarding unsynchronized memory accesses per the memory model definition.
- **Race condition** is a logic error when the outcome depends on the order or timing of concurrent events.

A program can avoid data races yet still have a logic race condition—for instance, two valid tasks updating state in an unintended order. Conversely, a data race is usually a serious defect requiring immediate remediation.

## 11. Reordering: Compilers and CPUs Can Change Observed Order

When optimizing, the compiler can move operations if doing so does not violate behavior guaranteed by the program's model. CPUs can also execute loads/stores in ways that allow multiple operations to overlap or be observed out of order, as long as they conform to the architecture and memory ordering.

Illustrative example:

~~~text
Thread A:                    Thread B:
    x = 1                        r1 = y
    y = 1                        r2 = x
~~~

Without synchronization and with variables accessed in a way that permits reordering, some weak models allow Thread B to observe `r1 = 1` while `r2 = 0`, even though Thread A's source code wrote `x` before `y`. Exact possibilities depend on the memory model, atomicity, and access types.

### Cache Coherence Does Not Replace Memory Ordering

Many CPUs have cache coherence mechanisms to coordinate cached copies of the same memory location. However, per-location coherence does not automatically guarantee observation order across **different memory locations**.

Therefore:

- "The CPU has cache coherence" does not mean all writes are automatically published in order.
- "A flag was written" does not mean all prior data writes automatically become visible as desired.
- Compilers can also optimize order; relying solely on hardware assumptions is insufficient.

The memory model and synchronization primitives form the shared contract across compiler, runtime, and hardware.

## 12. Memory Barriers and Fences

A **memory barrier/fence** is a mechanism restricting how memory operations may be ordered or observed across a point in the program.

A fence can:

- Prevent certain load/store operations from moving across the fence boundary per memory model rules.
- Coordinate with atomic operations to establish ordering relationships.
- Be mapped by the runtime/compiler to hardware instructions or other mechanisms.

A fence is not simply a "flush all caches" operation, nor does it automatically establish every synchronization relationship without a matching protocol. Nor does a memory barrier replace locks when mutual exclusion or protecting a multi-field invariant is required.

### Prefer High-Level Primitives When Possible

Mutexes, semaphores, condition variables, channels, or standard atomic APIs usually express intent more clearly than manually placing fences. Hand-crafting low-level memory ordering is prone to hard-to-reproduce, platform-dependent bugs.

## 13. Why Is Volatile Often Insufficient?

The `volatile` keyword or attribute has different meanings across languages, compilers, and APIs:

- In some environments, it tells the compiler to perform observable accesses under specific rules.
- In other environments, it relates to MMIO or device access.
- Some languages define volatile semantics involving certain ordering/visibility guarantees, yet still differing from atomics and locks.

Therefore, **do not assume volatile is a universal multithreaded synchronization primitive**. It does not automatically make a read-modify-write atomic, does not necessarily establish full happens-before, and does not automatically protect multi-field structures.

When data must be published between threads, use synchronization primitives defined by the platform memory model: mutexes, atomic release/acquire, channels, or equivalents. Use `volatile` only for its intended purpose and exact platform contract.

## 14. Publishing Immutable Objects

An **immutable** object does not change its observable state after initialization finishes. This greatly reduces synchronization requirements for subsequent reads because there are no competing writers.

However, immutability **does not automatically solve initial publication**. Receivers must still observe the reference and initialized fields properly under the memory model.

Appropriate workflow:

1. Create the object privately before sharing externally.
2. Set all fields and invariants.
3. Publish through a mechanism with a synchronization relationship.
4. After publication, do not mutate immutable state.
5. Manage lifetime so the object stays alive for all reads.

If a field is modified after publication, the object is no longer immutable in that sense; synchronization is required for the mutable field, or the entire object must be replaced with a new version under a safe protocol.

## 15. The Double-Checked Locking Pattern and Its Risks

A common pattern is initializing a singleton lazily only when needed, checking a flag both before and after acquiring a lock. This pattern can fail if publishing the reference lacks proper ordering.

Unsafe conceptual example:

~~~text
if instance == null:
    lock(mutex)
    if instance == null:
        instance = create_and_initialize()
    unlock(mutex)
return instance
~~~

If the unlocked read is non-atomic or lacks appropriate acquire/visibility rules, a thread may observe an invalid published state under the platform memory model. In some implementations, it could observe the reference before all initialized fields are properly visible.

Safe implementations depend on the platform:

- Use a once/lazy initialization facility provided by the runtime.
- Use an atomic reference with proper release/acquire rules and synchronized writes.
- Use the lock on the read path too when simplicity and correctness take priority.
- Use static/module initialization if the platform guarantees order and thread-safety.

Never copy a double-checked locking pattern from one language to another without verifying the semantics of atomics, volatile, and initialization.

## 16. Lifetime and Safe Publication Must Go Together

A safely published reference can still point to an object freed too early. Thus, you must address all three together:

- **Publication safety:** receivers see the initialized state.
- **Lifetime safety:** the object stays alive for as long as receivers use it.
- **Mutation safety:** changes after publication are synchronized.

~~~mermaid
flowchart TD
    A["Create and initialize object"] --> B["Publish safely"]
    B --> C["Consumer receives reference"]
    C --> D["Preserve lifetime during use"]
    D --> E["Synchronize any updates"]
    E --> F["All consumers finish using"]
    F --> G["Owner reclaims object"]
~~~

Lifetime management techniques include ownership transfer, reference counting, holding locks during access, task joins, epoch-based reclamation, or hazard pointers. Pick a mechanism suited to your sharing model and latency requirements.

## 17. Boundaries Across Threads, Processes, and Devices

Happens-before is often introduced via threads inside one process, yet you must not assume every synchronization mechanism shares the same scope:

- In-process mutexes/atomics typically coordinate threads within the API's supported scope.
- Cross-process shared memory requires inter-process primitives or IPC protocols designed for multiple processes.
- Queues/network messages can establish protocol-level ordering, without automatically having the same semantics as intra-process memory barriers.
- GPUs/DSPs/accelerators have their own memory models, command queues, and fences; host-device synchronization must follow the device API.

A write to shared memory and a read in another process create a synchronization relationship only when the inter-process protocol and primitive specify it. You cannot rely merely on two processes mapping the same file or seeing the same physical region.

## 18. How to Analyze a Visibility Bug

When a thread reads a stale value or sees a partially initialized object, check:

1. Which thread writes the data and which thread reads it?
2. Does program order guarantee initialization occurs before the publish operation?
3. What are the publish/receive primitives: unlock/lock, release/acquire, queue send/receive, start/join, or another API?
4. Do the two operations actually create synchronizes-with under the memory model?
5. Is there a transitive HB path from every relevant initialization to the read?
6. Do any data races or non-atomic accesses remain?
7. Does the object stay alive throughout the read?
8. Is data modified further after publication without synchronization?
9. Is memory visibility being confused with durability to disk/device?

### Symptom Table

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Thread B sees new flag, stale data fields | Missing release/acquire or lock relationship | Check synchronization edge and HB from init to read |
| Counter loses increments | Non-atomic/unlocked read-modify-write | Use atomic increment or mutex |
| Object occasionally half-initialized | Reference published too early or lacking ordering | Publish after initialization using proper primitive |
| Bug appears only on another CPU/architecture | Overly strong memory ordering assumptions | Check memory model and test on weaker architectures |
| Data read correctly but object already freed | Lifetime not preserved | Ownership/reference/epoch/join |
| Individual fields valid, combination inconsistent | Non-atomic snapshot or multi-field update lacking protocol | Lock, immutable snapshot, or versioned protocol |
| Logs show unexpected ordering | Logs are not full proof of HB; buffering and timestamps add noise | Analyze primitives and memory relationships, not logs alone |

## 19. Practical Guidelines

1. **Publish after initialization:** never let others observe an object with unfinished invariants.
2. **Establish clear synchronization relationships:** use mutexes, release/acquire, channels, or primitives guaranteed by platform documentation.
3. **Reason with HB:** link program order with synchronization edges and apply transitivity.
4. **Separate visibility, ordering, and atomicity:** an atomic flag does not protect an entire structure.
5. **Preserve lifetime:** a safely published reference still needs an owner keeping the object alive.
6. **Synchronize every mutation:** initial safe publication does not automatically make subsequent updates safe.
7. **Avoid hand-written fences unless necessary:** prefer high-level primitives with clear contracts.
8. **Do not rely on generic volatile:** verify exact semantics of the runtime/language/device.
9. **Do not generalize from a single run:** races and reordering can appear rarely; use stress tests, sanitizers, or suitable analysis tools.
10. **Respect process/device boundaries:** use IPC or dedicated synchronization APIs instead of mechanically applying intra-process thread models.

## 20. Self-Check Exercises

**Question 1.** Does happens-before mean two operations always execute sequentially in physical CPU time?

**Suggested Answer:** No. It is a logical ordering relationship defined by the memory model; it constrains observable behavior and ordering rather than wall-clock time.

**Question 2.** If Thread A writes data and then writes `ready = true`, and Thread B reads `ready == true`, is B guaranteed to see the new data?

**Suggested Answer:** Only when publishing and observing the flag create an appropriate synchronization relationship, such as paired release/acquire or a mutex. Ordinary variables alone are insufficient.

**Question 3.** If A happens-before B and B happens-before C, what relationship is deduced?

**Suggested Answer:** A happens-before C by transitivity.

**Question 4.** Does an atomic store always publish all data written before it?

**Suggested Answer:** No. You need an appropriate memory order such as release and an acquire operation observing the published value under model rules.

**Question 5.** How can a mutex help publish data?

**Suggested Answer:** A thread writes data then unlocks; another thread locks the same mutex under the synchronization relationship and reads. Program order, synchronizes-with, and transitivity create HB from write to read.

**Question 6.** Are data race and race condition the same thing?

**Suggested Answer:** No. A data race is an unsynchronized conflicting memory access per memory model definition; a race condition is a logic error where outcome depends on event order/timing.

**Question 7.** Does an immutable object require safe publication?

**Suggested Answer:** Yes. Immutability reduces synchronization needs for later reads, yet initial publication must still ensure receivers observe the initialized state.

**Question 8.** Does shared memory between two processes automatically establish happens-before like a mutex between two threads?

**Suggested Answer:** No. Inter-process primitives or IPC protocols supported by the platform are needed to establish ordering and visibility.

**Question 9.** Why is safe publication alone not enough to guarantee safe usage?

**Suggested Answer:** The object must also remain alive throughout usage, and any modifications after publication must be synchronized. Publication, lifetime, and mutation safety are separate concerns.

## 21. Key Takeaways

**Happens-before** is a partial order relationship deduced from program order, synchronization edges, and transitivity. It helps determine when an initialization/update operation is published so another thread observes it under the memory model. Mutexes, release/acquire, thread start/join, and message passing can create synchronization edges when used according to contract.

**Safe publication** requires completing initialization before publishing via an appropriate synchronization mechanism; the receiver must observe the reference through the matching mechanism. Afterward, you still must manage lifetime and synchronize any subsequent modifications. Do not confuse atomicity with visibility, cache coherence with memory ordering, or a single clean run with proof that a program has no data races.
