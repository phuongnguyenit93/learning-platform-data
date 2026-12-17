# Reordering by Processor or Optimizer Within Permitted Bounds

> **Chapter:** Memory Models
> **Scope:** Runtime of programs and software in general, independent of programming language. This lesson explains why the order of operations in code can differ from the internal optimization or execution order inside the system, and the bounds imposed by the memory model.

## 1. Why Can the Order of Operations Change?

When reading source code, we normally picture the program executing each statement strictly from top to bottom. In real systems, however, multiple processing layers exist:

- **The compiler or JIT optimizer** analyzes code and transforms how it executes to reduce work, utilize registers, schedule instructions, or eliminate redundant operations.
- **The CPU** can execute independent operations out of order to keep execution units busy, hide memory latency, and increase throughput.
- **The memory subsystem** has caches, buffers, and inter-core data transfer mechanisms; the time when one core sees a change from another core may differ from when the store instruction executed on the issuing core.

These mechanisms make software run faster. However, they are only allowed to operate within the bounds defined by the execution contract. The program must still preserve guaranteed behavior for valid observations.

The issue becomes critical when multiple threads or components read/write data concurrently. If a program relies on an ordering that the memory model does not guarantee, the outcome may differ from what the author predicted.

After this lesson, you should be able to:

1. Distinguish source order, optimization order, and CPU execution order.
2. Explain why an optimizer can reorder operations while preserving observable behavior.
3. Understand how a memory model governs visibility, ordering, and atomicity.
4. Analyze happens-before, data races, atomic operations, and memory barriers.
5. Read concurrent execution examples to identify permitted or prohibited outcomes.
6. Avoid relying on assumptions that hardware or the compiler will always execute strictly in textual order.

## 2. Three Types of Order to Distinguish

| Type of Order | Description | Example |
|---|---|---|
| **Source / program order** | Order of operations described in code or within an abstract execution thread | Writing data A and then updating flag B |
| **Optimization / execution plan order** | Order arranged or emitted by the compiler/JIT in machine code | Precomputing an independent expression to hide latency |
| **Observed / memory order** | Order in which operations can be observed by another thread or external component per the memory model | Another thread sees the flag before seeing the data |

These three orders are related but not identical. A CPU may execute one load instruction before another load instruction, while the final observable result must still obey architectural rules and the memory model. A compiler may move a computation, but must not alter behavior that a valid program is entitled to observe.

~~~mermaid
flowchart TD
    A["Source code / abstract operations"] --> B["Compiler or JIT"]
    B --> C["Machine code / execution plan"]
    C --> D["CPU and memory subsystem"]
    D --> E["Observations by other threads"]
    A -. "Semantic contract" .-> E
    E --> F["Must stay within memory model bounds"]
~~~

### 2.1. Not Every Order Change Is Observable

If two independent computations only produce temporary values and have no observable side effects, swapping their order usually does not change the result:

~~~text
a = compute_A()
b = compute_B()
c = combine(a, b)
~~~

If `compute_A` and `compute_B` do not depend on each other, have no order-sensitive side effects, and are not constrained by error/observation conditions, the optimizer may compute B before A or run them concurrently.

However, if `compute_A` writes to a device, updates shared state, can trigger an observable fault, or depends on B, the ordering may be constrained.

## 3. Compiler/JIT Reordering and Behavior-Preservation Rules

A compiler or JIT optimizer can transform a program before CPU execution. A common principle is the **as-if rule**: an implementation may change how execution proceeds as long as observable behavior remains within what the environment's contract permits.

For example, the compiler may:

- Eliminate computations that do not affect the result.
- Coalesce multiple reads of the same data when no observable change intervenes.
- Hoist an independent computation earlier to avoid stalling.
- Keep a value in a register instead of re-reading memory.
- Move an operation outside a loop when conditions permit.
- Reorder independent reads/writes if no constraint is violated.

~~~text
x = a + b
y = c + d
z = x * y
~~~

Because the two additions are independent, an implementation can evaluate them in a different order or concurrently.

### 3.1. The Compiler Cannot Arbitrarily Change Everything

Constraints may stem from:

