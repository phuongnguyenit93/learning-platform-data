# Shared Memory and Write Visibility Across Execution Units

In a program with multiple threads or multiple execution units, components may access the same memory region simultaneously. One unit writes data, and another unit reads that data. However, the fact that a write instruction has executed in one place does not mean every other unit will observe it immediately, or will observe writes in the exact order shown in the source code.

A **memory model** describes the rules that the runtime, compiler, CPU, and operating system must follow when multiple execution units access memory concurrently. It helps answer questions such as: which operations are atomic, when a write becomes visible elsewhere, which read/write orderings are permitted, and which synchronization mechanisms establish ordering relationships between operations.

In the **RUNTIME_FUNDAMENTALS** module, this topic covers the runtime of programs and software in general, independent of any specific programming language. Examples use the concepts of thread, shared memory, and atomic operation in a general sense; exact rules must follow the model of the runtime, synchronization API, and hardware architecture in use.

## 1. Multiple Execution Units Accessing Memory Concurrently

### 1.1. What Is an Execution Unit?

An **execution unit** is a component capable of making progress on work independently of other units. Depending on the system, it may be:

- A thread managed by the operating system.
- A worker thread in a thread pool.
- A task or coroutine scheduled by the runtime across threads.
- Another process mapping the same shared memory region.
- A processing unit or device capable of accessing memory via a platform mechanism.

Not every task has its own stack or runs concurrently on a dedicated core. Multiple tasks can alternate on the same thread; multiple threads can run in parallel on different cores.

### 1.2. Shared Memory

**Shared memory** is a data region that multiple execution units can access through a sharing mechanism. Within the same process, threads typically see the same address space and can access common objects. Across processes, the operating system can map the same physical region into multiple address spaces.

~~~text
Thread A ─────┐
              │ read / write
Thread B ─────┼────────► [ Shared data region ]
              │
Thread C ─────┘
~~~

Shared memory enables direct data exchange and avoids certain message-copying costs. However, when multiple units access it concurrently, the system must control updates, operation ordering, and data lifetime.

### 1.3. Shared Memory Does Not Mean Everything Is Shared

Within a process, each thread typically has its own stack and its own execution state, whereas the heap, code region, and global objects may be shared. A runtime may also provide **thread-local storage** so that each thread has its own private instance of a variable.

Across processes, address spaces are normally isolated. Two processes only access data concurrently when the operating system or an IPC mechanism sets up a shared region, a mapped file, or a common resource.

Therefore, you must clearly identify **which region is shared, who has access permissions, and within what scope** before analyzing visibility.

## 2. Write Visibility

### 2.1. One Write in A and One Read in B

Suppose two threads access a shared variable:

~~~text
Thread A                         Thread B
--------                         --------
shared_value = 42
                                 value = shared_value
~~~

We want to know what value Thread B will read. If the two operations are ordered by an appropriate synchronization mechanism, the runtime can guarantee that B observes A's write according to that rule. Without a synchronization relationship, the result may depend on the memory model and how the program is compiled and executed.

### 2.2. Visibility Is Not an Instant On/Off Switch

Saying a write is "visible" means another execution unit is permitted to observe the new value under the rules of the memory model. It does not necessarily mean the data has already been written straight down to physical RAM.

The value may still reside in a cache, store buffer, or another layer of the memory subsystem. Hardware and cache protocols coordinate so that cores observe data according to specific rules. The memory model defines which observations a program is allowed to rely on.

Therefore, we must distinguish:

- **Visibility:** a write can be observed by another execution unit.
- **Ordering:** the relative order in which operations are permitted to be observed.
- **Atomicity:** whether an operation is observed as an indivisible unit.
- **Consistency:** the overall set of rules governing memory observations permitted by the system.

An operation can be atomic without establishing sufficient ordering to publish other related data.

### 2.3. Why Might Another Unit Not See the New Value Yet?

Possible causes include:

