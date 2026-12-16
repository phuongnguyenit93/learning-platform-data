# Distinguishing Multiple Valid Outcomes from Contract Violations

When multiple operations run concurrently, execution order can vary from run to run. Two requests reading and updating the same resource concurrently can be processed under many different interleaved schedules. Consequently, a good concurrency test does not necessarily expect a single fixed outcome. It must define the set of outcomes permitted by the contract, then check whether every observed outcome belongs to that set.

The challenge lies in distinguishing valid nondeterminism from defects. Two operations may finish in different orders and still be right; yet the system must never lose updates, duplicate data, exceed inventory limits, or leave state violating invariants. If a test checks against only one rigid outcome, it may report false positives when another valid schedule occurs. If a test is overly permissive, it may let race conditions slip through.

This lesson explains how to specify contracts for concurrent operations, identify multiple valid outcomes, analyze execution histories, and design correctness oracles. The focus is on using operation histories, ordering relations, invariants, and consistency models to accept justified nondeterminism while catching outcomes impossible under the contract.

## 1. Why can a concurrent operation have multiple valid outcomes?

Concurrency happens when multiple operations have overlapping execution intervals. Operating systems, runtimes, databases, or distributed services can interleave steps in many ways.

For instance, two users both read remaining seats for a class as 1, and both submit enrollment requests. If the system processes each request in an atomic transaction, only one enrollment succeeds. Which user wins can vary between runs; the winner's identity is nondeterministic, yet the count of successful enrollments must be exactly one.

This is the distinction to draw:

- **Nondeterministic outcomes:** which operation wins, which ID is assigned, which request completes first.
- **Forbidden outcomes:** both taking the last seat, seat count going negative, or two records created for the same enrollment.

A test should not hard-code which user must win unless the contract mandates priority. It must assert properties that always hold regardless of execution schedule.

### 1.1. Execution schedule

An execution schedule is how steps from multiple threads or operations are interleaved. Suppose two operations both increment a counter:

~~~text
Thread A                Thread B
--------                --------
Read counter = 0
                        Read counter = 0
Compute 0 + 1
                        Compute 0 + 1
Write counter = 1
                        Write counter = 1
~~~

The final result is 1 despite two increments. This is a lost update: one update was overwritten. If the contract requires every increment to be counted exactly once, this outcome is a violation.

With atomic increments, the system can order the two increments in one of two ways:

~~~text
counter = 0
A: increment -> 1
B: increment -> 2
~~~

or:

~~~text
counter = 0
B: increment -> 1
A: increment -> 2
~~~

Both schedules are valid. The final value must be 2.

### 1.2. Race condition and data race

Two related concepts that are not synonymous:

- **Race condition:** correctness depends on the order or timing of operations.
- **Data race:** in a language/runtime's memory model, multiple threads access the same memory location concurrently, at least one access is a write, and required synchronization is missing.

A program with a data race is usually a bug, yet a race condition can occur even with zero memory-level data races—for example, two database transactions checking a condition and updating a resource. Conversely, a business race condition can span multiple services and queues without any shared memory access.

Tests must cover both data-level safety and business-level correctness.

## 2. Starting from the concurrency contract

You cannot judge which outcomes are valid if the contract vaguely states that an API "supports multiple concurrent requests." Specify the behaviors guaranteed when operations overlap.

A concurrency contract should describe:

- Initial state and data domain.
- Operations that can run concurrently.
- Preconditions and authorization.
- Outcomes or effects of each operation.
- Operation atomicity.
- Ordering or priority rules if any.
- Consistency level guaranteed for reads.
- Invariants that must always hold.
- Handling of retries, timeouts, and duplicate requests.
- Convergence deadlines when data updates asynchronously.

### 2.1. Invariants hold across every valid schedule

An invariant is a property that must hold in all states permitted by the contract.

Example for a class with capacity N:

- Enrolled count does not exceed N.
- Remaining seats are non-negative.
- One learner has at most one active enrollment for the same class.
- One confirmed request corresponds to exactly one enrollment record.
- Remaining seats equal capacity minus seat-holding enrollments per status rules.

Invariants are stronger than a single expected value because they apply across multiple schedules and datasets.

### 2.2. Distinguishing outcomes from ordering

A contract may specify outcomes without specifying completion order. For instance, two independent requests can finish in any order.

Other contracts may mandate explicit ordering:

- A read after a write completed must observe the new value.
- A cancel command after a create command must not revert the resource back to created state.
- Events sharing the same key must be processed in emission order.
- A committed transaction must not be overwritten by a stale operation.

Tests must distinguish what is guaranteed from what is left to the scheduler.

## 3. Defining the set of valid outcomes

