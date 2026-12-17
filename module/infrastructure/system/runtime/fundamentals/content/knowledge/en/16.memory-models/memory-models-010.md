# Distinguishing Hardware Memory Models from Execution Environment Contracts

## 1. Why Distinguish Two Memory Models?

In a multithreaded program, one thread may write data and another thread read that data. Programmers often expect that if Thread A writes first and Thread B reads afterward, B will always see the new value. Yet CPUs have caches, compilers can reorder operations, and runtimes can apply optimizations to boost performance. Source-code order is therefore not always identical to the order another thread observes.

To understand what is guaranteed, two layers must be distinguished:

- **Hardware memory model:** defines how the CPU, caches, and memory subsystem are permitted to execute, reorder, and make read/write operations visible.
- **Runtime / execution-environment memory model contract:** defines what programs, threads, and concurrent components are entitled to assume regarding visibility, ordering, and atomicity of memory operations.

This lesson belongs to the **Memory Models** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtimes independent of programming languages. Runtime here refers to the runtime of **programs and software in general**, not tied to a single programming language. An "execution environment" can be a native runtime, virtual machine, interpreter, concurrency framework, or a system API with thread-coordination contracts.

**Key takeaway:** hardware sets guarantees at the machine level; the execution environment provides the contract that program code may rely on. The compiler/runtime must preserve that contract when generating machine code. You cannot deduce multithreaded behavior solely from the fact that the CPU has cache coherence or from the statement order visible in source code.

## 2. A Memory Model Is a Contract About Observation

A **memory model** describes which outcomes are permitted to occur when multiple agents access memory concurrently. Agents may be:

- Threads within a process.
- Cores or CPUs executing threads.
- Runtime/VM components.
- Processes communicating via shared memory regions.
- In some systems, devices or accelerators accessing memory concurrently.

A memory model answers these questions:

1. When one agent writes data, when can another agent see it?
2. Which read/write operations can be observed in an order different from source code?
3. Is an operation guaranteed not to be split by another concurrent access?
4. Which synchronization mechanisms are needed to establish ordering and pass data between agents?
5. What boundaries must the compiler, runtime, and hardware respect?

A memory model does not necessarily describe every circuit or every cache step in exact detail. It specifies the **observable contract** that higher layers can rely on.

## 3. Three Layers to View Together

When analyzing a concurrent program, it can be split into three layers:

| Layer | Components | Responsibility |
| --- | --- | --- |
| **Program / execution environment** | Synchronization APIs, runtime, VM, framework, thread rules | Defines the meaning of atomics, locks, acquire/release, visibility, and data races |
| **Compiler / JIT** | Translates source code or IR into machine code | Optimizes while preserving behavior permitted by the runtime contract |
| **Hardware** | CPU, cores, caches, memory controller, RAM | Executes machine instructions under the architecture's memory model |

```mermaid
flowchart TD
    APP["Concurrent program"]
    CONTRACT["Runtime / API memory contract"]
    COMPILER["Compiler / JIT"]
    ISA["Machine instructions and ISA memory ordering"]
    HW["CPU, cache, memory subsystem"]
    APP --> CONTRACT
    CONTRACT --> COMPILER
    COMPILER --> ISA
    ISA --> HW
    HW --> OBS["Read/write outcomes observed by threads"]
    OBS --> APP
```

Arrows depict contract and realization relationships, not a single fixed compilation pipeline. A runtime may interpret directly, use a JIT, call native libraries, or combine approaches.

## 4. What Is a Hardware Memory Model?

A **hardware memory model** is the set of guarantees a CPU architecture provides regarding how load, store, atomic, and fence operations are observed by other cores.

It can define:

- Relative ordering between read and write operations.
- Cases where the CPU is permitted to execute/expose operations in an order different from program order.
- Guarantees of atomic or read-modify-write instructions.
- Effects of memory barriers/fences.
- Synchronization conditions across cores and how shared memory is observed.

Each architecture has its own characteristics. Some architectures provide relatively strong models; some permit more forms of reordering to increase performance. Software must follow ISA documentation and emit the right synchronization instructions when specific guarantees are required.

### General Example

Core A executes:

```text
store data = 42
store ready = 1
```

Core B executes:

```text
if load ready == 1:
    print(load data)
```