- The two units are not actually accessing the same memory region or the same version of the data.
- There is no synchronization relationship requiring the write to be observed before the read.
- The compiler optimized or reordered operations within the bounds of the memory model.
- The CPU executed or completed memory operations in an order different from source order.
- A unit is reading a stale copy held in a register or cache under hardware rules.
- Data is shared across processes or devices without a suitable synchronization mechanism.

You should not infer visibility merely from the fact that one thread has executed past a write statement. You need to know which synchronization mechanism connects the write and the read.

## 3. Why Can Source Order Differ from Observed Order?

### 3.1. The Compiler Can Optimize

A compiler can change the order or execution method of operations when doing so does not alter the behavior guaranteed by the program's memory model.

For example, if two variables are used only within a single thread and have no relevant synchronization constraints, the compiler may reorder writes to improve performance. If a program uses ordinary variables to coordinate across threads without synchronization, it may end up relying on an order that the compiler has no obligation to preserve.

### 3.2. The CPU and Memory Subsystem Can Also Reorder Operations

Modern CPUs can execute multiple operations in parallel, using store buffers, load queues, caches, and out-of-order execution techniques. Hardware must still obey its architectural model, but that model may allow certain reads to observe operations in an order different from source order.

~~~text
Source code on Thread A:
  write X = 1
  write Y = 1

Another Thread B reads:
  read Y
  read X

Without synchronization, do not assume
every unit always observes X before Y.
~~~

The example above only illustrates the ordering problem. Whether a given outcome is actually permitted depends on the memory model of the runtime and the CPU.

### 3.3. Optimizations Are Not Arbitrary Behavior

Compilers and CPUs are not allowed to arbitrarily break every program. They must adhere to the contract of the language/runtime and the architecture. Problems arise when a program uses unsynchronized operations while assuming an ordering or visibility guarantee that the contract does not provide.

The memory model is the shared contract so that both the programmer and the execution system know which optimizations and observations are permitted.

## 4. Cache Coherence and Memory Consistency

### 4.1. What Does Cache Coherence Solve?

On a multi-core system, each core may hold a copy of a cache line. When one core writes data, the cache coherence protocol coordinates so that related copies do not continue to be used as independent conflicting copies under the coherence rules.

Conceptually, coherence helps cores maintain a consistent order for writes to the same location or cache line according to the architecture's model.

### 4.2. Coherence Does Not Automatically Solve Every Ordering Problem

Cache coherence is generally understood as consistency per location or per coherence unit. It does not automatically guarantee a desired ordering across different variables.

For example, if Thread A writes X and then Y, Thread B might need to see both writes in a specific ordering relationship. Cache coherence maintaining the write order of X and of Y separately is not necessarily enough to establish an ordering between X and Y.

A **memory consistency model** describes more broadly which read/write orderings may be observed across memory locations. Synchronization mechanisms such as locks, atomic operations, and fences help a program establish the required ordering.

### 4.3. Comparison

| Concept | Question Addressed |
|---|---|
| Cache coherence | How do cores coordinate when concurrently accessing and writing to the same location/cache line? |
| Memory consistency | In what order can a unit observe read/write operations across multiple locations? |
| Synchronization | How does a program establish ordering relationships and coordinate across units? |

Coherence is one part of the memory foundation, while consistency is the broader contract over observation order. Program-level synchronization uses those rules to guarantee the desired behavior.

## 5. Memory Models and Key Guarantees

### 5.1. A Memory Model Is a Contract

A memory model describes what a program can rely on when multiple execution units are present. Properties commonly of interest include:

- **Atomicity:** whether an operation is performed as an indivisible unit with respect to supported observations.
- **Visibility:** when written data can be observed by other units.
- **Ordering:** which operations must be observed before or after other operations.
- **Synchronization:** which operations establish coordination relationships between units.
- **Data race rules:** program behavior when unsynchronized conflicting accesses occur.

A memory model does not necessarily mandate that every read sees the latest write by wall-clock time. It defines a set of rules precise enough to determine which behaviors are valid.

### 5.2. Sequential Consistency

**Sequential consistency** is a model in which the execution result can be explained as if all relevant atomic memory operations occurred in a single global total order, while the operation order of each individual unit is preserved within that global order.

