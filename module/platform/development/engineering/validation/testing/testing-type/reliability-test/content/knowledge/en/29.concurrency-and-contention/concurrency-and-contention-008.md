# Coordinating Execution Schedules to Reproduce Bugs in a Controlled Manner

Concurrency bugs often depend on the order in which tasks execute. Two requests may read the same value and overwrite each other's results; a worker may receive the same message before state has been updated; a node may continue writing after lease ownership transferred to another node. These bugs can appear rarely in production because only certain step interleavings trigger the failure condition.

Execution schedule coordination is the practice of controlling when tasks are allowed to advance at selected synchronization points. Instead of hoping the operating system or runtime happens to produce the exact order under test, the test drives actors into defined states, holds them at wait points, and releases them according to a specified schedule. This makes race conditions, deadlocks, lost updates, stale reads, duplicate processing, and ownership handoff bugs reliably reproducible.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLIs/SLOs, long-running soak tests, fault injection, failover, and incident recovery. Within the Concurrency and Contention chapter, it explains how to build controlled execution schedules, establish happens-before relationships, coordinate actors using barriers/latches/channels, record interleavings, and verify outcomes with data oracles. The aim is turning elusive bugs into clear, safe, and evidence-backed test scenarios.

## 1. Why coordinate execution schedules?

Running multiple threads or sending concurrent requests does not guarantee the same interleaving on every run. Operating system schedulers, runtimes, garbage collectors, CPU load, network latency, and I/O all influence actual execution order.

For example, two requests updating inventory count:

1. Request A reads `stock = 1`.
2. Request B reads `stock = 1`.
3. A checks sufficient stock.
4. B checks sufficient stock.
5. A writes `stock = 0` and creates an order.
6. B writes `stock = 0` and creates another order.

The final outcome can be two confirmed orders despite only one unit existing. If a test merely fires two requests close together, sometimes the bug occurs and sometimes it does not. Schedule coordination lets you pause A and B right after reading, then let both pass the check before continuing to write. That way, the test actively creates the exact race condition being verified.

Schedule coordination is especially valuable when:

- A bug manifests only under a specific read/write ordering.
- You need to prove a lock, transaction, or compare-and-set truly protects an invariant.
- You need to test worker crashes or pauses right at boundaries between two operations.
- You need scripted network delays, duplicate deliveries, or reordered responses.
- You need to reproduce failover while a transaction or lease renewal is in flight.
- You need a deterministic regression test after fixing a bug.

## 2. Concurrency, parallelism, and interleaving

**Concurrency** means multiple tasks can make progress over overlapping time intervals with their steps interleaved. **Parallelism** means multiple steps physically execute simultaneously across multiple CPUs/cores or execution resources. A concurrency bug can happen even when the runtime executes only one thread at a time, because the scheduler can still interleave steps in a buggy order.

An **interleaving** is the interleaved sequence of steps from multiple actors. If actor A has steps `A1, A2, A3` and actor B has `B1, B2`, a schedule might be:

```text
A1 -> B1 -> A2 -> B2 -> A3
```

or:

```text
B1 -> A1 -> A2 -> A3 -> B2
```

Each actor preserves its internal program order, while cross-actor ordering varies. A race bug often surfaces only in a subset of interleavings.

### 2.1. Controlled execution schedules

A schedule test defines:

- Participating actors, such as request A, request B, worker, coordinator, or database transaction.
- Synchronization points where actors must pause or signal.
- Conditions allowing an actor to proceed.
- Release order of wait points.
- Termination criteria and oracle checks.
- Timeouts/watchdogs so the test cannot hang indefinitely.

The schedule does not need to control every CPU instruction. Usually it only needs to control boundaries meaningful to invariants: after reading, before writing, before commit, after message receipt, before ACK, or before lease renewal.

### 2.2. Partial order and happens-before

In concurrent systems, not all events have a single observable total order. The **happens-before** relation expresses that one event must occur before another according to synchronization or communication rules.

Examples:

- Within one thread, an earlier step in program text happens before a later step per language/runtime semantics.
- Unlocking a mutex and the next successful lock acquisition share a synchronization edge per mutex semantics.
- Sending and receiving a message share a causal relationship per the defined transport semantics.
- A barrier permits actors to proceed only after participation requirements are met.

