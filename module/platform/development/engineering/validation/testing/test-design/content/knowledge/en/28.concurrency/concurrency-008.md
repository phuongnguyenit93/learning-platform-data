# Limits of Reasoning from a Single Execution Schedule or Run

Concurrency testing faces a challenge absent in sequential testing: the exact same program and inputs can produce different observable outcomes depending on how threads, tasks, or processes interleave. One passing run tells you only that one specific execution schedule failed to expose a bug. It does not prove other schedules are safe.

For example, two learners enroll in a course with only one seat left. In one run, the system finishes processing Request A before starting Request B, so only one learner is enrolled. That run passes. Yet if both requests read the seat count before either updates it, both may be accepted. A single sequential schedule fails to expose this defect.

An **execution schedule** describes the order in which steps of concurrent tasks execute and interleave. A **run** observes just one concrete schedule under a specific configuration, load, dataset, and environment. Consequently, you cannot generalize "the test passed once" into "no race condition exists," "no updates can be lost," or "all orderings are correct."

This lesson focuses on the limits of reasoning from a single schedule or run. Testers need to understand what one PASS actually proves, build oracles grounded in invariants and contracts, intentionally force meaningful competing schedules, and combine controlled tests with stress tests, repetition, and schedule exploration. The goal is gathering stronger evidence without claiming that a finite number of runs proves every schedule safe.

## Learning objectives

After this lesson, learners can:

- Explain why a single concurrent run provides evidence only for the observed schedule.
- Distinguish inputs, execution schedules, outcomes, and environment state.
- Recognize race conditions, lost updates, check-then-act, and synchronization defects.
- Describe happens-before relationships and interleaving points that can alter outcomes.
- Write oracles grounded in invariants, atomicity, and business contracts.
- Design controlled tests using barriers, latches, hooks, or schedulers.
- Distinguish repetition/stress testing from systematic schedule exploration.
- Use histories and linearizability to evaluate concurrent operations where appropriate.
- Analyze why a defect surfaces only under specific schedules.
- Document schedule coverage limits and confidence levels of results.
- Avoid drawing absolute conclusions from a single PASS or finite repetitions.

## 1. One run is only one observation

In sequential testing, identical inputs and initial state normally produce the same operation sequence. In concurrency testing, the scheduler, OS, runtime, machine load, and I/O completion timing can alter interleavings.

Suppose two tasks both execute:

~~~text
Task A: read seats -> check availability -> decrement seats -> enroll
Task B: read seats -> check availability -> decrement seats -> enroll
~~~

If A completes before B reads, B observes the updated state. If both A and B read the old state before either writes, both may conclude seats remain.

One run might happen to produce the schedule:

~~~text
A: read
A: check
A: update
A: enroll
B: read
B: check
B: reject
~~~

This schedule does not reveal the over-capacity bug. Yet another schedule could be:

~~~text
A: read
B: read
A: check
B: check
A: update
B: update
A: enroll
B: enroll
~~~

If check and update are non-atomic, the second schedule causes enrollments to exceed capacity.

### 1.1. What does PASS actually tell us?

When a concurrency test passes, the accurate conclusion is:

- For the code version, configuration, data, and environment used;
- under the execution schedule produced by the scheduler or enforced by the test;
- the observed assertions held true.

That result does not prove:

- Every interleaved schedule is correct.
- No race condition exists along untriggered paths.
- No deadlock or starvation occurs under other load conditions.
- No defect appears only on different architectures, runtimes, or core counts.
- Tasks always finish within untested time limits.

Always state the observed scope instead of extrapolating beyond the evidence.

### 1.2. A single FAIL also requires careful interpretation

A failing run is valuable evidence that specific conditions revealed a discrepancy. Still, distinguish:

- Product defects reproducible using saved schedules and data.
- Timeouts caused by slow systems or overloaded environments.
- Test defects from misconfigured barriers, latches, or cleanup.
- Assertions relying on an unguaranteed ordering.
- Interference from other tests sharing data or resources.