This model is easy to reason about because you can imagine a single shared sequential sequence of operations. However, providing such a strong guarantee may restrict certain optimizations or require higher synchronization overhead.

### 5.3. Relaxed or Weak Memory Ordering

Some models permit more observation orders so that CPUs and compilers can optimize performance. They typically provide specific synchronization operations so that a program can request stronger ordering at the points where it is needed.

Under a weak model, simply writing variable A and then variable B in one thread is not necessarily sufficient for another thread to observe A before B. The program must use appropriate synchronization if that ordering matters.

### 5.4. There Is No Single Memory Model for Every Platform

There may be:

- A memory model at the language or runtime level.
- A memory model of the ISA/CPU.
- Synchronization rules of the operating system.
- Rules of a memory-sharing or device API.

A higher-level model generally must ensure it does not introduce behavior that contradicts the underlying platform. When using shared memory through a specialized API, you must check the contract of that API itself.

## 6. Data Races and Race Conditions

### 6.1. Data Race

A **data race** generally refers to a situation where multiple execution units access the same memory location concurrently or potentially overlapping, where at least one access is a write and the accesses are not synchronized according to the rules of the memory model.

Example:

~~~text
Thread A                         Thread B
--------                         --------
shared_count = shared_count + 1
                                 shared_count = shared_count + 1
~~~

If the increment is non-atomic and unguarded by a lock, two threads can read the same old value and overwrite each other's result. This is a type of race that can cause lost updates.

In some memory models, a data race on ordinary data causes program behavior to lose its guarantees or enter an erroneous state as defined by the model. You should not generalize a specific rule of one language to every runtime.

### 6.2. Race Condition Is Broader Than Data Race

A **race condition** is a logic error in which the outcome depends on the order or timing of events. It can exist even when every memory access is properly synchronized.

For example, two workers both check that an account has sufficient credit limit and then execute two transactions one after another. Even if each individual step holds a lock, if the entire check-then-update sequence is not protected as a single logical operation, both transactions can still pass the check. This is a business-logic race condition.

### 6.3. Distinguishing the Two

| Concept | Focus | Can It Occur When Memory Accesses Are Synchronized? |
|---|---|---|
| Data race | Conflicting accesses to the same location lacking required synchronization | By definition, requires unsynchronized accesses |
| Race condition | Outcome depends on the order/timing of events | Yes |

Fixing a data race typically requires atomics or synchronization. Fixing a race condition also requires reviewing logical operation boundaries, invariants, and business-logic ordering.

## 7. Synchronization Creates Ordering Relationships

### 7.1. Mutex or Lock

A mutex allows one execution unit to hold entry to a critical section at a time. When one thread updates data under a lock and releases the lock, another thread acquiring the same lock can rely on the primitive's synchronization guarantee to observe the updates per the contract.

~~~text
Thread A                         Thread B
--------                         --------
lock(M)
shared_value = 42
unlock(M)
                                 lock(M)
                                 value = shared_value
                                 unlock(M)
~~~

For this guarantee to hold, both sides must use the exact same synchronization mechanism and access the data according to the rules. If one side bypasses the lock, or uses a different lock that does not protect the same state, the intended synchronization relationship may not exist.

### 7.2. Happens-Before

**Happens-before** is a logical ordering relationship between operations. If operation A happens-before operation B, the memory model guarantees that B cannot be observed as if it occurred before A under the relevant rules.

This relationship can be established by:

- Program order within the same execution unit, according to the model's rules.
- Releasing and acquiring the same mutex.
- An atomic write with release semantics and a corresponding atomic read with acquire semantics.
- A barrier or other synchronization mechanism defined by the runtime/OS.
- Certain message send/receive operations with a synchronization contract.

~~~text
Thread A:
  write data
      │
      ▼
  release synchronization operation
      │
      ║ synchronization relationship
      ▼
Thread B:
  acquire synchronization operation
      │
      ▼
  read data

