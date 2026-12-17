# Data Races and Inconsistent State Reads

When multiple threads or processes access the same data region concurrently, the outcome depends on the order of read and write operations. If operations are not coordinated properly, an update may be lost, a thread may see a stale value, or a program may read a partially valid state. These issues are commonly referred to collectively as **race conditions**, **data races**, and **inconsistent state reads**.

This is not merely a problem of "two threads writing one variable." One thread can write two related fields while another thread reads in between; the CPU or compiler may reorder operations under execution environment rules; and a value written by one thread is not guaranteed to be observed in the order another thread expects without an appropriate synchronization mechanism.

This lesson belongs to the **Memory Models** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here means the runtime of programs and software in general, not tied to a single programming language. The principles apply to threads within one process, shared memory across processes, and runtimes with multiple execution units; exact guarantees depend on architecture, operating system, and platform memory model.

## 1. Why Does Data Contention Happen?

In a concurrent program, multiple execution units can progress interleaved or run in parallel:

- One thread updates an order's status.
- Another thread reads the status to answer a query.
- A worker updates a shared counter.
- One process writes a payload to shared memory while another process reads it.
- A background task modifies configuration while incoming requests use that configuration.

If related operations lack coordination rules, outcomes can change with execution schedules. One run may succeed, another fail; bugs may appear only under high load or on a different CPU.

A simple example:

```text
Initial value: counter = 10

Thread A: read counter       -> 10
Thread B: read counter       -> 10
Thread A: compute 10 + 1     -> 11
Thread B: compute 10 + 1     -> 11
Thread A: write counter = 11
Thread B: write counter = 11

Final result: 11
Expected result after two increments: 12
```

Both threads performed an increment, yet one update was overwritten. This is a **lost update**—a type of bug caused by improper access coordination.

## 2. Distinguishing Race Conditions and Data Races

The two terms are related but not completely synonymous.

### 2.1. Race Condition

A **race condition** is a bug where program outcome or behavior depends on the relative order or timing of concurrent events. Changing execution conditions can change the result.

Race conditions can appear at many levels:

- Two threads updating the same variable.
- One thread checking a condition and acting on a resource while another thread alters the condition in between.
- Two processes sending requests in different orders.
- A callback arriving after the object it references has ended its lifetime.

### 2.2. Data Race

A **data race** occurs when execution threads access the same memory location in a conflicting manner—typically with at least one write—without an appropriate synchronization/ordering relationship under the applicable memory model.

In some memory models, an unsynchronized data race can strip away all guarantees on program behavior. For example, some languages and runtimes specify data races as severe errors at the execution-model level; other platforms define different behavior. Therefore, you should never deduce one fixed outcome merely from "two threads accessing concurrently."

### 2.3. Can a Race Condition Exist Without a Data Race?

Yes. Two threads can use individual atomic operations and therefore have no data race on those variables, yet the algorithm can still fail because business-logic ordering is uncoordinated.

For example, one thread checks remaining tickets and sees 1, then another thread also checks and sees 1; both use an atomic operation to decrement the count. Each individual read/write may be atomic, yet without a check-and-decrement as an atomic transaction, both can claim the last ticket.

Conversely, a race condition can also occur across files, sockets, queues, or external state—not necessarily as a data race on a memory address.

| Concept | Focus | Example |
| --- | --- | --- |
| Race condition | Outcome depends on order/timing of events | Two requests competing for the last resource |
| Data race | Unsynchronized conflicting memory accesses per model | One thread writes a variable while another reads without synchronization |
| Lost update | One update is overwritten by another update | Two threads both read 10 and both write 11 |
| Inconsistent read | Reader observes a state violating invariants | Reading new balance paired with old transaction version |

## 3. Atomicity, Visibility, and Ordering

To understand why a thread can observe a wrong state, distinguish three properties.

### 3.1. Atomicity

An atomic operation is observed as an indivisible unit per primitive or platform guarantees. With an atomic operation on a variable, threads do not see a "half-operation" state under defined semantics.

Atomicity does not mean a sequence of multiple operations becomes a transaction. For example, reading a variable, checking a condition, and writing a variable are three operations; making each individually atomic does not make the whole sequence atomic.

