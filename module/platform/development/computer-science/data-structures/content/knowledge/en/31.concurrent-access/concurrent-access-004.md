# Why Individually Safe Operations Are Not Enough for a Check-Then-Update Sequence

A data structure may guarantee that each individual operation such as reading, writing, adding, or removing is safe when accessed concurrently by multiple threads. However, if the program performs a **check-then-update sequence** consisting of multiple operations, the state can change between the check and the update. Two threads can both read a condition as true and then both act on stale results. The outcome is lost updates, duplicate data, exceeded limits, or broken structural invariants.

For example, an inventory has a quantity of 1. Two requests both check that the quantity is greater than 0. Each read and write of the quantity is safely protected, yet if both requests read the value 1 before either writes back, both may sell one item. No individual operation is torn, yet the business rule "do not sell more than the remaining stock" is violated.

This lesson belongs to the **Concurrent Access** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds the foundation of data structures across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while analyzing invariants, operations, and time/space complexity. This lesson explains race conditions, check-then-act, TOCTOU, lost updates, atomicity of compound operations, linearizability, locks, compare-and-swap, and transactions. The goal is to identify the right synchronization boundary: the entire sequence of operations must protect the shared invariant, not just individual instructions.

## 1. Safe Operations and Safe Operation Sequences Are Two Different Guarantees

Suppose a map supports individual operations:
- `get(key)` reads a value without corrupting internal structure.
- `put(key, value)` updates an entry without corrupting buckets or the hash table.
- `remove(key)` removes an entry while keeping internal links valid.

That only means each individual operation can run safely under concurrent access. It does not automatically create a transaction spanning multiple operations.

Consider the logic:

~~~python
if key not in shared_map:
    shared_map[key] = create_value()
~~~

The two statements—check and write—can be executed by two different threads. Even if both membership testing and writing are implemented safely, both threads can still see that `key` does not exist and both create a value.

An API that is safe for individual operations does not inherently provide an atomic API for an entire sequence. One must ask: will the checked condition still hold at the moment of the update, and are the operations executed as an uninterruptible unit?

## 2. Interleaving: How Two Threads Weave Steps Together

An interleaving is an alternating order of steps across multiple threads. Each thread may be correct when run in isolation, yet an interleaved order can produce unintended results.

For example, a `counter` variable starts at 10, and two threads both increment it by one:

~~~text
Thread A                 Thread B
--------                 --------
read counter = 10
                         read counter = 10
compute 10 + 1 = 11
                         compute 10 + 1 = 11
write counter = 11
                         write counter = 11

Final result: 11
Expected result: 12
~~~

Each read and write may be an intact operation, yet the read-modify-write sequence is not atomic. Thread A's update is overwritten by B; this is a **lost update**.

If the two threads ran sequentially, the result would be 12. The problem arises because concurrent execution schedules allow both to read the same stale version.

## 3. Check-Then-Act and TOCTOU

The **check-then-act** pattern consists of two phases:
1. Check a condition.
2. Perform an action based on the check's result.

TOCTOU stands for **Time Of Check To Time Of Use**: the state can change between the time of checking and the time of using the check result.

Examples:
- Checking if a file exists, then opening the file.
- Checking if an account has sufficient balance, then deducting funds.
- Checking if stock remains in inventory, then decrementing stock.
- Checking if a key is absent from a map, then inserting the key.
- Checking if a queue is non-empty, then popping an element.
- Checking if a node has not been deleted, then updating the node.

The larger the gap between check and act, the more obvious the chance for another thread to mutate the state. Yet even when two statements sit adjacent, the scheduler or a call can yield the CPU and still allow a race to occur.

## 4. Example: Checking Inventory Then Decrementing Quantity

Suppose `stock = 1` and two requests A and B both purchase one unit. Unsynchronized logic:

~~~python
def purchase(inventory, item_id):
    if inventory[item_id] > 0:
        inventory[item_id] -= 1
        return True
    return False
~~~

A possible execution schedule is:

~~~text
A: read stock = 1, condition is true
B: read stock = 1, condition is true
A: write stock = 0, return success
B: write stock = 0, return success

Two orders succeed, yet only one unit of stock existed.
~~~

The final value of 0 looks valid on the surface. Inspecting only the final state may miss the bug; one must inspect both the count of successful actions and business invariants.

The invariant to preserve is:

\[
0\le stock\le capacity
\]

and the total number of successful sales must not exceed initial stock plus restocked quantities. Both checking `stock > 0` and decrementing `stock` must lie within the same atomic region.

## 5. Invariants Involving Multiple Operations

An invariant is a condition that must hold before and after every externally visible logical operation. In concurrent systems, invariants often span multiple variables or multiple nodes.

Examples:
- Account balance must not be negative.
- Queue size equals the number of extractable nodes.
- An ID appears only once in an index.
- Total reserved seats do not exceed capacity.
- For a bidirectional index map, every entry in the forward map must have a corresponding entry in the reverse map.
- In a heap, each parent node must satisfy the ordering relationship with its child nodes.

If updating multiple fields lets another thread observe an intermediate state, that thread may see a temporary state violating the invariant. Therefore, a critical section must cover all reads and writes involved in the invariant, not just the final instruction.

## 6. Atomicity: Turning a Sequence into an Uninterruptible Unit

A compound operation is **atomic** when other threads cannot observe or intrude upon its incomplete intermediate state. For check-then-act, a mechanism is needed that places both check and act inside one atomic unit.

~~~text
Unsynchronized:
check ---- another thread can interleave ---- act

Properly synchronized:
+------------------------------------+
| lock                               |
|   check                            |
|   act                              |
+------------------------------------+
unlock
~~~

Atomicity does not mean the CPU executes only a single machine instruction. It is an abstraction-level guarantee: the operation is observed as if it took place completely at a single point in time between start and finish.

Atomicity can be achieved with mutexes/locks, transactions, compare-and-swap, or a data structure API that provides atomic compound operations.

## 7. Linearizability: Each Concurrent Operation Has One Effective Point

**Linearizability** is a strong condition for a concurrent object. Each operation is treated as having a single **linearization point** lying between its invocation time and its return time. All operations must be equivalent to a sequential order that respects real-time ordering: if operation A completes before B begins, A must precede B in that order.

Example of a linearizable queue:
- `enqueue(x)` has a point at which `x` is considered to have entered the queue.
- `dequeue()` has a point at which the head element is removed.
- Every thread observes a history equivalent to a valid sequential FIFO order.

Linearizability of individual `enqueue`/`dequeue` methods does not automatically make a sequence of checking queue non-emptiness and then popping atomic. Another thread can pop the element after the check returns false but before `dequeue` executes. If the API provides `try_dequeue()` that both checks and removes, that is the compound operation to use.

## 8. Why Thread-Safe Methods Do Not Automatically Compose into Transactions

Suppose a concurrent map guarantees that `get` and `put` are individually thread-safe. The following code still has a race:

~~~python
current = concurrent_map.get(key)
if current is None:
    concurrent_map.put(key, build_value())
~~~

Another thread can `put` `key` after `get` but before the current thread's `put`. The result may be creating duplicate objects, overwriting values, or running side effects twice.

To solve this, the data structure needs APIs with clear semantics such as:
- `put_if_absent(key, value)`.
- `compute_if_absent(key, factory)`.
- `compare_and_set(key, expected, replacement)`.
- `update(key, atomic_function)`.

These APIs encapsulate the condition and the update into a single synchronized operation. Read the API's contract carefully: whether `factory` can be invoked multiple times or only once, whether side effects are permitted, and whether the operation is linearizable or only eventually consistent.

## 9. Mutexes and Critical Sections

A mutex allows one thread at a time to own a lock. Any thread wishing to access the protected data region must acquire the same mutex.

Procedure:
1. Acquire lock.
2. Read the fields to be checked.
3. Check invariants and business conditions.
4. Update all related fields.
5. Release lock.