The data write has a happens-before relationship with the read
under the conditions of the synchronization primitive.
~~~

Happens-before is a more important reasoning tool than guessing when data travels through caches. If a program establishes this relationship properly, the runtime and CPU must uphold the corresponding guarantees.

### 7.3. Release and Acquire

A **release** operation generally publishes the memory operations before it according to the ordering defined by the memory model. A corresponding **acquire** operation prevents operations after it from being observed as if they occurred before that synchronization point.

When an acquire reads a value published by an appropriate release, they can establish a synchronizes-with relationship; consequently, operations before the release happens-before operations after the acquire.

The exact linking conditions depend on the API and memory model. Simply using an operation named acquire/release without satisfying the pairing conditions does not automatically establish a relationship for all data.

### 7.4. Barrier

A barrier coordinates multiple execution units at a boundary. Each unit arrives at the barrier and waits for the other required units to arrive; once the convergence condition is met, they can proceed to the next phase.

~~~text
Phase 1:
Worker A ── compute part A ──┐
Worker B ── compute part B ──┼──► Barrier
Worker C ── compute part C ──┘
                                 │
                                 ▼
Phase 2:
Workers read Phase 1 results
~~~

Barriers generally fit phased computations well. They do not automatically resolve unrelated accesses outside the barrier's guarantee scope; all participants must adhere to the contract and join the proper barrier.

## 8. Atomic Operations and Memory Ordering

### 8.1. Atomicity

An **atomic operation** is observed as a single unit according to the primitive's guarantee. Other units do not see a torn intermediate state of that operation.

For example, an atomic increment can guarantee each increment is counted exactly once even when multiple threads execute it concurrently. However, **atomicity of one variable does not automatically synchronize every other related variable**.

### 8.2. Common Ordering Levels

An atomic API may offer ordering levels such as:

| Conceptual Level | Primary Guarantee | When Needed |
|---|---|---|
| **Relaxed** | Guarantees atomicity of the operation itself; creates no strong ordering for other data | Independent counters or statistics not used to publish other data |
| **Acquire** | Establishes ordering constraints for operations after the acquire point | Reading state published by another party |
| **Release** | Establishes ordering constraints for operations before the release point | Publishing prepared data |
| **Acquire-release** | Combines both directions above for a suitable read-modify-write operation | Synchronization structures needing both reception and publication |
| **Sequentially consistent** | Adds a consistent global total order for seq-cst operations per the model | When simpler reasoning and strong ordering are needed |

Names and available ordering sets vary across APIs. Do not choose a weaker ordering simply because it is faster without proving the algorithm remains correct.

### 8.3. Atomic Increment Does Not Protect Multi-Variable Invariants

Suppose a program has two variables:

~~~text
balance
transaction_count
~~~

If each variable is updated individually with atomics, another thread can still observe an intermediate state between the two updates. If an invariant requires both to change as one logical transaction, you need a mechanism protecting the entire operation or a suitable data design.

An atomic protects the specified operation; it does not automatically turn multiple operations into a single transaction.

### 8.4. Compare-and-Swap

**Compare-and-swap (CAS)** is an atomic operation that compares the current value with an expected value; if they match, it replaces it with the desired value, otherwise it reports failure and may return the observed current value.

~~~text
CAS(location, expected, desired):
  if location == expected:
      location = desired
      return success
  else:
      return failure and current value
~~~

CAS is the foundation for many lock-free data structures. However, the algorithm must still handle retries, the ABA problem, node lifetime, and ordering of published data.

## 9. Example: Publishing Data Between Two Threads

### 9.1. Desired Sequence

Thread A initializes a data structure and then notifies Thread B that the data is ready:

~~~text
Thread A                         Thread B
--------                         --------
shared_data.field = 123
ready = true
                                 if ready:
                                   read shared_data.field
~~~

The intent is for Thread B to read the structure only after A completes initialization. If `ready` and `shared_data` are ordinary unsynchronized data, the program has no general guarantee that B observes the new `ready` along with the initialized contents.

### 9.2. Using Release/Acquire

A conceptual arrangement:

