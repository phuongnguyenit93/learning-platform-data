# Synchronizing Execution Schedules with a Latch or Barrier

## Learning objectives

After this lesson, you will be able to explain why concurrency tests need execution schedule coordination; distinguish between `CountDownLatch` and `CyclicBarrier`; choose the appropriate primitive to wait for workers to be ready, open a start gate, or synchronize multiple phases; design tests that reproduce race conditions without relying on sleep; handle timeouts, interruptions, and broken barriers; and verify final outcomes using invariants and observable state.

## 1. Why synchronize execution schedules in concurrency tests?

A concurrency defect often appears only when multiple threads or processes interleave in a specific order. If a test merely spawns two threads and waits for results, the operating system may schedule the first thread to finish before the second thread even starts. The test still passes even though the system has a race condition.

For example, an account has a balance of 100. Two concurrent requests want to withdraw 80. Business rules prohibit a negative balance. If both requests read the balance of 100 before either updates it, both may conclude the balance is sufficient. If the write step lacks atomic control, the system might accept both withdrawals.

A reliable test must actively create the relevant execution order:
1. Drive workers to a defined point together.
2. Wait until all required workers are ready.
3. Open a gate or synchronize workers at a phase.
4. Release them to compete on the operation under test.
5. Collect results and verify system invariants.

**Latches** and **barriers** are synchronization primitives that control these points. They let tests control relative step ordering instead of guessing timing by waiting a fixed duration.

## 2. Execution schedules and race conditions

An execution schedule is the order in which steps from multiple threads or processes are interleaved at runtime. The same program can produce many different execution schedules.

For example, two withdrawal operations have the steps:

- Read balance.
- Check whether balance is sufficient.
- Subtract balance.
- Write result.

One schedule could be:

| Order | Thread A | Thread B |
|---|---|---|
| 1 | Read balance = 100 | |
| 2 | Check 100 covers 80 | |
| 3 | | Read balance = 100 |
| 4 | | Check 100 covers 80 |
| 5 | Subtract 80 | |
| 6 | | Subtract 80 |

If the check and update are not protected by a transaction, lock, or atomic operation, this schedule can violate the invariant.

Another schedule may run sequentially: A withdraws 80 first, then B reads balance 20 and is rejected. A test that happens to hit the sequential schedule will not detect the bug.

### 2.1. Intentional synchronization

A test can use a latch or barrier to force two workers to reach the same point before proceeding. For example:
- Workers A and B both signal they are ready.
- The test waits for both to report ready.
- The test opens a gate so both start their requests.
- Or each worker reads a snapshot and waits at a barrier before the update step.

This approach makes a critical schedule repeatable across runs. It does not guarantee testing every possible schedule; it creates a specific scenario to verify a known risk.

### 2.2. Do not use sleep to synchronize

A test like:

~~~java
Thread.sleep(100);
~~~

only pauses the current thread for an approximate duration. It does not prove another thread has reached the required point. Fast machines, slow machines, CI load, or runtime changes can all alter timing.

Using sleep to wait often leads to:
- Slow tests because of waiting longer than necessary.
- Flaky tests when the wait duration is insufficient.
- Missed race conditions because schedules are uncontrolled.
- Difficulty knowing which worker reached which stage.

Use a latch or barrier to wait for a concrete synchronization condition. Timeouts are still necessary, but timeouts are for detecting deadlocks or workers failing to reach the wait point—not for guessing when another thread will be ready.

## 3. What are latches and barriers?

A **latch** is a synchronization gate with a counter. Threads can decrement the counter via `countDown`, and other threads wait via `await`. When the counter reaches 0, waiting threads proceed.

A **barrier** is a synchronization rendezvous point for a fixed number of participants. Each participant calls `await` and waits until enough participants arrive. Once all arrive, all are released to move to the next phase.

Two commonly used primitives in Java:
- `CountDownLatch`: a one-shot latch.
- `CyclicBarrier`: a barrier reusable across multiple rounds (generations).

Both help establish relative ordering between operations. Neither locks business data by itself, replaces database transactions, nor guarantees correct business outcomes on its own.

## 4. CountDownLatch: waiting for events or opening a start gate

`CountDownLatch` is initialized with a fixed count. Each call to `countDown` decrements the count by one. When it reaches 0, all waiting threads are released; subsequent `await` calls also return immediately.