- Data dependencies: a later operation needs the result of an earlier operation.
- Address dependencies: needing to know an address before accessing it.
- Memory/aliasing dependencies: two operations might affect the same region.
- Observable side effects: I/O, synchronization, device access, or APIs with ordering contracts.
- Exceptions/faults and the environment's error-handling rules.
- Atomic operations, synchronization, and memory order.
- Rules of the runtime, ABI, debugger, or instrumentation when part of the contract.

An optimization is valid only if it preserves all guarantees applicable to that program. You cannot conclude a read is always allowed to move merely because it appears on a different line of code.

### 3.2. A JIT Can Optimize While the Program Runs

A JIT optimizer can observe runtime behavior, compile a specialized fast path, and assume certain conditions normally hold. If an assumption ceases to hold, the runtime must provide checks, deoptimization, or fallback to a general execution path.

This does not change the principle: dynamic optimizations must still respect the memory model and runtime semantics. Generated machine code must not produce out-of-contract concurrent behavior merely because one execution path used to be common.

## 4. CPU Out-of-Order Execution

Many modern CPUs can execute instructions out of order to utilize execution units. The CPU can start an independent operation while an earlier operation is waiting for data from cache or memory.

Conceptual example:

~~~text
1. Read data from a slow memory region
2. Compute an expression using only registers
3. Read another independent memory region
~~~

While step 1 is waiting, the CPU can execute step 2 or start step 3 instead of leaving all execution units idle.

### 4.1. Internal Execution Differs from Committed Results

In a common out-of-order CPU design, instructions may execute and complete internally out of order, while architectural state is usually committed/retired in program order to maintain precise state upon exceptions or branch mispredictions.

However, **in-order retirement within a core does not automatically guarantee visibility order of all memory operations across multiple cores**. Store buffers, the cache hierarchy, and architectural memory ordering can affect when other cores observe writes.

### 4.2. Store Buffers and Visibility

A CPU can temporarily buffer writes in a store buffer before they become observable to other cores. The writing core can keep executing, while another core does not necessarily see all writes at the same time or in the same order.

This does not mean data is lost. It means **the timing and order of observations across cores are governed by the memory model**, not solely by statement order.

### 4.3. Speculation

CPUs can predict branches and speculatively execute instructions along the predicted path. If a prediction is wrong, architectural state from the wrong path is normally discarded. Yet speculative execution can leave microarchitectural effects such as cache state; that is a separate topic related to side channels.

For standard memory models, distinguish committed architectural results from internal/speculative activity. Do not assume a program can observe every instruction along a speculative path.

## 5. What Contract Is a Memory Model?

A **memory model** describes the rules a program can rely on when multiple threads or agents access memory concurrently. It specifies which ordering relationships are guaranteed, which operations are atomic, when changes from one thread become visible to another, and which outcomes are permitted.

A memory model typically answers:

- Is a write guaranteed to be visible before another read?
- Is the order of two writes in one thread preserved when observed by another thread?
- Do two atomic operations have a global order or only a per-location order?
- What relationships do locks, barriers, or synchronization operations establish?
- When a data race occurs, what guarantees (if any) remain for the program?

A memory model is a contract at the language/runtime level, synchronization API, and/or hardware architecture. These layers must be compatible with each other. The compiler cannot assume guarantees weaker than the program contract; nor can the CPU expose outcomes outside the memory model promised by its architecture.

### 5.1. A Memory Model Is Not Just Caches

Caches are part of the storage and data-transfer machinery. A memory model is a set of rules about observable results. Cache coherence, store buffers, compiler optimizations, atomic operations, and memory barriers may all participate in implementing a memory model, but no single element replaces the whole contract.

## 6. Visibility, Ordering, and Atomicity

Three concepts often need to be separated:

| Concept | Question | Example |
|---|---|---|
| **Visibility** | Does another thread see the written value? | Can T2 read the flag that T1 just updated? |
| **Ordering** | Is one operation guaranteed to appear before another when observed? | Is the data published before the ready flag? |
| **Atomicity** | Is the operation observed as an indivisible unit without tearing? | Do two threads incrementing the same counter lose an update? |

An operation can be atomic without establishing sufficient ordering for other data. An operation can be ordered yet non-atomic if multiple threads update concurrently. Visibility also does not automatically entail the desired order across multiple memory locations.

### 6.1. Atomicity

An atomic operation is observed as a single unit under the contract: other threads do not see a torn intermediate state of that operation itself. With an atomic read-modify-write, reading and updating are performed as one coordinated operation under the chosen semantics.