### 3.2. Visibility

Visibility describes whether and when a value written by one thread can be observed by another thread under the memory model.

CPUs have caches, write buffers, and optimization mechanisms; compilers can also hold values in registers or transform operations if permitted by the execution model. Hardware cache coherence maintains certain consistency rules among caches, yet does not automatically create every synchronization relationship a program needs.

To publish data from one thread to another, use synchronization mechanisms with visibility guarantees, such as mutexes, atomics with suitable ordering, or message passing per system contract.

### 3.3. Ordering

Ordering specifies which memory operations must be observed before or after other operations.

For example, Thread A writes `payload` and sets a `ready` flag. Thread B sees `ready` and reads `payload`. If the memory model does not guarantee publication order, B can see the new flag without yet seeing the matching `payload`.

What must be guaranteed is not just "data was written" and "flag was written," but that **payload is published before the receiver acts on that flag**.

### 3.4. Summary Table

| Property | Question | Commonly Used Mechanisms |
| --- | --- | --- |
| Atomicity | Can the operation be observed partially? | Atomic operations, locks, transactions |
| Visibility | Does another thread see the published update? | Mutex unlock/lock, release/acquire, message passing |
| Ordering | Are operations observed in the required order? | Synchronization, memory barriers, atomic ordering |

The three properties are related but do not substitute for one another. An operation can be atomic without suffices to publish a group of data; a value may eventually become visible while cross-field ordering remains broken.

## 4. Inconsistent State Reads

Business state often comprises multiple interrelated fields. If one thread updates those fields while another thread reads them, the reader can observe a combination of values that never represented a complete state the application intended to publish.

For example, an account record holds:

```text
balance = 100
version = 7
```

Thread A updates a new transaction:

```text
balance = 80
version = 8
```

If Thread B reads between the two writes, it might observe:

```text
balance = 80
version = 7
```

This combination does not reflect a valid snapshot under the application's invariant.

### 4.1. What Is an Invariant?

An **invariant** is a condition that must always hold at points where state is published as valid.

Examples:

- Inventory count is non-negative.
- Balance and transaction version must match.
- Status `COMPLETED` is published only after results are saved.
- If flag `ready` is true, all mandatory configuration must be initialized.
- The sum of items in a record must equal the published total.

An update operation may temporarily pass through intermediate states inside a critical section. What matters is that other threads must never observe that state as a complete snapshot.

### 4.2. Reading Field by Field Does Not Create a Snapshot

If a reader fetches each field individually without a synchronization mechanism, reads can come from different points in time. Even if reading each single field is atomic, the overall record can still be inconsistent.

To read a valid snapshot, you need a mechanism ensuring the reader sees the whole group of fields from the same version, such as:

- A read/write lock or mutex protecting the entire group of fields.
- Copying a snapshot under a lock and processing outside the lock.
- Immutable snapshots publishing a pointer/handle to the new version safely.
- Version counters / seqlocks when the platform and memory model properly support the required guarantees.

## 5. Lost Updates: Overwritten Modifications

Lost updates typically appear when a read-modify-write sequence is not executed as an atomic unit.

Suppose `counter` starts at 5:

```mermaid
sequenceDiagram
    participant A as Thread A
    participant M as Counter memory
    participant B as Thread B
    A->>M: Read 5
    B->>M: Read 5
    A->>A: Compute 5 + 1 = 6
    B->>B: Compute 5 + 1 = 6
    A->>M: Write 6
    B->>M: Write 6
    Note over M: Result is 6, whereas 7 was expected
```

### 5.1. Why Do Locks or Atomic Read-Modify-Write Solve This?

**Using a mutex:** each thread must acquire the lock before reading, computing, and writing. Another thread cannot execute the same operational region until the lock is released.

**Using atomic read-modify-write:** a primitive such as atomic fetch-add performs the increment as an atomic operation per platform contract. Each increment applies based on the preceding value.

Which approach to choose depends on the goal. Mutexes suit updating multiple fields or protecting large invariants; atomic read-modify-write suits simple updates on one value when its semantics suffice.