If two operations have no happens-before relationship, they may be observed in multiple orders. Schedule tests must construct the exact ordering under test and avoid assuming orderings the system does not guarantee.

### 2.3. Atomicity is not the same as consecutive statements

An expression like `counter = counter + 1` typically comprises read, compute, and write. Without an atomic operation or suitable lock, two actors can both read the same value and write the same result, losing an increment.

Similarly, "check existence then create if missing" is not automatically atomic. Two actors can both observe absence and both create. Transactions, unique constraints, compare-and-set, or proper synchronization matching the invariant are required.

## 3. Identifying synchronization points before writing tests

Do not insert barriers arbitrarily and hope to trigger bugs. First document the invariant and the steps capable of breaking it.

Inventory invariant example:

- Stock quantity is non-negative.
- A reservation ID is created only once.
- No more orders are confirmed than allocatable inventory.

The execution path may involve:

1. Reading stock.
2. Checking sufficient quantity.
3. Creating reservation.
4. Decrementing stock.
5. Committing transaction.
6. Returning result to client.

Key synchronization points are after reading, before writing, immediately before commit, and after commit before returning the response to the client. Each point tests a distinct hypothesis.

### 3.1. Mapping actors and pause points

| Actor | Pause point | Purpose |
|---|---|---|
| Request A | After reading stock | Hold snapshot before B reads |
| Request B | After reading stock | Force both to observe the same stale value |
| Request A | Before commit | Verify transaction/lock preserves invariants |
| Request B | Before commit | Coordinate commit order and catch lost updates |
| Worker | After receiving message, before ACK | Test redelivery and idempotency |
| Old leader | After losing lease, before write | Test fencing upon process resume |

Give each pause point a stable name, such as `after_read`, `before_commit`, `after_delivery`, `before_ack`. Named sync points make logs and traces far easier to read than meaningless sleeps or delays.

### 3.2. Avoid over-controlling implementation details

Coordinating every fine-grained instruction makes tests brittle, coupled to implementation details, and hard to maintain. Place sync points at business boundaries or observable operations. When implementation changes while invariants stay the same, schedule tests should remain meaningful.

## 4. Primitives for coordinating actors

Languages and runtimes offer synchronization primitives. API names differ, while purposes align.

| Primitive | How it works | Use case |
|---|---|---|
| Barrier | Multiple actors wait; proceed only once all reach point | Force A and B to finish reading before either writes |
| Latch/event | One actor signals; others wait on that signal | Hold worker until test controller permits continuation |
| Semaphore | Caps concurrent actors entering a region | Test concurrency limits and backpressure |
| Mutex/lock | Protects a critical section | Test mutual exclusion and lock contention |
| Condition variable | Waits for a predicate change, usually paired with mutex | Coordinate by state rather than fixed durations |
| Channel/queue | Actors send/receive sync messages or tokens | Test message ordering and handoffs |
| Future/promise | One actor awaits completion from another | Test completion and cancellation |
| Test/scheduler hook | Runtime/harness controls yield points or task order | Deterministically reproduce scheduled interleavings |

Never pick a primitive merely out of familiarity. A barrier can deadlock if one actor never arrives; a semaphore can hide bugs by throttling concurrency; a mutex can prevent the test from creating the race it aims to expose. Primitives must serve the test hypothesis.

### 4.1. Barriers to induce intentional races

Barriers work when multiple actors must reach the same point before any proceeds. For example, two requests both finish reading stock before either checks or writes.

Pseudocode:

```text
barrier = Barrier(parties=2)

function reserve(actor_id, quantity):
    stock = read_stock()
    signal(actor_id, "after_read", stock)
    barrier.wait(timeout=2 seconds)
    if stock >= quantity:
        write_stock(stock - quantity)
        create_reservation(actor_id, quantity)

run_parallel(
    reserve("A", 1),
    reserve("B", 1)
)
```

This snippet illustrates inducing a lost-update condition; it is not a safe reservation implementation. Tests must use isolated datasets and check reservation counts plus stock after both actors finish. In production, invariants must be guarded by appropriate transactions/locking or atomic updates.

