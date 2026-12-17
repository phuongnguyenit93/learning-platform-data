# Race Conditions and Execution-Order-Dependent Outcomes

When multiple threads, processes, or tasks progress together, their operations can interleave in many ways. If the observed outcome changes depending on that interleaving order, the system may suffer from a **race condition**. A counter may lose an increment; two requests may both create the same record; one component may close a resource right while another component is still using it; or an authorization check may become stale before the actual action takes place.

Race conditions are not unique to one language or one CPU type. They appear anywhere multiple activities interact with shared state: inside a multi-threaded process, across processes, in an event loop with asynchronous callbacks, across networked services, or between software and hardware devices.

This lesson belongs to the **Concurrency and Parallelism** chapter of **RUNTIME_FUNDAMENTALS**: exploring the runtime of programs and software in general, independent of any specific programming language. The focus is on understanding how execution order affects outcomes, distinguishing race conditions from data races, and choosing coordination mechanisms suited to the system's contract.

## Learning objectives

After this lesson, learners can:

1. Explain race conditions and why interleaving order can change outcomes.
2. Distinguish concurrency, parallelism, race conditions, and data races.
3. Describe interleavings of read, compute, write, and check-then-use actions.
4. Identify lost updates, check-then-act, TOCTOU, double processing, and use-after-close.
5. Explain the roles of atomicity, visibility, ordering, and happens-before relationships.
6. Choose mutexes, atomic operations, message passing, transactions, or other mechanisms to protect invariants.
7. Analyze races within a single process and races across multiple processes/services.
8. Design tests and observability to detect timing- or order-dependent bugs.
9. Evaluate the limitations of merely increasing trial runs or using atomics for a single variable.

## 1. What is a race condition?

A **race condition** is a situation where a system's outcome or behavior depends on the order, timing, or interleaving of activities that can occur concurrently. A race often arises when multiple activities read, modify, or make decisions based on shared state without a sufficiently strong coordination protocol.

The word "race" suggests activities competing to affect state or gain execution access first. However, a race condition does not necessarily mean two instructions execute at the exact same instant on two CPU cores. Merely having steps of two activities able to interleave in different orders and produce different outcomes is enough for a race to occur.

### 1.1. Counter example

Suppose two tasks both increment a counter from 10 to 11. Conceptually, the increment may consist of three steps: reading the value, computing the new value, and writing it back.

```text
Initial value: counter = 10

Task A: read counter -> 10
Task B: read counter -> 10
Task A: compute 10 + 1 -> 11
Task B: compute 10 + 1 -> 11
Task A: write counter = 11
Task B: write counter = 11

Final value: 11
Expected result if both increments were recorded: 12
```

Both tasks performed the increment, yet one update was overwritten. This is a **lost update**, a common form of race condition.

### 1.2. Parallelism is not required for a race

On a single-core CPU, the scheduler can pause Task A after A reads data, run B, and then return to A. This ordering still produces the faulty interleaving.

Across multiple cores, operations can genuinely execute in parallel, yet the core issue remains the relationship between operations and shared state.

### 1.3. Order-dependent outcomes

```mermaid
sequenceDiagram
    participant A as Task A
    participant S as Shared state
    participant B as Task B
    A->>S: Read value 10
    B->>S: Read value 10
    A->>S: Write value 11
    B->>S: Write value 11
    Note over S: One update is overwritten
```

The diagram shows one possible interleaving. If B only started after A finished writing, the result would be 12. Two different execution schedules produce different outcomes from identical initial inputs.

## 2. Concurrency, parallelism, and race conditions

These concepts are related but not synonymous.

- **Concurrency:** multiple activities have overlapping execution lifetimes; the system coordinates their progress, either interleaved on one core or running across multiple cores.
- **Parallelism:** multiple activities are genuinely executed at the same time on different processing resources.
- **Race condition:** outcome or behavior depends on the order/timing of interactions between activities.
- **Data race:** a category of concurrent memory accesses that violates the memory model's synchronization rules.

| Concept | Core Question | Can it occur on a single core? |
| --- | --- | --- |
| Concurrency | How can activities make interleaved progress? | Yes. |
| Parallelism | Do activities run at the same time on multiple processing units? | No, in the sense of physical simultaneous execution. |
| Race condition | Does interaction order change the outcome? | Yes. |
| Data race | Are there conflicting memory accesses lacking a recognized synchronization relationship? | Yes, if activities are interleaved and the memory model treats them as conflicting. |

