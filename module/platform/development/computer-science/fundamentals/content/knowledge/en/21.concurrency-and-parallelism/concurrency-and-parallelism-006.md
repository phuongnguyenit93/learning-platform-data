# Semaphores, Condition Variables, and Progress Coordination

Suppose a learning platform must grade thousands of submissions. There are **eight connections** to a grading service, a queue holding unprocessed submissions, and multiple active workers. Three questions arise immediately:

1. How do we prevent more than eight workers from concurrently using the connection-limited service?
2. How should workers with no pending work **wait**, rather than spinning on the queue and burning CPU?
3. When new work arrives, when the system shuts down, or when a worker fails, how do waiting workers still get a chance to **make progress**?

**Semaphores** address a class of problems involving resource-usage permits or available counts. **Condition variables** let tasks wait for **a predicate over shared state**, coordinating with a mutex so state changes are never missed. Both support progress coordination, yet neither guarantees on its own that a system is free from deadlocks, starvation, or always finishes its work.

This is the lesson **"Semaphores, Condition Variables, and Progress Coordination,"** in the **Concurrency and Parallelism** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. We connect synchronization primitives with state models, invariants, wait graphs, queue algorithms, operating systems, networking, databases, and practical Python examples. The goal is not merely knowing `acquire()`, `release()`, `wait()`, and `notify()`, but understanding **why a coordination pattern is correct**, **what can stall it**, and **how to verify it**.

## 1. Foundations: Concurrency, Parallelism, and Shared State

### 1.1. Concurrency Does Not Equal Parallelism

**Concurrency** means multiple activities have overlapping lifecycles and can interleave. **Parallelism** means multiple operations genuinely execute at the same instant, such as on separate CPU cores.

~~~text
One core, two concurrent tasks:
Time ->
Task A: [A1]    [A2]      [A3]
Task B:     [B1]     [B2]

Two cores, two parallel tasks:
Core 1:  [A1][A2][A3]
Core 2:  [B1][B2][B3]
~~~

A program using semaphores and conditions can still run on one core. **Synchronization is needed because activities can interleave and affect shared state**, not solely because they run on two cores.

### 1.2. Shared Data and Race Conditions

Given a counter initialized to 0, two threads both run read–increment–write:

~~~text
A reads count=0
B reads count=0
A computes 1, writes count=1
B computes 1, writes count=1
~~~

After two increments, the result is still 1. This is a **lost update**, a race condition caused by operations not being coordinated as an atomic unit.

A **mutex** stops threads obeying the same lock from entering the update region simultaneously. Yet when a task must **wait for a condition** like "queue has data" or "free slot available," holding the mutex while waiting passively is insufficient: it can block the very thread needed to change state and satisfy that condition.

### 1.3. State and Progress Conditions

Model a bounded queue of size C:

\[
0\leq q\leq C,
\]

with q as current item count.

- Producers may insert only when \(q<C\).
- Consumers may remove only when \(q>0\).
- When \(q=C\), producers may have to wait for consumers.
- When \(q=0\), consumers may have to wait for producers.

The two conditions \(q<C\) and \(q>0\) are **predicates over state**, not notifications themselves. Signaling/notifying merely gives waiting tasks **an opportunity to recheck the predicate**.

### 1.4. Safety and Liveness

A concurrent design normally checks two property classes:

**Safety:** Prohibited things **never happen**. Examples:

- Never borrow more than eight connections concurrently.
- Never dequeue from an empty queue.
- Never overwrite data without synchronization.
- Never release more semaphore permits than owned per contract.

**Liveness:** Desired outcomes **eventually have a chance to happen**, under appropriate assumptions. Examples:

- When producers add work and the scheduler runs consumers, consumers pick up work.
- Workers do not wait forever after system shutdown.
- Tasks do not get trapped in circular wait cycles.

Having safety right does not guarantee liveness. You could write a program that **never reads an empty queue** simply because consumers sleep forever. It preserves one safety invariant while **serving zero work**.

### 1.5. Four Questions for Any Synchronization Primitive

1. **What quantity is protected?** A variable, a queue, a pool of connections, or a condition?
2. **Who may mutate it?** Which threads/processes update state?
3. **Who waits, and for what?** Waiting for a lock, permit, predicate, event, or I/O result?
4. **What wakes them and enables progress?** Release, notify, timeout, cancellation, shutdown, or new data?

If these are unanswered, adding semaphores or conditions usually makes the program harder to understand.

## 2. What Is a Semaphore?

A **counting semaphore** maintains a logical count representing available permits per protocol. Its two core operations are often called **wait/P/down/acquire** and **signal/V/up/release**.

### 2.1. The Permit Model

Suppose a semaphore starts with 3 permits:

~~~text
Initially: available = 3

Worker A acquires -> available = 2
Worker B acquires -> available = 1
Worker C acquires -> available = 0

Worker D acquires -> must wait / fails immediately

Worker B releases -> permit returned; D can proceed
~~~

A valid protocol ensures checking and decrementing permits **are synchronized**. If two threads both see `available=1` and decrement via non-atomic read–write, both might believe they claimed the last permit. Real semaphore primitives handle this atomically.

### 2.2. Simple Model Definition

Letting S be available permits, an idealized model keeps:

\[
S\geq 0.
\]

- **acquire:** if S>0, decrement S by one and proceed; if S=0, wait per policy.
- **release:** return a permit or allow an eligible waiter to proceed per implementation protocol.

In some classic definitions, internal counts may go negative to encode waiter counts; the \(S\geq0\) model here describes **API-level available permits**, not internal storage of every implementation.

Not every semaphore enforces an automatic upper bound: an **unbounded counting semaphore** can let repeated releases grow the count per API. When a semaphore represents finite physical resources, enforce ownership and permit limits.

### 2.3. Counting Semaphores vs. Binary Semaphores

- **Counting semaphore:** holds multiple permits, e.g., at most 8 active connections.
- **Binary semaphore:** models one slot (0/1), usable for certain synchronization or signaling patterns.

A binary semaphore can resemble a mutex when limiting to one task, yet **should not be treated as fully equivalent**. Mutexes often have **lock ownership** restricting release to the owning thread and may support OS features like priority inheritance. Some semaphore APIs allow one task to release a permit to wake another task that did not perform the original acquire.

### 2.4. Semaphores Bounding Resources

In Python:

~~~python
import threading


capacity = threading.BoundedSemaphore(value=3)


def use_limited_service(operation):
    with capacity:
        return operation()
~~~

If many threads call `use_limited_service`, the semaphore bounds **concurrent threads inside that scope** to at most three, assuming every path using the resource obeys the same semaphore.

`operation()` is supplied by the caller; it may do I/O, compute, or run other code. **Semaphores do not bound runtime**, set network timeouts, or make `operation` thread-safe among up to three concurrent callers.

### 2.5. `BoundedSemaphore` and Over-Release Errors

Python's `threading.BoundedSemaphore` checks permit count on release to catch certain cases of releasing beyond the initial value.

~~~python
import threading


sem = threading.BoundedSemaphore(1)
assert sem.acquire(blocking=False)

sem.release()

# Calling sem.release() again would be a bug:
# Can raise ValueError for exceeding initial value.
~~~

The example avoids running the second release. Even if a plain semaphore permits it, **never release arbitrarily** when the semaphore represents finite usage rights.

### 2.6. Semaphores Do Not Store Queue Data

A semaphore can signal "one slot / one job exists," yet does not store **what the job is**, protect a list from concurrent mutation, or guarantee each release maps cleanly to one element.

Semaphore-based queues typically require **a separate data structure** plus synchronization guarding it. If permit count and queue element count drift apart due to errors or cancellation, a consumer can wake with no data to take.

## 3. Acquire, Release, Timeouts, and Ownership

### 3.1. Blocking vs. Nonblocking Acquire

~~~python
import threading


sem = threading.Semaphore(1)

first = sem.acquire(blocking=False)
assert first

second = sem.acquire(blocking=False)
assert second is False

sem.release()
~~~

- The first call sees a permit and succeeds.
- The second sees none and, being nonblocking, returns `False`.
- Only **one** acquire succeeded, so only **one** release matches it.

### 3.2. Acquire with Timeout

~~~python
import threading


def run_with_slot(sem, task) -> bool:
    acquired = sem.acquire(timeout=0.5)
    if not acquired:
        return False

    try:
        task()
        return True
    finally:
        sem.release()
~~~

Here, timeout caps **time spent waiting for a permit**, not `task()`'s execution duration. If `task()` takes 30 seconds, the permit is held for 30 seconds.

When `acquire` returns `False`, code **does not call `release`**. When `task()` errors, `finally` returns the permit before propagating the exception.

### 3.3. Bounding Permit Hold Time

If an **end-to-end business deadline** is needed, also enforce timeouts or cancellation on the operation inside. You cannot write `acquire(timeout=0.5)` and conclude total execution finishes under 0.5 seconds.

Moreover, cancelling a remote operation does not prove the remote side produced no side effect. Payment timeouts require idempotency and reconciliation, not merely releasing a semaphore.

### 3.4. Do Not Hold Permits Longer Than Their Purpose

Inefficient example:

~~~python
with db_semaphore:
    rows = read_rows_from_db()
    slow_transform_rows(rows)
    call_other_http_service(rows)
~~~

If the semaphore limits **concurrent DB queries** and transforming/calling HTTP need not share that quota, holding the permit across the latter two cuts throughput.

Narrowing scope when the contract permits:

~~~python
with db_semaphore:
    rows = read_rows_from_db()

processed = slow_transform_rows(rows)
call_other_http_service(processed)
~~~

**Warning:** If this is a transaction needing a consistent snapshot or a lock protecting state, do not shrink scope just for speed and break business correctness. Distinguish **permit quotas** from **data locks/transactions**.

### 3.5. Permits Do Not Map to Specific Objects Automatically

A semaphore counting "at most N concurrent operations" does not bind each permit to a specific connection. It does not hand out connection #1, #2, or #3. For a real pool, pair it with an object-management structure and borrow/return rules.

A common bug is acquiring a semaphore successfully while grabbing an object from the pool via an unsynchronized path, racing or handing out the same connection twice. **Quotas and object ownership are separate responsibilities.**

## 4. Mutex vs. Semaphore: Practical Comparison

| Aspect | Mutex/Lock | Counting semaphore |
| --- | --- | --- |
| Core idea | Allow one task into a critical section per lock | Grant up to N permits to tasks |
| Typical concurrency limit | 1 | 0 to N as configured |
| Protecting read–modify–write | Fits when all tasks obey lock | Only fits exclusive protection if modeled as 1 permit with strict protocol |
| Bounding connection usage | Often too strict | Usually fits |
| Representing "work available" | Not directly | Yes, via signaling protocol |
| Cross-thread release rights | Depends on lock/API type | Depends on API; often used to signal across tasks |
| Guarantees FIFO/fairness? | Not by default | Not by default |
| Protects queue structure? | If enclosing every access | No, unless paired with specific coordination |
| Prevents deadlocks automatically? | No | No |

**Pick primitives based on invariants**, not myths like "mutexes are slower than semaphores" or "semaphores are newer than locks." An N=1 semaphore often still lacks ownership guarantees provided by dedicated mutexes.

## 5. What Is a Condition Variable?

A **condition variable** lets a thread wait until **a predicate over shared state** becomes true. It is normally paired with a **mutex**. Crucially, **a condition variable is not the condition itself** and stores no business value to test.

For example, a consumer may take items only when the queue is non-empty:

\[
P(queue)\equiv |queue|>0.
\]

Producers append an item, then notify waiting consumers. A waking consumer must **recheck** P while holding the mutex.

