# Atomicity, Visibility, and Access Ordering

## 1. Why Do Concurrent Programs Need a Memory Model?

When multiple execution threads access shared data concurrently, the question is not just which thread runs first. You must know which write operation a read can observe, whether an update can be interleaved by another thread, and whether the observable order of memory operations matches the order in source code.

Three foundational properties are commonly discussed:

- **Atomicity:** an operation is observed as an indivisible unit not split by competing operations.
- **Visibility:** when one thread writes data, what conditions guarantee another thread can observe that value.
- **Ordering:** what constraints govern the order of read/write operations that threads can observe.

These issues arise because CPUs have caches, write buffers, pipelines, and out-of-order execution mechanisms; compilers can also reorder instructions when doing so remains consistent with the environment's guarantees. Without coordination rules, two threads may observe outcomes that contradict sequential code intuition.

This lesson belongs to the **Memory Models** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independent of Programming Languages** module. Runtime here refers to the runtime of programs and software in general, not belonging to a single programming language. A memory model is a contract about observable behavior between threads and execution components; exact details depend on CPU architecture, operating system, runtime, ABI, and programming environment.

After this lesson, you will be able to distinguish atomicity, visibility, and ordering; understand the happens-before relationship; explain acquire/release, read-modify-write, and memory fences; and identify data races, false sharing, and differences between shared RAM and device/DMA memory.

## 2. What Is a Memory Model a Contract About?

A **memory model** specifies which outcomes a concurrent program is permitted to observe when multiple threads read and write memory. It defines guarantees regarding atomic operations, ordering, synchronization, and relationships between operations of different threads.

A memory model can be defined at multiple layers:

| Layer | Description |
| --- | --- |
| **CPU architecture** | Specifies which types of accesses hardware guarantees ordering and atomicity for. |
| **Operating system / runtime** | Provides synchronization primitives, threads, processes, atomic APIs, and rules for interacting with the CPU. |
| **Language / ABI / library** | Defines semantics of memory operations, locks, atomics, and how concurrent code is compiled. |
| **Application protocol** | Specifies how threads coordinate to publish data, transition states, and avoid conflicting accesses. |

A program must obey all relevant layers. For instance, an atomic API may guarantee operations at the runtime level, while accessing device registers still requires platform-specific APIs and rules. Similarly, a CPU may support atomic instructions while application code still uses an incorrect synchronization protocol.

A memory model does not mean every operation executes strictly in source-code textual order. It describes **which orders and outcomes may be observed**, and specifies how programmers request necessary constraints.

## 3. Why Can Code Order Differ from Observed Order?

Within a thread, a program is normally written as a sequence of statements. However, to improve performance, the compiler and CPU can alter internal execution:

- The compiler may keep values in registers, eliminate redundant reads/writes, or reorder operations if promised semantics are preserved.
- The CPU may execute independent instructions ahead of others to utilize its pipeline.
- Store buffers may hold writes before they become observable on other cores.
- Caches and address translation mechanisms can cause data readiness times to differ across cores.

~~~mermaid
flowchart TD
    A["Sequential source code"]
    B["Optimizing compiler"]
    C["Machine instructions"]
    D["CPU: pipeline, cache, store buffer"]
    E["Threads observe results"]
    A --> B --> C --> D --> E
    F["Memory model + synchronization"]
    F -.->|"Constrains permitted outcomes"| B
    F -.->|"Constrains observation order"| D
~~~

These optimizations are usually beneficial and valid in code without conflicting concurrent accesses. However, if a program relies on implicit ordering across threads without establishing synchronization, outcomes may differ from expectations.

**Do not think that the CPU always reorders every operation.** Hardware provides many guarantees and limits. What matters is that a program must rely on the memory model contract rather than guessing from a single run on one machine.

## 4. Atomicity

An operation is **atomic** when other threads observe it as an indivisible unit. For an atomic write, a reading thread does not observe an intermediate value produced by a partial write. For an atomic read, the result corresponds to a valid value according to the rules of the atomic object.

