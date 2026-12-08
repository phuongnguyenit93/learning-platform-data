# Reproducing Data Races, Deadlocks, and Synchronization Impact

A multithreaded program may run correctly during simple testing yet produce incorrect results when multiple threads access shared data concurrently. One thread may overwrite another thread's update; two threads may hold locks that the other needs and wait forever; or a lock held for too long may slow the system down even without obvious data corruption.

This lab uses reproducible examples to observe three issues:

- **Data race / race condition:** multiple threads access shared state concurrently without proper coordination.
- **Deadlock:** a group of threads wait for resources held by threads within that same group, forming a wait cycle.
- **Synchronization overhead:** locks and coordination mechanisms protect correctness but can reduce throughput, increase latency, and cause contention.

We will start with a shared counter, then simulate a deadlock with two locks, fix it using mutexes and a consistent lock ordering, and combine these ideas into a money transfer problem between two accounts. Finally, we measure and analyze the impact of different synchronization choices.

## 1. Environment and Practice Rules

The examples use Python 3 with the standard `threading` module. They focus on coordination between threads and require no external libraries.

Some rules when running:

- Run each example independently so results from a previous example do not affect the next.
- Use `join()` to wait for threads to finish before reading the final result.
- Use `Barrier` or `Event` to control execution order in experiments instead of relying on `sleep()` and hoping the scheduler happens to pick the desired schedule.
- For deadlock examples, use a timeout so the experiment terminates on its own. If you omit the timeout, threads may wait indefinitely and require killing the test process.
- Record results across multiple runs. A correct result in one run does not prove a program is free of race conditions.

Python has a Global Interpreter Lock (GIL) in traditional CPython builds, but the GIL does not replace a mutex for the correctness of a multi-step business operation. The counter example below intentionally separates the read and write operations, then uses a barrier to force both threads to read before either writes. This reproduces a lost update deterministically, without depending on how a single increment statement happens to be interleaved by the scheduler.

## 2. Distinguishing Data Races and Race Conditions

These two terms are related but not entirely synonymous:

- **Data race** generally refers to a situation where multiple threads access the same memory location concurrently, at least one access is a write, and there is no proper synchronization according to the language or platform memory model.
- **Race condition** is a logic bug where the outcome depends on the order or timing of concurrent events. It can occur even when each individual access is valid.

For example, two threads incrementing a variable concurrently can cause a lost update. Another example is thread A checking a balance and preparing to debit funds, while thread B also checks the same balance and executes another transaction. If the check and update are not protected as an atomic unit, the program can violate business invariants.

A single read or write may be atomic on a given platform, but a **read → compute → write** sequence does not automatically become atomic. Synchronization must protect the entire *critical section* that modifies data invariants.

## 3. Experiment 1: Reproducing a Lost Update with a Shared Counter

Suppose two threads each increment `counter` once. The expected result is 2. However, the increment can be broken down into three steps:

1. Read the current value.
2. Add 1.
3. Write the new value.

If both threads read 0 before either writes, both compute 1. After both writes, the final value remains 1.

### 3.1. Reproducible code with controlled scheduling

~~~python
import threading

counter = 0
both_have_read = threading.Barrier(2)

def increment_without_lock():
    global counter

    observed = counter       # Step 1: read shared value
    both_have_read.wait()    # Wait until both threads have read
    counter = observed + 1   # Steps 2 and 3: compute and write

threads = [
    threading.Thread(target=increment_without_lock),
    threading.Thread(target=increment_without_lock),
]

for thread in threads:
    thread.start()

for thread in threads:
    thread.join()

print("counter =", counter)
~~~

The expected output of the program is:

~~~text
counter = 1
~~~

Meanwhile, if the two increments were executed as two sequential atomic operations, the result would have to be 2.

This experiment reproduces a lost-update race condition in Python. Do not use it to infer the formal definition of a data race in C/C++: languages have their own memory models, and a data race in C/C++ can result in undefined behavior.

### 3.2. Why is the result 1?

The barrier forces both threads through a synchronization point after reading `counter`. The sequence can be described as:

| Step | Thread A | Thread B | counter |
|---|---|---|---:|
| 1 | Reads 0 | | 0 |
| 2 | Waits at barrier | Reads 0 | 0 |
| 3 | Released | Waits at barrier then released | 0 |
| 4 | Writes 1 | | 1 |
| 5 | | Writes 1 | 1 |