### 5.1. Three Distinct Components

1. **Shared state:** queue holding items, remaining slots, shutdown flag.
2. **Mutex:** guards reading/writing state and predicates.
3. **Condition variable:** supports `wait` and `notify` tied to protected state changes.

~~~text
                   Mutex protects
        +--------------------------------+
        | queue = [...]                  |
        | closed = false                 |
        | predicate: queue has items?    |
        +--------------------------------+
                 ^              |
                 |              | state changes
               check            v
             predicate     notify condition
                 ^              |
                 |              v
             waiter wakes, acquires mutex,
             rechecks predicate
~~~

Calling `notify()` **without updating state** does not help consumers do work: they wake, see the queue empty, and sleep again.

### 5.2. The Condition Wait Protocol

A `wait` operation in a condition protocol typically:

1. Is called while the thread **holds the associated mutex**.
2. **Atomically releases the mutex and enters wait state** per primitive contract so other threads can update state.
3. Waits for notification, timeout, spurious wakeup, or another API cause.
4. **Re-acquires the mutex before returning**, after which the caller rechecks the predicate.

Atomicity of **releasing the mutex and registering the wait** is vital to avoid a gap between checking the condition and actually sleeping.

### 5.3. Python Example: Simple Condition and Queue

~~~python
import threading


items = []
condition = threading.Condition()


def produce(item):
    with condition:
        items.append(item)
        condition.notify()


def consume():
    with condition:
        condition.wait_for(lambda: len(items) > 0)
        return items.pop(0)
~~~

In Python, a `Condition` wraps an associated lock; if none is passed, it creates and manages one per library rules. `with condition` acquires and releases that lock.

- Producer appends **while holding the lock**, then notifies.
- Consumer uses `wait_for` to test the predicate and wait; once true, it proceeds inside the lock.
- Consumer pops **while still holding the lock**, preventing two consumers from popping the same element.

This minimal queue illustrates the mechanism without shutdown, capacity limits, or timeouts. In practice Python offers **`queue.Queue`** with built-in synchronization.

### 5.4. `wait_for` Does Not Replace Data Contracts

If the predicate is just `len(items)>0`, a consumer might wake when an item arrives yet **not guarantee the item is business-valid**. You may still need type checks, job state checks, or authorization after dequeuing.

Nor is `wait_for` an execution engine: it merely waits on a predicate. Every mutator of related state must coordinate under the matching lock/condition.

### 5.5. Condition vs. Semaphore Comparison

| Question | Semaphore | Condition variable |
| --- | --- | --- |
| Primary abstraction | Count of permits or accumulated signals per protocol | Waiting for a predicate on protected state |
| Retains emitted signals? | Yes, via permit count incremented by release | Notify is usually not stored for future arrivals |
| Protects a queue itself? | No | Paired with the lock protecting the queue |
| Is condition guaranteed true on wake? | Permit held if acquire completed per protocol | No; must recheck predicate |
| When to use? | Capping N operations, resource tokens, job counting with right protocol | Waiting for queue non-empty/non-full, job states, shutdown flags |
| Requires lock on notify? | Different API model | Usually operates under the predicate-protecting lock per condition protocol |
| Guarantees fairness? | Not by default | Not by default |

A semaphore can count available jobs; conditions are more flexible when **multiple predicates** exist, like queue non-empty, space remaining, or shutdown.

## 6. Why Wrap `wait` in a `while` Loop?

### 6.1. The Predicate Can Turn False Before the Thread Resumes

Suppose two consumers C1 and C2 are waiting. Producer adds one item and calls `notify_all`:

~~~text
initial queue = []

C1: waits for non-empty queue
C2: waits for non-empty queue

P: adds item X, notify_all
C1: acquires lock first, pops X
C2: acquires lock next, queue is empty again
~~~

If C2 assumes "notified means an item is reserved for me," it tries to pop an empty queue. C2 must **recheck the condition** and wait again if needed.

### 6.2. Spurious Wakeups

In many condition-variable models, a thread can wake **without a corresponding notify** expected by the programmer. This is called a **spurious wakeup** and is permitted by standard APIs.

Correct pattern:

~~~python
with condition:
    while not predicate():
        condition.wait()

    use_shared_state()
~~~

Error-prone pattern:

~~~python
with condition:
    if not predicate():
        condition.wait()

    # Buggy if assuming condition stays true after wait.
    use_shared_state()
~~~

`wait_for(predicate)` writes this loop conveniently, yet still check the **return value and predicate** properly when timeouts are used.

### 6.3. Mesa vs. Hoare Semantics

In monitor/condition literature, two models are distinguished:

- **Hoare-style monitor:** signaling can transfer execution directly to a waiter under classic monitor rules; the signaled predicate is tightly preserved across handoff.
- **Mesa-style condition:** notify makes a waiter **runnable** without forcing the notifier to yield the lock immediately; other threads can mutate state before the waiter runs.

Practical condition APIs typically follow **recheck the predicate** semantics—a safe rule even without studying monitor history.

Never write "notify hands an item to a waiting thread." It **signals that state may have changed**; taking items still obeys the mutex and actual state.

### 6.4. `notify` One Waiter or `notify_all`?

- **`notify()`** in Python tries to wake one waiter per library protocol and version. Never rely on **strict FIFO order** or named selection.
- **`notify_all()`** wakes all current waiters; they contend for the lock one by one and recheck predicates.

When appending one item to a queue, notifying one consumer usually suffices if only one consumer can take it. When state changes in a way that lets **multiple distinct waiters** proceed, `notify_all` fits.

Still, `notify_all` can cause a **thundering herd**: many threads wake, contend on the lock, and mostly go back to sleep. Choose based on **predicates, distinct conditions, and correctness**, optimizing afterward.

### 6.5. Never Use `notify` Instead of Updating State

Wrong pattern:

~~~python
with condition:
    condition.notify()
    # Forgot to add item; waiter wakes and keeps waiting.
~~~

Notify does not put data into the queue. To signal the queue has an item, **update state and notify under the right lock protocol**.

Clear pattern:

~~~python
with condition:
    items.append(new_item)
    condition.notify()
~~~

Calling `notify` while holding the lock publishes state synchronously. Waiters generally proceed through the protected region only after the producer releases the lock.

## 7. Lost Wakeup: Non-Atomic Check-Then-Sleep Bugs

A **lost wakeup** occurs when a notification fires before the waiter actually enters waiting state, causing it to sleep indefinitely even though the condition is already true.

### 7.1. Broken Scenario

Suppose pseudocode checks the queue outside the lock:

~~~text
C: sees queue empty
C: prepares to sleep

P: adds item X
P: notifies condition; nobody is waiting yet

C: actually starts waiting
C: sleeps even though queue already holds X
~~~

Without further updates, C can wait forever. The bug is not merely "notify came first," but that **checking the predicate and registering the wait were not coordinated atomically with state updates**.

### 7.2. The Correct Protocol Closes the Gap

~~~text
C: acquire mutex
C: check queue empty
C: condition.wait():
       atomically release mutex and register wait
P: acquire mutex
P: add item X
P: notify condition
P: release mutex
C: wakes, acquires mutex
C: rechecks queue, sees X
~~~

Producers cannot slip a change between "consumer checks predicate under lock" and "consumer releases lock/enters wait" in a way that loses the condition, provided all operations follow the same monitor mechanism.

If a producer mutates the queue **outside the mutex**, protocol correctness breaks; calling `notify_all` one extra time cannot patch it.

### 7.3. The Predicate Is Ground Truth; Notification Is Just a Signal

A notification can be missed when nobody is waiting yet. That is **not necessarily a bug**: once state turned true, a consumer arriving later checks the predicate and never needs to sleep.

~~~text
P: acquire lock
P: add item X; notify (no waiters yet)
P: release lock

C: acquire lock
C: check queue -> X is already there
C: skips wait; takes X
~~~

The key point is that **state persists independently of notifications**. You do not need to buffer every condition-variable notification like an event queue.

### 7.4. A Wrong Predicate Can Also Hang Waiters

~~~python
with condition:
    while len(items) == 1:
        condition.wait()
~~~

If the goal was "wait until queue is non-empty," this predicate is wrong: when `items` is empty, the code skips waiting and fails on pop. If the goal was "wait until exactly one item exists," it fails to express that condition properly. State the **continuation condition** clearly, e.g., `while not items` or `wait_for(lambda: bool(items))`.

## 8. Producer–Consumer with Condition Variables

### 8.1. Unbounded Queue: Minimal Model

~~~python
import threading


class WorkQueue:
    def __init__(self):
        self._items = []
        self._condition = threading.Condition()

    def put(self, item):
        with self._condition:
            self._items.append(item)
            self._condition.notify()

    def take(self):
        with self._condition:
            while not self._items:
                self._condition.wait()
            return self._items.pop(0)
~~~

Invariants:

- `_items` is only mutated while holding `_condition`'s lock.
- `take` pops only when the queue is non-empty.
- `put` adds data and notifies of state change.
- `take` releases the lock during `wait`, allowing `put` to enter.

**Limitations:** Queue uses a Python list with `pop(0)`, incurring element-shift overhead and degrading on large queues. No capacity, shutdown, or cancellation exists. In production, `deque` or `queue.Queue` is usually better.

### 8.2. Why Avoid Busy-Waiting?

A poor alternative:

~~~python
while not items:
    pass
item = items.pop(0)
~~~

Problems:
- Can burn CPU unnecessarily.
- Unsynchronized state access.
- Does not stop multiple consumers from popping the same item.
- Offers no visibility guarantees under language/runtime memory models.
- Can starve producers of CPU time in unsuitable configurations.

`Condition.wait` lets threads **wait for changes rather than polling continuously**, while pairing with a mutex to enforce disciplined state checks and updates.

### 8.3. How Queue Data Structures Matter

A queue holding many items needs an underlying structure:

- Python `list` with `pop(0)`: removing head takes O(n) due to shifting.
- `collections.deque` with `popleft()`: typically O(1) head removal.
- Ring buffer: fixed-capacity array using head/tail indices.
- Specialized concurrent queues: dedicated synchronization primitives or lock-free algorithms.

**Condition variables do not choose the data structure**, and queue operation complexity does not magically become O(1) just because a lock wraps it.

## 9. Bounded Buffer: Coordinating Producers and Consumers with Finite Capacity

Suppose a queue holds at most C=4 jobs. Alongside "consumers cannot take when empty," we add "producers cannot insert when full."

\[
0\leq q\leq C.
\]

Two predicates:

\[
canTake\iff q>0,\qquad
canPut\iff q<C.
\]

Producers need a way to wait on **canPut**, consumers on **canTake**, and both must coordinate when state changes.

### 9.1. Two Condition Variables, One Mutex

A common structure uses:

- One mutex guarding the queue and related fields.
- Condition **not_empty** for consumers.
- Condition **not_full** for producers.

Both conditions share **one lock** so all predicates evaluate consistently.

~~~text
                 Shared state under mutex
        +----------------------------------+
        | queue, capacity, closed          |
        +----------------------------------+
                    /           \
                   /             \
            not_empty          not_full
         consumers wait     producers wait
         for item           for free slot
~~~

Note that condition variable names merely describe **the meaning assigned by the programmer**. They do not measure queue length themselves.

### 9.2. Python Implementation with `deque`

~~~python
import threading
from collections import deque


