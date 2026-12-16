# Separating Test Harness Bugs from Product Concurrency Bugs

## Objectives

A failing concurrency test does not automatically prove the product has a race condition. The defect may reside in the code under test, yet it can equally stem from a test harness producing nondeterministic execution orders, using non-thread-safe mocks, sharing fixtures across tests, observing state too early, or simulating a scheduler inaccurately relative to the real runtime. Both defect classes produce identical symptoms: tests alternating between pass and fail, random timeouts, or inconsistent final states.

To draw accurate conclusions, you must inspect both systems: the product and the tooling testing the product. A test harness is itself a program with state, execution schedules, synchronization, and cleanup. If the harness contains races, it can raise false alarms or mask real bugs. If the harness fails to reproduce a critical interleaving, tests can pass while product defects remain.

Within VALIDATION_TESTING_TEST_DESIGN, this lesson covers separating product concurrency bugs from harness bugs; identifying symptoms and evidence; designing deterministic tests using barriers, latches, fake schedulers, and controlled executors; auditing mocks, fixtures, assertions, and teardown; reproducing against real runtimes; and a workflow for investigating flaky concurrency tests. The goal is basing every conclusion on reproducible evidence traced to the behavior under protection.

## 1. Why are the two defect sources easily confused?

Concurrency tests drive multiple threads, tasks, or workers accessing data simultaneously. When results look wrong, a test might observe only the final state without knowing which layer produced that sequence of operations.

For example, two workers concurrently update inventory quantity. The test expects a final count of 8 yet sometimes gets 9. At least two explanations exist:

- **Product defect:** both workers read the same stale value and overwrite each other because the product lacks atomic updates or suitable transactions.
- **Harness defect:** the test uses a non-thread-safe fake repository, or assertions read state before the second worker finishes.

Simply increasing iteration counts and watching the error recur is still insufficient to pinpoint the source. You must inspect write points, execution orders, synchronization behavior, and observation reliability.

### 1.1. Two systems to evaluate

**Product under test**

- Threads, tasks, processes, or workers.
- Shared state and common data.
- Locks, atomic operations, transactions, and queues.
- Ordering rules, atomicity, and business invariants.
- Behavior during timeouts, retries, cancellations, or shutdown.

**Test harness**

- Test runner and test execution schedule.
- Barriers, latches, executors, schedulers, and fake clocks.
- Mocks, spies, stubs, fake repositories, and shared fixtures.
- How state is initialized, observed, and reset.
- Test timeouts, cleanup, and log collection.

A test is trustworthy only when both sides are controlled well enough to explain results.

### 1.2. Distinguishing symptoms from root causes

Symptoms such as flakiness, timeouts, deadlocks, or assertion mismatches describe only what was observed. Root causes must identify which component violated its contract and how.

| Symptom | Possible product defect | Possible harness defect |
|---|---|---|
| Wrong final value | Lost update, race, visibility | Assertion read too early, non-thread-safe fake |
| Test timeout | Deadlock, starvation, lock contention | Barrier missing participants, blocked worker pool |
| Wrong event order | Missing ordering guarantee | Test asserts unguaranteed ordering |
| Fails only in parallel runs | Shared state inside product | Tests sharing fixtures or mocks |
| Fails only on CI | Load- or CPU-sensitive race | Timeout too short, resource contention |
| Retries change outcome | Non-idempotent, duplicate processing | Test sends duplicates via double setup or callback |
| Hangs during teardown | Worker never stops | Harness fails to close executor or release latch |

Never draw conclusions from a single row in this table. Use it to formulate hypotheses to test.

## 2. Identifying product concurrency defects

A product concurrency defect occurs when concurrent behavior violates the product's contract or invariants.

### 2.1. Common defect types

- **Race condition:** outcome depends on uncontrolled operation ordering.
- **Lost update:** one update overwrites another.
- **Dirty or stale read:** one thread reads uncommitted or outdated data.
- **Visibility defect:** changes by one thread are not visible to another per the memory model.
- **Non-atomic operation:** a logical operation splits into interleavable steps.
- **Deadlock:** threads wait for resources held by one another in a cycle.
- **Livelock:** threads continually react without progressing.
- **Starvation:** a thread or request is denied resources beyond needed bounds.
- **Duplicate processing:** one logical command produces side effects multiple times.
- **Ordering defect:** events or transitions happen out of contract order.
- **Resource ownership defect:** two workers both believe they hold a lease or lock.

