# Shared State and Isolated State

A program can execute multiple tasks at the same time: multiple threads handling requests, multiple tasks running on a scheduler, multiple processes coordinating, or multiple services updating the same business data. When those execution units need common information, the system must decide whether **state is shared or privately owned**, and how parties observe, update, and exchange that state.

**Shared state** allows multiple execution units to access the same logical state. If multiple parties can write, the system needs synchronization and consistency rules to avoid overlapping updates or observing partial data.

**Isolated state** places data under the private ownership of one execution unit or processing domain. Other parties interact via messages, commands, events, snapshots, or APIs. This reduces multiple parties mutating the same data region, but requires designing communication, ownership, and error handling.

The two approaches are not mutually exclusive. A real-world system typically uses local state per request or worker, immutable data shared for reading, some mutable regions protected by locks/atomics, and a shared data store updated via transactions or services.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Exploring Runtime Independently of Programming Languages**. Runtime here refers to the runtime of programs and software in general, not belonging to a specific language. The principles apply to threads, tasks, processes, actors, services, distributed systems, and other execution environments.

## 1. What is state in a program?

**State** is data that affects the behavior or outcome of a program at a given point in time. State can be:

- Variable values, objects, and data structures in memory.
- The state of a request, session, task, or workflow.
- Caches, counters, queues, and registries.
- Open connections, transactions, file handles, or resources.
- Data stored in a database, file, message broker, or another service.
- The state of a device, sensor, or hardware controlled by the program.

For example, an e-commerce service has state for inventory, orders, shopping carts, login sessions, and request counters. Some state exists only during request processing; some must survive restarts; some is accessed concurrently by many workers.

When speaking of shared state or isolated state, you must clarify **which layer of state and which boundary** you mean. An object may be local inside one process while the corresponding business data is shared through a database.

## 2. Concurrency and parallelism create the need for state management

**Concurrency** is organizing multiple tasks that can progress interleaved or independently over the same period. **Parallelism** is executing multiple tasks truly at the same time on different processing units.

Both raise questions about state:

- Which tasks are allowed to read the data?
- Which tasks are allowed to modify the data?
- Can two updates occur at the same time?
- If multiple parties modify the same value, which outcome is acceptable?
- When one party finishes, at what point does another party see the result?

~~~mermaid
flowchart TD
    A["Multiple execution units"]
    A --> B["Shared state"]
    A --> C["Isolated state"]
    B --> D["Needs access and synchronization rules"]
    C --> E["Needs communication and ownership rules"]
    D --> F["Correctness under concurrent access"]
    E --> G["Correctness during state transitions"]
~~~

It is not only multi-core execution that requires attention. Two tasks on the same event loop thread can still interleave at await points and operate on the same state. Conversely, multiple threads running in parallel where each uses separate data can avoid most state contention.

## 3. Shared state: multiple parties accessing one state

Shared state arises when multiple execution units can observe or modify the same logical data. Within a single process, they may reference the same object or memory region. Across multiple processes, they may use shared memory, files, databases, cache servers, or service APIs.

~~~mermaid
flowchart TD
    A["Thread / task A"] --> S["Shared state"]
    B["Thread / task B"] --> S
    C["Thread / task C"] --> S
    S --> D["Shared data or resource"]
~~~

Benefits of shared state:

- Multiple parties can read the same data without sending copies back and forth.
- Updates can be observed through a single common data source.
- Easy to represent collaborative structures such as caches, registries, or status tables.
- Can reduce serialization and message-passing overhead in some architectures.

Risks:

- Multiple parties can perform conflicting writes.
- Data can be observed in an intermediate state.
- Lock or atomic contention can reduce throughput.
- One party can hold a lock too long and block others.
- Object lifetime is hard to manage if multiple parties hold references.
- A small change can affect components that have no visibility into each other.

Shared state is not inherently bad. It requires **clear access permissions, synchronization rules, and verifiable invariants**.

## 4. Isolated state: one execution domain owns the data

Isolated state is data managed within a private ownership domain. That domain may be a task, a worker, an actor, a process, or a service. Other units do not directly mutate that state; they send requests or exchange copies/snapshots.