~~~text
Thread A:
  shared_data.field = 123
  atomic_store_release(ready, true)

Thread B:
  if atomic_load_acquire(ready) == true:
      value = shared_data.field
~~~

If the acquire reads the value published by the corresponding release, writing `field` before the release happens-before reading `field` after the acquire. That allows B to observe the initialized data under the model's contract.

The example assumes `shared_data` is not modified concurrently after publication. If A continues writing or multiple threads update `field`, additional synchronization rules are required.

### 9.3. Why a Relaxed Atomic Flag Alone May Not Be Enough

If the flag is only read/written using relaxed atomic operations, the flag itself will not tear or lose atomicity. However, relaxed does not establish the ordering relationship needed for operations on `shared_data`. Thread B might observe the new flag without an acquire/release guarantee that the previously initialized contents were published in the required order.

This is the difference between **atomicity of the flag** and **visibility/ordering of the data published by the flag**.

## 10. Example of Observation Order: Store Buffering

A common thought experiment uses two variables initially set to zero:

~~~text
Thread A                         Thread B
--------                         --------
X = 1                            Y = 1
r1 = Y                           r2 = X
~~~

If both threads use ordinary reads/writes without synchronization, some weak memory models permit both `r1` and `r2` to read zero. Each thread wrote its own variable before reading the other variable in source code, yet the write might not be observed by the other thread before its read.

Under a stronger model or synchronization mechanism, the allowed outcomes may differ. This example illustrates why you cannot deduce a global observation order merely by looking at the statement order of each code snippet.

This is a conceptual litmus test. Whether a specific outcome is valid depends on the memory model, operation types, and platform.

## 11. Memory Fences and Memory Barriers

### 11.1. Role

A **memory fence/barrier** is a mechanism that places ordering constraints on memory operations around a point in the program. It can prevent certain reads/writes from being moved across the fence boundary according to the rules of the architecture or API.

~~~text
Operations before fence
        │
        ▼
   Memory fence
        │
        ▼
Operations after fence
~~~

Fences are useful when building synchronization primitives or communicating with devices. However, a standalone fence does not necessarily establish a synchronization relationship with another thread. It usually needs to be paired with an atomic operation, lock, or protocol defined by the memory model.

### 11.2. A Fence Does Not Mean Flushing Every Cache

A common misconception is that a memory fence always writes the entire cache out to physical RAM. That is not the general meaning of a fence. A fence primarily enforces ordering under the model; cache coherence and the memory subsystem handle data maintenance according to the architecture.

Some operations for devices or non-cache-coherent memory may require separate cache clean/invalidate operations. Those are distinct mechanisms and must be used according to platform documentation.

### 11.3. Do Not Improvise Fences as a Substitute for Synchronization

Placing a fence in one thread without a corresponding protocol in another thread is usually insufficient to publish data. Use primitives with clear contracts and verify both the sending and receiving sides.

## 12. Volatile Does Not Replace Inter-Thread Synchronization

In some environments, the **volatile** qualifier or attribute instructs the compiler not to eliminate or merge certain accesses and may carry special meaning for memory-mapped I/O. However, its exact semantics depend on the language, compiler, and platform.

Do not assume volatile:

- Makes operations atomic.
- Creates a mutex or mutual exclusion.
- Establishes a happens-before relationship.
- Guarantees ordering among all ordinary variables.
- Makes concurrent updates from multiple threads safe.

For inter-thread communication, use atomics or synchronization primitives supported by the memory model. For devices or MMIO, use the platform's dedicated I/O memory APIs and rules.

## 13. Sharing Memory Across Processes

### 13.1. Shared Mapping

Two processes normally have separate address spaces. The operating system can map the same physical region or the same backing object into both address spaces:

~~~text
Process A address space           Process B address space
┌──────────────────────┐          ┌──────────────────────┐
│ Virtual address A    │          │ Virtual address B    │
│        │             │          │        │             │
└────────┼─────────────┘          └────────┼─────────────┘
         │                                │
         └──────────────┬─────────────────┘
                        ▼
               Shared physical region