### 2.2. Start from invariants

An invariant is a condition that must always hold even when operations run concurrently. Examples:

- Account balances never turn negative if overdrafts are prohibited.
- An order has at most one valid payment capture.
- A reservation belongs to only one owner at a time.
- Total allocated quantity never exceeds inventory.
- A transition commits at most once.
- Each idempotency key produces only one effective business outcome.

Invariants separate real defects from harmless ordering differences. If event order varies yet invariants and contracts hold, it may not be a defect.

### 2.3. Identify linearization points

For operations treated as atomic, pinpoint the logical moment they take effect: transaction commit, atomic compare-and-set, log append, or conditional status update.

When investigating, answer:

- Can two operations pass the check condition simultaneously?
- Which commit point determines the winner?
- Can intermediate states be observed?
- Do returned results match committed state?

If you cannot name a linearization point or ordering contract, the test may be asserting an order the system never promised.

## 3. Identifying test harness defects

A harness defect is a flaw in test-supporting code or how tests use tooling, causing tests to misrepresent product behavior.

### 3.1. Shared state in tests

Two tests or two workers may concurrently mutate:

- A static variable or singleton.
- A shared in-memory database.
- A non-thread-safe collection.
- A shared fixture file or directory.
- A mock maintaining call counts or invocation lists.
- A mutable clock or scheduler.

Without data isolation, one test alters another test's preconditions. Failures may appear only when the test runner executes in parallel.

### 3.2. Non-thread-safe mocks or fakes

Mocks often track invocation lists, return sequences, or internal expectations. If a mocking framework or mock object lacks concurrent-access safety, tests can suffer missing entries, wrong counts, or corrupted state.

Hand-written fake repositories can also use plain maps/lists without synchronization. When the product calls the fake from multiple workers, the harness creates dependency semantics different from real storage.

### 3.3. Assertions reading too early

A test spawns two tasks and immediately asserts event count is 2. Without awaiting both tasks or waiting for a condition, the assertion might observe only 1 event and fail.

Use `join`, `await`, latches, or deadline-bounded conditions to establish observation points. Never rely on arbitrary sleeps as proof all workers finished.

### 3.4. Misconfigured barriers or latches

If a barrier expects three participants yet the test starts only two workers, the test hangs. If a latch counts down before a worker reaches the checkpoint, synchronization breaks. If a latch is never released on error branches, other workers hang until test timeout.

### 3.5. Fake schedulers failing to mirror the runtime

A fake scheduler might run callbacks immediately when advancing the clock, whereas the real runtime queues callbacks for later execution. Assuming a fake scheduler mirrors every event-loop semantic can hide races or create orderings impossible in production.

### 3.6. Incomplete cleanup

A test finishes while workers, timers, subscriptions, or executors keep running. Lingering tasks interfere with subsequent tests or keep the test process from exiting.

### 3.7. Overly tight test timeouts

Test runner timeouts guard the harness. Setting them too close to normal execution durations causes CI load spikes to fail tests even when product timeouts were never violated. Conversely, overly long timeouts delay deadlock detection.

Separate test runner timeouts from product-level timeouts under test.

## 4. Distinguishing nondeterministic tests from product races

A nondeterministic test yields varying results even with unchanged inputs and code. Product races cause nondeterminism, yet the harness can too.

### 4.1. Initial triage questions

1. Does the test fail when run in isolation?
2. Does the test fail when run alongside other tests in parallel?
3. Can the failure be reproduced using a controlled interleaving?
4. Are fakes/mocks accessed from multiple threads?
5. Does the test wait properly for all workers to finish?
6. Does the outcome violate an invariant or merely differ in unguaranteed order?
7. When swapping fakes for real dependencies or thread-safe fakes, does the failure persist?

### 4.2. Isolated vs. parallel execution

Compare three modes:

- Run the test alone.
- Run the test sequentially with related tests.
- Run the test in the parallel suite.

