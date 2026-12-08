# Critical Sections, Locks, and Maintaining Shared Data Invariants

A course registration system has only **one seat left**, yet two learners click enroll at nearly the same instant. Both requests read "1 seat available." If each request checks and writes its result without coordination, the system may confirm **two enrollments for the same seat**. This bug is not in the subtraction `1 - 1`, but in **how operations interleave** across tasks sharing data.

To prevent the bug, identify the **data invariants** that must always hold at observable points; group dependent operations into a **critical section**; and use mechanisms like **mutexes, transactions, atomic operations, message passing**, or **ownership management** so every task obeys the same protocol.

This topic belongs to the **Concurrency and Parallelism** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. Concepts connect directly to program logic and specifications, data structures, memory, operating systems, database transactions, network APIs, and testing correctness of multi-task systems.

## Learning Objectives

After this lesson, you can:

1. Distinguish **concurrency** (interleaved/progressing tasks) from **parallelism** (simultaneous execution across multiple processing units).
2. Recognize **race conditions**, **data races**, **lost updates**, **check-then-act**, and broken invariants.
3. Describe accurately **critical sections**, **mutual exclusion** requirements, what must be protected, and what happens when locks are overly broad.
4. Write Python examples using `threading.Lock` and `Condition` with proper protocols.
5. Design **transfer/booking/multi-field update** operations preserving invariants even under exceptions or multiple threads.
6. Distinguish **atomicity**, **visibility**, **ordering**, **happens-before**, and understand why an increment is not implicitly atomic.
7. Explain tradeoffs among **mutexes, spinlocks, semaphores, reader–writer locks, recursive locks, and atomic/CAS**.
8. Identify **deadlocks, livelocks, starvation, priority inversion**, and prevention methods.
9. Compare **in-process locks** with **DB transactions** and coordination across **multiple processes/machines**.
10. Create plans to test correctness, performance, and contention bugs rather than relying on one run that "looks okay."

## 1. Concurrency and Parallelism Create Different Execution Orders

Suppose two tasks A and B must update shared data. On one core, the OS or runtime can **interleave** instruction slices; on multiple cores, they can execute **in parallel**.

~~~text
One core, interleaved:
Time --->       A1  A2  B1  B2  A3  B3

Two cores, potentially parallel:
Core 0:        A1  A2  A3
Core 1:        B1  B2  B3
~~~

Issues do not appear only on multi-core machines. **A single core where a task is preempted or yields between two operations** causes similar bugs. Conversely, two tasks running simultaneously that **do not share mutable state** may need no mutexes to protect each other's data.

### 1.1. Which Units Can Interleave?

| Context | Tasks that can interleave | Who schedules? |
| --- | --- | --- |
| Multiple OS threads | Instructions of threads sharing data | OS and processor |
| Coroutines in an event loop | Execution segments between yield points like `await` | Runtime/event loop |
| Multiple processes | Accesses to shared memory, files, DB, or IPC | OS, data systems |
| Multiple servers | Requests hitting the same DB, queue, or service | Distributed/DB protocols |

**A locking mechanism protects only participants following that exact mechanism.** `threading.Lock` in one Python process does not stop another process from updating the same DB row.

### 1.2. Execution Order Cannot Be Inferred from Screen Print Order

In multithreaded programs, logs may be buffered, written via separate paths, or stamped with different clocks. Log line A appearing before B **does not prove** all of A's data operations ran before B. When investigating races, trace synchronization mechanisms and causal edges, not just text order in logs.

## 2. What Is Shared Data?

Shared data is **state accessible to two or more tasks**, especially when at least one task can **mutate** it.

Examples:

- A `dict` cache shared across threads.
- A counter of processed requests.
- A list of pending orders.
- An account object containing `balance` and transaction history.
- A database row updated by multiple API instances.
- A shared file written by two processes.

Do not equate "shared data" with "global variables." An object passed into **two threads**—even if created as a function's local variable—becomes shared state if both hold references to it.

### 2.1. Sharing to Read Differs from Sharing to Mutate

Two tasks concurrently reading an **immutable** structure have no write conflict between themselves. Yet if a third task can alter the structure, readers still need a consistency contract with the writer: locks, immutable snapshots, versions, or primitives with suitable semantics.

**Not every read is automatically safe** merely because it does not mutate data.

### 2.2. Define Object Boundaries and Owners

A sound system should answer:

1. Which tasks may **read** the data?
2. Which tasks may **write**?
3. Who is responsible for maintaining **invariants**?
4. When is the data created and when does its lifetime end?
5. What mechanism ensures tasks only observe valid states?

If answers are vague, slapping a lock on an arbitrary line is usually **not enough to fix the bug**.

## 3. Race Condition: Outcome Depends on Interleaving Order

A **race condition** occurs when correctness or outcome depends on the order/timing of operations, while the program does not guarantee the required order.

Counter example:

~~~text
Suppose counter = 10

Thread A                 Thread B
read counter = 10
                         read counter = 10
local_A = 10 + 1
                         local_B = 10 + 1
write counter = 11
                         write counter = 11

Result: 11, instead of 12.
~~~

This is a **lost update**: two updates both rely on **the same stale value**, and one result overwrites the effect of the other.

### 3.1. Is `counter += 1` Really One Indivisible Operation?

At the source level, `counter += 1` looks short. Yet its logic is typically:

1. Read current value.
2. Compute new value.
3. Write back result.

The system can interleave another task **between these steps**. Even if a CPU provides a memory-increment instruction, that instruction **does not automatically satisfy** all language synchronization/atomicity semantics and data-sharing protocols.

### 3.2. Races Are Not Only "Wrong Addition"

Two requests claiming the last item:

~~~text
stock = 1

A: sees stock > 0  -> plans to order
B: sees stock > 0  -> plans to order
A: writes stock = 0 -> reports order success
B: writes stock = 0 -> reports order success
~~~

Final `stock` looks **non-negative**, yet the system confirmed **two orders for one unit of stock**. If you only check `stock >= 0`, you miss the bigger bug: **total confirmed orders do not match initial inventory**.

## 4. Data Invariants: Truths That Must Stay True

An **invariant** is a state proposition that must hold at observable points specified by the design.

Example warehouse without restocking during a session:

\[
\text{stock}+\text{confirmed\_orders}=\text{initial\_stock}.
\]

If initially 1 item exists:

\[
\text{stock}=1,\quad \text{confirmed\_orders}=0.
\]

After **one** successful order transaction:

\[
\text{stock}=0,\quad \text{confirmed\_orders}=1.
\]

The state \(\text{stock}=0,\;\text{confirmed\_orders}=2\) **violates the invariant**, even though `stock` itself is non-negative.

### 4.1. Local Invariants vs. Cross-Field Invariants

| Type | Example | Requirement |
| --- | --- | --- |
| Single field | `balance >= 0` | Never spend past balance |
| Across two fields | `sold + stock == initial` | Update both fields consistently |
| Across multiple objects | Sum of two account balances unchanged on internal transfer | Synchronize related accounts together |
| Ordering | Order ID never confirmed twice | Unique/atomic recording |
| Lifecycle | Closed connection handle must not be reused | Synchronize resource state |

**A separate lock per field** may fail to preserve invariants spanning **multiple fields** if operations remain split.

### 4.2. Preconditions, Postconditions, and Invariants

For `reserve_one()`:

- **Precondition:** stock is a non-negative integer; internal fields are consistent.
- **Success postcondition:** `stock` drops by 1; `confirmed_orders` rises by 1.
- **Out-of-stock failure:** state unchanged.
- **Invariant:** sum equals initial stock; never return success twice when only one unit exists.

This contract is far clearer than a vague demand to "put a lock on it."

## 5. What Is a Critical Section?

A **critical section** is a segment operating on shared state where the design requires other tasks **not to interleave in ways that break correctness**.

For inventory, this logic must be treated as **one unit**:

~~~text
if stock > 0:
    stock = stock - 1
    confirmed_orders = confirmed_orders + 1
    return SUCCESS
else:
    return SOLD_OUT
~~~

If two threads can interleave right between **check** and **update**, the policy "sell only when in stock" ceases to hold.

### 5.1. Mutual Exclusion

**Mutual exclusion** means at most one participating task at a time may execute inside the critical section protected by the same mutex protocol.

~~~mermaid
flowchart LR
    A["Thread A"] --> L["Mutex: single owner"]
    B["Thread B"] --> L
    C["Thread C"] --> L
    L --> CS["Critical section: check and update"]
    CS --> U["Unlock"]
    U --> N["Another task can acquire lock"]
~~~

This is a **conceptual** diagram: in reality one owner enters while other tasks wait or receive lock-acquisition failure.

### 5.2. Mutual Exclusion Does Not Automatically Prove All Invariants

If code under a mutex computes wrongly—e.g., letting `stock` go below 0—the lock merely **runs buggy code sequentially**. Correctness requires simultaneously:

1. Specifying invariants.
2. Updating in ways that preserve invariants.
3. Properly synchronizing every relevant read/write path.
4. Handling errors and resource lifecycles properly.

### 5.3. Lock Broadly Enough, Not Unnecessarily Long

Suppose there are three steps:

1. Parse an independent JSON payload (no shared data).
2. Check and update `stock` (critical section).
3. Build a response string from saved local results.

Usually only **step 2** needs the `stock` mutex. Holding the lock during network API calls or DB waits blocks other operations much longer, increasing contention and deadlock risk.

**Never "shorten" a lock by pushing the check outside**, if that check is part of the protected condition.