A programmer might expect that if B sees `ready == 1`, B definitely sees `data == 42`. Yet without an appropriate synchronization relationship, hardware models and compilers may permit B to observe the `ready` flag before observing the corresponding data. An appropriate ordering mechanism is required to establish that guarantee.

## 5. Cache Coherence Does Not Equal Memory Consistency

Two concepts frequently conflated:

- **Cache coherence:** coordinates cached copies of the same memory location/address so cores do not use conflicting writes under the system's coherence rules.
- **Memory consistency / ordering:** defines the order in which operations across one or more memory locations may be observed between agents.

Coherence typically focuses on **a single memory location**; consistency also considers ordering relationships **across multiple locations**.

For instance, a system may guarantee cores eventually agree on the value of variable `data`, while still not guaranteeing that a write to `data` is always observed before a write to a flag variable `ready`. To use a flag to publish data, ordering and synchronization rules are required.

### Why Does This Distinction Matter?

A cache-coherent system does not mean multithreaded programs can freely read/write unsynchronized data and always receive desired orderings. Coherence does not automatically create happens-before, does not turn every operation atomic, and does not replace lock/atomic APIs.

## 6. Three Properties: Visibility, Ordering, and Atomicity

When discussing memory models, separate three properties:

| Property | Question | Problem Example |
| --- | --- | --- |
| **Visibility** | Does Thread B observe the value Thread A wrote? | A updates data, yet B keeps reading the old value |
| **Ordering** | In what order are operations observed? | B sees the ready flag before the published data |
| **Atomicity** | Is an operation observed as an indivisible unit without tearing? | Two threads incrementing a counter lose an update |

These properties are related but do not replace each other:

- An atomic operation may create no ordering for other operations.
- A memory fence can create ordering constraints without turning a read-modify-write sequence atomic.
- A write may eventually become visible without guaranteeing related operations were observed in the right order.

## 7. The Compiler Can Also Reorder Operations

Even if the CPU has a strong memory model, the compiler can still optimize a program. Within a single thread, the compiler can move computations or read/write operations if the observable result of a single-threaded program remains preserved per contract.

Example:

```text
x = load(shared_value)
if (condition_is_false):
    use(x)
```

The compiler may hoist a read earlier or keep a value in a register if doing so does not alter permitted behavior in the known context. When another thread modifies `shared_value`, concurrent behavior also depends on the memory model contract and synchronization mechanisms.

### Compiler Reordering vs. Hardware Reordering

- **Compiler reordering:** the compiler alters placement or execution of operations when generating machine code.
- **Hardware reordering / visibility effects:** the CPU or memory subsystem executes and exposes operations per architectural rules.

A program must be protected at both layers. Relying only on the CPU usually executing instructions in a familiar order does not stop compiler optimizations; telling only the compiler to preserve order does not suffice to control hardware if the ISA requires barriers.

## 8. The Execution Environment Memory Model Contract

The **runtime / execution-environment memory model** describes the guarantees a program is permitted to rely on when multiple threads or agents access data concurrently.

This contract may be defined by:

- A language or compilation environment specification.
- The runtime/VM and thread-management rules.
- Atomic, mutex, monitor, semaphore, or condition-variable APIs.
- A parallel processing framework or task system.
- OS APIs for shared memory and inter-process synchronization.

The rules typically specify:

- Which accesses require synchronization.
- Which operations are guaranteed atomic.
- When one thread's write becomes visible to another thread.
- What ordering relationships are created by locks, atomics, or message passing.
- What a program may expect when a data race occurs.

The contract may be stronger, weaker, or more abstract than the hardware memory model. The compiler/runtime is responsible for mapping that contract onto suitable machine instructions.

## 9. Runtime Contracts Do Not Necessarily Match One Language

Some environments define their memory model in a language specification; others rely on synchronization APIs or runtime contracts. This lesson uses **execution environment contract** in a general sense:

- A VM may specify how threads see shared variables.
- A native runtime may expose atomics and locks with defined semantics.
- A framework may specify that tasks pass data only upon completing a synchronization step.
- An IPC system may require processes to use inter-process semaphores or mutexes when accessing shared memory.

Do not take one language's specific rule and treat it as universal across all runtimes. Identify the exact API, runtime, and platform before applying rules.