If failures occur only in parallel runs, prioritize checking cross-test shared state, resource collisions, and cleanup. However, high load can also surface rare product races that seldom trigger in isolation.

### 4.3. Controlled harness changes

Swap one factor at a time:

- Replace mock with thread-safe fake.
- Replace fake with real dependency in an integration test.
- Replace fake scheduler with real scheduler/runtime.
- Replace shared fixture with isolated fixture.
- Replace sleep with synchronization primitives.

If changing the harness makes the bug vanish, that is a strong signal though not final proof. The new harness may have shifted interleaving and accidentally masked a product defect.

### 4.4. Keep interleavings constant when comparing

Whenever possible, enforce the exact same step ordering across old and new harness versions. Compare state transitions, operation logs, and invariants. If orderings are no longer equivalent, concluding from a vanished failure is weak.

## 5. Using synchronization primitives to control ordering

Concurrency tests should force targeted operation orderings instead of hoping the scheduler picks the right timing.

### 5.1. Barrier

A barrier pauses multiple workers at a point and proceeds only once all participants arrive.

For example, both workers read initial value before either writes:

~~~text
barrier = Barrier(parties = 2)

worker A:
    valueA = repository.read()
    barrier.wait()
    repository.write(valueA - 1)

worker B:
    valueB = repository.read()
    barrier.wait()
    repository.write(valueB - 1)
~~~

If both read the same value and overwrite each other, the test exposes a lost update. Still, a barrier merely builds the interleaving; assert invariants against real storage or verified fakes to locate the defect.

### 5.2. Latch or event

A latch lets the test wait for workers to reach a checkpoint and release them deliberately:

~~~text
entered = CountDownLatch(2)
continueWork = CountDownLatch(1)

worker:
    entered.countDown()
    continueWork.await()
    performUpdate()

start two workers
assert entered.await(testDeadline)
continueWork.countDown()
join both workers
~~~

Every wait needs a test deadline so harness flaws never hang forever. If a worker throws an exception before the checkpoint, capture it and release remaining participants in cleanup.

### 5.3. Deferred promises or controllable futures

Deferred promises let the test decide exactly when a dependency completes. Useful for completion/timeout races, late responses, and cancellation.

### 5.4. Controllable executors

A controllable executor queues tasks so the test decides which runs next. Well-suited for scheduling logic, though not a replacement for real executors when behavior depends on thread pools, memory visibility, or runtime locks.

### 5.5. When to use locks inside the harness

Locks may guard fake or fixture state. Never use a single lock that inadvertently serializes product operations when testing concurrency. The harness must protect its own state while preserving target product interleavings.

## 6. Auditing mocks, spies, and fakes under concurrent load

Test doubles are part of the harness and can introduce their own bugs.

### 6.1. Verify thread-safety

Check framework documentation or implementation:

- Is invocation recording thread-safe?
- Are stubbed response sequences safe under concurrent calls?
- Can callbacks execute concurrently?
- Can mock resets run while invocations are active?
- Do argument captors capture every call reliably?

Never assume thread-safety simply because a mock worked in sequential unit tests.

### 6.2. Do not assert strict ordering absent a contract

Two workers can call the same dependency in varying order across runs. If the contract requires only that both requests be handled, strict call-order assertions make tests flaky.

When order is a business requirement, enforce synchronization or sequence numbers at boundaries and assert that exact guarantee.

### 6.3. Fake repositories

Fake repositories in concurrency tests need explicit semantics:

- Which operations are atomic?
- Do reads observe committed writes?
- Are unique constraints or compare-and-set enforced?
- How faithfully are transactions simulated?
- Can concurrent saves overwrite each other?

If a fake does not simulate production transactions or isolation, never conclude the real database is safe based on fake runs.

### 6.4. Avoid assertions on internal invocation counts

A request may retry internally or split into multiple operations. Assert call counts only at meaningful boundaries such as "never charge twice" or "emit only one valid event." Counting internal helper calls proves nothing about side effect counts.

## 7. Isolating fixtures and parallel test execution

Test isolation ensures outcomes never depend on which test ran earlier.

### 7.1. Unique data namespaces per test

Use unique identifiers or per-test schemas/databases. When impossible, clean scoped data thoroughly and guarantee tests never run concurrently against the same resource.