### 4.2. Latches/events to hold an actor at a point

Latches/events let a controller decide when an actor resumes. For instance, a worker consumes a message and pauses on an `allow_ack` event. The test controller can verify message processing, start a second worker, or crash the first worker before firing the event.

Pseudocode:

```text
received = Event()
allow_ack = Event()

function worker(message):
    result = apply(message)
    received.set()
    allow_ack.wait(timeout=3 seconds)
    acknowledge(message.id)

start(worker, test_message)
assert received.wait(timeout=2 seconds)
simulate_worker_restart()
allow_ack.set()
```

The test must check whether `apply` produces idempotent side effects. If the worker restarts before ACK, the message can be redelivered. Results must prove side effects do not duplicate per contract.

### 4.3. Semaphores to test concurrency limits

Semaphores cap concurrent access to dependencies. A test can hold permits to induce saturation, issue additional requests, and verify backpressure, queueing, or rejection behavior.

Check active permit holders, waiting actors, wait timeouts, and permit release when actors fail or cancel. A leaked permit can stall forward progress without an obvious deadlock.

### 4.4. Condition variables and predicates

Condition variables pair with mutexes to wait on a predicate, such as a non-empty queue or transitioning to `READY`. Code must re-check predicates in a loop because wakeups can be spurious or state can change before the actor reacquires the mutex.

Schedule tests should check both signal/wakeup ordering and the true condition when the actor resumes. Never treat receiving a notification as proof the predicate still holds.

## 5. Why sleep is not a reliable synchronization tool

A common anti-pattern is sleeping actor A for 100 ms so actor B can run. This does not guarantee B finished the desired step. On a fast machine, B might finish early; on a busy machine, B might not even be scheduled yet. Sleep only creates a pause, not a happens-before relationship.

Sleep also causes these issues:

- Slows tests even when conditions are already ready.
- Flaky as CPU, GC, I/O, or CI runners fluctuate.
- Fails to prove actors reached the exact checkpoint.
- Masks races rather than producing accurate interleavings.
- Encourages bumping sleep durations to "fix" tests, making suites slower without greater certainty.

Wait on deadline-bounded event signals, barriers, or synchronized predicate checks. Sleep is appropriate only when time itself is the test variable, such as measuring timeouts or expiration; never use sleep as synchronization.

## 6. Reproducing classes of concurrency bugs

### 6.1. Lost updates

Two actors read the same version and write based on the stale snapshot. A schedule test pauses both after `read`, then releases them sequentially. The oracle inspects final version, update count, and invariants.

### 6.2. Check-then-act / TOCTOU

An actor checks a condition, yet state changes before the actor acts. For example, checking lease validity and then writing after ownership moved. Place a pause between check and act, mutate state via another actor, and resume the first actor. Results must verify the resource rejects the stale action.

### 6.3. Duplicate message processing

A worker executes side effects and crashes before ACK. The message is redelivered to another worker. Coordinate the worker to pause after `apply` and before `ack` to verify idempotency, deduplication, or transactional outbox/inbox.

### 6.4. Deadlock

Two actors acquire locks in opposite orders: A holds L1 waiting for L2, B holds L2 waiting for L1. A schedule test can place a barrier after each acquires its first lock, then let both attempt the second lock. A watchdog detects zero progress within deadline.

### 6.5. Starvation and unfair scheduling

One actor repeatedly gets priority or holds resources while another fails to advance. Tests must measure wait durations, schedule counts, and per-actor progress, not only aggregate throughput.

### 6.6. Stale reads and reordering

A client reads an older version after observing a newer version, or events arrive out of order. Schedule tests hold responses/messages at various points, invert delivery order, and verify monotonic reads, version checks, or sequence handling.

### 6.7. Failover mid-operation

An old leader pauses after checking its lease but before writing. A new leader is elected and writes under a new epoch. When the old leader resumes, the schedule test lets it proceed from its paused point to verify resource-side fencing.

## 7. Designing schedules as readable scenarios

A good schedule is executable documentation: others can see where each actor sits, what condition the controller awaits, and why an actor is released.