~~~

Two processes may map the shared region at different virtual addresses. Therefore, you should not pass a virtual pointer directly from one process to another unless there is a translation rule or the region is mapped at the same address. Relative offsets or handles/IDs are typically preferred.

### 13.2. Inter-Process Synchronization Primitives Are Required

A mutex operating only in a single process's private memory does not automatically coordinate with another process. Shared memory across processes requires primitives designed for process-shared synchronization, semaphores, futexes, or an appropriate IPC protocol.

Beyond visibility, you must also handle:

- A process crashing while holding a lock.
- Initialization and teardown of shared synchronization structures.
- Architecture or ABI differences between participants.
- Data structure versioning and access permissions.
- Recoverability if one side stops mid-update.

### 13.3. Shared Memory vs. Message Passing

| Communication Method | How It Works | Concerns to Manage |
|---|---|---|
| Shared memory | Multiple parties access the same data region | Synchronization, ownership, visibility, and lifetime |
| Message passing | Messages sent via queue/channel/IPC | Message ordering, payload copying/ownership, send/receive errors |

Message passing can reduce the need to share mutable state directly, but it still requires ordering and message lifetime rules. A system may combine both approaches.

## 14. False Sharing and Performance Cost

Two threads can write to two different variables that happen to reside in the same cache line. The coherence protocol must bounce ownership of the cache line back and forth between cores, degrading performance. This phenomenon is called **false sharing**.

~~~text
One cache line
┌─────────────────────┬─────────────────────┐
│ Thread A's counter  │ Thread B's counter  │
└─────────────────────┴─────────────────────┘
       ▲                       ▲
       │                       │
     Core A                  Core B

Two logically independent variables on the same cache line.
~~~

False sharing is usually not a data race if the two threads access distinct locations with no overlapping aliases. It is primarily a performance problem caused by coherence traffic.

Ways to mitigate it include:

- Placing independently updated data on separate cache lines when backed by measurements.
- Grouping data owned by a single thread into the same region.
- Reducing the frequency of updates to shared variables.
- Using local counters and aggregating in batches.

Padding can reduce false sharing but increases memory footprint. Apply it only when a profiler or benchmark confirms this is the bottleneck.

## 15. Workflow for Designing Shared Memory Access

When multiple execution units access a memory region concurrently, work through these questions in order:

1. **Who owns the data?** Identify owners, readers, and writers.
2. **Which region is actually shared?** Distinguish global data, thread-local data, shared mappings, and data passed solely via messages.
3. **Are there conflicting accesses?** Locate fields read/written concurrently by multiple parties.
4. **Which invariants must hold?** Must one variable or multiple variables be updated as a single logical unit?
5. **Which synchronization mechanism fits?** Mutex, atomic, barrier, message passing, or immutable data.
6. **What ordering relationships are needed?** Identify publication points, consumption points, and happens-before edges.
7. **How is lifetime protected?** Ensure data is not reclaimed while readers or writers still use it.
8. **Has performance been measured?** Check lock contention, cache misses, false sharing, and latency.

### 15.1. Architectural Choices

| Design | Advantage | Trade-off |
|---|---|---|
| Single lock protecting the entire structure | Easy to reason about and preserves invariants | May reduce parallelism |
| Multiple locks per data region | Increases concurrency | Prone to deadlocks or complex lock ordering |
| Atomics for independent variables | Low overhead and clear for simple operations | Difficult to protect multi-variable invariants |
| Immutable data + version publication | Readers rarely need locks after acquiring a version | Requires lifetime management and reclaiming old versions |
| Message passing | Reduces sharing of mutable state | Incurs queue, copying, and message-handling overhead |
| Reader-writer lock | Multiple readers can access concurrently | Writers may starve; overhead can be significant |

There is no single best choice for every case. Pick the simplest mechanism that guarantees the invariants and meets practical performance requirements.