Instead of writing a single expected result, describe the acceptance set or conditions. This set can be:

- A finite set of values.
- A set of final states.
- A logical predicate.
- A set of histories explainable by a sequential model.
- An outcome range with time bounds.
- A combination of responses, stored state, and side effects.

For example, two requests concurrently create resources with auto-generated IDs. Specific IDs are unknown beforehand, yet the contract requires:

- Both requests succeed if there are no conflicting constraints.
- The two IDs are distinct.
- Both resources exist and belong to the right creators.
- No third record exists.
- Each response contains the ID matching its created resource.

### 3.1. Atomic counter example

Suppose initial `counter` is 10 and two increment operations run concurrently. The contract mandates each operation adds exactly 1 and returns the post-increment value.

Valid response outcomes are:

| Operation | Possible response |
|---|---:|
| A | 11 |
| B | 12 |

or:

| Operation | Possible response |
|---|---:|
| A | 12 |
| B | 11 |

The valid outcome set consists of both permutations of 11 and 12, provided:

- Both responses differ.
- Final value is 12.
- No increment was lost.
- Each operation counted once only.

Outcome A=11, B=11, final counter=11 is a violation, even though each response looks plausible in isolation.

### 3.2. Independent operations example

Two requests update two different profiles. Without shared constraints, completion order does not matter. Valid outcome is both updates persisted accurately.

Tests need not force A to finish before B. They must verify both changes exist without accidentally overwriting each other.

### 3.3. One-winner example

Two requests concurrently claim the unique name `course-code-01`. The contract requires uniqueness.

Two valid outcomes exist:

- Request A succeeds, B gets a conflict error.
- Request B succeeds, A gets a conflict error.

In both cases:

- Only one record with that code exists.
- No duplicate records exist.
- Failed request creates no partial data.
- Conflict error conforms to contract structure.

Never require A to always win unless a concrete priority rule exists.

## 4. Valid outcomes vs. contract violations

A practical technique is building a comparison table per observable property.

| Situation | Valid when | Violation when |
|---|---|---|
| Request A finishes before B | Operations have no required ordering | Contract requires B to depend on committed A |
| Either A or B wins | Contract defines no priority | Priority rule exists and system picked the wrong one |
| Read observes stale value | Contract permits eventual consistency within a defined window | Exceeds SLA or violates read-your-writes |
| Responses arrive in varying orders | Overlapping operations without committed order | Non-overlapping operations inverted against contract |
| One request receives conflict | Uniqueness permits only one operation to succeed | Both succeed creating duplicates |
| Retry gets processed response | Idempotency key requires replaying old outcome | Retry creates additional business effects |
| Deadlock triggers transaction retry | Contract permits controlled retries | Transaction loses data or error goes unhandled |

There is no single universally "correct" outcome across all systems. Acceptance criteria must come from the API contract, database consistency level, business rules, and operational limits.

## 5. Using operation histories to evaluate correctness

In concurrency testing, inspecting only final state is sometimes insufficient. Two different histories can end at the same value while one history returned an invalid response mid-execution.

A history logs operation invocations and responses, typically including:

- Executing client or thread.
- Operation name.
- Arguments.
- Invocation start time.
- Response receipt time.
- Outcome or error.
- Request, transaction, or idempotency key if any.

Example:

~~~text
A: invoke readBalance(account-1)
B: invoke deposit(account-1, 50)
B: return success
A: return 100
~~~

If initial balance was 100 and deposit completed before `readBalance` returned, returning 100 can violate a linearizable contract. If both operations overlapped and `readBalance` logically completed before deposit, returning 100 may be valid. Examine invocation and return intervals, not merely log write order.

### 5.1. Invocation time and completion time

An operation has:

- Invocation: when the client starts the call.
- Response: when the client receives the outcome.

If A's response happens before B's invocation, A completed before B began. A linearizable contract requires serialization order to preserve this real-time relationship.

If two operations' intervals overlap, the system may pick any serialization order permitted by the contract.

### 5.2. Complete histories and in-flight operations

When a test finishes, some operations may still be running or timed out. Never assume a timeout is automatically a business failure or success.

Record:

- Did the client receive a response?
- Did the server commit before the timeout?
- Did retries reuse the same idempotency key?
- Can transaction status be queried?
- Does the contract define timeout as an unknown outcome or guaranteed uncommitted failure?

A client-side timeout does not prove the server did not execute the operation. This is why retry and idempotency tests must inspect persisted state.

## 6. Linearizability: each operation appearing at an atomic point

Linearizability is a strong consistency criterion for concurrent operations. Every operation can be viewed as taking effect at a single instant between its invocation and return, and that order must preserve the real-time order of non-overlapping operations.