Both threads rely on their local copy `observed = 0`. The second write overwrites the result of the first write. This is a **lost update**.

The barrier only controls timing; it does not protect `counter` against competing updates. A synchronization mechanism must protect the read-compute-write section itself.

## 4. Fixing Lost Updates with a Mutex

A mutex (*mutual exclusion lock*) guarantees that only one thread at a time enters the code section protected by that same mutex.

~~~python
import threading

counter = 0
counter_lock = threading.Lock()

def increment_safely():
    global counter
    with counter_lock:
        counter += 1

threads = [
    threading.Thread(target=increment_safely)
    for _ in range(2)
]

for thread in threads:
    thread.start()

for thread in threads:
    thread.join()

print("counter =", counter)
assert counter == 2
~~~

The output must be:

~~~text
counter = 2
~~~

`with counter_lock` ensures the lock is released even if the block exits via an exception. Every thread reading or writing `counter` under this protocol must use the same lock; if one thread bypasses the lock, protection is no longer complete.

### 4.1. Choosing critical section scope

A lock must cover the entire operation that modifies invariants. For a counter, the critical section is just a single increment and is short. For an account transaction, the critical section must cover both checking preconditions and updating all related balances.

Avoid holding a lock while:

- Waiting for input or user interaction.
- Performing network I/O with unbounded duration.
- Calling external callbacks or functions without knowing whether they acquire other locks.
- Performing long computations that do not need access to protected data.

The longer a lock is held, the longer other threads must wait. However, shortening a critical section by moving operations that need protection outside the lock can break atomicity. Clearly identify which data must remain consistent within the same transaction.

## 5. Other Synchronization Options

A mutex is not the only tool. Each primitive fits a specific coordination pattern:

| Mechanism | Primary purpose | Example |
|---|---|---|
| Mutex/Lock | Protects a critical section; only one thread holds the lock | Updating a counter or data structure |
| Semaphore | Limits how many threads can use a finite pool of resources | At most 4 tasks using a connection pool |
| Condition variable | Lets a thread sleep until a state condition may hold | Consumer waiting for a queue to have data |
| Atomic operation | Updates a single value atomically | Incrementing a statistics counter |
| Read-write lock | Allows multiple readers or a single writer | Structure read frequently, written rarely |
| Barrier | Synchronizes multiple threads at a point | Start next step only when all workers finish current step |

A condition variable usually must be used alongside a mutex. A waiting thread must check the condition in a loop because of *spurious wakeups* or because the condition may have changed before it reacquires the mutex:

~~~python
with condition:
    while not work_available:
        condition.wait()
    item = queue.pop()
~~~

Do not call `wait()` once and assume the condition is already true. Upon waking, the thread must reacquire the mutex and recheck the state.

Atomic operations are useful for simple updates, but they do not automatically protect an invariant spanning multiple variables. If an operation needs to check balance A and then update both A and B, a single atomic counter alone is insufficient to make the whole transaction atomic.

## 6. What Is a Deadlock?

A **deadlock** occurs when a group of threads or processes wait for one another in a cycle, leaving none able to proceed.

For example:

- Thread A holds lock L1 and waits for L2.
- Thread B holds lock L2 and waits for L1.
- A cannot acquire L2 until B releases L2.
- B cannot acquire L1 until A releases L1.

Neither thread can reach the code that releases its lock. Both threads are stuck indefinitely unless there is a timeout, task cancellation, or external recovery mechanism.

### 6.1. Four Coffman conditions

Deadlock can occur when four conditions hold simultaneously:

1. **Mutual exclusion:** at least one resource can be used by only one thread at a time.
2. **Hold and wait:** a thread holding at least one resource continues waiting for another resource.
3. **No preemption:** resources cannot be forcibly taken away from a thread under normal mechanisms.
4. **Circular wait:** a cycle exists where thread A waits for B, B waits for C, ..., and one thread in the cycle waits for A.

If a design eliminates at least one of these necessary conditions, deadlock under that model cannot happen. In applications, common approaches are enforcing a consistent lock ordering, avoiding holding locks while waiting for I/O, or using transactions with timeouts and proper rollback.

## 7. Experiment 2: Creating a Wait Cycle with Two Locks

We create two locks, `lock_a` and `lock_b`. Thread A acquires lock A first and then wants lock B. Thread B acquires lock B first and then wants lock A.