~~~mermaid
flowchart TD
    A["Caller A"] -->|"command / message"| W1["Worker A"]
    B["Caller B"] -->|"command / message"| W2["Worker B"]
    W1 --> S1["Private state A"]
    W2 --> S2["Private state B"]
    W1 <-->|"message / result"| W2
~~~

Benefits:

- One domain can protect its state invariants without multiple parties holding locks.
- Reduces data races since there are no multiple direct writers on the same data region.
- Easier to pinpoint responsibility for updates and cleanup.
- Can isolate failures, permissions, and resources by process/service.
- Easier to test each unit with clear inputs and outputs.

Trade-offs:

- Requires sending messages or copying data.
- Incurs latency and serialization/IPC/network overhead.
- Stale data can occur due to snapshots or caches.
- Must handle timeouts, retries, duplicate messages, and message ordering.
- A single owning domain can become a bottleneck if load concentrates there.

Isolated state does not mean data is never shared. It means **the right to mutate state is centralized or clearly partitioned**, while other parties interact through a protocol.

## 5. Sharing memory and sharing logical data are not the same

Two processes may not share any virtual address space yet still update the same logical data in a database. Conversely, multiple threads may read the same object in RAM, but that object is immutable and never updated after publication.

| Case | Physical/address-space memory sharing? | Logical state sharing? |
| --- | --- | --- |
| Two threads referencing a mutable object | Usually same address space and object | Yes |
| Two threads reading an immutable object | May share references | Shared data, but no writer modifies it |
| Two processes using shared memory | Shared physical region mapped via OS mechanism | Yes |
| Two services reading/writing the same database row | No shared RAM required | Yes |
| Two workers holding separate snapshots from the same data | Not necessarily | Shared logical origin, though copies may diverge over time |
| Two processes with private caches | No | May store copies of the same logical data |

Thus, "process isolation" does not automatically solve consistency for a shared database or service. It only establishes an OS-level boundary for process memory and resources.

## 6. Risks of shared mutable state

Shared mutable state is shared state that multiple parties can modify. This is the case requiring the most care.

Suppose two workers increment a counter by reading, adding one, and writing:

~~~text
Worker A: read counter = 10
Worker B: read counter = 10
Worker A: write counter = 11
Worker B: write counter = 11
~~~

The final value is 11, despite two increments. One update was lost. This is an example of a **lost update**.

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant S as Shared counter
    participant B as Worker B
    A->>S: Read 10
    B->>S: Read 10
    A->>S: Write 11
    B->>S: Write 11
    Note over A,B: Two increments but result increases by only one
~~~

Other common issues:

- **Data race:** conflicting accesses to the same memory location without synchronization per the memory model.
- **Race condition:** the outcome depends on event order or timing, even when individual operations are valid.
- **Torn read/write:** a reader observes a partial update if the operation is not atomic per contract.
- **Inconsistent read:** reading multiple fields at different times and getting an inconsistent combination.
- **Check-then-act race:** checking a condition and then acting, while state changes between the two steps.
- **Lost update:** one write overwrites another party's update.

Not every race condition is a data race. For example, two requests booking the last available slot can each use atomic operations individually yet still violate the business invariant if checking and decrementing stock are not coordinated as a single unit.

## 7. Invariant: what must always remain true?

An **invariant** is a condition that a system must preserve before and after valid operations. Designing shared or isolated state should start from invariants rather than picking locks or messages out of habit.

Examples:

- Inventory quantity must never be negative.
- A payment may only be recorded as succeeded once.
- Each job may only have one worker authorized to commit results at a time.
- Order total equals the sum of line items plus taxes/fees per rules.
- An object must not be freed while consumers are still using it.
- A workflow state may only transition from allowed states.

If an invariant spans multiple fields or multiple objects, an atomic update on a single variable may not suffice. You need a mechanism protecting the entire state transition: a mutex, transaction, actor serialization, compare-and-swap on a version, or another protocol.

## 8. Synchronizing shared state with locks

A lock or mutex allows one thread at a time to enter a critical section protected by that lock. Other threads must wait or handle contention per the primitive's policy.

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant L as Mutex
    participant S as Shared state
    participant B as Thread B
    A->>L: Lock
    A->>S: Read and update state
    B->>L: Lock
    Note over B,L: Wait for A to release lock
    A->>L: Unlock
    L-->>B: Allow to proceed
    B->>S: Read updated state
    B->>L: Unlock