### 7.2. Never share mutable fixtures

A shared fixture object can be mutated by another test while assertions run. Create fresh fixtures per test or supply immutable data.

### 7.3. Out-of-process resources

Resources prone to collisions:

- Fixed network ports.
- Fixed temporary file names.
- Shared queues or topics.
- Database records with fixed keys.
- Redis keys or distributed locks.
- Sandbox accounts and shared quotas.

Use isolated namespaces, dynamic allocation, or serialize tests when resources cannot be isolated.

### 7.4. Teardown must wait for work to finish

Teardown must not merely issue a stop signal. It must await worker termination or flag lingering tasks and fail per policy. Returning while workers remain alive leaks state into the next test.

### 7.5. Testing test isolation

Run tests in multiple orders, repeatedly, and in parallel. Randomizing order uncovers hidden dependencies. When a test fails only after another test, save the seed or order for reproduction.

## 8. Distinguishing race conditions from unguaranteed ordering

Not every difference in ordering is a defect.

### 8.1. Contract ordering

Contracts often require:

- Commit before publishing events.
- Authorization before reading resources.
- One state transition completes before the next begins.
- Never submit payment before order confirmation.

Test these orderings directly.

### 8.2. Unguaranteed ordering

If two independent notifications carry no ordering guarantee, tests must not require Notification A to always arrive before B. Verify both arrive with accurate payloads.

### 8.3. Use invariants instead of assumed order

When order does not matter, verify:

- No lost events.
- No effective duplicates.
- Valid final state.
- Conserved quantities.
- All operations finish within bounds.

### 8.4. Distinguishing eventual consistency

An immediate read after a write may return stale data in eventually consistent systems. When the contract allows lag, poll for the condition within a defined deadline and verify convergence. Never assert immediate reads if the product does not promise strong consistency.

## 9. Reproducing bugs with controlled interleavings

When you hypothesize a product race, build a deterministic schedule forcing critical steps to interleave.

### 9.1. Lost update example

Suppose initial balance is 100. Two concurrent operations withdraw 30 and 50. If both read 100 and write 70 and 50 respectively, one update is lost. Sequential rules dictate 20 when both transactions are accepted.

The test must:

1. Create account with balance 100.
2. Use hooks or barriers so both read before either writes.
3. Release both operations.
4. Wait for both to finish.
5. Check balance, ledger, and committed transaction count.
6. Assert invariant `balance == initial_balance - sum(committed_debits)`.

If the test uses a fake repository backed by an unsynchronized map, repeat with a real or verified repository to isolate the defect source.

### 9.2. Duplicate message example

Two workers receive the same message via redelivery. Drive both past the "not yet processed" check before commit. Release both and verify only one business effect occurs.

If a test mocks and counts handler invocations, it may complain about two calls even though dual broker delivery is valid. Check business outcomes or the idempotency store instead.

### 9.3. Stale result example

Request A starts first and stalls. Request B starts later and finishes first. A then attempts to write its stale result. Verify version checks or conditional updates stop A from overwriting B.

### 9.4. Deadlock example

Use two workers and latches so each holds one lock and waits for the other. The test runner needs finite timeouts, captures thread dumps or lock owners on expiry, and releases latches during cleanup where possible.

## 10. Diagnosing harness timeouts and deadlocks

A timed-out test may indicate a product deadlock or a self-inflicted harness stall.

### 10.1. Check participant counts

- Do barrier parties match actually launched workers?
- Did any worker fail before reaching the barrier?
- Did an exception path skip releasing a latch?
- Does the thread pool have enough workers for mutually waiting tasks?

A classic mistake is submitting N tasks to an (N-1)-thread pool where tasks block waiting for unscheduled queued tasks. That is a deadlock in test executor setup.

### 10.2. Capture thread dumps

On timeout:

- Record thread names and states.
- Inspect stack traces at hang time.
- Identify held locks and awaited locks.
- Distinguish test runner threads, product workers, and harness workers.
- Check whether threads are blocked on test-created latches or futures.

Stack traces usually distinguish product lock cycles from unreleased test-harness waits.

### 10.3. Analyze wait-for graphs