## 16. Diagnosing Visibility and Ordering Bugs

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Thread reads stale value | Missing synchronization or reading an un-updated copy under the contract | Check atomics/locks and happens-before relationships |
| Ready flag is set, but data is wrong | Using an atomic flag without release/acquire or publication protocol | Check ordering on both writer and reader sides |
| Counter loses updates | Non-atomic read-modify-write | Use atomic increment or a lock |
| Bug appears only on another CPU | Different architectural memory models/orderings | Check ordering assumptions and synchronization primitives |
| Works in debug build, fails when optimized | Compiler optimizes based on the memory model contract | Check for data races and use proper synchronization APIs |
| Performance drops as thread count grows | Lock contention, cache-line bouncing, or false sharing | Use a profiler and measure per-region access |
| Shared process reads inconsistent data | Missing process-shared synchronization or update protocol | Check shared mapping, offsets, locks, and crash recovery |
| Bug persists even with fences | Fence not paired with a suitable synchronization protocol | Revisit the memory model and use primitives with clear contracts |

Concurrency bugs can be hard to reproduce because they depend on scheduling, CPU cores, optimizations, and system load. Repeated testing alone is not enough to prove a program correct; reason from the memory model and verify with appropriate tools.

## 17. Self-Check Questions

**Question 1.** Does shared memory mean every thread always sees the latest value immediately?

**Answer:** No. Units access the same data region, but visibility and ordering depend on the memory model and synchronization mechanisms.

**Question 2.** How do atomicity, visibility, and ordering differ?

**Answer:** Atomicity states whether an operation can be split; visibility states when another unit can observe a write; ordering states the guaranteed relative order between operations.

**Question 3.** Does cache coherence replace memory consistency?

**Answer:** No. Coherence coordinates copies of data at the same location/cache line; consistency specifies the observation order of operations across multiple locations.

**Question 4.** Are data race and race condition the same thing?

**Answer:** No. A data race is an unsynchronized conflicting memory access; a race condition is a logic error depending on event order or timing and can exist even when accesses are synchronized.

**Question 5.** Why is a relaxed atomic flag insufficient to publish a data structure?

**Answer:** Relaxed guarantees atomicity of the flag but does not create the ordering required between initializing the data and reading the data in another thread. Release/acquire may be needed.

**Question 6.** What does happens-before help us reason about?

**Answer:** It defines a logical ordering relationship between operations; earlier operations in that relationship are guaranteed to be ordered as required relative to later operations.

**Question 7.** Does a memory fence always flush the entire cache down to RAM?

**Answer:** No. A fence primarily enforces ordering per the memory model. Cache maintenance for devices or non-coherent memory is a separate mechanism.

**Question 8.** Does volatile replace a mutex or atomic?

**Answer:** Do not assume so. The meaning of volatile depends on the platform and generally does not automatically create atomicity or happens-before across threads.

**Question 9.** Why does inter-process shared memory usually need offsets instead of direct pointers?

**Answer:** The same physical region can be mapped at different virtual addresses in each process, so a pointer value from one process is not necessarily valid in another.

**Question 10.** Is false sharing necessarily a data race?

**Answer:** No. Two threads can update distinct variables that share a cache line; coherence traffic degrades performance even without conflicting accesses to the same location.

## 18. Summary

Shared memory allows multiple execution units to access data concurrently, but **seeing the same address region does not automatically guarantee seeing the same values in the same order**. Compilers and CPUs may optimize or reorder operations within the bounds of the memory model. Cache coherence helps coordinate data copies, while memory consistency governs observation ordering more broadly.

To publish writes reliably, a program must use appropriate synchronization: locks, atomic operations with suitable ordering, barriers, or message-passing protocols. Happens-before helps determine which data is guaranteed to be visible after a synchronization point. Atomicity of a single variable does not automatically protect multi-variable invariants; nor does volatile inherently replace atomics or mutexes.

When designing a runtime or concurrent program, identify shared data regions, ownership, conflicting accesses, invariants, and required ordering relationships. Use the simplest mechanism that satisfies those guarantees, then measure actual performance. This forms the foundation for understanding write visibility across execution units in software runtimes in general.