## 6. Illustrating the Booking Bug in Python with Deterministic Alignment

In Python, do not rely on `sleep(0.001)` hoping to trigger a race: results vary inconsistently across runs. The following uses `threading.Barrier` to force both threads to **read initial state together** before updating. This is an **intentionally broken exercise**.

~~~python
import threading

stock = 1
confirmed = []
barrier = threading.Barrier(2)


def reserve_wrong(name: str) -> None:
    global stock
    observed = stock
    if observed > 0:
        barrier.wait(timeout=5)
        stock = observed - 1
        confirmed.append(name)


threads = [
    threading.Thread(target=reserve_wrong, args=("A",)),
    threading.Thread(target=reserve_wrong, args=("B",)),
]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()

assert stock == 0
assert len(confirmed) == 2
assert stock + len(confirmed) != 1  # Invariant broken!
~~~

**Explanation:**

- Both threads read `stock=1` before the `Barrier`.
- The Barrier ensures both reached the point; each continues with its **stale copy** `observed=1`.
- Both write `stock=0` and report success.
- One product exists yet two confirmations occur.

**Note:** the example includes a timeout so it does not wait forever if one thread fails to reach the barrier; under heavy system load or environment errors, `BrokenBarrierError` can occur. This snippet illustrates forcing a buggy interleaving, **not a business pattern for production**. There is no claim this code was executed as an automated test.

### 6.1. Do Not Use the GIL to Skip Locks

Traditional CPython commonly has a **Global Interpreter Lock (GIL)** in standard builds, yet it **does not turn** a multi-step business check–update sequence into an atomic transaction. Threads can switch at allowed points and many library operations release the GIL; other Python configs/implementations also exist.

**Correct code must rely on synchronization protocols**, never on guessing that a Python line "looks indivisible."

## 7. Fixing with a Mutex: Single Check-and-Update

~~~python
import threading


class Inventory:
    def __init__(self, initial_stock: int) -> None:
        if type(initial_stock) is not int or initial_stock < 0:
            raise ValueError("stock must be a non-negative integer")
        self._initial = initial_stock
        self._stock = initial_stock
        self._confirmed: list[str] = []
        self._lock = threading.Lock()

    def reserve_one(self, order_id: str) -> bool:
        # Critical section covers the check and all related updates.
        with self._lock:
            if self._stock == 0:
                return False
            self._stock -= 1
            self._confirmed.append(order_id)
            return True

    def snapshot(self) -> tuple[int, list[str], int]:
        with self._lock:
            return self._stock, list(self._confirmed), self._initial


inventory = Inventory(1)
results = []
result_lock = threading.Lock()


def place_order(order_id: str) -> None:
    accepted = inventory.reserve_one(order_id)
    with result_lock:
        results.append((order_id, accepted))


threads = [
    threading.Thread(target=place_order, args=(name,))
    for name in ("A", "B")
]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()

stock, orders, initial = inventory.snapshot()
assert stock == 0
assert len(orders) == 1
assert stock + len(orders) == initial == 1
assert sum(accepted for _, accepted in results) == 1
~~~

### 7.1. The Lock Protects Both Related Fields

In this example, **the same mutex** protects `_stock` and `_confirmed`. Readers using `snapshot()` also acquire the mutex, so they never see state between decrementing stock and appending the order.

This matters: if writers use the mutex while readers read `_stock` and `_confirmed` directly unlocked, readers can observe **half-updated state** or inconsistent snapshots.

### 7.2. Expose Only Snapshots, Not Mutable Internal Lists

`snapshot()` returns `list(self._confirmed)` instead of returning the internal list directly; callers cannot corrupt inventory order history by calling `append` on the returned snapshot.

This combines **encapsulation**, **contractual copying**, and **synchronization**. Locks cannot protect invariants if external code holds mutable references to internal objects and bypasses the lock.

### 7.3. Scope Limits of the Example

This example uses **one object in one process**, with no DB, no retries, no duplicate `order_id` checks, and no persistence across restarts. `Inventory` is not a complete e-commerce system. Across multiple API processes, rely on **DB transactions/constraints** or cross-process consistency mechanisms.

## 8. Invariants Must Hold at Observable Boundaries

Suppose a transaction transfers 30 from account A to B:

\[
A+B=100
\]

with initial state:

\[
A=70,\quad B=30.
\]

After successful transfer:

\[
A=40,\quad B=60.
\]

Yet if the two update steps are separated and observed midway:

~~~text
Before:  A=70, B=30, total=100
Step 1:  A=40, B=30, total=70   <- intermediate state
Step 2:  A=40, B=60, total=100
~~~

If the application **promises** total funds always equal 100 for every consistent read, Step 1's intermediate state must never be **exposed** to observers outside the transaction.

### 8.1. Not Every Internal Intermediate State Is Forbidden

An implementation may write A first then B while holding a lock spanning both steps, provided:

- No code outside the protected region reads intermediate state.
- All update paths obey the same contract.
- If an error happens, there is a way to **roll back or complete** so invariants are restored before exposing state.

Conversely, if safety demands **the invariant is never violated even internally**, choose a different operation or state representation. **Invariants must state timing and observer perspective.**

### 8.2. Linearization Point

In many concurrent data structures, we want each operation to appear **as if executed at a single instant** between invocation and return. That conceptual instant is the **linearization point**, tied to **linearizability**.

For a check–decrement operation enclosed in a mutex, updates are serialized in lock-ownership order when all operations follow the same protocol. Still, **an in-memory update does not automatically turn a multi-service flow into a linearizable transaction**.

## 9. Atomicity, Visibility, and Memory Ordering

Three frequently conflated terms:

| Property | Question | Example issue |
| --- | --- | --- |
| **Atomicity** | Is the operation observed as an indivisible step per contract? | Lost update in read–modify–write |
| **Visibility** | Does one task see another's new value, and under what rules? | Reader keeps seeing stale state |
| **Ordering** | Can operations be reordered/observed differently within allowed limits? | Reading ready flag yet seeing stale data |

Compilers, runtimes, and CPUs may apply optimizations or reorderings permitted by **the language and ISA memory models**. Correctness cannot be proved solely from source-code line order.

### 9.1. Happens-Before

**Happens-before** is a relation within a **specific memory model** expressing which operations are ordered and carry visibility effects per the rules. A common example: **unlocking** a mutex in one thread synchronizes with a subsequent **successful lock** of the same mutex, under the corresponding language/runtime guarantees.

This lets us reason that when thread B acquires the lock after thread A releases it, B observes updates performed inside A's critical section per the memory contract.

### 9.2. A Mutex Is Not Merely "a Boolean Variable"

A real mutex must simultaneously guarantee:

- Ownership acquisition/release rules.
- Preventing two owners from entering the critical section concurrently.
- Required memory ordering rules for sharing state properly.
- Behavior on contention, cancellation, timeouts, or errors per API.

Replacing a mutex with `locked = True` using non-atomic reads/writes **does not provide the same guarantees**.

## 10. Acquire and Release: Placing Boundaries Properly

A typical lock API provides:

~~~text
lock.acquire()
try:
    # Read/write shared data as a logical transaction.
finally:
    lock.release()
~~~

In Python, `with lock:` is usually cleaner and clearer:

~~~python
with lock:
    update_shared_state()
~~~

If an exception occurs inside `update_shared_state()`, the context manager **releases the mutex** per protocol. However, that guarantees **lock release only**, not automatic **rollback** of data changes written before the exception.

### 10.1. Exception Safety and Invariants

Suppose inside a critical section:

~~~text
balance_A -= amount
    -> exception occurs
balance_B += amount never ran
~~~

The lock releases cleanly yet the data is **out of balance**. To stay safe:

- Validate inputs and error-prone conditions **before** mutating.
- Prepare new values in local variables.
- **Commit** state only after all prerequisites succeed.
- Or use a transaction/rollback mechanism when updating multiple resources.

**Exception safety** and **mutual exclusion** complement each other rather than replacing each other.

### 10.2. Locks Must Cover Every Access Path

If `set_balance` acquires the mutex while `get_balance` reads multiple fields without the mutex, readers can still observe inconsistent state. The rule "every access to protected state obeys the same protocol" must be part of the **class/module contract**.

## 11. Safe Money Transfer in One Shared Object

Let us design an example with **one process** and **one Ledger object**. One mutex protects all balances; every transfer must preserve total funds.

~~~python
import threading


class Ledger:
    def __init__(self, initial: dict[str, int]) -> None:
        if not initial:
            raise ValueError("At least one account is required")
        if any(type(value) is not int or value < 0 for value in initial.values()):
            raise ValueError("Balances must be non-negative integers")
        self._balances = dict(initial)
        self._initial_total = sum(initial.values())
        self._lock = threading.Lock()

    def transfer(self, source: str, target: str, amount: int) -> bool:
        if type(amount) is not int or amount <= 0:
            raise ValueError("Transfer amount must be a positive integer")
        if source == target:
            raise ValueError("Must choose two distinct accounts")

        with self._lock:
            if source not in self._balances or target not in self._balances:
                raise KeyError("Account does not exist")
            if self._balances[source] < amount:
                return False

            new_source = self._balances[source] - amount
            new_target = self._balances[target] + amount
            # All checks above completed. Commit both while holding the lock.
            self._balances[source] = new_source
            self._balances[target] = new_target
            return True

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return dict(self._balances)

    def invariant_holds(self) -> bool:
        with self._lock:
            return (
                all(amount >= 0 for amount in self._balances.values())
                and sum(self._balances.values()) == self._initial_total
            )