A program running on multiple cores does not necessarily have races if state is partitioned or properly synchronized. A single-core program can still have races if callbacks, signals, interrupts, or tasks are interleaved.

## 3. How do race conditions and data races differ?

The two terms are often used interchangeably in conversation, but they are not identical.

### 3.1. Race condition is the broader concept

A race condition describes a bug at the behavior or outcome level. It can involve:
- Shared memory.
- Order of operations on files or resources.
- Multiple requests updating the same record.
- Authentication state and access permissions.
- Sequence of events in a protocol.
- Asynchronous tasks and callbacks.
- Multiple services processing the same job.

Not every race condition is a data race in the memory-model sense.

### 3.2. Data race is a specific case

Data race usually refers to the situation where:
1. Two or more threads access the same memory location.
2. At least one access is a write.
3. The accesses are not coordinated by a synchronization mechanism recognized by the memory model.

Exact rules depend on the platform. In some models, a data race renders program behavior undefined or removes guarantees. In other models, rules for unsynchronized access are defined separately. Therefore, rely on the contract of the specific runtime, API, and memory model.

### 3.3. Race conditions without data races

For example, two requests both check that an account has enough balance and both submit a debit command. Each database read/write may be handled validly by the database engine, yet if check and update are not enclosed in a transaction or atomic operation, both requests can pass the check.

This is a business-level race condition even if the application has no data race in RAM.

### 3.4. Data races can cause unexpected outcomes

If a program accesses memory without synchronization in violation of the memory model, the compiler or CPU can apply optimizations and reorderings that the program cannot rely upon. Faulty behavior is not just "one lost write"; it can include stale values, inconsistent state, or unspecified behavior.

Do not conclude there is no data race merely because test runs appear to produce the right answer.

## 4. Common types of race conditions

### 4.1. Lost update

Two activities both read an old value, independently compute a result, and write back. The later write can overwrite the earlier update.

Examples:
- Two workers both incrementing inventory counts.
- Two requests updating a balance based on a stale snapshot.
- Two tasks writing back configuration from previously read copies.

### 4.2. Check-then-act

An activity checks a condition and then acts. State can change between the two steps.

```text
if resource_is_available():
    use_resource()
```

If another task claims the resource after the check but before `use_resource` runs, the condition no longer holds. An atomic check-and-claim operation or a lock spanning both steps is needed.

### 4.3. TOCTOU

**TOCTOU** (*time-of-check to time-of-use*) is a form of check-then-act in which the checked state or object can change before it is used.

Examples:
- Checking that a file path is safe, then opening the path; the target at that path may have been swapped.
- Checking access permissions, then performing an operation after permissions or the target object changed.
- Checking a record version and overwriting with stale data.

Mitigation is binding check and action into a single atomic operation or using a stable handle/identifier pointing to the exact checked object. Specific implementation depends on APIs and system capabilities.

### 4.4. Double processing

Two workers both claim or believe they own a job, resulting in duplicate processing.

Examples:
- Two consumers pulling the same job due to a non-atomic claim mechanism.
- A message redelivered after a timeout even though the first worker already processed it.
- A retry occurring when a response is lost while the original operation succeeded.

In distributed systems, "no response received" never proves "the operation did not happen." Idempotency keys, leased claims, deduplication, or appropriate transactions are required.

### 4.5. Close/use resource race

One thread closes a file, socket, or object while another thread is reading/writing. The active operation may fail or inadvertently operate on a handle already reused for another object.

An ownership and shutdown protocol is needed: reject new operations, wait for active borrowers to finish, and only then close the resource.

### 4.6. Publication race

One task publishes a reference to an object before initialization finishes. Another task observes the reference and reads incomplete state.

For example, a registry receives a new object before required fields are populated. Consumers querying the registry may receive a half-initialized object.

The fix is completing initialization prior to publication and using a synchronization mechanism guaranteeing visibility per the memory model.

### 4.7. Summary table

| Race Pattern | Situation | Typical Consequence |
| --- | --- | --- |
| Lost update | Overwriting updates based on stale data. | Lost changes. |
| Check-then-act | Condition changes between check and action. | Using an unavailable or unauthorized resource. |
| TOCTOU | Target object/state changes after validation. | Operating on the wrong object or invalid state. |
| Double processing | Two workers process the same unit of work. | Duplicate transactions/commands executed. |
| Close/use race | Closing a resource while users remain active. | I/O errors, wrong handles, or inconsistent state. |
| Publication race | Reference published before initialization completes. | Consumers read partially initialized state. |