A non-reproducible failure still warrants logging and investigation. Never dismiss it simply because a rerun passed.

## 2. Inputs are not the entirety of a run's conditions

When people say "the same input," they sometimes consider only requests or data. For concurrent systems, many additional factors vary:

- Step interleavings across tasks.
- Number of threads, workers, or processes.
- CPU core count and machine load.
- I/O completion and callback timing.
- Cache, connection pool, and queue states.
- GC pauses, context switches, or timers.
- Message delivery and retry order.
- Lock and resource contention levels.
- Runtime, driver, and OS versions.

Two runs with identical requests under different schedules can yield different results. Conversely, two runs with the same seed or data are not guaranteed to produce identical schedules unless the scheduler and environment are controlled.

### 2.1. Distinguishing four components

| Component | Description | Example |
|---|---|---|
| Business input | Requests and initial data | Two learners enroll in one course |
| Initial state | System state before running | Course has one seat left |
| Execution schedule | Order of interleaved steps | Both requests read before updating |
| Environment | Runtime, host, load, and dependencies | 4 workers, test database, loaded CI |

When a test fails, capture enough information to tell which component changed.

### 2.2. Same outcome does not imply same schedule

Different schedules can yield the same valid outcome. Observing identical final state does not prove all orderings were exercised. The test might simply have failed to trigger the hazardous schedule, or assertions might inspect only part of the state.

Conversely, differing outcomes do not automatically indicate bugs. If the contract lets two independent tasks finish in either order, event order can vary while business state remains valid.

## 3. Execution schedules and interleaving points

A concurrent task typically involves small steps: reading data, computing, checking conditions, writing state, emitting events, or returning results. The scheduler can switch execution between steps.

### 3.1. Sequential schedules vs. interleaved schedules

With tasks A and B, a sequential schedule could be:

~~~text
A1 -> A2 -> A3 -> B1 -> B2 -> B3
~~~

Or:

~~~text
B1 -> B2 -> B3 -> A1 -> A2 -> A3
~~~

An interleaved schedule could be:

~~~text
A1 -> B1 -> A2 -> B2 -> A3 -> B3
~~~

An interleaved schedule is hazardous only when that ordering exposes a dependency or contention that code handles improperly. Not every step permutation is valid; intra-task ordering and synchronization primitives constrain feasible schedules.

### 3.2. Schedule space grows rapidly

With many tasks and preemption points, the number of schedules grows exponentially or factorially depending on the model. Even with modest step counts, valid interleavings quickly outstrip exhaustive testing.

Therefore, practical testing needs to:

- Prioritize contention points and synchronization boundaries.
- Construct schedules representing known risks.
- Use invariants to validate across many schedules.
- Systematically explore schedules within small scopes when possible.
- Use stress tests to raise chances of hitting rare schedules.
- Document uncovered schedule space.

Some tools apply partial order reduction to skip schedules differing only in the ordering of independent operations. This helps when dependencies are modeled accurately, though it never removes the need to identify interacting events properly.

## 4. Happens-before relationships and synchronization

A **happens-before** relationship guarantees one operation precedes another per the platform's memory model or synchronization mechanisms. It separates guaranteed ordering from coincidental observation.

Example:

- One thread writes data and unlocks a mutex.
- Another thread locks the same mutex and reads the data.
- Synchronization guarantees prior writes are visible after acquiring the lock.

Without proper synchronization, tests must not assume Thread B sees all changes from Thread A merely because A usually runs first in local dev.

### 4.1. Ordering mechanisms

Depending on language and runtime:

- Mutexes or locks.
- Semaphores.
- Atomic operations.
- Channels or message passing.
- Future/Promise completion.
- Latches, barriers, and condition variables.
- Database transactions and locks.

Each mechanism has distinct semantics. Tests must use the exact mechanism employed by the product and understand its limits.

### 4.2. Do not use sleep to create happens-before

Example:

~~~text
thread A: write sharedValue
thread A: sleep(10ms)
thread B: read sharedValue
~~~

