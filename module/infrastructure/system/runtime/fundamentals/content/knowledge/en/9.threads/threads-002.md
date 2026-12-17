# Shared Resources Between Threads in the Same Process

A process can run multiple execution threads concurrently. Threads typically operate on a single address space and can share memory, files, sockets, configuration, allocators, and other runtime objects. This sharing lets threads exchange data quickly, but it also means an operation by one thread can affect another. Without clear ownership, access timing, and synchronization, a program can suffer data corruption, broken state, deadlocks, or bugs that only appear under high load.

This lesson belongs to the **Execution Threads** chapter of **RUNTIME_FUNDAMENTALS**: studying the runtime of programs and software in general, independent of any specific programming language. The focus is on relationships between threads in the same process, not restricted to the API model or syntax of one language.

## Learning Objectives

After this lesson, learners can:

1. Distinguish thread-private state from process-level shared resources.
2. Identify memory regions and system objects that multiple threads can access concurrently.
3. Explain why sharing resources creates the need for synchronization and data visibility rules.
4. Choose appropriate mechanisms such as mutexes, read-write locks, condition variables, semaphores, or atomic operations.
5. Recognize race conditions, data races, deadlocks, starvation, and resource lifecycle bugs.
6. Design ownership, lifetime, and safe closing of shared resources.
7. Read producer-consumer diagrams and analyze synchronization points in a runtime.

## 1. One Process, Multiple Threads

An **execution thread** (*thread*) is an execution unit with its own control state, scheduled by the operating system or runtime. A process can have one or more threads. On common multithreaded systems, threads within the same process share many process resources—especially the address space—yet each thread still has its own execution state.

Conceptual model:

```mermaid
flowchart TB
    P["Process"]
    P --> AS["Shared address space"]
    P --> PR["Process-level resources"]
    P --> T1["Thread A"]
    P --> T2["Thread B"]
    P --> T3["Thread C"]
    AS --> CODE["Code and libraries"]
    AS --> DATA["Global data / heap / mapped regions"]
    PR --> H["Handles / descriptors / sockets"]
    T1 --> S1["Private registers, PC, stack, TLS"]
    T2 --> S2["Private registers, PC, stack, TLS"]
    T3 --> S3["Private registers, PC, stack, TLS"]
```

The diagram illustrates a common model. Whether specific resources belong to the process or thread may vary across operating systems, hosts, and runtimes. Some security attributes or signal states may be managed per thread on one platform but at another scope on another platform.

### 1.1. What Is Typically Shared

In a multithreaded process, threads can typically access together:

- **Loaded program code and libraries:** threads execute code segments within the same process image.
- **Global and static data:** data regions that exist at process scope.
- **Heap and dynamically allocated objects:** objects can be referenced from multiple threads if a reference path exists.
- **Mapped memory regions:** including file mappings and shared regions established by the process.
- **Process resource reference tables:** such as file descriptors or handles on many systems.
- **Process-level runtime objects:** allocators, caches, configuration, callback registries, or task managers.

"Shared" means multiple threads have the ability to access the same state or object. It does not automatically mean every thread has write permission, every access is safe, or every change is immediately observed by other threads.

### 1.2. What Is Typically Private to Each Thread

Each thread typically has:

| Private state | Role |
| --- | --- |
| Program counter / instruction pointer | Identifies the thread's execution position. |
| Register set saved on context switch | Holds private computation state. |
| Private stack | Holds call frames and thread-bound local data. |
| Thread-local storage (TLS) | Provides data with a separate copy per thread. |
| Scheduling state | Running, ready, waiting state, priority, or dispatch metadata. |
| Private synchronization state | For example, which mutex or condition variable the thread is waiting on. |

A local variable is usually placed on the thread's stack, but one should not infer that every local variable always resides on the stack. A compiler or runtime may optimize, keep values in registers, or place data elsewhere. What matters is **ownership and lifetime semantics**, not just physical location.

### 1.3. Process-Level vs. Thread-Level Comparison Table