## 10. Program Order and Observed Order

**Program order** is the order of operations under a thread's program model. **Observed order** is the order another thread can deduce from observing results.

Suppose a program has:

```text
Thread A:
    data = 42
    ready = true

Thread B:
    while ready == false:
        wait
    print(data)
```

The order in Thread A is writing `data` then writing `ready`. However, if `data` and `ready` are not accessed via an appropriate synchronization mechanism, Thread B is not necessarily guaranteed to see the new data just because it observed the `ready` flag change.

**Program order does not automatically establish an inter-thread ordering relationship.** The memory model determines which synchronization edges can connect operations across threads.

## 11. Happens-Before: Expressing Ordering Between Threads

Many memory models use **happens-before** to describe when one operation is guaranteed to occur before another under the observation contract.

A happens-before relationship is typically built from:

- **Program order:** order of operations within the same thread per runtime rules.
- **Synchronizes-with:** synchronization relationship between threads, such as unlock/lock on the same mutex or matching release/acquire.
- **Transitivity:** if A happens-before B and B happens-before C, then A happens-before C.

Example:

```text
Thread A                         Thread B
write payload = 42               acquire lock
unlock mutex  ─────────────────> lock mutex
                                 read payload
```

When lock/unlock operations match under the mutex contract, A's unlock synchronizes with B's subsequent successful lock. Then writing `payload` before unlock can be guaranteed to happens-before reading `payload` after lock.

### Happens-Before Is Not Wall-Clock Time

"A happens-before B" does not necessarily mean the two operations are separated by a large physical time interval or that one thread sees an earlier timestamp. It is an ordering relationship in the memory model, not a wall-clock time comparison.

## 12. Data Races and Race Conditions

These two terms are related but not synonymous:

- **Data race:** multiple threads access the same memory location, at least one access is a write, and conflicting accesses are not ordered/synchronized per the relevant contract.
- **Race condition:** business outcome depends on the order or timing in which concurrent activities occur.

A program can have a race condition even if every memory operation is atomic—for instance, two transactions both checking an account balance and both deciding to withdraw funds. Conversely, a data race is an issue at the memory-access level and can invalidate assumptions relied on by the compiler/runtime.

Depending on the environment, a data race may cause undefined behavior, unspecified behavior, or behavior bounded by specific rules. Do not assume all runtimes handle data races identically.

### Lost Update Example

```text
counter = 0

Thread A: read counter (0)
Thread B: read counter (0)
Thread A: write counter = 1
Thread B: write counter = 1

Final result: 1
Expected result after adding twice: 2
```

The issue is not just whether reads see fresh values; the read-modify-write sequence was not executed as an atomic operation.

## 13. Atomicity Does Not Automatically Create Ordering

An **atomic** operation is observed as a single unit per its contract. For example, atomic increment guarantees two threads incrementing a counter will not lose an update.

However, atomicity and memory ordering are two separate dimensions:

- Atomicity ensures the operation on the atomic object itself is not torn in ways forbidden by the contract.
- Ordering specifies what ordering relationships that operation creates or requires relative to other memory operations.

An atomic operation with weak ordering (such as relaxed in supporting models) can guarantee the counter's atomic value without automatically publishing other data to threads reading the counter.

### Example

```text
Thread A:
    payload = 42
    atomic_store(flag, 1, relaxed)

Thread B:
    if atomic_load(flag, relaxed) == 1:
        read payload
```

An atomic flag makes reading/writing `flag` atomic per contract, yet relaxed ordering does not automatically establish a publication relationship for `payload`. If B must see the `payload` prepared before `flag` was set, release/acquire semantics or an equivalent synchronization mechanism are needed.

## 14. Acquire and Release: Safe Data Publication

A common pair of semantics is **release** and **acquire**:

- **Release operation:** publishes preceding operations per memory model rules.
- **Acquire operation:** when synchronizing properly with a release, ensures subsequent operations cannot be observed as if occurring before the acquire point, and can see published data.

Conceptual example:

```text
Thread A (producer)               Thread B (consumer)
payload = 42
store_release(ready, true)  ────> ready = load_acquire()
                                  if ready:
                                      read payload
```