### 5.2. Individual Atomics Do Not Protect Multi-Field Invariants

If balance, version, and transaction status must change together, making each field individually atomic does not ensure a consistent snapshot. You need a coordination mechanism covering the entire group of fields or a versioning protocol.

## 6. Check-Then-Act and TOCTOU

A common form of race condition is **check-then-act**: the program checks a condition and then performs an action, yet the state can change between the two steps.

Example:

```text
if file exists:
    open file and write data
```

One thread may check that the file exists, but before opening it, another thread deletes or replaces the file. The state at check time no longer holds when the action occurs.

This phenomenon is commonly called **TOCTOU (time-of-check to time-of-use)**.

Other examples:

- Checking available seats before booking a seat.
- Checking access permissions before acting on a mutable resource.
- Checking queue capacity before writing while another producer does the same.
- Checking an object is not destroyed before using it while another thread can destroy it.

### How to Handle It

- Combine check and action into a single atomic operation if provided by the system.
- Hold a lock across the entire check-and-act region.
- Use OS APIs that perform the conditional operation directly instead of splitting check and act.
- Use transactions or compare-and-swap loops where appropriate.
- Use stable handles/identifiers and check versions to avoid operating on a replaced resource.

Avoid holding locks across slow I/O or lengthy operations if another protocol can be designed; doing so increases contention and deadlock risk.

## 7. Happens-Before: Deterministic Relationships Between Operations

To state that a write operation is published to a read operation, many memory models use **happens-before** or an equivalent synchronization relationship.

If operation A happens-before operation B, the execution model guarantees B observes A's effects per defined rules. This is a relationship of ordering and observability, not necessarily stating that A and B occur close together in wall-clock time.

### 7.1. Intra-Thread Relationships

Operations within a single thread have ordering defined by that thread's execution rules. However, the compiler and CPU can optimize or reorder internally if observable results still satisfy the memory model for valid programs.

### 7.2. Relationships via Mutex

A common pattern:

1. Thread A acquires the mutex.
2. A writes shared data.
3. A releases the mutex.
4. Thread B acquires the same mutex afterward.
5. B reads the data.

Unlock/lock under the primitive's contract creates a synchronization relationship: data A published before releasing the lock is seen by B after acquiring the lock.

### 7.3. Release/Acquire Relationships

Some atomic models provide a **release/acquire** pair:

- Writer executes a store with release semantics after writing `payload`.
- Reader executes a load with acquire semantics and observes the corresponding published value.
- Operations before the release are published to operations after the acquire per model relationships.

Conceptual pseudocode:

```text
Writer:
    payload = new_data
    ready.store(true, RELEASE)

Reader:
    if ready.load(ACQUIRE) == true:
        process(payload)
```

This example holds only when the atomic API and memory ordering genuinely create a matching release/acquire relationship. An ordinary flag or volatile operation does not automatically substitute for a synchronization mechanism.

### 7.4. Memory Barriers / Fences

Barriers or fences constrain reordering of memory operations under architectural/model rules. They are typically building blocks inside low-level synchronization primitives.

Do not insert fences arbitrarily to "fix races." Without a clear protocol specifying writers, readers, atomicity, and ordering, a lone fence may fail to solve the problem. Prefer high-level synchronization primitives with clear contracts.

## 8. Cache Coherence Does Not Replace Synchronization

On multi-core systems, each CPU may have private caches. **Cache coherence** maintains certain consistency rules when multiple caches hold copies of the same cache line.

However, coherence does not automatically solve:

- Multi-step read-modify-write sequences.
- Snapshots spanning multiple fields that must change together.
- Publication order between payload and status flag.
- Object ownership rules.
- Business-logic race conditions.

For example, cache coherence may help cores eventually see the same value of a variable, yet it does not stop two threads from both reading 5 and writing 6. The outcome can still be a lost update.

Therefore, distinguish **cache coherence** from **program synchronization**. Coherence is part of the hardware foundation; synchronization defines how the application coordinates accesses to preserve invariants.

## 9. Torn Reads and Torn Writes