~~~python
from threading import Lock


class Inventory:
    def __init__(self, initial_stock):
        self._stock = initial_stock
        self._lock = Lock()

    def purchase_one(self):
        with self._lock:
            if self._stock <= 0:
                return False
            self._stock -= 1
            return True

    def stock(self):
        with self._lock:
            return self._stock
~~~

The lock must span both the check and the decrement. Locking only the read or only the write still leaves an interleaving window.

All access paths that can mutate or depend on the stock invariant must follow the same locking protocol. If one method bypasses the lock, synchronization guarantees can be lost.

## 10. Lock Granularity and Performance

**Lock granularity** is the scope of data protected by a single lock.

- A single global lock protecting the entire structure: simple, easy to preserve invariants, but reduces parallelism.
- Per-bucket/shard locks: allow operations on independent regions to run concurrently, though operations touching multiple regions require a consistent lock order.
- Per-node locks: increase parallelism, but complicate linking, deletion, or structural rebalancing.

Locks that are too broad increase contention. Locks that are too narrow may fail to adequately protect invariants spanning multiple fields or nodes.

When choosing granularity, identify the invariant unit first, then pick locks covering that entire unit. Only optimize locks after establishing a correct model and collecting contention metrics.

## 11. Deadlock and Lock Acquisition Ordering

Deadlock happens when threads wait on each other in a cycle.

~~~text
Thread A holds Lock 1, waits for Lock 2
Thread B holds Lock 2, waits for Lock 1

A cannot proceed, and B cannot proceed either.
~~~

A common way to avoid deadlock is establishing a global order when acquiring multiple locks. For example, always acquire Lock 1 before Lock 2, regardless of which objects a thread is updating.

Other principles:
- Keep critical sections short.
- Avoid invoking uncontrolled callbacks or slow I/O while holding a lock whenever possible.
- Use try-lock/timeout where appropriate and handle failure explicitly.
- Always release locks via context managers or `finally`.
- Document lock ordering in the design for code reviews.

Not every program needs multiple locks; a single lock is often a good starting point if the workload allows.

## 12. Compare-and-Swap and Optimistic Update Loops

**Compare-and-swap (CAS)** takes three arguments: a location, an expected value, and a new value. It writes the new value only if the current value still equals the expected value; the comparison and write are executed atomically.

~~~text
CAS(location, expected, new_value)

If location == expected:
    location = new_value
    return success
Else:
    do not change location
    return failure
~~~

A counter increment loop using CAS:

~~~text
repeat:
    old = atomic_load(counter)
    new = old + 1
until compare_and_swap(counter, old, new) succeeds
~~~

If another thread updates `counter` after `atomic_load`, CAS fails. The thread must reload the new value and recompute. This approach is optimistic: it does not hold an exclusive lock the entire time, though it may retry many times under high contention.

CAS resolves only the exact piece of state being compared. If an invariant spans multiple variables, a CAS on one variable is insufficient unless the entire state is packed into a representation that can be swapped atomically.

## 13. The ABA Problem and Version Tags

CAS can suffer from the **ABA problem**:
1. Thread A reads value X.
2. Thread B changes X to Y.
3. Thread B changes Y back to X.
4. Thread A's CAS expecting X succeeds in replacing it with Z.

A sees the value equal to X and assumes the state has not changed, whereas in reality it went through X → Y → X. This matters in lock-free stacks, linked lists, and structures that reclaim nodes.

One way to mitigate this risk is attaching a version counter/tag to the value:
- Read the pair `(value, version)`.
- Increment `version` on each update.
- CAS compares both `value` and `version`.

Other techniques include hazard pointers, epoch-based reclamation, or garbage collection to avoid reclaiming and reusing nodes while another thread still holds references. Version tags do not automatically solve every overflow or reclamation issue; the design must account for memory lifecycles as well.

## 14. Transactions: Grouping Multiple Operations into One Unit