## 5. Why is execution order non-fixed?

Actual execution order depends on many factors:
- The scheduler and scheduling policies.
- CPU core count and system load.
- Timers, interrupts, and wake-up events.
- When I/O completes.
- Cache misses, page faults, and memory contention.
- Lock contention and hold durations.
- Runtime task schedulers and event loops.
- Garbage collection, allocations, and runtime safepoints.
- Network, database, or external service latency.

A minor change such as adding logs, attaching a debugger, changing optimization flags, or increasing load can alter the schedule. That is why race conditions are often hard to reproduce: a bug may depend on a rare interleaving.

### 5.1. Interleaving

**Interleaving** is the interleaved sequence of steps across multiple activities. Suppose two activities A and B each have three steps:

```text
A1: read state
A2: compute new value
A3: write state

B1: read state
B2: compute new value
B3: write state
```

If all steps of A finish before B, the outcome can differ from schedule A1, B1, A2, B2, A3, B3. Not every interleaving is valid; locks, atomic operations, happens-before relationships, and other constraints restrict allowed schedules.

### 5.2. A bug may only appear under load

With only one request, there are no competing activities so execution paths look stable. Under many requests, processing spans overlap and race windows open. Higher load can increase the probability of a buggy interleaving, though not always linearly.

### 5.3. Logging can change timing

Adding logs, breakpoints, or delays can inadvertently make a bug disappear or appear. This is a form of Heisenbug: behavior changes when observed or timing shifts.

Logs remain useful, but combine them with traces, timestamps, correlation IDs, stress tests, and race detectors. Never treat "adding a log made the error vanish" as proof the bug is fixed.

## 6. Atomicity, visibility, and ordering

To understand how to prevent races, distinguish three properties.

- **Atomicity:** an operation is observed as an indivisible unit per the defined contract.
- **Visibility:** whether changes made by one task are observable by another task under synchronization rules.
- **Ordering:** which operations are guaranteed to occur before or be observed before others.

A mechanism can guarantee one property without automatically guaranteeing all the others.

### 6.1. Atomicity

A normal counter increment can consist of read, add, and write. Atomic increment provides an indivisible operation on a supported variable. However, if business logic must update two fields together or check a condition before incrementing, single-variable atomicity may not suffice.

### 6.2. Visibility

One task writes data to memory and sets a "ready" flag. Another task sees the flag without a proper synchronization edge; under the memory model, it may have no guarantee of observing the expected payload.

### 6.3. Ordering and happens-before

**Happens-before** is an ordering relationship defined by a memory model or synchronization mechanism between operations. If operation A happens-before operation B, the corresponding synchronization guarantees allow reasoning that A's relevant effects are established before B under the model.

```mermaid
sequenceDiagram
    participant A as Task A
    participant M as Shared memory
    participant B as Task B
    A->>M: Write payload
    A->>M: Publish ready via release
    B->>M: Read ready via acquire
    B->>M: Read payload after seeing ready
```

The diagram illustrates the release/acquire pattern conceptually. Exact API names and guarantees vary across runtimes, CPUs, and memory models. The core point is that a recognized synchronization edge is required to publish data; relying solely on source code line order or an unsynchronized flag variable may be insufficient.

### 6.4. Synchronization is not just "waiting a bit"

Adding sleeps or delays may reduce how often a race appears in some runs, but creates no atomicity, visibility, or ordering guarantees. Elapsed wait time is not a synchronization protocol.

## 7. Protecting invariants with critical sections

A **critical section** is a sequence of operations on shared state that the system must protect to preserve one or more invariants.

An **invariant** is a condition that must always hold for valid state. Examples:
- Queue item count is non-negative and never exceeds capacity.
- The sum of two account balances is preserved across a transfer transaction.
- If job status is Completed, the result has been recorded.
- A connection cannot simultaneously be returned to the pool and actively used by a worker.

### 7.1. Mutex

A mutex grants one task exclusive access inside a critical section. Other tasks needing the lock must wait or retry per the API.

```text
lock(state_mutex)
    check invariant
    update related fields
    verify invariant after update
unlock(state_mutex)
```