So the experiment does not hang forever, each thread uses `acquire(timeout=...)`. The timeout allows threads to exit and release locks. It lets us observe both threads failing to acquire the second lock.

~~~python
import threading

lock_a = threading.Lock()
lock_b = threading.Lock()
both_hold_first_lock = threading.Barrier(2)

def worker(name, first_lock, second_lock):
    first_lock.acquire()
    try:
        print(name, "acquired first lock")
        both_hold_first_lock.wait()

        acquired = second_lock.acquire(timeout=1.0)
        if not acquired:
            print(name, "failed to acquire second lock before timeout")
            return

        try:
            print(name, "acquired both locks")
        finally:
            second_lock.release()
    finally:
        first_lock.release()

thread_a = threading.Thread(
    target=worker, args=("A", lock_a, lock_b)
)
thread_b = threading.Thread(
    target=worker, args=("B", lock_b, lock_a)
)

thread_a.start()
thread_b.start()
thread_a.join()
thread_b.join()
~~~

The barrier ensures A holds `lock_a` and B holds `lock_b` before either attempts to acquire the other lock. Each thread then waits for the lock held by the other. The timeout breaks the infinite wait, and the `finally` block releases the first lock.

This is a **time-bounded simulation of a wait cycle**. If both `acquire(timeout=1.0)` calls are replaced with unbounded `acquire()`, the two threads can truly deadlock and `join()` will never return. Do not run the unbounded variant inside a test process you need to keep using.

### 7.1. Wait-for graph

The cycle can be represented with a wait-for graph:

    Thread A ── waits for lock B ──> Thread B
       ^                                |
       |                                |
       └──── waits for lock A ──────────┘

In a wait-for graph, an edge A → B means A is waiting for a resource held by B. A cycle in the graph indicates a deadlock when the relevant conditions persist and no mechanism breaks the cycle.

## 8. Fixing Deadlocks with Consistent Lock Ordering

A common way to eliminate circular wait is to require all threads to acquire locks in the same global order.

For example, establish the convention:

    lock_a is always acquired before lock_b

When both threads follow this order, it is impossible for A to hold A and wait for B while B holds B and waits for A.

~~~python
import threading

lock_a = threading.Lock()
lock_b = threading.Lock()

def worker(name):
    with lock_a:
        with lock_b:
            print(name, "using both resources")

threads = [
    threading.Thread(target=worker, args=("A",)),
    threading.Thread(target=worker, args=("B",)),
]

for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
~~~

The two threads may still have to wait for each other, but whichever acquires `lock_a` will be able to acquire `lock_b` after the other finishes. There is no wait cycle caused by inverted lock ordering.

### 8.1. Ordering locks by identifier

In programs with many objects and a varying number of locks, locks can be sorted by a stable identifier before acquisition:

~~~python
def acquire_in_order(*locks):
    ordered = sorted(locks, key=id)
    acquired = []
    try:
        for lock in ordered:
            lock.acquire()
            acquired.append(lock)
        return acquired
    except BaseException:
        for lock in reversed(acquired):
            lock.release()
        raise

def release_in_reverse_order(locks):
    for lock in reversed(locks):
        lock.release()
~~~

The function above illustrates acquiring locks with cleanup if an exception occurs. Calling code must always call `release_in_reverse_order()` in a `finally` block after finishing the protected region. In production code, this operation can be wrapped in a context manager to make it harder to forget releasing locks.

Lock ordering only works if **every code path in the program** obeys the same rule. A single helper function acquiring locks in reverse order can reintroduce a deadlock.

## 9. Approaches to Preventing and Handling Deadlocks

| Approach | Implementation | Trade-offs |
|---|---|---|
| Global lock ordering | Acquire locks in a fixed identifier order | Easy to verify, but requires designing an order for all resources |
| Reduce simultaneous locks | Split operations, avoid nested locking when possible | May require redesigning data or transactions |
| Do not hold locks across I/O | Copy needed data and release locks before waiting | Must ensure data remains valid upon reacquisition |
| Timeout on lock acquisition | On failure, release held locks and retry or fail | Can increase latency; must avoid synchronized retries |
| Try-lock and rollback | Proceed only if all locks acquired; otherwise release acquired ones | More complex rollback logic |
| Cycle detection | Track wait-for graph or lock ownership | Overhead and requires recovery handling |