class BoundedWorkQueue:
    def __init__(self, capacity: int):
        if capacity <= 0:
            raise ValueError("capacity must be positive")

        self._capacity = capacity
        self._items = deque()
        self._closed = False
        self._mutex = threading.Lock()
        self._not_empty = threading.Condition(self._mutex)
        self._not_full = threading.Condition(self._mutex)

    def put(self, item) -> None:
        with self._not_full:
            while len(self._items) >= self._capacity and not self._closed:
                self._not_full.wait()

            if self._closed:
                raise RuntimeError("queue is closed")

            self._items.append(item)
            self._not_empty.notify()

    def take(self):
        with self._not_empty:
            while not self._items and not self._closed:
                self._not_empty.wait()

            if not self._items:
                raise EOFError("queue is closed and empty")

            item = self._items.popleft()
            self._not_full.notify()
            return item

    def close(self) -> None:
        with self._mutex:
            self._closed = True
            self._not_empty.notify_all()
            self._not_full.notify_all()
~~~

### 9.3. Tracing Each Path

**put:**
1. Acquire mutex via `_not_full`.
2. While queue is full and not closed, wait. `wait` releases mutex while sleeping.
3. After each wakeup, recheck both capacity and closed flag.
4. If closed, reject write; otherwise append item.
5. Notify one consumer waiting on `_not_empty`.

**take:**
1. Acquire mutex via `_not_empty`.
2. While queue is empty and not closed, wait.
3. If queue is empty after closing, raise `EOFError` per contract.
4. If items remain, pop one and notify a producer waiting on `_not_full`.

**close:**
1. Mark closed under mutex.
2. Notify all waiters on both conditions.
3. Leave remaining items intact so consumers drain them before receiving EOF.

### 9.4. Why Do Both Conditions Share the Same Lock?

Because `_capacity`, `_items`, and `_closed` form one unified logical state. Using two independent locks without coordination allows updates not seen atomically or races between checking and modifying the queue.

For instance, a producer adding an item and a consumer taking one must obey **the same invariant on q**. One mutex covering shared state serializes transitions appropriately.

### 9.5. Why Must `close` Call `notify_all`?

When empty, multiple consumers may wait on `_not_empty`. When full, multiple producers may wait on `_not_full`. On close:

- Consumers must wake to realize **no new data will arrive** once remaining items drain.
- Producers must wake to realize **puts are no longer allowed**.

Setting `_closed=True` while forgetting to notify can leave waiters **never rechecking `_closed`** if nothing else pokes them. That is a **liveness** bug even when state is right.

### 9.6. Usage Example with Termination

~~~python
queue = BoundedWorkQueue(capacity=2)

queue.put("job-A")
queue.put("job-B")

assert queue.take() == "job-A"

queue.close()

assert queue.take() == "job-B"

try:
    queue.take()
except EOFError:
    pass
else:
    raise AssertionError("Must signal end once drained")

try:
    queue.put("job-C")
except RuntimeError:
    pass
else:
    raise AssertionError("Must not put after close")
~~~

This example runs in one thread so it does not test concurrent schedules, yet illustrates the **close and drain contract**. Concurrent tests must run independent producers and consumers with deadlines and verify no lost/duplicate items.

### 9.7. Limitations of This Pattern

- No timeouts for `put`/`take`.
- No job prioritization.
- No durability across crashes.
- No completion acknowledgment; `take` only means **removed from queue**.
- A consumer crashing after taking a job loses it without a retry protocol.
- No handling if a producer starts `put` concurrently with `shutdown` outside the specific protocol.

If **at-least-once delivery** is required, add persistent storage, ack/requeue, and job identifiers. Conditions only coordinate threads in memory; they do not make a transactional queue.

## 10. Bounded Buffer with Semaphores: Classic Model

Another model uses three primitives:

- **empty_slots:** counting semaphore initialized to C, counting free slots.
- **filled_slots:** counting semaphore initialized to 0, counting occupied slots ready to take.
- **mutex:** guards the buffer data structure during enqueue/dequeue.

### 10.1. Pseudocode

~~~text
Initialize:
    empty_slots  = Semaphore(C)
    filled_slots = Semaphore(0)
    mutex        = Mutex()
    buffer       = empty queue

PRODUCER(item):
    acquire(empty_slots)
    acquire(mutex)
    enqueue(buffer, item)
    release(mutex)
    release(filled_slots)

CONSUMER():
    acquire(filled_slots)
    acquire(mutex)
    item = dequeue(buffer)
    release(mutex)
    release(empty_slots)
    return item
~~~

This is **classic happy-path pseudocode**, assuming no exceptions/cancellations between steps and queue ops under `mutex` obeying the contract.

### 10.2. Permit Conservation Invariant

When no task sits mid-way between acquire and release:

\[
empty\_slots+filled\_slots=C.
\]

However, **while tasks are running between acquire and release**, that simple equation need not hold because a permit was acquired without yet turning into a permit on the other semaphore.

To analyze intermediate states accurately, include:

- Free slots **reserved** by producers.
- Items enqueued whose `filled_slots` signal has not yet been released.
- Items **claimed** by consumers not yet dequeued.
- Slots freed without yet calling `release(empty_slots)`.

Therefore, do not assert at every instant that the two semaphores sum to C while ignoring **in-flight permits**.

### 10.3. Why Acquire `empty` Before `mutex`?

If a producer acquires `mutex` first and waits on `empty_slots` when the buffer is full:

~~~text
Producer holds mutex
    |
    v
Waits on empty_slots

Consumer needs mutex to dequeue and release empty_slots
    |
    v
Consumer cannot acquire mutex
~~~

Both tasks enter a wait cycle: producer holds mutex waiting for consumer to take an item; consumer needs mutex held by producer. **Acquiring the permit before acquiring the mutex** in the pseudocode prevents this specific deadlock.

Similarly, consumers acquire `filled_slots` before `mutex` so producers can still enter to enqueue.

### 10.4. Why Is the Mutex Still Necessary?

Suppose C=4 with two producers and two consumers. `empty_slots` lets multiple producers proceed together. It **only bounds capacity**, not preventing two producers from corrupting tail pointers or linked-list links simultaneously.

The mutex protects queue mutations. A specialized concurrent queue might use its own internal algorithm instead of an external mutex, yet you cannot drop the mutex **merely because slot-counting semaphores exist**.

### 10.5. What If `enqueue` Raises an Exception?

Happy-path pseudocode leaves unanswered:

~~~text
acquire(empty_slots) succeeds
acquire(mutex) succeeds
enqueue() fails
~~~

Unhandled, the producer can leak the mutex or `empty_slots` permit, gradually wedging the system.

Real implementations need:
- RAII/`with`/`finally` to release the mutex.
- If **not enqueued**, return the acquired `empty` permit.
- If **enqueued**, release `filled_slots` per protocol.
- Clarify the point where `enqueue` counts as **committed**.
- Guard against exceptions in logging or notification callbacks.

Ensuring **exception safety** in the two-semaphore model requires tracking intermediate states and responsibilities at every step. A standard queue like Python's `queue.Queue` is usually easier unless custom implementation is needed.

### 10.6. How to Shut Down the System?

If consumers wait on `filled_slots` because the buffer is empty, setting `closed=True` alone **does not wake them**, as semaphore `acquire` waits for permits.

Options requiring an explicit protocol:

- Enqueue **poison pills** (sentinels) matching consumer count and policy, ensuring sentinels fit within buffer quotas and cannot collide with valid data.
- Use a separate shutdown signal/event supporting interrupting or waking waiters.
- Use bounded timeout `acquire` and check `closed`, trading off latency and wakeup cost.
- Use a queue abstraction supporting lifecycle/shutdown in your library version.

Semaphores **do not automatically know** producers stopped. Shutdown liveness must be **designed**, not assumed from permit releases.

## 11. Properties to Prove for Producer–Consumer

A correct queue implementation needs more than one lucky run. Reasoning can be organized via **invariants** and **progress conditions**.

### 11.1. Capacity Invariant

For a bounded queue of capacity C:

\[
0\le |queue|\le C.
\]

**Base case:** queue starts empty, so \(0\le0\le C\).

**Producer step:** Appends only while holding mutex and knowing \(|queue|<C\); after append, \(|queue|\le C\) holds.

**Consumer step:** Pops only while holding mutex and \(|queue|>0\); after pop, count remains non-negative.

If all queue updates follow the protocol, the invariant is preserved. This is a model-level **safety proof**.

### 11.2. Never Popping Non-Existent Items

Consumers pop only after checking the non-empty predicate under the mutex. Two consumers cannot pop the same item because mutations are serialized in the critical section.

However, **never popping non-existent items** differs from **never losing items taken but unprocessed**. If a consumer crashes after popping, an in-memory queue does not know the job failed. High-reliability systems need ack and retry mechanisms.

### 11.3. Progress Requires Assumptions

Suppose the queue has an item, a consumer waits, the producer notified, yet the scheduler **never runs that consumer**. No progress occurs even if condition code is flawless.

A liveness argument normally assumes:

- The scheduler provides appropriate fairness.
- Tasks holding mutexes eventually release them.
- No deadlock cycles exist.
- Producers/consumers do not crash permanently.
- Notifications and predicates follow the protocol.
- Jobs have finite processing times if completion is required.

Hence **condition + notify does not unconditionally prove eventual completion**.

### 11.4. Deadlock Freedom Does Not Imply Starvation Freedom

A system may always keep **some** worker running and releasing locks—avoiding deadlock—yet a low-priority worker may **wait indefinitely**. That is starvation.

Proving **bounded waiting** requires explicit service-order rules, primitive fairness, or scheduling guarantees. Common primitives do not guarantee FIFO for all waiters automatically.

### 11.5. Linearization Points

In concurrent data-structure analysis, **linearizability** requires each completed operation to appear atomic at some instant between invocation and response, respecting observed real-time order.

For a single-mutex queue:
- **`put`** takes effect at the protected append point.
- **`take`** takes effect at the protected `popleft` point.

This is intuitive reasoning; a full proof must cover specific APIs, errors, closing, and ordering. Notably, **processing the job after `take`** is not part of the queue removal's atomicity.

## 12. Timeouts, Deadlines, and Conditional Waiting

### 12.1. Why Do Timed Waits Need Predicates?

A consumer can wait up to 1 second for a job:

~~~python
import threading


condition = threading.Condition()
items = []


def take_with_timeout(timeout: float):
    with condition:
        ready = condition.wait_for(
            lambda: len(items) > 0,
            timeout=timeout,
        )

        if not ready:
            return None

        return items.pop(0)
~~~

This function uses `None` to mean timeout, which is valid only if **`None` can never be a valid item** per contract. If `None` can enter the queue, return a dedicated result type, `(success, item)` tuple, or raise an explicit exception.

A thread may wake several times from notifications/spurious wakeups while the predicate stays false; `wait_for` continues waiting per the API's timeout policy.

### 12.2. Timeouts Do Not Prove Data Will Never Arrive

When `wait_for` returns `False`, a producer might insert an item **right after the mutex is released**. Thus timeout states **predicate was not observed true within the wait window**, not that the data source terminated.

To conclude "no more data," use a protected **closed/no-more-producers** state rather than relying on timeouts.

### 12.3. Use a Shared Deadline Instead of Resetting Timeouts Forever

A bug:

~~~text
while insufficient data:
    wait(timeout=1 second)

# If woken every second with no progress,
# total wait time can stretch indefinitely.
~~~

To enforce **at most D seconds**, compute a deadline using an appropriate **monotonic** clock, and wait for the remaining budget each iteration.

~~~python
import time


def wait_for_predicate(condition, predicate, total_timeout: float) -> bool:
    if total_timeout < 0:
        raise ValueError("timeout must be non-negative")

    deadline = time.monotonic() + total_timeout

    with condition:
        while not predicate():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            condition.wait(timeout=remaining)

        return True