Characteristics:
- The count only decreases, never increases.
- The latch cannot be reset for another round.
- One latch can be awaited by multiple threads.
- `countDown` does not wait for other threads.
- `await` can wait indefinitely or with a timeout.
- Once the count is 0, calling `countDown` again does not change state.

### 4.1. Waiting for multiple workers to be ready

Suppose a test needs two workers. Each worker decrements a `ready` latch once preparation finishes and right before starting the competing operation. The test thread waits until both are ready.

### 4.2. Opening a concurrent start gate

You can use another latch with count 1 as a start gate. Workers call `await` on the start gate. When the test calls `countDown`, all waiting workers proceed.

Diagram:

~~~text
Worker A: prepare -> ready.countDown() -> await start
Worker B: prepare -> ready.countDown() -> await start
Test:     await ready == 0 -> start.countDown()
Worker A: resume execution
Worker B: resume execution
~~~

Java example:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<Result> task = () -> {
    prepareRequest();

    ready.countDown();

    if (!start.await(5, TimeUnit.SECONDS)) {
        throw new TimeoutException("Start gate was not opened");
    }

    return performOperation();
};

Future<Result> first = executor.submit(task);
Future<Result> second = executor.submit(task);

boolean bothReady = ready.await(5, TimeUnit.SECONDS);

// Open the gate even on readiness timeout so workers are not left blocked.
start.countDown();

if (!bothReady) {
    throw new AssertionError("Workers did not become ready in time");
}

Result firstResult = first.get(5, TimeUnit.SECONDS);
Result secondResult = second.get(5, TimeUnit.SECONDS);
~~~

This is an illustrative pattern. In a complete test, the executor needs at least two threads so both workers can run up to the `ready` latch. Shut down the executor in a `finally` block and use timeouts on `Future.get` so the test does not hang indefinitely.

### 4.3. When is a latch appropriate?

`CountDownLatch` is useful when:
- The test thread waits for a group of workers to finish initializing.
- Workers need to wait for a start signal.
- The test waits for a number of callbacks to complete.
- Multiple tasks must finish before assertions run.
- A coordinator flow waits for independent setup steps.

Do not reuse the same `CountDownLatch` for multiple test rounds that require resetting. Create a new latch for each run or test case.

## 5. CyclicBarrier: synchronizing multiple participants at a rendezvous point

`CyclicBarrier` is initialized with a fixed number of participants. Each participant calls `await`. Once the required number of participants arrive at the barrier, all are released and can move to the next phase.

Characteristics:
- Fixed party count.
- Reusable across multiple synchronization phases.
- Can declare a barrier action that runs when the last participant arrives.
- `await` supports timeouts.
- If a participant is interrupted, times out, or the barrier action fails, the barrier can enter a broken state.
- Other waiting participants may receive `BrokenBarrierException`.

Example where two workers must both read data before proceeding:

~~~java
CyclicBarrier afterRead = new CyclicBarrier(2);

Callable<Value> task = () -> {
    Value snapshot = readCurrentValue();

    afterRead.await(5, TimeUnit.SECONDS);

    return updateUsing(snapshot);
};

Future<Value> first = executor.submit(task);
Future<Value> second = executor.submit(task);
~~~

The barrier forces both workers to finish the read step before either is allowed to move on. If one worker fails to reach the barrier, the timeout ends the test with a clear failure instead of hanging.

### 5.1. Barriers can synchronize multiple phases

A `CyclicBarrier` can be reused after a round finishes. For example:

~~~text
Phase 1: all workers read state
         -> barrier releases

Phase 2: all workers compute result
         -> barrier releases

Phase 3: all workers write or verify result
~~~

Every participant must join the exact same number of times and in the right order. If one worker skips a phase or exits early, the remaining workers may wait until timeout or receive a broken barrier error.

### 5.2. Barrier action

`CyclicBarrier` can accept a `Runnable` as a barrier action. This action runs once when the last participant arrives at the barrier, before participants are released.

A barrier action is suited for short, deterministic operations such as:
- Incrementing a phase counter.
- Recording a coordination milestone in the test.
- Preparing a shared signal.

Do not put slow I/O, waits on another barrier, or potentially blocking operations inside a barrier action. If the action does not complete, all participants remain held.

### 5.3. Broken barriers and reset

When a participant times out or is interrupted while waiting, the barrier is typically marked broken so remaining participants do not proceed as though the synchronization phase succeeded.