A mutex only protects state when all relevant access paths obey the same protocol. If one component reads data without taking the lock while another modifies it, invariants can still be observed in an inconsistent state.

### 7.2. Lock scope

The lock must cover the entire sequence of operations that form one atomic unit. Locking only the read step and unlocking before the write still permits lost updates.

Conversely, holding a lock too long increases contention and risks deadlocks if calling external code or waiting on I/O inside the critical section.

### 7.3. Read-write locks

A read-write lock can allow multiple concurrent readers while writers require exclusive access. It fits read-heavy, write-light workloads with suitable lock overhead. However, reader/writer preference policies can cause starvation if unbalanced.

### 7.4. Condition variables and semaphores

A condition variable lets a task wait for a condition on state protected by a mutex. The task must re-check the condition in a loop after waking; a wakeup signal does not guarantee the condition still holds when the task resumes.

A semaphore manages a count of permits or slots. It suits resource bounds such as concurrent connections or buffered items. You must track who increments/decrements the count and avoid acquire/release imbalances.

## 8. Atomic operations and their limits

Atomic operations provide indivisible operations on a supported value or structure. Examples:
- Atomic increment/decrement.
- Compare-and-swap (CAS).
- Exchange.
- Atomic load/store with defined memory ordering.

### 8.1. Compare-and-swap

CAS compares the current value against an expected value; if they match, it atomically replaces it with a new value. If they do not match, the caller can re-read and retry.

```text
repeat:
    old = atomic_load(state)
    new = calculate_next(old)
until compare_exchange(state, old, new) succeeds
```

This pattern can be useful for simple state. However, retry loops can cause contention or starvation; algorithms must also account for the ABA problem if a value changes A → B → A and comparison fails to notice the intervening history.

### 8.2. Atomics do not automatically protect multi-field invariants

Suppose an object has `balance` and `version` fields. If both must update together as one transaction, an atomic operation on `balance` alone does not keep `version` synchronized. You may need a mutex, transaction, CAS on a packed state word, or an immutable snapshot design.

### 8.3. Lock-free does not mean race-free

Lock-free structures still involve concurrent access and require correct memory ordering. They avoid certain forms of blocking, yet can be hard to prove correct and still suffer from retries, contention, and ABA bugs. "No mutex" does not mean "no synchronization needed."

## 9. Message passing and single-writer

One way to reduce races is restricting direct sharing of mutable state. Instead of many tasks mutating a structure, one task owns the structure and other parties send messages requesting changes.

### 9.1. Single-writer

A single thread or actor is responsible for writing a state region. Readers can receive snapshots or send read requests. Because there is only one writer, certain write conflicts are eliminated.

### 9.2. Message passing

```mermaid
flowchart LR
    A["Producer A"] --> Q["Message queue"]
    B["Producer B"] --> Q
    Q --> W["Single owner / worker"]
    W --> S["Shared state"]
    W --> R["Result / response"]
```

Message passing defines message processing order within a queue per its contract. However, you still must handle:
- Whether the queue is bounded or unbounded.
- How duplicate messages are handled.
- Whether ordering across multiple producers is guaranteed.
- What happens if the worker dies mid-processing.
- Backpressure and retries.
- Whether messages carry data copies or shared references.

### 9.3. Immutable snapshots

A component can construct a new state version and publish an immutable snapshot. Readers consume the snapshot without mutating it; writers swap the current version with the new version through a synchronized mechanism.

This reduces read/write contention, at the cost of creating versions, copying, or reclaiming old versions. You must ensure readers are no longer using an old snapshot before freeing it if the runtime does not manage lifetime automatically.

## 10. Race conditions at the transaction and service level

Races do not stop at in-process memory. Multiple requests, processes, or services can compete over the same logical resource.

### 10.1. Lost updates in durable data

Two requests both read inventory quantity as 5. Each wants to subtract 1. If both read before either writes, both may write 4. The final result is 4 instead of 3.

Remedies:
- Transactions with appropriate isolation.
- Atomic database-side updates.
- Optimistic concurrency control using a version.
- Pessimistic locking when appropriate.
- Serializing updates through a single owner.

Using an in-process mutex does not protect a database accessed by multiple processes or service instances.

### 10.2. Optimistic concurrency control

A record can carry a version. The client reads version `v` and updates conditionally on version still being `v`. If another party already updated it, the operation is rejected and the caller must reload or resolve the conflict.