~~~text
Thread A holds Lock 1, waits for Lock 2
Thread B holds Lock 2, waits for Lock 1
~~~

This wait cycle indicates a deadlock. If a thread awaits a test-created `CountDownLatch` with no remaining participant able to release it, the cause lies in the harness or test coordination.

### 10.4. Do not simply raise timeouts

Raising test timeouts helps if CI lacks CPU capacity, yet never fixes bad barriers, deadlocks, or abandoned tasks. Before adjusting timeouts, measure phase durations and identify which thread stopped progressing.

## 11. Separating memory visibility bugs from test observation bugs

A thread writing data does not mean another thread observes it immediately without memory-model synchronization.

### 11.1. Product visibility defect

If product code shares mutable state without proper synchronization, a thread may read stale values or miss updates required by contract.

### 11.2. Harness observation defect

A test might read result variables before workers publish results, or inspect a non-thread-safe collection. That is a test observation flaw, not necessarily a product memory visibility bug.

### 11.3. Use happens-before

Synchronization primitives like `join`, latches, locks, or concurrent queues establish happens-before relationships per the runtime. Tests should use proper primitives to guarantee worker outputs are published before assertions read them.

Never add `volatile` or locks to product code just to satisfy a test unless proven required by contract. Nor should you read shared variables without synchronization and blame the product's memory model.

### 11.4. Read across safe boundaries

Prefer retrieving outcomes through future completion, concurrent collections, or synchronized APIs. When testing visibility semantics of a specific primitive, write a dedicated primitive test separate from business tests.

## 12. Testing the harness with its own self-tests

Critical harness components deserve their own contracts and tests. Never assume test infrastructure is automatically bug-free.

### 12.1. Testing barriers and latches

- All participants are released once the target count arrives.
- Missing participants trigger controlled timeouts.
- An exception in one participant does not leave others hung forever.
- Barrier resets obey defined semantics.
- Extra countdowns do not corrupt state.

### 12.2. Testing fake schedulers

- Tasks not yet due do not run.
- Due tasks enter the ready queue.
- Overdue tasks run per contract.
- Cancelling timers prevents callbacks if promised.
- Callback exceptions do not drop unrelated tasks against policy.
- Advancing time does not fire callbacks repeatedly.
- Callbacks scheduling additional tasks follow deterministic ordering.

### 12.3. Testing fake repositories

- Concurrent read/write behavior has clear semantics.
- Unique keys are enforced.
- Atomic updates lose no modifications.
- Snapshots or iterations do not break under concurrent writers.
- Fixture cleanup never deletes another test's data.

### 12.4. Testing mock wrappers

If the team maintains custom wrappers around a mocking framework, test concurrent invocation recording, argument capturing, resets, and verification. Keep wrappers minimal to avoid building a second mocking framework.

### 12.5. Mutation or fault injection on the harness

You can deliberately inject faults—like removing synchronization in a fake, skipping latch release, or firing callbacks twice—to confirm the harness catches them. Run such sensitivity checks in isolated self-tests.

## 13. Using stress tests and repetition properly

Running repeatedly raises the odds of catching rare bugs, yet never replaces interleaving control.

### 13.1. Stress testing

Stress tests generate heavy workers, requests, or messages over extended periods. They help uncover load-sensitive races, contention, starvation, and resource leaks.

### 13.2. Seeded repetition

If tests generate random data or orderings, log seeds for reproduction. On failure, store the operation sequence, seed, and initial state.

### 13.3. Controlled tests and stress tests complement each other

- Controlled interleavings verify hypothesized races.
- Stress tests uncover unanticipated interactions.
- Integration tests verify real database, broker, or runtime semantics.
- Observability pinpoints where divergence occurred.

Never treat passing stress tests as proof no races exist. They indicate only that no defect surfaced within that scope and duration.

### 13.4. Do not turn retries into conclusions

If a test fails 1 in 1000 runs, record the rate and conditions. Never mask flaky tests by retrying until green. Retries discard evidence and hide defects.

## 14. Workflow for investigating a failing concurrency test