You can call `reset` to return the barrier to its initial state, but `reset` is not a cure-all for coordination errors. You must know which participants arrived, which left, and whether stale work is still running. In tests, it is usually easier to control when creating a fresh barrier per scenario.

## 6. Comparing CountDownLatch and CyclicBarrier

| Criterion | CountDownLatch | CyclicBarrier |
|---|---|---|
| Model | Wait for counter to reach 0 | Wait for enough participants to reach rendezvous |
| Count/party | Decrementing counter | Fixed party count |
| Reusable | No | Yes, per generation |
| Who decrements/advances | Thread calling `countDown` | Participant calling `await` |
| Common uses | Wait for readiness, open gates, await completion | Synchronize multiple workers at the same phase |
| Timeout behavior | `await` returns `false` if timed out | `await` throws `TimeoutException` and barrier breaks |
| Interrupt behavior | Interrupted thread leaves `await` | Barrier can become broken |
| Barrier action | None | Can be specified |
| Best suited for | Single signal or one-time event group | Multiple phases with a fixed participant count |

Quick selection guide:
- Use `CountDownLatch` when waiting for N signals or opening one gate for multiple workers.
- Use `CyclicBarrier` when workers must meet at a point before all advance to the next phase.
- You can combine both in one test: a latch to wait for startup and a barrier to synchronize at the read/write point.

## 7. Coordinating a concurrency test phase by phase

Before choosing primitives, map out the target schedule with clear milestones.

Example with two concurrent withdrawals:

| Phase | Worker A | Worker B | Coordination |
|---|---|---|---|
| 0 | Prepare | Prepare | Test waits for both ready |
| 1 | Read balance | Read balance | Barrier after reading |
| 2 | Check condition | Check condition | Both observed the same snapshot |
| 3 | Attempt atomic update | Attempt atomic update | Compete on repository |
| 4 | Receive result | Receive result | Test collects both Futures |
| 5 | Finish | Finish | Test verifies invariants |

Every wait point needs a justification. Do not insert barriers on every line of code, as over-synchronization can alter the behavior under test or introduce artificial deadlocks.

### 7.1. Choosing the right synchronization point

Place the barrier at a point both workers can reach independently. For example, after an unlocked read and before an atomic update operation.

Do not place a barrier after Worker A has already acquired a lock that Worker B needs in order to reach the barrier. In that case, A waits for B at the barrier while B waits for the lock held by A. Neither worker can make progress, and the test deadlocks.

This is a common mistake when adding barriers to code that uses `SELECT FOR UPDATE`, `synchronized` blocks, or exclusive locks.

### 7.2. Do not hold exclusive resources while waiting for other participants

Before waiting at a latch or barrier, check whether the worker is holding:
- A database row lock.
- A mutex or monitor.
- A connection pool slot needed by another worker.
- A semaphore permit.
- A file lock.
- A bounded resource.

If a worker holds a resource required by another participant, the synchronization point itself causes a deadlock rather than testing the target race condition.

## 8. End-to-end example: two concurrent withdrawal requests

Suppose Account A has 100.00. Two concurrent requests withdraw 80.00 each. Business rules require:
- Allow withdrawal only if available balance is sufficient.
- Balance must not become negative.
- Each successful request creates exactly one debit.
- The other request must be rejected if the remaining balance after the first withdrawal is insufficient.
- Total withdrawn amount must not exceed initial balance.

### 8.1. Bug when simply reading then writing

Illustrative code with a race condition:

~~~java
boolean withdraw(String accountId, BigDecimal amount) {
    BigDecimal balance = repository.findBalance(accountId);

    if (balance.compareTo(amount) < 0) {
        return false;
    }

    repository.updateBalance(
        accountId,
        balance.subtract(amount)
    );

    return true;
}
~~~

If two threads both read 100, both compute a new balance of 20 and write 20. The outcome may look as if only one withdrawal happened while both requests returned success. Or, depending on how updates are recorded, the system may record two debits while the balance does not reflect them properly. Both violate the contract.

### 8.2. Atomic conditional update

One way to protect against this is having the database check the condition and update in a single statement:

~~~sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
~~~

If the updated row count is 1, the withdrawal succeeded. If the row count is 0, either the account does not exist or the balance is insufficient per the checked condition; the service distinguishes the cause if required by contract.

The condition and subtraction execute atomically at the database. One request updates first; the other evaluates the condition against the new state and is rejected.