If the acquire reads the value published by the release under that atomic's contract, writes to `payload` before the release are guaranteed to happens-before reads of `payload` after the acquire.

The pairing condition between release and acquire is critical. Placing an acquire anywhere does not automatically synchronize with every release; it must observe the corresponding published value or synchronization event per runtime rules.

## 15. Common Memory Ordering Levels

Some atomic APIs provide multiple ordering levels. Names and details differ by environment, yet can be understood conceptually:

| Ordering Level | Primary Guarantee | When Suitable |
| --- | --- | --- |
| **Relaxed** | Guarantees atomicity of the atomic object without automatically creating ordering for unrelated data | Statistics counters or state not used to publish other data |
| **Acquire** | Constrains operations after the acquire; can receive data published by a matching release | Consumer reading a ready state |
| **Release** | Publishes operations before the release | Producer publishing prepared data |
| **Acquire-release** | Combines both directions on a matching read-modify-write operation | Atomic update both receiving prior state and publishing new state |
| **Sequentially consistent (SC)** | Provides a consistent total order for SC operations under the corresponding model, in addition to other guarantees | When an easier-to-reason model is needed and overhead is acceptable |

Not every API provides all levels above. Some runtimes use locks/monitors rather than exposing ordering choices. Choosing weaker ordering than needed can create hard-to-reproduce bugs; choosing stronger levels can add overhead or limit optimization.

## 16. What Is Sequential Consistency?

**Sequential consistency (SC)** is a model in which outcomes of concurrent operations can be explained by a single total order such that:

- Operation order within each thread is preserved per relevant program order.
- Every thread observes the same SC order for operations within that scope.

SC is easier to reason about because readers can imagine operations lined up in one shared sequence. However, SC is not the default of all hardware or runtimes; to provide this guarantee, the compiler/runtime may need stronger instructions or added synchronization.

### SC Does Not Mean the Whole Program Runs Sequentially

Threads can still execute in parallel. SC specifies that outcomes of operations marked/defined as SC must be compatible with a shared logical order; it does not force the CPU to run every instruction of every thread one after another on a single core.

## 17. What Does a Memory Fence / Barrier Do?

A **memory fence/barrier** is a synchronization operation used to restrict how memory operations are ordered or observed around a point. It can stop certain preceding/subsequent operations from moving across the boundary per architecture/runtime rules.

Common conceptual types:

- **Acquire fence:** constrains subsequent read/write operations.
- **Release fence:** constrains preceding read/write operations.
- **Full fence:** imposes stronger ordering constraints between operations on both sides.

Exact instruction names and semantics depend on the ISA and API. A hardware fence and a runtime-API fence may share the same high-level intent while differing in realization.

### Fences Are Not Magic

- A fence does not automatically make a read-modify-write operation atomic.
- A fence does not automatically lock a data region to exclude other threads.
- A fence does not automatically synchronize with another thread without a suitable protocol/linking condition.
- A fence does not fix broken ownership or object lifetimes.

In many cases, mutexes or acquire/release atomics express intent more clearly than hand-crafting protocols with bare fences.

## 18. Strong vs. Weak Models

A **strong** memory model typically permits fewer reorderings/observations; a **weak/relaxed** model permits more so hardware or compilers can optimize performance.

| Aspect | Stronger Model | Weaker Model |
| --- | --- | --- |
| Permitted reordering | Less per contract | More |
| Fence requirements | Fewer in some cases | Often needs more explicit synchronization |
| Reasoning from machine code order | Potentially easier within guarantee scope | Requires careful reading of ordering rules |
| Hardware optimization potential | May restrict certain optimizations | May permit broader optimizations |
| Bugs from wrong assumptions | Still possible | More readily exposed when synchronization is missing |

A frequently cited example is x86-TSO providing stronger ordering guarantees than traditional ARM/POWER models. However, details depend on ISA version, instruction type, and configuration; never rely on slogans like "x86 never reorders" or "ARM always reorders." Always consult architecture documentation and specific instruction semantics.

### Why Does a Program Work on One CPU Yet Fail on Another?

An under-synchronized program may work by accident on a platform with stronger ordering. When moved to a platform allowing more reordering, buggy behavior surfaces more readily. This is not necessarily a bug in the new CPU; the program relied on guarantees the contract never provided.