A value stored via multiple operations or multiple hardware units can be read/written partially if the platform does not guarantee atomicity for that size and alignment.

For instance, a 64-bit value on an environment guaranteeing atomicity only for 32-bit operations can be written in two halves. A reader might see the new upper half and the old lower half—a value never completely published by the writer.

This phenomenon is commonly called **torn read/write**.

### 9.1. When Must You Care?

- Data fields wider than the platform-guaranteed atomic width.
- Data not aligned per requirements.
- A multi-field structure read while a writer updates it.
- Shared memory regions accessed by processes/devices with different access rules.
- Read/write protocols spanning multiple words without versions or locks.

You cannot assume all 64-bit reads are atomic or non-atomic across every platform. Rely on architecture, alignment, APIs, and documented memory models.

### 9.2. How to Prevent Torn Accesses

- Use atomic types/primitives guaranteed for the required size.
- Align data per platform requirements.
- Protect with an appropriate mutex or lock.
- Use versioned snapshots or double buffering when consistent multi-field reads are needed.
- For devices or specialized shared memory, follow platform-mandated access protocols.

## 10. Mutexes and Read-Write Locks

### 10.1. Mutex

A mutex protects a critical section. Only the lock owner can execute the protected operations per the primitive's rules; other threads must wait or handle timeouts per policy.

Pseudocode:

```text
lock(state_mutex)
    state.balance = new_balance
    state.version = state.version + 1
    state.status = new_status
unlock(state_mutex)
```

Reader uses the same mutex:

```text
lock(state_mutex)
    snapshot = copy(state)
unlock(state_mutex)

process(snapshot)
```

Copying a snapshot under the lock lets the reader receive a group of fields from a single consistent state. Heavy processing runs after releasing the lock to shorten lock hold times.

### 10.2. Read-Write Lock

A read-write lock allows multiple concurrent readers when no writer holds it; writers require exclusive access. It can be useful when reads are frequent and writes are rare.

Trade-offs:

- Readers can run in parallel when there are no writers.
- Writers must wait for active readers to finish.
- Depending on policy, continuous readers can starve writers, or vice versa.
- Lock management overhead can exceed a simple mutex for very short critical sections.

Read-write locks help only when workloads genuinely have heavy reads and sparse writes; do not pick one solely because reader count is large.

## 11. Atomic Operations and Compare-and-Swap

Atomic operations let a value be updated without a competing update interleaving mid-operation.

### 11.1. Atomic Increment

Instead of reading, adding one, and writing, an atomic increment/fetch-add primitive guarantees each increment applies distinctly.

```text
atomic_counter.fetch_add(1)
```

### 11.2. Compare-and-Swap (CAS)

CAS compares the current value with an expected value; if equal, it replaces it with a new value as an atomic operation. If unequal, the operation fails and the caller can re-read, recompute, and retry.

```text
repeat:
    old = atomic_value.load()
    new = calculate(old)
until atomic_value.compare_exchange(old, new)
```

CAS underlies several lock-free structures, though retry loops can burn CPU under high contention. CAS on a single field also does not automatically protect multi-field invariants.

### 11.3. The ABA Problem

In some algorithms, CAS can see a value return to the exact old value even though intermediate state changed. For example, a pointer valued A changes to B and back to A; comparison sees only A and fails to detect the change history. This is the **ABA problem**.

Solutions include attaching a version/tag to the value, hazard pointers, epoch-based reclamation, or other ownership mechanisms. These solutions carry their own costs and constraints; not every CAS requires ABA mitigation, yet CAS-based data structures must assess this risk.

## 12. Safe Publication: Publishing Data After Initialization

An object or data structure should only be published to other threads after full initialization and via a synchronization mechanism ensuring readers observe the required fields.

Conceptually unsafe example:

```text
shared_config = allocate()
shared_config.ready = true
shared_config.endpoint = endpoint_value
shared_config.timeout = timeout_value
```

If a reader sees `ready` before the remaining fields are published in order, it may use an incomplete configuration.

Safer pattern:

```text
config = allocate_private()
config.endpoint = endpoint_value
config.timeout = timeout_value
config.ready = true

publish_with_release(shared_config, config)
```