A database transaction groups a sequence of reads/writes into a unit with commit or rollback semantics. If a transaction checks a balance and deducts funds, the related operations must be isolated from competing transactions at an appropriate isolation level.

For example, SQL can use a single conditional statement:

~~~sql
UPDATE inventory
SET stock = stock - 1
WHERE item_id = ? AND stock > 0;
~~~

The application checks the number of affected rows:
- One row updated: purchase succeeded.
- Zero rows updated: out of stock or item does not exist.

A single SQL statement can execute atomically under the database's semantics. If a workflow consists of multiple statements, use transactions and appropriate constraints. Merely wrapping with `BEGIN`/`COMMIT` is insufficient if the isolation level permits anomalies unacceptable to the business logic.

## 15. Isolation Levels, Lost Updates, and Optimistic Versioning

Databases offer multiple isolation levels. Exact names and guarantees depend on the DBMS, though common anomalies include:
- Dirty read: reading uncommitted data.
- Non-repeatable read: reading the same row twice yields different results.
- Phantom: a conditional query returns extra/fewer rows due to concurrent inserts/deletes by another transaction.
- Lost update: one transaction's update is overwritten by another transaction.
- Write skew: two transactions read the same snapshot and update different rows, breaking an overall invariant.

An optimistic approach is adding a version column:

~~~sql
UPDATE accounts
SET balance = ?, version = version + 1
WHERE account_id = ? AND version = ?;
~~~

If the updated row count is 0, the version changed since the read; the application must re-read, recheck conditions, and retry or report a conflict.

Version checks prevent overwriting stale versions, but suffice only when the invariant is protected by the checked rows/versions. Invariants spanning multiple rows may require constraints, row/predicate locks, or stronger isolation.

## 16. Concurrent Data Structures Need Semantic APIs

When choosing a concurrent data structure, check which atomic operations the API offers.

| Need | API to look for |
| --- | --- |
| Insert only if key does not exist | `put_if_absent` |
| Retrieve and remove queue head | `try_dequeue` |
| Increment counter | `fetch_add` or atomic increment |
| Replace value if unchanged | `compare_and_set` |
| Create value once per key | `compute_if_absent` with clear contract |
| Read consistent snapshot | snapshot/version API |
| Update multiple fields | transaction or lock spanning invariant |

Do not stitch individual methods together into a transaction if the library does not guarantee it. A method labeled "thread-safe" may protect only internal integrity, not the caller's business logic.

## 17. Python: The GIL Does Not Make Check-Then-Update Sequences Safe

In traditional CPython, the Global Interpreter Lock (GIL) restricts execution of Python bytecode across multiple threads at the same time within one interpreter. However, one should not rely on the GIL to protect application invariants:
- A sequence of multiple operations can be context-switched between steps.
- Extensions or I/O can release the GIL.
- Other Python versions/runtimes may have different execution models, including free-threaded builds.
- Internal thread-safety of a container does not turn multiple calls into a single transaction.

For instance, incrementing an attribute via read-then-write should still be protected with a `Lock` if multiple threads update concurrently and correctness depends on the value not changing between the two steps.

~~~python
from threading import Lock, Thread


class SafeCounter:
    def __init__(self):
        self._value = 0
        self._lock = Lock()

    def increment(self):
        with self._lock:
            self._value += 1

    def value(self):
        with self._lock:
            return self._value


counter = SafeCounter()


def worker(repetitions):
    for _ in range(repetitions):
        counter.increment()