~~~

Locks fit well when:

- An invariant spans multiple operations that must execute as an uninterrupted unit.
- Mutable state is shared across multiple threads.
- Lock hold duration is short and controllable.
- All access paths follow a consistent locking discipline.

Things to avoid:

- Holding a lock while waiting for network or long I/O.
- Invoking uncontrolled callbacks while holding a lock.
- Acquiring multiple locks in inconsistent orders.
- Joining or waiting on another thread while holding a lock that thread needs.
- Using one global lock for all state when it can be safely partitioned.

A lock typically establishes both mutual exclusion and visibility/ordering relationships per the primitive's contract. However, a lock does not protect accesses that bypass it without following the same protocol.

## 9. Atomic operations: suited for small state and clear protocols

Atomic operations allow reading, writing, or updating a value atomically according to the memory model. Examples include counters, flags, sequence numbers, or simple status values.

~~~text
atomic counter = 0

worker:
    counter.fetch_add(1)
~~~

An atomic fetch-add avoids lost updates on the counter itself. However, if logic spans multiple fields such as available, reserved, and version, three separate atomic operations do not automatically preserve the overall invariant.

Atomic operations also have memory orderings such as relaxed, acquire, release, or sequential consistency depending on the model. Atomicity and ordering are distinct concepts; choosing an ordering must be based on what data is published and which synchronization edge is needed.

Do not choose atomics merely because they appear faster than locks. A lock can be simpler and more correct when protecting a multi-step invariant; complex atomic protocols can be hard to verify and maintain.

## 10. Immutable shared state: share for reading, never mutate in place

One way to reduce contention is to share immutable data. Once an object or snapshot is created and published, parties only read it; changes are represented by creating a new version.

For example, runtime configuration can be loaded into an immutable snapshot. Workers read the same snapshot without needing per-field locks. When configuration changes, the system creates a new snapshot and publishes a reference to it using an appropriate synchronization mechanism.

~~~mermaid
flowchart TD
    A["Create config snapshot v1"]
    A --> B["Publish v1"]
    B --> C["Worker A reads v1"]
    B --> D["Worker B reads v1"]
    E["Create snapshot v2"]
    E --> F["Publish v2"]
    F --> G["New workers read v2"]
    C --> H["Old workers finish then release v1"]
    D --> H
~~~

Advantages:

- Many readers can access concurrently.
- No in-place writes, reducing data races.
- Easy to compare versions and reconstruct state.
- A snapshot can be used throughout processing without fear of fields changing mid-flight.

The lifetime of old snapshots must be managed. If workers still hold references, the old snapshot cannot be reclaimed yet. Mechanisms include reference counting, epochs, grace periods, or scoped ownership.

## 11. Copy-on-write and private snapshots

**Copy-on-write (COW)** lets multiple parties initially reference the same data, then creates a copy when a party needs to modify it. The idea is to avoid copying up front when only reading.

COW can appear at multiple layers:

- The OS uses COW for memory pages after certain process-creation operations.
- Runtimes or libraries use COW for data structures.
- Applications create snapshots and copy only modified portions.
- Storage engines write new pages/versions instead of overwriting in place.

COW isolates changes, but has costs:

- The first write can trigger a copy.
- Copying a large structure can consume CPU and RAM.
- Multiple writers can produce multiple copies.
- Version, lifetime, and merge rules (if needed) must be managed.

COW does not automatically resolve business conflicts. Two snapshots might modify the same field in different directions; the system still needs merge rules or a winner-selection policy.

## 12. Message passing: communicate instead of mutating together

In message passing, one execution unit sends data or a request to the unit that owns the state. The receiver processes messages according to its protocol and sends back results/events if needed.

~~~mermaid
sequenceDiagram
    participant C as Client / caller
    participant M as Mailbox
    participant O as State owner
    C->>M: Send command
    M->>O: Deliver command
    O->>O: Check invariant and update state
    O-->>C: Return result or event
~~~

Benefits:

- Only the state owner mutates the data directly.
- Processing order can be controlled.
- Callers do not need to know the internal structure of the state.
- Timeouts, retries, auditing, and backpressure can be placed at the message boundary.
- Easier to move the owner to another thread, process, or service if the protocol is stable.

Trade-offs:

- Sending messages has overhead and latency.
- Data must be serializable or transferable by ownership.
- Callers may receive results late or miss them due to timeouts.
- Messages can be duplicated, lost, or reordered depending on transport.
- Requires designing idempotency, retries, and error handling.

Message passing reduces direct sharing, but does not eliminate synchronization needs. Queues, mailboxes, or transports still require thread-safety, ordering, and durability rules.

## 13. Actor model and single-writer ownership

An actor is an organizational model in which each actor owns private state and processes messages sequentially under runtime rules. Other actors do not directly mutate its internal state; they send messages.

~~~mermaid
flowchart LR
    A["Actor A<br/>private state A"] <-->|"message"| B["Actor B<br/>private state B"]
    B <-->|"message"| C["Actor C<br/>private state C"]
    D["External caller"] -->|"command"| A
~~~

The single-writer model avoids multiple writers modifying one state concurrently. It is especially useful when state can be partitioned by customer, session, device, or aggregate.

However, actors do not automatically solve everything:

- Two actors may still update the same external data store.
- Messages can be duplicated or redelivered on retry.
- An actor can crash mid-way through performing side effects.
- Mailboxes can grow unbounded if producers outpace consumers.
- An actor handling too much work can become a hotspot.
- Messages between actors are not durable by default.

Actors require supervision, backpressure, timeouts, idempotency, and persistence when business requirements demand them.

## 14. Process and service isolation

Process isolation establishes an address-space boundary and OS-managed resource isolation. A crashed process can be isolated from other processes better than threads within the same process, though processes can still affect one another via CPU, RAM, files, databases, or shared services.

Service isolation raises the boundary to the deployment-component level. Each service can own a slice of data and expose APIs/events to the rest.

| Boundary | Typical Isolation Level | Common Communication |
| --- | --- | --- |
| Task/coroutine | Logical and runtime context; typically still shares process memory | Scheduler, channels, futures, messages |
| Thread | Separate execution stream, typically shared address space | Shared memory, locks, atomics, queues |
| Process | Separate OS address space | Pipes, sockets, shared memory, IPC |
| Container/VM | Stronger resource or environment boundaries depending on configuration | Network, volumes, granted IPC |
| Service/machine | Deployment and network-failure boundary | APIs, message brokers, databases, events |

Process isolation prevents direct pointer access between two processes, yet logical data can still be shared through a database or message broker. If multiple services update the same record without transactions or concurrency control, business race conditions still occur.

## 15. Ownership: who has the right to modify and free state?

A good design clearly answers **who owns the state**. Ownership can belong to:

- A single thread/task.
- An actor or worker.
- A process/service.
- A transaction or request scope.
- A subsystem responsible for resource management.

Ownership spans multiple questions:

1. Who creates the state?
2. Who is allowed to read it?
3. Who is allowed to modify it?
4. Who can transfer ownership?
5. Who is responsible for cleanup?
6. If the owner crashes, who recovers or takes over the state?
7. How long can readers hold onto old snapshots?

Not every reader is an owner. A worker may borrow data during processing while a registry owns the object's lifecycle. Distinguish **access rights**, **mutation rights**, and **lifetime responsibility**.

### 15.1. Ownership transfer

When passing a buffer to a worker, the system can:

- Copy the buffer so the worker gets its own copy.
- Transfer ownership so the caller stops using it.
- Share an immutable buffer.
- Use shared memory with a synchronization protocol.
- Pass an ID so the worker loads the data from storage.

Each option has different costs and contracts. Ownership transfer can avoid copies, but requires ensuring the caller does not continue accessing the buffer afterward.

## 16. Request-local state and context propagation

A request typically carries its own state such as request ID, deadline, user identity, tracing context, locale, and intermediate data. To avoid requests interfering with each other, this state should have a request- or task-scoped lifetime.

When a request is handed off to another worker or task, context must be propagated by contract. Do not assume every thread-local variable automatically follows a task when a scheduler moves the task to another thread.