Atomicity does not automatically mean:

- All other operations in the program are also atomic.
- Writes to other locations are ordered as desired.
- Every thread immediately sees related data.
- A sequence of multiple operations becomes a transaction.

## 7. Ordering Within One Thread vs. Ordering Across Threads

Within a single thread, the runtime normally must preserve dependencies and observable behavior per execution semantics. But when multiple threads exist, each thread has its own order; a rule is needed to determine how their operations relate to one another.

~~~mermaid
flowchart LR
    subgraph T1[Thread 1]
        A[A1] --> B[A2] --> C[A3]
    end
    subgraph T2[Thread 2]
        D[B1] --> E[B2] --> F[B3]
    end
    C -. Only exists if synchronized .-> D
~~~

Internal ordering inside T1 and T2 does not automatically create an ordering between T1 and T2. An inter-thread relationship must be established through synchronization or a mechanism recognized by the memory model.

### 7.1. Program Order Is Not Enough to Synchronize

Suppose T1 executes:

~~~text
data = 42
ready = true
~~~

T2 executes:

~~~text
if ready:
    use(data)
~~~

If `data` and `ready` are ordinary memory accesses without appropriate synchronization, T2 is not necessarily guaranteed that seeing `ready` as `true` means seeing `data` equal to 42. The compiler or CPU may allow observed results contrary to the author's assumption, depending on the memory model.

To use `ready` as a data publication signal, you need release/acquire, a lock, message passing, or an equivalent synchronization primitive.

## 8. Happens-Before and Synchronization Relationships

**Happens-before** is a logical ordering relationship recognized by the memory model. If operation A happens-before operation B, the system must ensure B observes the effects of A according to the corresponding rules.

This relationship is typically formed from:

- Guaranteed ordering within the same thread.
- A release synchronization operation paired with a corresponding acquire.
- Unlock and lock on the same locking mechanism per contract.
- Sending/receiving messages with synchronization semantics.
- Joining/waiting on the completion of a thread or task.
- Barriers or other synchronization primitives.

~~~mermaid
flowchart TD
    A[T1: write data] --> B[T1: release / publish]
    B --> C[T2: acquire / observe]
    C --> D[T2: read data]
    A -. Happens-before via synchronization .-> D
~~~

The diagram illustrates a data publication relationship. Exact details depend on the API: release and acquire must link according to the rules of the primitive or the same synchronization variable; merely using two keywords in arbitrary places does not automatically establish happens-before.

### 8.1. Sequenced-Before and Synchronizes-With

Some memory models analyze relationships using these concepts:

- **Sequenced-before:** ordering relationship within the same thread per program semantics.
- **Synchronizes-with:** relationship between synchronization operations in different threads.
- **Happens-before:** relationship derived from appropriate ordering and synchronization relationships, usually transitive.

Terminology may vary across platforms, but the common idea is that explicit synchronization evidence is required to establish cross-thread order.

### 8.2. Happens-Before Is Not Wall-Clock Time

Happens-before does not necessarily mean operation A occurred earlier on a wall clock. It describes a logical relationship a program may rely on. Two operations may have no happens-before relationship in either direction; in that case they are generally considered concurrent or unordered under the model in question.

## 9. Data Races and Unguaranteed Behavior

A **data race** usually refers to a situation where multiple threads access the same memory location, at least one access is a write, and the accesses are not coordinated per the synchronization rules required by the memory model.

The consequence is not merely that a thread might read an old value. Depending on the environment, a data race can cause lost updates, inconsistent reads, or allow the compiler to optimize under the assumption that such races do not occur.

~~~mermaid
flowchart TD
    A[T1 writes shared variable] --> C[Same memory location]
    B[T2 reads/writes that variable] --> C
    C --> D{Valid synchronization?}
    D -->|No| E[Data race / lacks required guarantees]
    D -->|Yes| F[Evaluate per memory order]
~~~

Not all runtimes define data races with the exact same wording or consequences. Some models treat a data race as a severe error invalidating semantic guarantees; some APIs permit concurrent accesses but require atomics or specific rules.

### 9.1. Do Not Rely on Accidental Outcomes

A program can run correctly many times on one machine and still lack guarantees. Observed outcomes can change when:

- The compiler enables stronger optimizations.
- The JIT compiles a different hot path.
- The CPU or architecture changes.
- Core count or system load changes.
- Thread scheduling changes.
- An apparently harmless operation alters code layout or timing.

Repeated testing is no substitute for establishing proper synchronization.

## 10. Example: Store Buffering

This example illustrates why a write-then-read order within individual threads does not automatically guarantee cross-thread outcomes. Suppose `X` and `Y` are atomic variables, initially both 0, and operations use a weak memory order, such as relaxed in models that support it:

~~~text
Initially: X = 0, Y = 0

T1:                                  T2:
X.store(1, relaxed)                  Y.store(1, relaxed)
r1 = Y.load(relaxed)                 r2 = X.load(relaxed)
~~~

An outcome that can surprise newcomers is:

~~~text
r1 = 0
r2 = 0
~~~

Each thread performed its store before its load in program order, yet the stores may not yet be observed by the other thread when its load executes. A weak memory order does not establish a global order forcing one side to see the other's store.

Key points to remember:

- The example uses atomics to avoid confusion with data races on ordinary accesses.
- Atomicity of individual operations does not imply strong ordering across operations.
- Whether an outcome is permitted depends precisely on the memory model and primitives used.

Replacing them with a stronger synchronization mechanism can eliminate certain outcomes; do not reason solely from textual order.

## 11. Example: Publishing Data with Release/Acquire

A common pattern is one thread preparing data and then publishing readiness:

~~~text
T1:
    data = 42
    ready.store(true, RELEASE)

T2:
    if ready.load(ACQUIRE):
        use(data)
~~~

If the acquire reads the value published by the corresponding release under the atomic contract, the synchronization relationship can establish happens-before from operations before the release to operations after the acquire. Then T2 has a valid basis to read the data prepared prior to publishing.

~~~mermaid
sequenceDiagram
    participant T1 as Thread T1
    participant M as Variable ready
    participant T2 as Thread T2
    T1->>T1: Write data = 42
    T1->>M: store(true, release)
    T2->>M: load(acquire)
    M-->>T2: true
    T2->>T2: Read data
    Note over T1,T2: Release/acquire establishes publication relationship when acquire reads from matching release
~~~

This is a conceptual pattern. With real APIs, check the pairing conditions of release/acquire, atomicity of the flag, lifetime of `data`, and whether other writers/readers exist.

### 11.1. What Do Acquire and Release Do?

- **Release:** ensures operations before the publish point are appropriately ordered before the release operation per the memory model.
- **Acquire:** ensures operations after the acquire point cannot be observed as if they occurred before the acquire; if the acquire synchronizes with a matching release, it receives the publication effects.

Acquire/release does not necessarily create a global order for all atomic operations in the system. It primarily establishes the necessary relationship between publisher and receiver.

## 12. Sequential Consistency and Weaker Memory Orders

Some atomic APIs offer multiple ordering levels. Exact names and details depend on the platform, yet common concepts include:

| Level / Concept | General Guarantee | Trade-off |
|---|---|---|
| **Relaxed** | Guarantees atomicity for operations on the atomic variable per contract, without creating strong cross-thread ordering for other data | May grant optimizer/CPU greater freedom |
| **Acquire** | Places ordering constraints on the read and subsequent operations | Must pair with a suitable publish mechanism |
| **Release** | Places ordering constraints on the write and preceding operations | Does not automatically ensure every reader has observed it |
| **Acquire-release** | Combines both directions for a suitable operation, often used in read-modify-write | Carries costs and semantics that must be clearly understood |
| **Sequentially consistent (SC)** | Establishes a total order for SC operations, consistent with specified program order | Easier to reason about, but may restrict more optimizations |

Not every runtime provides the same list of memory orders or the same API. Some environments only provide higher-level synchronization primitives such as mutexes, channels, events, or task joins.

### 12.1. Sequential Consistency

Sequential consistency is generally understood as allowing relevant operations to be viewed as appearing in a single global total order while preserving program-order constraints of each thread per the contract.

This model is easier to reason about because a reader can find a valid sequential order explaining the outcome. Still, SC does not turn a sequence of multiple variables into a transaction and does not replace application invariants.

### 12.2. Choosing a Memory Order

Without clear measurement and proof justifying a weak ordering, higher-level synchronization primitives or stronger ordering levels are usually easier to verify. Prematurely optimizing memory orders can make code hard to understand and create rare, hard-to-reproduce bugs.