~~~

This snippet illustrates the principle. It assumes the predicate reads condition-lock-protected state and **does not block long itself**. Acquiring the lock happens after creating the deadline, so lock contention time counts against the budget; running code after the predicate succeeds sits outside this budget.

### 12.4. Handling Timeout Coinciding with Condition Turning True

Timeout boundaries are a **valid race**: a producer can add an item nearly simultaneously with expiration. Functions need a clear contract at the **observation point**: while holding the lock, if the predicate is true take the item; if expired and still false report timeout.

Never stitch together two unlocked checks and claim an absolute ordering between producer events and deadlines.

### 12.5. Task Cancellation Must Give Waiters an Exit Path

With threads waiting indefinitely on a condition, you cannot simply set `stopped=True` outside the lock. You must:

1. Set the shutdown flag under the state-protecting lock.
2. Notify relevant waiters.
3. Have waiters check **stopped or predicate** and exit the loop.
4. Join/wait for thread exit **outside the mutex** to avoid self-deadlock.

If waiting on another primitive (semaphore, socket, I/O), provide a **cancellation mechanism suited to that primitive**.

## 13. Deadlock: Multiple Tasks Waiting on Each Other Without Progress

A program can use mutexes, semaphores, and conditions cleanly per API and still **deadlock** due to inter-task wait dependencies.

### 13.1. Wait Cycle Between Two Mutexes

~~~text
Thread A: holds Lock X
Thread B: holds Lock Y

A: waits to acquire Y
B: waits to acquire X
~~~

Without intervention, A and B wait forever. Neither reaches the lock release code.

A common prevention is a **global acquire order**: every task needing both X and Y acquires X before Y, releasing in reverse order where suitable.

### 13.2. Deadlock from Waiting on Condition While Holding Another Lock

A consumer waits for a producer to update state while holding another lock the producer needs:

~~~text
C: acquire(resource_lock)
C: acquire(condition_lock)
C: wait(condition)
   -> releases condition_lock only
   -> still holds resource_lock

P: needs acquire(resource_lock) to produce item
   -> blocked by C
~~~

`Condition.wait` **releases only the lock tied to that condition**, not other locks the thread holds. Avoid waiting on conditions while holding unrelated locks if the waking thread must also acquire those locks.

### 13.3. Bug of Waiting on Semaphore While Holding Mutex

In a bounded buffer producer–consumer, a producer might wait on **`empty_slots`** while holding the mutex the consumer needs to dequeue:

~~~text
Producer: holds mutex, waits for empty_slots
Consumer: could free buffer space
          yet cannot acquire mutex
~~~

Proper designs acquire the permit/wait slot before entering the critical section, or use `condition.wait` to **release the right mutex while waiting**.

### 13.4. Four Coffman Conditions in the Classic Model

A classic model lists four conditions for resource deadlock:

1. **Mutual exclusion:** resources cannot be shared freely.
2. **Hold and wait:** holding a resource while waiting for another.
3. **No preemption:** resources cannot be forcibly reclaimed safely in the model.
4. **Circular wait:** a cycle of waiters exists.

Designs can break one condition where practical—e.g., lock ordering, not waiting while holding other locks, or try-lock with rollback and backoff.

### 13.5. Deadlock, Livelock, Starvation, and Contention

| Phenomenon | Symptom | Example |
| --- | --- | --- |
| Deadlock | Set of tasks wait on each other, zero progress | Holds lock A waiting B, holds B waiting A |
| Livelock | State keeps changing yet no useful progress occurs | Both keep yielding and retrying simultaneously |
| Starvation | A task goes unserved for a very long time | Waiter endlessly bypassed by other tasks |
| Contention | Competing for same lock/permit, may still progress | Many threads hitting a small pool |
| Convoying | One slow task stalls many waiting tasks behind it | Mutex held long by a slow worker |
| Priority inversion | High-priority task waits on resource held by low-priority task | Low thread holds lock while medium thread hogs CPU |

Not every long wait is deadlock. Inspect the **wait graph**, resource owners, hold durations, and wakeup conditions.

### 13.6. Timeouts Do Not Fix Deadlocks in All Cases

A waiter with a timeout can bail out after waiting. Yet if it still **holds another resource** upon timeout, or another thread lacks timeouts, the system can stay wedged. Also, cancelling mid-way requires proper **state rollback/cleanup and permit release**.

Picking timeouts does not replace a **clear ordering and ownership protocol**.

## 14. Fairness, Starvation, and Stronger Progress Guarantees

### 14.1. "Someone Will Run" Differs from "Everyone Eventually Runs"

Suppose 100 workers contend on one 4-connection semaphore. At every moment the system gets work done, yet one specific worker can wait excessively if permit granting is unfair.

- **System-wide progress:** someone always makes progress.
- **Per-task progress:** a designated task eventually progresses.
- **Bounded waiting:** wait time or number of bypasses has a contractual bound.

These differ. A semaphore can support system-wide progress while **offering no FIFO or bounded waiting guarantees**.

### 14.2. Semaphores Usually Do Not Guarantee FIFO

Many semaphore APIs do not promise the longest-waiting thread resumes first. When a permit returns, the scheduler and implementation decide who runs.

If business logic requires processing jobs in arrival order, a semaphore alone is insufficient. Use:

- Queues with explicit ordering semantics.
- Matching worker selection, dispatch, or service disciplines.
- Priority, deadline, and retry considerations.
- Checking observed outcomes rather than assuming notify order.

Even a **FIFO queue** does not make job **completion times** FIFO when multiple workers run concurrently; later jobs can finish earlier.

### 14.3. Priority Inversion and Mitigations

High-priority thread H needs a lock held by low-priority L. Medium-priority M keeps taking the CPU so L struggles to run and release the lock. H is delayed despite top priority.

Some systems/primitives support **priority inheritance** to boost L's priority within scope while H waits, helping L exit the critical section sooner. This depends on OS and primitive—never assume standard mutexes or semaphores provide priority inheritance by default.

Shortening critical sections and avoiding slow I/O inside them are also key strategies.

### 14.4. Thundering Herd on `notify_all`

When one item arrives and 50 consumers wait, `notify_all` can wake many threads. One grabs the item; the rest contend for the lock and go back to sleep.

This is needless overhead when only one waiter is needed. Yet `notify_all` can be required when:

- Shutdown requires all waiters to exit.
- Multiple distinct predicates could become true.
- One change frees resources for multiple waiters.
- The protocol cannot target which specific waiter qualifies.

**Correctness first, optimization second:** never swap `notify_all` for `notify` if doing so leaves certain waiter classes sleeping forever in multi-predicate systems.

### 14.5. Lock and Semaphore Granularity

**Coarse-grained locking** protects a large region, making reasoning simpler yet risking contention. **Fine-grained locking** shrinks contention zones while increasing lock counts, ordering hazards, and verification difficulty.

For semaphores, raising capacity boosts throughput until backend limits saturate; going further increases latency, queueing, or errors. **Pick N from resource capacity, throughput, and permit hold times**, not by guessing from CPU cores.

### 14.6. Little's Law and Concurrent Work Count

In a steady system satisfying queueing model assumptions:

\[
L=\lambda W,
\]

where L is average work in the system, \(\lambda\) is average throughput, and W is average time spent in the system.

If a task holds a permit calling a service for an average of 0.1 s and the system handles 80 calls/s, **average occupied permits** during that phase is roughly:

\[
80\times0.1=8.
\]

This guides estimation yet **does not determine optimal capacity alone**: factor in bursts, tail latency distributions, upstream limits, retries, head-of-line blocking, and fairness.

## 15. Memory Visibility and Why Locks Must Protect All Related Accesses

### 15.1. Not Only Two Threads Mutating Together

When two threads share state, examine:

- **Atomicity:** Can the operation be interleaved?
- **Visibility:** Does one thread see another's updates per protocol?
- **Ordering:** In what order are pre/post-sync operations observed?

Correctly used mutexes and conditions build **synchronization edges** across related operations in runtimes with corresponding memory models. Calling `notify` outside the protocol does not replace state protection.

### 15.2. Unsynchronized Flag Example

~~~text
Thread A:
    ready = true

Thread B:
    while not ready:
        pass
    use(data)
~~~

In systems languages with formal memory models, accessing `ready` and `data` unsynchronized can create data races, stale reads, or undefined behavior depending on language. Busy-looping also burns CPU.

Better designs:
- Lock protecting both `ready` and `data`, with condition wait on predicate `ready`.
- Or atomic state variables with suitable memory ordering when low-level control is truly needed.

**Never slap `volatile` on variables across languages expecting mutex and condition semantics.** `volatile` means very different things in C/C++, Java, and other runtimes.

### 15.3. CPython's GIL Is Not an Application Sync Contract

In GIL-enabled CPython builds, the **Global Interpreter Lock** constrains concurrent Python bytecode execution in certain environments. Yet there is no blanket guarantee that multi-step business read–modify–writes are atomic or lock-free.

I/O, extensions, other runtimes, and non-GIL Python configs alter execution. **Use documented synchronization primitives rather than relying on GIL internals.**

### 15.4. Condition Predicates Must Be Read Under Lock

Protocol-violating example:

~~~python
if ready:
    process()

with condition:
    condition.wait()
~~~

Between checking `ready` and waiting, changes can cause missed notifications. Right approach:

~~~python
with condition:
    while not ready:
        condition.wait()
    process_state_under_lock()
~~~

If `process_state_under_lock` runs slow I/O or computation, consider capturing a snapshot or minimal state flip under the lock and processing outside, **provided invariants stay intact**.

### 15.5. Never Rely on "Works on My Machine"

Race conditions may stay hidden on dev laptops because CPU schedules, core counts, GIL timing, or latencies differ from production. Adding logging or debuggers can accidentally shift interleavings and mask bugs.

Reason over **all model-permitted schedules**, combining stress tests, instrumentation, and contract-backed synchronization primitives.

## 16. Related Primitives: Event, Barrier, Latch, and Queue

Semaphores and conditions are not the only tools for progress coordination. Other primitives carry semantics better suited to certain tasks.

### 16.1. Event: State Flag and Signal

In Python's `threading.Event`, an internal flag supports `set()`, `clear()`, `is_set()`, and `wait()`.

~~~python
import threading


ready = threading.Event()


def producer():
    prepare_data()
    ready.set()


def consumer():
    ready.wait()
    use_prepared_data()
~~~

This is a conceptual sketch; `prepare_data` and `use_prepared_data` are hypothetical app functions. Events fit conditions like **"initialization complete"** or **"shutdown signaled."** It does not count "N jobs arrived"; calling `set()` ten times while already set does not mint N permits like a semaphore.

### 16.2. Barrier: Multiple Tasks Meeting at One Point

A **barrier** coordinates a group of tasks: each waits until enough participants reach a phase before everyone advances to the next phase per protocol.

~~~python
import threading


barrier = threading.Barrier(parties=3)


def worker():
    do_first_phase()
    barrier.wait()
    do_second_phase()
~~~

If only two of three threads reach the barrier, those two wait indefinitely without timeouts or broken-barrier handling. A barrier is not a "queue with items," nor does it protect shared state before or after the barrier.

### 16.3. Countdown Latch and One-Shot Completion

A **countdown latch** (common conceptual name, e.g., in Java) starts at N and decrements as each task finishes; waiters proceed once the count hits zero.

Unlike semaphores granting permits repeatedly, latches normally mark a **one-time completion milestone**. Runtimes expose differing APIs; do not assume Python's `threading` includes an identical `CountDownLatch` class name.

### 16.4. Thread-Safe Queues Are High-Level Abstractions