| Aspect | Typically at process level | Typically at thread level |
| --- | --- | --- |
| Address space | Shared among threads in the same process. | Does not have a separate address space in standard thread models. |
| Heap / global data | Can be accessed by multiple threads. | Not automatically separated into per-thread copies. |
| Stack | A process contains the stacks of its threads. | Each thread has its own stack. |
| Registers and PC | No single PC represents all threads. | Each thread has its own register/PC state. |
| File descriptors / handles | Reference table is typically shared or has equivalent shared semantics. | Each thread may hold a local variable containing a descriptor number, but that number still references the process table. |
| TLS | The process hosts the TLS mechanism/management. | Each thread has its own TLS values. |
| Lifecycle | The process exits when the process entity terminates per system rules. | A thread can exit independently while the process and other threads continue. |

## 2. Shared Address Space

Threads in the same process typically see the same virtual address space. If thread A holds a reference to an object in the heap and passes that reference to thread B, B can read or modify the same object if permissions and execution rules allow.

```mermaid
flowchart LR
    subgraph T["Same process"]
        A["Thread A"] --> P1["Pointer p"]
        B["Thread B"] --> P2["Pointer q"]
        P1 --> O["Object X in heap"]
        P2 --> O
    end
```

Two pointers may carry the same address or different references to the same object. If both threads modify the object without synchronization, the result depends on how operations interleave and memory model rules.

### 2.1. Shared Data Is Not Necessarily Global Data

Shared objects can come from many sources:

- Global or static variables.
- Objects allocated on the heap and passed to another thread.
- Memory regions mapped from files.
- Shared memory regions provided by the runtime or host.
- Shared buffers, queues, caches, or registries.
- System objects referenced via handles.

For example, one thread reads data from a socket and puts records into a queue; another thread pulls records from the queue for processing. The queue may be a heap object referenced by both threads, even though it is not a global variable.

### 2.2. Sharing Addresses Does Not Guarantee Safety

Three questions must be separated:

1. **Is it accessible?** Are the address and access permissions valid in the thread's context?
2. **Are changes visible?** Do synchronization rules and the memory model guarantee the reading thread sees published data?
3. **Can operations interleave safely?** If multiple threads read/write concurrently, is there a mechanism protecting consistency?

A valid pointer answers the first question; it does not automatically answer the remaining two.

## 3. Types of Shared Resources

### 3.1. Data and Objects in Memory

Heap objects, global data, lookup tables, caches, and buffers can be shared between threads. They can be:

- **Immutable:** after creation and publication, no longer modified.
- **Mutable with a single owner:** one thread is responsible for modifying; others communicate via messages or protocols.
- **Mutable and concurrently accessed:** multiple threads read/write, requiring appropriate synchronization.
- **Region-protected:** accessed only while holding the corresponding lock.
- **Managed by atomic operations:** state is updated using atomic operations per defined memory ordering.

This classification helps select a strategy. Immutable data is generally simpler because there is no write contention; mutable data requires clear rules on write rights and observation timing.

### 3.2. Shared Allocator and Heap

Within a process, multiple threads can concurrently request memory allocations and deallocations. The allocator must handle concurrent access to heap metadata or internal management regions. A multithreaded allocator may use locks, thread-local caches, or multiple arenas to reduce contention.

That does not mean every allocation operation is safe under all circumstances. If one thread frees an object while another still uses it, bugs can occur even if the allocator itself supports multithreading. **A thread-safe allocator does not replace object ownership.**

Common lifecycle bugs:

- Using a pointer after the object has been freed (*use-after-free*).
- Freeing the same object multiple times (*double free*).
- Holding a reference to an object whose lifetime has expired.
- Accessing an object's metadata while another thread mutates its structure.
- Leaks because no thread takes responsibility for freeing.

### 3.3. Files, Sockets, and Handles

Many systems let threads share the process's file descriptor or handle table. Two threads can write to the same socket, read from the same file, or close a descriptor that another thread is using.

Distinguish between:

- **Descriptor variable:** the integer or handle value a thread stores in a local variable.
- **Reference table:** the process-level or host structure used to look up the object.
- **Underlying open object:** file/socket state managed by the kernel or service.
- **Protocol state:** read/write offset, message ordering, or connection state.

Two threads using the same descriptor does not mean their sequences of operations are automatically combined into a transaction. If ordering or message boundaries matter, the application needs a lock, a single thread owning I/O, a queue, or another protocol.