A timeout alone does not fix every deadlock. If a thread merely reports an error while keeping its other locks held, the cycle may persist. When a lock acquisition fails, release all acquired locks in proper order and return business state to a consistent state.

## 10. Experiment 3: Transferring Money Between Two Accounts

Consider two accounts A and B. Each account has a balance and a protecting lock. Two transactions may run concurrently:

- T1 transfers money from A to B.
- T2 transfers money from B to A.

A transaction must preserve the invariant:

    Total balance after transaction = Total balance before transaction

while also forbidding negative balances if overdraft is not permitted by business rules.

### 10.1. Broken version: unlocked updates

If two transactions both read balances, check conditions, and write back without synchronization, both may act on stale state. This can cause lost updates or invariant violations.

Pseudocode:

~~~text
transfer(source, destination, amount):
    if source.balance >= amount:
        source.balance = source.balance - amount
        destination.balance = destination.balance + amount
~~~

The issue lies not only in the two assignments. Both the balance check and the two updates must be treated as a single atomic operation with respect to competing transactions.

### 10.2. Deadlock-prone version: locking in parameter order

An incomplete fix is to lock the source account first and then the destination account:

~~~text
transfer(source, destination, amount):
    lock(source)
    lock(destination)
    check and update
    unlock(destination)
    unlock(source)
~~~

If T1 transfers A → B and T2 transfers B → A, T1 can hold A's lock waiting for B while T2 holds B's lock waiting for A. This is the wait cycle from the previous experiment.

### 10.3. Safer version: checking and updating under consistent lock ordering

Each account has a unique identifier. Every transaction acquires the two locks in identifier order, regardless of which account is the source or destination.

~~~python
from dataclasses import dataclass, field
import threading

@dataclass
class Account:
    account_id: str
    balance: int
    lock: threading.Lock = field(default_factory=threading.Lock)

def transfer(source, destination, amount):
    if amount <= 0:
        raise ValueError("amount must be greater than 0")
    if source is destination:
        return True

    first, second = sorted(
        (source, destination),
        key=lambda account: account.account_id
    )

    with first.lock:
        with second.lock:
            if source.balance < amount:
                return False

            source.balance -= amount
            destination.balance += amount
            return True
~~~

For any given pair of accounts, every transaction acquires locks in the exact same order. Both the balance check and the updates to both accounts reside inside the same protected region.

Additional conditions of the example:

- `account_id` must be unique and immutable over the account's lifetime.
- All reads/writes of balances that can affect invariants must follow the same locking protocol.
- When reading both balances simultaneously to verify the total, both locks must also be acquired in the same order.
- The example uses integers to avoid floating-point representation errors; real monetary systems require currency unit rules and proper transaction persistence.
- The sample code handles synchronization in memory within a single process; real banking systems require durable transactions, logging, process-crash handling, and storage-layer consistency guarantees.

## 11. Checking Invariants After Running Many Transactions

After running concurrent transactions, do not inspect just a single balance. Check the invariants:

- Total balance remains unchanged if there are no external deposits/withdrawals.
- No account has a negative balance if negative balances are disallowed.
- Each successful transaction decreases the source by the exact amount and increases the destination by the same amount.
- No transaction is partially applied.

Example check after all threads finish:

~~~python
first, second = sorted(
    (account_a, account_b),
    key=lambda account: account.account_id
)

# Capture initial_total before launching workers, using the same lock order.
with first.lock:
    with second.lock:
        initial_total = account_a.balance + account_b.balance

# Launch workers, wait for all to complete with join(), then check:
with first.lock:
    with second.lock:
        final_total = account_a.balance + account_b.balance
        assert final_total == initial_total
        assert account_a.balance >= 0
        assert account_b.balance >= 0
~~~

This check assumes no independent deposits/withdrawals run concurrently. Capturing `initial_total` and reading `final_total` use the same lock order as `transfer` so they do not introduce an inverted lock path. If independent deposits/withdrawals exist, include them in the same synchronization model or adjust the checked invariant.

## 12. Performance Impact of Synchronization

Synchronization protects correctness but comes with a cost. When one thread holds a mutex, other threads wanting to enter the critical section must wait. When many threads contend for one lock, the system can spend time on:

- Context switching between running threads and waiting threads.
- Waking threads after the lock is released.
- Cache line contention on the lock state.
- Queueing time waiting on the lock.
- Overhead of managing and checking synchronization state.