~~~python
import queue


jobs = queue.Queue(maxsize=10)

jobs.put("A")
item = jobs.get()

try:
    process(item)
finally:
    jobs.task_done()

jobs.join()
~~~

This example assumes `process(item)` is appropriately defined. `queue.Queue` bundles capacity limits, locking, and conditions per library protocol. `task_done` marks **processing finished** on an item after `get`; `join` waits until all put items receive corresponding `task_done` calls.

**Remember:** `task_done` in `finally` keeps `join` from wedging on forgotten marks, yet if `process(item)` failed, calling `task_done` **does not retry the job**. You still need error recording and requeue policies. `join` also hangs if items are taken without `task_done`.

### 16.5. Choosing Primitives by Requirement

| Requirement | Typical primitive |
| --- | --- |
| One thread at a time mutates state | Mutex/lock |
| At most N tasks concurrently use a resource | Counting semaphore or quota pool |
| Wait for shared state to satisfy predicate | Condition variable + mutex |
| Single ready/stop flag without counting | Event |
| N tasks must rendezvous at one milestone | Barrier |
| Wait for N tasks to complete per protocol | Latch / task group / join |
| Pass data between producers and consumers | Thread-safe queue |
| Wait on network I/O | Event loop / readiness / completion APIs |
| Transact state across a DB | DB transactions / atomic updates |

Real systems combine primitives, yet each primitive needs a **clear responsibility boundary**.

## 17. Semaphores and Conditions in Asynchronous Programs

In Python, **`asyncio.Semaphore`**, **`asyncio.Lock`**, and **`asyncio.Condition`** coordinate **async tasks** inside an event loop. Despite sharing names with `threading` primitives, they carry distinct contracts and scopes.

### 17.1. Capping Concurrent Requests

~~~python
import asyncio


async def process_many(items, fetch):
    limit = asyncio.Semaphore(5)

    async def fetch_limited(item):
        async with limit:
            return await fetch(item)

    tasks = [fetch_limited(item) for item in items]
    return await asyncio.gather(*tasks)
~~~

**Meaning:** at most five tasks sit inside the semaphore block simultaneously. This does not limit **how many tasks are created**: `tasks` can hold tens of thousands of coroutines if `items` is huge. For massive workloads, use bounded queues or fixed worker pools.

This example assumes `fetch` is an async function supplied by the caller. If `fetch` fails, `gather` applies error/cancellation propagation rules per `asyncio` version; understand them if failures must cancel siblings or collect all errors. The semaphore bounds only the `async with` scope.

### 17.2. Why Avoid `threading.Lock` Across Long `await`s?

If a coroutine acquires a **`threading.Lock`** and then `await`s while holding it, another task on the **same event-loop thread** attempting to acquire that `threading.Lock` can **block the entire event-loop thread**, preventing the lock-holding coroutine from resuming to unlock.

Design to avoid:

~~~text
Coroutine A:
    acquire(threading.Lock)
    await network_request()  # yields event loop while still holding lock

Coroutine B on the same event-loop thread:
    acquire(threading.Lock)  # blocks the event-loop thread
~~~

This creates a deadlock. For state shared by `asyncio` tasks, use **`asyncio.Lock` or async-aware primitives**. If locking across OS threads is needed, design communication boundaries carefully to never block the event loop.

### 17.3. `asyncio.Condition` and Predicates

~~~python
import asyncio


class AsyncInbox:
    def __init__(self):
        self.items = []
        self.condition = asyncio.Condition()

    async def put(self, item):
        async with self.condition:
            self.items.append(item)
            self.condition.notify()

    async def take(self):
        async with self.condition:
            await self.condition.wait_for(lambda: bool(self.items))
            return self.items.pop(0)
~~~

This is an illustrative example. Like the threaded version, condition pairs with a lock; wait releases the lock while suspended and re-acquires before resuming. Recheck predicates upon waking.

**Never use `asyncio.Condition` to synchronize across multiple processes or hosts.** It coordinates coroutines inside the matching runtime environment.

### 17.4. Cancellation and `finally`

~~~python
import asyncio


async def do_limited_work(sem, work):
    acquired = False
    try:
        await sem.acquire()
        acquired = True
        return await work()
    finally:
        if acquired:
            sem.release()
~~~

If cancelled while waiting in `acquire`, no permit was taken (`acquired` is `False`), so **`release` is skipped**. Once acquired, cancellation or `work()` failure still triggers `finally` to return the permit.

In normal code, **`async with sem`** is cleaner:

~~~python
async def do_limited_work_simple(sem, work):
    async with sem:
        return await work()
~~~

Both patterns manage **permit lifecycle** assuming the runtime can execute cleanup. If the process is killed or holds an uncancellable external resource, separate recovery is needed.

### 17.5. Acquisition Timeout Does Not Bound External Side Effects

~~~python
import asyncio


async def try_get_slot(sem: asyncio.Semaphore):
    try:
        await asyncio.wait_for(sem.acquire(), timeout=0.5)
    except TimeoutError:
        return False

    try:
        return True
    finally:
        sem.release()
~~~

This pattern illustrates **waiting for a permit with a timeout**. Once acquired, `finally` releases the permit. Useful work belongs inside the `try` after acquire; returning `True` immediately just shows lifecycle structure.

In `asyncio`, timeouts/cancellation follow version-specific semantics, and cleanup waits can push observed duration past 0.5 seconds. Never infer an entire transaction deadline from an acquire timeout.

### 17.6. `TaskGroup` and Structured Concurrency

A multi-task worker system should **supervise child task lifecycles**:

~~~python
import asyncio


async def run_all(jobs, work):
    sem = asyncio.Semaphore(4)

    async def worker(job):
        async with sem:
            await work(job)

    async with asyncio.TaskGroup() as group:
        for job in jobs:
            group.create_task(worker(job))
~~~

`TaskGroup` is available in supporting Python versions. It coordinates awaiting children and propagating errors/cancellations per contract. Still, creating all tasks upfront before they acquire permits can exhaust RAM for huge job counts. For long streams, **queues and fixed workers** fit better.

### 17.7. Do Not Swallow `CancelledError`

If a coroutine catches and ignores cancellation while holding a permit or lock, other tasks can hang long. When cleanup is needed before cancelling, let cancellation propagate according to runtime rules.

Never add blanket exception handlers just to "keep errors quiet" while leaking resources or tricking supervisors into thinking tasks succeeded.

## 18. From Threads to Processes and Distributed Systems

### 18.1. `threading` Primitives Have Process Scope

Python's **`threading.Lock`/`Semaphore`/`Condition`** synchronize threads **within one process**. They do not share locks across separate programs, containers, or hosts.

If a web service runs four worker processes and each creates `Semaphore(5)`, concurrent calls to the backend can hit **20**, not 5, if each process works independently up to its cap.

~~~text
Process A: 5 permits
Process B: 5 permits
Process C: 5 permits
Process D: 5 permits

Combined local cap: up to 20 operations
~~~

For a **service-wide quota**, enforce limits at an appropriate shared layer such as a central pool, gateway, broker, or dedicated coordinator.

### 18.2. `multiprocessing` Primitives

Python provides primitives in **`multiprocessing`** for cross-process coordination where supported sharing mechanisms apply. Code must create, pass, and manage them properly for the OS and process-start method.

Never instantiate a `threading.Condition` inside each process assuming they share a global queue or flag. Once processes separate, **global memory does not sync automatically** like threads in one process.

### 18.3. Multi-Host Semaphores Are Not Mere Counters

In distributed systems, bounding N concurrent tasks across hosts must address:

- A client losing network connectivity while holding a permit.
- Which state determines whether the server grants new permits?
- Are permits held forever if a client dies?
- Do grants have **leases/TTLs**?
- If a lease expires while the old client is still running, can two clients act simultaneously?
- How do failover, clocks, consistency, and fencing tokens work?

A counter in a database or Redis **does not automatically make a safe distributed semaphore across all failures**. Atomic counters are building blocks requiring acquire/release/expiry/ownership protocols and failure consistency.

### 18.4. Fencing Tokens and External Resources

Suppose client A acquires a lease, then pauses long; the lease expires. Client B acquires a new lease and writes data. If A wakes up and writes, both A and B mutate the resource.

A **fencing token** solves this: each grant carries a monotonically increasing token; storage rejects writes bearing tokens older than already-accepted ones. This only works when the **target system enforces tokens per contract**.

Model:

~~~text
Client A receives token 41 -> pauses
A's lease expires
Client B receives token 42 -> writes succeed
Client A wakes, sends token 41
Storage rejects token 41 because 42 was accepted
~~~

This is conceptual, not a complete protocol for every storage engine. **TTL alone is insufficient** to stop stale tasks from acting after lease expiry.

### 18.5. DB Transactions Differ from Application Mutexes

When two server instances update inventory in a DB, per-process `threading.Lock` offers **zero protection** across them. Solutions include:

- Transactions with suitable isolation.
- Atomic conditional `UPDATE`s.
- Unique/check constraints.
- Row locking in appropriate DBMSes.
- Optimistic concurrency control with versions.
- Work queues with explicit execution grants.

Choose mechanisms where **authoritative state lives**, not wherever adding a lock looks easiest in code.

### 18.6. Message Queues and Delivery Semantics

An in-memory queue with conditions lets consumers pull items, yet adds no durability, acks, retries, or crash replay. Message brokers can add those features, yet require understanding:

- At-most-once, at-least-once, and system-specific guarantees.
- Ack states and retries.
- Consumer groups, partitions, and ordering.
- In-flight message caps.
- Business processing idempotency.

**A permit indicating capacity to start work** does not mean the job processed and committed to the DB successfully.

## 19. Backpressure: When Producers Outpace Consumers

### 19.1. Why Can Unbounded Queues Cause Overload?

Suppose producers generate 1000 jobs/sec while consumers process only 800 jobs/sec. Without bounds and at steady rates, queue length grows roughly by:

\[
\Delta q/\Delta t\approx1000-800=200\text{ jobs/sec}.
\]

After 60 seconds, backlog **can reach ~12,000 jobs** in a model lacking drops, retries, or rate changes. That consumes memory, spikes latency, and can exhaust resources.

### 19.2. Bounded Queues Apply Backpressure

When the queue is full, producers block or receive rejections. **Backpressure** ties production pace to consumption capacity.

~~~text
Fast producer
      |
      v
Bounded queue [MAX 100 jobs]
      |
      v
Slow consumer
      |
Queue full -> producer waits / throttles / gets rejected
~~~

Waiting is not always feasible: an HTTP endpoint cannot stall infinite requests waiting for a queue. Use timeouts, pending request caps, and retryable rejection responses per policy.

### 19.3. Concurrency Semaphores Differ from Queue Capacity

Suppose:

- Queue holds up to 100 jobs awaiting pickup.
- 8 workers process jobs.
- Each worker needs one permit from a 4-permit semaphore to call an external API.

Three distinct limits:

1. **100** is pending queue capacity.
2. **8** is active worker/task count.
3. **4** is concurrent operations allowed inside the API zone.

Never use one counter assuming it governs the whole system.

### 19.4. Head-of-Line Blocking

If one worker grabs a very slow job and only one worker exists, short jobs behind it wait. With multiple workers, one slow job lowers capacity without blocking everything.

Consider separate queues, priorities, job timeouts, or dedicated workers. Still, priorities can cause **starvation** for lower-priority jobs; specify clear policies.

### 19.5. Stable Queues Require Sufficient Service Capacity

If arrival rate \(\lambda\) chronically exceeds total consumer service rate \(\mu\), no synchronization primitive makes the system stable. Bounded queues merely cap backlog, forcing producers to wait, shed load, or reject.