### 3.4. Runtime and Libraries

A runtime may maintain shared objects such as:

- Heap allocator and manager.
- Task scheduler or thread pool.
- Callback registration tables and event handlers.
- Metadata, configuration, or computation result caches.
- Counters, loggers, telemetry, and I/O queues.

A library called from multiple threads needs a clear contract: thread-safe, reentrant, safe only if caller-synchronized, or single-thread only. A library being loaded once into a process does not mean every function in the library is safe for concurrent calls.

## 4. Contention and Errors When Sharing

### 4.1. Race Condition

A **race condition** occurs when outcomes or behavior depend on the interleaving order/timing of concurrent operations. Not every race condition is a data race; for example, two threads competing to write a resource while using locks can still produce a win/loss order that affects business logic.

Counter increment example:

```text
counter = 10

Thread A: read counter -> 10
Thread B: read counter -> 10
Thread A: compute 10 + 1 -> 11
Thread B: compute 10 + 1 -> 11
Thread A: write 11
Thread B: write 11

Final result: 11, whereas the expectation for two increments is 12.
```

An operation that looks like a single statement at the source-code level can consist of multiple read, compute, and write steps. One should not assume it is atomic unless guaranteed by the platform contract.

### 4.2. Data Race

A **data race** occurs when multiple threads access the same memory location, at least one access is a write, and the accesses are not coordinated by a synchronization mechanism recognized by the memory model. In some language models, a data race causes undefined behavior; on other platforms, rules may be described differently.

Distinctions:

| Concept | Focus |
| --- | --- |
| Race condition | Outcome depends on how concurrent activities interleave. |
| Data race | Concurrent memory access violates synchronization/memory model rules. |
| Atomicity violation | A business operation needs to be treated as a single unit but is interleaved by another operation. |
| Ordering/visibility bug | Data changes or publication order are not observed by another thread as expected. |

A race condition can exist even when every individual memory access is atomic, if a multi-operation business sequence is not protected as a whole. Conversely, a data race can make behavior unguaranteed even if routine tests happen to yield the "right" result.

### 4.3. Visibility and Memory Ordering

In multicore environments, each core may use its own caches and execution mechanisms. CPUs, compilers, and runtimes may reorder internal execution within bounds allowed by the memory model. Therefore, one should not rely on "Thread A wrote first so Thread B definitely sees it right away" without a synchronization relationship.

A synchronization operation can establish a **happens-before** relationship between publishing data and reading data. For example, Thread A writes data and then performs a release operation; Thread B performs a corresponding acquire operation and subsequently reads the data. If the synchronization relationship is established under the memory model, B can rely on writes published before the release.

```mermaid
sequenceDiagram
    participant A as Thread A
    participant M as Shared memory
    participant B as Thread B
    A->>M: Write payload
    A->>M: Publish status (release)
    B->>M: Read status (acquire)
    B->>M: Read payload after observing status
```

The diagram illustrates a synchronization relationship conceptually. Exact syntax and guarantees of release/acquire depend on the API and memory model. Using an ordinary flag variable alone without synchronization may not suffice to publish data safely.

## 5. Common Synchronization Mechanisms

Synchronization coordinates access rights and observation order between threads. Choose a mechanism based on resource type, access pattern, and state-holding duration.

| Mechanism | Purpose | What to watch out for |
| --- | --- | --- |
| Mutex / lock | Protects shared state regions so one thread has exclusive access at a time. | Must be released on all paths; avoid calling code that may wait long while holding the lock. |
| Read-write lock | Allows multiple concurrent readers while writers need exclusive access per rules. | Can cause starvation for readers or writers if policy is unbalanced. |
| Condition variable | Allows a thread to wait for a condition on shared state. | Must check the condition in a loop under the same locking protocol; signals do not persist as permanent events. |
| Semaphore | Manages a count of permits/slots or signals by counter. | Distinguish counting vs. binary semaphores; define who increments/decrements and when. |
| Atomic operation | Performs atomic updates on a supported variable/state. | Choose appropriate memory ordering; atomics on one variable do not protect multiple related variables. |
| Barrier | Synchronizes multiple threads at one point before proceeding. | Must account for all participating members; a missing thread can make others wait forever. |
| Message queue / channel | Transfers data via messages instead of sharing mutable state directly. | Needs management of capacity, ordering, errors, and message ownership. |

