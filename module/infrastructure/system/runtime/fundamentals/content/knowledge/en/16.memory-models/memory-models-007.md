# Conceptual Semantics of Acquire, Release, and Memory Fences

When multiple threads access memory concurrently, what matters is not only whether each read or write completes. We also need to know **in what order operations are observed**. One thread may have written data and then set a ready flag, yet another thread can see the flag while still not observing the corresponding data if the synchronization protocol fails to create the required ordering relationship.

Modern memory models provide rules to describe this. Two common semantics are **release** and **acquire**:

- **Release** publishes memory operations occurring before it under an ordering relationship with which another thread can synchronize.
- **Acquire** receives that publication and ensures memory operations occurring after it are ordered after the synchronization point.

When an acquire operation observes the exact value published by a release operation per memory model rules, the two operations can establish a **synchronizes-with** relationship, thereby forming a **happens-before** relationship among related operations.

A **memory fence** is a mechanism that places an ordering boundary for memory operations. A fence can be used alongside atomic operations to establish synchronization or prevent certain kinds of reordering. A standalone fence does not automatically make shared data safe.

This lesson belongs to **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independent of Programming Languages**. Runtime here refers to the runtime of programs and software in general, not belonging to a single specific language. Acquire, release, and fences are presented as concurrent memory model concepts; exact API names, synchronization conditions, and guarantees must be verified against the model of the runtime, library, operating system, or platform in use.

## 1. Why Is Memory Ordering Needed?

A multithreaded program can have read and write operations across multiple memory locations. Programmers normally think in statement order, yet the compiler and CPU can alter internal execution as long as outcomes remain preserved under the execution environment's contract.

For example, Thread A prepares data and sets a flag:

~~~text
payload = 42
ready = true
~~~

Thread B waits for the flag and reads the data:

~~~text
if ready:
    use(payload)
~~~

The intent is: if B sees `ready` equal to `true`, B must see `payload` equal to 42. Yet looking only at statement order inside each thread is insufficient to prove this. A synchronization rule connecting A's write with B's read is required.

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant M as Shared memory
    participant B as Thread B
    A->>M: Write payload = 42
    A->>M: Publish ready = true
    B->>M: Read ready
    B->>M: Read payload
    Note over A,B: A synchronization relationship is needed to guarantee observation order
~~~

Without a synchronization relationship, Thread B can observe unintended states depending on the memory model and access methods. That is why concurrent systems must specify ordering explicitly rather than relying solely on source-code order.

## 2. A Memory Model Is a Contract About What Can Be Observed

A **memory model** describes the rules a concurrent program must obey: which operations are atomic, which orderings are guaranteed, which relationships create synchronization, and which observable outcomes are allowed or forbidden.

A memory model is not a direct hardware diagram of CPU caches. It is an abstract contract among the program, compiler, runtime, and execution platform.

A model can specify:

- Which operations must be atomic.
- Which read/write operations are ordered relative to one another.
- When a read operation can observe a write operation from another thread.
- Which relationships create synchronizes-with or happens-before.
- Which optimizations/reorderings are permitted.
- How fences and atomic operations interact.

The goal is to let developers reason about correctness without having to manually simulate every detail of caches, pipelines, and memory controllers.

## 3. Distinguishing Atomicity and Ordering

These two properties are related but not synonymous:

- **Atomicity:** an operation is observed as an indivisible unit per the atomic contract. For an atomic variable, atomic operations on that variable follow consistency rules defined by the memory model.
- **Ordering:** rules determining which operations must be observed before or after other operations.

An operation can be atomic while still using weak ordering. For instance, atomic load/store in relaxed mode preserves atomicity of that variable itself, yet creates no synchronization relationship to publish other data.

| Property | Question Answered | Example |
| --- | --- | --- |
| **Atomicity** | Can a reader observe a torn partial update of an atomic variable? | Atomic counter. |
| **Ordering** | Upon seeing a value, which related operations are guaranteed to have happened before? | Release/acquire publication. |
| **Synchronization** | What inter-thread ordering relationship exists between two threads? | Mutex unlock/lock or release/acquire pair. |
| **Lifetime safety** | Does the object still exist while being accessed? | Ownership, reference counting, reclamation protocol. |

Atomicity does not automatically guarantee ordering. Ordering also does not automatically guarantee the object is still alive, has not been freed, or that business data is always valid.

## 4. Release: Publishing Preceding Operations

