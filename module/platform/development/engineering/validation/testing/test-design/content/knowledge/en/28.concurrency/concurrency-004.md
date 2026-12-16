# Race Conditions, Lost Updates, and Check-Then-Act Operations

When multiple threads or requests read and modify the same data concurrently, the outcome can depend on the order in which operations execute. A piece of code that runs correctly for a single user can still lose data, over-allocate quantities, or create a resource twice under concurrent requests. These defects are often hard to reproduce because thread scheduling varies with machine load, the scheduler, and when I/O completes.

A **race condition** occurs when the correctness of an outcome depends on the relative order or timing between concurrent operations. A **lost update** is a case where one update overwrites another because multiple parties read the same stale value and write results computed from it. **Check-then-act** is the pattern of checking a condition before performing an action; if state can change between those two steps, the decision based on the check may already be stale.

In test design, you cannot simply spawn two threads at once and hope a bug surfaces. You must specify the business invariant, identify read/write or check/act points, actively control interleavings to reproduce faulty schedules, and verify the final state. For databases, you need tests with multiple real connections and transactions when proving locks, isolation, or atomic update statements.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson covers distinguishing race conditions, lost updates, and TOCTOU; building reproducible concurrency tests; testing balance, inventory, and reservation updates; and choosing synchronization, optimistic locking, pessimistic locking, or atomic operations appropriate to the rule.

## 1. Why does concurrency testing require a distinct approach?

Sequential tests typically execute one operation and verify its result before starting the next. That works for single-operation rules, yet fails to prove the system preserves invariants when two operations overlap.

For example, an account has a balance of 100,000 VND. Two concurrent requests each withdraw 10,000 VND. If both read 100,000, both compute 90,000, and both write it back, the final balance may be 90,000 instead of 80,000. Each individual request may return success, yet one withdrawal has been lost from stored state.

Another example: inventory has only one item left. Two requests both check that `available > 0`, both see true, and both decrement inventory. The system might create two orders for one item or drive inventory negative.

These defects share three traits:

- Each operation may succeed when run alone.
- The bug appears only under certain execution orders.
- Tests without order control often pass many times before failing intermittently.

Therefore, concurrency tests must check **invariants across the entire set of operations**, not just return values of individual calls.

## 2. Race condition, data race, and TOCTOU

These terms are related but not synonymous.

| Concept | Meaning | Example |
|---|---|---|
| Race condition | Correctness depends on concurrent execution order | Two requests concurrently booking the last seat |
| Data race | Multiple threads access the same memory location, at least one is a write, without proper memory-model synchronization | One thread writes a plain field while another reads it with no happens-before |
| Lost update | One update is overwritten by another update computed from stale data | Two withdrawals both writing balance 90,000 |
| Check-then-act | Check a condition then act later; state can change in between | Check file does not exist then create file |
| TOCTOU | Time Of Check To Time Of Use: the window between checking and using renders the check invalid | Check access permissions, then resource is swapped before opening |

A race condition can occur even without a memory-level data race. For instance, two database transactions can read valid rows over two separate connections and then overwrite each other. Conversely, a data race signals unsynchronized memory access, yet not all concurrency bugs stem from data races.

### TOCTOU is a dangerous form of check-then-act

TOCTOU explicitly describes the gap between checking (time of check) and acting/using (time of use). If state can change in that window, the action may proceed based on an outdated condition.

For example:

1. Process A checks that `report.csv` exists and is writable.
2. Process B replaces the file or changes permissions.
3. Process A opens the file via the old path.

The result of the check does not guarantee the condition still holds at open time. With sensitive data, TOCTOU defects can lead to accessing the wrong resource or writing unintended data.

### Distinguishing race conditions from sequential logic bugs

If a single request always computes the wrong total, that is likely a sequential logic bug. If each request computes correctly in isolation yet two concurrent requests produce the wrong total, investigate a race condition. Test design should hold inputs constant and compare:

- One operation run alone.
- Two operations run sequentially.
- Two operations controlled to overlap at the sensitive point.

## 3. How does a lost update happen?

Suppose the initial balance is 100,000 VND and two threads both withdraw 10,000 VND. Each thread executes:

1. Read balance.
2. Check balance is sufficient.
3. Compute new balance.
4. Write new balance.

An execution schedule causing a lost update:

| Order | Thread A | Thread B | Stored balance |
|---:|---|---|---:|
| 1 | Read 100,000 | | 100,000 |
| 2 | | Read 100,000 | 100,000 |
| 3 | Compute 90,000 | | 100,000 |
| 4 | | Compute 90,000 | 100,000 |
| 5 | Write 90,000 | | 90,000 |
| 6 | | Write 90,000 | 90,000 |

Both withdrawals may report success, yet the final state reflects only one withdrawal. This is a lost update.

### Why can seemingly simple addition/subtraction still fail?

An expression such as:

~~~java
balance = balance - amount;
~~~

is not necessarily an atomic operation. It usually comprises reading the value, computing, and writing the result. Two threads can interleave between those steps.

Even if individual getters and setters are thread-safe, the read-calculate-write sequence can still be non-atomic. Protecting individual methods does not automatically protect the overarching business rule.

## 4. Check-then-act and stale conditions

The check-then-act pattern takes the form:

~~~java
if (condition()) {
    performAction();
}
~~~

This pattern is safe when the condition cannot change between the two steps or when both the check and the action sit inside the same atomic mechanism. Otherwise, another thread can alter state after the condition is checked.