In other words, a concurrent history must be equivalent to a valid sequential execution without reversing the order of two operations where the first finished before the second started.

### 6.1. Valid example

Initially `counter = 0`. Two atomic increment operations A and B overlap.

History:

~~~text
A: invoke increment()
B: invoke increment()
A: return 1
B: return 2
~~~

Explainable by sequential order A then B. If responses flipped to B returning 1 and A returning 2, explainable by B then A. Both are valid because the operations overlapped.

### 6.2. Violation example

~~~text
A: invoke increment()
A: return 1
B: invoke increment()
B: return 1
~~~

If initial `counter` is 0 and increment must add atomically, no sequential ordering explains both responses. B started after A finished yet still saw 1. This is a violation.

### 6.3. Linearizability is not the default requirement for every system

Some systems allow stale reads for a window or guarantee eventual consistency only. Do not apply a linearizability oracle to a system that does not promise that consistency level.

Before using a linearizability checker, confirm:

- Which operations are promised to be linearizable?
- Over which resource or key scope?
- Do reads and writes share the same consistency guarantee?
- Are there caches or lagged read replicas?
- At what moment is an asynchronous operation considered complete?

## 7. Serializability and database isolation

Serializability is a property of transactions: concurrent execution outcomes match some sequential execution of those transactions. It is commonly used to describe database transaction isolation levels.

Linearizability and serializability are related yet distinct:

- Serializability focuses on equivalence to some sequential ordering of transactions.
- Linearizability additionally requires preserving real-time ordering across non-overlapping operations.
- A database with serializable transactions does not automatically make every cache or read API linearizable.

Tests must match the actual isolation level and semantics committed by the system.

### 7.1. Common anomalies to test

| Anomaly | Description | Risk |
|---|---|---|
| Dirty read | Reading uncommitted data from another transaction | Acting on state that may roll back |
| Non-repeatable read | Reading the same row twice sees different values | Calculations built on unstable snapshots |
| Phantom read | Re-running a predicate query returns a different row set | Aggregations or conditional checks shift mid-flight |
| Lost update | One update overwrites another | Lost modifications |
| Write skew | Transactions update different rows yet jointly break an invariant | Violated cross-record rules |
| Read skew | Reading values across inconsistent points in time | Decisions made from unsynchronized state |

A given isolation level may prevent some anomalies while permitting others. Read database documentation, settings, and transaction usage; do not guess from isolation names alone.

### 7.2. Write skew example

Suppose a shift requires at least one doctor on duty. Doctors A and B are both on duty.

Two transactions concurrently check that the on-duty count is 2:

- Transaction A turns off A's on-duty status.
- Transaction B turns off B's on-duty status.

If both read the same snapshot and update different rows, both may commit, dropping the on-duty count to 0. Each transaction individually saw a valid condition, yet the combined result breaks the invariant.

Tests must run both transactions concurrently and assert the final invariant: at least one doctor remains on duty. Asserting only individual success responses or row updates misses the bug.

### 7.3. Deadlocks and retries

Deadlocks can occur when transactions acquire locks in opposite orders. Databases typically choose a victim transaction and roll it back.

A valid outcome may include:

- One transaction commits.
- The other transaction gets a deadlock error and is retried.
- After retry, both business effects apply once each.

Tests must verify:

- Deadlocks are detected and classified.
- Retries apply only to eligible errors.
- Rolled-back transactions leave no partial data.
- Retries do not duplicate effects.
- Retry limits and final error reporting exist.

Do not demand every concurrent request succeed on the first try if the contract allows deadlock retries.

## 8. Consistency models in distributed systems

In distributed systems, data may be replicated across nodes or updated asynchronously. A read may observe stale data for a period while still complying with the contract.

Distinguish these guarantees:

- **Strong consistency / linearizable read:** reads reflect committed updates under strong ordering guarantees.
- **Eventual consistency:** if new updates stop and the system operates normally, replicas eventually converge.
- **Read-your-writes:** a client observes its own updates after a successful write under contract conditions.
- **Monotonic reads:** a client never sees data regress to an older version after observing a newer version.
- **Causal consistency:** causally related operations are observed in causal order.

Not every system provides all of these guarantees. Tests must choose the right oracle.

### 8.1. Eventual consistency requires verifiable bounds

"Data will sync after a while" is too vague for an expected result.

Contracts must specify:

- When the convergence timer begins.
- Which resources or update types apply.
- Target SLA or time threshold.
- How convergence is observed.
- Behavior when the deadline is exceeded.
- Which replicas or endpoints are used for verification.

Tests may poll within a bounded window, but should never use a fixed sleep assuming every environment syncs within that duration.

### 8.2. Stale reads can be valid at certain times