A **release** operation creates a publication point. Memory operations preceding the release point in the same thread are ordered before the release operation per the memory model.

For example, a producer initializes `payload` and publishes status:

~~~text
producer:
    payload = initialize_payload()
    ready.store(true, release)
~~~

Conceptual meaning:

- Initializing `payload` happens before the release.
- Release publishes readiness through the synchronization variable.
- Another thread can use acquire to receive that publication.
- If synchronization conditions are met, operations before release happens-before operations after the corresponding acquire.

Release does not mean "pushing all data from CPU caches down to physical RAM" in a simplistic sense. It is an ordering guarantee in the memory model; the compiler and hardware architecture are responsible for implementing that guarantee.

## 5. Acquire: Receiving a Publication

An **acquire** operation creates a reception point. Memory operations after the acquire in the same thread are not permitted to be reordered before the acquire in ways that violate the contract.

Example of a consumer checking a flag:

~~~text
consumer:
    if ready.load(acquire) == true:
        use(payload)
~~~

If the acquire load reads the value published by the corresponding release store, it can synchronize with the release. Then data written by the producer before the release is guaranteed to occur before reading `payload` after the acquire.

Acquire does not automatically guarantee a load sees the latest value in every situation. It establishes guarantees only when observation/synchronization conditions under the memory model are met. If a load reads an old value or a value not originating from an appropriate release operation, you cannot deduce a synchronizes-with relationship merely because the operation is labeled acquire.

## 6. Release and Acquire Combine to Form Happens-Before

This is the core relationship.

~~~mermaid
flowchart LR
    subgraph A["Producer thread"]
        A1["Write payload"]
        A2["Atomic store release"]
        A1 --> A2
    end
    subgraph B["Consumer thread"]
        B1["Atomic load acquire"]
        B2["Read payload"]
        B1 --> B2
    end
    A2 -->|"synchronizes-with<br/>if load observes matching release"| B1
    A1 -.->|"happens-before"| B2
~~~

Chain of reasoning:

1. Producer writes `payload`.
2. Producer executes a release store on the synchronization variable.
3. Consumer executes an acquire load on the corresponding variable.
4. The acquire load observes a value from the release store or a publication source recognized by the memory model.
5. Release and acquire establish a synchronizes-with relationship.
6. Operations before the release happens-before operations after the acquire.

From this, the consumer can read the `payload` prepared by the producer without making `payload` itself atomic, provided no other conflicting accesses exist outside this synchronization protocol.

**The condition "load observes matching release" is crucial.** Merely using acquire on an arbitrary variable creates no relationship with a release on a different variable. The read/write relationship and memory model rules must align.

## 7. Publication Example: Sending Data via a Ready Flag

A single-publication example with one producer and one consumer:

~~~text
shared:
    payload
    atomic ready = false

producer:
    payload = 42
    ready.store(true, release)

consumer:
    if ready.load(acquire) == true:
        use(payload)
~~~

Assumptions of the example:

- `ready` is an atomic variable.
- Producer writes `payload` before publishing.
- Consumer reads `payload` only after acquire observes `true` published by the release store.
- `payload` is not concurrently modified by the producer or other threads while the consumer reads it.
- The object containing `payload` stays alive throughout usage.

Under those conditions, release/acquire establishes the ordering needed for the consumer to see initialized data.

### 7.1. Why Does Payload Not Need to Be Atomic in This Example?

`payload` is written before the release. The consumer reads only after an acquire that synchronizes with that release. The happens-before relationship eliminates unsynchronized read/write conflicts between those two operations.

If the producer continues modifying `payload` while the consumer reads it, this simple example is no longer sufficient. Additional synchronization protocols are needed to protect subsequent updates, such as mutexes, double buffering, ownership transfer, or a fully designed atomic protocol.

## 8. Message Passing: A Common Usage Pattern

Release/acquire is frequently used to send a message or publish a data region across threads.

The producer prepares a message in a buffer and release-stores a status or sequence number. The consumer acquire-loads that status; upon seeing a new message, it reads the buffer.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant F as Shared buffer
    participant S as Atomic state
    participant C as Consumer

    P->>F: Write message payload
    P->>S: Store sequence/status (release)
    C->>S: Load sequence/status (acquire)
    S-->>C: Observe published state
    C->>F: Read message payload
~~~

A message-passing protocol must additionally specify:

- Who owns the buffer before and after sending?
- When is the producer allowed to overwrite the buffer?
- How does the consumer signal it has finished reading?
- Can there be multiple producers or consumers?
- Can the sequence number wrap around?
- If a consumer is slow or cancelled, how is the buffer handled?

Release/acquire solves ordering between operations linked by a synchronization variable. It does not automatically create a queue, distribute ownership, or solve backpressure.

## 9. What Can Happen If Only Relaxed Atomics Are Used?

Suppose both `payload` and `flag` are atomic, yet use only relaxed ordering:

~~~text
shared:
    atomic payload = 0
    atomic ready = false

producer:
    payload.store(42, relaxed)
    ready.store(true, relaxed)

consumer:
    if ready.load(relaxed):
        observed = payload.load(relaxed)
~~~

A memory model may allow relaxed atomic operations on two different variables to be observed in different orders across threads. Consequently, the consumer can see `ready` equal to `true` yet still read `payload` equal to 0, because the operations lack a cross-variable ordering relationship.

This example illustrates that **per-variable atomicity alone is insufficient to establish message-passing guarantees**.

Changing the store/load on `ready` to release/acquire—with the consumer observing the matching release store—causes the memory model to establish happens-before from writing `payload` to reading `payload`.

## 10. Acquire/Release Does Not Mean "Read the Latest Value"

Acquire is not a general instruction forcing the CPU to fetch the latest value from physical RAM. It is not a "flush all caches" or "read from DRAM" command.

An acquire operation carries meaning only in relation to a matching publication operation under the memory model. If it reads a value that does not establish synchronizes-with, prior operations of another thread are not automatically ordered before operations after the acquire.

Therefore, when debugging, ask:

- Which value did the atomic load read?
- Which operation wrote that value?
- Did that write have release semantics?
- Does the model recognize it as a release sequence or valid synchronization source?
- Did an intervening write alter the relationship?
- Did the consumer read the data after the acquire, or could it have read it earlier?

Seeing a `true` flag in a debugger is insufficient proof that all related data was properly published.

## 11. Release Sequences and Chains of Atomic Updates

Some memory models define a **release sequence**: a chain of modifying operations on the same atomic object that can continue an initial release operation under specific conditions. An acquire load reading a value belonging to a recognized sequence can synchronize with the original release.

This concept is useful when multiple threads update the same atomic variable via read-modify-write operations. However, exact definitions of release sequences can vary across models and specification versions.

At design time, do not assume every subsequent atomic write preserves release meaning. If correctness relies on an update chain, check the exact API/memory model rules and write corresponding tests or proofs.

## 12. What Is a Memory Fence?

A **memory fence** is an operation that sets an ordering boundary for memory operations around it. A fence can restrict the compiler or CPU from reordering certain operations across that boundary, depending on fence type and memory model.

Conceptual types:

- **Acquire fence:** orders subsequent reads/writes after the fence.
- **Release fence:** orders preceding reads/writes before the fence.
- **Full fence:** places a stronger boundary between operations before and after per platform specification.
- **Compiler barrier:** restricts the compiler from moving operations past a point, without necessarily generating hardware ordering.
- **Hardware memory barrier:** instructs the CPU architecture to enforce specified ordering constraints.

Exact names and semantics vary across APIs. Do not assume two identically named fences on two platforms share identical semantics without reading specifications.

## 13. Fences Do Not Create Synchronization Relationships on Their Own

A common reasoning mistake is placing a fence in each thread and assuming data is safely transferred:

~~~text
producer:
    payload = 42
    release_fence()

consumer:
    acquire_fence()
    use(payload)
~~~

Having two fences like this is insufficient to establish that they synchronize with each other. You need a communication mechanism or atomic operation creating a link between the two threads under the memory model.

Fences typically coordinate with atomic loads/stores or other synchronization operations. A model may specify that one fence synchronizes with another fence through an atomic operation situated between them, though exact conditions depend on the specification.

**A fence is an ordering tool, not a send/receive signal.** It does not tell the consumer which data the producer finished preparing, nor does it define buffer ownership.

## 14. Acquire/Release Fences and Atomic Operations

You can picture a conceptual pattern where a producer uses a release fence before an atomic store, and a consumer uses an atomic load to receive status followed by an acquire fence. The atomic operation serves as the link enabling the memory model to determine the synchronization relationship.