As a conceptual example, a shared counter updated by multiple threads:

~~~text
counter = counter + 1
~~~

This expression typically comprises three logical steps:

1. Read the current value.
2. Compute the new value.
3. Write the new value.

If two threads both read the value 10, each computes 11 and writes 11, one increment can be lost. This is a **lost update**. The fact that an individual read or write is not torn does not make the entire read-compute-write sequence atomic.

### 4.1. Atomic Read/Write vs. Atomic Read-Modify-Write

You must distinguish:

- **Atomic load:** reads an atomic value as an indivisible operation.
- **Atomic store:** writes an atomic value as an indivisible operation.
- **Atomic read-modify-write (RMW):** reads the current value, computes/applies the change, and writes the new value as a single atomic operation.

Atomic increment, exchange, fetch-add, and compare-and-swap are examples of RMW or related operations.

### 4.2. Atomicity Has Scope and Conditions

You cannot assume every read/write size is atomic on every architecture. Atomicity can depend on:

- Operation width.
- Address alignment.
- Memory type and mapping attributes.
- Support from the CPU, runtime, and ABI.
- The API used for the access.

A natural CPU read/write may be atomic under certain conditions, yet that alone does not provide ordering or visibility for other operations. When concurrency guarantees are needed, use the atomic/synchronization primitives specified by the platform.

## 5. Read-Modify-Write and Compare-and-Swap

### 5.1. Read-Modify-Write

RMW performs an update on the current value without allowing a competing update to interleave between the read and the write. For example:

~~~text
atomic_fetch_add(counter, 1)
~~~

If two threads call this operation concurrently, each is ordered as an atomic update on the same object. With `counter` initially 10, two successful increments produce a final value of 12.

### 5.2. Compare-and-Swap (CAS)

CAS compares the current value with an expected value. If they are equal, it replaces the current value with a new value; if different, it reports failure and typically returns the observed value so the caller can retry.

~~~text
expected = 10
desired  = 11

success = compare_exchange(atomic_value, expected, desired)
~~~

If `atomic_value` is still 10 at the time of the CAS, the value is replaced with 11. If another thread already changed it to 12, the CAS fails; the caller must decide whether to re-read and retry or handle another branch.

CAS is commonly used to build lock-free data structures, counters, and state transitions. However, CAS does not automatically solve all concurrency issues: algorithms still need to handle retries, ABA, node lifetime, and proper ordering.

### 5.3. ABA Problem

A CAS algorithm might read value A, get preempted, and then resume to still see A. However, the value may have changed A → B → A in the meantime. Because the comparison only sees A, it does not detect the intermediate history. This is the **ABA problem**.

Common mitigations include attaching a version/tag to the value, using handles with generations, hazard pointers, epoch reclamation, or another protocol. The right approach depends on atomic width, data structure, and lifetime model.

## 6. Visibility

Visibility describes the conditions under which a write by one thread becomes observable by another thread. When one thread writes to a shared variable, you should not assume every other thread will automatically observe the new value at the desired moment without a synchronization mechanism.

Example:

~~~text
Thread A:                   Thread B:
data = 42                   read data
ready = true                read ready
~~~

Without an appropriate synchronization protocol, Thread B cannot rely solely on the order of two lines of code to conclude that seeing `ready` as `true` guarantees seeing `data` equal to 42. A synchronization relationship is needed to ensure the data is published before the readiness signal is observed.

### 6.1. Visibility Is Not "Caches Are Always Stale"

Modern CPUs typically maintain cache coherence for normal memory regions. However, coherence for a single memory location does not mean all updates across different locations are observed in the same order. Visibility is the result of the memory model, synchronization, and cooperating hardware/runtime mechanisms.

An appropriate synchronization operation can establish a relationship so that prior writes by the publishing thread become observable to the receiving thread. Without that relationship, a program may lack guarantees even if a particular run happens to observe the expected value.

## 7. Cache Coherence and Memory Consistency