Inventory check example:

~~~java
if (inventory.available(sku) >= quantity) {
    inventory.decrement(sku, quantity);
    return true;
}
return false;
~~~

If `available` and `decrement` are two independent operations, two requests can both see sufficient stock. When decrementing inventory does not atomically re-verify the condition, the system can oversell.

### Common check-then-act scenarios

- Check balance then deduct money.
- Check inventory then reserve stock.
- Check coupon unused then mark as used.
- Check username absent then create account.
- Check schedule slot available then book.
- Check job not running then start processing.
- Check file does not exist then create file.
- Check order status then transition to the next status.

For each scenario, identify which actors can alter the condition and which action must happen atomically alongside the check.

## 5. Defining invariants before designing tests

An invariant is a condition that must always hold before and after permitted operations. It is the core oracle of concurrency testing.

Examples:

| Domain | Invariant |
|---|---|
| Withdrawal | Balance is non-negative; sum of successful withdrawals is fully reflected |
| Inventory | Available quantity is non-negative and never exceeds stocked quantity |
| Booking | A slot is confirmed for at most one guest |
| Single-use coupon | One code has at most one successful redemption |
| Account creation | One unique identifier never creates two accounts |
| Message processing | One business event does not create duplicate effects outside policy |
| State transition | No unauthorized transitions or skipped mandatory steps |

Do not check only a single final value. A test may need to verify:

- Number of successful operations.
- Number of rejected or retried operations.
- Final state.
- Number of created records.
- Totals before and after.
- Events or external side effects emitted the exact number of times.
- No partial records or orphaned intermediate states.

### Invariants must reflect approved rules

For example, "a coupon can be redeemed once" differs from "a coupon can be redeemed once per customer." Tests must not pick one policy arbitrarily. Link invariants to approved business requirements or contracts.

## 6. Concurrency testing requires controlling interleavings

Launching multiple threads at roughly the same time does not guarantee they interleave at the faulty point. A test that simply spawns two threads and calls the same method may run sequentially due to the scheduler, hiding the race.

To reproduce defects, actively control synchronization points:

- Use `CountDownLatch` so workers start once ready.
- Use `CyclicBarrier` to force two workers to reach a point together before continuing.
- Use `Phaser` when controlling multiple phases.
- Use test doubles capable of blocking at read/write or check/act boundaries.
- Use separate transactions and connections to control database ordering.

### A start gate is not the same as controlling interleaving

A start gate helps threads begin closer together, but does not force them to read the same value before writing. To test a lost update deterministically, you need a barrier after the read and before the write, or an equivalent mechanism.

Do not use `Thread.sleep()` to try to slow one thread down. Sleep does not guarantee the other thread reached the target point and depends on machine load.

## 7. Java example: driving two reads of the same value

Suppose a withdrawal service uses a simple repository:

The Java examples below use Java 17+ syntax; imports are shown in the main illustrative snippets.

~~~java
public record AccountSnapshot(long balance) {}

public interface AccountStore {
    AccountSnapshot read(String accountId);
    void write(String accountId, long newBalance);
}

public final class WithdrawalService {
    private final AccountStore store;

    public WithdrawalService(AccountStore store) {
        this.store = store;
    }

    public boolean withdraw(String accountId, long amount) {
        AccountSnapshot snapshot = store.read(accountId);
        if (snapshot.balance() < amount) {
            return false;
        }

        store.write(accountId, snapshot.balance() - amount);
        return true;
    }
}
~~~

The service above has a gap between read and write. The following test double forces both reads to finish before allowing the service to proceed:

~~~java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicLong;

public final class CoordinatedAccountStore implements AccountStore {
    private final AtomicLong balance;
    private final CyclicBarrier bothReaders;

    public CoordinatedAccountStore(long initialBalance, int readers) {
        this.balance = new AtomicLong(initialBalance);
        this.bothReaders = new CyclicBarrier(readers);
    }

    @Override
    public AccountSnapshot read(String accountId) {
        long observed = balance.get();
        awaitBothReaders();
        return new AccountSnapshot(observed);
    }

    @Override
    public void write(String accountId, long newBalance) {
        balance.set(newBalance);
    }

    public long currentBalance() {
        return balance.get();
    }

    private void awaitBothReaders() {
        try {
            bothReaders.await(2, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting for readers", e);
        } catch (BrokenBarrierException | TimeoutException e) {
            throw new IllegalStateException("Readers did not rendezvous", e);
        }
    }
}
~~~

Because both threads capture snapshots before the barrier opens, each thread sees a balance of 100,000. Both write 90,000. The test reliably exposes the defect:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
void twoConcurrentWithdrawalsMustNotLoseAnUpdate()
        throws Exception {
    var store = new CoordinatedAccountStore(100_000, 2);
    var service = new WithdrawalService(store);
    var pool = Executors.newFixedThreadPool(2);

    try {
        Future<Boolean> first =
            pool.submit(() -> service.withdraw("A-1", 10_000));
        Future<Boolean> second =
            pool.submit(() -> service.withdraw("A-1", 10_000));

        assertTrue(first.get(3, TimeUnit.SECONDS));
        assertTrue(second.get(3, TimeUnit.SECONDS));
        assertEquals(80_000, store.currentBalance());
    } finally {
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(3, TimeUnit.SECONDS));
    }
}
~~~