## 19. How Must the Runtime Map Contracts to Hardware?

Suppose a runtime provides `store_release` and `load_acquire` APIs. The compiler/JIT may implement them via:

- ISA store/load instructions with built-in acquire/release semantics.
- Ordinary load/store instructions combined with appropriate fences.
- Another architecture-specific instruction sequence.
- A runtime synchronization mechanism if hardware lacks a direct matching primitive.

The goal is ensuring the **runtime contract holds on every supported platform**. Source code does not need to know which instruction each CPU emits, while the compiler/runtime must choose the right implementation.

### Optimizations Must Not Break the Contract

Compilers may optimize aggressively in unsynchronized regions, yet must preserve relationships required by the memory model. For instance, if release must publish writes before it, the compiler must not move those writes after the release in a way that breaks the guarantee.

JITs must follow the same rule when optimizing code at runtime. Interpreting code initially and compiling it later must not alter observable synchronization semantics.

## 20. Memory Models in Cross-Process Shared Memory

Memory models do not apply only to threads within the same process. Two processes can map the same shared memory region and exchange data through it.

However, the contract must additionally address:

- APIs for creating/opening the shared region.
- Inter-process synchronization (process-shared mutexes, semaphores, atomics, or appropriate protocols).
- Access permissions and namespaces.
- How data structures are initialized and versioned.
- What happens if one process crashes mid-operation.
- Memory ordering of inter-process primitives on the target platform.

Never assume an intra-process mutex automatically synchronizes across processes. Primitives must be designed/configured for inter-process scope per system documentation.

### Example: Producer-Consumer via Shared Memory

```text
Process A (producer)              Process B (consumer)
write payload into shared region
publish ready with synchronization ──> wait/acquire ready
                                      read payload
                                      acknowledge consumption
```

Simply writing a flag in shared memory without a supported ordering/synchronization mechanism can let the consumer see the flag state without suitable guarantees for the payload.

## 21. Volatile, Atomics, and Synchronization Are Not the Same Thing

Some platforms have a **volatile** concept or keyword, yet its semantics are not universal:

- Some environments use `volatile` to ensure certain reads/writes are not eliminated or kept in registers in specific ways.
- Some environments attach partial memory ordering to `volatile`.
- Some environments use `volatile` solely for device memory or special interactions.
- Some environments do not treat `volatile` as an inter-thread synchronization primitive.

Therefore, **volatile cannot be assumed to replace atomics or mutexes**. Read the exact API/runtime contract.

| Mechanism | Primary Goal | What Not to Assume |
| --- | --- | --- |
| **Volatile-like access** | Controls certain optimizations/access observability per platform semantics | Does not inherently guarantee compound atomic operations |
| **Atomic** | Operations on the value execute atomically per contract | Ordering with other data depends on memory order |
| **Mutex / lock** | Mutual exclusion and typically creates synchronization on unlock/lock | Does not protect data if some access paths bypass the lock |
| **Fence** | Constrains ordering | Does not automatically provide mutual exclusion |
| **Semaphore / event** | Coordinates processes/threads and signaling | Does not automatically define ownership of other data |

## 22. End-to-End Example: Publishing an Object

A producer creates a configuration object and signals a consumer that the configuration is ready.

### Approach Lacking Synchronization

```text
Producer:
    config.field = 42
    ready = true

Consumer:
    if ready:
        use(config.field)
```

If `ready` and `config` are ordinary unsynchronized shared data, the consumer may read an unguaranteed state. In addition, concurrent accesses can create a data race under the runtime contract.

### Approach with Release/Acquire

```text
Producer:
    config.field = 42
    atomic_store_release(ready, true)

Consumer:
    if atomic_load_acquire(ready):
        use(config.field)
```

If the consumer acquire reads the value published by the producer release per atomic semantics, writing `config` before release happens-before reading `config` after acquire. The consumer is then guaranteed to see the published state per contract.

### Approach Using a Mutex

```text
Producer:
    lock(mutex)
    config.field = 42
    ready = true
    unlock(mutex)

Consumer:
    lock(mutex)
    if ready:
        use(config.field)
    unlock(mutex)
```

Lock/unlock establishes a protected access region and synchronization relationship under the mutex contract. This approach scales more cleanly when multiple data fields must be read/written as one consistent state.