```text
read record -> value, version = 7
compute updated value
write only if current version is still 7

if version check fails:
    reload and resolve conflict
```

This turns silent overwrites into detectable conflicts. It does not automatically decide business reconciliation; the application needs retry or conflict resolution rules.

### 10.3. Idempotency and duplicate processing

Over a network, a client can time out after the server already executed the operation. On retry, the same request may be processed again. An idempotency key helps the server recognize duplicate requests and return the previously recorded result or prevent duplicate execution per contract.

Idempotency does not replace transactions in all scenarios, but is crucial when you cannot tell whether the first response reached the client.

### 10.4. Races across multiple services

For instance, one service checks that an order is unpaid while another service marks it paid concurrently. Without a single authoritative state source or atomic operation, both can trigger incompatible actions.

Determine:
- Which data source is authoritative?
- Is the claim/update operation atomic?
- Are there versions or fencing tokens?
- Can retries and message deliveries duplicate?
- Is compensation needed if two conflicting effects already occurred?

## 11. Deadlock, livelock, and starvation related to races

These issues often appear alongside each other in concurrent systems, but they are distinct failure modes.

- **Deadlock:** tasks wait on each other in a dependency cycle and make no progress.
- **Livelock:** tasks stay active and repeatedly react/retry without achieving useful progress.
- **Starvation:** a task is continually denied a needed resource.
- **Race condition:** outcome depends on the order or timing of operations.

### 11.1. Deadlock from lock ordering

```mermaid
flowchart LR
    A["Task A holds Lock 1"] -->|"waits for"| L2["Lock 2"]
    B["Task B holds Lock 2"] -->|"waits for"| L1["Lock 1"]
    L1 --> A
    L2 --> B
```

Deadlocks can be reduced via a global lock order, holding fewer locks concurrently, avoiding I/O waits while holding locks, and using timeouts with recovery policies. Timeouts do not repair invariants on their own; after timing out, the code must know how to roll back or continue safely.

### 11.2. Races during retries

If two tasks fail and immediately retry at the same cadence, they may keep colliding. Randomized backoff or retry coordination reduces collisions, but must be paired with atomic operations and idempotency; delays alone do not guarantee correctness.

## 12. Preventing race conditions

No single mechanism suits all kinds of state. Start by identifying invariants and ownership.

### 12.1. Reduce sharing of mutable state

- Use data that is immutable after publication.
- Partition state by owner or shard.
- Prefer single-writer designs where appropriate.
- Use message passing instead of multiple direct writers.
- Use thread-local or request-local state for data that need not be shared.
- Produce snapshots rather than letting readers traverse mutating structures.

### 12.2. Synchronize at the proper scope

- Lock the entire sequence of operations that must be atomic.
- Use atomic operations when the operation and memory order match requirements.
- Protect all related read/write paths under the same protocol.
- Keep critical sections short without unlocking before invariants are restored.
- Enforce lock acquisition ordering to reduce deadlocks.
- Avoid invoking arbitrary code or waiting on long I/O while holding locks where possible.

### 12.3. Design system-level atomic operations

A multi-step business operation may require a transaction or an atomic check-and-set API. For example, instead of "read state then update," use a single conditional update command at the authoritative store.

### 12.4. Ownership and lifecycle

- Define who owns each resource.
- Prevent the owner from reclaiming while borrowers remain active.
- Stop accepting new operations before shutdown.
- Wait for active tasks/callbacks to finish before closing resources.
- Use generations or versions to detect stale references/states.
- Define clear retry, cancellation, and cleanup rules.

### 12.5. Quick selection table

| Problem | Typical Mechanisms to Consider |
| --- | --- |
| Multiple threads incrementing a counter | Atomic increment or mutex. |
| Multiple fields must change together | Mutex, transaction, or atomic CAS on a packed state. |
| Multiple producers updating one structure | Queue with single-writer, or a lock protecting the structure. |
| Check then claim a resource | Atomic claim, lock, or check-and-act API. |
| Multiple requests updating a record | Transaction, conditional update, version/CAS. |
| Tasks that may be delivered twice | Idempotency keys and deduplication. |
| Closing a resource with active borrowers | Stop new work, drain, await/join, then close. |
| Read-heavy, write-light | Immutable snapshots or read-write locks. |

## 13. Testing and detecting race conditions