Points to verify:

- Is context copied or referenced?
- Are cancellation and deadlines propagated?
- Are identity/permissions validated at the new boundary?
- Is context retained too long after the request ends?
- Can a delayed callback still safely use the old context?
- Is sensitive data accidentally written to logs or messages?

Request-local state reduces mutable sharing across requests, while shared dependencies such as connection pools, caches, or configuration still need their own ownership and synchronization.

## 17. Shared state in databases: transactions and concurrency control

A database is a logically shared state store. Multiple processes or services can read and update the same data. Process isolation does not replace database concurrency control.

Example of two requests buying the last item:

1. Request A reads inventory as 1.
2. Request B also reads inventory as 1.
3. Both decide the order can be placed.
4. If updates are uncontrolled, the system can oversell inventory.

Remedies can include:

- Transactions with appropriate isolation.
- Atomic conditional updates, e.g., decrementing only if quantity is sufficient.
- Optimistic concurrency using a version.
- Pessimistic locking on the record or data range.
- Partition ownership so one worker processes updates for a key sequentially.

**Transaction isolation levels** define which read/write anomalies are permitted within transactions. Names like read committed, repeatable read, or serializable have database-specific semantics; do not infer identical behavior across all engines solely from the isolation level name.

## 18. Consistency: when do parties see the same state version?

When state is shared via snapshots, caches, replicas, or services, parties may observe different versions.

Common behavior levels:

- **Strong consistency:** a completed operation guarantees by contract that subsequent reads observe the committed result within the defined scope.
- **Eventual consistency:** if no new updates occur and the system continues operating, replicas can converge toward the same state.
- **Read-your-writes:** a client can read updates it just made within its guaranteed session/context.
- **Monotonic reads:** subsequent reads do not revert to an older version within the guaranteed scope.

These are distributed data-layer consistency concepts; exact semantics depend on the storage system and protocol.

A local snapshot can be internally consistent yet stale relative to the source. Isolated state answers who may modify data, while consistency answers **when updates become visible and under what rules**.

## 19. Hybrid design: combining isolated and shared state

Most systems do not pick only one extreme. A hybrid design might:

- Use request-local state for intermediate data.
- Use immutable shared snapshots for configuration.
- Use locks or atomics for certain in-process counters.
- Use actors / single-writers for state with complex invariants.
- Use database transactions for durable business state.
- Use local caches with TTL/version for read-heavy data.
- Use messages/events to synchronize changes across services.

~~~mermaid
flowchart TD
    R["Request / task"]
    L["Request-local state"]
    C["Immutable config snapshot"]
    A["Actor / single writer"]
    DB["Database transaction"]
    Q["Message / event channel"]
    R --> L
    L -->|"read"| C
    L -->|"command"| A
    A -->|"commit"| DB
    A -->|"publish event"| Q
    Q -->|"update projection/cache"| C
~~~

The key point is that each piece of state has its own ownership and consistency model. Do not put one global lock around the whole system when ownership can be separated; equally, do not split into many actors/services when a simple structure inside one process suffices.

## 20. Choosing between shared state and isolated state

| Question | Shared state fits well when | Isolated state fits well when |
| --- | --- | --- |
| Do multiple parties need immediate updates to the same data? | Yes, with a clear synchronization protocol. | Commands can be sent to an owner. |
| Does an invariant span multiple fields? | Can be protected with suitable transactions/locks. | One owner processing sequentially preserves invariants. |
| Read-heavy, write-light? | Immutable snapshots or read-mostly sharing. | Local copies/snapshots if independence is needed. |
| Need crash/permission isolation? | Shared within a small trust domain. | Process/service boundary. |
| Sensitive to communication latency? | Shared memory can avoid IPC/network. | Messaging may be fast enough or boundaries are required. |
| Long-lived and durable data? | Shared durable store with transactions. | Service owns the data and exposes an API. |
| Many competing writers? | Only when contention and synchronization are controlled. | Partitioning or single-writer may fit better. |

Heuristics:

- If many parties only read, immutable sharing is usually simple.
- If many parties modify the same invariant, use transactions/locks or funnel writes to a single owner.
- If fault and privilege isolation are needed, process/service boundaries add value.
- If data is small, copying can reduce coupling and contention.
- If data is large, consider snapshots, COW, shared memory, or passing IDs instead of copying everything.

## 21. Context-based examples

### 21.1. Request counters

A statistics counter can use atomic increments if only a total is needed and it does not coordinate with multiple other fields. If the counter must reset alongside time windows with consistent snapshots, a protocol protecting reset/read or sharded counters aggregated later is needed.

### 21.2. Configuration cache

Create an immutable snapshot and publish a new version on reload. Current workers can finish with the old snapshot; new workers use the new snapshot. If configuration changes must take effect instantaneously, application-level transition rules or barriers are needed.

### 21.3. Shopping cart

A cart can be bound to a single owner per user/session for sequential updates. If multiple devices edit simultaneously, versions, optimistic concurrency, or a merge policy are needed. Isolating state inside one process does not resolve conflicts across devices.

### 21.4. UI and worker

The UI thread owns widget state. Background workers process images or read files and post results back to the UI via messages. Workers do not mutate widgets directly when the framework requires UI operations on the owning thread.

### 21.5. Shared memory between processes

One process writes to a shared memory region while another reads. This requires a clear layout/ABI, atomic flags or appropriate IPC primitives, buffer ownership, and crash recovery rules. Simply mapping the same memory region does not create synchronization.

### 21.6. Job processing workers

Each job has its own state and is assigned to one worker. If retries are possible, store version/status and an idempotency key. If multiple workers compete to claim jobs, storage needs atomic claims or leases/fencing.

## 22. Observing and diagnosing state issues

When concurrency bugs occur, gather evidence on **who accessed which state, in what order, and under whose ownership**.

| Symptom | Possible Cause | Data to Inspect |
| --- | --- | --- |
| Counter missing increments | Lost update or non-atomic operation | Writer count, update protocol, atomic/lock usage |
| State has invalid field combinations | Inconsistent read or unprotected invariant | Lock scope, transaction boundary, version |
| Requests read stale data | Stale snapshot/cache/replica | Version, cache age, consistency contract |
| Threads blocked for long periods | Lock contention or holding lock across I/O | Lock wait time, owner thread, critical section |
| Deadlock | Lock order cycle or mutual waiting | Thread dumps, lock graph, wait-for graph |
| Queue/mailbox grows continuously | Producer faster than consumer | Queue depth, age, processing rate, backpressure |
| Duplicate message processing | Retry, redelivery, or ambiguous timeout | Message ID, idempotency key, delivery attempts |
| Objects never freed | Multiple owners/references or missing cleanup | Retainer graph, lifecycle, subscriptions/registries |
| One actor/service overloaded | State partition hotspot | Key distribution, mailbox depth, CPU, latency |
| Isolated processes still conflict on data | Shared database/service lacks concurrency control | Transaction logs, row versions, conflicts/retries |

Useful logs should include request ID, entity/key ID, state version, owner/worker ID, message ID, operation, and commit outcome. Avoid logging sensitive payloads or entire state dumps unnecessarily.

## 23. Testing correctness of shared and isolated state

Concurrency testing must actively explore different execution schedules rather than running once and hoping races show up.

Techniques include:

- **Stress testing:** increase worker counts and update rates to expose contention or races.
- **Deterministic scheduling:** control yield/barrier points to reproduce specific orderings if the runtime supports it.
- **Race detectors:** detect certain unsynchronized conflicting memory accesses; detection coverage depends on the tool.
- **Invariant checks:** verify business conditions after every operation or transaction.
- **Fault injection:** stop workers/processes mid-step, induce timeouts, or send duplicate messages.
- **Version conflict tests:** have two callers update the same version concurrently to test conflict handling.
- **Lifecycle tests:** close sessions, cancel tasks, or restart processes and verify state and resources are cleaned up.

A test that reveals no race does not prove a protocol is correct. Combine reasoning about ownership, synchronization, and the memory model with multi-schedule testing.

## 24. Anti-patterns to avoid