Key principle: **synchronization coordinates work; it does not manufacture extra processing capacity**.

## 20. End-to-End Example: Connection-Limited Grading Platform

### 20.1. Requirements

A learning service has:

- Producers accepting authenticated submissions.
- Bounded queue holding at most 30 unpicked submissions.
- Six consumer workers processing jobs.
- At most three concurrent calls to the grading service.
- Graceful shutdown: stop accepting new submissions, let workers finish already-enqueued jobs.
- On worker errors, **record job status** rather than silently reporting success.

### 20.2. Architecture

~~~text
HTTP request handlers
  |
  | validate, authorize
  v
BoundedWorkQueue(capacity=30)
  |       ^
  |       | not_full makes producers wait when full
  |       | not_empty makes consumers wait when empty
  v
Six consumer workers
  |
  | acquire grade_service_semaphore (3 permits)
  v
Remote grading service
  |
  | response/error/timeout
  v
Record result / retry policy / status
  |
  v
release permit and continue
~~~

There are **two distinct mechanisms**:
- Conditions managing queue state.
- Semaphores managing quota when calling the grading service.

### 20.3. Sample Worker

Using `BoundedWorkQueue` from Section 9:

~~~python
import threading


grade_service_limit = threading.BoundedSemaphore(3)


def grade_worker(work_queue, grading_client, record_success, record_failure):
    while True:
        try:
            job = work_queue.take()
        except EOFError:
            return

        try:
            with grade_service_limit:
                result = grading_client.grade(job)
            record_success(job, result)
        except Exception as exc:
            record_failure(job, exc)
~~~

This is an architectural sketch, not a full production implementation: `grading_client`, `record_success`, and `record_failure` are system-provided abstractions.

**Important points:**
- Workers **do not hold the queue mutex** while calling the grading service; `take` returned the item and unlocked.
- The permit wraps only `grading_client.grade(job)`, not `record_success` if recording needs no grading quota.
- If `grade` raises standard Python exceptions, `with semaphore` returns the permit.
- If `record_failure` also fails, the worker can exit unexpectedly; supervision and durable error recording are needed.
- Crashing between external `grade` completion and `record_success` commit creates an **uncertain state**; job IDs/idempotency/reconciliation are required.

### 20.4. Orderly Shutdown

A straightforward plan:

~~~text
1. Stop accepting new requests/jobs at ingress.
2. Call work_queue.close() to wake waiting producers/consumers.
3. Consumers keep taking jobs remaining in the queue.
4. Once queue is empty and closed, take raises EOFError.
5. Workers exit.
6. Coordinator joins workers outside any queue mutex.
7. Verify processed job counts and incomplete states.
~~~

Crucial detail: in real systems, **coordinators must ensure no producer can still submit after `close`**, or those producers receive clear errors. Setting `closed` ensures new `put`s fail per protocol, while HTTP/APIs must communicate errors and retry policies properly.

### 20.5. When Not to Use In-Memory Queues?

If submissions are valuable data that must not vanish on process death, an in-RAM `BoundedWorkQueue` **is insufficient**. Persist job state durably with ack/retry mechanisms—such as a DB job table, transactional outbox, or message broker with chosen guarantees.

Semaphores and conditions remain useful **inside each worker process** to bound concurrent I/O and coordinate tasks, yet **do not replace** durable persistence protocols.

### 20.6. Example Load Calculation

Suppose each grading call holds a permit for 0.25 s on average. With three permits and ignoring overhead, ideal throughput at the service-call stage is roughly:

\[
\mu_{\text{ideal}}\approx\frac{3}{0.25}=12
\text{ calls/sec}.
\]

This is no real-world throughput guarantee: latency distributions, retries, errors, work outside permits, service limits, and other factors intervene. If producers steadily push 20 jobs/sec while the service handles ~12 jobs/sec, **the queue fills** and exerts backpressure regardless of how bug-free the semaphore code is.

## 21. Testing Concurrent Coordination and Detecting Progress Bugs

A program may run cleanly a thousand times and fail on run 1,001 due to a rare thread schedule. Concurrent testing must verify **invariants** and **liveness**, not just single-run outputs.

### 21.1. Properties to Test

For bounded queues:

- Never hold more than `capacity` items.
- Never dequeue from an empty queue.
- Every item enqueued successfully is taken by a consumer **exactly once** at the queue level assuming no crashes and no drop policies.
- No lost or duplicated items from races across multiple producers and consumers.
- `put` rejected after `close`.
- `take` drains remaining items after `close`.
- `take` signals termination when closed and empty.
- Producers waiting when full wake after `take` or `close`.
- Consumers waiting when empty wake after `put` or `close`.
- All threads have an exit path on shutdown within deadlines and operating assumptions.

For semaphores:

- Tasks inside the quota zone never exceed N.
- Never release without a successful acquire.
- Never leak permits across exceptions/cancellations on normal paths.
- Never hold permits across unrelated slow I/O.

### 21.2. Sequential Unit Test for Invariants

Using `BoundedWorkQueue` from Section 9:

~~~python
def test_queue_sequence():
    q = BoundedWorkQueue(capacity=2)

    q.put("first")
    q.put("second")

    assert q.take() == "first"
    q.close()
    assert q.take() == "second"

    try:
        q.take()
    except EOFError:
        pass
    else:
        raise AssertionError("Must signal termination")
~~~

This tests no interleavings yet verifies the **exact API contract** before multithreaded tests.

### 21.3. Multi-Producer–Consumer Test

~~~python
import threading


def test_many_threads():
    q = BoundedWorkQueue(capacity=5)
    produced = list(range(100))
    consumed = []
    consumed_lock = threading.Lock()

    def producer():
        for item in produced:
            q.put(item)
        q.close()

    def consumer():
        while True:
            try:
                item = q.take()
            except EOFError:
                return

            with consumed_lock:
                consumed.append(item)

    workers = [
        threading.Thread(target=consumer)
        for _ in range(3)
    ]
    for worker in workers:
        worker.start()

    producer_thread = threading.Thread(target=producer)
    producer_thread.start()

    producer_thread.join(timeout=5)
    assert not producer_thread.is_alive(), "Producer hung"

    for worker in workers:
        worker.join(timeout=5)
        assert not worker.is_alive(), "Consumer hung"

    assert sorted(consumed) == produced
~~~

This example has **one producer**, so it calls `close` when finished putting without coordinating other producers. With multiple producers, never let the first producer close the queue while others remain active; **track active producers or issue shutdown from a coordinator**.

Five seconds is just an illustrative test timeout that can flake on overloaded machines; size timeouts to your CI environment and capture diagnostics on timeout. **Passing many runs is not a mathematical proof against deadlock.**

### 21.4. Testing That a Semaphore Enforces Capacity

~~~python
import threading
import time


def test_max_active():
    sem = threading.BoundedSemaphore(3)
    state_lock = threading.Lock()
    active = 0
    peak = 0

    def task():
        nonlocal active, peak
        with sem:
            with state_lock:
                active += 1
                peak = max(peak, active)

            try:
                time.sleep(0.01)
            finally:
                with state_lock:
                    active -= 1

    threads = [threading.Thread(target=task) for _ in range(20)]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join(timeout=5)
        assert not thread.is_alive()

    assert peak <= 3
    assert active == 0
~~~

Guard `active` with a separate lock so the measurement itself has no race. This confirms capacity stayed within bounds on observed schedules. It **does not prove fairness** or cover every possible schedule.

### 21.5. Fault Injection

A strong technique intentionally injects exceptions or timeouts at critical moments:

~~~text
1. Before acquiring permit
2. After acquire, before work
3. Inside work
4. After work, before returning result
5. On close while waiters exist
6. While producer waits on full queue
7. While consumer waits on empty queue
8. While worker calls remote service
~~~

At each point, check:
- Are permits/locks released?
- Are queue items lost or duplicated?
- Do waiters have exit paths?
- Did external transactions already complete?
- Does the system report accurate error states?

Simulate faults using **fake services** rather than breaking production.

### 21.6. Race Testing Does Not Replace Business Logic Testing

A worker taking two jobs cleanly in order yet recording grades against the wrong learner is still broken, even if the semaphore never exceeded N. Synchronization handles **interleaving and state visibility**, not validation, authorization, or business transactions.

## 22. State Models and Progress Proofs

### 22.1. Modeling a Queue with Capacity = 2

Model item count \(q\in\{0,1,2\}\). Valid state transitions:

\[
q\xrightarrow{\mathrm{put}}q+1
\quad\text{when }q<2,
\]

\[
q\xrightarrow{\mathrm{take}}q-1
\quad\text{when }q>0.
\]

Graph:

~~~text
q=0 <---- take ---- q=1 <---- take ---- q=2
 |                      |                     ^
 +------ put ---------->+------ put ----------+
~~~

At `q=0`, `take` is forbidden; at `q=2`, `put` is forbidden. Waiting tasks must be **woken when state transitions into a region satisfying their predicate**.

### 22.2. Adding the Closed State

A closable queue models state as the pair:

\[
State=(q,closed),
\]

with \(closed\in\{\mathrm{false},\mathrm{true}\}\).

Rules:

- `put` allowed when `closed=false` and `q<C`.
- `take` allowed when `q>0`, regardless of `closed`.
- `close` sets `closed=true`.
- `take` when `q=0` and `closed=true` returns termination state.
- `put` when `closed=true` is rejected.

Crucial observation: **`close` is an event changing the outcome of wait conditions** even when `q` does not change. Thus consumers waiting on "`q>0` or `closed`" must wake when `closed` flips to `true`.

### 22.3. Safety Invariant

Model invariant:

\[
I(q,closed)\equiv0\leq q\leq C.
\]

Verification:
- Initial state: `q=0` satisfies I.
- Each valid `put` from `q<C` yields `q+1<=C`.
- Each valid `take` from `q>0` yields `q-1>=0`.
- `close` does not change `q`.

Hence every state reachable via valid transitions satisfies I.

**However:** this assumes condition checks and updates to `q` execute atomically at the model level. In code, two unlocked threads could both observe `q=C-1` and both append, breaking the invariant. Thus connect the **logical model** to **execution synchronization mechanisms**.

### 22.4. Liveness and Fairness

Desired property:

> If the queue keeps holding an item, a consumer is ready to work, and the scheduler runs the consumer, then a `take` operation will eventually happen.

Guaranteeing this requires checking:
- No consumer holds the mutex indefinitely.
- Condition is notified whenever `q` moves from 0 to positive.
- Consumers can wake and win the lock.
- Appropriate fairness policies apply.
- Exceptions or crashes do not abort required steps.

A stronger property—"every consumer eventually receives at least one job"—**does not follow** merely from queue items and notify, because dispatch can be unfair or total jobs too few.

### 22.5. Introductory Temporal Logic

In temporal logic, we express:

- **Always:** a property holds in every state. Usually written \(\Box P\).
- **Eventually:** a property holds in some future state. Written \(\Diamond P\).

Capacity invariant:

\[
\Box(0\le q\le C).
\]

A conditional liveness property, e.g.:

\[
\Box\bigl(
request\_accepted
\Rightarrow \Diamond(request\_completed\lor request\_failed)
\bigr).
\]

The second formula says every accepted request eventually reaches a **clear terminal state** (completed or failed), never hanging forever. That is a **design target**, not something guaranteed just by adding a semaphore.

Proving it requires modeling the scheduler, faults, timeouts, error policies, and fairness assumptions.

### 22.6. Petri Nets: Tokens and Semaphores

A **Petri net** models places holding tokens and transitions consuming/producing tokens. Counting semaphores map naturally to tokens:

~~~text
[Available permits: 3 tokens]
          |
          | acquire consumes 1 token
          v
[Task using resource]
          |
          | release produces 1 token
          v
[Available permits]
~~~

This view highlights:
- Permit conservation unless tokens are created/lost erroneously.
- Bounding concurrent tasks using a resource.
- Blocked transitions when tokens run out.
- Deadlock hazards if transitions claim tokens in conflicting orders.

Still, Petri nets must explicitly include **exceptions, shutdown, and ownership**. An overly simplified token diagram hides cleanup bugs when tasks crash.

### 22.7. Model Checking

For small models like two producers, two consumers, and `capacity=2`, all abstract states and transitions can be enumerated. **Model checking** uncovers deadlock cycles, invariant violations, and stalled paths within the model.

Yet conclusions hold only for the **constructed model**. If the model omits an exception branch or callback failure, a clean model proof may miss bugs in the real system.

## 23. Production Observability and Troubleshooting

### 23.1. What to Ask When a System "Stalls"?

A system stopping job processing may suffer from:

- Producers stopped producing data.
- Consumers waiting on a condition without receiving notify on state change.
- Queue full with producers waiting on `not_full`.
- Semaphore at 0 permits because all workers occupy the resource.
- A worker leaked a permit on an exception.
- A worker holding a mutex too long or deadlocked.
- Upstream service slow/timing out.
- Consumers crashed with no supervisor replacing them.
- Jobs processing yet failing to write terminal status.

**Never conclude "conditions are broken" just because many threads show `WAITING`.** Waiting is completely normal when queues are empty and idle.

### 23.2. Essential Metrics

| Metric | Meaning | Signal |
| --- | --- | --- |
| `queue_depth` | Waiting job count | Long-term growth means consumption lags behind |
| `queue_capacity` | Max capacity | Backlog saturation level |
| `producer_wait_seconds` | Wait time for free slot | High when queue stays full |
| `consumer_wait_seconds` | Wait time for job | High when idle or wakeup broken |
| `active_permits` | Permits currently held | Stuck at N suggests overload or leaks |
| `semaphore_wait_seconds` | Wait time for permit | High when quota bottlenecks |
| `lock_hold_seconds` | Mutex hold duration | Long tail raises contention |
| `lock_wait_seconds` | Wait time to acquire lock | High when critical sections are too broad |
| `in_flight_jobs` | Jobs taken not yet finished | Growing means slow/failing processing |
| `worker_alive` | Live worker count | Sudden drop means crashes |
| `job_latency` | Total job duration | Watch P95/P99 |
| `timeout/error_rate` | Error and timeout rates | Separates slowness from failures |

Every metric must define **exact acquire and release timestamps**. Incrementing/decrementing an `active_permits` gauge unsynchronized makes the metric itself race.

### 23.3. Thread Dumps and Stack Traces

In supported environments, capturing thread stacks reveals:
- Which lock a thread waits on?
- Which other locks it holds?
- Blocked in a socket/DB call?
- Waiting on a condition for what predicate?
- Running useful work or stuck in a loop?

Java has thread dumps and monitor deadlock detectors; Python offers logging, thread inspection, and `faulthandler` in appropriate setups; tools vary by runtime/OS.

**Never collect or share stack dumps containing sensitive data** outside authorized boundaries.

### 23.4. Distinguish Lock Hold Time from Condition Wait Time

A consumer can wait 10 seconds inside `condition.wait` while **not holding the mutex during those 10 seconds**. Mistaking that wait for lock hold time misleads operators into blaming the consumer for blocking producers.

When diagnosing, separate:
- **Waiting on condition:** lock released while sleeping.
- **Waiting to acquire mutex:** does not hold lock yet.
- **Holding mutex:** executing inside critical section.
- **Holding semaphore permit:** acquired successfully, maybe doing I/O.
- **Waiting on I/O:** may or may not hold other resources.

### 23.5. Metrics Do Not Replace Correctness

Seeing `queue_depth=0` does not prove all jobs succeeded: every job might have been dequeued and crashed before writing results. Track **in-flight, success, failure, retry, and durable state**.

Likewise `semaphore available=N` does not prove DB connections are healthy; the pool might hold dead connections or orphaned transactions elsewhere.

### 23.6. Ordered Investigation Flow

~~~text
Symptom: zero jobs completing
    |
    v
1. Are producers enqueueing jobs?
    |
    v
2. Does the queue currently contain jobs?
    |
    v
3. Which workers are alive and where are they waiting?
    |
    v
4. Are permits held too long?
    |
    v
5. Which locks are held, and what is the holder doing?
    |
    v
6. Were any notifications or shutdowns missed?
    |
    v
7. Are upstream, DB, or network timing out/failing?
    |
    v
8. Fix protocol, add regression test, re-measure
~~~

Avoid "just raise semaphore capacity" as your knee-jerk fix: if the root cause is a leaked release, raising N only delays failure; if upstream is already overloaded, raising N makes it worse.

## 24. Design Checklist and Common Misconceptions

### 24.1. Implementation Checklist

**Step 1 — Write invariants before coding.** E.g., \(0\leq q\leq C\), \(active\leq N\), never dequeue empty, job state never overwritten illegally.

**Step 2 — Define shared-state scope.** One thread, one process, multiple processes, or multiple machines? Match primitive scope accordingly.

**Step 3 — Write out waited predicates.** Do not say "wait for notification"; specify "wait for queue item or closed," "wait for slot or closed," "wait until count reaches N."

**Step 4 — Pick the mutex guarding predicates.** All updates and checks must obey the same protocol; never read state unlocked in ways causing lost wakeups.

**Step 5 — Use `while`/`wait_for`.** Recheck predicates after notifications; never rely on notify counts or waiter order.

**Step 6 — Separate permits from data.** Semaphores count logical rights; queues store items and need their own synchronization.

**Step 7 — Order acquisitions cleanly.** Never wait on conditions or permits while holding a lock needed by the task that makes the condition true.

**Step 8 — Tie release to successful acquire.** Use `with`/`async with`/`try-finally`/RAII; on acquire timeout, do not release.

**Step 9 — Define shutdown.** Who stops producers? Who sets `closed`? Who notifies? Do consumers drain backlog? Where is `join` called?

**Step 10 — Specify timeouts and deadlines.** Use monotonic clocks; timeout does not prove no jobs exist or that remote actions never ran.

**Step 11 — Handle errors in every state.** Enqueue fails after taking permit? Worker crashes after `take`? Saving result fails? Release errors? Define recovery.

**Step 12 — Measure fairness and throughput.** Queue depth, wait times, lock hold times, active permits, P95/P99 latency, and rejection counts.

**Step 13 — Test interleavings.** Multiple producers/consumers, small queue capacity, close while waiters sleep, post-acquire errors, and cancellation.

**Step 14 — Separate local sync from distributed transactions.** Semaphores alone do not guard cross-process DB state; in-RAM queues are not durable.

### 24.2. Misconceptions to Avoid

| Misconception | Why false | Accurate view |
| --- | --- | --- |
| "Concurrency means multiple cores running together" | One core can interleave multiple tasks | Concurrency differs from parallelism |
| "Semaphores and mutexes are interchangeable" | Ownership, permits, and protection scopes differ | Choose per invariant |
| "Semaphore(5) lets only one thread in" | Grants up to 5 permits | Use mutex or 1-permit semaphore per protocol for exclusivity |
| "Semaphores store queue items" | Only manages permit/signal counts | Queues store items separately |
| "Calling release any number of times is fine" | Can inflate permits | Release only after successful acquire, per contract |
| "Timed-out acquires still need release" | Never owned the permit | Do not release if acquire failed |
| "Condition needs no mutex" | Predicates/state need protection | Condition pairs with mutex |
| "Condition holds mutex while waiting" | `wait` releases mutex per protocol | Other tasks can mutate state |
| "Notify always has a receiver" | With no waiter, notify is usually not saved | Predicates are ground truth |
| "Notified means state is definitely true" | Another thread can mutate before waiter runs | Always recheck predicates |
| "`if` around `wait` suffices" | Spurious wakeups and post-notify races | Use `while` or `wait_for` |
| "`notify_all` is always better than `notify`" | Can wake swarms needlessly | Choose by predicates and correctness |
| "`notify` mutates state" | Notifications never alter queues/flags | Mutate state under lock then notify |
| "Setting `closed=True` exits all waiters" | Waiters may be sleeping | Notify relevant conditions |
| "Permits always equal buffer item count" | Intermediate in-flight reservations exist | Model every step |
| "Acquire mutex first, wait permit after is always safe" | Holding mutex can block consumers from freeing permits | Avoid holding locks needed to free permits |
| "No deadlock means fair to all threads" | Starvation can still occur | Fairness and liveness are separate properties |
| "Semaphores are inherently FIFO" | Many APIs make no order guarantees | Never assume FIFO without a contract |
| "GIL makes all read–modify–writes safe" | Atomicity/races depend on ops/runtime | Use explicit synchronization |
| "`asyncio.Semaphore` works across processes" | Scoped to event-loop tasks | Use cross-process/distributed mechanisms |
| "Per-container semaphore is cluster quota" | Each instance counts locally | Needs global coordinator for global limits |
| "Lease expiry stops stale clients" | Paused clients can wake and continue | Use fencing where appropriate |
| "Empty queue means all jobs finished" | Jobs may be in-flight | Track completion/acks separately |
| "`task_done` means business success" | Merely queue bookkeeping per protocol | Separate bookkeeping from business commits |
| "Timeout means no future data" | Producer may insert right after timeout | Timeout reflects a bounded observation window |
| "More permits always raise throughput" | Backends have finite capacity | Measure load, latency, and rate limits |
| "100 passing runs prove zero races" | Rare interleavings may go unseen | Use invariants, stress/fault injection, model checking |
| "Local primitives fix distributed crashes" | RAM and thread state are volatile | Use transactions/acks/recovery |

### 24.3. Quick Decision Table

| Scenario | Typical tool | Extra guarantees to ensure |
| --- | --- | --- |
| Cap at 10 backend calls | Local Semaphore(10) if single process | Timeouts, release, per-instance quotas |
| Workers waiting for queue items | Condition + mutex or std Queue | Predicates, shutdown, notify |
| Multi-producer/consumer bounded queue | Standard bounded queue or condition protocol | Capacity, wakeups, fairness, error paths |
| Shared data with read–modify–write | Appropriate mutex/atomics | Invariants and memory ordering |
| N tasks rendezvous at checkpoint | Barrier | Timeouts, broken barrier, task crashes |
| Signal service initialized | Event | Timely signaling and shutdown |
| Multi-process DB mutations | DB transactions/atomic ops | Isolation, rollback, retries |
| Cluster-wide quota | Global coordinator | Crashes, leases, fencing, consistency |
| Workers pulling from broker | Queue/broker + worker semaphore | Acks, retries, idempotency, deduplication |

## 25. Practice Exercises and Guided Solutions

### Exercise 1 — Concurrency and Parallelism

Two tasks A and B alternate on a single CPU core, each pausing for I/O before continuing. Does the system have concurrency? Must it have parallelism?

**Answer:** It has **concurrency** because tasks have overlapping lifecycles and interleave. It need not have **parallelism** because one core executes one instruction stream at a time in the simple model. Synchronization is still needed if they mutate shared state.

### Exercise 2 — Counting Permits

A semaphore starts with four permits. Three workers acquire successfully; one releases. With no other acquires/releases, how many permits remain?

**Answer:** Initially S=4, three acquires leave 1, one release leaves **2 permits**. Two workers can acquire immediately per semaphore rules; grant order carries no automatic FIFO promise.