## 13. Memory Barriers and Fences

A **memory barrier/fence** is a primitive placing ordering constraints on memory operations. It can restrict the compiler or CPU from moving certain operations across a specific point per the contract.

Conceptual forms:

- **Compiler barrier:** constrains the compiler's optimizer; by itself it may not emit a hardware fence instruction.
- **CPU / hardware fence:** instructs the CPU to enforce specific memory ordering rules.
- **Combined memory fence / API:** primitive defined to constrain both the compiler and hardware under runtime semantics.

~~~mermaid
flowchart TD
    A[Operations before fence] --> B[Memory fence]
    B --> C[Operations after fence]
    B -. Ordering constraint per fence type .-> D[Compiler / CPU]
~~~

### 13.1. A Fence Does Not Immediately Write All Data to RAM

A fence primarily establishes ordering/observation relationships per the memory model. It does not necessarily:

- Clear all caches.
- Force all data straight to DRAM chips.
- Wait for all I/O devices to finish.
- Turn a sequence of operations into a transaction.
- Fix a data race if operations lack an appropriate synchronization protocol.

### 13.2. Compiler Barrier vs. Hardware Fence

A compiler barrier can stop the compiler from moving operations across a boundary, but if the CPU still allows weaker observation orders, a hardware primitive or combined API is needed.

Conversely, an emitted hardware fence instruction that is not properly declared to the compiler may fail to stop the optimizer from rearranging code before instruction generation. Therefore, use official runtime or platform atomic/synchronization APIs rather than cobbling instructions together arbitrarily.

## 14. Cache Coherence and Memory Consistency

Two concepts frequently confused:

- **Cache coherence:** rules coordinating cached copies of the same memory location so cores do not retain arbitrarily conflicting values under the coherence contract.
- **Memory consistency / model:** rules governing the observable order among multiple operations, potentially across multiple memory locations.

A cache-coherent system can still allow operations on two different locations to be observed in an order different from source code order if the memory model permits it.

### 14.1. Two-Location Example

T1 writes X then Y. T2 reads Y then X. Per-location coherence can ensure threads agree on a consistent relationship for X and for Y individually, without necessarily establishing a cross-location order guaranteeing everyone sees X before Y.

To publish data across multiple locations, synchronization/memory ordering recognized by the memory model is needed.

### 14.2. You Cannot Deduce Ordering Just Because Caches Are Coherent

Cache coherence solves part of the problem of transferring data between cores. It does not replace release/acquire, locks, fences, or other rules a program needs to establish happens-before.

## 15. Locks and High-Level Synchronization Primitives

You do not always need to use atomics and fences directly. High-level primitives typically encapsulate ordering:

| Primitive | Common Role | What to Confirm |
|---|---|---|
| **Mutex / lock** | Protects a shared data region | Do unlock/lock create synchronization per the contract? |
| **Semaphore** | Coordinates access rights or resource counts | What visibility do semaphore acquire/release guarantee? |
| **Condition / event** | Wakes threads when a condition changes | Is the condition checked under an appropriate lock? |
| **Channel / message queue** | Transfers data and hands off ownership across tasks | How do send/receive copy, transfer ownership, and create ordering? |
| **Thread / task join** | Waits for an execution unit to finish | Are writes before termination observable after join? |
| **Barrier** | Waits for a group of threads to reach the same synchronization point | How are operations before/after the barrier ordered? |

APIs can vary in semantics. Read the specific contract, and prefer primitives with clear semantics over building protocols out of unsynchronized flag variables.

## 16. Observable Side Effects and Optimization Limits

An optimizer cannot just glance at two lines of code and conclude they are always independent. It must consider side effects and observations protected by the contract.

For instance, the following operations can impose constraints:

- Writing/reading a device or I/O port.
- Calling a synchronization API.
- Accessing a volatile-like memory region per platform semantics.
- Atomic operations.
- Calling a function with non-eliminable side effects.
- Executing an operation that can raise an exception/fault with observable ordering.

### 16.1. Volatile-Like Access Is Not Always Thread Synchronization

Some environments have a volatile attribute to require reads/writes to execute with special semantics, such as for memory-mapped I/O or preventing access elimination. Yet volatile is not automatically equivalent to an atomic operation, mutex, or release/acquire.