A single global lock around every operation can nearly serialize a program even on a multi-core machine. Conversely, splitting into too many fine-grained locks increases complexity, management overhead, and deadlock risk.

### 12.1. Coarse-grained vs. fine-grained locking

| Design | Characteristics | Pros | Cons |
|---|---|---|---|
| Coarse-grained lock | One lock protects a large data region | Simple, few nested locks | Many independent operations must wait for one another |
| Fine-grained locks | Multiple locks protect small objects or regions | Increases parallelism potential | Harder to design lock ordering and verify invariants |

For example, a data table protected by a single mutex is easy to implement. If the table has many independent buckets, per-bucket locks allow two threads to update different buckets concurrently. However, moving an item from one bucket to another must acquire both locks in a consistent order.

### 12.2. Amdahl's Law and speedup limits

If a portion of work must be serialized, adding cores cannot speed it up indefinitely. According to Amdahl's Law, if the non-parallelizable fraction of work is \(f\) and there are \(N\) cores, ideal speedup is bounded by:

\[
S(N) \leq \frac{1}{f + \frac{1-f}{N}}
\]

Locks can increase the fraction of work that must be serialized. As thread count increases, lock wait time can grow faster than the benefit from additional cores.

## 13. How to Measure Synchronization Impact?

A useful measurement compares designs on identical data, identical work volume, and nearly equivalent runtime conditions.

### Metrics to observe

- **Throughput:** operations completed per second.
- **Latency:** time to complete an operation; inspect p50, p95, and p99 rather than average alone.
- **Lock wait time:** total time or distribution of time spent waiting for locks.
- **CPU utilization:** level of CPU usage.
- **Context switches:** number of context switches.
- **Error/invariant violations:** number of data errors or failed transactions.

### Measurement procedure

1. Choose a representative workload, such as 100,000 counter updates or transfers across a set of accounts.
2. Run a single thread to obtain a baseline.
3. Run multiple threads with a single global lock.
4. Run multiple threads with per-object or per-bucket locks if invariants permit.
5. Repeat each configuration multiple times with a warm-up phase and record latency percentiles.
6. Verify invariants after every run; do not accept a faster benchmark if the data is wrong.
7. Increase thread count gradually to find where throughput plateaus or starts declining.

Do not compare two runs with different workloads or rely on a single run. With Python on CPython where the GIL exists, CPU-bound workloads may not utilize multiple cores like native programs; when measuring true multi-core scaling, account for language, runtime, and execution setup.

### Sample results recording table

| Thread count | Synchronization style | Throughput (ops/s) | p95 latency | Lock wait | Data check |
|---:|---|---:|---:|---:|---|
| 1 | Uncontended | Record measurement | Record measurement | Negligible | PASS/FAIL |
| 2 | Single global mutex | Record measurement | Record measurement | Record measurement | PASS/FAIL |
| 4 | Single global mutex | Record measurement | Record measurement | Record measurement | PASS/FAIL |
| 8 | Single global mutex | Record measurement | Record measurement | Record measurement | PASS/FAIL |
| 8 | Per-object locks | Record measurement | Record measurement | Record measurement | PASS/FAIL |

This is a template table for recording actual measurements, not pre-run benchmark results. The goal is to observe the relationship between concurrency level, wait time, and correctness.

## 14. Related Issues: Starvation, Livelock, and Priority Inversion

Not every situation where threads fail to make progress is a deadlock.

- **Starvation:** a thread is repeatedly denied resources or CPU time because other threads are always prioritized.
- **Livelock:** threads remain active and react to one another, continuously changing state without completing work. For example, two threads both yield a lock, retry, and yield again in a repeating pattern.
- **Priority inversion:** a high-priority thread waits on a lock held by a low-priority thread, while a medium-priority thread preempts the CPU, preventing the low-priority thread from running fast enough to release the lock.

Ways to mitigate risks:

- Use appropriate lock policies or fair queues when fairness is required.
- Add randomized backoff or arbitration rules to avoid livelock.
- Keep critical sections short and avoid I/O while holding locks.
- Use priority inheritance or priority ceiling if supported by the OS and mutex, especially in real-time systems.
- Monitor lock wait times and stalled threads.

Not every mutex guarantees FIFO or strict fairness. Check the contract of the primitive and operating system in use.