~~~mermaid
flowchart LR
    subgraph P["Producer"]
        P1["Write payload"]
        P2["Release fence"]
        P3["Atomic store status"]
        P1 --> P2 --> P3
    end
    subgraph C["Consumer"]
        C1["Atomic load status"]
        C2["Acquire fence"]
        C3["Read payload"]
        C1 --> C2 --> C3
    end
    P3 -->|"Atomic read/write relationship<br/>per model conditions"| C1
    P2 -.->|"Ordering established by model"| C2
~~~

The diagram illustrates only the idea. Not every pair of fences and atomic operations establishes synchronization. You must verify conditions on the observed value, modification order, release sequence relationships, and atomic operation types under the model in use.

Whenever you can use release stores and acquire loads directly on the same synchronization variable, that approach is usually easier to read and prove than manually pairing fences.

## 15. How Does Acquire/Release Differ from Sequential Consistency?

Some memory models provide stronger ordering such as **sequential consistency (SC)**. SC operations are placed in a single global total order per model rules, consistent with happens-before relationships and required program order.

| Feature | Relaxed | Acquire/Release | Sequentially Consistent |
| --- | --- | --- | --- |
| Atomicity of atomic operation | Yes | Yes | Yes |
| Internal operation ordering | Minimal per contract | Directional acquire or release | Stronger per SC order |
| Synchronizes-with | Not created by relaxed alone | Yes, when operation pair meets conditions | Yes, per SC rules and synchronization relationships |
| Cross-variable ordering | Not guaranteed | Yes, via synchronization relationship | Has SC global total order for SC operations |
| Ease of reasoning | Lower | Requires understanding release/acquire relationships | Usually easier to reason about |
| Cost | Potentially low | Often lighter than SC on some architectures | May require stronger constraints |

SC is often an understandable choice when correctness is paramount and performance is not yet a bottleneck. Acquire/release is useful when expressing exact publication and reception points. Relaxed fits independent counters or statistics needing only atomicity without publishing other data.

Do not assume SC is always slower on every architecture, or acquire/release is always cheaper. Compilers and CPUs may implement different orderings with the same instruction or add barriers depending on the platform.

## 16. Reordering: How Compilers and CPUs Can Change Order

Two sources of reordering must be distinguished:

- **Compiler reordering:** the compiler reorders, merges, or eliminates operations based on assumptions and rules of the memory model.
- **CPU / memory-system reordering:** the CPU executes, issues, or makes operations observable in an order different from source code order, within architectural bounds.

~~~mermaid
flowchart TD
    S["Source code order"]
    C["Compiler optimization"]
    I["Instruction stream"]
    H["CPU execution / memory system"]
    O["Observations across multiple cores"]
    S --> C --> I --> H --> O
    B["Memory model / synchronization"]
    B -.->|"Limits permitted outcomes"| C
    B -.->|"Limits observation order"| H
~~~

Memory ordering does not necessarily forbid all reordering. It only forbids reorderings that violate the selected guarantees. A compiler may generate different machine code on strong vs. weak architectures while preserving program semantics.

### 16.1. Do Not Reason from a Single CPU

A program might happen to work on an architecture with relatively strong memory ordering, only to fail on a weaker architecture or when the compiler optimizes differently. Testing on one machine does not prove the synchronization protocol is right.

Rely on the memory model and API contract, not on an assumption that "my CPU always executes in statement order."

## 17. Mutexes Usually Provide Acquire/Release Semantics

A mutex is a familiar example of synchronization with ordering:

- When one thread unlocks after updating data, unlock typically has release semantics.
- When another thread successfully locks, lock typically has acquire semantics.
- The synchronization relationship lets the receiving thread observe updates made before unlock.

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant L as Mutex
    participant D as Shared data
    participant B as Thread B

    A->>L: Lock
    A->>D: Update data
    A->>L: Unlock (release)
    B->>L: Lock succeeds (acquire)
    B->>D: Read updated data
~~~

These are common semantics for a standard mutex, though you must consult the specific primitive's documentation. A mutex also provides mutual exclusion; atomic acquire/release on a single variable alone does not create mutual exclusion for a critical section.

Do not replace a mutex with an atomic release/acquire flag when multiple complex operations need protection, unless you have designed and proven a complete lock-free protocol.

## 18. Safe Publication of Pointers or Objects

A common pattern is initializing an object and then publishing a pointer/reference to that object:

~~~text
producer:
    object = allocate()
    initialize_all_fields(object)
    published_pointer.store(object, release)

consumer:
    p = published_pointer.load(acquire)

    if p is not null:
        use_initialized_fields(p)
~~~