## 23. Common Reasoning Errors

| False Assumption | Why It Is Wrong | Correct Reasoning |
| --- | --- | --- |
| "Caches are coherent, so every thread always sees writes in source order." | Coherence does not mean ordering across multiple addresses | Use synchronization per memory model |
| "The CPU executes store first, so other threads definitely see it first." | Compilers and hardware may reorder/defer visibility per contract | Account for compiler, ISA, and runtime |
| "Atomic counter means all other data is published too." | Atomicity does not create ordering for other data | Choose acquire/release or locks when needed |
| "With a memory fence, data races disappear." | Fences do not exclude conflicting accesses | Design atomics/locks/protocols for data |
| "One thread finishes writing, then another reads later by wall clock—that's enough." | Real time does not create happens-before | A defined synchronization relationship is needed |
| "Works on x86 means it works on every CPU." | Different ISAs have different memory orderings | Follow runtime contract and verify ISAs |
| "The compiler cannot change statement order." | Compilers optimize while preserving permitted semantics | Synchronize properly to impose constraints |
| "Volatile is always a thread synchronization mechanism." | Volatile semantics vary by environment and may be insufficient | Use synchronization primitives with clear contracts |
| "A mutex only locks the CPU, without affecting visibility." | Lock/unlock typically establish synchronization and ordering | Use the exact same primitive on all access paths |
| "SC means all threads run one at a time." | SC is a logical order over SC-scoped operations | Threads can still execute in parallel |

## 24. Workflow for Analyzing a Memory Ordering Bug

When a program behaves inconsistently across machines, compilers, or optimization levels, analyze in order:

1. **Identify shared data:** which variables/memory regions are accessed by multiple threads or processes?
2. **List operations:** who reads, who writes, are there compound or read-modify-write operations?
3. **Locate data races:** are conflicting accesses atomic or synchronized?
4. **Identify happens-before relationships:** which lock, release/acquire, message passing, or primitive creates synchronization edges?
5. **Read runtime/API contracts:** what are exact semantics of atomics, volatile, locks, and fences?
6. **Read ISA memory models:** which instructions might the compiler emit and what ordering do they guarantee?
7. **Check compiler/JIT optimizations:** could variables be kept in registers, inlined, or reordered?
8. **Test multiple platforms:** test across architectures and optimization levels to uncover out-of-contract assumptions.
9. **Use appropriate tools:** race detectors, thread sanitizers, stress tests, disassembly, or profilers.
10. **Fix at the contract layer:** prefer proper synchronization primitives rather than inserting delays or relying on accidental behavior.

A memory ordering bug can be hard to reproduce because it depends on thread scheduling, CPU, load, compiler, and optimizations. Running stress tests repeatedly does not prove a program correct if the synchronization contract is still missing.

## 25. Design Guidelines to Avoid Relying on Accidental Behavior

- Use mutexes/monitors when protecting multi-field state.
- Use atomics with explicit memory orders for flags, counters, or lock-free structures.
- Use release/acquire to publish data when semantics match.
- Do not use `volatile` as a synchronization primitive unless runtime docs guarantee it.
- Avoid sharing mutable data when immutable copies or ownership transfer work instead.
- When using inter-process shared memory, choose primitives supported for that scope.
- Document invariants explicitly: which data must be set before which flag, who may write, and who may read.
- Never rely on one specific CPU or optimization level for correctness.
- Read documentation of the runtime, compiler, API, and ISA for the exact deployed versions.

## 26. Checklist for Reading a Memory Model

When reading runtime or platform documentation, look for:

- [ ] Which access types are guaranteed atomic?
- [ ] Are atomicity and memory ordering clearly distinguished?
- [ ] Which primitives establish synchronizes-with or happens-before?
- [ ] What are the semantics of relaxed, acquire, release, and sequential consistency?
- [ ] What visibility do lock/unlock guarantee?
- [ ] What does volatile mean in this environment?
- [ ] How are compiler/JITs permitted to optimize unsynchronized accesses?
- [ ] Which primitives does the runtime support for inter-process shared memory?
- [ ] How are data races defined and handled?
- [ ] Which fences are needed on supported ISAs?
- [ ] Which tools detect races or verify ordering?