### Exercise 3 — Binary Semaphore vs. Mutex

A program uses a binary semaphore to guard a counter. Can we assert it has identical ownership and priority inheritance mechanics as every mutex?

**Answer:** No. Some semaphores allow another thread to release, whereas mutexes often require the owner to release and follow distinct rules. Both can limit access in a 0/1 model, yet are **not completely synonymous** across systems.

### Exercise 4 — Releasing When Acquire Fails

~~~python
acquired = sem.acquire(timeout=1.0)
if not acquired:
    return False
try:
    run_job()
finally:
    sem.release()
~~~

Why check `acquired`?

**Answer:** If `acquire` timed out / returned `False`, the thread **owns no permit** and must not release to "compensate." Doing so inflates permit count, letting too many workers enter. Release only on paths where acquire succeeded.

### Exercise 5 — Why One Semaphore Does Not Protect a Queue

Suppose a 4-permit semaphore guards a list mutated by multiple producers. Can you drop the mutex because "we already have a semaphore"?

**Answer:** Not under those assumptions. Four permits still let up to **four tasks** mutate the list simultaneously; multi-step operations and head/tail invariants can race. Use a mutex or proper concurrent queue. Semaphores count quotas; they do not serialize updates.

### Exercise 6 — Lost Wakeup

A consumer checks queue empty outside the lock; the producer adds an item and notifies before the consumer calls `wait`. Why can the consumer sleep forever?

**Answer:** Condition notifications are **not saved like permits** when no waiter exists. The consumer then sleeps even though the queue holds an item. Hold the lock while checking the predicate and calling `condition.wait` under **atomic mutex-release + wait-registration**, with producers mutating/notifying under that same lock.

### Exercise 7 — Why `while` Beats `if`

~~~python
with condition:
    if not items:
        condition.wait()
    item = items.pop(0)
~~~

Give a schedule that breaks this program.

**Answer:** Two consumers wait; one producer inserts one item and calls `notify_all`; the first consumer pops the item, and the second consumer wakes later, finds the queue empty without rechecking, and crashes on pop. Spurious wakeups also break it. Use **`while not items: condition.wait()`** or `wait_for`.

### Exercise 8 — Does Condition Hold the Mutex While Waiting?

A consumer waits on a queue condition. Can a producer acquire that mutex to add an item?

**Answer:** Yes, if the consumer entered `condition.wait` properly: **`wait` releases the mutex while waiting** and re-acquires it before returning. If `wait` held the mutex while sleeping, producers could never mutate the queue to satisfy the condition.

### Exercise 9 — `notify` Does Not Modify Data

A producer calls `notify()` without appending an item. The consumer wakes, sees an empty queue, and waits again. Is this a condition-variable bug?

**Answer:** No. Conditions do not create items; they merely signal. **Predicates over state** decide whether work proceeds. Producers must append items under lock and then notify.

### Exercise 10 — `notify` or `notify_all` on Shutdown?

20 consumers wait on an empty queue. A coordinator sets `closed=True`. Should it notify one consumer or wake all waiters needing to exit?

**Answer:** Use a protocol giving **all waiters an exit path**. With conditions and `closed`, `notify_all` normally wakes all consumers to recheck "`items` non-empty or `closed`." Notifying only one can leave the rest sleeping forever if no further items or events arrive.

### Exercise 11 — Bounded Queue and Invariants

A queue of capacity 3 currently has q=3. May a producer append immediately? If a consumer takes one item first, what changes?

**Answer:** At q=3, the producer must wait or be rejected per API because q<C is false. A consumer taking one item brings q=2, opening a slot; it should notify producers waiting on `not_full`. Upon acquiring lock, the producer must recheck q<3 before appending to preserve \(0\le q\le3\).

### Exercise 12 — Semaphore Order in Bounded Buffer

A producer holds the mutex and waits on `empty_slots` while the buffer is full. Why can this deadlock?

**Answer:** Consumers need the mutex to dequeue and then release `empty_slots`. Since the producer holds the mutex while waiting on `empty_slots`, consumers can never free a slot. Acquire `empty_slots` **before** entering the critical section, or use `condition.wait` to release the mutex while waiting.

### Exercise 13 — Permit Conservation in Intermediate States

Capacity C=4; a producer acquired `empty_slots` yet has not enqueued or released `filled_slots`. Does `empty_slots+filled_slots=4` always hold?

**Answer:** Not if summing only **available permits** while ignoring permits currently held by the producer. Summing to C holds only at quiescent points with zero in-flight reservations in the simple model. Full analysis counts permits held mid-step.

### Exercise 14 — Timeout Is Not EOF

A consumer waits 0.5 s for an item and times out; a producer appends an item at 0.6 s. Can the consumer conclude all producers stopped?

**Answer:** No. Timeout only reports the predicate was untrue during the wait window. It says nothing about **future jobs**. Knowing termination requires a protected `closed` flag or producer-count/terminal-state protocol.

### Exercise 15 — Deadlines in Loops

A worker resets a 1-second timeout on every wakeup. After 100 useless wakeups, is maximum wait time still 1 second?

**Answer:** No. Resetting the full timeout each iteration can stretch total wait dramatically. Compute a **shared deadline with a monotonic clock** and pass remaining time each wait, or use a contract-appropriate timed `wait_for`.

### Exercise 16 — Deadlock with Two Mutexes

Thread A acquires X then waits for Y; thread B acquires Y then waits for X. Propose a protocol fix breaking this cycle.

**Answer:** Enforce a global order: every task needing both acquires **X before Y**, then releases properly. Try-lock/rollback or shrinking concurrent lock holdings also helps. Timeouts help only if timeout paths **release resources and recover state** cleanly.

### Exercise 17 — Starvation vs. Deadlock

One worker keeps failing to acquire a permit, while other workers repeatedly acquire/release and finish work. Is this a system-wide deadlock?

**Answer:** Not necessarily. The system progresses, yet that specific worker suffers **starvation**. Not all semaphores promise fairness/FIFO; use scheduling or priority policies if bounded waiting is required.

### Exercise 18 — `ready` Flag and `notify`

A producer sets `ready=True` unlocked and calls notify. A consumer checks `ready` under a different lock. Why is this program hard to prove correct?

**Answer:** Predicate updates and checks do not share the same synchronization protocol, risking race/visibility issues and lost wakeups. Use **one lock guarding shared state**, with `condition.wait` waiting under that lock; or use an atomic/event with appropriate contracts if only a single flag is needed.

### Exercise 19 — Events Differ from Semaphores

A producer calls `Event.set()` ten times before a consumer waits. Can the consumer acquire ten permits via `Event.wait()`?

**Answer:** No. An Event represents a **state flag**; repeated `set()` calls while already set do not mint ten tokens. To count ten jobs, use a counting semaphore or a queue storing individual items per protocol.

### Exercise 20 — Barrier

Three workers must finish phase A before any enters phase B. Which primitive fits? What if one worker crashes before reaching the barrier?

**Answer:** A 3-party Barrier fits. If one worker never arrives, the other two can wait forever without timeout/broken-barrier handling. Error and cancellation policies are needed so the system does not hang.

### Exercise 21 — `asyncio.Semaphore` and Task Count

A program creates 100,000 coroutines, each entering `asyncio.Semaphore(10)`. Does it ensure only 10 coroutines exist in memory?

**Answer:** No. The semaphore bounds how many tasks **occupy the acquired region** concurrently. All 100,000 coroutines/tasks can still be allocated and waiting; bound creation using queues or fixed worker pools.

### Exercise 22 — Quotas Across Four Processes

A web service runs four worker processes, each creating a 5-permit semaphore for API calls. Is the service-wide quota guaranteed to be 5?

**Answer:** No. If semaphores are independent, **up to ~20 concurrent calls** can happen across local configs. A cluster/service-wide quota needs shared coordination or upstream/gateway rate enforcement.

### Exercise 23 — Queue Drained Yet Jobs Incomplete

Queue depth=0, yet three workers are actively processing and have not saved results. Can we report "all jobs finished"?

**Answer:** No. An empty queue means zero items **waiting for pickup**; **in-flight jobs** remain. Track acks, completed/failed statuses, and retries separately. In-memory `task_done`/`join` must also match exact contracts and never replace durable DB commits.

### Exercise 24 — Throughput Analysis

Three permits guard a grading API; each call holds a permit for 0.25 s on average. Producers submit a steady 20 jobs/s. Ignoring overhead, what is ideal API-call capacity and what happens to the queue?

**Answer:**

\[
\mu\approx\frac{3}{0.25}=12\text{ jobs/sec}.
\]

At a sustained 20 jobs/s arrival rate, generation exceeds consumption: backlog grows ~8 jobs/sec until the bounded queue fills and exerts **backpressure** or rejects work. Adding permits helps only if upstream has capacity; measure latency, service limits, and errors.

### Exercise 25 — Distributed Lease Contracts

Client A gets a lease with token 41 and pauses. Lease expires; B gets token 42 and writes data. A wakes and sends a write with token 41. Did TTL alone ensure safety?

**Answer:** No. A can keep mutating past lease expiry unless the target rejects it. A **fencing token** checked by the target resource rejects stale tokens relative to observed order, paired with lease/ownership and consistency assumptions.

### Exercise 26 — Fixing a Hanging Shutdown

A consumer thread runs `while True: sem.acquire(); item=pop(); process(item)`. Coordinator merely sets `stop=True` and joins the consumer when the queue is empty and `sem` has zero permits. Why can `join` hang?

**Answer:** The consumer sleeps inside `sem.acquire`, never woken by `stop=True`. Use an explicit shutdown protocol such as matching poison pills, a separate wakeup event, timed acquires checking the flag, or queue abstractions supporting close/shutdown. Never hack around it by releasing fake permits and popping an empty queue **without distinguishing shutdown**.

## 26. Summary and Key Principles

**Semaphores** and **condition variables** both coordinate tasks, yet solve different halves of concurrency:

\[
\boxed{
\begin{aligned}
\text{Semaphore:}\;&\text{grant/count permits per protocol},\\
\text{Condition:}\;&\text{wait on predicates over shared state},\\
\text{Mutex:}\;&\text{protect critical sections and state invariants}.
\end{aligned}
}
\]

Semaphores fit bounding concurrent calls to quota-limited resources, while conditions pair with mutexes to wait for **queue non-empty, queue space available, task readiness, or shutdown**. With conditions, always check predicates inside **`while`/`wait_for`**, because notifications are not stockpiled like permits and waiters can wake after state has changed.

The **producer–consumer** model highlights both safety and liveness. Bounded queues must preserve \(0\leq q\leq C\); semaphores must grant at most N rights; locks must release on errors; notifications must fire when predicates flip; and waiters need exit paths on close. A program violating zero invariants can still **stall forever** from deadlock, starvation, or missed wakeups.

In real systems, separate **the protected resource** from **signaling mechanisms** and **business state**. Queue capacity differs from worker count and backend permits. Single-process primitives do not enforce cluster-wide bounds. Timeouts do not prove remote actions never happened; taking a job from a queue does not mean it processed and committed.

When choosing solutions, ask in turn: **"Which predicate must hold?", "Which lock protects that state?", "Who can flip the predicate?", "Do waiters release the right locks?", "Who wakes waiters on state change or shutdown?", "Are permits returned on every error path?", "What are the fairness and deadline rules?"**, and **"Is there durability/ack if processes die?"**

Answering these cleanly lets you build concurrent programs that are **safe, live, and fault-tolerant**, from in-memory queues up to network services, databases, and distributed job systems.