Race conditions are hard to test because outcomes depend on execution schedules. A single passing test run does not prove a system is race-free.

### 13.1. Stress testing

Run many concurrent operations with varied counts and timings:
- Increase worker or request counts.
- Vary delays between steps.
- Repeat the same workload many times.
- Use edge-case data and contended states.
- Assert invariants after every run.

Stress testing increases the chance of exposing races, though it cannot guarantee covering every interleaving.

### 13.2. Deterministic scheduling and fault injection

If the runtime or test harness supports it, control task yield points or inject barriers to force specific interleavings.

For example, to reproduce a lost update:
1. Let A read the value.
2. Pause A at a barrier.
3. Let B read the same value.
4. Let A and B write sequentially.
5. Check the outcome and invariants.

Fault injection can inject timeouts, delays, network failures, task cancellations, or failures right after an update step to verify recovery paths.

### 13.3. Race detectors and analysis tools

Some tools can detect conflicting memory accesses, data races, lock misuse, or abnormal thread waits. Support depends on the runtime, compiler, platform, and code type.

Data race detectors do not necessarily catch business-level race conditions such as double processing across services. Combine:
- Race detectors.
- Thread/task sanitizers or equivalent tools.
- Lock-order checkers.
- Transaction conflict logs.
- Distributed tracing and correlation IDs.
- Heap/resource metrics.
- Application-level invariant checks.

### 13.4. Logs and traces

Record:
- Request/job ID.
- Worker/task ID.
- State versions before and after updates.
- Timestamps of claim, commit, retry, and release.
- Resource owner.
- Lock/transaction outcomes.
- Cancellation and timeout state.

Timestamps alone are not always sufficient to prove causal ordering across multiple machines. Distributed tracing with trace/span relationships and correlation IDs helps analyze execution paths, while still accounting for clock skew and transport latency.

### 13.5. Verify invariants rather than just outputs

A system may produce correct final outputs on most runs while still violating invariants at intermediate points. For instance, total balances must be conserved during a transfer; a job cannot occupy two terminal states at once; a resource cannot be released while borrowers remain active.

Checking invariants at state transitions often catches bugs earlier.

## 14. Combined example: job queue and status updates

Suppose two workers pull jobs from a queue and update job status in a data store.

### 14.1. Racy design

```text
Worker A:
    read job.status
    if status == "queued":
        process job
        write status = "completed"

Worker B:
    read job.status
    if status == "queued":
        process job
        write status = "completed"
```

If both read `queued` before either writes `completed`, both execute the job. Even though the final status is `completed`, side effects may have run twice.

### 14.2. Atomic claim

Replace this with a conditional claim operation:

```text
claim job only if status == "queued"

if claim succeeds:
    process job
    commit result and completed status
else:
    another worker owns the job
```

The claim must execute atomically at the authoritative state store. If a worker dies after claiming, a lease/timeout or recovery mechanism is needed so the job is not stuck forever.

### 14.3. Idempotency for side effects

If job processing calls a payment service or sends notifications, claiming once may still not suffice. A worker could execute the side effect and crash before committing `completed` status. On retry, the side effect could repeat.

Using idempotency keys or suitable transaction/outbox patterns helps the system recognize already-executed operations. Define transaction boundaries and authoritative data sources; no single technique guarantees exactly-once delivery across all distributed systems.

### 14.4. States and ownership

```mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Claimed: atomic claim
    Claimed --> Completed: process and commit
    Claimed --> Retryable: retryable failure
    Retryable --> Queued: lease expired / requeued
    Claimed --> Failed: terminal failure
    Completed --> [*]
    Failed --> [*]
```

A state machine clarifies valid transitions. Each edge needs a single authoritative operation or version check to prevent two workers from performing incompatible transitions.

## 15. Common misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Races only happen when two threads run on two cores." | Interleaving on a single core can still create races. |
| "Race conditions and data races are the same." | A data race is a specific memory access conflict; race condition is broader, including business and resource bugs. |
| "One passing run means there is no race." | A different schedule can expose the bug; testing and synchronization analysis are needed. |
| "Adding sleep fixes races." | Delays only shift timing without providing synchronization guarantees. |
| "Atomics on every variable are enough." | Per-variable atomicity does not protect multi-field or multi-step invariants. |
| "Mutexes only need locking on writes." | If readers need consistent state, all related accesses must follow the same protocol. |
| "Lock-free means race-free." | Lock-free code still needs atomicity, memory ordering, and a sound algorithm. |
| "An in-process mutex protects a database from other processes." | Local mutexes do not coordinate other processes/services unless they share a locking protocol. |
| "Receiving no response means the server didn't process it." | The server may have committed while the response was lost; retries need idempotency or status lookup. |
| "Correct final output means no race occurred." | Side effects may have duplicated or intermediate state may have violated invariants. |
| "Race detectors find every race condition." | Many tools target data races; business-level and distributed races require dedicated checks. |
| "Single-threaded event loops cannot have races." | Callbacks, reentrancy, async continuations, and external state can still produce race conditions. |