ledger = Ledger({"A": 70, "B": 30})
assert ledger.transfer("A", "B", 30) is True
assert ledger.snapshot() == {"A": 40, "B": 60}
assert ledger.transfer("A", "B", 100) is False
assert ledger.invariant_holds()
~~~

### 11.1. Why One Lock for Both Accounts?

If you lock A only to subtract and unlock, then lock B to add, a reader can see total funds temporarily drop between steps. Because the invariant **spans both accounts**, the critical section must protect all data participating in the invariant.

### 11.2. Model Boundaries

This is an educational example of **in-memory integer balances**, not a banking system. It lacks:

- Durability across crashes.
- Multi-process transactions.
- Audit logs and regulatory rules.
- Network duplicate-submission protection.
- Limits, fees, and multi-currency arithmetic.

Preserving balances across multiple API instances and server failures requires **durable storage transactions**, not merely in-app mutexes.

## 12. What Must Be Treated as One Operation?

A **critical section** does not necessarily map to one function, one statement, or one data row. It corresponds to the **logical boundary of an operation**.

For example, booking a ticket includes:

1. Check seat availability.
2. Mark seat held.
3. Record holder ID.
4. Record hold expiration time.

If the system exposes step 2 before step 3 has an owner, data becomes confusing or breaks invariants. Clarify: **must holding a seat be observed as one unit, or are specific intermediate states valid?**

### 12.1. Cases Where Locking the Whole Algorithm Is Unnecessary

Pathfinding inside an **immutable graph snapshot** can run independently across many threads. If only a counter of total solved problems needs updating, the critical section may need to wrap only the counter.

**Design tip:** separate **reading immutable data**, **local computation**, and **committing shared state** to shrink lock hold duration while staying correct.

## 13. Mutexes: Properties, Protocols, and Limits

A **mutex** (*mutual exclusion lock*) generally ensures at most one owner occupies the protected region at a time. APIs and representation of ownership, fairness, timeouts, or errors depend on language and OS.

### 13.1. Acquiring and Releasing a Mutex

A typical protocol:

~~~text
acquire mutex
    read protected state
    check conditions
    update all related state
release mutex
~~~

When multiple threads contend for the lock, one enters while others wait or receive lock failure depending on the API.

### 13.2. One Mutex Can Protect Multiple Variables

Do not automatically create one mutex per **variable**. Group by **invariants**:

~~~text
Lock order_state
    protects: stock, confirmed_orders, next_order_id
    invariant: stock + confirmed_orders = initial
    invariant: next_order_id never issues duplicates
~~~

On the other hand, one global lock protecting **unrelated data** destroys concurrency. Design requires finding the right granularity.

### 13.3. Do Mutexes Guarantee FIFO Fairness?

Not every mutex promises strict arrival-order serving. A thread can wait a long time depending on scheduler and mutex policy; hence **mutual exclusion does not imply starvation-freedom**.

If FIFO or bounded wait times are required, pick and verify a primitive **with a suitable contract**, rather than assuming any mutex satisfies it.

### 13.4. Who May Unlock?

Many mutex APIs have **thread ownership** and require only the owner to unlock; some lock types or semaphores behave differently. Unlocking a lock you do not own can raise errors or trigger invalid API behavior.

**Do not pass a mutex handle across an API boundary for another thread to unlock unless the contract allows it.**

## 14. Spinlocks: Waiting by Tight Polling

A **spinlock** is a mechanism where a waiter repeatedly tries to acquire the lock instead of sleeping/blocking like a blocking mutex.

~~~text
while lock is busy:
    retry
~~~

This loop burns CPU while waiting. It can be useful when critical sections are tiny, the execution path cannot sleep/block in that environment, or sleep/wakeup cost exceeds expected wait time.

Spinning is harmful when the owner gets descheduled, locks are held across slow I/O, or contention thread count is huge. **The snippet above is pseudocode:** a valid spinlock requires atomic primitives and proper memory ordering, not polling an unsynchronized ordinary variable.

A mutex implementation may combine brief spinning with sleeping. **There is no rule that spinlocks always beat mutexes**; measure across core counts, load, and hold durations.

## 15. Semaphores Differ from Mutexes

A **semaphore** maintains a count of **permits** per protocol. A **counting semaphore** lets at most k concurrent tasks pass the wait point; a **binary semaphore** caps at one permit yet does not necessarily carry mutex ownership semantics.

| Primitive | Typical goal | What it does not automatically ensure |
| --- | --- | --- |
| **Mutex** | Protect critical section exclusively | Logical correctness, strict fairness |
| **Semaphore(k)** | Cap concurrent tasks using a resource | Safe shared mutation among those tasks |
| **Event/condition** | Signal or wait for a condition | Condition staying true when task wakes |
| **Atomic variable** | Read/update a single value per memory model | Multi-variable transactions |

### 15.1. Capping Concurrent Requests

~~~python
import threading

limit = threading.BoundedSemaphore(value=3)


def use_connection(work) -> None:
    with limit:
        work()  # Caps concurrency only; does not protect data inside work.
~~~

If three threads mutate **one shared variable** inside `work`, a semaphore with three permits **provides zero mutual exclusion** on that variable. Use another protocol, or remove shared mutation.

### 15.2. A Semaphore Is Not a Complete Connection Pool

A semaphore caps **concurrent usage permits**. A connection pool must also manage connection lifecycles, broken connections, reuse, timeouts, and returning resources. Adding a semaphore alone does not fulfill pool requirements.

## 16. Condition Variables: Waiting Without Holding the Lock

A **condition variable** lets tasks wait for a **predicate** on shared state without busy-waiting. The essence is `wait()`:

1. Called while the waiter **holds the associated lock**.
2. **Atomically releases the lock and puts the task to sleep** per protocol.
3. Upon waking, **re-acquires the lock before returning**.
4. The waiter must **recheck the predicate**.

### 16.1. Why Must You Use a `while` Loop?

~~~python
with condition:
    while not predicate():
        condition.wait()
    consume_ready_state()
~~~

Never replace `while` with a one-time `if` when the predicate might become false again. **Spurious wakeups** occur in some APIs/environments; multiple consumers can wake and an earlier consumer can grab the resource first; or state may change before the waiting thread regains the lock.

**Notify means "recheck the condition,"** not "the condition is guaranteed true forever."

### 16.2. Notify Does Not Immediately Yield the Lock

A thread calls `notify()` while holding the condition lock; woken waiters may still wait for the notifying thread **to release the lock**. Thus "notified" does not mean the consumer runs instantly.

### 16.3. Lost Wakeups and Broken Protocols

If a thread checks `queue.empty()` **outside the lock** and then calls `wait()`, a producer can insert data and notify **between those two actions**. The consumer risks waiting **after the signal**, even though the queue already has data.

The proper protocol is **checking the predicate and entering wait under the same condition lock**.

## 17. Example Bounded Queue with Condition

A queue with **capacity** avoids unbounded memory usage. Producers wait when full; consumers wait when empty.

~~~python
from collections import deque
from threading import Condition


class BoundedQueue:
    def __init__(self, capacity: int) -> None:
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        self._capacity = capacity
        self._items = deque()
        self._closed = False
        self._cv = Condition()

    def put(self, item) -> None:
        with self._cv:
            while len(self._items) >= self._capacity and not self._closed:
                self._cv.wait()
            if self._closed:
                raise RuntimeError("Queue is closed")
            self._items.append(item)
            self._cv.notify_all()

    def get(self):
        with self._cv:
            while not self._items and not self._closed:
                self._cv.wait()
            if not self._items:
                raise EOFError("Queue is closed and empty")
            item = self._items.popleft()
            self._cv.notify_all()
            return item

    def close(self) -> None:
        with self._cv:
            self._closed = True
            self._cv.notify_all()

    def snapshot(self) -> tuple[int, bool]:
        with self._cv:
            return len(self._items), self._closed
~~~

### 17.1. Invariants

\[
0\le \text{len(queue)}\le\text{capacity}.
\]

- `put` adds only when space remains and not closed.
- `get` takes only when items exist.
- After `close`, no new items can be added.
- Consumers can **drain remaining items** after `close`, after which `get` raises `EOFError`.
- All changes to `_items`/`_closed` are protected by the **same Condition lock**.

### 17.2. Signaling EOF Unambiguously

This example signals EOF via an exception. If using `None` as a sentinel, specify `None` **can never be valid data**, or use a dedicated sentinel object.

### 17.3. `notify_all` vs. `notify_one`

The example uses `notify_all` for clarity when both producers and consumers can wait **on the same Condition**. This wakes multiple threads that may then sleep again, adding cost. High-performance designs often use two Conditions or battle-tested queue primitives.

### 17.4. Prefer Standard Library Primitives

Python provides `queue.Queue(maxsize=...)` with cross-thread synchronization built in. Unless implementing a queue as an exercise, using standard library primitives and reading their close/shutdown contracts per runtime version is usually safer than hand-rolling one.

## 18. Reader–Writer Locks: Many Readers, One Writer

Some environments provide a **reader–writer lock (RW lock)**:

- Multiple readers may read concurrently if no writer holds/waits per policy.
- A writer requires **exclusive** access when modifying data.

~~~text
R1 ─┐
R2 ─┼── read concurrently during read phase
R3 ─┘
W  ───── write exclusively during write phase
~~~

### 18.1. Why Can a Simple Mutex Still Be Better?