This example assumes the contract requires the service to retry internally on conflict so both valid withdrawals complete. Against the unsynchronized read-then-write `WithdrawalService` above, the test will fail because the actual balance is 90,000 VND. If the contract chooses to return a conflict to one caller instead of internal retry, write the matching expected result: one withdrawal succeeds, one conflicts, and balance is 90,000 VND; test client retry in a separate test.

This test double exists to expose the faulty read/write schedule. When fixing with locks or atomic operations, place control points at boundaries appropriate to the new implementation; never hold a barrier inside a critical section if doing so causes a lock-holding thread to wait for another thread.

### Why place the barrier after the snapshot?

If the barrier were placed before reading, two threads could still read sequentially at different times after one thread had already written. Then the test would no longer guarantee reading the same stale value. The blocking point must sit right between the steps being tested.

### Use test doubles to expose defects, not to mask them

A test double simulates only one specific execution schedule. It does not prove every schedule is safe. After fixing the implementation, include tests verifying invariants over real synchronization and add appropriate stress/integration tests.

## 8. Designing tests for check-then-act on inventory

With initial stock of 1 and two requests concurrently ordering one item, the invariant is that at most one request is granted stock.

Tests need to verify:

- Both requests start together.
- Both observe the inventory condition before acting, when reproducing the check-then-act bug.
- Final outcome has exactly one successful reservation.
- Available inventory is 0, never negative.
- Only one reservation/order is confirmed.

### Test double controlling check-then-act

A fake can capture inventory before a barrier and decrement afterward:

~~~java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public final class CoordinatedInventory {
    private final AtomicInteger available;
    private final CyclicBarrier bothChecks;

    public CoordinatedInventory(int initial, int readers) {
        available = new AtomicInteger(initial);
        bothChecks = new CyclicBarrier(readers);
    }

    public int available(String sku) {
        int observed = available.get();
        awaitBothChecks();
        return observed;
    }

    public void decrement(String sku, int quantity) {
        available.addAndGet(-quantity);
    }

    public int currentAvailable() {
        return available.get();
    }

    private void awaitBothChecks() {
        try {
            bothChecks.await(2, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting for checks", e);
        } catch (BrokenBarrierException | TimeoutException e) {
            throw new IllegalStateException("Checks did not rendezvous", e);
        }
    }
}
~~~

If two services call `available()` concurrently, both can receive 1 before decrementing. After two decrements, the value becomes -1. This test pinpoints the exact exposed check/act window.

### Expected results per business rules

| Property | Expectation |
|---|---|
| Successful request count | Exactly 1 |
| Rejected or unfulfilled request count | Exactly 1 |
| Final stock | 0 |
| Confirmed reservation count | 1 |
| Negative inventory | Does not occur |
| Payment effects | Occurs only for the successful reservation per workflow |

Tests must not check `available == 0` alone. A buggy implementation could leave inventory at 0 while still confirming two orders. Verify both reservation count and succeeded operation count.

## 9. The fix: turning check and act into one atomic operation

The goal is for the condition and state transition to execute as a single unit that cannot be interleaved by competing operations.

Common options:

- A conditional update statement in the database.
- Compare-and-set (CAS) on an atomic variable.
- A lock enclosing the entire read/check/write section.
- Optimistic locking using a version column.
- Pessimistic locking via row or resource locks.
- Storage-layer constraints/unique indexes.

Choose the solution based on where state lives and the scope of contention. `synchronized` in a single JVM does not protect data accessed concurrently by multiple application instances or nodes.

## 10. Compare-and-set (CAS) and AtomicInteger

CAS updates a value only if it still equals the observed value. If another thread modified it first, CAS fails and the caller can re-read, retry, or return a conflict.

Example reserving one unit of inventory:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

boolean tryReserveOne(AtomicInteger available) {
    while (true) {
        int observed = available.get();
        if (observed <= 0) {
            return false;
        }
        if (available.compareAndSet(observed, observed - 1)) {
            return true;
        }
    }
}
~~~

With stock of 1, two threads can both read 1, yet only one CAS from 1 to 0 succeeds. The other thread re-reads 0 and returns `false`.

### Concurrency test for CAS

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

@Test
void onlyOneThreadCanReserveTheLastUnit() throws Exception {
    AtomicInteger available = new AtomicInteger(1);
    var pool = Executors.newFixedThreadPool(2);
    var start = new CountDownLatch(1);

    try {
        Callable<Boolean> reserve = () -> {
            start.await();
            return tryReserveOne(available);
        };

        Future<Boolean> first = pool.submit(reserve);
        Future<Boolean> second = pool.submit(reserve);
        start.countDown();

        int successes =
            (first.get(3, TimeUnit.SECONDS) ? 1 : 0)
            + (second.get(3, TimeUnit.SECONDS) ? 1 : 0);

        assertEquals(1, successes);
        assertEquals(0, available.get());
    } finally {
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(3, TimeUnit.SECONDS));
    }
}
~~~

The start gate creates contention; CAS correctness protects the invariant regardless of which order the scheduler picks. This test checks the outcome of the safe implementation. To deterministically reproduce the lost update in a buggy implementation, place a barrier at the read/write boundary as shown earlier.

### CAS does not automatically solve every invariant

`AtomicInteger` protects a single value. If rules require atomically updating quantity, total amount, order status, and transaction history together, CAS on one field is insufficient. You need a transaction or atomic mechanism covering the full invariant.