For example, after updating a profile on primary, reading from a replica may return an older version if the API does not promise read-your-writes.

That is valid only within the consistency contract. If a client uses the success response to navigate immediately to a view that must display the fresh value, the product may need stronger guarantees or a version token for the client to wait on.

### 8.3. Causal order

Suppose a user creates a course and then submits an enrollment request for that course. Enrollment is causally dependent on course creation.

If the system serves reads from replicas, it should not report "course does not exist" right after the client received creation confirmation if the contract promises read-your-writes or causal consistency for that session.

Tests should capture correlation IDs or version tokens to verify causal chains rather than relying solely on timestamps across machines.

## 9. Designing oracles that accept multiple outcomes

Concurrency oracles should specify acceptance predicates rather than hard-coding a single concrete outcome when order is unspecified.

An oracle can have multiple layers:

1. **Response:** every request receives an outcome within the permitted set.
2. **State:** final state satisfies invariants.
3. **Uniqueness:** no duplicate records or effects.
4. **Ordering:** mandatory ordering relations hold.
5. **Atomicity:** no partial states exist.
6. **Consistency:** reads comply with committed guarantees.
7. **Timing:** operations finish within defined bounds.
8. **Traceability:** responses link to corresponding effects.

### 9.1. Using predicates instead of fixed expected values

Suppose N requests concurrently book seats in a class with K seats left, where K < N. The oracle can assert:

- Succeeded request count equals K if all requests are valid and no secondary conditions apply.
- Rejected-due-to-full count equals N - K.
- New active enrollments equal K.
- No learner has duplicate enrollments.
- Remaining seats equal 0.
- No negative seat count exists.

If the contract permits some requests to fail for other reasons, classify errors rather than forcing N - K exclusively onto capacity rejections.

### 9.2. Accepting all permitted permutations

When a set of independent operations has no mandated order, the oracle can compare result sets instead of ordered lists.

For instance, three operations creating three independent records may return IDs in any order. Tests should assert:

- The response ID set has three unique elements.
- Each ID exists.
- Each record holds its matching payload.
- No extra records exist.
- No cross-wiring of data occurred between requests.

Never sort responses before comparing if order actually is part of the contract.

### 9.3. Ignoring only explicitly specified nondeterministic parts

You may need to normalize auto-generated IDs or timestamps in assertions. Never ignore entire responses or compare too loosely.

For example, if IDs are nondeterministic, still verify IDs are non-empty, unique, properly formatted, and point to the right resources. If timestamps allow tolerance, still verify timezone, time window, and ordering relations if required.

## 10. Practical example: booking the last seat

Suppose a class has one seat remaining. Two learners A and B submit enrollment requests.

Contract:

- Only eligible learners may enroll.
- Each learner has at most one active enrollment per class.
- Capacity cannot be exceeded.
- Enrolling and decrementing seats is atomic.
- The winning request receives success; the other receives a full/conflict error per API.
- No priority between learners is defined.

### 10.1. Valid outcomes

| Outcome | A | B | New enrollments |
|---|---|---|---:|
| Valid 1 | Succeeded | Full | 1 |
| Valid 2 | Full | Succeeded | 1 |

### 10.2. Violating outcomes

- Both A and B succeed when only one seat remained.
- New enrollments equal 2.
- Remaining seats become -1.
- One request returns success without a corresponding record.
- One request fails yet still creates an enrollment.
- Two records created for the same learner.
- Enrollment record exists yet seat counter was not updated.
- Seat counter decremented twice for one enrollment.

### 10.3. Detailed test case

**TC-CONC-BOOK-01 — Two requests compete for the last seat**

- **Goal:** Verify only one request secures the final seat.
- **Preconditions:** Class capacity is 20, 19 active enrollments exist; A and B are eligible and not yet enrolled.
- **Action:** Use a barrier to fire both requests nearly concurrently.
- **Response outcome:** One succeeds; one is rejected due to full capacity or conflict per contract.
- **State assertions:** Total active enrollments equal 20; remaining seats equal 0; no duplicate enrollments.
- **Linkage assertions:** Winning request maps to exactly one record; failed request creates no record.
- **Not required:** A or B specifically winning.
- **Evidence:** Request IDs, responses, enrollment records, before/after seat counts.

Repeat tests across multiple schedules or runs to improve interleaving coverage. One pass does not prove all schedules safe.

## 11. Practical example: concurrent money transfers

Suppose accounts A and B start with balances of 100 and 50. Two transfer transactions run concurrently:

- T1 transfers 30 from A to B.
- T2 transfers 20 from B to A.

If both transactions succeed and each is atomic, final state must be:

- A = 90.
- B = 60.
- Total balance = 150.