If the acquire load reads the pointer published by the release store, initialization operations before the release happens-before field reads after the acquire.

However, ordering does not solve **lifetime**. If the producer or another thread can free the object immediately after the consumer grabs the pointer, the consumer can still access freed memory.

You also need an ownership or reclamation protocol such as:

- Reference counting with safe reference acquisition.
- Hazard pointers.
- Epoch-based reclamation.
- Read-copy-update (RCU) or grace-period mechanisms.
- Mutexes or ownership transfer.

Acquire/release publishes data; it does not keep objects alive.

## 19. Atomic Operation Variants

Beyond loads and stores, many models have read-modify-write (RMW) operations such as exchange, compare-and-swap, or fetch-add. These operations both read and update an atomic object under atomic rules.

An RMW operation can carry acquire, release, acquire-release, or relaxed ordering depending on the API. For example:

- Acquire-release RMW can receive a publication from a prior operation while simultaneously publishing a new change.
- Release RMW publishes preceding operations.
- Acquire RMW receives synchronization from the operation it observes.
- Relaxed RMW guarantees an atomic update without automatically creating cross-variable ordering.

Do not pick ordering purely by operation name. Determine whether the RMW serves as a reception point, publication point, or both in the protocol.

## 20. Anti-Patterns When Using Acquire, Release, and Fences

### 20.1. Using Acquire/Release on Two Unconnected Variables

Producer release-stores variable A, consumer acquire-loads variable B. Without a read/write relationship or model-recognized synchronization mechanism linking them, no synchronizes-with relationship can be deduced.

### 20.2. Using an Atomic Flag While Payload Is Still Written Concurrently

The flag may synchronize initial publication, yet if the producer modifies `payload` afterward while the consumer reads it, data races or protocol violations can still occur.

### 20.3. Using Fences Without Atomic Communication

A standalone fence does not tell the other thread that a signal was sent. You need an atomic variable, mutex, event, or primitive establishing an inter-thread relationship.

### 20.4. Assuming Volatile Replaces Atomics

A `volatile` attribute typically serves observable access or interaction with special environments; it does not automatically provide atomicity and inter-thread ordering equivalent to acquire/release. Volatile semantics are system-dependent.

### 20.5. Downgrading Ordering to Relaxed to Optimize Without Proof

If correctness relies on published data, relaxed can break happens-before. Ordering optimizations should only happen after invariants are documented and all read/write relationships verified.

### 20.6. Using Memory Barriers as an Ad-Hoc Race Fix

Barriers do not replace ownership, mutual exclusion, or atomic access. They do not make two conflicting writes valid if the memory model still classifies them as a data race.

## 21. A Workflow for Reasoning About Ordering

When designing a concurrent protocol, follow these steps:

1. List shared data and which threads read/write it.
2. Identify which variables require atomicity.
3. Distinguish data that is published once from data updated continuously.
4. Choose an atomic variable or primitive as the communication point.
5. Mark publication operations with release if needed.
6. Mark reception operations with acquire if needed.
7. Verify the acquire load can observe the matching release operation or a recognized sequence.
8. Deduce synchronizes-with and happens-before.
9. Verify no conflicting accesses remain outside those relationships.
10. Verify lifetime, cancellation, and reclamation separately.
11. Use fences only when required ordering cannot be clearly expressed via direct primitives or when required by the API/algorithm.
12. Cross-check against the memory model specification and test across architectures/workloads.

### 21.1. Short Proof Table

| Question | Required Answer |
| --- | --- |
| What is the synchronization variable? | Specific atomic flag, sequence, state, or primitive. |
| Who performs release? | Which thread and after which operations? |
| Who performs acquire? | Which thread and before which operations? |
| What does acquire observe? | A value from which release or synchronization source? |
| Which relationships are created? | Synchronizes-with and happens-before between which operations? |
| Which accesses remain concurrent? | Are any fields still read/written unsynchronized? |
| How long does the object live? | Who holds ownership and who reclaims it? |
| What happens on retry/reset? | How are flags, sequences, and buffers reused? |

## 22. Litmus Tests: Checking Whether an Outcome Is Permitted

A **litmus test** is a small example used to check which observable outcomes a memory model allows.

Simple store-buffering example, all variables relaxed atomic:

~~~text
initial:
    x = 0
    y = 0

Thread A:
    x.store(1, relaxed)
    r1 = y.load(relaxed)

Thread B:
    y.store(1, relaxed)
    r2 = x.load(relaxed)
~~~