1. **Freeze evidence:** capture commit, test name, seed, test order, runtime, config, and logs.
2. **Classify symptom:** assertion mismatch, timeout, deadlock, duplicate side effect, or resource leak.
3. **Audit the harness:** fixtures, mocks/fakes, barriers, latches, schedulers, executors, timeouts, and teardown.
4. **Run isolated:** run the test alone, sequentially with peers, and in parallel across the suite.
5. **Specify the invariant:** state exactly which condition broke and at which boundary.
6. **Reproduce ordering:** build controlled interleavings with synchronization primitives.
7. **Compare dependencies:** swap in thread-safe fakes or real integration dependencies as needed.
8. **Gather traces:** thread dumps, operation IDs, state transitions, lock owners, and event order.
9. **Test hypotheses step by step:** change one harness element at a time while keeping the scenario constant if possible.
10. **Conclude source:** product, harness, environment, or inconclusive.
11. **Fix at the right layer:** fix product logic or harness; avoid adding arbitrary delays to hide defects.
12. **Preserve regression tests:** keep a small root-cause reproducer plus an integration test if semantics depend on real runtime behavior.

## 15. Example: pinpointing a lost update

Suppose an inventory system manages stock counts. Two orders concurrently purchase an item when quantity equals 1. The requirement prohibits confirming both orders.

### 15.1. Scenario

| Step | Worker A | Worker B |
|---|---|---|
| 1 | Read stock = 1 | |
| 2 | | Read stock = 1 |
| 3 | Check sufficient stock | |
| 4 | | Check sufficient stock |
| 5 | Write stock = 0, confirm order | |
| 6 | | Write stock = 0, confirm order |

Final stock equals 0 while both orders are confirmed. Checking only `stock >= 0` misses the defect; the invariant must add that total reserved quantity never exceeds initial stock.

### 15.2. Deterministic test

- Seed stock at 1.
- Use a barrier so both workers read before updating.
- Release both.
- Wait for both to finish.
- Assert exactly one order confirmed.
- Assert one order rejected as out of stock.
- Assert stock and reservation ledger agree.

### 15.3. Isolating harness defects

Run the scenario against:

- A thread-safe fake repository with explicit semantics.
- An integration repository backed by a real database.
- An unsynchronized fake only inside harness self-tests to verify test sensitivity against broken doubles.

If the unsynchronized fake fails while the real database does not reproduce that schedule, you still cannot declare the product safe. Inspect the transactions or atomic updates actually used in production.

## 16. Example: test timeout without a product deadlock

A test submits two workers to a single-thread fixed pool. The first worker runs and awaits a latch that the second worker is supposed to release. The second worker sits in the queue, unable to get scheduled because the lone thread is blocked.

### 16.1. Symptoms

- Test times out after a fixed duration.
- Thread dump shows Worker 1 waiting on a latch.
- Task 2 never started.
- No lock cycle exists in product code.

### 16.2. Root cause

The harness used a thread pool smaller than the number of simultaneously running workers required. This is test-setup starvation/deadlock.

### 16.3. Fix

- Provision enough workers for the scenario.
- Use a controllable executor or virtual threads where suitable.
- Avoid blocking a worker slot waiting on a task restricted to the same pool.
- Keep finite timeouts and capture thread dumps on failure.

Raising the timeout will not help because Task 2 can never get scheduled under that configuration.

## 17. Example: assertion failure caused by eventual consistency

A command writes a record to the primary store and emits an event to update a read model. The test issues the command and immediately queries the read model. Occasionally the read model has not updated yet and the test fails.

### 17.1. Verify the contract

If the product commits to eventual consistency within an interval, the read model can legitimately lag right after the command. The test must await the condition within the defined deadline.

### 17.2. Distinguishing from lost events

- If the read model catches up within deadline, immediate assertion is a harness defect.
- If events are dropped or workers stall, it is likely a product defect.
- If no SLA or consistency contract exists, expected results are underspecified.

### 17.3. How to test

Use deadline-bounded polling and log state on every attempt. Never use a fixed sleep assuming the read model synced. On deadline expiry, capture event IDs, consumer offsets, and read model state for triage.

## 18. Evidence needed before concluding

A concurrency defect report should contain enough data for someone else to reproduce it.

### 18.1. Product evidence