Sleep creates no synchronization relationship between threads. It only shifts scheduling odds. The test can pass on one machine and fail on another.

If Thread B must read after Thread A writes, use a latch, barrier, lock, or proper synchronization primitive.

### 4.3. Data races and race conditions

**Data race** typically refers to multiple threads accessing the same memory location, at least one being a write, without proper memory-model synchronization. In some languages, data races cause undefined behavior or memory model violations.

**Race condition** is broader: outcome depends on execution order or timing. It can happen even when every individual memory operation is atomic—for instance, check-then-act combining two separate atomic operations that are not atomic together.

Tests must identify the risk type:

- Shared-memory data races.
- Lost updates.
- Check-then-act.
- Double execution.
- Deadlocks or livelocks.
- Starvation.
- Wrong event ordering.
- Multi-resource consistency.

## 5. Example: lost update

Suppose two tasks concurrently increment a counter:

~~~javascript
let count = 0;

async function increment() {
  const current = count;
  await yieldControl();
  count = current + 1;
}
~~~

If A and B both read `count` as 0, both compute 1 and write 1. Final value is 1 despite two calls to `increment`. This is a lost update.

### 5.1. Why might a single run miss this?

If A finishes before B reads:

~~~text
A: read 0
A: write 1
B: read 1
B: write 2
~~~

The result is 2 and the test passes. This schedule does not prove incrementing is safe; it merely failed to trigger the update-losing interleaving.

### 5.2. Schedule that exposes the defect

~~~text
A: read 0
B: read 0
A: write 1
B: write 1
~~~

The result is 1. A test placing a barrier after the read step intentionally forces both tasks to read the stale value before writing.

### 5.3. Oracle

If the contract states both concurrent increments must be recorded fully:

- Final result must equal 2.
- No updates are lost.
- If audits or events exist, counts match contract.

Never check only that both Promises resolved. Both operations can return success while final state is wrong.

## 6. Example: check-then-act and capacity limits

Suppose a course has one seat left. Logic:

~~~javascript
async function enroll(learnerId) {
  const seats = await repository.getRemainingSeats();
  if (seats <= 0) throw new CourseFull();

  await repository.setRemainingSeats(seats - 1);
  await repository.createEnrollment(learnerId);
}
~~~

Two requests can both read 1. Both pass the condition, both write 0, and both create enrollments. Final `remainingSeats` looks valid while actual enrollments reach 2.

### 6.1. Business invariants

If initial capacity is C and active enrollments equal E:

\[
0 \le E \le C
\]

With reservations:

\[
activeEnrollments + activeReservations \le capacity
\]

Tests must verify invariants on final state and key intermediate states when required by contract.

### 6.2. Schedule to construct

1. A and B submit requests together.
2. Both read remaining seats as 1.
3. Both evaluate capacity as available.
4. Release both tasks to update.
5. Wait for both to finish.
6. Read enrollments, reservations, and remaining seats.

Expect only one request confirmed, with the other rejected or retried per contract. Tests must not force A to always win when no priority policy exists.

### 6.3. Testable fix

One solution uses a conditional update inside a transaction:

~~~sql
UPDATE courses
SET remaining_seats = remaining_seats - 1
WHERE id = @course_id
  AND remaining_seats > 0;
~~~

The caller must check the updated row count and insert the enrollment inside the same transaction or consistency guard. Tests using an in-memory fake repository cannot prove real database locking and transactions; write integration tests against a suitable database.

## 7. Oracles for concurrency testing

In concurrency testing, checking a single run's concrete outcome can be either too strict or too loose. Derive oracles from contracts and invariants.

### 7.1. Invariants

An invariant must always hold across specified states:

- Capacity is never exceeded.
- Account balances stay non-negative unless overdraft is permitted.
- One idempotency key never creates two successful transactions.
- Each reservation is confirmed or released per rules.
- Terminal states never revert to earlier states if forbidden by contract.
- Every message is processed under promised delivery semantics.

Invariants are usually stronger than asserting one specific value from one schedule.