Example lost-update test schedule:

| Step | Actor A | Actor B | Controller |
|---:|---|---|---|
| 1 | Start | Wait to start | Launch A and B |
| 2 | Read version 7 | Read version 7 | Wait for both to report `after_read` |
| 3 | Wait at barrier | Wait at barrier | Confirm both snapshots match |
| 4 | Proceed | Wait | Release A |
| 5 | Write new version | Wait | Wait for A to report commit |
| 6 | Complete | Proceed | Release B |
| 7 | Finish | Write based on stale snapshot | Collect results and verify invariants |

This schedule exercises one specific interleaving. Another schedule could release B before A. Store the schedule name and test-hook version so results remain comparable across runs.

### 7.1. Representing schedules as state machines

Gates can be modeled with a state machine:

```mermaid
stateDiagram-v2
    [*] --> WaitingForActors
    WaitingForActors --> BothRead: A and B report after_read
    BothRead --> ReleaseA: Controller opens gate A
    ReleaseA --> AwaitACommit: A reports committed
    AwaitACommit --> ReleaseB: Controller opens gate B
    ReleaseB --> AwaitBothDone: A and B finish
    AwaitBothDone --> AssertInvariant: Collect outcomes
    AssertInvariant --> [*]
```

The controller should use events/conditions with deadlines. If A never reports `after_read`, the test must fail identifying which actor never arrived rather than hanging forever.

### 7.2. Schedules must assert what must not happen

A test must assert forbidden conditions, such as:

- B must not commit before the controller releases B.
- The worker must not ACK before side effects finish.
- The old owner must not write after a new token was accepted.
- Two actors must not hold an exclusive lock simultaneously.
- One operation ID must not produce two side effects.

Negative assertions are often more important than merely confirming all actors finished running.

## 8. Recording interleavings and replaying bugs

When a test fails, capture enough data to reproduce the exact order. A useful record includes:

- Test/run ID and schedule ID/version.
- Actor ID, task ID, operation ID, and correlation ID.
- Synchronization point names and actor arrival/release timestamps.
- Event sequence numbers or logical clocks.
- Involved lock/lease owner, version, epoch, or transaction ID.
- Scheduler/test controller decisions.
- Random seed if randomized components exist.
- Assertion results and final data state.

Do not rely solely on wall-clock timestamps to order events across threads/nodes. Clocks can drift; multiple events can share the same clock resolution. Use per-actor sequences, logical event IDs, and happens-before edges to reconstruct causal order.

### 8.1. Deterministic replay

Deterministic replay attempts to replay identical scheduling decisions and inputs to reproduce a bug. A test framework can log yield points, task selection order, message delivery order, and seeds.

Replay stays deterministic only if major sources of nondeterminism are also controlled or recorded, such as:

- Random number generators and seeds.
- Clock/time providers.
- Network message ordering and delays.
- Database results/versions.
- External service responses.
- Thread/task scheduling decisions.
- Retry, timeout, and cancellation events.

If an external dependency returns different results between runs, the same schedule can still diverge. Use contract stubs, recorded/replayed traffic, or snapshot datasets as needed.

### 8.2. Randomized schedules paired with deterministic seeds

Randomized scheduling helps discover unimagined interleavings. Save seeds and scheduler decisions so any specific failure can be replayed. An effective strategy is:

1. Run deterministic schedules for known races.
2. Run randomized schedules under a dedicated time budget.
3. When a failure occurs, save the seed and trace.
4. Minimize the trace into a minimal reproducible schedule.
5. Promote the minimized schedule into a stable regression test.

Never treat a randomized test "passing 10,000 runs" as proof all interleavings are safe. Report explored schedules, duration, seeds, and coverage limitations.

## 9. Schedule coordination across multiple processes or nodes

In-process barriers cannot coordinate independent processes on separate machines. Distributed systems require a test controller or coordination service issuing commands and collecting acknowledgements at instrumented checkpoints.

Example control points:

- Before sending a message.
- After broker receives message but before consumer receives it.
- After consumer processes side effects but before ACK.
- After primary commits but before replication acknowledgement.
- After node loses lease but before write.
- After new leader is promoted but before routing updates.