These two concepts are related but distinct:

| Concept | Core Question | Scope |
| --- | --- | --- |
| **Cache coherence** | How do cores coordinate so reads/writes to the same memory location do not conflict under the coherence protocol? | Primarily concerns the order and value of a single specific location/cache line. |
| **Memory consistency** | In what orders can operations across multiple memory locations be observed? | Concerns relationships among multiple reads/writes in a concurrent program. |

For example, coherence can ensure cores agree on a write order for variable X. That alone is not enough to guarantee that a thread seeing an update to X also sees an update to Y performed before X in source code. For guarantees across multiple locations, memory ordering/synchronization is required.

Therefore, "cache coherent" does not mean "all memory operations are sequentially consistent."

## 8. Access Ordering and Ordering Types

**Ordering** defines the ordering relationships that memory operations must obey when observed by other threads or by the program itself under the memory model.

We can distinguish:

- **Program order:** the order of operations within a thread under the environment's model.
- **Observed order:** the order that another thread can deduce from read results.
- **Synchronization order:** the order established by synchronization operations such as locks, atomics, or barriers.
- **Total order:** an overall order applying to a group of operations under a specific guarantee, if provided by the memory model.

Textual order in code does not always establish an ordering relationship across threads. To guarantee that, a program needs synchronization mechanisms with clear semantics.

## 9. Happens-Before: Ordering Relationships Between Operations

**Happens-before** is a logical ordering relationship between operations in a memory model. If operation A happens-before operation B, the guarantees of the memory model require that B cannot be observed as if it occurred before A under that relationship.

This relationship is typically formed from:

- Guaranteed ordering within the same thread.
- A synchronizes-with relationship between a publishing operation and a receiving operation.
- Transitivity: if A happens-before B and B happens-before C, then A happens-before C.

~~~mermaid
flowchart LR
    A["Thread A: write data"]
    B["Release / unlock"]
    C["Acquire / lock"]
    D["Thread B: read data"]
    A -->|"program order"| B
    B -->|"synchronizes-with"| C
    C -->|"program order"| D
    A -.->|"happens-before"| D
~~~

Happens-before is an essential mental tool for proving that one thread can read data prepared by another thread. It is not a physical timestamp and does not necessarily mean operation A finished before operation B on a real clock.

### 9.1. Transitive Relationships

Suppose Thread A writes data and releases a state; Thread B acquires that state and writes a further result; Thread C acquires the result. If the synchronization relationships are established properly, the earlier preparatory operations can propagate through the happens-before chain.

This enables multi-stage protocols without requiring every thread to lock the entire system, provided each synchronization edge is defined accurately.

## 10. Acquire and Release

Acquire/release is a common pair of ordering semantics for publishing data across threads.

- **Release operation:** publishes operations preceding it in the publishing thread.
- **Acquire operation:** when observing the appropriate release operation or a value belonging to the corresponding release relationship, establishes synchronization so that operations after the acquire can see the published writes.

### 10.1. Data Publication Example

~~~text
Thread A (producer):         Thread B (consumer):
data = 42                    if load_acquire(ready) == true:
store_release(ready, true)       read data
~~~

If the load-acquire reads the value published by the store-release under the platform's atomic contract, writing `data` before the release happens-before reading `data` after the acquire. The consumer can then rely on the protocol to observe the prepared data.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant M as Shared memory
    participant C as Consumer
    P->>M: Write data = 42
    P->>M: Store ready = true (release)
    C->>M: Load ready (acquire)
    M-->>C: Observe true from release
    C->>M: Read data
    M-->>C: Published value
~~~

The example assumes `ready` is an atomic variable and the consumer only reads `data` after the acquire confirms the published state. If `ready` is an ordinary variable or the consumer lacks a suitable acquire operation, the example no longer provides that guarantee.

### 10.2. Release/Acquire Is Not a Global Memory Lock

Release/acquire establishes a directional relationship between related operations. It does not automatically make all operations across all threads globally sequential, nor does it protect other competing updates. Only relationships defined by the memory model are guaranteed.