The reader fetches the configuration with a matching acquire operation before using its fields:

```text
config = load_with_acquire(shared_config)
if config != null:
    use(config.endpoint, config.timeout)
```

This pseudocode illustrates the principle. In real systems, use the platform's synchronized publish and load APIs, and manage lifetimes so the object is not destroyed while readers still use it.

## 13. Immutable Snapshots and Copy-on-Write

One way to reduce contention is to avoid mutating a structure currently used by many readers in place. Instead:

1. The writer creates a new snapshot in a private region.
2. The writer populates all fields completely.
3. The writer publishes a reference to the new snapshot via a safe synchronization mechanism.
4. Readers grab the current snapshot reference and only read.
5. Old snapshots are reclaimed only once no readers use them anymore.

Advantages:

- Readers do not need long locks to read multiple fields.
- Each reader sees an immutable version.
- Writers do not alter data underneath active readers.

Trade-offs:

- Multiple versions may coexist in memory simultaneously.
- Old snapshot lifecycle management is required.
- Copying large structures can consume CPU and memory.
- Concurrent writers must still be coordinated if multiple updaters exist.

Copy-on-write and immutable snapshots fit configurations, routing tables, or metadata that is read-heavy and rarely updated. They do not naturally fit huge, continuously mutating data.

## 14. Seqlocks / Version Counters: Detecting Modified Snapshots

A **sequence lock (seqlock)** or version-counter protocol lets readers read without holding an exclusive lock for long, then verify whether a writer altered the data during the read.

Conceptual model:

1. Writer marks the version as updating (e.g., an odd number).
2. Writer writes the data fields.
3. Writer increments the version to a completed state (e.g., an even number).
4. Reader reads the version beforehand.
5. If the version indicates updating is in progress, the reader retries.
6. Reader copies the fields.
7. Reader reads the version afterward; it accepts the snapshot only if the before and after versions match and indicate a completed state.

```text
Writer:
    serialize_writers()
    version = version + 1      // mark write in progress
    update(fields)
    version = version + 1      // publish completed version

Reader:
    repeat:
        v1 = read_version()
        if v1 is updating:
            retry
        snapshot = copy(fields)
        v2 = read_version()
    until v1 == v2 and v2 is stable
    use(snapshot)
```

Seqlocks can be effective when reads vastly outnumber writes and readers can retry. However:

- Writers usually must be serialized.
- Readers may retry repeatedly if writers update continuously.
- Exact ordering and atomicity are required for both version and data.
- Not all languages/runtimes permit readers to read ordinary data while a writer modifies it without a data race; implementations must adhere to the specific memory model.
- Unsuitable if readers cannot tolerate retries or if data contains resources that cannot be copied safely.

This is a low-level design pattern; if the runtime offers an official snapshot or lock primitive, prefer supported APIs.

## 15. Message Passing: Reducing Shared State

Instead of having many threads read/write a structure directly, data ownership can be assigned to a single worker while other threads send messages.

Example:

```text
Request handlers --messages--> State owner / actor
                                  |
                                  +-- update state sequentially
                                  +-- return result
```

If only one worker owns the state, updates can be processed sequentially inside that worker. Other components do not directly mutate shared data.

Advantages:

- Fewer memory regions requiring locks.
- Clearer ownership and update ordering.
- Easier message logging and reproduction of certain bugs.

Trade-offs:

- Queues can become bottlenecks.
- Must handle backpressure, timeouts, retries, and duplicate messages.
- Payloads may require copying or serialization.
- A single state owner can cap throughput unless data is partitioned.

Message passing does not eliminate race conditions everywhere; it shifts coordination boundaries and can reduce direct memory sharing.

## 16. Sharing Across Processes and Devices

Similar principles apply when sharing data beyond a single process:

- Two processes mapping shared memory.
- Processes sending data over pipes, sockets, or message queues.
- CPUs and DMA devices accessing buffers concurrently.
- A system component writing data into a ring buffer for another component to consume.

For cross-process shared memory, inter-process synchronization primitives and memory-region lifecycle rules are needed. Mutexes operating solely inside one process's private memory do not automatically protect data for another process.