threads = [Thread(target=worker, args=(10000,)) for _ in range(4)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()

assert counter.value() == 40000
~~~

The lock protects the counter's read-modify-write. The example does not rely on a particular assignment or bytecode happening not to be interrupted.

## 18. Testing Race Conditions and Invariants

Race conditions can be rare and schedule-dependent. One successful run does not prove a program is safe.

Testing techniques:
- Use multiple workers and repeat operations under high contention.
- Use barriers/events to force two threads to pause right at the boundary between check and act.
- Compare results against a sequential reference model.
- Verify invariants after each batch or after all threads finish.
- Use stress tests, randomized schedules, or concurrency testing tools if supported by the platform.
- Record invocation/return histories to check whether they can be ordered into a linearizable sequence.

For example, an inventory test should confirm:
- Successful purchases do not exceed initial stock.
- Stock is never negative.
- Final stock equals initial stock minus successful purchases.
- No two transactions receive the same unique unit identifier.

Tests must verify both outputs and invariants, not merely check that the program does not crash.

## 19. Common Mistakes and Design Rules

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Assuming thread-safe methods make a method sequence thread-safe | Check-then-act race | Use atomic compound APIs or a lock covering the entire sequence |
| Locking reads and writes separately | Another thread interleaves between check and act | One critical section protecting the invariant |
| Protecting only one access path | Other paths mutate data outside the lock | All access paths follow the same protocol |
| Checking queue non-empty then popping | Another thread steals the element | Use atomic `try_dequeue` |
| Thinking the GIL protects business logic | Lost update or invariant violation | Use explicit lock/atomic APIs |
| CAS on one field when invariant spans multiple fields | State can become half-old, half-new | Use transactions, locks, or packed state |
| Ignoring ABA | CAS succeeds on a recycled lifecycle state | Version tags and proper memory reclamation |
| Acquiring multiple locks without an order | Deadlock | Global lock ordering |
| Holding broad locks forever | Contention and low throughput | Measure first, then consider sharding |
| Testing only once | Misses rare schedules | Stress testing, barriers, and invariant checks |

Core rule: identify the invariant, identify every operation that can change the invariant, and place a synchronization boundary encompassing all of them. Choose the simplest mechanism that satisfies the required semantics.

## 20. Mechanism Selection Process and Self-Check Questions

### Design Process

1. **Write down invariants:** what conditions must hold after every logical operation?
2. **Identify check–act sequences:** where is data read and where is it updated?
3. **List dangerous interleavings:** what can another thread alter between two steps?
4. **Look for atomic compound APIs:** put-if-absent, fetch-add, try-pop, compare-and-set, or transactions.
5. **If no suitable API exists, use a lock:** hold the lock from before the check until after the update.
6. **Protect every access path:** do not allow any method to bypass the same protocol.
7. **Determine the guarantee level:** atomicity, linearizability, isolation, or eventual consistency.
8. **Handle multiple locks:** establish a lock acquisition order to prevent deadlock.
9. **Test concurrency:** use barriers/stress tests and compare against a sequential model.
10. **Measure performance:** tune lock granularity only after invariants are properly protected.

### Self-Check Questions

1. Why can a map with thread-safe `get` and `put` still suffer races during check-then-act?
2. What is interleaving? Describe a schedule that produces a lost update.
3. What dangerous time window does TOCTOU describe?
4. Why does locking individual statements separately fail to protect the invariant of an entire sequence?
5. What does atomicity mean at the logical operation level?
6. What does linearizability require regarding linearization points and real-time order?
7. Why is checking `empty` followed by `dequeue` not equivalent to an atomic `try_dequeue` operation?
8. Which steps of a purchase operation must a critical section encompass?
9. How does lock granularity affect contention and correctness?
10. How can deadlock be avoided using a lock-ordering rule?
11. How does CAS work, and when must an optimistic loop retry?
12. How does the ABA problem occur in lock-free structures?
13. Why does a transaction need proper isolation in addition to commit/rollback?
14. How does a version column help detect lost updates?
15. Why should one not rely on the GIL to protect check-update sequences?
16. Which invariants should be verified in a stress test?

**Takeaway:** Individually safe operations protect only single operations. A check-then-update sequence can still be interleaved by another thread, leading to TOCTOU, lost updates, or invariant violations. Use atomic compound APIs, locks spanning the entire critical section, CAS for retryable updates, or transactions with appropriate isolation. Guarantees must be chosen based on the problem's invariants; never infer atomicity of an entire sequence from thread-safe labels on individual methods.