## 11. Relaxed Ordering

An atomic operation may require only **atomicity** and consistent ordering of operations on the same atomic object, without requiring ordering for other memory operations. This is commonly called **relaxed ordering** in memory models that support it.

For example, an independent statistics counter may only need an atomic update:

~~~text
atomic_fetch_add_relaxed(request_count, 1)
~~~

If the goal is solely to avoid losing increments and the counter is not used to publish other data, relaxed may suffice under the API contract. However, if the counter serves as a signal that other data is ready, relaxed alone does not provide the needed visibility/ordering relationship.

Relaxed does not mean the operation is non-atomic or allowed to read an arbitrary value. It merely omits ordering constraints between that atomic object and other memory operations.

## 12. Sequential Consistency

**Sequential consistency (SC)** is a strong ordering level in which operations designated SC can be viewed as lying in a single total order compatible with the program order of each thread under the memory model rules.

This level is often easier to reason about than acquire/release or relaxed because there is a single global order for the SC group of operations. However:

- SC may require stronger constraints and carry performance overhead.
- It does not automatically make non-atomic operations or operations outside SC scope safe.
- Not every operation in a program is SC by default.
- The specific model dictates exactly which operations participate in the total order.

You can start with strong ordering to prioritize correctness, then optimize down to weaker levels only after proving the protocol and measuring a benefit. Never choose relaxed merely because you heard it is faster.

## 13. Memory Fence / Barrier

A **memory fence** or **memory barrier** is an operation that places ordering constraints on memory accesses around it according to platform semantics. A fence can be used to prevent certain preceding/subsequent operations from being observed out of order.

~~~text
Thread A:
write data
memory fence / release barrier
write publication signal

Thread B:
read publication signal
memory fence / acquire barrier
read data
~~~

The diagram above illustrates only the idea. A fence is not a "command to flush all caches," nor does it automatically create synchronization without an appropriate protocol between parties. Fences usually must be paired with atomics, locks, or system primitives to establish a meaningful relationship.

### 13.1. Compiler Barrier vs. Hardware Fence

Some platforms distinguish:

- **Compiler barrier:** restricts the compiler from reordering operations across a point in the compiled code.
- **Hardware memory fence:** enforces ordering constraints at the CPU/memory-subsystem level.
- **I/O barrier:** applies to operation ordering with devices or I/O buses according to the platform.

A compiler barrier does not necessarily emit a CPU fence instruction. A hardware fence does not automatically replace language/runtime-level synchronization rules. Use the right API for the target and platform.

## 14. How Do Locks and Mutexes Provide Visibility?

A mutex both protects a critical section from concurrent access by multiple threads and typically establishes an ordering relationship:

- Thread A acquires the lock, updates data, and releases the lock.
- Thread B acquires the same lock afterward.
- An unlock operation typically has release semantics; a subsequent successful lock typically has acquire semantics.
- Therefore, writes before unlock can be observed after the corresponding lock.

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant L as Mutex
    participant B as Thread B
    A->>L: Lock
    A->>A: Update shared data
    A->>L: Unlock (release)
    B->>L: Lock (acquire)
    L-->>B: Grant critical section access
    B->>B: Read updated data
    B->>L: Unlock
~~~

This guarantee applies when threads coordinate on the same mutex or synchronization primitive per the contract. A different mutex does not automatically synchronize with the mutex protecting the data.

### 14.1. Atomics Do Not Replace Every Need for Locks

Atomics are well suited for state or updates representable by an atomic operation. When multiple fields must be updated so that all remain consistent together, a mutex or transaction may be simpler and safer.

For example, updating two variables `balance` and `transaction_count` must preserve the invariant between them. Making each variable individually atomic does not automatically guarantee a reader observes a pair of values belonging to the same transactional state. A lock, versioning/seqlock, or suitable synchronization protocol is needed.

## 15. Data Races and Race Conditions