### 7.2. Valid outcomes may not be unique

If two learners compete for one seat, the system may accept A or B depending on schedule. Absent priority rules, tests should check:

- Exactly one learner is confirmed.
- The other receives a valid rejection.
- Capacity is not exceeded.
- No duplicate side effects occurred.

Do not hard-code the winner if the contract leaves it unspecified.

### 7.3. Checking both outcomes and history

Final state can mask intermediate bugs. For instance, the system creates two reservations and deletes one; final state looks right, yet two confirmation events were emitted.

When side effects are part of the contract, also verify:

- State transition history.
- Emitted event counts.
- Payment transactions.
- Audit logs.
- Created and released reservations.
- Retries or callbacks.

### 7.4. Oracles must not rely on accidental schedules

If a test expects A to finish before B just because A is launched first, the test assumes a schedule the scheduler does not promise. Use a barrier to force order when an explicit order is under test, or write an oracle accepting all valid outcomes when order is unspecified.

## 8. History and linearizability

For concurrent operations modelable as atomic steps, **linearizability** is a strong criterion: each operation can be viewed as taking effect at an instant between invocation and return, and completion order must respect real-time order.

A history records:

- Invocation time or order.
- Operation inputs.
- Response time or order.
- Result or error.
- Overlap relations among operations.

### 8.1. Example

~~~text
Client A: invoke reserveSeat()
Client B: invoke reserveSeat()
Client A: return CONFIRMED
Client B: return FULL
~~~

With one seat remaining, this history fits a sequential model: A processed first, B second.

If both A and B return `CONFIRMED`, the history cannot be explained by a single-seat capacity model if both create active reservations.

### 8.2. When to use linearizability?

Suitable for:

- Shared counters or registers.
- Reservations and capacity limits.
- Unique keys.
- Idempotency keys.
- State-updating APIs needing atomic behavior.

Not every system needs linearizability. Some tolerate eventual consistency, lagged projections, or provisional results. Apply criteria matching the contract instead of imposing linearizability indiscriminately.

### 8.3. Checking history

A checker attempts to find whether an observed history matches at least one valid sequential order while preserving real-time constraints. With many operations, permutations grow fast, so bound scope, use reference models, and optimize search.

Never judge by sorting results purely by return time. Examine invocation/return intervals and valid sequential rules together.

## 9. Building controlled schedules with synchronization primitives

To test a specific race condition, establish intentional interleaving points using barriers, latches, semaphores, and test hooks.

### 9.1. Barrier

A barrier pauses multiple tasks at one point until all arrive, then releases them together.

Example:

~~~text
barrier = Barrier(parties = 2)

task A:
    valueA = readSharedValue()
    barrier.wait(timeout)
    writeSharedValue(valueA + 1)

task B:
    valueB = readSharedValue()
    barrier.wait(timeout)
    writeSharedValue(valueB + 1)
~~~

When both read before the barrier, the lost-update schedule is forced deliberately. The test can assert the final value equals 2.

### 9.2. Latch

A latch lets the test wait for one or more tasks to signal arrival at a point:

1. Initialize a latch with the appropriate count.
2. Each task decrements the latch upon reaching the checkpoint.
3. The test awaits the latch with a deadline.
4. Once all are ready, the test signals them to proceed.

Never wait indefinitely. If a task fails to reach the checkpoint, the test must time out and identify which task never arrived.

### 9.3. Semaphore

A semaphore caps concurrent entry into a section. Tests can verify concurrency caps or force contention by issuing fewer permits than tasks.

### 9.4. Test hooks

Insert hooks or test seams at critical points:

- After reading state.
- Before writing.
- After writing but before emitting events.
- Before committing a transaction.
- After receiving a message before acknowledging.

Enable hooks only in test configurations or inject them via abstractions. Never let test hooks accidentally alter production timing or semantics.

### 9.5. Cleanup on test failure

If one task stalls at a barrier and the test times out, remaining tasks can hang. Must:

- Set timeouts on barriers/latches.
- Cancel or release waiting tasks.
- Await task completion before teardown.
- Clean shared data and resources.
- Report clearly which task failed to reach synchronization.

## 10. Controlled testing, stress testing, and schedule exploration

These three approaches complement rather than replace one another.

| Approach | How it works | Strengths | Limits |
|---|---|---|---|
| Controlled schedules | Drive tasks to target points and coordinate steps | Deterministically reproduces target interleaving | Covers only designed schedules |
| Stress/repetition | Run many tasks and iterations under load | Raises odds of catching rare races | No guarantee of hitting hazardous schedules |
| Systematic schedule exploration | Tooling explores multiple execution orders within supported models/runtimes | Explores schedules systematically within bounds | Large schedule space; model and tool dependent |

### 10.1. Stress testing

Stress tests can:

- Increase worker count.
- Increase concurrent request count.
- Repeat across many rounds.
- Generate competing read/write load.
- Vary start timing.
- Test across varied core counts or configs.

If a test runs 10,000 times without failing, the proper conclusion is "no failure observed in 10,000 runs under this configuration." Never conclude "no race conditions exist."

### 10.2. Systematic schedule exploration

Some frameworks control the scheduler or explore feasible yield points. This catches bugs faster than random stress by targeting distinct schedules.

Coverage still depends on:

- Scheduling points visible to the tool.
- Modeling of libraries and I/O.
- Task count and exploration depth.
- State-space bounds.
- Equivalent-schedule reduction mechanisms.

Reports must explicitly state the model and exploration bounds.

### 10.3. Replaying with seeds

If tooling supports scheduler or generator seeds, record failing seeds for reproduction. However, seeds ensure reproducibility only when other factors stay constant: runtime version, worker count, config, data, and test ordering.

Not every scheduler can replay schedules from a seed alone. When impossible, capture event traces or required instrumentation.

## 11. Concurrency coverage is more than line coverage

Line and branch coverage show which code executed, yet fail to capture interleaving relationships.

A test can exercise both true and false branches sequentially without ever testing contention between two concurrent operations.

### 11.1. Coverage dimensions to consider

- Each task executed.
- Shared data access points exercised concurrently.
- Synchronization points tested.
- Before/after operation orders triggered.
- Interleavings at read-write boundaries.
- Lock or resource contention.
- Retries, timeouts, and cancellations during contention.
- Event and message orderings.
- Operation histories and final invariants.

### 11.2. Marking critical interleaving points

In code or test design, mark sections with:

- Read-modify-write.
- Check-then-act.
- Multiple updates to the same aggregate.
- Transaction commits and event emission.
- Message receipt and acknowledgment.
- Resource acquisition/release.
- Cache reads and cache updates.

Design tests that force interleavings wherever order shifts could change outcomes.

### 11.3. Do not count schedules mechanically

The raw number of tried schedules means nothing if all are equivalent or miss risky areas. One intentionally crafted schedule forcing two tasks to read before either writes can be far more valuable than thousands of random runs missing the contention point.

Report interaction classes and verified invariants, not just iteration counts.

## 12. Testing deadlocks, livelocks, and starvation

One passing run does not prove a system cannot deadlock or starve. These bugs depend on lock order, load, and schedules.

### 12.1. Deadlock

Deadlock happens when tasks wait on one another in a cycle and cannot proceed.

Example:

~~~text
Thread A holds Lock 1, waits for Lock 2
Thread B holds Lock 2, waits for Lock 1
~~~

A test can construct the schedule:

1. A acquires Lock 1.
2. B acquires Lock 2.
3. A requests Lock 2.
4. B requests Lock 1.
5. Wait up to a bound and collect thread dumps or lock states.

### 12.2. Livelock

Tasks remain active and continually yield to one another without making forward progress. Tests must assert progress, not just that threads are alive.

### 12.3. Starvation

One task is repeatedly delayed because others keep taking priority. Short runs rarely expose this. Sustained load, wait-time tracking, and clear fairness criteria are needed when fairness is promised.