### 5.1. Mutex Protecting an Invariant

A mutex typically protects a state region where fields must change together to preserve an invariant. For example, a queue needs to keep its head pointer, tail pointer, and item count synchronized.

```text
lock(queue_mutex)
    if queue is not empty:
        item = take first element
        update head and count
unlock(queue_mutex)
```

Pseudocode only illustrates the protocol. In implementation, ensure the lock is released on every path, including when errors or task cancellations occur. Scope-based auto-release or cleanup handlers appropriate to the environment can be used.

### 5.2. Condition Variable and Condition-Checking Loop

A condition variable lets a thread wait until state changes. The real condition resides in state variables protected by the mutex, not in a standalone signal.

```text
lock(mutex)
while queue is empty and not shutting_down:
    wait(condition, mutex)

if queue has item:
    item = dequeue(queue)
unlock(mutex)
```

The loop is necessary because a thread may wake up when the condition no longer holds, multiple threads may wake up together, or the platform allows wake-ups unattached to the business condition. After waking up, the thread must re-check the state.

### 5.3. Atomic Operation

Atomic operations suit small states with clear update rules, such as counters, stop flags, or compare-and-swap operations. However, one should not turn an entire data structure into separate independent atomics and assume the whole structure is automatically safe.

Example:

```text
atomic_increment(active_workers)
if atomic_load(active_workers) == 0:
    publish_idle()
```

If a business decision depends simultaneously on multiple variables, the relationship between them must be protected using a lock, transaction, or suitable data design. Atomics guarantee atomicity of the supported operation, not automatically composite invariants.

### 5.4. Message Passing and Single Ownership

One way to reduce contention is to let only one thread own and mutate a data structure; other threads send requests via a queue. The owner processes them sequentially, then sends results back.

This approach can reduce lock counts and clarify modification rights. In return, the queue can become a bottleneck or failure point; queue limits, backpressure, ordering, and handling when a consumer stops must be defined.

## 6. Example: Producer-Consumer with a Shared Queue

Suppose one thread receives data from an external source and puts jobs into a queue; another group of threads takes jobs to process. The queue is a shared resource between the threads.

```mermaid
flowchart LR
    P["Producer"] --> Q["Shared queue"]
    Q --> C1["Consumer A"]
    Q --> C2["Consumer B"]
    Q --> C3["Consumer C"]
    C1 --> R["Result"]
    C2 --> R
    C3 --> R
```

Points to define:

- Who creates the queue and who is responsible for freeing it?
- Does the queue have a capacity limit?
- What does the producer do when the queue is full: wait, reject, drop data, or apply backpressure?
- In what order do consumers take items?
- On shutdown, does the producer stop first or do consumers stop first?
- If a consumer fails mid-processing, is the job put back in the queue?
- Is a job guaranteed to be processed once, at least once, or potentially repeated?

### 6.1. Sequence Diagram

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Queue
    participant C as Consumer
    P->>Q: enqueue(item)
    Q-->>P: accepted / full
    C->>Q: dequeue()
    Q-->>C: item
    C->>C: process(item)
    C-->>Q: acknowledge / retry per protocol
```

This is a conceptual protocol. An in-memory queue may not need durable acks, whereas a broker or persistent queue may require acks to confirm job completion.

### 6.2. Queue State That Needs Protection

A circular queue might have the fields:

```text
buffer[capacity]
head
tail
count
closed
```

If producer and consumer update these fields concurrently without a proper synchronization protocol, the queue can:
- Overwrite unread items.
- Re-read old items.
- Miscompute the item count.
- Confuse an empty queue with a full queue.
- Keep accepting work after being closed.
- Corrupt the head/tail pointers.

Using a simple mutex can protect all invariants. A lock-free queue can also be correct, but requires very careful algorithm and memory ordering design; "lock-free" does not mean "synchronization-free".

## 7. Deadlock, Livelock, and Starvation

Synchronization can prevent data corruption, but it also introduces progress issues.

### 7.1. Deadlock

**Deadlock** occurs when threads wait on each other in a dependency cycle such that no thread can proceed.

Example:

```mermaid
flowchart LR
    A["Thread A holds Lock 1"] -->|"waits for"| L2["Lock 2"]
    B["Thread B holds Lock 2"] -->|"waits for"| L1["Lock 1"]
    L1 --> A
    L2 --> B