If the system can reject one transaction due to policy or locking, valid states must reflect actual commit outcomes. However, funds must never be deducted from a source account without crediting the destination account when the contract mandates atomic transfers.

### 11.1. Invariants

- Total funds across both accounts are conserved absent fees or minting/burning.
- Neither account goes negative if overdrafts are forbidden.
- Each committed transaction has one matching debit and credit.
- Rolled-back transactions leave no half-applied effects.
- Retries do not transfer funds twice.
- Ledgers and balances stay consistent per system rules.

### 11.2. Interleaved schedule tests

You can set synchronization points so both transactions read balances before continuing, then let them compete on updates.

Tests must verify final state satisfies invariants and each transaction has an explicit commit or rollback state. Checking total balance alone can miss swapped transfers between accounts; inspect individual accounts and the ledger.

## 12. Controlling interleavings in tests

Concurrency bugs are hard to reproduce by spawning threads and hoping the scheduler picks the right schedule. Synchronization primitives control critical points.

Common tools:

- Barrier: waits until all workers reach a point before releasing them.
- Latch: one worker waits for a signal from another.
- Semaphore: caps how many workers enter a section simultaneously.
- Channel or queue: coordinates message exchanges.
- Test hook: pauses at a controlled internal checkpoint.
- Fake scheduler: controls task execution order in supported environments.
- Database locks or transaction hooks: build intentional transaction schedules.

### 12.1. Barrier example

Pseudocode:

~~~python
barrier = Barrier(2)

def book(user_id):
    available = read_available_slots()
    barrier.wait()
    return create_booking_if_available(user_id, available)
~~~

This example illustrates synchronizing two workers after the read step. A real implementation must guard checking and updating properly. Barriers produce repeatable contention schedules, yet do not fix race conditions by themselves.

### 12.2. Never use sleep to force ordering

A test sleeping for a duration and assuming another thread reached a point is unstable:

- Fast and slow machines behave differently.
- Loaded CI alters timing.
- Long sleeps slow down the suite.
- Short sleeps miss target schedules.
- Defects vanish or surface randomly.

Prefer barriers, latches, events, or hooks to know precisely when workers reach synchronization points.

### 12.3. Controlling test hooks

Test hooks help reproduce races by pausing before or after an operation. Ensure:

- Hooks are enabled in tests only.
- Production semantics remain unaltered.
- Timeouts prevent tests from hanging indefinitely.
- Cleanup runs even when assertions fail.
- Hooks do not mask the very defect under investigation.

## 13. Stress testing and schedule repetition

A controlled schedule reproduces a known bug. Stress testing uncovers unanticipated interleavings by scaling workers, repetitions, and data diversity.

Parameters to vary:

- Worker count.
- Operations per worker.
- Start order.
- Batch size.
- Network latency.
- Database processing time.
- Retry frequency.
- Timeout timing.
- Replica count.
- Background load levels.

### 13.1. Stress tests do not replace oracles

A test running 100,000 iterations that checks only "program did not crash" can miss lost updates or duplicates. Assert invariants and reconcile after each round or checkpoint.

Counter example:

- Initialize `counter = 0`.
- Run W workers, each incrementing M times.
- Expected outcome is W * M if every increment succeeds once.
- Reconcile successful response count with the final value.
- If retries occur, define how many effects one logical request can create.

### 13.2. Recording seeds and failing schedules

When tests use random data or ordering, record:

- Random seed.
- Worker count.
- Iteration count.
- Timeout settings.
- Build version.
- Schedule or trace if tooling supports it.
- Request IDs and correlation IDs.
- Pre-run state snapshot.
- Outcome and violated invariant.

Without saving seeds and configuration, random failures become nearly impossible to reproduce and analyze.

## 14. Testing ordering and happens-before relations

Not every set of operations needs a total order. Many contracts require only specific before-after relations.

The happens-before relation expresses causal or synchronization order between operations. If A happens-before B, B must observe effects guaranteed by A per the memory model or system contract.

Examples:

- Write configuration then signal worker to read configuration.
- Commit transaction then return success response.
- Create resource then emit event containing resource ID.
- Finish writing temp file before renaming to final file.

Tests can verify these relations without imposing artificial order among independent operations.

### 14.1. Distinguishing mandatory vs. arbitrary ordering

| Relationship | Expectation |
|---|---|
| Independent A and B overlapping | May complete in either order |
| A finishes before B begins | B must reflect state after A if contract requires |
| A creates resource, B uses ID from A's response | B must not process before resource is ready |
| Two ordered events in same partition | Consumer preserves order within partition |
| Events in two independent partitions | Global order not necessarily guaranteed |

### 14.2. Never rely purely on timestamps to infer order

Clocks across machines can drift. Log timestamps do not reliably indicate exact causal order.