Do not use a volatile keyword/attribute instead of multithreaded synchronization primitives unless runtime documentation explicitly states it provides the exact required guarantees.

### 16.2. I/O and Devices Have Their Own Contracts

Operations with devices, DMA, or hardware-shared memory may need specialized barriers, cache maintenance, or driver synchronization APIs. An ordinary CPU memory fence does not necessarily satisfy all device synchronization requirements.

When working with I/O, distinguish:

- The order in which the CPU reads/writes memory.
- The order in which commands are sent to the device.
- When the device finishes the operation.
- When completion is reported to the runtime.

## 17. Common False Assumptions

| Assumption | Proper Understanding |
|---|---|
| The CPU always executes instructions strictly in source order. | CPUs can execute internally out of order; the memory model defines observable outcomes. |
| The compiler only reorders when there is one thread. | Compiler/JIT optimizations must also account for concurrency semantics and synchronization. |
| If it runs correctly on the current machine, the code is safe. | Different hardware and compilers can produce different outcomes within memory model bounds. |
| Atomic means all operations are ordered. | Atomicity does not mean strong ordering across locations. |
| Cache coherence guarantees every thread sees all writes in source order. | Per-location coherence does not automatically establish cross-location order. |
| Reading a true flag means other data is definitely ready. | Release/acquire or an equivalent synchronization primitive is required. |
| Writing a flag variable once is enough to synchronize. | Atomicity, ordering, and the memory model of the accesses must be checked. |
| A fence always clears caches and pushes data to RAM. | Fences impose ordering constraints; they do not necessarily flush all caches or complete I/O. |
| Compiler barriers and CPU fences are the same. | They constrain different layers; a combined API may be needed. |
| Volatile can always replace a mutex. | Volatile-like semantics usually do not provide full atomicity and happens-before. |
| Happens-before is wall-clock time order. | It is a logical relationship recognized by the memory model. |
| Adding more fences will always make a program safe. | Misplaced fences or missing synchronization protocols still fail to fix races and invariants. |

## 18. How to Analyze a Concurrent Code Snippet

When seeing two threads access data concurrently, analyze in order:

1. List the memory locations being read/written.
2. Classify operations as ordinary, atomic, volatile-like, or I/O.
3. Determine whether there is at least one write on a shared location.
4. Identify synchronization primitives and their exact semantics.
5. Construct sequenced-before, synchronizes-with, and happens-before relationships if present.
6. Enumerate read outcomes permitted by the memory model.
7. Check what assumptions the compiler/JIT might optimize under.
8. Check which weak CPU/architectural orderings apply.
9. If a necessary relationship is missing, fix the protocol using locks, atomic ordering, or message passing.

### 18.1. Supporting Tools

- **Thread sanitizer / race detector:** finds certain unsynchronized data accesses in executed workloads.
- **Stress tests:** vary schedules, thread counts, and load to uncover rare bugs.
- **Model checker / litmus tests:** check the set of allowed outcomes under a defined memory model.
- **Disassembly / compiler output:** inspect how the compiler transformed code.
- **Profiler / tracing:** identify costs of locks, fences, cache misses, or contention.
- **Architecture documentation:** verify memory orderings guaranteed by hardware.

No single tool proves all interleavings are safe. A race detector can miss unexecuted paths; running tests repeatedly does not prove ordering; reading disassembly of one build does not guarantee other builds stay identical.

## 19. Practical Scenario: Publishing a Data Structure

One thread creates a configuration structure and notifies another worker that the configuration is ready.

~~~text
T1:
    config.host = service.internal
    config.port = 8080
    ready = true

T2:
    if ready:
        connect(config.host, config.port)
~~~

If `ready` and the `config` fields are ordinary unsynchronized accesses, the program may lack any guarantee that the worker reads the full configuration after seeing `ready`. Depending on the memory model, the compiler/CPU may permit observation orders contrary to the author's intent.

### 19.1. Designing with Release/Acquire

~~~text
T1:
    config.host = service.internal
    config.port = 8080
    ready.store(true, RELEASE)

T2:
    if ready.load(ACQUIRE):
        connect(config.host, config.port)
~~~

If the acquire reads the corresponding published value, release/acquire establishes a publication relationship per contract. Data written before the release can be read safely after the acquire if there are no competing writers and `config`'s lifetime is guaranteed.