- **Unowned global mutable state:** many components arbitrarily mutating the same data.
- **One global lock for everything:** creates unnecessary contention and coupling.
- **One lock for unrelated invariants:** causes independent operations to block one another.
- **Copying state without a version:** makes it easy to overwrite newer updates with stale snapshots.
- **Passing pointers across process boundaries:** addresses have no meaning in another address space.
- **Fire-and-forget messages for critical operations:** lacks confirmation, retry, or durability.
- **Unbounded actor mailboxes:** producers can grow memory without limit.
- **Assuming process isolation eliminates all races:** databases and services remain logically shared state.
- **Using atomics for multi-field invariants:** individual fields are atomic while combinations can be invalid.
- **Holding locks across network calls or callbacks:** increases deadlock risk and latency.
- **Using weak references for state needing clear ownership:** objects can vanish mid-use.
- **No cleanup when an owner terminates:** subscriptions, handles, or registries retain resources.

## 25. Designing state for a new feature

1. List the state to be stored and the lifetime of each part.
2. Identify the execution units that read or write state.
3. Write down business invariants and conditions that must never be violated.
4. Choose an owner for each state or partition.
5. Classify the data: immutable, mutable shared, local copy, durable store.
6. If shared mutable, choose locks/atomics/transactions and define critical sections.
7. If isolated, define messages/APIs, ownership transfer, and responses.
8. Specify consistency, versioning, retries, idempotency, and backpressure.
9. Design cleanup, cancellation, and recovery when an owner crashes.
10. Measure contention, copy cost, queue latency, memory, and throughput.
11. Test adverse schedules, duplicate messages, and mid-flight failures.
12. Document the state contract so other components do not access state outside the rules.

### 25.1. Sample ownership record

~~~text
State name:
Purpose:
Owner:
Readers:
Writers:
Mutability:
Lifetime:
Synchronization:
Consistency/version:
Transfer or message protocol:
Failure/recovery:
Cleanup:
Metrics and alerts:
~~~

This template ensures every region of state has a single accountable owner and an explicit access contract.

## 26. Common misconceptions to avoid

**"Shared state always requires locks."** No. Immutable data, atomic protocols, or other synchronization models may fit. However, mutable shared state still needs safe access rules.

**"Isolated state means no shared data."** No. Isolated domains can still share logical data via messages, databases, caches, or snapshots.

**"Process isolation eliminates race conditions."** No. It isolates address spaces, but processes can still compete over files, databases, sockets, or services.

**"An atomic counter is enough to protect an entire object."** No. Atomicity on one field does not protect multi-field invariants or object lifetime.

**"Message passing needs no synchronization."** No. Mailboxes, queues, transports, and durable stores still have their own ordering, concurrency, and failure semantics.

**"Copying a snapshot always solves consistency."** No. Snapshots can become stale and overwrite newer updates if version/conflict policies are missing.

**"An actor cannot suffer from races."** An actor can serialize processing of its internal state, yet external side effects, multiple actors writing to one store, and message retries still require control.

**"Using multiple processes is automatically safer."** Process boundaries increase isolation, but add IPC, serialization, failure modes, and operational cost.

## 27. Key takeaways

**Shared state** allows multiple execution units to observe or update the same logical state. It is convenient for common data, but mutable shared state requires synchronization, ownership, and clear invariants.

**Isolated state** places mutation rights inside an ownership domain. Other parties communicate via messages, commands, events, snapshots, or APIs. It reduces direct access and helps manage lifetimes, but requires handling communication, consistency, retries, and failures.

When choosing, focus on six questions:

1. **Who owns the state?** Who creates, modifies, reads, and frees it?
2. **How many writers are there?** Multiple direct writers or one owner receiving commands?
3. **Where do the invariants live?** One field, multiple fields, an object graph, or multiple services?
4. **What synchronizes access?** Locks, atomics, transactions, actor mailboxes, or message protocols?
5. **Which version do parties see?** Snapshots, versions, strong consistency, or eventual consistency?
6. **What happens on failure?** How are retries, duplicates, cancellation, owner crashes, and cleanup handled?

A good design usually combines private state, shared immutable data, and tightly controlled mutable sharing points. The goal is to clarify ownership and coordination so concurrent tasks preserve correct state in programs and software in general, independent of programming language.