Each actor emits events carrying run ID, actor ID, and operation ID. The controller waits for conditions and issues release, delay, duplicate, or drop commands per the test profile.

### 9.1. Keep test controllers off the production critical path

Test hooks should be enabled explicitly in test environments or via tightly scoped configuration. If hooks can block production requests, they introduce a new failure mode and operational risk. Enforce:

- Feature flags enabled only in test environments.
- Mandatory Run IDs scoping affected actors.
- Auto-release deadlines on gates if the controller vanishes.
- A kill switch opening all gates and halting tests.
- Audit logs for every pause/release/drop/duplicate command.
- Post-test verification that no gates remain held.

### 9.2. Network faults and schedules

Network fault injection can combine with schedules: holding messages at proxies, delaying ACKs, reordering messages, or severing one-way links for a period. Document the injection layer and observation point precisely. "Delayed message" could mean delayed at producer, broker, network, proxy, or consumer; different points produce different semantics.

Do not use unseeded random delays when reproducing an exact interleaving. Deterministic delay profiles keyed by message ID or actor ID can be used.

## 10. Testing deadlock, livelock, and starvation

Progress failures may not corrupt data immediately, yet they prevent services from completing requests or degrade throughput over time.

### 10.1. Deadlock

Deadlock occurs when actors wait on each other in a dependency cycle. The four conditions typically used for analysis are mutual exclusion, hold-and-wait, no preemption, and circular wait. Schedule tests can force intentional lock acquisition orders to verify whether deadlocks occur.

Evidence should include thread/task dumps, lock owners/waiters, wait-for graphs, stall duration, and watchdog timeouts. When a test times out, never simply report "test hung"; record which actor was waiting on which resource.

### 10.2. Livelock

Livelock occurs when actors stay active and react continuously without making useful progress. For example, two nodes repeatedly yield locks to each other and retry simultaneously. Randomized backoff or coordinators can break the loop. Tests must measure retries, state transitions, and useful throughput—not CPU activity alone.

### 10.3. Starvation

Starvation occurs when an actor repeatedly fails to receive resources or scheduler time to advance. Measure per-actor wait times, permit/lock acquisition counts, and disparities across actors. High aggregate throughput does not prove every actor makes progress.

### 10.4. Watchdogs and wait bounds

Every barrier, latch, lock wait, and controller gate needs a timeout. Timeouts must be generous enough for the test environment yet finite. On timeout, report the actor, gate, current state, and recent trace. Then release or abort actors via cleanup so threads/processes do not leak.

## 11. Verifying correctness of concurrent results

Schedule coordination creates the scenario; the oracle determines whether the scenario violated the contract.

### 11.1. Invariants

Invariants are conditions that must always hold regardless of execution schedule. Examples:

- Balances must never be negative.
- One idempotency key creates only one transaction.
- Aggregate version must never decrease.
- A partition has only one valid owner at the write resource.
- Every confirmed order has a matching payment state per contract.

Check invariants after critical steps or once all actors complete. For transient faults, clarify whether invariants must hold immediately or after system convergence.

### 11.2. Linearizability and history

For a concurrent API, record a history of invocations, responses, and operation IDs. Linearizability requires each operation to appear to take effect at a single atomic point between its invocation and response, while preserving real-time ordering between non-overlapping operations.

A test can capture read/write history and check whether a valid sequential ordering exists satisfying the specification. This is stronger than checking final state alone, since invalid intermediate histories can be masked by later updates.

Not all systems require linearizability. For eventual consistency, the oracle must verify eventual/bounded staleness, read-your-writes, or monotonic reads rather than applying stronger criteria than designed.

### 11.3. Reconciling side effects

Checking database rows alone can miss external side effects. Operations can emit events, send emails, deduct inventory, or call payment providers. Use operation IDs/correlation IDs to reconcile all side effects belonging to the same logical operation.

## 12. Integration with reliability, soak tests, and failover

Schedule tests verify concurrency bugs cleanly at small, reproducible scales; soak/stress tests uncover issues under sustained load. Both complement each other.

### 12.1. Controlled schedules vs. stress tests