- Violated invariant or requirement.
- Participating operations and actors.
- Before and after state.
- Event order or interleaving.
- Commit point or linearization point.
- Observed side effects.
- Thread dumps or traces on deadlocks.

### 18.2. Harness evidence

- Executor, scheduler, and timeout config.
- Barrier/latch participant counts.
- Mocks/fakes used and their thread-safety properties.
- Fixture scope and shared data.
- When assertions executed.
- Whether workers stayed alive past teardown.
- Test order and seeds.

### 18.3. Conclusion confidence levels

| Conclusion | Minimum evidence |
|---|---|
| Product defect | Reproduction shows product code or dependencies violating an invariant/contract |
| Harness defect | Reproduction shows test setup, fakes, assertions, or cleanup causing failure independent of product behavior |
| Environment issue | Failure tied to concrete host resource or config constraints with supporting evidence |
| Inconclusive | Not yet reproduced or competing hypotheses not yet separated |

Record `Inconclusive` when evidence is insufficient. Never force a conclusion just to close a test failure.

## 19. Anti-patterns to avoid

| Anti-pattern | Why unreliable | Proper practice |
|---|---|---|
| Using sleep to build interleavings | Schedulers and load shift timing | Barriers, latches, or controlled executors |
| Retrying tests until green | Hides failure rates and destroys evidence | Save seeds, ordering, and failing runs |
| Mocking all dependencies | Skips verifying real concurrency semantics | Keep pure logic real and test adapters separately |
| Non-thread-safe fake repositories | Creates harness-induced races | Define and test fake semantics |
| Asserting unguaranteed ordering | Fails when scheduler picks another valid order | Assert invariants and final outcomes |
| Reading shared state unsynchronized | Assertions observe stale data | Joins, futures, latches, or concurrent collections |
| Ignoring live workers past teardown | Old workers corrupt subsequent tests | Await termination and check live threads |
| Raising timeouts indefinitely | Delays deadlock detection | Finite deadlines and thread dumps |
| Testing only against fakes | Misses real isolation/transactions | Integration tests at high-risk boundaries |
| Adding global locks to stabilize tests | Serializes execution and masks product races | Guard harness state only |
| Treating every order variation as a bug | Demands ordering absent from contract | Clarify guarantees and assert invariants |
| Treating passing stress tests as proof of safety | Unexplored interleavings remain | Combine controlled, stress, and integration tests |

## 20. Checklist before finalizing a concurrency test

- [ ] Test links to a concrete requirement or invariant.
- [ ] Actors, shared state, and commit points are identified.
- [ ] Product code is clearly separated from harness code.
- [ ] Fixtures are isolated with no unintended mutable sharing.
- [ ] Mocks, spies, and fakes have explicit thread-safety semantics.
- [ ] Barriers/latches have accurate participant counts and finite timeouts.
- [ ] Worker exceptions do not leave other participants hung forever.
- [ ] Assertions run only after completion or synchronization conditions are established.
- [ ] Fixed sleeps are not used as the primary synchronization mechanism.
- [ ] Executors have enough workers for the scenario.
- [ ] Fake schedulers are not assumed to mirror real runtime behavior perfectly.
- [ ] Cleanup awaits termination of workers, timers, subscriptions, and executors.
- [ ] Tests run isolated, sequentially, and in parallel to verify isolation.
- [ ] Controlled interleavings exist for critical races.
- [ ] Integration tests cover real transaction, isolation, broker, or runtime semantics.
- [ ] Assertions verify invariants and side effects, not invocation counts alone.
- [ ] Eventual consistency is tested using conditions and deadlines.
- [ ] Timeouts capture thread dumps or wait/lock data for diagnosis.
- [ ] Seeds, test order, runtime, and config are preserved on failure.
- [ ] Conclusions (product, harness, environment, or inconclusive) rest on evidence.
- [ ] Regression tests reproduce root causes after fixes.

A reliable concurrency test must prove both its execution conditions and its observation conditions. Protect harness state, force interleavings via synchronization, wait for workers to finish, and verify invariants at proper boundaries. When tests fail, inspect threads, tasks, fixtures, and dependencies to pinpoint the defect source before changing code. Doing so prevents altering the product for test flaws while also preventing blaming the harness when the product truly violates its concurrency contract.