RW locks carry bookkeeping overhead for tracking readers/writers; when critical sections are short or contention is low, a plain mutex can be faster and easier to verify.

### 18.2. Reader or Writer Starvation

Reader-preferring policies can starve writers indefinitely if readers arrive continuously. Writer-preferring policies can delay readers. **No universal fairness applies** to all RW locks; inspect the specific API.

### 18.3. Multi-Field Snapshots

If a snapshot spans two related fields, readers should hold the **read lock across the whole snapshot**, not read A, unlock, and read B. A writer could change state between the two reads, producing a snapshot that never existed at any logical instant.

## 19. Atomic Operations and Compare-and-Swap (CAS)

An **atomic variable** offers operations with atomicity guarantees per language/runtime, such as **atomic load/store**, **fetch-add**, and **compare-and-swap**.

### 19.1. Atomic Counter in C++

~~~cpp
#include <atomic>

std::atomic<long long> completed_jobs{0};

void job_finished() {
    completed_jobs.fetch_add(1, std::memory_order_relaxed);
}

long long count_jobs() {
    return completed_jobs.load(std::memory_order_relaxed);
}
~~~

`memory_order_relaxed` can make sense here if you only need an **independent counter**, not using the counter value as a signal that other data is ready. `fetch_add` ensures atomic increments on this variable, yet `relaxed` adds no synchronization for other objects.

If `completed_jobs == 10` is treated as "10 results in another buffer are ready to read," this snippet is **insufficient** to guarantee memory publication.

### 19.2. CAS Check-and-Write Atomically

~~~text
old = atomic_load(state)
new = compute(old)
CAS(state, expected=old, desired=new)
    if state still equals old -> write new and return success
    if state changed         -> fail, re-read or handle conflict
~~~

CAS enables building certain algorithms without traditional mutexes, yet still demands rigorous reasoning about **progress, memory ordering, and memory reclamation**.

### 19.3. The ABA Problem

Thread A reads state `A`. Thread B mutates `A → B → A`. When A attempts CAS, the value equals `A` again, so CAS can succeed even though state changed in between. This is the **ABA problem**; solutions include **version tags**, hazard pointers, or epoch reclamation depending on the algorithm.

**Lock-free does not mean immune to lifetime bugs.** A flawed CAS algorithm can introduce use-after-free or lost updates harder to diagnose than a normal mutex.

## 20. C++: Mutexes and Correctness Under the Memory Model

~~~cpp
#include <cstdint>
#include <mutex>

class SafeCounter {
private:
    std::mutex mu_;
    std::int64_t value_ = 0;

public:
    void increment() {
        std::lock_guard<std::mutex> guard(mu_);
        ++value_;
    }

    std::int64_t snapshot() {
        std::lock_guard<std::mutex> guard(mu_);
        return value_;
    }
};
~~~

`std::lock_guard` acquires the lock on construction and releases it on scope exit. During stack unwinding from a C++ exception, the guard still unlocks the mutex. **That does not automatically roll back** data changes already written before the exception.

### 20.1. Data Races in C++ Are Semantic Errors

Two threads accessing **the same memory location** with at least one write, non-atomically and without appropriate synchronization, cause a **data race**, triggering **undefined behavior** under the C++ memory model.

Never assume results are "only off by a few units" or that "x86 CPUs have atomic writes" so unsynchronized C++ is valid.

### 20.2. Atomics Do Not Protect Multi-Field Invariants

If A and B are two separate `std::atomic<int>` variables, each load/store is atomic yet a reader reading A then B can see two different points in time. That does not preserve **A + B = constant** in a single snapshot. Use a shared mutex, an atomically swapped immutable state, or a verified algorithm.

## 21. Reentrant Locks and Nested Calls

A **recursive/reentrant lock** lets the same thread re-acquire the same lock per primitive semantics. For instance, `threading.RLock`:

~~~python
import threading


class CheckedCounter:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._value = 0

    def increment(self) -> None:
        with self._lock:
            self._value += 1
            self._validate()

    def _validate(self) -> None:
        with self._lock:
            assert self._value >= 0
~~~

With `RLock`, calling `increment() → _validate()` can acquire the same lock again **on the same thread** without self-deadlocking on that re-acquisition.

### 21.1. Why Not Always Use RLock?

RLocks add semantic complexity and runtime overhead; sometimes they mask messy class boundaries. Consider separating **public functions that acquire the lock** from **private helpers whose contract expects the caller already holds the lock**, without re-acquiring. Such protocols are often easier to prove correct.

### 21.2. Self-Deadlock with Non-Reentrant Mutexes

~~~text
Thread A: acquire L
    call helper which also acquires L
    helper waits for L held by A
    A cannot release L until helper returns
~~~

If the lock does not support reentrancy and lacks timeouts/cycle exceptions, this causes **self-deadlock**.

## 22. Deadlock: Waiting for Each Other Without Progress

**Deadlock** occurs when a set of tasks cannot make progress because each waits for a resource/condition dependent on another task in the set.

~~~text
Thread A: holds Lock X, needs Lock Y
Thread B: holds Lock Y, needs Lock X
~~~

~~~mermaid
flowchart LR
    A["Thread A holds X"] -->|"Waits for Y"| B["Thread B holds Y"]
    B -->|"Waits for X"| A
~~~

### 22.1. Four Coffman Conditions in the Classic Model

1. **Mutual exclusion:** at least one resource cannot be shared freely.
2. **Hold and wait:** holding one resource while waiting for another.
3. **No preemption:** held resources cannot be forcibly taken away.
4. **Circular wait:** a cycle of tasks waiting for resources held by others in the cycle.

To prevent deadlock in the model, design to **break at least one** condition appropriately. The standard practical technique is enforcing a **consistent lock acquisition order**.

### 22.2. Global Lock Acquisition Order

If every code path acquires **X before Y**, no thread can hold Y while waiting for X, **provided all participants actually obey** the rule.

Other strategies: use one lock for multiple fields sharing an invariant; use `try_lock` with release and retry/backoff; avoid holding locks while calling unknown callbacks; or rely on transactions at the appropriate boundary.

### 22.3. Timeouts Do Not Solve Correctness Automatically

`acquire(timeout=...)` helps avoid waiting forever, yet on failure the program must **roll back, release held locks, report errors, or retry safely**. Simply retrying while two parties keep colliding can plunge the program into **livelock**.

## 23. Money Transfers with Two Mutexes and Fixed Lock Order

If each account has its own mutex, transferring funds must lock **both source and target**. If A→B locks A then B while B→A locks B then A, two threads can deadlock.

An illustrative fix is **ordering by immutable unique account ID**:

~~~python
import threading


class Account:
    def __init__(self, account_id: str, balance: int) -> None:
        if not account_id:
            raise ValueError("ID must be non-empty")
        if type(balance) is not int or balance < 0:
            raise ValueError("balance must be a non-negative integer")
        self.id = account_id
        self.balance = balance
        self.lock = threading.Lock()


def transfer_between(
    source: Account, target: Account, amount: int
) -> bool:
    if source is target or source.id == target.id:
        raise ValueError("Requires two accounts with distinct IDs")
    if type(amount) is not int or amount <= 0:
        raise ValueError("amount must be a positive integer")

    first, second = sorted((source, target), key=lambda a: a.id)
    with first.lock:
        with second.lock:
            if source.balance < amount:
                return False
            source.balance -= amount
            target.balance += amount
            return True
~~~

**Mandatory contract:**

- `Account.id` values are **unique and immutable**.
- All code reading/writing multiple `balance` fields participates in the same lock protocol.
- Nowhere holds a lock and calls another function acquiring locks in reverse order.
- In-memory integer operations here involve no I/O or business failures once writes begin.

### 23.1. Total-Funds Snapshots Also Need Synchronization

Reading balance A under lock A, releasing it, and reading balance B under lock B can observe **two different instants**. To verify total funds at **one logical instant**, readers must acquire relevant locks **in the same order**, or use snapshots/versions/transactions with equivalent guarantees.

### 23.2. Not Directly Applicable Across Multiple Processes

If accounts update across multiple API instances, per-object Python mutexes **have no effect in other processes**. Invariants must then be protected at the **shared storage layer/protocol**.

## 24. Deadlock, Livelock, Starvation, and Priority Inversion

| Phenomenon | Nature | Example |
| --- | --- | --- |
| **Deadlock** | Tasks cannot advance due to a wait/dependency cycle | A holds X waiting for Y, B holds Y waiting for X |
| **Livelock** | Tasks keep retrying/reacting without useful completion | Both release locks and retry identically forever |
| **Starvation** | One task is delayed indefinitely or excessively | Writer never gets lock because readers enter nonstop |
| **Priority inversion** | High-priority task delayed by resource held by low-priority task | H waits for L's lock while M hogs CPU delaying L |

### 24.1. Livelock from Repeated "Yielding"

Two threads hit a conflict, both release locks and retry **in lockstep**, colliding again. Both stay active yet the system makes no progress. Appropriate **backoff** reduces repeated collisions, though is not an unconditional progress proof in every case.

### 24.2. Priority Inheritance

When low-priority L holds a mutex needed by high-priority H, **priority inheritance** temporarily raises L's effective priority so L runs sooner and releases the lock. It does not solve deadlocks, all blocking forms, or data correctness; support depends on the OS scheduler and primitives.

### 24.3. Safety Differs from Liveness

- **Safety:** "bad states never occur," e.g., never issue two tickets for one seat.
- **Liveness/progress:** "useful work can eventually finish" under scheduling and failure assumptions.