| Approach | Goal | Strengths | Limitations |
|---|---|---|---|
| Controlled schedule | Force a specific interleaving | Stable reproduction, easy investigation | Explores only scripted schedules |
| Randomized schedule | Explore unknown orderings | Can find hard-to-predict races | Needs seeds/traces to replay |
| Stress test | Generate high concurrency and load | Finds saturation and contention | Does not guarantee triggering specific races |
| Soak test | Run long to spot cumulative decay | Exposes leaks, queue growth, starvation | Rare races may still not surface |
| Fault injection | Degrade dependencies/nodes/networks | Tests behavior under failure | Needs schedule coordination to hit exact timing |

### 12.2. Failover mid-operation

A schedule can pause a transaction right after primary commit and before returning the response to the client, then trigger failover. When the client retries, the system must preserve idempotency and know whether the operation committed.

Another schedule holds an old leader past lease expiry, lets a new leader claim authority and write first, then resumes the old leader. The oracle verifies fencing tokens block stale writes and prevent split-brain divergence.

### 12.3. Queues and duplicate delivery

Pause a worker after side effects and before ACK, restart the worker, and trigger message redelivery. Verify duplicate suppression, transaction boundaries, and queue offsets. This is critical for consumers with at-least-once delivery.

### 12.4. SLIs/SLOs and evidence

Schedule tests do not replace SLIs/SLOs. They provide a reproducible setup to measure:

- Request success/error and latency while the interleaving occurs.
- Retries, duplicates, and unresolved operations.
- Lock waits, queue age, worker progress, and dependency saturation.
- Failover duration and recovery time after the schedule/fault.
- Data integrity, versions, transaction markers, and reconciliation results.

Tag telemetry with schedule ID and fault profile to link test results to reliability metrics.

## 13. Practical example: two requests booking the last available slot

A reservation service has one slot left. Two clients A and B send requests almost simultaneously. The current system reads available slots, checks `available > 0`, creates a reservation, and decrements slots.

### 13.1. Schedule reproducing the bug

| Step | Request A | Request B | Controller |
|---:|---|---|---|
| 1 | Start | Start | Launch both actors |
| 2 | Read `available = 1` | Read `available = 1` | Wait for both at `after_read` |
| 3 | Wait | Wait | Confirm both snapshots match |
| 4 | Check sufficient slots | Wait | Release A |
| 5 | Create reservation A | Wait | Wait for A to report `before_commit` |
| 6 | Wait to commit | Check sufficient slots | Release B |
| 7 | Commit A | Create reservation B | Collect results |
| 8 | Complete | Commit B | Check invariants |

If both reservations commit when only one slot existed, the test proves check-then-act lacks atomic protection.

### 13.2. Verifying the fix

After fixing with a transaction/row lock or atomic conditional update, rerun the exact same schedule. The system may:

- Let A commit while B re-reads the new state and is rejected; or
- Block one actor on a lock/transaction and let it resume after state changed.

Pass criteria: only one reservation is confirmed, slot count is non-negative, the losing actor receives a clear business outcome, and zero duplicate side effects occur.

### 13.3. Checking timeouts and cleanup

If actor A or B never reaches a barrier, the test must time out and report the missing actor. The controller must release gates or abort tasks, collect thread dumps/traces, and clean up test reservations. Never let a hung barrier prevent subsequent tests from running.

## 14. Example: worker crash between processing and ACK

A consumer receives message `M-42`, writes order state, and triggers a side effect, then crashes before ACKing the broker. The broker redelivers the message to another consumer.

Coordinated schedule:

1. Worker A receives `M-42`.
2. A executes side effect and reports `after_effect`.
3. Controller holds A before `ack`.
4. Controller stops A.
5. Broker redelivers `M-42` to worker B.
6. B reprocesses the message.
7. Oracle reconciles operation ID and side-effect count.

If the side effect occurred twice, the system needs idempotency/deduplication or an appropriate transaction pattern. If the message was ACKed before durable side effects, work could be lost. Schedules let you test both failure modes by stopping workers at different boundaries.

## 15. Procedure for building schedule tests