Use sequence numbers, versions, transaction IDs, offsets, correlation IDs, or synchronization primitives if provided. If timestamps must be compared, know the clock source and skew tolerance.

## 15. Testing queues, workers, and message processing

In asynchronous systems, a message may be redelivered, processed concurrently, or completed out of order.

Contracts must specify:

- Delivery semantics: at-most-once, at-least-once, or other guarantees.
- Consumer idempotency.
- Ordering within a queue or partition.
- Retry and dead-letter policies.
- Visibility timeout or lease duration.
- Offset/checkpoint persistence.
- Impact when a worker crashes after processing before ACK.

### 15.1. At-least-once and duplicate delivery

Under at-least-once, a message can arrive multiple times. Consumers must avoid applying business effects multiple times when messages represent idempotent commands.

Tests can:

1. Send a message with a stable ID.
2. Let a worker process and commit effects.
3. Simulate crash before ACK.
4. Redeliver the same message.
5. Verify the effect occurred only once per idempotency key.
6. Verify the message is eventually ACKed or dead-lettered per policy.

### 15.2. Queue ordering

If the contract guarantees order within a partition, send events with sequences 1, 2, 3 and verify the consumer applies them in order.

If ordering is guaranteed only per partition, do not assert global order across independent partitions. Verify exact guarantee boundaries instead of assuming total ordering.

### 15.3. Parallel worker processing

With multiple workers, tests should verify:

- One message is never committed twice by two workers.
- Lease expiry and redelivery do not produce duplicates.
- Slow workers do not lose messages.
- Checkpoints never skip unprocessed messages.
- Dead-letter queues hold the exact failed message and reason.
- One failing message does not block independent messages indefinitely if policy allows continuing.

## 16. Timeouts, cancellations, and unknown outcomes

Timeouts represent a special concurrency state. The client may not know whether the operation committed.

For example, the server commits a payment and the response drops on the network. The client times out and retries. Without server-side idempotency, a double charge occurs.

### 16.1. Distinguishing timeouts before vs. after commit

Cases to test:

- Timeout before server begins processing.
- Timeout mid-processing before commit.
- Timeout after commit before sending response.
- Client cancels request yet server still completes.
- Worker crashes after commit before ACK.
- Retry arrives while initial request is still running.

Expected results must derive from the contract:

- Request not executed yet.
- Request still processing.
- Request completed and queryable.
- Retry returns stored outcome.
- Retry gets conflict or in-progress status.

### 16.2. Idempotency keys

For transaction-creating operations, clients may pass an idempotency key. Tests must verify:

- Same key and same payload do not trigger a second effect.
- Same key with different payload follows contract handling, typically conflict.
- Two concurrent requests with the same key produce one business outcome.
- Retries receive the matching outcome.
- Keys expire per policy without causing duplicates within the protection window.

### 16.3. Cancellation does not equal rollback

A client stopping its wait does not necessarily abort the server operation. Tests must distinguish client-side cancellation, server-acknowledged cancellation, and transaction rollback.

Never expect data to remain untouched simply because a client closed its connection.

## 17. Atomicity and intermediate states

An operation may execute multiple internal steps while the contract requires effects to appear atomic.

For instance, order creation involves:

- Creating order.
- Reserving inventory.
- Recording payment intent.
- Emitting events.

If one step fails, the system must roll back or execute saga/compensation per design.

Tests should check:

- Final state on success.
- Final state on failure.
- No partial effects violating contract.
- Compensations execute accurately.
- Retries do not duplicate already-committed effects.
- Intermediate states are exposed only if contract allows.

### 17.1. Atomic transactions vs. sagas

A database transaction provides atomicity within one database. Multi-service workflows rarely share a single distributed transaction; they often use sagas with compensating steps.

Saga tests must specify:

- Forward steps.
- Potential failure points.
- Committed state at each service.
- Compensating actions.
- Final state after successful compensation.
- Handling when compensation itself fails.

Never impose "everything rolls back instantaneously" when the architecture commits to eventual compensation. Specify final states and recovery SLAs instead.

## 18. Model-based testing and history checking

For complex operations, you can model the system as a state machine or simple sequential specification and verify whether concurrent histories conform to the model.

A model comprises:

- Initial state.
- Operations.
- Invocation preconditions.
- State transitions.
- Valid responses.
- Invariants.
- Concurrency rules.

Counter example:

~~~text
State: counter = n

Operation increment:
  precondition: none
  effect: counter = counter + 1
  response: new counter

Invariant:
  counter = initial + committed increments count
~~~

A history checker searches whether any sequential order of overlapping operations explains the observed results while honoring real-time order of non-overlapping operations.

### 18.1. Model-based testing