An algorithm preserving invariants strictly while starving one thread forever achieves safety yet lacks liveness. Conversely, a blazingly fast algorithm losing orders **fails safety**.

## 25. Async Locks and `await` Points

Multiple coroutines on an event loop can share dicts/objects and switch turns at `await`.

~~~python
import asyncio


class AsyncInventory:
    def __init__(self, stock: int) -> None:
        if type(stock) is not int or stock < 0:
            raise ValueError("invalid stock")
        self._stock = stock
        self._lock = asyncio.Lock()

    async def reserve_one(self) -> bool:
        async with self._lock:
            if self._stock == 0:
                return False
            self._stock -= 1
            return True


async def demo() -> None:
    inventory = AsyncInventory(1)
    a, b = await asyncio.gather(
        inventory.reserve_one(),
        inventory.reserve_one(),
    )
    assert sorted((a, b)) == [False, True]


# When running in a Python script:
# asyncio.run(demo())
~~~

This sample update region **contains no `await`**, so two coroutines in a single-threaded event loop would not interleave between those statements anyway; the lock establishes an **explicit synchronization contract** if the class later adds yield points.

### 25.1. `asyncio.Lock` Does Not Protect Other Threads/Processes

`asyncio.Lock` is for async tasks inside an event loop, **not a general thread-safe or process-safe mutex**. If other threads or processes mutate state, use mechanisms at that sharing tier.

### 25.2. Should You Hold Locks Across Async I/O?

~~~python
# Pseudocode, NOT a recommendation to apply blindly:
# async with lock:
#     await external_api_call()
#     update_local_state()
~~~

Holding a lock across `await` may be necessary in some designs, yet can introduce **head-of-line blocking**, cancellation/timeout risks, and harder progress guarantees. Nor does a local lock **create a distributed transaction** across external APIs.

An alternative pattern:

1. Mark state "in progress" or take a **version token** under lock.
2. Release the lock before I/O if the contract allows.
3. Re-acquire the lock and **verify version/conditions** before committing.

Never move I/O outside a lock while ignoring that data can change during the wait.

## 26. Message Passing and Immutable Data

One way to reduce mutex needs is **not sharing mutable data**:

- Give **immutable snapshots** to read-only tasks.
- **Transfer ownership** so only one worker mutates an object at a time.
- Send **messages** to an owner managing state, rather than letting all threads mutate directly.

~~~mermaid
flowchart LR
    A["Worker A"] -->|"Reserve"| Q["Message queue"]
    B["Worker B"] -->|"Reserve"| Q
    Q --> O["Inventory owner processes sequentially"]
    O --> S["Stock and confirmed orders"]
~~~

### 26.1. Queues Synchronize Across Threads

~~~python
from queue import Queue
from threading import Thread


events = Queue()
results = []


def worker() -> None:
    while True:
        item = events.get()
        try:
            if item is None:  # Sentinel closing the queue per contract.
                return
            results.append(item * 2)
        finally:
            events.task_done()


thread = Thread(target=worker)
thread.start()

for value in (1, 2, 3):
    events.put(value)
events.join()
events.put(None)
thread.join()
assert results == [2, 4, 6]
~~~

There is **one consumer**, so `results` has a single writer; the main thread reads `results` only **after join**. `queue.Queue` synchronizes **queue operations**, not every object workers mutate outside the queue.

### 26.2. Channels Do Not Automatically Copy Objects

Channels in Go/Rust and other runtimes clarify communication protocols. Yet sending a **pointer to a mutable object** still requires reasoning about ownership and synchronization.

In Rust, `Arc<Mutex<T>>` shares ownership while guarding `T` with a mutex; it **does not prevent deadlocks or business bugs**. In Go, both mutexes and channels are valid tools; choose based on how **state and messages** are structured.

## 27. Lock Effective Scope: Thread, Process, Database, and Cluster

A mandatory question before picking a lock: **which parties can update the data, and do they all see this locking mechanism?**

| Layer | Example shared state | Mechanisms that may fit |
| --- | --- | --- |
| Multiple threads in **one process** | Objects, lists, dicts in RAM | Runtime mutex/atomics/queues |
| Multiple processes on **same machine** | Shared memory, shared files | IPC, process-shared sync, proper file locks |
| Multiple API instances | Records in a DB | DB transactions, conditional updates, constraints |
| Multiple machines over a network | Jobs, leases, distributed resources | Consistency protocols, fencing, idempotency, proper transactions |

### 27.1. A Python Mutex Is Not a Cluster-Wide Mutex

If servers A and B both run:

~~~python
lock = threading.Lock()
~~~

they create **two separate locks** in **two separate memory spaces**. A holding A's lock **does not stop** B from updating the same DB row.

This bug commonly bites apps scaling from one process to multiple worker processes or autoscaled hosts. Business code looks identical, yet **synchronization boundaries changed**.

### 27.2. File Locks Also Have Specific Scopes and Semantics

Some OSes support file or byte-range locks; they may be **advisory locks** (other participants must opt in) or have OS-specific quirks. Never assume file locks behave identically across Windows, Linux, NFS, and all filesystems.

When correctness relies on file locks, verify **the API, filesystem, process scope, and crash behavior**.

## 28. Data Constraints Must Be Enforced Where All Writers Meet

If inventory resides in a DB across multiple API instances, checking `available > 0` via a `SELECT` followed by a **separate `UPDATE` lacking transactions/conditional updates** invites races.

### 28.1. Unsafe Approach: Separate Check Then Act

~~~sql
-- BROKEN pseudocode if both steps lack proper synchronization.
SELECT available FROM inventory WHERE sku = :sku;
-- Application sees available=1 and assumes stock exists.
UPDATE inventory SET available = 0 WHERE sku = :sku;
~~~

Two transactions can both read `1` and both write `0`, reporting two orders succeeded.

### 28.2. Atomic Conditional Update via DB Mechanisms

In an RDBMS supporting corresponding syntax such as PostgreSQL:

~~~sql
UPDATE inventory
SET available = available - 1
WHERE sku = :sku
  AND available > 0
RETURNING available;
~~~

A conditional `UPDATE` in an appropriate DB updates the row **only when the condition still holds under the DB's concurrency control**. The app checks returned or affected rows:

- **One row:** decremented successfully.
- **Zero rows:** no matching row or out of stock per condition.

**Note:** not all DBs or drivers share `RETURNING` syntax; syntax follows PostgreSQL for illustration. Rely on the **actual isolation, locking, and engine semantics**.

### 28.3. Inventory Update and Order Creation Must Share a Transaction

If stock deduction succeeds yet `INSERT orders` fails, the system must not lose a unit of stock. Use a transaction:

~~~sql
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE sku = :sku AND available > 0
RETURNING available;

-- Application layer: if UPDATE returns no rows, ROLLBACK.
-- Only when UPDATE succeeds:
INSERT INTO reservations(request_id, sku)
VALUES (:request_id, :sku);

COMMIT;
~~~

This is an **illustrative SQL and application-branch flow**, not a self-contained runnable SQL script: the application must **ROLLBACK** if UPDATE affects zero rows or INSERT errors, committing only when all steps succeed.

Strengthen protection with:

- `CHECK (available >= 0)` in compatible schemas.
- `UNIQUE(request_id)` to block duplicate writes on idempotency keys.
- Foreign keys and domain constraints.
- Testing transaction rollbacks, retries, and crashes.

### 28.4. Constraints Are the Last Line of Defense

API mutexes organize application code; DB constraints block invalid states **even when another write path exists**. Still, a single-row `CHECK` cannot automatically enforce every **cross-table** invariant or external side effect.

**Place invariants at the layer capable of enforcing them across all relevant writers.**

## 29. DB Transactions and Multi-Row Consistency

Transferring funds from A to B in a DB updates **two rows** as one unit:

~~~text
BEGIN TRANSACTION
    validate A, B
    check A has sufficient balance
    deduct A
    credit B
    write ledger
COMMIT
~~~

On error before commit, the transaction must **roll back** per DB guarantees; upon commit, all changes belong together per contract.

### 29.1. Row Locks and Lock Ordering

In DBs supporting row-level locking, lock related rows **in a consistent ID order** to reduce deadlocks. Conceptual example:

~~~sql
BEGIN;
-- Lock account with smaller ID first.
SELECT balance FROM accounts WHERE id = :smaller_id FOR UPDATE;
SELECT balance FROM accounts WHERE id = :larger_id  FOR UPDATE;
-- Application checks values and performs UPDATEs per contract.
-- On error: ROLLBACK. When all steps succeed: COMMIT.
~~~

The snippet omits full currency checks, numeric types, and rollback logic; its purpose is showing **consistent DB lock acquisition order**.

### 29.2. How Do Isolation Levels Matter?

Common relational isolation levels include:

- **Read Committed:** generally prevents reading uncommitted data, though other anomalies can occur depending on engine and queries.
- **Repeatable Read:** adds repeatable-read guarantees per engine spec; do not assume every DB shares identical definitions or phantom/serialization anomaly prevention.
- **Serializable:** aims for outcomes equivalent to some serial schedule per DB semantics; the engine may **abort transactions** on conflict, requiring valid application retries.

Writing `BEGIN/COMMIT` alone does not eliminate all business races. Pick **isolation, locks, update conditions, and constraints** protecting your invariants.

### 29.3. Lost Update and Write Skew

**Lost update:** two operations overwrite an outcome using stale reads.