1. **State the invariant:** define data or progress conditions that must always hold.
2. **Select the bug to reproduce:** lost update, TOCTOU, deadlock, duplicate delivery, stale write, or failover race.
3. **Identify actors and boundaries:** list requests, workers, coordinators, dependencies, and observable steps.
4. **Place synchronization points:** add test hooks, barriers, latches, channels, or scheduler hooks at meaningful boundaries.
5. **Write an explicit schedule:** define arrival, release, pause, message delivery, and commit order.
6. **Set deadlines/watchdogs:** every gate and actor wait must have a finite timeout.
7. **Prepare the oracle:** operation IDs, versions, markers, invariants, and reconciliation sources.
8. **Run baseline:** verify the fault-free schedule completes and cleans up properly.
9. **Run failure schedule:** save scheduler decisions, traces, seeds, and actor states.
10. **Rerun after fix:** use the identical schedule to prove the regression is fixed.
11. **Expand exploration:** add randomized schedules/stress/soak as needed and save failure seeds.
12. **Clean test state:** release barriers, locks, processes, fault hooks, and test data; confirm no orphaned actors remain.

Overall flow:

```mermaid
flowchart TD
    A[Define invariant] --> B[Select concurrency failure]
    B --> C[Identify actors and sync points]
    C --> D[Write schedule and timeouts]
    D --> E[Set up oracle and traces]
    E --> F[Run baseline]
    F --> G[Coordinate failure interleaving]
    G --> H{Invariants and progress pass?}
    H -->|No| I[Save trace and reproduce]
    H -->|Yes| J[Run additional schedules]
    I --> K[Fix and replay regression]
    K --> L[Cleanup and report]
    J --> L
```

## 16. Common mistakes

- **Using sleep for synchronization:** waiting a fixed duration never proves actors reached the checkpoint.
- **Omitting invariants:** tests check only that actors finished without knowing if outcomes were right.
- **Placing barriers at bad boundaries:** fails to induce meaningful interleavings or couples tests to internal implementation details.
- **Barriers without timeouts:** one failing actor hangs the entire suite.
- **Testing only one thread/process:** misses coordination across multiple instances.
- **Not saving schedules/seeds:** failures cannot be replayed or investigated.
- **Relying on wall-clock timestamps for order:** clock skew and coarse resolution distort timelines.
- **Not checking external side effects:** duplicate emails/payments/events go unnoticed.
- **Assuming singleflight/locks work from one pass:** races must be actively coordinated and owner/fencing checked.
- **Running only randomized stress:** leaves no stable regression test for known bugs.
- **Leaving test hooks unguarded in production paths:** controllers could block live traffic.
- **Skipping cleanup on test timeout:** leftover gates, processes, or resources taint later runs.
- **Overstating coverage:** one passing schedule does not prove every interleaving is safe.

## 17. Completion and reporting criteria

A reviewable schedule test must document:

- Invariants and concurrency contracts verified.
- Actors, operation IDs, task IDs, and test environment.
- Synchronization points and rationale for each choice.
- Schedule ID/version, release ordering, and wait conditions.
- Primitives used: barriers, latches, semaphores, channels, locks, or scheduler hooks.
- Timeouts/watchdogs, cancellation behavior, and cleanup.
- Traces/interleavings, seeds, scheduler decisions, and clock sources.
- Oracle: versions, transaction markers, histories, checksums, or business invariants.
- Baseline, failure-schedule, and post-fix replay results.
- SLI/SLO metrics: request success, latency, retries, queues, contention, and recovery.
- Untested scope, remaining nondeterminism, and coverage limits.

Never conclude a system is safe under all schedules just because one schedule test passed. State precisely which interleavings were tested, which primitives enforced order, and which oracle proved the outcome. When a randomized test uncovers a failure, save the seed/trace, minimize the schedule, and turn it into a deterministic regression test. Observing a timeout without actor states or wait-for evidence is insufficient to conclude deadlock.

Execution schedule coordination transforms elusive races into readable, repeatable, verifiable scenarios. Placing synchronization points at proper boundaries, controlling actor ordering with appropriate primitives, recording interleavings, and checking invariants with an oracle let teams reproduce concurrency bugs under control, verify fixes, and tie results to SLIs/SLOs and system reliability goals.