### 19.2. Designing with Locks

~~~text
T1:
    lock(mutex)
    update(config)
    ready = true
    unlock(mutex)

T2:
    lock(mutex)
    if ready:
        copy(config)
    unlock(mutex)
~~~

Locks can simplify reasoning when multiple fields must be read as a consistent state. Keep the same locking protocol across all related read/write paths.

### 19.3. Things That Must Still Be Checked

- Is the `config` structure modified after publication?
- Does the worker hold a reference throughout usage?
- Can `config` be destroyed or replaced concurrently?
- Can `ready` be reset and re-published?
- Can multiple writers compete?
- Is an immutable snapshot or versioning needed instead of in-place mutation?

## 20. Practice Exercises

### Exercise 1 — Distinguish Ordering Layers

A code snippet performs two independent computations and then logs the result. State:

1. The order in source code.
2. Transformations the compiler/JIT might perform.
3. Why the CPU might execute the two computations out of order.
4. Which conditions force observation order to be preserved?

### Exercise 2 — Store Buffering

Given `X = 0`, `Y = 0` and two threads executing:

~~~text
T1: X.store(1, relaxed); r1 = Y.load(relaxed)
T2: Y.store(1, relaxed); r2 = X.load(relaxed)
~~~

Explain why `r1 = 0` and `r2 = 0` can occur in a relaxed atomic model permitting store buffering. State what changes if stronger ordering is used under a specific memory model.

### Exercise 3 — Publishing Data

One thread writes a payload and sets a `ready` flag; another thread reads `ready` and the payload. Identify the conditions for release/acquire to establish happens-before. Why is using an ordinary flag variable insufficient?

### Exercise 4 — Atomicity and Ordering

A counter is updated with atomic increment. Explain:

- Why atomic increment prevents lost updates per contract?
- Why that does not automatically order other data written at another location?
- When is release/acquire needed instead of relaxed?

### Exercise 5 — Coherence and Consistency

Two threads write two locations X/Y and cross-read them. Explain why per-location cache coherence does not automatically guarantee cross-location order. Propose primitives needed to publish data.

### Exercise 6 — Fences and Compiler Barriers

A team adds a CPU fence, yet the optimizer still moves operations at the compiler level. Explain why this can happen and why runtime/platform-supported memory-ordering APIs should be used.

### Exercise 7 — Evaluating a Data Race

Two threads both read/write an ordinary variable without locks or atomics. Explain why this is a data race risk under common models, and list what must be known about the memory model before concluding the exact consequences.

## 21. Design and Memory Ordering Investigation Checklist

When designing or investigating a multithreaded program, ask:

1. **Which layer's ordering is being examined?** Source code, compiler/JIT, CPU execution, or inter-thread visibility?
2. **Are there data/address/memory dependencies?** Are two operations truly independent?
3. **What behavior counts as observable?** What contracts apply to I/O, exceptions, atomics, synchronization, and devices?
4. **Which memory model applies?** What guarantees do the runtime, synchronization API, and architecture provide?
5. **Are accesses atomic?** Is atomicity being confused with ordering?
6. **Is there a data race?** Which locations are accessed by multiple threads and are there any writers?
7. **What establishes happens-before?** Locks, release/acquire, message passing, joins, or barriers?
8. **Is global ordering required?** Or only publication/consumption along a specific relationship?
9. **Which layer does the fence belong to?** Compiler barrier, CPU fence, or combined API?
10. **Is cache coherence being mistaken for consistency?**
11. **Is volatile-like access being misused?** Does it actually provide the required synchronization?
12. **How are outcomes verified?** Litmus tests, race detectors, stress tests, disassembly, and architecture documentation?
13. **Is synchronization cost measured?** How do fences, lock contention, and cache traffic impact performance?
14. **Is the protocol easy to reason about?** Could it be replaced with a clearer mutex, immutable snapshot, or message passing?

Optimizers and CPUs can alter operation order to boost performance, but only within the bounds of the execution contract. In concurrent programs, what matters is explicitly establishing **visibility, ordering, atomicity, and happens-before** rather than relying on line order or accidental behavior of one processor. By properly distinguishing compiler/JIT reordering, CPU out-of-order execution, and the memory model, we can write and analyze software safely across different runtimes, operating systems, and architectures.