### 12.4. Timeout is evidence, not a complete diagnosis

When a test times out, collect:

- Running or waiting threads/tasks.
- Held locks and resources.
- Stack traces or task traces.
- Wait durations.
- Retry counts.
- Dependency states.

Never diagnose deadlock from timeout alone without ruling out high load, slow dependencies, or a test stalled elsewhere.

## 13. Message ordering and duplicate processing

Messaging systems often redeliver, delay, or process messages concurrently. One run handling messages in order never proves every delivery order is safe.

### 13.1. Out-of-order messages

Example:

- `OrderCreated`
- `OrderPaid`
- `OrderCancelled`

If `OrderCancelled` arrives before `OrderPaid`, consumers must obey business rules: ignore, buffer pending state, enforce version guards, or reject stale events. Tests must feed all orderings allowed by broker and contract.

### 13.2. Duplicate messages

When the same message arrives twice:

- Do not create two orders.
- Do not charge twice.
- Do not emit two confirmation events if contract requires idempotency.
- Offsets or acknowledgments update accurately.

### 13.3. Race between processing and acknowledgment

If a consumer acknowledges before committing data, a crash can lose the message despite incomplete processing. If it commits without acknowledging, the message can be redelivered. Tests must verify at-least-once, at-most-once, or exactly-once semantics within the actual promised boundary.

Avoid claiming "exactly-once" loosely when only consumer idempotency or single-boundary transactions exist. State exact guarantee scope.

## 14. Analyzing a failing run

When a defect surfaces only on certain runs, preserve evidence from that failing run itself.

### 14.1. Information to preserve

- Code version and dependencies.
- Input data and initial state.
- Task count and concurrency config.
- Seed if applicable.
- Step traces and relative timing.
- Triggered barriers, hooks, or scheduler points.
- Per-task outcomes.
- Final data state and audit/event logs.
- Host environment, core count, and load.
- Stack traces or thread dumps on timeout.

Never just save a final screenshot or label it "flaky." Pinpoint the sequence of operations that produced the failure.

### 14.2. Schedule minimization

Once you capture a long trace, minimize it:

1. Retain only tasks directly involved in the failure.
2. Remove steps that do not affect state.
3. Preserve essential relative orderings.
4. Shrink dataset and loop counts.
5. Verify the failure still reproduces.
6. Convert the minimal schedule into a controlled test if possible.

Minimal schedules clarify root causes and yield stable regression tests.

### 14.3. Never dismiss a failure because a rerun passed

If the first run failed and the next passed, the bug likely depends on a rare schedule. Keep the trace, locate the interleaving point, and build a controlled test. If not yet reproduced, mark it as not yet reproduced rather than a false alarm.

## 15. End-to-end example: two learners competing for one seat

Suppose a course has capacity 30 and currently 29 active enrollments. Learners A and B submit requests nearly concurrently.

### 15.1. Contract

- Active enrollments must not exceed 30.
- Each learner has at most one active enrollment per course.
- Each request is confirmed or rejected according to reservation outcome.
- No confirmation event is emitted for rejected requests.
- No duplicate payment is created if the course is paid.

### 15.2. A sequential schedule that passes

~~~text
A: reserve -> success
A: save enrollment
A: publish confirmed
B: reserve -> full
B: return rejected
~~~

Outcome is right, yet reflects only this schedule.

### 15.3. Competing schedule to test

~~~text
A: read active count = 29
B: read active count = 29
A: evaluate capacity
B: evaluate capacity
A: create reservation
B: create reservation
A: save enrollment
B: save enrollment
~~~

If reservation is non-atomic, the system may create 31 enrollments.

### 15.4. Controlled test

1. Seed 29 enrollments.
2. Spawn two tasks A and B.
3. Place a barrier right after both read enrollment or seat count.
4. Release the barrier only once both arrive.
5. Wait for both requests to complete within a deadline.
6. Read enrollment and reservation state from the test's real data source.
7. Assert invariants and events.