CAS loops must also avoid:

- Unbounded retries under high contention.
- Repeated side effects inside the loop.
- Arithmetic overflow.
- ABA issues if logic depends on detecting whether a value changed and returned to the same value.

Never place payment calls, email sending, or event publishing inside a CAS loop because callbacks may execute multiple times when CAS fails.

## 11. synchronized and Lock in Java

For data shared only within a single JVM, `synchronized` or `Lock` can protect the critical section.

~~~java
public final class InMemoryInventory {
    private int available;

    public synchronized boolean tryReserve(int quantity) {
        if (quantity <= 0 || available < quantity) {
            return false;
        }
        available -= quantity;
        return true;
    }
}
~~~

Checking and decrementing inventory sit inside the same critical section. Two threads calling on the same instance will not execute the method body concurrently.

### What should tests verify?

- With stock of 1 and two requests, only one request succeeds.
- Stock is non-negative.
- Multiple requests with varying quantities preserve the invariant.
- Zero or negative quantities are handled per contract.
- If multiple instances exist, tests verify whether lock scope is sufficient.

### Limitations of synchronized

`synchronized` coordinates only threads using the same monitor within the same JVM. If an application runs across multiple pods or processes, each instance has its own monitor. Shared database data can still suffer concurrent update races across instances.

Therefore, you cannot use a unit test on a `synchronized` object to prove a distributed system is protected. Test at the exact boundary where state is shared.

### ReentrantLock

`ReentrantLock` offers features such as `tryLock`, wait timeouts, and `Condition` objects. When used, tests should check:

- Locks are released in `finally`.
- Timeouts trigger when locks cannot be acquired.
- Cancellation or interruption is handled properly.
- No deadlocks occur from multi-lock acquisition order.
- Error branches do not leave locks held.

Choose `Lock` only when those capabilities are needed; for simple critical sections, `synchronized` is often easier to read.

## 12. Optimistic locking and lost updates in databases

Optimistic locking allows multiple transactions to read the same record, but checks upon writing that the version has not changed. Every successful update increments the version.

For example, an `account` table has `balance` and `version`. Update statement:

~~~sql
UPDATE account
SET balance = :new_balance,
    version = version + 1
WHERE account_id = :account_id
  AND version = :expected_version;
~~~

If the updated row count is 1, the transaction updated the version it read. If the row count is 0, the record was updated by another transaction or no longer exists. The application must reload, retry per policy, or return a conflict.

### Competing schedule

1. Transaction A reads balance 100,000, version 7.
2. Transaction B reads balance 100,000, version 7.
3. A updates balance 90,000 with expected version 7; succeeds, version becomes 8.
4. B updates balance 90,000 with expected version 7; 0 rows updated.
5. B receives a conflict, reloads version 8, and recalculates if policy permits.

Consequently, B does not silently overwrite A's change.

### Optimistic locking test cases

| ID | Scenario | Expected result |
|---|---|---|
| OPT-01 | Single transaction updates current version | One row updated, version increments |
| OPT-02 | Two transactions both use stale version | One update succeeds; the other conflicts |
| OPT-03 | Conflict is retried | Value is recalculated from fresh data, not stale snapshot |
| OPT-04 | Retries exhausted | Returns error/conflict per contract, no bad data written |
| OPT-05 | Record does not exist | Distinguishes not found from version conflict per API/repository contract |

### Tests must use a real database when proving version checks

A fake repository can simulate an update count of 0, yet cannot prove the database executes the SQL version predicate or transaction properly. Use two independent connections, two transactions, and controlled commit/rollback to verify integration behavior.

## 13. Pessimistic locking and row locks

Pessimistic locking prevents other transactions from modifying or acquiring conflicting locks while the current transaction holds the lock. On supporting databases, `SELECT ... FOR UPDATE` can lock the row before updating.

Typical workflow:

1. Begin transaction.
2. Read the target row with an appropriate lock.
3. Check invariant.
4. Update state.
5. Commit or roll back.
6. Lock is released when the transaction ends.

### Test cases for row locking

- Transaction A acquires the row lock; Transaction B waits or receives an error per configuration.
- A commits; B reads fresh state and then decides.
- A rolls back; B proceeds on unchanged state.
- Timed-out or cancelled transactions release locks.
- Two transactions locking multiple rows in different orders do not cause unhandled deadlocks outside policy.
- Lock hold duration stays within operational limits.

### Why mocks alone are insufficient

Row locking depends on the database engine, isolation level, indexes, query plan, and timeout configuration. Mocking `repository.lock()` proves only that the service called the method; it does not prove the database actually locks the record.

### Pessimistic vs. optimistic locking

| Criterion | Optimistic | Pessimistic |
|---|---|---|
| Contention handling | Detect conflicts on write | Prevent or delay conflicting operations |
| When suitable | Low contention, retries acceptable | Frequent conflicts or serialization required |
| Cost | May require retries | May require lock waits |
| Risk | Retry storms, repeated conflicts | Deadlocks, lock contention, long transactions |
| Test evidence | Version/row count and retries | Locks, waits, commit/rollback |

Choose based on contention level and business recoverability, not framework convenience alone.

## 14. Conditional update statements in the database

One way to handle check-then-act is combining the condition and the mutation into one atomic database statement.

Reservation example:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