Model-based testing generates operation sequences and compares the real system against the model. For concurrency, models can include multiple actors and shared state.

Example:

- Actor A creates a registration.
- Actor B cancels a registration.
- Actor C reads state.
- Operations can overlap.
- Model defines permitted final states and responses.

Do not model every implementation detail. Focus the model on observable contract semantics.

### 18.2. Bounded schedule exploration

Schedule counts explode with worker and step counts. Bound exploration by:

- Actor count.
- Operation count.
- Synchronization points.
- Schedule depth.
- High-risk interleavings.
- Representative initial states.

Model checkers or deterministic schedulers systematically explore schedules. Random stress testing complements this, yet does not prove all schedules were checked.

## 19. Tools for detecting concurrency defects

Different tool categories observe different aspects.

| Tool type | Can detect | Cannot prove by itself |
|---|---|---|
| Thread/data race detector | Unsynchronized memory access per tool model | Business rules are correct |
| Lock/monitor profiler | Contention, deadlocks, or wait durations | Absence of lost updates across schedules |
| Database transaction logs | Locks, deadlocks, retries, and commits | API responses are always right |
| Stress harness | Defects surfacing under load or varied schedules | Every schedule was exercised |
| History checker | Whether history fits a consistency model | Business oracle was specified correctly |
| Model checker | Violations within bounded model | All production behaviors fit the model |
| Distributed tracing | Cross-service relationships and latencies | Clocks and log order are always exact |

Combining multiple evidence sources yields more accurate defect triage. A clean race detector never proves a system lacks business-level race conditions.

## 20. Defect classification and avoiding false positives

When a concurrency test fails, classify the discrepancy:

- Outcome outside the permitted set.
- Invariant violation.
- Mandatory ordering violation.
- Consistency guarantee violation.
- Timeout or deadlock exceeding bounds.
- Retry duplicate.
- Test setup failed to build the intended schedule.
- Overly tight oracle asserting unpromised ordering.
- Resource-starved or unstable test environment.

### 20.1. False positives from overly strict expected results

For instance, a test demands Request A always get a smaller ID than Request B even though both requests are independent and the contract specifies no ID assignment order. A run where B gets an ID first is not a defect.

Fix by asserting:

- Both IDs are valid.
- Both IDs are unique.
- Each ID maps to the right payload.
- No missing or extra records exist.

### 20.2. False negatives from overly broad assertions

For instance, a test checks only that total records equal 2 after two requests. Both records might belong to User A while User B got none.

Verify relationships and individual record contents, not counts alone.

### 20.3. Distinguishing flaky tests from flaky products

Tests can flake due to:

- Sleeps and unstable timing.
- Unreset state.
- Shared fixtures between tests.
- Not awaiting worker termination.
- Too-short timeouts.
- Oracles relying on log order.
- Cleanup running while workers remain active.

Meanwhile, the product may harbor a real race that the test only triggers intermittently. Save traces, seeds, and state to distinguish the two.

## 21. Test case design and evidence

Concurrency tests must document schedules or synchronization conditions so others can reproduce them.

Test case template:

| Field | Content |
|---|---|
| Test ID | Test identifier |
| Requirement / Contract ID | Source rule |
| Resource | Shared resource or lock key |
| Initial state | Starting state |
| Actors | Workers or clients |
| Operations | Each actor's operation |
| Synchronization | Barrier, latch, hook, or scheduler |
| Allowed outcomes | Set of valid outcomes |
| Forbidden outcomes | Violating outcomes |
| Invariants | Properties to preserve |
| Consistency guarantee | Committed consistency level |
| Timeout / retry | Limits and policy |
| Evidence | History, responses, traces, and final state |

### 21.1. Outcome verification table example

Suppose two requests concurrently claim a unique resource code:

| Property | Acceptance criteria |
|---|---|
| Responses | One success and one conflict |
| Record count | Exactly one |
| Unique key | No duplicates |
| Winning request | May be A or B |
| Losing request | Creates no data |
| Audit | Logs only one creation success event |
| Retry same key | Creates no extra records |

### 21.2. Recording history

An evidence record might look like:

~~~text
run_id: RUN-2027-0042
test_id: TC-CONC-BOOK-01
initial_available_slots: 1

A invoke: 10:00:00.100
B invoke: 10:00:00.101
B response: 201 Created, booking_id=BK-02
A response: 409 CapacityFull

final_active_bookings: 20
final_available_slots: 0
duplicate_booking_count: 0
result: PASS
~~~

Timestamps above are illustrative. In distributed systems, record timestamps alongside clock sources and correlation IDs; never treat unsynchronized timestamps as sole proof of causal order.

## 22. Concurrency test design and execution workflow