For DMA or devices, cache maintenance, memory barriers, and ownership rules per architecture/driver may also be required. The CPU seeing data in cache does not necessarily mean a device sees the same data if the platform requires separate synchronization operations.

Do not mechanically apply thread mutex examples to every device; follow the contracts of the driver, bus, and hardware architecture.

## 17. Design Principles to Avoid Contention and Races

Practical guidelines:

1. **Minimize shared mutable state:** immutable data or single-owner data is easier to coordinate.
2. **Define invariants:** explicitly document which fields must change together and which conditions must always hold.
3. **Choose the right synchronization scope:** locks must protect the entire sequence requiring atomicity, not just one write.
4. **Keep critical sections short:** avoid I/O, sleeping, or uncontrolled callbacks while holding a lock.
5. **Use atomics for simple operations:** do not substitute individual atomics for multi-field transactions.
6. **Publish data after initialization:** use release/acquire, mutexes, or equivalent primitives.
7. **Manage lifetimes:** readers must not use objects after writers destroy or reuse their containers.
8. **Avoid unordered nested locks:** establish lock ordering to reduce deadlocks.
9. **Control retries:** CAS or snapshot retry loops need observability and starvation considerations.
10. **Prefer runtime-supported primitives:** avoid building custom memory barriers or lock-free algorithms unless justified and properly verified.

## 18. End-to-End Example: Updating Order Status

Suppose an order management service stores these fields:

```text
OrderState:
    status
    paid_amount
    version
    updated_at
```

A payment worker updates the state; another worker reads it to answer queries; a third worker emits an event when the order completes.

### 18.1. Inconsistent Read Bug

The writer updates:

```text
paid_amount = 100
status = COMPLETED
version = 12
```

If a reader reads in between, it might see `status = COMPLETED` alongside `paid_amount = 80` and `version = 11`. A system emitting an event immediately upon seeing the new status might publish incomplete data.

### 18.2. Protecting with a Mutex

The writer locks state, updates the entire group of fields, and releases the lock. Readers acquire the same lock to copy a snapshot. The event publisher receives a snapshot only after the writer finishes.

### 18.3. Protecting with Immutable Snapshots

The writer creates a complete `OrderState` version 12 and publishes the new snapshot. Readers keep using the old snapshot or fetch the new snapshot, each snapshot being immutable and self-consistent. Old versions are reclaimed once no readers reference them.

### 18.4. Protecting with Message Passing

A state owner receives payment messages, checks versions, updates state sequentially, and emits completion events after the new state is published. Readers query via an API or snapshots provided by the owner.

### 18.5. Which Approach to Choose?

| Condition | Option to Consider |
| --- | --- |
| Infrequent updates, small data, many readers | Mutex or immutable snapshot |
| Single independent counter | Atomic increment |
| Multiple fields needing to change as one state | Mutex / transaction / versioned snapshot |
| Multiple components sending requests, desiring one state owner | Message passing / actor |
| Very heavy readers, rare writers, retries acceptable | Seqlock / versioned snapshot if permitted by memory model |

What matters is not choosing the most complex primitive, but guaranteeing readers only ever observe valid states satisfying business invariants.

## 19. Diagnosing and Testing Race Conditions

Race conditions are hard to reproduce because schedules shift with load, CPUs, I/O timing, and cache state. Combine multiple approaches:

| Method | What It Finds | Limitations |
| --- | --- | --- |
| Code review of read/write paths | Shared mutable state regions and missing synchronization | Can miss rare execution paths |
| Stress / concurrency tests | Bugs surfacing when many threads run concurrently | Does not guarantee reproducing every schedule |
| Thread / data race detectors | Conflicting accesses per tool's recognized model | Has overhead and platform limits; does not catch all business races |
| Logging with correlation / version | Event ordering and anomalous snapshots | Logging itself can perturb timing |
| Invariant assertions | Invalid states at runtime | Detects only if faulty path executes |
| Model checking / schedule exploration | Specific interleavings and race states | Can be effort-intensive and bounded in model size |
| Lock / contention profiling | Contention hotspots and lock wait times | Does not prove correctness by itself |