### 15.5. Expectations

- Exactly one new enrollment is confirmed.
- Total active enrollments do not exceed 30.
- The other request receives rejection or retry per contract.
- Only one confirmation event is emitted.
- No leaked reservations or payments exist.

Tests need not prescribe whether A or B wins. If the product defines an explicit priority policy, add assertions for that policy.

## 16. Risk-based test planning

You cannot test every schedule. Select schedules by potential impact and code structure.

| Risk | Interleaving point to force | Oracle |
|---|---|---|
| Lost update | Two tasks read before either writes | No lost updates |
| Capacity breach | Two requests check the last resource | Capacity invariant |
| Double charge | Retry after timeout when provider executed | One transaction per idempotency key |
| Out-of-order events | Consumer receives transition events out of order | State machine and version guard |
| Double processing | Two workers claim the same message | Non-duplicate side effects per contract |
| Deadlock | Two threads acquire locks in opposite orders | Progress within deadline, no lock cycles |
| Starvation | One task continuously contends with others | Wait-time limits if guaranteed |
| Stale read | Reading during write or projection update | Consistency contract |

Prioritize tests that deterministically trigger hazardous schedules. Follow with stress tests and schedule exploration for unmodeled cases.

## 17. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating a single PASS as proof of safety | Misses other schedules | Document observed schedule scope and broaden strategy |
| Merely increasing iteration count | Repeats the same schedules fruitlessly | Force targeted interleavings and vary environments |
| Using sleep to coordinate threads | Creates no synchronization relation | Use barriers, latches, locks, or hooks |
| Hard-coding which thread must win | Makes tests scheduler-dependent | Assert invariants or real priority contracts |
| Checking only Promise resolution | Misses corrupted final state | Verify data, events, and side effects |
| Using only fake repositories to prove transactions | Misses real locking and isolation | Add database integration tests |
| Running stress tests without saving seeds/traces | Failures cannot be reproduced | Save configurations, schedules, and traces |
| Assuming timeouts are always deadlocks | Misdiagnoses root causes | Collect thread/task/lock states |
| Ignoring failures after a passing rerun | Rare bugs remain live | Investigate failing runs and minimize schedules |
| Reporting schedule count as the sole metric | Fails to reflect schedule quality | Report interaction classes, invariants, and limits |
| Imposing linearizability on eventual consistency systems | Tests reject valid behavior | Apply consistency models matching contracts |

## 18. Checklist for reasoning limits and concurrency test design

- [ ] Distinguished inputs, initial state, schedule, and environment.
- [ ] Scoped PASS conclusions strictly to observed schedules and configs.
- [ ] Identified read-write, check-then-act, and side-effect points.
- [ ] Business invariants written explicitly with traceability.
- [ ] Tests do not assume orderings unguaranteed by the scheduler.
- [ ] Critical competing schedules constructed via synchronization primitives.
- [ ] Sleep never used in place of happens-before.
- [ ] Tests exist for lost updates, double processing, or risk-matched contention.
- [ ] Outcomes and side effects verified, not just Promise statuses.
- [ ] Integration tests use real dependencies when proving transactions or locks.
- [ ] Stress tests have bounds, configuration, and trace capture.
- [ ] Systematic schedule exploration documents bounded scope if used.
- [ ] Timeouts diagnosed with task states, locks, and traces.
- [ ] Failing runs preserved even when reruns pass.
- [ ] Schedules can be minimized into regression tests.
- [ ] Reports clearly list uncovered schedules, states, and risks.

## Conclusion

A single concurrent run proves only that one concrete schedule satisfied assertions in one specific environment. It never proves all interleaved schedules are safe. Identify contention points, build oracles from invariants and contracts, use barriers or synchronization primitives to construct intentional schedules, and supplement with bounded stress testing and schedule exploration. When failures occur, preserve traces and state to minimize schedules and reproduce defects. Reports must state both what was verified and remaining limits, avoiding extrapolating one passing run into an absolute guarantee of concurrent correctness.