If the updated row count is 1, the reservation succeeded. If 0, either inventory is insufficient or the SKU does not exist; run an additional query if the contract must distinguish the two cases.

The key is that `available >= quantity` and the subtraction execute within the same statement. Two competing transactions cannot both succeed based on the same stale inventory value if the database executes the statement atomically.

### Test cases

| ID | Initial stock | Two requests | Expected result |
|---|---:|---|---|
| INV-01 | 1 | Two requests, each reserving 1 | One update succeeds, one updates 0 rows |
| INV-02 | 10 | Two requests reserving 4 | Both succeed, stock remaining 2 |
| INV-03 | 5 | Two requests reserving 4 | Only one succeeds, stock remaining 1 |
| INV-04 | 5 | Request reserving 0 or negative | Validation rejection, no change |
| INV-05 | 5 | Request reserving 6 | No update, stock unchanged |

Integration tests must verify updated row count, final stock, and reservation records created within the same transaction. If reservations and inventory live in different tables, verify rollback when one step fails.

## 15. Constraints and unique indexes as a final barrier

Some invariants can be enforced by database constraints:

- Unique constraint for email or username.
- Unique constraint for a booked slot.
- Foreign key for mandatory relationships.
- Check constraint for non-negative quantities.
- Unique key for idempotency tokens.

For example, if each slot can only be booked once, a unique index on `slot_id` in the `reservation` table prevents two transactions from creating two valid reservations for the same slot.

### Testing constraints

- Two transactions insert the same business key: only one commits successfully.
- Constraint violation errors map to appropriate business responses.
- Failed transactions leave no partial data behind.
- Retrying after a unique conflict does not create duplicate records.
- Constraints are enforced across all write paths, not just through one service.

Constraints do not replace full business logic. They protect a specific data condition; the application must still return proper responses, log safely, and manage transactions.

## 16. Testing TOCTOU at system boundaries

Not every check-then-act lives in memory or a database. File systems, object storage, APIs, and access permissions can also change between two steps.

### File system

Risky pattern:

~~~java
if (!Files.exists(target)) {
    Files.createFile(target);
}
~~~

Two processes can both see that the file does not exist; before Process A creates the file, Process B may have already created it. `Files.createFile` uses exclusive creation semantics so only one call succeeds while the other receives `FileAlreadyExistsException`. The bug lies in treating the earlier `Files.exists` result as a guarantee that creation will succeed. If the goal is create-if-absent, call the creation operation directly and handle `FileAlreadyExistsException` as a valid concurrent outcome. Tests should run two processes or threads on a test filesystem to verify only one creation succeeds and the other caller handles it properly.

### Access permissions

Risky pattern:

1. Check user has permission for resource ID.
2. Resource mapping or ownership changes.
3. Perform action on re-resolved resource.

Safe designs bind permission checks to the exact resource instance used, or perform check and action inside an atomic transaction/unit. Tests must verify resources cannot be swapped between steps to bypass authorization.

### Resources from external APIs

If a service asks an external system "is a seat available?" and sends a booking command in a separate request, the first response is only a snapshot. The target system must provide an atomic reserve/claim operation or a valid lease/token mechanism. Contract and integration tests must verify state is actually reserved, not merely check the availability query.

## 17. Building deterministic concurrency tests

A good concurrency test has three parts:

1. **Control points:** where the test forces threads to pause or proceed.
2. **Target execution schedule:** the specific interleaving to reproduce.
3. **Invariant oracle:** outcomes that must hold regardless of which thread wins.

### Using CountDownLatch

`CountDownLatch` is well-suited for:

- Waiting for workers to signal readiness.
- Opening a start gate for multiple workers.
- Waiting for an event or callback to finish.

A latch counts down once only. It is not reusable like `CyclicBarrier`.

### Using CyclicBarrier

`CyclicBarrier` is well-suited when a group of threads must meet at a phase before continuing. For instance, forcing both threads to read a snapshot before allowing writes.

### Using Phaser

`Phaser` fits multi-phase tests or dynamic worker counts. Tests can coordinate phases like "read," "checked," "allowed to write," and "completed."

### Using Futures and timeouts

Retrieve results via `Future` with a finite timeout so tests do not hang forever if a barrier fails to open or a worker errors out. On timeout, cancel tasks and shut down the executor in `finally`.

### Do not rely on unguaranteed ordering

Never assume:

- Thread A always runs before Thread B.
- A higher-priority thread finishes first.
- A shorter sleep enforces a fixed order.
- A test passing multiple times means no race exists.

Control explicit synchronization points and assert only ordering required by the contract.

## 18. Testing concurrency for in-memory data

For in-JVM data structures, verify both atomicity and visibility.

### Visibility and happens-before

The Java Memory Model defines happens-before relationships ensuring writes become visible in the right order. Mechanisms like `synchronized`, `volatile`, `Lock`, thread start/join, and standard library concurrency classes establish concrete synchronization relationships.

A `volatile` field ensures visibility and read/write ordering for that field per volatile rules, yet does not make `count++` atomic. Incrementing still consists of read, add, and write.

### Tests must target the right property

- When testing an atomic counter, run concurrent increments and verify the total.
- When testing visibility, use intentional synchronization to read after write.
- When testing compound invariants, run concurrent operations across multiple fields.
- When testing thread-safe collections, verify no elements are lost or duplicated per contract.

Do not rely on a simple stress test to conclude all memory orderings are right. For complex concurrent code, specialized tools such as JCStress or Lincheck may be needed alongside unit and integration tests.