A **race condition** is a logic error where the outcome depends on how concurrent operations interleave. A **data race** usually refers to threads accessing the same memory location without appropriate synchronization, where at least one access is a write.

The two concepts are related but not synonymous:

- A data race can lead to a race condition.
- A race condition can also occur at the logic level even when every memory access is atomic.
- Two operations reading immutable data concurrently usually do not create a write conflict.
- Two atomic operations may avoid a data race on a single variable yet still produce broken logic if the multi-variable protocol is wrong.

### 15.1. Lost Update Outcome

~~~text
initial counter = 0

Thread A: read 0
Thread B: read 0
Thread A: write 1
Thread B: write 1

Observed result: 1
Expected increments: 2
~~~

This is a classic race condition example. Using an atomic increment or protecting the read-compute-write sequence with a mutex prevents lost updates.

### 15.2. Consequences Depend on the Memory Model

Do not claim every system handles data races identically. Some programming models define a data race as a severe error with undefined/unguaranteed behavior; other systems define more specific semantics for certain access types. Even so, relying on unsynchronized conflicting accesses is a dangerous design because outcomes can depend on CPU, compiler, runtime, and actual load.

## 16. Safe Publication

An object can be created and initialized by one thread and then handed to another thread. If the reference is published before the object's fields are set or without proper ordering, the receiving thread may observe an incomplete state under the memory model.

A safe workflow typically includes these steps:

1. Allocate and fully initialize the object.
2. Use a release operation or synchronization primitive to publish the reference/state.
3. Have the receiving thread use the corresponding acquire/lock before reading the object.
4. Maintain the object's lifetime for the entire duration the receiver uses it.

~~~text
Producer:
object.field_a = 10
object.field_b = 20
store_release(shared_ref, object)

Consumer:
obj = load_acquire(shared_ref)
if obj != null:
    read obj.field_a and obj.field_b
~~~

The example assumes `shared_ref` is atomic and load-acquire reads the value published by store-release. Both fields written before the release can be observed after the acquire. Simply writing a pointer with an ordinary operation and reading it unsynchronized in another thread provides no corresponding guarantee.

### 16.1. Immutability After Publication

A simple way to reduce risk is to finish initialization and treat the object as immutable after publication. If further modifications are required, subsequent updates must also have synchronization mechanisms. Safe publication only protects visibility of the initialized state; it does not automatically make future updates safe.

## 17. False Sharing: Performance Impact Even Across Different Variables

**False sharing** occurs when threads update independent variables that happen to reside on the same cache line. The coherence protocol must coordinate cache line ownership across cores, causing threads' writes to bounce the cache line back and forth even though they are not modifying the same logical variable.

~~~text
One cache line:
+----------------------+----------------------+
| Thread A's counter   | Thread B's counter   |
+----------------------+----------------------+
            same cache line

Two threads write different variables,
yet the cache line still coordinates across cores.
~~~

False sharing is usually a performance issue, not necessarily a data race if the variables are genuinely independent and accessed properly. It can be mitigated by padding/alignment, thread-local partitioning, or aggregating updates before merging. Padding increases memory footprint and should only be applied when measurements confirm it as a bottleneck.

## 18. Lock-Free, Wait-Free, and Non-Blocking Atomics

An atomic operation can be implemented via direct hardware instructions or an internal lock depending on width and architecture. Thus, "atomic" does not always mean "lock-free."

Common progress properties:

| Property | General Meaning |
| --- | --- |
| **Blocking** | A thread may have to wait for another thread to release a lock or complete an operation. |
| **Lock-free** | The system globally guarantees that at least one thread makes progress under the algorithm's conditions; an individual thread may still starve. |
| **Wait-free** | Every operation completes within a bounded finite number of steps, regardless of whether other threads make progress. |
| **Obstruction-free** | A thread can complete if run alone long enough without contention. |

A lock-free data structure can still consume significant CPU due to retries, cache contention, or ABA. Wait-free designs are generally harder to construct. Use non-blocking algorithms only when justified and with a way to verify correctness.