A notable outcome is `r1` equal to 0 and `r2` equal to 0. On some weak memory models, this outcome can be permitted because the two threads establish no sufficiently strong ordering relationship between operations on the two variables.

Changing the store/load operations to sequentially consistent imposes a global total order under SC where both loads observing 0 is incompatible with SC order. Exact outcomes depend on the model and operation types.

Litmus tests clarify differences between relaxed, acquire/release, and SC. They do not replace proving real protocols, because real programs involve many variables, threads, object lifetimes, and additional operations.

## 23. Performance and Ordering Selection

Stronger ordering may require extra execution constraints on some architectures. However, you cannot claim one ordering level is always slower than another in every case.

Performance depends on:

- CPU architecture and instruction set.
- Compiler and how atomic operations map to instructions.
- Frequency of accessing atomic variables.
- Contention level across cores.
- Cache-line sharing and false sharing.
- Number of barriers/buffers needing processing.
- Frequency of fences and placement on hot paths.
- How the scheduler distributes threads.

A sound workflow:

1. Write the protocol with easy-to-prove semantics.
2. Measure a representative workload.
3. Identify which atomics/fences lie on the hot path.
4. Inspect assembly/performance counters when needed and backed by foundational knowledge.
5. Change ordering only if there is evidence of benefit.
6. Re-verify the happens-before argument after optimizing.
7. Test across supported architectures and configurations.

Never weaken ordering just to eliminate a fence seen in assembly without understanding the guarantee that fence provides.

## 24. Limits of Acquire/Release

Acquire/release is very useful, yet it does not solve every concurrency problem:

- Does not automatically guarantee mutual exclusion.
- Does not automatically prevent deadlock or starvation.
- Does not automatically keep objects alive.
- Does not automatically guarantee fairness or thread scheduling.
- Does not automatically turn multi-variable operations into a transaction.
- Does not automatically solve memory reclamation.
- Does not guarantee all external I/O operations have completed.
- Does not create hard real-time guarantees.
- Does not replace validation or business invariants.

It only provides ordering and synchronization relationships defined by the memory model. Designs must combine it with ownership, locking, atomic protocols, lifecycle, and error handling.

## 25. Misconceptions to Avoid

**"Release pushes data down to physical RAM."** No. Release is an abstract ordering guarantee; implementations may use compiler constraints, CPU ordering, or other mechanisms.

**"Acquire always reads the latest value."** No. It only creates a synchronization relationship when observing an appropriate publication operation per the memory model.

**"Atomic means all surrounding operations are ordered."** No. Atomicity and ordering are two distinct properties.

**"Relaxed atomics are unsafe."** Not necessarily. They fit when only variable atomicity is needed without publishing other data.

**"Having one release and one acquire automatically synchronizes."** No. A matching read/write relationship on an atomic object or model-recognized mechanism is needed.

**"A fence on its own transfers data."** No. Fences must coordinate with matching atomic communication or primitives.

**"Acquire/release protects objects from being freed."** No. Lifetime and memory reclamation require separate protocols.

**"Parallel execution and memory ordering are the same problem."** No. Parallelism concerns concurrent execution; ordering concerns observable outcomes and relationships between operations.

**"Running cleanly on the current machine proves memory ordering is right."** No. Another compiler or architecture can allow different observations if the protocol rests on unguaranteed assumptions.

## 26. Key Takeaways

**Release** publishes memory operations occurring before it. **Acquire** receives that publication and places operations after it beyond the synchronization point. When an acquire observes an appropriate release operation or synchronization source recognized by the memory model, the two operations can establish synchronizes-with, thereby forming happens-before.

A **memory fence** establishes an ordering boundary, yet does not send signals on its own, establish ownership, or make data safe by itself. Fences must coordinate with atomic operations or synchronization primitives strictly per model rules.

When designing, remember:

1. **Separate atomicity from ordering:** an atomic variable can use relaxed without publishing other data.
2. **Pair release with acquire properly:** identify atomic communication and prove synchronizes-with/happens-before.
3. **Use fences intentionally:** only when understanding the linking point and memory model rules.
4. **Check the rest:** data races, object lifetime, ownership, reclamation, and reset protocols still need solutions.
5. **Optimize after proving:** correctness comes from the memory model contract, not accidental observation on one CPU.

These concepts explain how multiple threads coordinate through shared memory in runtimes and software in general. They are independent of any specific language's syntax, though exact semantics must always follow the memory model and API of the execution environment in use.