## 15. Diagnosing a Hung Program

When an application stops responding, identify which threads are running, which are waiting on locks, and which own which locks.

Diagnostic workflow:

1. Collect thread dumps or stack traces of all threads.
2. Locate threads waiting on mutexes, condition variables, semaphores, or I/O.
3. Identify the owner of each lock if supported by tooling.
4. Draw a wait-for graph to locate wait cycles.
5. Inspect lock acquisition order across all relevant call paths.
6. Check whether any thread holds a lock while waiting on I/O or invoking callbacks.
7. After fixing, re-run the concurrent workload and verify both invariants and latency.

A thread dump at a single instant may not be enough to conclude. If state changes rapidly, take multiple snapshots or trace lock events to reconstruct the sequence of occurrences.

## 16. Integrated Practice Lab

Perform the following steps on an account management or inventory management program:

### Part A — Creating a race condition

1. Create an inventory variable initialized to 100.
2. Launch two workers that both read inventory, wait at a barrier, and write the new quantity based on the read value.
3. Have both workers subtract 10.
4. Compare the final result with the expected result of 80.
5. Explain why two updates may be recorded only once.

### Part B — Adding a mutex

1. Protect reading, checking inventory, and updating with a mutex.
2. Re-run multiple times with increasing worker counts.
3. Verify inventory is non-negative and total quantity deducted matches the number of successful transactions.
4. Explain why the lock must cover both the check and the update.

### Part C — Creating a deadlock

1. Create two resources R1 and R2, each with its own lock.
2. Worker A acquires R1 then requests R2.
3. Worker B acquires R2 then requests R1.
4. Use a barrier so both workers hold their first lock before requesting the second.
5. Use a timeout to observe the waiting and ensure the experiment terminates.
6. Draw the wait-for graph and point out the circular wait condition.

### Part D — Fixing and comparing

1. Standardize the lock acquisition order to R1 before R2.
2. Re-run the same workload.
3. Record throughput, p95 latency, and lock wait time.
4. Compare a single global lock approach against per-resource locks.
5. Re-verify all invariants after every run.

### Deliverables

- Source code of the racy version and the fixed version.
- Code or description of the deadlock experiment with timeout.
- Wait-for graph of the deadlock scenario.
- Measurement table for the synchronization configurations.
- Explanation of lock choices and protected invariants.

## 17. Common Misconceptions

- **The GIL does not replace business synchronization.** A read-compute-write sequence still requires protection if multiple threads can interleave.
- **One passing run does not prove the absence of a race.** Bugs depend on execution schedules and may surface only under load or on another platform.
- **A barrier is not a mutex.** A barrier synchronizes when threads meet; it does not automatically protect data after the synchronization point.
- **A lock protects only threads that follow the locking protocol.** An unlocked thread accessing the same data can break guarantees.
- **Timeouts do not automatically resolve deadlocks if held locks are not released.** Recovery must return resources and business state to a consistent state.
- **Adding more fine-grained locks is not always faster.** It can increase parallelism but also adds overhead and deadlock risk.
- **An atomic counter does not replace multi-variable transactions.** Invariants spanning multiple objects require synchronization at the appropriate scope.
- **High throughput is not sufficient to declare a design good.** Latency, data errors, starvation, and recoverability must also be checked.

## 18. Self-Check

1. Why can incrementing a counter be decomposed into read, compute, and write?
2. What does the barrier in the lost-update experiment guarantee, and what does it not guarantee?
3. How does a mutex fix a lost update?
4. Distinguish a data race from a race condition.
5. What are the four Coffman conditions for deadlock?
6. Why can two threads acquiring two locks in opposite orders create a circular wait?
7. Which deadlock condition does consistent lock ordering eliminate?
8. Why must a money transfer transaction protect both the balance check and the update of both accounts?
9. When is a semaphore, condition variable, or atomic operation more suitable than a mutex?
10. What are the trade-offs between coarse-grained and fine-grained locking?
11. Why must p95/p99 latency and lock wait be measured alongside throughput?
12. How do starvation, livelock, and priority inversion differ from deadlock?

Upon completing this lab, the learner can deliberately reproduce and explain lost updates, identify wait cycles, fix bugs using mutexes and consistent lock ordering, verify multi-resource transaction invariants, and evaluate synchronization costs with data rather than guesswork.