## 19. Shared Memory Across Processes and Device Resources

The principles of atomicity, visibility, and ordering do not apply solely among threads within one process. They also appear in:

- Shared memory across multiple processes.
- Device controllers and CPUs.
- DMA between devices and RAM.
- Memory regions mapped across buses or other devices.

However, these domains may have their own rules. Atomic primitives meant for intra-process threads do not automatically ensure that all operations on cross-process shared memory, devices, or heterogeneous CPUs are properly synchronized.

### 19.1. DMA and Cache Maintenance

On systems with DMA, devices may read/write RAM without passing through the CPU's cache coherence path. If caches are non-coherent, the CPU and device may observe different contents until software performs cache clean/invalidate or synchronization calls according to platform documentation.

Memory barriers may be needed to guarantee descriptor write ordering before signaling a device to start DMA, or to ensure data is observed after the device finishes. However, barriers do not necessarily replace cache maintenance.

### 19.2. MMIO and I/O Ordering

Memory-mapped I/O (MMIO) device registers have different semantics from normal RAM. Some MMIO regions require volatile-style accesses or dedicated I/O APIs, barriers, and operation ordering per CPU/OS/driver documentation. Never use the memory model of ordinary RAM variables to deduce full device ordering.

## 20. Volatile Is Not a General Synchronization Mechanism

A qualifier or keyword commonly encountered in some environments is **volatile**. It may instruct the compiler to perform observable accesses according to specific rules, such as when working with device registers or memory modified outside normal execution flow.

However, do not assume volatile:

- Makes operations atomic.
- Establishes happens-before between two threads.
- Provides acquire/release ordering.
- Protects read-compute-write sequences from lost updates.
- Replaces mutexes, atomic APIs, or I/O barriers.

The meaning of `volatile` differs across languages, compilers, and platforms. For data shared between threads, use synchronization primitives defined by the memory model. For MMIO or devices, use the API/qualifiers required by platform documentation.

## 21. Choosing the Right Mechanism

| Need | Commonly Considered Mechanism | Reason |
| --- | --- | --- |
| Read/write a single independent state without publishing other data | Atomic with minimum sufficient ordering | Ensures atomic access without unnecessary constraints. |
| Update a shared counter | Atomic RMW or mutex | Prevents lost updates. |
| Publish an initialized object | Release/acquire or lock | Creates visibility and ordering between producer and consumer. |
| Update multiple fields as a single unit | Mutex or multi-field synchronization protocol | Preserves state invariants. |
| Read consistent multi-field data alongside writers | Lock, seqlock/versioning, or snapshot protocol | Avoids mixing data from multiple states. |
| Share memory across processes | Inter-process primitives and matching ABI | Ensures synchronization within the cross-process scope. |
| Communicate with DMA/MMIO | Driver APIs, barriers, and platform cache maintenance | Devices have distinct memory semantics. |

Do not choose a primitive based solely on its name or expected performance. Read the API semantics, synchronization scope, lifetime requirements, and architectural constraints.

## 22. Diagnosing Visibility and Ordering Bugs

Memory-model-related bugs are often hard to reproduce because they depend on timing, CPU, compiler, load, and scheduling. When investigating, ask:

1. Which threads read/write the same memory location?
2. Which operations are atomic and which are ordinary/non-atomic?
3. Are there conflicting writes or unprotected read-modify-write sequences?
4. Which synchronization primitive establishes the happens-before relationship?
5. Does the acquire actually observe the corresponding release?
6. Is there a false assumption that cache coherence implies global ordering?
7. Is data published only after full initialization?
8. Can a reference or memory region end its lifetime while another thread is using it?
9. Is this ordinary RAM, shared memory, MMIO, or a DMA buffer?
10. Is false sharing or lock contention causing performance problems?

### Supporting Metrics and Tools