## 19. Testing database lost updates using two transactions

To test lost updates at the database tier, create two independent transactions. A scenario might:

1. Create a record with known balance and version.
2. Open connection A and connection B.
3. Have both transactions read the same record.
4. Use a latch in the test harness to confirm both finished reading.
5. Have A update and commit.
6. Have B update using the implementation's mechanism.
7. Re-read using a third connection.
8. Verify invariants, version, and updated row counts.

If reproducing a lost update on a versionless overwrite statement, B may overwrite A's data depending on isolation level and database. When optimistic locking is used, B must get a conflict or retry.

### Details to control

- Each transaction must use its own connection.
- Do not accidentally share the same transaction or connection in the test.
- Verify the environment's isolation level.
- Set timeouts on lock waits and barriers.
- Explicitly commit or roll back.
- Clean up test data even when a worker fails.
- Read final state after both transactions have finished.

### Why tests with fakes are insufficient

A fake repository is useful for forcing interleavings at the service layer. It does not reproduce MVCC, row locks, deadlock detection, unique constraints, or transaction isolation of a real database. Use integration tests against the actual database engine or an equivalent environment to prove those properties.

## 20. Transaction isolation and anomalies

Isolation levels govern how transactions observe updates from other transactions. Commonly cited anomalies:

- Dirty read: reading uncommitted data.
- Non-repeatable read: reading the same row twice sees changed values because another transaction committed.
- Phantom read: running the same conditional query returns a different set of rows between reads.
- Lost update: updating based on a stale snapshot loses another transaction's changes; prevention depends on database, isolation, and statement design.

SQL standard isolation level names do not guarantee identical implementations across all databases. Tests must run on the actual supported engine and configuration.

### Isolation test matrix

| Anomaly to consider | How to control | Expected result |
|---|---|---|
| Dirty read | A updates without committing; B reads | B does not see uncommitted data at the required isolation level |
| Non-repeatable read | B reads; A updates and commits; B reads again | Per isolation contract, value preserves snapshot or reflects change |
| Phantom read | B queries; A inserts matching row; B queries again | Per isolation contract, result set is controlled |
| Lost update | A and B read same version then both write | One update conflicts or serialization outcome is correct |

Do not write generic expected results across all isolation levels. Explicitly state the isolation level, database engine, and anomalies the system must prevent.

## 21. Deadlocks and lock contention

A deadlock occurs when transactions or threads hold resources and wait for resources held by one another, forming a wait cycle. Lock contention is when multiple operations wait for the same lock without necessarily forming a deadlock.

Example:

- Transaction A locks row 1 then waits for row 2.
- Transaction B locks row 2 then waits for row 1.

### Testing deadlocks

- Drive A and B to acquire locks in reverse order.
- Set finite timeouts to prevent hanging tests.
- Verify one transaction is chosen as victim or a deadlock error is returned per contract.
- Verify the failed transaction rolls back completely.
- Verify the surviving transaction can complete.
- Verify whether the application retries and retries create no duplicate side effects.

### Testing contention

- Measure wait times in appropriate integration/performance tests.
- Verify lock timeouts.
- Verify requests are rejected or retried when wait time exceeds limits.
- Verify locks are released after exceptions and cancellations.

Unit tests with fake locks cannot measure database contention. Use integration tests and controlled load for that question.

## 22. Testing idempotency and duplicate message handling

In distributed systems, clients or brokers can resend the same request/event. If two workers both check "message not yet processed" and then both process it, effects can happen twice.

An unsafe workflow:

1. Check idempotency key is absent from the `processed` table.
2. Execute payment or business update.
3. Insert key into `processed` table.

Two workers can both pass the check before either inserts the key.

### Test cases

- Two requests with the same idempotency key arrive concurrently.
- Same key and same payload.
- Same key but different payload.
- Worker A finishes the effect yet fails before marking completion.
- Worker A marks completion yet the response is lost.
- Worker B receives a duplicate message after A commits.
- Retry after timeout or restart.

Expected results must verify business effect counts, processed record counts, and responses per contract. Unique constraints on idempotency keys or transaction/outbox patterns help protect invariants, but must be tested against a real database.

### Exactly-once must be defined carefully

Messaging systems typically provide delivery semantics such as at-most-once or at-least-once. "Exactly once" at the broker level does not automatically guarantee external business effects occur only once. Clarify the scope of exactly-once: publish, consume, database write, or all side effects.

## 23. Testing multi-step business workflows

A business operation can span multiple steps and invariants. For example, ticket booking:

1. Check remaining seats.
2. Hold seat.
3. Charge payment.
4. Confirm ticket.
5. Emit event.

If two requests compete for the last seat, tests must verify only one request holds the seat. If payment fails, the seat is released per policy. If event publishing fails after commit, the system relies on an outbox or retry mechanism without creating duplicate tickets.

### Scenario matrix

| Scenario | Invariant/expected result |
|---|---|
| Two guests book the last seat | Only one booking is confirmed |
| One booking fails payment | No ticket remains in PAID state |
| Retrying the same request | No duplicate booking or payment created |
| Worker stops mid-steps | Recoverable from committed state |
| Event redelivered | Consumer does not repeat business effects |
| Cancellation and confirmation run concurrently | Only one valid transition wins per rules |

Service-level tests can use fakes to control flow. Testing transactions, outboxes, and constraints requires an integration environment.