```

Four classic conditions commonly used to analyze deadlock:
1. Exclusive resources (*mutual exclusion*).
2. A thread holds one resource while waiting for another (*hold and wait*).
3. Resources cannot be forcibly preempted under the conditions considered (*no preemption*).
4. A waiting cycle exists (*circular wait*).

Breaking at least one condition can eliminate the corresponding type of deadlock. Common mitigations include global lock ordering, reducing the number of locks held simultaneously, avoiding uncontrolled callbacks while holding a lock, and using timeouts with recovery handling.

### 7.2. Livelock

**Livelock** occurs when threads remain active and continually react to each other without making useful progress. For example, two threads keep yielding a lock to each other under a repeating rule, causing both to retry endlessly without completing work.

### 7.3. Starvation

**Starvation** occurs when a thread is repeatedly denied needed access or resources even though the system remains active. A writer may be continually bypassed by readers in a read-write lock; a low-priority task may be delayed by high-priority tasks.

### 7.4. Comparison Table

| Issue | Active? | Useful progress? | Symptoms |
| --- | --- | --- | --- |
| Deadlock | Involved threads usually sit waiting. | No. | Lock/resource wait cycle. |
| Livelock | Yes, continuously retrying or reacting. | None or very little. | CPU active yet work does not finish. |
| Starvation | System and other threads still operate. | One thread is starved. | Wait times for one group grow persistently. |
| Contention | Competing for resources. | May still progress, though slowly. | Many threads waiting on the same lock or hotspot. |

## 8. Thread-Safe, Reentrant, and Safe to Share

These terms are often conflated but describe different properties.

- **Thread-safe:** a component can be called from multiple threads per its contract without corrupting internal state or producing erroneous behavior within its guaranteed scope.
- **Reentrant:** an operation can be called again before the previous invocation completes without corrupting the previous invocation's state; this property is often important with callbacks, recursion, or interrupts.
- **Immutable:** state does not change after publication; multiple threads can read without write locks.
- **Thread-compatible / caller-synchronized:** a component can be used in a multithreaded program if the caller provides synchronization per instructions.

A thread-safe function does not necessarily make the caller's entire business sequence atomic. For example, two individual calls may both be thread-safe, yet the sequence "read balance → check → deduct" can still be interleaved without a transaction or lock protecting the entire invariant.

### 8.1. Checking Library Contracts

When using a library from multiple threads, you need to know:
- Can the function be called concurrently?
- Can returned objects be shared across threads?
- Does the caller need to hold an external lock?
- Does the function use global state or TLS?
- Can callbacks be invoked from another thread or nested?
- Are there rules on object creation/destruction order?

One should not conclude a library is multithread-safe simply because it caused no errors in basic tests.

## 9. Lifecycle and Ownership of Shared Resources

Sharing complicates the question of **who has the right to end an object's lifetime**.

### 9.1. One Owner, Many Users

An understandable design identifies one owner responsible for creating and destroying the resource; other threads only borrow or use it during an agreed window.

Example:
- A manager thread creates the queue and closes it on shutdown.
- Workers pull items but do not free the queue structure themselves.
- Threads are notified to stop and leave the queue before the queue is destroyed.

This model reduces the risk of one thread destroying an object while another still holds a reference.

### 9.2. References and Lifetimes

If multiple threads hold references to the same object, there must be rules determining how long the object stays alive. Common strategies:
- An owner manages the lifecycle and waits for all users to finish.
- Multithread-safe reference counting.
- Lifetimes scoped to a task group or a phase.
- Message passing to transfer ownership instead of sharing mutable references.
- Epoch/hazard-pointer or specialized techniques for concurrent data structures.

No single strategy fits every application. Reference counting can also suffer reference cycles or contention overhead; specialized mechanisms require strict adherence to contracts.

### 9.3. Thread Termination and Cleanup

When a thread exits, its private state can be reclaimed. However, shared resources opened or referenced by the thread may still belong to the process. Distinguish:
- Resources owned solely by that thread.
- Process resources used by multiple threads.
- System resources with references created by the thread.
- External side effects that already occurred before the thread exited.

Asynchronous thread cancellation can interrupt an operation while invariants are mid-update. Many runtimes recommend cooperative cancellation at safe points or sending a stop signal so the thread completes cleanup itself. One should not assume every kind of cancellation automatically releases all locks and resources properly.

### 9.4. Closing Shared Resources

If one thread closes a descriptor or socket that other threads are using, behavior may depend on the API and timing. Operation errors can occur, the descriptor can be reused for another object, or connection state can change.

A safe shutdown protocol typically requires:
1. Publishing state indicating no new work is accepted.
2. Preventing threads from starting new operations on the resource.
3. Waiting for or cleanly cancelling in-flight operations.
4. Closing the resource once per defined ownership.
5. Notifying relevant threads of completion.

## 10. Design Patterns to Reduce Sharing Mutable State

Not every system needs locks for every object. There are organizational ways to reduce the amount of state requiring synchronization.

| Pattern | Idea | Benefits | Trade-offs |
| --- | --- | --- | --- |
| Immutable data | Publish data and do not modify it afterward. | Simple concurrent reads. | Needs new version creation on updates. |
| Single-writer | Only one thread modifies a state region. | Easy to determine ownership. | Can create a bottleneck at the writer. |
| Message passing | Threads exchange messages without directly mutating each other's state. | Clear boundaries and ownership. | Incurs transfer, queue, and backpressure overhead. |
| Lock-based sharing | Use mutex/RW locks to protect state regions. | Easy to express composite invariants. | Contention, deadlock, or starvation if poorly designed. |
| Atomic data structures | Use atomic primitives and concurrent algorithms. | Can reduce locks in suitable cases. | Hard to design, test, and maintain. |
| Thread-local state | Each thread has its own copy of state. | Reduces write contention. | Needs result aggregation and per-thread memory management. |

### 10.1. When to Use Thread-Local?

TLS fits state that only has meaning within each thread, such as:
- Temporary buffers.
- Diagnostic context.
- Local counters before aggregation.
- Library state needing separation per thread.

TLS does not fit if data needs to be shared instantaneously between threads or requires a single process-wide value. When a thread exits, its TLS data is usually cleaned up per runtime rules; if TLS values hold references to shared objects, those objects' lifetimes still need consideration.

### 10.2. Sharding and Reducing Hotspots

A global counter updated by hundreds of threads can become a contention point. It can be split into multiple counters per group or per thread and aggregated periodically. This is one form of state **sharding**.

Trade-off: aggregated metrics may not reflect instantaneous reality; acceptable accuracy and latency must be defined. Do not use this technique if the contract requires every read to return an immediately consistent value.

## 11. Reading Diagrams and Identifying Where Synchronization Is Needed

When encountering a multithreaded diagram, mark:
- Which objects have more than one reading thread?
- Which objects have more than one writing thread?
- Who owns and who has the right to destroy?
- Are there invariants involving multiple fields?
- Which mechanism establishes visibility and ordering?
- Can one thread exit while another is still using the resource?

Example:

```mermaid
flowchart TB
    subgraph P["One process"]
        Q["Shared queue"]
        C["Immutable config"]
        M["Mutable counter"]
        A["Ingestion thread"]
        B["Worker thread 1"]
        D["Worker thread 2"]
        A -->|"write"| Q
        B -->|"read/remove"| Q
        D -->|"read/remove"| Q
        A -->|"read"| C
        B -->|"read"| C
        D -->|"read"| C
        B -->|"update"| M
        D -->|"update"| M
    end
    Q -.-> L1["Needs queue synchronization"]
    M -.-> L2["Needs atomic or lock"]
    C -.-> L3["Can be read concurrently if safely published as immutable"]