## 16. Self-check exercises

### Exercise 1. Lost update

Two workers both increment a counter from 20 to 21 using a read-compute-write sequence.

- Write one interleaving that loses an increment.
- Name two fixes.
- When is an atomic increment enough, and when is a mutex required?

**Hint:** Both read 20 and both write 21. Atomic increment suffices if only updating an independent counter; a mutex is needed if the increment is part of a multi-field invariant.

### Exercise 2. Check-then-act

A service checks if a file exists and then opens the file for writing.

- What state can change between the two steps?
- Why is this TOCTOU?
- What kind of API or protocol reduces the race window?

**Hint:** The file or path may be swapped after the check. Use an open operation with atomic flags/conditions, a stable handle, and validate permissions on the already-opened object.

### Exercise 3. Race condition without a data race

Two requests both check stock quantity in a database and both create an order. Assume the database handles each query validly.

- Why can overselling still occur?
- Where should synchronization be placed?
- Why is a mutex in one service instance insufficient when running multiple instances?

**Hint:** Both read the same snapshot before updating. Use database transactions/isolation, conditional updates, or database locking; a local mutex does not coordinate other instances.

### Exercise 4. Publication race

A task creates an object, assigns its fields, and puts the reference into a registry. Another task reads the registry concurrently.

- What happens if the object is published before initialization finishes?
- What guarantee is needed between writer and reader?
- Name one design approach that reduces risk.

**Hint:** The reader may see incomplete state or miss writes under the memory model. Finish initialization before publishing through a mutex or release/acquire; immutable objects can also help.

### Exercise 5. Double processing after timeout

A client sends a request to create a transaction. The server succeeds, but the response is lost; the client retries.

- Why can the retry create the transaction twice?
- What part does an idempotency key solve?
- What state must be stored to return a consistent result?

**Hint:** The client does not know the first operation committed. The server stores the key along with the result/transaction within a durable boundary and returns the recorded result when receiving the duplicate key.

### Exercise 6. Closing a resource while in use

One worker closes a socket while another worker is sending data.

- Which actions does the race occur between?
- How should owner and borrowers be defined?
- What steps make up a safe shutdown sequence?

**Hint:** Close and send can interleave. Reject new operations, wait for active sends to finish or cancel safely, then close once via the owner.

### Exercise 7. Testing interleavings

A race only appears once in several thousand stress-test runs.

- Why might merely increasing run counts still miss the bug?
- How do barriers or deterministic schedulers help?
- Beyond final outputs, what invariants should be verified?

**Hint:** Faulty interleavings can be rare. Controlling pause points forces specific orderings; verify invariants such as no lost updates, no double-claimed jobs, and no releases while borrowers remain.

## Key takeaways

- A **race condition** occurs when outcomes or behavior depend on the order/timing of interactions between activities.
- Concurrency can create interleavings even on a single core; parallelism executes activities simultaneously across multiple processing resources.
- A **data race** is a specific case involving unsynchronized conflicting memory accesses per the memory model; race condition is broader.
- Lost updates, check-then-act, TOCTOU, double processing, publication races, and close/use races are common failure patterns.
- Atomicity, visibility, and ordering are distinct guarantees; appropriate synchronization and happens-before edges are required.
- Mutexes protect critical sections when all access paths follow the same protocol; atomic operations on a single variable do not automatically protect compound invariants.
- Message passing, single-writer, immutable snapshots, transactions, version/CAS, and idempotency mitigate races at different layers.
- Delays or sleeps do not replace synchronization; stress tests do not prove all interleavings are safe.
- Analyzing races requires looking across memory, schedulers, tasks, system resources, databases, and inter-service communication.
- These principles apply to the **runtime of programs and software in general**, not tied to any single programming language.