**Write skew:** two transactions read a multi-row invariant and update **different rows**, jointly violating the invariant despite never writing the same row. Example: requiring at least one doctor on call; two on-call doctors both see "the other is on call" and mark themselves off duty.

~~~text
Initial: doctor A = on, doctor B = on
T1 reads A=on, B=on; decides A goes off duty
T2 reads A=on, B=on; decides B goes off duty
T1 writes A=off
T2 writes B=off
Result: nobody on call
~~~

Row locks solely on the row **each transaction writes** may not protect the **"at least one row is on"** invariant. Multi-row invariants need stronger isolation or explicit constraints.

### 29.4. Crashes and Durability

RAM mutexes do not survive process termination. DBs have commit/log/durability mechanisms, yet **durable persistence** and **external consistency** (sending email or publishing messages) are distinct problems. Never embed an external HTTP call inside a transaction expecting the DB to roll back the external service.

## 30. TOCTOU: Check Once, Use After State Has Changed

**Time of Check to Time of Use (TOCTOU)** is a bug class where a condition is checked, leaving state free to change **before acting on that check**.

Example:

~~~text
A: Checks file belongs to valid owner
B: Swaps path/symlink or target resource
A: Opens file relying on stale check
~~~

This is not merely a counter race. It can become a **security vulnerability** when the checked object and used object are no longer the same entity.

### 30.1. Adding an In-App Mutex Is Not Always Enough

If external threads/processes/actors can alter the filesystem or DB **outside the app's mutex**, internal locks cannot stop TOCTOU.

Typical remedies:

- Use OS APIs **operating directly on opened handles** tied to the verified object.
- Use **conditional updates** or DB transactions rather than split check-then-write.
- Use **version tokens/compare-and-swap** where resources support them.
- Restrict permissions and avoid trusting ambiguous mutable paths.

### 30.2. Rechecking Is Not Always Sufficient

Rechecking right before writing still leaves **a gap** where state can change again. Guarantees require **fusing check and use into one atomic operation** or protecting via a mechanism **all relevant writers** obey.

## 31. Distributed Systems: Distributed Locks, Leases, and Fencing Tokens

Across multiple machines, services sometimes use **distributed locks** or **leases** so one worker operates on a resource for a bounded window. Network glitches, process pauses, and clock skew create tricky cases:

~~~text
Worker A receives lease, starts work
A pauses for a long time
A's lease expires
Worker B acquires new lease and writes data
A wakes up, thinks it still owns lock, and writes stale data
~~~

**Lease expiry does not automatically stop a stale worker from acting**, unless the target resource verifies validity at write time.

### 31.1. Fencing Tokens

One solution in compatible systems issues a **monotonically increasing token** with each ownership grant:

~~~text
A receives token 41
A's lease expires
B receives token 42
Target resource accepts token 42
A sends late request with token 41
Target resource REJECTS token 41
~~~

Key condition: **the target resource itself must enforce the token** reliably; checking a token solely inside the app without target enforcement offers no protection.

### 31.2. Limits to State Explicitly

- Distributed locks do not guarantee **durability** or all-or-nothing side effects.
- During network partitions, workers cannot all observe the same instantaneous state.
- Clocks and timeouts must be designed per contract; never assume "after 30 seconds every old process has definitely stopped."
- Leaders or leases help coordinate, yet correctness still depends on **fencing, transactions, idempotency, and target storage**.

### 31.3. When Are Distributed Locks Unnecessary?

If you just need to keep a stock column non-negative, a **conditional UPDATE in the DB** directly protects the invariant with fewer moving parts. Reaching for distributed locks everywhere adds complexity without **adding needed guarantees**.

## 32. Retries, Idempotency, and Duplicate Messages

Over networks, clients can time out even when the server committed successfully. If clients retry, one business request can arrive **multiple times**.

### 32.1. Idempotency Keys

An ordering API can accept a unique `request_id`:

~~~text
Request: reserve(sku="BOOK1", request_id="REQ-123")
Server:
    if request_id already has a result -> return prior result
    if not -> attempt creating reservation in transaction
    persist request_id and result durably together
~~~

The mechanism must withstand **two concurrent requests with the same ID**; checking "ID absent" then inserting separately **is insufficient**. Unique constraints and transactions or atomic storage primitives are key.

### 32.2. Idempotency Differs from Mutual Exclusion

- **Mutual exclusion:** prevents two tasks from entering a state region concurrently per protocol.
- **Idempotency:** repeating the same request **causes no extra side effects** beyond one logical success.
- **Durability:** committed outcomes survive per promised guarantees.
- **Exactly-once effect:** a harder application-level goal than broker "exactly-once delivery," requiring explicit **effect boundaries and failure modes**.

An in-memory mutex does not make processed requests remembered across server restarts.

### 32.3. Transactional Outbox

When an operation must both write DB state and emit a message, write the **event into an outbox table inside the same DB transaction** as business data, and have a worker publish it afterward. Consumers must handle retries/idempotency since events can redeliver.

Outboxes bridge "DB committed yet publish failed," **without automatically guaranteeing** every consumer processes exactly once.

## 33. Lock Costs: Contention, Hold Time, and Amdahl's Law

Locks buy correctness at a price:

- Threads waiting for the same lock (**contention**).
- Kernel/runtime sleep/wakeup or spinning overhead.
- Cache lines holding lock state bouncing between cores.
- Long critical sections causing **head-of-line blocking**.
- Elevated context switches, cache misses, and scheduler delays.

### 33.1. Amdahl's Law

In an ideal model where the serial portion occupies fraction \(s\) and the rest parallelizes perfectly across \(N\) workers:

\[
S(N)\le\frac{1}{s+\frac{1-s}{N}}.
\]

With \(s=0.2\) and \(N=8\):

\[
S(8)\le\frac{1}{0.2+0.8/8}=\frac{10}{3}\approx3.33.
\]

Eight workers do not give 8× speedup because **20% serial work** caps scaling. Lock contention, I/O, and overhead pull actual speed **even below the ideal bound**.

### 33.2. Short Critical Sections Do Not Guarantee Zero Contention

If 100 threads continuously grab the same lock to increment a counter, even tiny hold times at extreme frequency cause severe cache contention. Options:

- Appropriate atomic counters when only one standalone variable is needed.
- **Sharded counters** aggregated periodically.
- **Batching** multiple updates.
- Keeping worker-local state merged cleanly under contract.

Never drop locks before measuring and proving invariants remain intact.

### 33.3. Lock Granularity

| Design | Benefits | Risks |
| --- | --- | --- |
| One global lock | Simple, easy to guard multi-field invariants | High contention on independent data |
| Per-object / per-shard lock | Independent updates run concurrently | Lock ordering, complex multi-shard snapshots |
| RW lock | Many concurrent readers | Overhead, starvation, upgrade hazards |
| Atomics / copy-on-write | Cuts locking for some workloads | Memory ordering, lifetimes, copy overhead |

**Choose lock granularity by invariant boundaries**, not personal preference for big or small locks.

### 33.4. False Sharing

Two unrelated variables sitting on **the same cache line** create cache contention when two cores write them frequently, even though each thread touches only its own variable. This is **false sharing**.

You can mitigate it with data layout and platform padding when profiling proves it necessary; avoid blind padding everywhere since it bloats RAM and hurts sequential read locality.

## 34. Testing Correctness of Concurrent Programs

The difficulty of concurrency bugs is that **not every run reproduces the same interleaving**. Code passing 1,000 times can fail on run 1,001 when scheduler, load, CPU, or data shifts.

### 34.1. Start from Measurable Invariants

For a booking system with `initial_stock = 100`:

\[
\text{remaining}+\text{unique\_confirmed}=100.
\]

Without cancellations or restocks, check after every request batch:

- `0 <= remaining <= 100`.
- `unique_confirmed <= 100`.
- No two confirmations share the same `request_id`.
- Remaining stock + confirmed equals initial stock.
- Every request maps to **one business outcome** per idempotency contract.

Checking **only `remaining >= 0`** misses two orders both claiming the last unit.

### 34.2. Deliberate Interleaving Tests

Use test synchronization helpers like `Barrier`, `Event`, or controlled hooks to pause two threads at critical points:

1. Before reading state.
2. After reading and before writing.
3. Before and after commit.
4. Before releasing and before re-acquiring locks.

The goal is forcing **specific adversarial schedules** instead of relying on lucky `sleep` durations.

**Never place a multi-party Barrier inside a mutex**: the first thread holds the mutex while waiting for the second thread, which cannot enter the mutex, deadlocking the test itself.

### 34.3. Stress Tests Do Not Replace Correctness Proofs

Running many threads and iterations helps uncover bugs, yet:

- Does not cover every execution schedule.
- Heavy load can mask rare schedules.
- Passing runs do not prove absence of races.
- Changing core counts, seeds, runtimes, or compiler flags alters symptoms.

Combine **invariant reasoning**, continuous testing, sanitizers, and production monitoring.

### 34.4. ThreadSanitizer and Other Tools

| Tool / method | Diagnostic support | Limits |
| --- | --- | --- |
| **ThreadSanitizer (TSan)** in supported environments | Catches many instrumented memory/runtime data races | Does not prove absence of business races; adds overhead |
| **AddressSanitizer (ASan)** | Memory errors like use-after-free | Does not replace concurrent correctness analysis |
| **Model checking / schedule exploration** | Explores many interleavings for small models | Bounded by state space and model fidelity |
| **Language-specific race detectors** | Detects races per tool capabilities | Varies by language/runtime |
| **DB concurrency tests** | Transaction conflicts, deadlocks, retries | Must run on real engine/isolation level |
| **Distributed fault injection** | Network partitions, timeouts, lease expiry, restarts | Needs safe test-data isolation |