## 27. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Hardware memory model and runtime memory model are the same." | One describes architectural guarantees; the other is the program contract mapped down to hardware. |
| "Runtime memory models belong only to one programming language." | Contracts can come from VMs, native runtimes, frameworks, or system APIs. |
| "Cache coherence guarantees all write orders." | Coherence and consistency/ordering are two distinct concepts. |
| "Visibility automatically implies atomicity." | A value can be visible while an operation sequence remains non-atomic. |
| "Atomicity automatically implies happens-before." | Ordering depends on the semantics of the atomic operation. |
| "Happens-before means earlier in wall-clock time." | It is a logical ordering relationship defined by the memory model. |
| "Compilers don't reorder when source order is clear." | Compilers optimize as long as they do not violate the observable contract. |
| "On a stronger CPU, unsynchronized programs are safe." | Stronger hardware models do not fix data races or compiler assumptions. |
| "Fences replace mutexes." | Fences constrain ordering without automatically providing mutual exclusion. |
| "Sequential consistency means only one thread runs at a time." | SC is a logical observation order; physical execution can still run in parallel. |
| "Passing on a dev machine proves ordering is right." | Thread schedules and platforms can mask bugs; prove correctness against the contract. |

## 28. Self-Check

**Question 1.** What is the central difference between cache coherence and memory consistency?

**Question 2.** Why must a program consider both compiler reordering and hardware reordering?

**Question 3.** Does an atomic counter using relaxed ordering automatically publish a payload written earlier to another thread?

**Question 4.** Which components typically form a happens-before relationship?

**Question 5.** Why is seeing `ready == true` insufficient to conclude `payload` was safely published if the flag lacks synchronization?

**Question 6.** How do acquire and release coordinate so a consumer sees data prepared by a producer?

**Question 7.** Does a memory fence automatically make incrementing a counter atomic?

**Question 8.** Why can a program run properly on one architecture yet fail on another?

**Question 9.** A runtime uses `volatile` to ensure certain reads are not eliminated. Can you conclude `volatile` replaces a mutex?

**Question 10.** In shared memory between two processes, why must you check whether synchronization primitives support inter-process usage?

### Answer Hints

1. Coherence focuses on consistency of a single location/address; consistency defines observation ordering across one or more locations.
2. Compilers can transform code during instruction generation; CPUs can execute/expose operations per ISA. The contract must be protected at both layers.
3. **No.** Relaxed usually guarantees atomicity of the counter itself without creating ordering to publish `payload`.
4. Program order, synchronizes-with relationships, and transitivity of happens-before.
5. Because writing `payload` and writing the flag may not be linked by an ordering relationship; the consumer can see the flag without the required guarantee for `payload`.
6. Producer writes `payload` then release-stores the flag; consumer acquire-loads observing the corresponding published value; writes before release happens-before reads after acquire.
7. **No.** Fences constrain ordering; read-modify-write requires atomic primitives or locks.
8. Different ISAs have different memory orderings; stronger models can mask missing synchronization that gets exposed on weaker models.
9. **No.** Volatile semantics vary by environment and do not inherently provide mutual exclusion or full ordering.
10. Intra-process primitives may fail to coordinate properly across processes; APIs and attributes designed for inter-process shared memory are needed.

## 29. Key Takeaways

When analyzing concurrent memory operations, ask:

1. **What does hardware guarantee?** Which orderings, atomics, and fences does the ISA allow?
2. **What does the runtime promise?** How do the API/VM define visibility, ordering, and data races?
3. **What can the compiler/JIT do?** Which optimizations are permitted before machine-code emission?
4. **Where are synchronization relationships?** Is there happens-before via locks, release/acquire, or message passing?
5. **Which property is missing?** Visibility, ordering, or atomicity?

The hardware memory model describes how CPUs and the memory subsystem execute operations; the execution environment memory contract describes what programs are permitted to rely on. Cache coherence does not replace memory ordering; atomicity does not create visibility for other data; fences do not provide mutual exclusion. Compiler, runtime, and hardware must work together to uphold the contract across every supported platform.

For **program and software runtimes in general**, distinguishing these two layers helps design safe thread/process communication, avoid relying on accidental CPU orderings, and understand why a program can fail when changing compilers, optimization levels, or hardware architectures.