### 19.1. Analysis Checklist

1. List memory regions accessed by multiple threads/processes.
2. For each field, identify readers, writers, and read-modify-write operations.
3. Identify invariants across fields and across business steps.
4. Check synchronization primitives and happens-before relationships.
5. Verify data is published only after full initialization.
6. Check lifetimes: can an object be freed or reused while a reader uses it?
7. Build stress tests with varied interleavings, delays, and fluctuating loads.
8. Inspect logs by version/correlation ID to trace snapshots and event order.
9. Measure contention, retries, and tail latency after adding synchronization.

### 19.2. Distinguishing Data Races from Business Races

A detector may report zero errors when all variables are atomic or properly locked, yet business logic can still fail due to check-then-act, message ordering, or non-atomic transactions. Conversely, a detector may flag a data race in an area developers thought was "just reading temporary status." Examine both the memory model and business invariants.

## 20. Common Misconceptions

**"Race condition and data race are the exact same concept."** Not quite. Data race concerns unsynchronized conflicting memory accesses; race condition is broader and can occur at business or event levels.

**"Atomics are enough to protect any state."** Incorrect. Atomics for one variable do not turn a multi-field sequence into a transaction.

**"Cache coherence guarantees a program has no races."** Incorrect. Coherence does not replace application-level synchronization and invariants.

**"The other thread will eventually see the data, so ordering isn't needed."** Incorrect. Readers can act before data is published in the right order.

**"Reading field by field yields a snapshot."** Incorrect. Fields can be read from different instants, producing invalid combinations.

**"Adding a memory barrier somewhere will fix the bug."** Uncertain. Barriers must sit inside a valid synchronization protocol; a standalone fence does not create ownership or atomic transactions.

**"Using a mutex is always slow."** Incorrect. Mutexes have overhead, yet can be simpler and faster than complex lock-free algorithms, especially under low contention.

**"Lock-free means starvation or heavy retries cannot happen."** Incorrect. Lock-free typically guarantees system-wide progress at some level by definition; an individual thread may still retry repeatedly.

## 21. Self-Check

**Question 1.** Two threads increment a counter by reading, adding one, and writing. Why can the outcome miss an increment?

**Answer:** Both can read the same old value and write the exact same new value. This is a lost update caused by a non-atomic read-modify-write.

**Question 2.** If every field in a structure is atomic, is a reader guaranteed a consistent snapshot of the whole structure?

**Answer:** No. The reader can read fields from different versions. Synchronization or a snapshot/version protocol for the whole group is needed.

**Question 3.** Can a race condition occur without a memory data race?

**Answer:** Yes. For instance, two requests both pass a resource-availability check and both execute an action; individual operations may be atomic yet the business sequence is uncoordinated.

**Question 4.** A writer writes `payload` and sets a `ready` flag. A reader sees `ready` but `payload` is wrong. Which property is at fault?

**Answer:** Likely an ordering/visibility issue due to missing release-acquire publication or equivalent synchronization.

**Question 5.** Why can check-then-act cause TOCTOU?

**Answer:** The checked state can be altered before the action takes place. Check and action must be combined into one atomic operation or protected across the whole block by a synchronization protocol.

**Question 6.** When are immutable snapshots useful?

**Answer:** When data is read frequently, updated infrequently, and new versions can be created and safely published; readers never observe a structure mid-modification.

**Question 7.** Does cache coherence replace mutexes or atomic ordering?

**Answer:** No. Coherence enforces rules across hardware caches, yet does not automatically protect read-modify-writes, multi-field snapshots, or business invariants.

**Key Takeaway:** A **race condition** is an issue where outcomes depend on order/timing; a **data race** is an unsynchronized conflicting memory access under the applicable model. To prevent inconsistent state reads, guarantee **atomicity**, **visibility**, and **ordering**, while protecting invariants and data lifetimes. Mutexes, atomic operations, release/acquire, immutable snapshots, and message passing are distinct tools; pick the simplest mechanism that guarantees readers only ever observe valid states in program and software runtimes in general.