Actual implementations may use optimistic locking, a version column, row locks, or suitable transaction isolation. Tests must verify the mechanism the system actually uses.

## 9. Using CyclicBarrier to reproduce a stale read

To test the race condition above, you need both workers to read the initial balance before either worker updates it. You can inject a test hook right after the read and before the conditional update statement.

Illustrative service code:

~~~java
interface AfterBalanceRead {
    void reached();
}

final class WithdrawalService {
    private final BalanceRepository repository;
    private final AfterBalanceRead afterRead;

    WithdrawalService(
        BalanceRepository repository,
        AfterBalanceRead afterRead
    ) {
        this.repository = repository;
        this.afterRead = afterRead;
    }

    boolean withdraw(String accountId, BigDecimal amount) {
        BigDecimal observed = repository.findBalance(accountId);

        // Test hook: both workers must finish reading before updating.
        afterRead.reached();

        if (observed.compareTo(amount) < 0) {
            return false;
        }

        // This update statement must check the balance atomically.
        return repository.debitIfBalanceAtLeast(accountId, amount) == 1;
    }
}
~~~

In production, the hook can be a no-op or provided via an internal abstraction. Only enable the barrier in tests. Never leave a test hook creating arbitrary wait points on the production execution path.

The test configures a barrier with two parties:

~~~java
CyclicBarrier bothHaveRead = new CyclicBarrier(2);

AfterBalanceRead probe = () -> {
    try {
        bothHaveRead.await(5, TimeUnit.SECONDS);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Interrupted at read barrier", e);
    } catch (BrokenBarrierException | TimeoutException e) {
        throw new IllegalStateException("Read barrier failed", e);
    }
};
~~~

Only when both workers reach the hook does the barrier release. Thus, both have read the same initial state before contending on the atomic update statement.

### 9.1. Complete test with ExecutorService

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.concurrent.*;

import org.junit.jupiter.api.Test;

class WithdrawalConcurrencyTest {

    @Test
    void onlyOneWithdrawalSucceedsWhenBothReadTheSameBalance()
            throws Exception {

        BalanceRepository repository = createRepositoryWithBalance(
            "A",
            new BigDecimal("100.00")
        );

        CyclicBarrier bothHaveRead = new CyclicBarrier(2);

        AfterBalanceRead probe = () -> {
            try {
                bothHaveRead.await(5, TimeUnit.SECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(e);
            } catch (BrokenBarrierException | TimeoutException e) {
                throw new IllegalStateException(e);
            }
        };

        WithdrawalService service =
            new WithdrawalService(repository, probe);

        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Future<Boolean> first = executor.submit(
                () -> service.withdraw("A", new BigDecimal("80.00"))
            );

            Future<Boolean> second = executor.submit(
                () -> service.withdraw("A", new BigDecimal("80.00"))
            );

            boolean firstSucceeded = first.get(8, TimeUnit.SECONDS);
            boolean secondSucceeded = second.get(8, TimeUnit.SECONDS);

            // Do not assume which worker will win.
            assertNotEquals(firstSucceeded, secondSucceeded);

            assertEquals(
                new BigDecimal("20.00"),
                repository.findBalance("A")
            );

            assertEquals(1, repository.countSuccessfulDebits("A"));
        } finally {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
        }
    }
}
~~~

The repository creation and debit query helpers in the example are test-suite fixtures/helpers. When implementing, use a real database or transactional repository if the objective is to test the atomicity of the update statement.

The test does not assume whether the first or second worker will win. It verifies only the invariants: exactly one withdrawal succeeds, remaining balance is 20, and there is only one debit.

### 9.2. Why place test hooks in the right spot?

If the service uses `SELECT FOR UPDATE` to lock the row immediately upon reading, the first worker may hold the lock and then wait at the barrier. The second worker cannot read the row to reach the barrier. The test deadlocks due to hook placement itself.

In that case:
- Place the hook before acquiring the lock, if appropriate for the schedule under test.
- Use a different seam to synchronize the two requests before entering the transaction.
- Or design an integration test based on the actual locking mechanism without holding a barrier inside the locked region.

Never remove production locks just to make a test easy to run. Tests must accurately reflect the system's synchronization boundaries.

## 10. Combining CountDownLatch and CyclicBarrier

A single test can use both primitives for different roles:
- `CountDownLatch` to wait for workers to initialize and open the start gate.
- `CyclicBarrier` to force workers to complete a phase inside the operation together.

Example flow:

~~~text
Test thread:
    create ready latch and start gate
    create post-read barrier
    submit workers A and B
    await ready latch
    open start gate
    await Futures to complete
    verify invariants

Worker A/B:
    prepare
    signal ready
    await start gate
    call service
    read state
    await barrier
    attempt update
    return result
~~~

Using multiple primitives gives finer test control, but also increases deadlock risk. Every primitive must have:
- The right party count or initial count.
- One clear role.
- A timeout.
- Handling when a worker fails before reaching the wait point.
- Cleanup and resource release.

Do not add extra latches or barriers just to make a test look concurrent. Start from the execution schedule you want to reproduce.

## 11. Handling timeouts, interruptions, and worker failures

Every wait point in a concurrency test should have a finite timeout. An indefinitely hanging test can tie up a CI worker and prevent the entire pipeline from finishing.

### 11.1. CountDownLatch timeout

With `CountDownLatch`, `await(timeout, unit)` returns a boolean:
- `true`: the count reached 0 within the timeout.
- `false`: time expired before the count reached 0.

Tests must check the return value. Calling `await(timeout)` and ignoring the boolean can allow the test to continue before workers are ready.

### 11.2. CyclicBarrier timeout

With `CyclicBarrier`, `await(timeout, unit)` can throw:
- `TimeoutException` when time expires.
- `BrokenBarrierException` when the barrier is broken.
- `InterruptedException` when the thread is interrupted.

Never catch these errors and proceed as though synchronization succeeded. Fail the test with diagnostic details about the barrier and workers.

### 11.3. Preserving interrupt status

If you catch `InterruptedException` in worker code, you must:
- Propagate the exception if the method signature allows; or
- Restore the interrupt flag via `Thread.currentThread().interrupt()` before wrapping into an appropriate error.

Swallowing interrupts can break executor shutdown or cancellation behavior.

### 11.4. Worker fails before the barrier

If one worker throws an exception before reaching the barrier, the other worker may block waiting. A timeout or broken barrier will terminate the test. When retrieving the `Future`, inspect `ExecutionException` and its root cause to see which worker failed.

Do not ignore `Future` instances or wait only on a latch. If a worker fails, the test must capture that error rather than merely observing that the test thread waited out the timeout.

## 12. Avoiding misconfiguration deadlocks

Common causes of deadlocks in tests:

- A barrier has 3 parties, but only 2 workers are submitted.
- A thread pool has only one thread while the first task waits for the second task.
- A worker exits before calling `await`.
- A worker throws an exception without notifying the test thread.
- One thread holds a lock that another thread needs in order to reach the barrier.
- A barrier action waits on another participant.
- The test thread waits on a `Future` before opening the start gate.
- A latch never counts down because a code branch is never taken.

Diagnostic checklist:
1. Count the number of participants actually submitted.
2. Check whether the thread pool has enough concurrent workers.
3. Verify each worker can reach the wait point.
4. Check for held locks, permits, and connections.
5. Check whether any worker threw an exception before the wait point.
6. Verify the test thread opens gates before awaiting results.
7. Use timeouts to capture stack traces or clear error messages.
8. Shut down the executor in `finally`.

## 13. Notes on memory visibility

Latches and barriers are not merely timing checkpoints. These primitives also carry memory consistency guarantees under the Java concurrency API.

With `CountDownLatch`, actions in a thread before `countDown` have a happens-before relationship with actions following a successful `await` in another thread.

With `CyclicBarrier`, actions before `await` in participating threads have a happens-before relationship with the barrier action, and the barrier action has a happens-before relationship with actions following `await` in other threads of the same generation.

This guarantees that data written prior to the synchronization point can be observed after it according to the primitive's semantics. However, they:
- Do not make a non-thread-safe mutable object thread-safe.
- Do not replace `synchronized`, locks, or atomic variables for competing updates.
- Do not guarantee database transactions are committed.
- Do not synchronize data from other processes or machines just because a local JVM barrier exists.

Always pair synchronization primitives with proper data protection mechanisms.

## 14. Synchronization in multi-process or multi-service tests

Java's `CountDownLatch` and `CyclicBarrier` coordinate threads within the same JVM only. They do not automatically synchronize:
- Two separate JVMs.
- Multiple containers.
- Multiple service instances.
- Workers on different machines.