Apply the following process:

1. **Identify competing operations:** pick operations reading or writing the same resource, key, or invariant.
2. **Read the contract:** capture atomicity, ordering, uniqueness, consistency, and retries.
3. **Define invariants:** write conditions that must hold under every valid schedule.
4. **Describe outcome sets:** specify permitted responses and final states.
5. **Define forbidden outcomes:** list lost updates, duplicates, overselling, or illegal orderings.
6. **Prepare initial data:** pick boundary states prone to contention.
7. **Control interleavings:** use barriers, latches, hooks, or schedulers.
8. **Collect history:** record invocations, responses, transactions, and correlation IDs.
9. **Evaluate oracle:** verify responses, state, ordering, and invariants.
10. **Repeat schedules:** scale workers, rounds, and controlled timing variations.
11. **Inject faults:** test timeouts, retries, crashes, or deadlocks at key points.
12. **Reproduce failures:** save seeds, traces, initial state, and failing schedules.
13. **Regression testing:** preserve minimal reproducers as regression tests.
14. **Report limitations:** document tested consistency levels, schedule counts, and uncovered scope.

### 22.1. Risk-based prioritization

Prioritize concurrency testing for:

- Balances, payments, and transfers.
- Inventory, capacity, and reservations.
- Usage limits or quotas.
- Order state transitions.
- Permissions and ownership.
- Unique ID or key generation.
- Queue consumers and event processing.
- Retries after timeouts.
- Multi-writer data.
- Multi-record invariants.

Read-only operations or independent data may take lower priority, yet still require consistency verification when promised by contract.

## 23. Common pitfalls

**Expecting a single order when the contract specifies none:** Tests raise false positives whenever the scheduler selects another valid order. Describe outcome sets or predicates instead.

**Accepting any outcome because "concurrency is nondeterministic":** Ordering nondeterminism never excuses data loss or broken invariants. List forbidden outcomes explicitly.

**Checking final state alone:** Individual responses can be wrong even when final state looks right. Save and evaluate history.

**Checking responses alone:** Success responses do not prove data committed or remained duplicate-free. Check authoritative stored state.

**Using sleep to drive schedules:** Timing depends on machine and load. Use barriers, latches, or hooks.

**Running only once:** One schedule fails to cover other interleavings. Repeat with targeted schedules and seeded stress runs.

**Confusing linearizability with serializability:** The two criteria differ regarding real-time order. Choose the model matching the contract.

**Enforcing linearizability on eventual consistency systems:** Stale reads can be legal within SLA. Test the promised consistency guarantee.

**Treating timeouts as guaranteed uncommitted:** The server may have committed while the response was lost. Check state and idempotency.

**Skipping concurrent retry tests:** Two requests with the same idempotency key can both produce effects if contention handling is broken. Test concurrent duplicate keys.

**Checking counts alone:** Correct counts can still attach to wrong records. Verify keys, relations, and fields.

**Ignoring deadlocks and cancellations:** Operations may roll back or finish after client cancellation. Verify final state and retry policies.

**Trusting a clean race detector alone:** Memory tools do not verify business invariants. Combine models and business oracles.

**Not saving traces:** Non-reproducible failures are hard to fix. Save seeds, histories, versions, states, and configuration.

## 24. Concurrency test acceptance checklist

- Have operations capable of running concurrently been identified?
- Are shared resources or invariants clear?
- Which atomicity and consistency levels does the contract declare?
- Is mandatory ordering distinguished from arbitrary ordering?
- Has the set of valid outcomes been described?
- Have violating outcomes been listed?
- Do tests assert invariants across multiple schedules?
- Are per-request responses checked?
- Are invocation and response histories logged?
- Are interleavings controlled using synchronization mechanisms?
- Is dependence on fixed sleeps avoided?
- Are timeouts and retries tested?
- Are duplicates, lost updates, and partial effects checked?
- Are deadlocks and rollbacks verified per policy?
- For eventual consistency, is the convergence SLA clear?
- For queues, are delivery semantics and ordering scope clear?
- Are random seeds and traces saved for reproduction?
- Do tests distinguish product defects from environment defects?
- Are scope limits and untested schedules reported?

## Conclusion

Concurrency testing requires defining the set of outcomes allowed by the contract rather than assuming a single valid outcome. Designers must specify operations, mandatory ordering, invariants, atomicity, and consistency guarantees; then apply histories, predicate-based oracles, and synchronized schedules to evaluate every run. Completion order may vary legally, yet lost updates, duplicates, overselling, partial states, or causal violations must still be caught. Combining intentional schedules, stress tests, history checking, and reproducible evidence lets a test suite accommodate valid concurrency nondeterminism while safeguarding business contracts.