```

Diagram notes:
- The queue has both a producer and multiple consumers, so the queue structure needs a synchronization protocol.
- The mutable counter has multiple writers, so it needs atomics or locks as required.
- Immutable config can be read concurrently if initialization and publication are properly synchronized.

## 12. Common Misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "Threads in the same process share a stack." | Each thread typically has a private stack; they share an address space and can access each other's stack if given references and permissions, but should not do so casually. |
| "Each thread has its own heap." | The heap is typically at process/runtime scope and can be shared across multiple threads. Allocators may have private caches or arenas for optimization. |
| "Same process means data access is always safe." | Same address does not create synchronization, atomicity, or memory visibility. |
| "An increment statement is always atomic." | One expression can consist of multiple machine operations; you must rely on API/ISA/memory model guarantees. |
| "Thread-safe means every call sequence is atomic." | Per-function thread safety does not protect invariants across a multi-step business sequence. |
| "Using atomics eliminates the need for locks anywhere." | Atomics fit certain states; multi-field structures may still need locks or other protocols. |
| "Closing a descriptor in one thread only affects that thread." | A descriptor may reference a process-level resource table; closing it can affect other threads using it. |
| "When a thread exits, every resource it used is deleted." | Process resources or objects with other references may still exist. |
| "No crash means no race." | A race may only produce rare wrong results or fail when load and timing change. |
| "Lock-free is always faster." | Lock-free structures can incur retry overhead, cache contention, and high complexity. |

## 13. Self-Check Exercises

### Exercise 1. Shared Counter

Two threads concurrently increment a counter stored in the heap. Explain why the result may miss increments and propose two ways to protect it.

**Hint:** Read-modify-write operations can interleave. You can use a mutex to protect the update region or an atomic increment if only updating a single counter and supported by the API.

### Exercise 2. Stack and Heap

One thread creates an object in the heap and sends a reference to another thread. The creating thread exits before the receiving thread finishes using the object. Does the object necessarily disappear?

**Hint:** Not necessarily. Heap object lifetime does not automatically end with the creating thread's stack, though an ownership/management mechanism is needed so the object isn't freed while the receiver still uses it.

### Exercise 3. Two Threads Reading the Same Socket

Two threads concurrently read from the same socket to parse data. Why might data be split between the two threads in an unintended way? Suggest an alternative organization.

**Hint:** A socket is a byte stream or has specific receive semantics; individual reads can fetch different chunks. You can have one thread own the socket and pass parsed messages via a queue to workers.

### Exercise 4. Closing a Resource During Shutdown

A manager thread closes a socket immediately upon receiving a stop signal, while another worker is still writing. Point out the risks and a safer shutdown order.

**Hint:** The worker could operate on a closed descriptor or encounter unexpected connection state. You should stop accepting new work, publish stop state, wait/cancel workers per policy, and close the socket after no users remain.

### Exercise 5. Two-Lock Deadlock

Thread A locks X then waits for Y; Thread B locks Y then waits for X. Describe the wait cycle and give one preventive measure.

**Hint:** The two threads form a circular wait. You can apply a global lock ordering requiring every thread to acquire X before Y, or reduce holding multiple locks simultaneously.

### Exercise 6. Publishing Data

Thread A populates a struct and sets a "ready" flag; Thread B sees the flag and reads the struct. Why might an ordinary flag not be enough?

**Hint:** The memory model might not establish a synchronization and visibility relationship between the two threads. A release/acquire mechanism, mutex, or corresponding synchronization API is needed to publish data properly.

## Key Takeaways

- Threads in the same process typically **share an address space and many process-level resources**, while each thread has private execution state, stack, and TLS.
- Address sharing does not automatically create **ownership, atomicity, visibility, or ordering**.
- Shared data should be classified: immutable, single-writer, lock-protected mutable, or managed via atomics/message passing.
- Mutexes, read-write locks, condition variables, semaphores, atomics, barriers, and queues solve different synchronization needs.
- Race conditions, data races, deadlocks, livelocks, starvation, and contention are distinct issues; you must identify the right type to choose a fix.
- Shared resources need a clear owner, lifetime, and shutdown protocol; terminating a thread does not equate to destroying all process resources.
- Thread-safety of one function does not guarantee a multi-step business sequence is atomic; always read library/runtime contracts.
- These principles apply to **program and software runtimes in general**, not tied to a single programming language.