TSan can miss **check-then-act** bugs when writes happen under separate mutexes or when bugs only break business invariants. Never equate **"no data race reported"** with **"linearizable algorithm."**

## 35. Root-Causing Races in Production Systems

When investigating reports like "oversold inventory" or "counter occasionally decreases," gather:

1. **Broken invariant:** stock count, order count, duplicate IDs, timestamps.
2. **Writer scope:** threads, processes, API instances, background jobs, admin scripts.
3. **Authoritative state location:** RAM, cache, file, DB, message queue.
4. **Update protocol** across all writers, including maintenance jobs.
5. **Lock/transaction boundaries:** which statements sit inside critical sections?
6. **DB isolation/constraints** and retry logic.
7. **Request timelines** and correlation IDs, not just one log's line order.
8. **Crash/timeout/restart** scenarios.
9. **Contention levels and lock hold times**.
10. **Controlled reproduction tests** and post-fix invariant verification.

### 35.1. Useful Metrics

| Metric | What it helps inspect |
| --- | --- |
| Lock acquisition wait time | How long threads wait to enter critical sections? |
| Lock hold time | Are owners holding locks briefly or too long? |
| Contention count | How often do lock acquisitions collide? |
| Ready/run queue delay | Are runnable tasks delayed by the scheduler? |
| DB lock wait / transaction aborts | Are conflicts happening at the DB layer? |
| Queue depth / backpressure | Are consumers keeping up with producers? |
| Retry count / duplicate IDs | Are requests repeating over the network? |
| Invariant violation count | Are invalid states appearing at valid checkpoints? |

**Do not infer zero lock contention from low CPU%:** threads can spend nearly all their time blocked on locks. High CPU%, conversely, may stem from spinning or computation—profile to tell them apart.

## 36. Case Study A — Last Seat in an Online Course

Suppose a course has **1 seat left**. Three API instances concurrently receive `R1`, `R2`, and `R3`.

### 36.1. Insufficient Design

~~~text
API 1: SELECT stock=1
API 2: SELECT stock=1
API 3: SELECT stock=1
API 1: INSERT enrollment and SET stock=0
API 2: INSERT enrollment and SET stock=0
API 3: INSERT enrollment and SET stock=0
~~~

Without proper transaction/constraint protection, the system can confirm **three learners** for one seat.

### 36.2. Design to Verify

- All API instances update through the **DB enforcing the condition**.
- Use an **atomic conditional UPDATE** inside a transaction with enrollment insertion.
- Require a **unique request ID** against duplicate retries.
- Enforce unique keys if each learner may enroll only once.
- When update returns zero rows or hits serialization failure, return meaningful status and retry **only when safe**.
- Verify invariants after concurrent request batches complete.

**Key takeaway:** per-instance mutexes do not protect shared rows; **the correctness boundary is the transaction on the shared data source**.

## 37. Case Study B — Money Transfers and Observing Total Balance

Suppose A=70, B=30, total 100. Requirements:

1. No account goes negative.
2. Transferring 30 from A to B keeps the total invariant.
3. Readers obtain consistent snapshots.
4. Retrying the same request never executes twice.

### 37.1. In One Process

A `Ledger` with a shared mutex protects check and commit; all snapshot readers acquire the same mutex. With per-account mutexes, enforce fixed lock acquisition order and consistent multi-account snapshots.

### 37.2. In a Database

Transactions must update both account rows and ledger entries as one unit. Combine row locks, constraints, appropriate isolation, and idempotency keys. On deadlock-victim or serialization errors, **roll back and retry the entire transaction** per policy, not merely the last `UPDATE`.

### 37.3. Outside the Database

When sending emails or publishing events post-commit, design for network failures: outboxes, consumer retries/idempotency, and recovery. **No mutex can roll back an already-sent email.**

## 38. Case Study C — Caches and Stale Data

A service maintains a `user_id -> profile` cache. One thread updates profiles in the DB; another reads from cache; a third refreshes cache.

Clarify invariants:

- How **stale** may cached entries be?
- Is **read-your-writes** required?
- Can readers see profile fields from **two different versions**?
- When refresh fails, keep stale data, evict cache, or fail?

### 38.1. Locks Protect the Cache Object, Not Cache–DB Sync

A mutex protects a `dict` from concurrent corruption, yet does not make the cache **update atomically** with DB transactions. End-to-end consistency requires strategies like **versions, invalidation, TTLs, or transaction/event hooks**.

### 38.2. Copy-on-Write Snapshots

Instead of mutating fields of a cached object visible to readers, writers construct a **complete new snapshot** and publish it via proper synchronization. Readers inspect an immutable snapshot to avoid seeing half-updated profiles.

**Note:** "assigning a new reference" is only concurrency-safe under **specific memory models/runtimes**; never assume atomicity and visibility across all languages.

## 39. Invariant-Driven Critical Section Design Workflow

To design a shared component, follow this workflow:

~~~mermaid
flowchart TD
    A["Specify invariants and API outcomes"] --> B["List all readers/writers"]
    B --> C["Identify scope: thread/process/DB/cluster"]
    C --> D["Choose commit point and sync mechanism"]
    D --> E["Group check + update per invariant"]
    E --> F["Handle errors, rollback, timeouts, retries"]
    F --> G["Test interleavings, crashes, liveness"]
    G --> H{"Invariants and progress hold?"}
    H -- "Not yet" --> D
    H -- "Yes" --> I["Measure contention and optimize if needed"]
~~~

### 39.1. Step 1 — Write Invariants as Concrete Predicates

Instead of "don't lose data," write:

\[
0\le\text{available},\qquad
\text{available}+\text{confirmed}=\text{initial}.
\]

Or for accounts:

\[
\sum_{i=1}^{n}\text{balance}_i=\text{initial\_total}.
\]

If cancellations/refunds/restocks exist, **adjust the formula** to include all valid inflows and outflows; do not apply a simplified model's invariant to a real system and call valid changes bugs.

### 39.2. Step 2 — List Every Access Path

Do not overlook:

- Concurrent API handlers.
- Background jobs and batch schedules.
- Admin tools.
- Cache refreshers.
- Retry workers.
- Message consumers after restarts.
- Dashboard and report readers.

One writer path bypassing synchronization breaks all guarantees.

### 39.3. Step 3 — Pick the Right Boundary

- In-process sharing → appropriate mutex/atomics/queues.
- DB sharing → transactions/constraints/isolation.
- Network sharing → idempotency, protocols, and capable data stores.

If invariants span components outside one transaction, design **intermediate states and compensation**, rather than "adding one giant lock."

### 39.4. Step 4 — Prove the Commit Point

Ask: "At what exact point is an operation considered successful?" Define:

- When does the client receive success?
- If the process dies immediately after, is the result durable?
- If the client retries with the same ID, is the response consistent?
- Will concurrent readers see the before or after state?

This ties **critical sections** to **linearizability, transactions, and distributed systems**.

### 39.5. Step 5 — Optimize Only After Correctness

Only once invariants hold across all considered interleavings should you narrow lock scope, shard, batch, or adopt CAS. Any optimization altering observable boundaries must carry a **justification why correctness remains intact**.

## 40. Common Misconceptions

| Misconception | Why incorrect? | Fix |
| --- | --- | --- |
| "Only multi-core machines have races" | One core still interleaves tasks | Reason over all valid interleavings |
| "One line `+= 1` is atomic" | Can involve read–modify–write | Use synchronization primitives |
| "With the GIL, mutexes are unnecessary" | Does not enforce multi-step business logic | Lock according to invariants |
| "Locking each variable separately suffices" | Invariants can span multiple fields | Lock the full logical transaction |
| "Writers lock, readers skip locks" | Readers can observe intermediate states | Readers join the same protocol |
| "Mutexes fix broken update logic" | Only serializes flawed code | Specify and verify invariants |
| "`with lock` rolls back automatically" | Only guarantees lock release | Design exception safety |
| "Receiving notify guarantees an item exists" | Spurious wakeups and contention | `while predicate not satisfied` |
| "No deadlock means it's correct" | Lost updates and starvation remain | Check both safety and liveness |
| "RLock is always better than Lock" | Adds complexity, blurs boundaries | Pick minimal primitive |
| "Semaphore(3) protects a counter" | Three threads can still write concurrently | Use mutex/atomics |
| "Atomic fields preserve multi-field invariants" | Readers can mix versions across fields | Snapshots/transactions |
| "Lock-free has zero memory risks" | ABA, lifetimes, ordering remain | Choose proven structures |
| "Acquiring locks in arbitrary order is fine" | Creates circular waits | Global lock ordering |
| "Timeouts eliminate deadlocks" | Can livelock or skip rollback | Contract-based failure handling |
| "Async locks protect threads/processes" | Scoped to event-loop coroutines | Match primitive to sharing scope |
| "Thread-safe queues make external data safe" | Queues synchronize queue ops only | Single owner or synchronize external data |
| "API mutexes protect all instances" | Each process has its own mutex | DB transactions/constraints |
| "`BEGIN/COMMIT` eliminates all races" | Isolation and multi-row invariants vary | Pick suitable DB protocols |
| "Distributed leases stop stale workers" | Paused workers can wake post-expiry | Fencing at target resource |
| "Locks prevent duplicate network requests" | Retries/timeouts sit outside locks | Idempotency keys + durability |
| "More workers always run faster" | Contention, queues, serial parts limit | Profile and measure throughput |
| "Passing stress tests proves race freedom" | Does not cover all interleavings | Invariants + systematic testing |