For distributed tests, you need a shared synchronization point accessible to all participants, such as:
- A test coordinator over HTTP or RPC.
- A barrier service in the test environment.
- A database row or coordination record with locking.
- A message broker with acknowledgments and correlation IDs.
- A test server holding requests until enough participants arrive.

Do not use static variables or an in-process barrier to conclude that multiple instances reached the same phase.

Distributed tests require timeouts, cleanup, and per-run identifiers so participants from a prior run never accidentally pair with a subsequent run.

## 15. Common test patterns

| Goal | Suitable primitive | Coordination approach |
|---|---|---|
| Wait for all workers to start | `CountDownLatch` | Each worker `countDown`; test `await` |
| Start multiple requests near the same time | `CountDownLatch` | Workers await start gate; test opens gate |
| Force two workers to finish reading before writing | `CyclicBarrier` | Barrier placed after read step |
| Synchronize multiple processing phases | `CyclicBarrier` | Each worker `await`s at each phase |
| Wait for multiple callbacks to complete | `CountDownLatch` | Each callback `countDown`s on completion |
| Coordinate workers across multiple loop generations | `CyclicBarrier` | Reuse barrier when all parties join every round |
| Coordinate multiple service instances | Shared coordinator | Distributed barrier or gate |

## 16. Common mistakes

- **Using sleep instead of latch/barrier:** elapsed time does not prove workers reached the required point. Synchronize on events.
- **Confusing latch with barrier:** latches count down to 0 and do not reset; barriers await participants and can be reused. Choose by purpose.
- **Barrier missing a participant:** workers wait forever. Match party count to actual participating workers.
- **Thread pool too small:** the first task waits on a task not yet scheduled. Provide enough threads for mutually waiting participants.
- **Missing timeouts:** deadlocks hang CI. Use finite timeouts for `await` and `Future.get`.
- **Ignoring `await` result:** test continues even though workers are not ready. Check the boolean or exception per API.
- **Swallowing `InterruptedException`:** breaks cancellation and shutdown. Restore interrupt status or propagate the exception.
- **Waiting at a barrier while holding a lock:** other participants cannot reach the barrier. Place rendezvous outside exclusive lock regions.
- **Assuming which thread wins:** outcomes depend on the scheduler. Assert invariants rather than a fixed winning order.
- **Not reading `Future`s:** worker exceptions go unnoticed. Collect results and errors from every `Future`.
- **Reusing a latch:** a latch already at 0 will not block in subsequent rounds. Create a fresh latch per test or run.
- **Using a local barrier for distributed tests:** other JVMs do not share the same barrier. Use a shared coordinator or primitive.
- **Synchronizing too many points:** tests become brittle and may create unrepresentative schedules. Place wait points only at target boundaries.
- **Assuming a barrier protects data:** barriers only coordinate threads. Use transactions, locks, atomic updates, or optimistic concurrency to protect business state.
- **Running only one schedule:** barriers test a designed schedule, not every possible interleaving. Combine with invariant tests, stress tests, or schedule exploration tools when risk requires.

## 17. Checklist for designing tests with latches or barriers

### Before writing the test
- Target race condition or execution schedule is described.
- Workers and participant count are defined.
- Synchronization points sit at independently reachable boundaries.
- No locks or resources are held that would block other workers from arriving.
- The primitive matches its role: latch or barrier.

### During implementation
- Thread pool has enough workers.
- Every `await` has a finite timeout.
- Boolean result of latch `await` is checked.
- Exceptions from the barrier are handled properly.
- Interrupt status is preserved.
- `Future`s from all workers are collected.
- Executor is shut down in `finally`.
- Barriers/latches are not shared across independent tests.

### During verification
- No assumption about which thread wins.
- Assertions check invariants and final state.
- Test demonstrates the target interleaving point.
- Integration tests use real databases or dependencies when verifying atomicity.
- Test is repeatable in CI.
- Failures report worker and wait-point context.

## 18. Practical principles

Start from the execution schedule you want to test. If you need to wait for multiple workers to be ready and then open a gate once, `CountDownLatch` is usually the right fit. If workers must reach the same point together before advancing to the next phase, `CyclicBarrier` is usually the right fit.

Use timeouts to detect workers that fail to reach the rendezvous, collect results from every `Future`, and always release executors. Place barriers where no lock needed by another participant is held. Finally, verify system invariants—such as non-negative balance, only one committed transaction, or no duplicate side effects. Latches and barriers help reproduce a concrete schedule; system correctness must still be proven by observable state and business contracts.