## 24. Designing tests for competing state transitions

Race conditions do not affect counters alone. Two operations that are individually valid can compete over the same state.

For example, an order can transition from PENDING only to PAID or CANCELLED. Two requests arrive together:

- Request A: confirm payment.
- Request B: cancel order.

If both read PENDING and then write their new status, the final result may depend on last-write-wins while both side effects already executed.

### Invariants

- Only one transition is accepted when two transitions are mutually exclusive.
- Never charge payment and complete cancellation contradictorily.
- Emitted events must match the committed transition.
- Retries do not emit duplicate events.

### Test cases

| ID | Two competing operations | Expected result |
|---|---|---|
| STATE-RACE-01 | PAID and CANCELLED concurrently from PENDING | One transition succeeds per policy |
| STATE-RACE-02 | Two identical PAID requests | Idempotent or conflict per contract, no double charge |
| STATE-RACE-03 | Repeated CANCELLED | No duplicate effects emitted |
| STATE-RACE-04 | Transition from terminal state | Illegal transition rejected |
| STATE-RACE-05 | Event published after commit | No events emitted for rolled-back transactions |

Protection can use state compare-and-set, versions, conditional updates, or transaction locks. Tests must verify both state and side effects.

## 25. Choosing test levels by boundary

Not every race condition is best tested at the same tier.

| Test level | Goal | Example |
|---|---|---|
| Unit | Verify in-JVM synchronization of functions/objects | Atomic counter or locked policy |
| Component | Verify service coordination with fake repository | Two requests concurrently reserving via service |
| Integration | Verify transactions, row locks, versions, and constraints | Two DB connections updating the same row |
| Contract | Verify conflict/retry/status between consumer and provider | API returns 409/412 per contract |
| End-to-end | Verify journeys across competing services | Two users booking the last seat |
| Stress/soak | Find defects under load and varied schedules | Many workers concurrently updating resources |

A unit test can prove CAS on `AtomicInteger`. It does not prove database optimistic locking. An end-to-end test can uncover integration flaws yet struggles to deterministically reproduce exact interleavings. Combine levels to build complementary evidence.

## 26. Stress testing and testing multiple execution schedules

Stress tests execute operations repeatedly to raise the odds of catching rare bugs. They are valuable after deterministic tests are in place.

Examples:

- 20 threads concurrently incrementing a counter 10,000 times.
- 50 requests concurrently booking limited quantity.
- Multiple workers concurrently processing the same message key.
- Multiple transactions concurrently updating one record.

### Oracles for stress tests

If there are N successful increments, the final counter must increase by exact N. If there are Q units of inventory and total demand exceeds Q, successful reservations must not exceed Q and stock must stay non-negative.

Never just report "test threw no exceptions." Lost updates can occur without raising any exception while silently corrupting results.

### Stress tests do not replace deterministic tests

- Stress tests depend on probability and may fail to reproduce a bug on every run.
- Deterministic tests verify a specific interleaving.
- Integration tests verify database or external system semantics.

Combining test types raises confidence. When a stress test uncovers a defect, save the seed, inputs, worker count, and trace to build a stable reproduction case.

## 27. Avoiding flaky concurrency tests

Common causes:

- Using sleep to guess when threads reached a point.
- Omitting timeouts on latches/barriers/futures.
- Sharing data or static state across tests.
- Not shutting down executors.
- Not awaiting all workers before asserting.
- Assertions depending on completion orders not guaranteed by contract.
- Tests sharing the same database row while running in parallel.
- Failing to roll back or clean up data on test failure.
- Spawning too many threads for CI resources.

### Practical rules

- Each test owns its own executor, barriers, and data.
- Place latches/barriers at exact control points.
- Set finite timeouts with contextual error messages.
- Collect all `Future`s so worker exceptions are never ignored.
- Shut down executors in `finally`.
- Await termination after shutdown.
- If a test times out, cancel workers and release waiting barriers.
- Do not allow background tasks to keep writing data after the test ends.
- Use isolated namespaces/IDs for integration data.

## 28. Given/When/Then test design examples

### Lost update on balance

**Given**

- Account A-1 has a balance of 100,000 VND.
- Two valid requests, each withdrawing 10,000 VND.
- Two threads are controlled to read the snapshot together before either writes.

**When**

- Both requests execute withdrawals.

**Then**

- If business rules permit both withdrawals, both operations succeed.
- Final balance equals 80,000 VND.
- Two withdrawal transactions are recorded.
- Neither transaction is lost or duplicated.

### Check-then-act on inventory

**Given**

- SKU-01 has exactly one unit left.
- Two customers concurrently request to reserve one unit.
- Both availability checks are controlled to observe the same snapshot.

**When**

- Both requests execute reservations concurrently.

**Then**

- Exactly one reservation succeeds.
- Remaining inventory is 0.
- Only one reservation is confirmed.
- No negative inventory or over-allocated orders occur.

### Order state transition

**Given**

- Order ORD-01 is in PENDING state.
- Two concurrent requests request PAID and CANCELLED.

**When**

- Both transitions execute with overlap.

**Then**

- One valid final state is chosen per policy.
- Only side effects of the winning transition commit.
- No conflicting events or duplicate payment/cancellation impacts occur.

## 29. Concurrency test case table template

A concurrency test case should record details that sequential tests do not need:

| Field | Content |
|---|---|
| Test ID | Unique test code |
| Requirement/Invariant ID | Rule or invariant to protect |
| Shared resource | Account, SKU, slot, coupon, record, or message key |
| Initial state | Starting state |
| Actors | Number of threads, requests, transactions, or workers |
| Operations | Actions each actor performs |
| Interleaving | Synchronization points and target schedule |
| Isolation/lock | Synchronization mechanism or isolation level |
| Expected outcomes | Outcome per actor |
| Final invariant | Condition that must hold after all complete |
| Side effects | Records, events, payments, or reservations |
| Timeout/cleanup | Timeouts, cancellation, rollback, and worker cleanup |
| Evidence | Logs with correlation IDs, versions, row counts, final state |

### Traceability example

| Requirement ID | Invariant | Test ID | Evidence |
|---|---|---|---|
| ACCOUNT-WD-01 | No lost successful withdrawal | ACCOUNT-RACE-01 | Final balance and transaction count |
| INVENTORY-01 | Non-negative inventory | INVENTORY-RACE-01 | One successful reserve, available = 0 |
| BOOKING-01 | One slot has at most one booking | BOOKING-RACE-01 | Unique reservation and slot state |
| COUPON-ONCE-01 | Single-use coupon | COUPON-RACE-01 | Redemption count equals 1 |
| ORDER-STATE-01 | Only one conflicting transition commits | ORDER-RACE-01 | Final status and events |
| IDEMPOTENCY-01 | Repeated requests do not repeat side effects | IDEMPOTENCY-RACE-01 | Single business effect |

## 30. Common mistakes

- **Running two threads and concluding race testing is done:** without interleaving control, the bug may never surface.
- **Using `Thread.sleep` to induce races:** does not guarantee ordering and causes flakiness.
- **Asserting only success responses:** both requests might succeed while final state is corrupted.
- **Asserting only the final value:** duplicate side effects or records may still have occurred.
- **Confusing thread-safe methods with thread-safe operations:** individually safe reads and writes do not make read-modify-write atomic.
- **Using `volatile` to fix lost updates:** `volatile` does not make increments or check-then-act atomic.
- **Using `synchronized` in one pod to protect a multi-pod database:** monitors are not shared across JVMs.
- **Mocking database locks and concluding transactions are right:** fakes do not prove real engine semantics.
- **Not checking updated row counts:** a conditional update may update 0 rows while the service still reports success.
- **Retrying without recalculating data:** retrying with a stale snapshot repeats the lost update.
- **Putting side effects inside a CAS loop:** CAS retries can execute side effects multiple times.
- **Not verifying rollback:** a failed step can leave partial state behind.
- **Omitting timeouts and cleanup:** tests can hang or leave workers running afterward.
- **Running stress tests without oracles:** running many iterations without detecting bad results.
- **Not tracing back to invariants:** unclear which business rule the test protects.

## 31. Workflow for designing race condition tests

1. **Read business rules:** identify which operations can run concurrently.
2. **Write invariants:** specify state and side effects that must always hold.
3. **Identify shared resources:** accounts, inventory, slots, coupons, files, records, or keys.
4. **Break down steps:** identify read, check, calculate, write, commit, and publish.
5. **Find contention windows:** mark gaps between check and act or read and write.
6. **Select interleavings:** describe faulty orders, such as both reading before either writes.
7. **Pick control tools:** latches, barriers, phasers, test doubles, or separate transactions.
8. **Choose test boundaries:** unit/component for logic; integration for databases and distributed boundaries.
9. **Write expected results:** verify each actor, final state, invariants, and side effects.
10. **Verify protection mechanisms:** CAS, locks, versions, conditional updates, or constraints.
11. **Test errors and retries:** include timeouts, rollbacks, conflicts, and duplicate commands.
12. **Add stress tests:** run diverse schedules and load to catch unexpected interleavings.
13. **Collect evidence:** record actors, correlation IDs, versions, row counts, and final state.
14. **Clean up resources:** cancel workers, shut down executors, roll back, and delete test data.
15. **Link requirements:** attach test IDs to invariant or requirement IDs.

## 32. Checklist before accepting a concurrency test

- Competing behavior and shared resources are clearly identified.
- Business invariants are testable.
- Tests separate per-actor outcomes from final state.
- Fault-inducing interleavings are controlled at the right points.
- Sleeps are not used to assume thread ordering.
- Start gates are not mistaken for proof of target interleaving.
- Timeouts exist on barriers, latches, and `Future`s.
- Worker results are collected and errors are never ignored.
- Executors are shut down and termination is verified.
- Tests do not share mutable fixtures with other tests.
- Side effects and record counts are checked alongside data state.
- CAS/locks/versions/conditional updates are verified per contract.
- Database tests use independent connections and transactions when needed.
- Isolation level and database engine are explicitly recorded.
- Rollbacks, conflicts, retries, and cancellations are tested.
- Unit fakes are not used to conclude real row locks or transactions work.
- Complementary stress tests exist where defect risk and impact warrant.
- Every test has an ID and links to an invariant/requirement.

Race conditions, lost updates, and check-then-act defects all stem from multiple operations competing over shared state or resources. When tests start from invariants, control interleavings, and verify both outcomes and side effects, concurrency defects can be reliably reproduced and diagnosed. Atomic operations, locks, or versions are considered valid protections only when tests prove they preserve invariants at the exact boundaries where data is shared.