- Thread/race detectors to find conflicting accesses if supported by the platform.
- Tracing lock, atomic, thread scheduling, and context-switch events.
- Cache miss, cache-line invalidation, or coherence traffic counters where available.
- Inspecting assembly/compiler output when needing to understand generated ordering.
- Stress testing across multiple cores and load levels.
- Testing on architectures with different memory orderings.

A test passing many times does not prove a program is free of data races. Detection tools also have limitations; combine memory-model reasoning with testing and analysis.

## 23. Common Misconceptions

**"Once a write completes, every thread immediately sees the new value."** No. You must examine visibility and synchronization relationships under the memory model.

**"Atomic means an entire expression using an atomic variable is atomic."** No. Atomicity applies to the specific atomic operation; a separate read-compute-write sequence can still interleave.

**"Atomics guarantee ordering for all other variables."** No. Ordering depends on the memory order level and established synchronization relationships.

**"Cache coherence means all variables are always observed in the same order."** No. Coherence generally concerns a single location; consistency/ordering concerns relationships across operations.

**"Statement order in code is the order every thread sees."** No. Compilers and CPUs can optimize or execute differently within the bounds of the memory model.

**"Relaxed atomics are unsafe."** Not necessarily. They fit when only atomicity/ordering on that single object is needed without synchronizing other data. Used wrongly for publication, however, they lack visibility guarantees.

**"Release/acquire locks the entire program."** No. It creates a conditional ordering relationship between the involved operations.

**"Volatile replaces atomics."** No. Volatile typically does not provide atomicity or happens-before between threads.

**"Lock-free means every thread always finishes immediately."** No. Lock-free guarantees global progress; an individual thread may still retry or starve.

**"A GC or allocator automatically solves races."** No. Managing memory lifetime and synchronizing concurrent accesses are two separate problems.

## 24. Self-Check Scenarios

**Scenario A — Lost update.** Two threads increment an ordinary variable from 0 to 1 via a read-add-write sequence. Can the final result be 1 instead of 2? **Yes.** Both can read the same value before writing.

**Scenario B — Atomic counter.** Two threads invoke atomic increment twice on the same counter. If both operations complete, how much does the total increase? **Increases by 2**, because each RMW executes as an atomic operation.

**Scenario C — Publication.** A producer initializes an object and store-releases the pointer; a consumer load-acquires and receives the published value. Which relationship can the consumer rely on to read the initialized fields? **Happens-before**, established via release/acquire under the memory model contract.

**Scenario D — Relaxed counter.** A counter is used solely for counting events, not as a signal for other data. Can relaxed atomic suffice? **Possibly**, if only atomic updates are needed and no extra ordering is required.

**Scenario E — Cache coherence.** Two cores agree on the update order of variable X. Does that guarantee every thread sees variable Y in the corresponding order relative to X? **No.** You must consider consistency and synchronization across locations.

**Scenario F — False sharing.** Two threads update two different variables on the same cache line. Can it be slow even without a data race? **Yes.** Cache-line coherence traffic can cause false sharing.

**Scenario G — Volatile.** A variable is marked volatile and shared between two threads. Does that automatically guarantee an increment loses no updates? **No.** Appropriate atomic RMW or locking is required.

**Scenario H — DMA.** The CPU writes a descriptor in cache and signals a DMA device to read it. On a non-coherent system, is a memory fence alone enough to ensure the device sees the new data? **Not necessarily.** Cache clean/flush along with barriers may be required per platform documentation.

## 25. Key Takeaways

**Atomicity** protects an operation from being observed in multiple parts; **visibility** determines when one thread's write can be observed by another; **ordering** defines the permitted observation order of operations. The three properties are related but do not substitute for one another. An atomic load/store may not suffice to publish data; a coherent cache does not imply a global order across all memory locations.

Use **happens-before** to reason about inter-thread relationships. Release/acquire fits publication; atomic RMW fits single-location updates; mutexes fit protecting broader state; fences and I/O barriers must follow platform semantics. Always distinguish normal RAM from shared memory, DMA, and MMIO. These are principles of runtimes and software in general, independent of programming language.