## 41. Self-Practice Exercises

### Exercise 1 — Identifying Shared Data

An API handles three concurrent requests; each has local variable `user_input`, while all three update `inventory`. Which object needs sharing coordination and which may not need a mutex? If `user_input` is passed into two threads, does the conclusion change?

### Exercise 2 — Lost Update

Initially `counter=7`. Threads A and B each increment by 1 via read–add–write. List a schedule leading to `counter=8` instead of 9.

### Exercise 3 — Warehouse Invariant

`initial_stock=5`, `stock=2`, `confirmed_orders=4`. What is wrong if no returns or restocks occurred? Write the invariant and corresponding valid outcome.

### Exercise 4 — Critical Section

An ordering function parses JSON, verifies a token, checks stock, decrements stock, inserts an order ID, and encodes the response. Identify which steps **must share the invariant protection mechanism** and which can typically stay outside locks if the contract allows.

### Exercise 5 — Barrier and Booking Bug

Explain why `reserve_wrong` can confirm two orders for one product. If you remove the Barrier and run 100 times with zero errors, is the algorithm now right?

### Exercise 6 — Unlocked Reads

Writers update `stock` and `orders` under a shared mutex, while readers read both fields directly unlocked. What can readers observe? How does `snapshot()` fix it?

### Exercise 7 — Exception Safety

Inside `with lock`, a function deducts from source and throws an exception before crediting target. Is the lock released? Does the total-balance invariant still hold? Propose how to avoid partial commits.

### Exercise 8 — Condition Variables

Why is `if queue empty: condition.wait()` insufficient? Rewrite using `while` and explain how `wait()` releases/re-acquires the lock.

### Exercise 9 — Lost Wakeup

A producer sends notify between the consumer checking an empty queue and entering wait. What can happen if both steps are not under the same condition lock protocol?

### Exercise 10 — Semaphores

A semaphore with 4 permits caps concurrent requests at four. Does it stop those four requests from corrupting a shared balance variable? If not, what is needed?

### Exercise 11 — RW Locks

An application has 100 readers and one writer. When does an RW lock help? If readers arrive nonstop, what issue can the writer face?

### Exercise 12 — Atomics and Multiple Variables

Two separate `atomic<int>` values hold balances A and B. Transfers use `fetch_sub` on A and `fetch_add` on B. Is a reader snapshotting total balance guaranteed a consistent point-in-time sum? Explain.

### Exercise 13 — CAS and ABA

A pointer starts at A and changes A→B→A while another thread pauses. Why can CAS comparing only value A miss the intermediate change? Name a way to add versioning.

### Exercise 14 — Deadlock

Thread T1 acquires lock A then B; T2 acquires B then A. Draw the wait-for graph when each holds its first lock and waits for the second. Propose a fix.

### Exercise 15 — Livelock

Two workers always release locks on collision and immediately retry. Explain why they might never finish despite keeping the CPU busy.

### Exercise 16 — Priority Inversion

Low-priority L holds a lock, high-priority H needs it, medium-priority M competes for CPU. Why is H delayed? What case does priority inheritance solve?

### Exercise 17 — Async

Two coroutines update an object across `await`. Why can `asyncio.Lock` coordinate them inside the same event loop yet fail to protect against a writer in another process?

### Exercise 18 — Owners and Message Passing

Design inventory with one owner, workers sending `reserve(request_id)` through a queue. What invariant must the owner maintain? What must be added if queue/process data is lost on restart?

### Exercise 19 — Conditional UPDATE

Given SQL `UPDATE inventory SET available=available-1 WHERE sku=? AND available>0`, why must you check affected rows before reporting success?

### Exercise 20 — Transactions

If inventory deduction succeeds yet `INSERT reservation` fails, what must happen to the transaction? When a request retries, how does `UNIQUE(request_id)` help?

### Exercise 21 — Write Skew

Two doctors are on call; each goes off duty if the other is still on call. Trace an interleaving leaving both off duty. Why do mutexes in two separate processes fail to protect the DB invariant?

### Exercise 22 — TOCTOU

A program checks file ownership, then opens the file by that checked path. If someone swaps the path/symlink in between, what can happen? Suggest safer handle-based or API alternatives.

### Exercise 23 — Distributed Leases

Worker A gets lease token 41 then pauses; B gets token 42 after A expires. Why must the target resource reject token 41 even if A still has network connectivity?

### Exercise 24 — Idempotency

A client sends a ticket booking request; the server commits yet drops the connection before responding. The client retries with the same `request_id`. How must the system behave to avoid creating a second ticket?

### Exercise 25 — Amdahl

The serial fraction is 20%, and the rest parallelizes ideally. Compute ideal speedup bounds with 4 and 8 workers via Amdahl's formula. Why can lock contention yield lower actual speedup?

*Reference answers:* For 4 workers, \(1/(0.2+0.8/4)=2.5\). For 8 workers, roughly \(3.33\).

### Exercise 26 — Testing Interleavings

Design a two-thread test targeting "read stock", "check stock", and "write stock." Where should a Barrier go to reproduce the bug? Why **must you never** put a two-party Barrier inside a mutex allowing only one party?

### Exercise 27 — Evaluating a Race Report

TSan reports zero data races, yet two requests both confirm the same single ticket. Is this contradictory? Distinguish memory-access races from transaction-layer **check-then-act** bugs.

### Exercise 28 — Comprehensive End-to-End Design

You are building a booking service across three servers, one PostgreSQL DB, and one message broker. Write a short design covering: invariants, writers, transactions/constraints, idempotency keys, outbox, crash recovery, contention metrics, and concurrent tests.

## 42. Design and Review Checklist

1. **What are the invariants?** Written as testable predicates?
2. **Which data belongs to each invariant?** Single variable or multiple fields/rows?
3. **Who are all readers and writers?** Threads, processes, background workers, admins, DB?
4. **Where is the sharing boundary?** One process, shared memory, DB, or cluster?
5. **Are there check-then-act sequences?** Are check and write inside the same protocol?
6. **Do all readers/writers comply?** Any direct access paths bypassing locks?
7. **Does the critical section cover enough steps?** Checks, commits, and related fields?
8. **Are locks released on exceptions/cancellations?** Are invariants restored on partial errors?
9. **Are locks held across slow network/DB/callbacks?** Would token/version approaches fit better?
10. **Are the right primitives chosen?** Mutex, Condition, semaphore, RW lock, atomics?
11. **Are Conditions checked inside `while` under lock?** Any lost wakeups?
12. **If multiple locks, is acquisition order consistent?** No circular waits?
13. **Any starvation, livelock, or priority inversion risks?**
14. **Do memory ordering/visibility follow language contracts?** No assumptions from single source lines.
15. **Are atomics misused for multi-field invariants?**
16. **Can mutable sharing be avoided?** Immutable snapshots, single owners, messages?
17. **Are DB constraints and transactions appropriate?** Does isolation protect invariants?
18. **Are retries/idempotency handled across timeouts/restarts?** Where is durability stored?
19. **If using distributed leases, does the target enforce fencing tokens?**
20. **Are duplicate messages/outbox and external side effects handled?**
21. **Are interleavings and fault injection tested?** Tested with concurrent writers?
22. **Are invariants verified after every test/batch?** Not just checking one thread's output.
23. **Are lock wait times and hold times measured?** Checking contention?
24. **Is performance optimization separated from correctness fixes?** Correctness first, speed second.
25. **In which model do conclusions hold?** Language, runtime, OS, DB, cluster, failure assumptions?

## Key Takeaways

- **Race conditions** occur when correctness depends on unguaranteed operation order; **data race** is a specific memory-model term, not synonymous with every business concurrency bug.
- **Critical sections** must protect **the entire logical operation preserving invariants**, not just an assignment. **Mutual exclusion** does not fix flawed update logic.
- **Mutexes** must be obeyed by both relevant readers and writers. **Atomicity, visibility, and ordering** follow language and primitive contracts, not short syntax or the GIL.
- **Condition variables** pair predicates with locks; after `wait`, **recheck the condition**, because notifications do not keep conditions true permanently.
- **Mutexes, semaphores, spinlocks, RW locks, atomics/CAS, and message passing** fit different models. CAS does not automatically resolve multi-field invariants or memory reclamation.
- **Deadlock, livelock, starvation, and priority inversion** are distinct progress problems; consistent lock ordering, short hold times, and recovery protocols are essential.
- **In-process locks do not protect DB data updated by multiple processes.** Durable shared data needs transactions, isolation, constraints, and proper commit boundaries.
- Over networks, **retries, timeouts, duplicate messages, expired leases, and crashes** create distinct hazards; idempotency, outboxes, and fencing tokens address them when truly needed.
- **Correct data and forward progress** must both be tested. Stress tests or one clean run are never sufficient proof.
- When optimizing concurrency, measure **lock contention, hold durations, throughput, latency, and invariants**; adding threads does not guarantee speedups.

**Self-check question:** A system has three API servers, one shared DB, and an email worker. Two requests compete for the last ticket, a client may retry after timeout, and the worker may redeliver messages after restart. Where will you place **critical sections/transactions**, and how will you define **invariants**, **idempotency keys**, **commit points**, and **email dispatch conditions** so two tickets are never confirmed while recovery remains safe?