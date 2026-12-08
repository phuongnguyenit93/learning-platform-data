# Reproducing a Data Race and Evaluating a Synchronization Approach

An online store has **one** item left in stock. Two customers click the order button at the same time. If both requests read "1 left" and then both confirm the order, the system may record two orders for a single item. Each request appears to run properly on its own, yet **the combined result violates business rules**.

The same issue arises when two threads increment a counter, two clerks update one record, multiple processes share a file, or services write concurrently to a database. This foundational lab connects computational thinking, data state, logic, algorithms, data structures, and complexity to how programs execute on **operating systems, networks, and databases**.

In this lesson, you will intentionally construct a buggy interleaving, fix it using an appropriate synchronization mechanism, and **evaluate it against correctness criteria**. All experiments use standard Python and local in-memory data on your own machine; no external services are needed.

## 1. Objectives and Expected Outcomes

Upon completion, you will be able to:

1. Explain concurrency, critical sections, race conditions, lost updates, mutual exclusion, and atomicity.
2. Sketch a read–compute–write interleaving that yields wrong results even though every thread runs valid statements.
3. Write a small experiment that reproduces the bug **intentionally and reproducibly** using two Python threads and a synchronization point.
4. Fix the experiment with a shared lock, define the exact critical-section scope, and explain why lock placement matters.
5. Design correctness checks based on invariants, contrast them with timing measurements, and state the limits of results.
6. Relate in-process synchronization to database transactions, network requests, and multi-process or multi-server scenarios.

**Practice deliverable:** code containing both an "unprotected" and a "locked" version, a prediction-vs-result table, an interleaving diagram, and an explanation of why the locked variant preserves the invariant.

## 2. Environment Setup and Experiment Rules

Prerequisites:

- Python 3 and the ability to run a local Python script.
- A text editor and command-line window.
- Familiarity with variables, functions, conditionals, addition, dictionaries, and reading `assert` results.

The **threading** module is part of Python's standard library; no third-party packages are needed. This lab does not run load tests, touch production databases, or modify anyone else's accounts or data.

Create a new Python file in your practice folder or use a local Python environment. The complete code in Section 5 runs standalone. You do not need to run earlier snippets separately to observe the core behavior.

Note that **"concurrency" is not synonymous with "parallelism"**. Two tasks may interleave in time on a single CPU core, or execute truly in parallel across multiple cores. Race conditions concern **the relative ordering of state observations and updates**, without requiring two instructions to run at the exact same physical instant.

## 3. Building the Model: State, Operations, and Invariants

### 3.1. A Seemingly Simple Increment

Suppose a shared counter starts at 0. Two threads A and B each need to increment the counter once.

Each increment can be modeled as three logical steps:

1. **Read:** fetch the current counter value.
2. **Compute:** add 1 to the value just read.
3. **Write:** store the new result back to the counter.

We represent this as:

~~~text
Initial value: count = 0
Thread A: read(count) → local_A → local_A + 1 → write(count)
Thread B: read(count) → local_B → local_B + 1 → write(count)
~~~

If both increments complete properly, the **post-experiment invariant** is:

~~~text
final_count = initial_count + requested_increments
            = 0 + 2
            = 2
~~~

More generally:

\[
 C_{\text{final}} = C_{\text{initial}} + N
\]

where \(N\) is the number of completed valid increments. This is the **correctness condition** to verify, regardless of how fast or slow the program runs.

In this lesson, the shared variable is a Python dictionary containing key **count**. Using a dictionary highlights that threads share references to a mutable state; choosing a data structure does not automatically make increments atomic.

### 3.2. An Interleaving That Loses an Update

One possible execution schedule:

| Order | Thread A | Thread B | Shared Counter |
|---:|---|---|---:|
| 0 | Not started | Not started | 0 |
| 1 | Reads 0 into A's local variable | Waiting | 0 |
| 2 | Waiting | Reads 0 into B's local variable | 0 |
| 3 | Computes 0 + 1 = 1 | Waiting | 0 |
| 4 | Waiting | Computes 0 + 1 = 1 | 0 |
| 5 | Writes 1 | Waiting | 1 |
| 6 | Done | Writes 1 | **1** |

Both threads "incremented", yet the final value is **1 instead of 2**: the second write overwrote the effect of the first write. This is a **lost update**.

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant C as Shared Count
    participant B as Thread B
    A->>C: Read count = 0
    C-->>A: 0
    B->>C: Read count = 0
    C-->>B: 0
    A->>C: Write count = 1
    B->>C: Write count = 1
    Note over A,B: Both increments finished, yet count equals 1
~~~

If A completed its entire read–compute–write before B began reading, the result would be 2. Thus, identical inputs and operation counts yield **results dependent on task interleaving**.

### 3.3. How Does a Data Race Differ from a Calculation Error?

In the example above, each thread's arithmetic **0 + 1** is completely accurate. The flaw is reading and writing based on state already modified by another thread before the current operation finishes.

- **Race condition:** outcome or behavior depends on the relative order or timing of concurrent operations in a way that can cause errors.
- **Data race:** in common parallel programming usage, multiple threads access the same memory location without required synchronization, with at least one access being a write. Exact definitions and consequences depend on the language memory model.
- **Lost update:** one update overwrites another because both relied on a prior value; this is an observable consequence.

Not every race condition is a low-level memory data race; databases and distributed systems exhibit races at transaction and message levels. This lesson uses **data race** broadly to focus on erroneous updates caused by concurrent execution.

## 4. Why Running Once Is Rarely Enough

If you simply spawn two threads running:

~~~python
old = state["count"]
state["count"] = old + 1
~~~

you **might** observe 2 because the OS scheduler happens not to interleave them in a failing way. Passing 10 runs in a row still does not prove thread safety.

A good test controls the **interleaving point** to trigger the critical case rather than hoping the scheduler stumbles into it. Python provides **threading.Barrier** to force both threads to finish reading before either proceeds to write.

A Barrier coordinates threads at a rendezvous point, yet **synchronizing to force a buggy schedule** does not protect shared state. In the first experiment, the Barrier sits **between reading and writing**, forcing both threads to use the stale value.

## 5. Practice A — Reproducing the Bug Predictably

Here is the complete program using two threads and an in-memory counter. Run with Python 3; no network or external service is needed.

~~~python
from threading import Barrier, Lock, Thread


def run_two_threads(job):
    threads = [Thread(target=job) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


def reproduce_lost_update():
    state = {"count": 0}
    after_read = Barrier(2)

    def increment():
        # Both threads read the stale value before the rendezvous.
        old = state["count"]
        after_read.wait()
        # After the rendezvous, both write old + 1.
        state["count"] = old + 1

    run_two_threads(increment)
    return state["count"]


def increment_with_lock():
    state = {"count": 0}
    start_together = Barrier(2)
    mutex = Lock()

    def increment():
        # Rendezvous is OUTSIDE the lock-held region.
        start_together.wait()
        with mutex:
            old = state["count"]
            state["count"] = old + 1

    run_two_threads(increment)
    return state["count"]


unsafe_result = reproduce_lost_update()
safe_result = increment_with_lock()

print("Unprotected:", unsafe_result)
print("With lock:", safe_result)

assert unsafe_result == 1
assert safe_result == 2
print("Invariant checks completed.")
~~~

With this Barrier placement and assuming threads complete normally, expected output is:

~~~text
Unprotected: 1
With lock: 2
Invariant checks completed.
~~~

**Why is the first outcome reproduced intentionally?** Both A and B read 0, then wait for each other at the Barrier. Once both cross the rendezvous, each holds local **old = 0**; regardless of write order, the final value is 1. This is a controlled interleaving without using `sleep` to guess scheduler timing.

**Why does the second equal 2?** Both threads reach the rendezvous, yet only one can enter the locked region at a time. The first reads 0 and writes 1 before releasing the lock; the second can read **only afterward**, so it reads 1 and writes 2.

**Distinguish their roles:** `Barrier` aligns thread timing for the experiment; `Lock` prevents threads from executing read–compute–write on shared state simultaneously.

### 5.1. Statement-by-Statement Analysis

| Component | Effect | Key Reminder |
|---|---|---|
| `state = {"count": 0}` | Creates shared state | Threads hold references to the same dictionary |
| `Thread(target=job)` | Creates a thread executing `job` | Actual scheduling is decided by OS and runtime |
| `start()` | Starts the thread | Does not mean the thread finishes immediately |
| `join()` | Waits for thread completion | Waits for termination; **does not protect** updates |
| `Barrier(2)` | Waits for two threads before proceeding | Used to align timing in the experiment |
| `Lock()` | Creates a mutual exclusion lock | All operations sharing the state must use it |
| `with mutex` | Acquires on entry and releases on exit | Wrap the entire read–compute–write sequence inside |
| `assert` | Verifies expected conditions | Passing one run does not prove overall system safety |

### 5.2. A Common Lock-Placement Mistake

The snippet below uses a lock, yet **still fails** to make the increment atomic:

~~~python
# Incorrect lock scope example: for illustration only.
with mutex:
    old = state["count"]

# Another thread can modify state in this gap.
with mutex:
    state["count"] = old + 1
~~~

Two separate `with mutex` blocks do not protect the composite operation. Between the blocks, another thread can read and update the counter. Therefore, the critical section must enclose **every step dependent on that shared state**:

~~~python
with mutex:
    old = state["count"]
    state["count"] = old + 1
~~~

Also, creating a separate lock object per thread does nothing: threads must share **the same coordination lock** to protect a shared resource.

### 5.3. Why Must the Barrier Sit Outside the Lock?

If Thread A acquires `mutex` and then waits at `Barrier(2)`, Thread B can never reach the Barrier because it is blocked waiting for that same `mutex`. A waits for B, B waits for A: the program hangs.

~~~text
Avoid:
  acquire Lock → enter Barrier(2) → wait for other thread

In this experiment:
  enter Barrier(2) → acquire Lock → read–compute–write → release Lock
~~~

This illustrates **deadlock**. Beyond correctness, synchronization design must ensure tasks can make progress and terminate.

## 6. Practice B — Evaluating Before and After Synchronization

### 6.1. Predict Before Running

Before running the code, fill in the prediction column by reasoning from the interleaving and lock scope.

| Variant | Initial Value | Increments Requested | Correct Target | Predicted Result |
|---|---:|---:|---:|---:|
| A. Read then rendezvous at Barrier, unlocked | 0 | 2 | 2 | 1 |
| B. Rendezvous first, lock around full read–write | 0 | 2 | 2 | 2 |

After running, record actual outputs in a separate table. For Variant A, the goal is **demonstrating that a failure schedule can occur**, not claiming every unlocked increment always fails. For Variant B, passing in the experiment shows the protection works under **the tested schedule**.

### 6.2. Evaluation Criteria Must Follow an Order

Evaluating synchronization requires at least four dimensions:

| Dimension | Question | Observation Method |
|---|---|---|
| **Correctness** | Is invariant `count = 2` preserved after two operations? | `assert` result after joining both threads |
| **Liveness** | Do threads finish without hanging? | Observe completion; use timeouts in advanced tests |
| **Performance** | How much waiting overhead does the lock add? | Measure total time under identical load across trials after correctness holds |
| **Scalability** | As threads and contention rise, how do metrics shift? | Test load tiers in permitted environments and report distributions |

Correctness must be verified **before** speed: a faster program producing wrong answers is not a valid substitute.

### 6.3. A Micro-Experiment Is Not a Performance Benchmark

In the program above, thread creation and Barrier waiting dominate a single integer addition. Thus you cannot run it twice and claim "Lock slows the program by x%".

For real performance evaluation:

1. Use the **same workload, operation count, and hardware conditions** across variants.
2. Compare only variants satisfying correctness; flag any failing variant explicitly.
3. Warm up appropriately, repeat trials, and report median and spread instead of cherry-picking a favorable run.
4. Separate setup time (spawning threads, generating data) from measured work when appropriate.
5. Test under low and high contention; measure completion time, throughput, wait times, and resource use when possible.
6. Record runtime version, thread count, data size, and measurement limits.

**No timing numbers are claimed from this lesson.** The initial example verifies only an interleaving and mutual exclusion principles.

## 7. What Does Synchronization Protect?

### 7.1. Critical Sections and Atomicity

A **critical section** is code that reads or updates shared state and must be coordinated so interleavings cannot break invariants. A sequence of steps is **atomic** with respect to other threads when they cannot observe disallowed intermediate states under the chosen synchronization model.

In the example:

~~~text
READ count
COMPUTE count + 1
WRITE count
~~~

Wrapping all three steps under one mutex respected by all threads serializes updates consistently. Either A before B or B before A is acceptable because both end with `count = 2`.

If one thread updates the counter **without acquiring the shared mutex**, other threads using the mutex cannot prevent corruption. Synchronization must be a shared rule covering every read/write path that can race.

### 7.2. Not Every Read Needs the Same Lock

If data is initialized once and threads only read it with no concurrent writes, synchronization needs differ. When data can mutate, consider whether readers may observe transient states.

For instance, an account record has fields **balance** and **total_spent** satisfying the invariant:

\[
 \text{balance} + \text{total\_spent} = \text{initial\_budget}.
\]

If a thread reads after `balance` decreases but before `total_spent` increases, it observes a state violating the invariant. Locking each field write individually is insufficient; readers need a consistent snapshot or participation in the same synchronization protocol.

### 7.3. Mutual Exclusion Does Not Solve Everything

| Phenomenon | Description | Prevention Question |
|---|---|---|
| Lost update | Two updates read the same prior value; one overwrites the other | Is the entire read–compute–write atomic? |
| Deadlock | Tasks wait on resources held by each other and stall | Is lock acquisition order consistent? Are tasks waiting inside locks? |
| Starvation | A task is repeatedly denied CPU or resource access | Do scheduling policies and contention starve a task? |
| Contention | Many tasks queue behind the same resource | Can lock hold time be shortened or state partitioned? |
| Check-then-act race | Condition changes between check and action | Are check and update inside one transaction/atomic region? |
| Inconsistent read | Reader observes half of a multi-step update | Are both reads and writes synchronized or using consistent snapshots? |

**The goal is not locking as much as possible.** Under-locking breaks correctness; over-locking increases waiting, inhibits parallelism, and risks deadlocks. Identify **invariants** first, then apply minimal sufficient protection.

## 8. Real-World Example: Classroom Seat Reservation

A class has one seat remaining. Two registration requests arrive over the network nearly simultaneously. The system must preserve:

\[
 0 \leq \text{seats\_remaining} \leq \text{total\_seats},
\]

and must never accept more registrations than allocated seats.

### 8.1. Unsynchronized Check-Then-Update

~~~text
Request A: reads remaining = 1
Request B: reads remaining = 1
Request A: if remaining > 0 then accept
Request B: if remaining > 0 then accept
Request A: writes remaining = 0
Request B: writes remaining = 0
~~~

The final table value `remaining = 0` looks valid, yet the system returned "registration succeeded" to **both users**. Checking only the final `remaining` value is insufficient; you must cross-check **accepted registrations**.

The invariant must span all coupled variables:

~~~text
accepted_registrations + seats_remaining = total_seats
~~~

If two registrations succeed when `total_seats` is 1, this invariant breaks even though `seats_remaining` is non-negative.

### 8.2. Database Transactions vs. In-Memory Locks

When multiple processes or servers handle registrations, a **threading.Lock** inside one Python process cannot coordinate other processes. Protection belongs where shared state actually lives, usually in the **database**.

One approach is a conditional update in a single SQL statement:

~~~sql
UPDATE classes
SET remaining = remaining - 1
WHERE class_id = :class_id
  AND remaining > 0;
~~~

The application checks the affected row count:

- If **1 row** updated, decrementing the seat succeeded.
- If **0 rows** updated, the class does not exist or has no seats left; return an appropriate business outcome.

If a registration record must also be inserted, both decrementing `remaining` and inserting the registration must run in **the same transaction**, with appropriate constraints and isolation levels for the DBMS. On failure, roll back so seats are never decremented without a matching registration.

Executing an UPDATE inside a database transaction does not automatically make an **entire multi-step workflow** atomic. Unique constraints, retry handling, and clear transaction boundaries are still required.

### 8.3. Why Networks Make the Problem Harder

Suppose the user clicks "register", the server commits successfully, and the response is lost on the wire. The browser retries. If the server treats the retry as a brand-new registration, it may create a duplicate entry or deduct another seat.

This is the **request retry and idempotency** problem. A common solution assigns a unique action ID to the registration attempt and stores the outcome keyed by that ID. On receiving the same action ID again, the server returns the stored outcome instead of running another transaction. Checking and recording the action ID must be **atomically bound** to the business operation (e.g., via unique constraints and transactions) so two concurrent requests cannot both see "unprocessed".

~~~mermaid
flowchart TD
    A["Receive request with action ID"] --> B{"Action ID already processed?"}
    B -- "Yes" --> C["Return stored result"]
    B -- "No" --> D["Transaction: check condition and write update"]
    D --> E{"Transaction succeeded?"}
    E -- "No" --> F["Roll back and return appropriate status"]
    E -- "Yes" --> G["Record result under action ID"]
    G --> H["Return result"]
~~~

The diagram shows business logic; in real implementations, checking and recording the action ID **must be atomically bound** to the business update using suitable mechanisms (such as unique constraints and transactions) so two concurrent requests cannot both see "not processed".

## 9. Common Synchronization Mechanisms and When Each Fits

| Mechanism | Typical Scope | Strengths | Risks or Limits |
|---|---|---|---|
| **Mutex/Lock** | Threads sharing memory in one process | Simple, clearly protects critical sections | Contention, deadlocks if misused; does not span processes |
| **Semaphore** | Bounding concurrent access to a region or resource | Useful for connection or concurrency limits | Does not replace atomicity for specific data updates |
| **Queue + single worker** | Multiple producers sending work to one state owner | Serializes updates and decouples tasks | Needs error handling, backlog, duplicates, durability handling |
| **Atomic operations** | Runtime/hardware-supported atomic primitives | Reduces mutex need for simple updates | Cannot keep multi-variable invariants consistent alone |
| **Database transactions** | Concurrent connections updating persistent data | Provides atomicity and DBMS-defined isolation | Must pick constraints, isolation, deadlock and retry handling |
| **Optimistic concurrency control** | Read version, write only if version unchanged | Avoids long locks when contention is rare | Conflicts require retries or user notice; high contention thrashes |
| **Distributed lock / coordinator** | Multiple processes or servers | Coordinates exclusivity across nodes | Timeouts, disconnects, lease expiry, network partitions; not a substitute for DB transactions |

**Pick the mechanism matching the actual shared resource.** If a counter lives inside one process, a shared mutex may suffice. If data resides in a multi-server database, enforce atomicity and consistency at the database. If state spans multiple distributed stores, define consistency, fault tolerance, and recovery workflows explicitly.

## 10. How Synchronization Connects to Foundational Concepts

| Area | Connection to Practice |
|---|---|
| **Computational thinking** | Decompose updates into read, compute, write; identify conditions that must hold |
| **Information representation** | Shared variable and local copy can diverge at the same instant |
| **Logic** | Use preconditions, postconditions, invariants, and assertions to verify correctness |
| **Algorithms** | Two interleavings of the same steps can produce different outcomes |
| **Data structures** | Shared dictionaries or arrays do not automatically make multi-step updates atomic |
| **Complexity** | Per-increment work is small, yet contention can serialize execution as threads grow |
| **Operating systems** | Schedulers switch CPU across threads; mutexes and semaphores coordinate access |
| **Computer networks** | Latency, dropped responses, and retries create additional concurrency edge cases |
| **Databases** | Transactions, row locks, versioning, and constraints protect persistent state |
| **Practical problems** | Ordering, seat reservations, account balances, profile updates, inventory |

### 10.1. CPython's GIL Does Not Make This Example Moot

Some Python implementations use a **Global Interpreter Lock (GIL)** with specific execution mechanics, yet that **does not make application-level read–compute–write atomic**. Even when single bytecode operations run under an internal lock, splitting an operation into multiple steps still allows unwanted interleavings.

This lab explicitly places a **Barrier** after reading to demonstrate the logic error reliably without relying on specific syntax getting preempted at a lucky instruction. Runtime internals vary across Python versions and implementations; invariant protection must still be reasoned about at the algorithm level.

### 10.2. Complexity and Waiting Time

A simple read–add–write has bounded steps and is typically described as **O(1)** in counter size. Yet if \(N\) tasks contend for **one mutex**, critical sections execute sequentially, so total duration may not shrink as threads are added. Total time also depends on lock wait time, context-switch overhead, scheduling, and non-critical work.

Reducing contention may involve shrinking critical sections, partitioning independent state, aggregating thread-local totals before merging safely, or using suitable atomic primitives/data structures. Every optimization must be checked against the same **business invariants**, never trading correctness for flattering speed numbers.

## 11. Diagnostic Workflow When Suspecting a Race

When a system fails intermittently and does not reproduce right away, follow this sequence:

**Step 1 — Write the invariant.** What must always hold? E.g., "allocated seats + remaining seats = capacity" or "each action ID takes effect at most once".

**Step 2 — Identify shared state.** Which variable, row, file, cache, queue, or service is read or written by multiple tasks?

**Step 3 — Break operations into logical steps.** Inspect check-then-act, read–modify–write, and multi-table sequences.

**Step 4 — List possible interleavings.** Can two tasks read before either writes? Can a message arrive twice? Can a partial update be observed?

**Step 5 — Reproduce under control.** Use mock data, Barriers, rendezvous points, or targeted test harnesses. Do not rely on `sleep` as conclusive proof.

**Step 6 — Choose synchronization boundaries.** Within one process use mutexes; across DB connections use transactions/constraints; in distributed systems handle retries, disconnects, and replicated state.

**Step 7 — Re-evaluate.** Verify invariants, liveness, duplicate requests, and wait contention. Only then measure performance under appropriate load.

## 12. Common Misconceptions

### "It passed 1,000 runs, so there is no race condition"

Those runs may have hit favorable schedules. Randomized runs help catch bugs, yet cannot replace reasoning about shared state and critical sections.

### "Calling `join()` eliminates races"

`join()` makes the main thread wait for worker threads to finish. It does not stop worker threads from reading and writing shared variables concurrently while running.

### "Putting a `Lock` somewhere is enough"

A lock protects only code paths that acquire **that exact same lock**. Locking only the read or giving each thread its own lock does not protect a composite operation.

### "Adding `sleep` makes experiments deterministic"

`sleep` shifts schedule probabilities but never guarantees absolute ordering across threads in all environments. `Barrier` is better for constructing a deterministic rendezvous in examples.

### "An application-level `Lock` protects the database"

Across multiple processes, servers, or independent connections, an in-memory lock inside one process does not coordinate other writers. Enforce protection where shared state actually resides.

### "One SQL `UPDATE remaining` handles the whole registration"

If the flow also creates orders, logs payments, or stores idempotency keys, related actions need transactional consistency and error handling. A single `UPDATE` does not protect cross-step invariants.

### "Synchronization forces every task to run sequentially"

Only regions that could violate invariants need coordination. Independent work can run concurrently; the goal is correctness with reasonable performance.

## 13. Self-Practice Exercises

### Exercise 1 — Sketching Interleavings

Two threads increment `count` starting at 5. Construct one read–compute–write interleaving ending at 6, and another ending at 7.

*Hint:* Lost-update schedule: A reads 5, B reads 5, A writes 6, B writes 6. Correct schedule: A reads 5, A writes 6, B reads 6, B writes 7. The +1 computation sits between each thread's read and write.

### Exercise 2 — Finding the Lock Placement Bug

~~~python
def add_one(state, lock):
    with lock:
        old = state["count"]
    state["count"] = old + 1
~~~

**Question:** Why can this function still lose updates? Rewrite it to protect the full operation.

*Hint:* Put the read, addition, and write inside the same shared `with lock` block.

### Exercise 3 — Distinguishing Rendezvous from Mutual Exclusion

Explain why the Section 5 program uses **Barrier** in both the unprotected and locked variants, yet only the locked variant preserves the invariant. What happens if `Barrier(2)` is placed inside `with mutex` in both threads?

*Hint:* `Barrier` only aligns two threads at a point; `Lock` prevents simultaneous entry to the critical section. Putting the Barrier inside the lock can deadlock because the second thread cannot enter the lock to reach the Barrier.

### Exercise 4 — Seat Reservation Scenario

A room has 30 seats, with 29 sold. Two booking requests both succeed while the database shows `remaining = 0`. State one violated invariant, a likely cause, and a data-layer fix.

*Hint:* Accepted bookings plus remaining seats must equal 30. Both requests could read `remaining = 1` before confirming. Consider a conditional decrement inside a transaction with suitable constraints.

### Exercise 5 — Duplicate Requests from Network Drop

The server processed a registration, yet the browser lost the response and resent the same action. Why is a mutex inside a single server insufficient if the service runs across multiple servers? Propose a design mitigating duplicate requests.

*Hint:* Use a unique action ID and atomic check-and-store at the shared data layer; on receiving the same ID again, return the stored result.

### Exercise 6 — Responsible Performance Analysis

A team reports the unlocked counter ran 40% faster in tests, though the final count fell below the requested increments. Should that justify removing the lock?

*Hint:* No. The two versions do not meet the same correctness requirement. Benchmark only invariant-preserving approaches under identical load and environment, then optimize contention.

### Exercise 7 — Protecting Coupled Fields

A wallet has `balance = 100` and `total_spent = 0`, which must always sum to 100. A spend-20 operation updates `balance` and `total_spent` sequentially. Describe how a reader could observe a sum of 80 and propose a control.

*Hint:* A reader runs after `balance` drops to 80 and before `total_spent` rises to 20. Protect both updates together and ensure readers observe a consistent state.

### Exercise 8 — Scaling the Experiment

Design an experiment with 4 threads, each incrementing a shared counter 10 times. Specify:

1. Expected final value if every operation succeeds.
2. Invariant to check.
3. Lock placement covering read–compute–write.
4. Why passing one run cannot prove correctness.

*Guidance:* Expected final value is **40** starting from 0. Every increment must share the same synchronization mechanism. Check multiple interleavings, error paths, and liveness; one successful run proves correctness only for that observed schedule.

## 14. Practice Completion Checklist

| Item | Verification |
|---|---|
| Problem model | Described initial count, two increments, and invariant final count = 2 |
| Race schedule | Sketched how both threads read 0 before writing |
| Buggy version | Used `Barrier` after reading to reliably produce 1 |
| Synchronized version | Used one shared `Lock` covering read–compute–write |
| Synchronization placement | Explained why `Barrier` sits outside `Lock` in this experiment |
| Verification | Used `assert` checking both buggy and correct outcomes |
| Limits of conclusions | Distinguished bug reproduction from full safety proof and performance benchmarking |
| Real-world connection | Explained why database transactions are needed across multiple processes or servers |

## 15. Core Terminology

| Term | Explanation |
|---|---|
| Concurrency | Multiple tasks making progress, potentially interleaved in execution |
| Parallelism | Multiple tasks executing simultaneously on separate compute resources |
| Shared state | Data observable or mutable by multiple tasks |
| Interleaving | Ordering in which steps from different tasks mix in an execution trace |
| Race condition | Behavior or outcome that can go wrong due to operation order or timing |
| Lost update | One write overwriting the effect of another based on a stale value |
| Invariant | Condition that must remain true at specified points |
| Critical section | Code accessing shared state that must be coordinated under concurrency |
| Atomicity | Multi-step operation observed as an indivisible unit under the given model |
| Mutex / Lock | Mechanism allowing at most one thread to hold the lock at a time |
| Barrier | Synchronization point waiting for a specified number of tasks before proceeding |
| Deadlock | Tasks waiting on one another so none can make progress |
| Transaction | Data operation unit with commit/rollback and DBMS-defined consistency |
| Idempotency | Repeating the same request causes no unintended extra business effect |

## Conclusion

Data races do not start from faulty arithmetic, but from **individually valid calculations lacking coordination over shared state**. By splitting increments into read–compute–write, forcing an interleaving with `Barrier`, and guarding the critical section with `Lock`, we clearly observe how lost updates arise and how they are prevented within a single process. The crucial evaluation step is writing **invariants**, verifying correctness and liveness before optimizing speed. When moving from an in-memory counter to bookings, orders, or networked services, the principle holds while the mechanism moves to where shared state actually resides: database transactions, consistency constraints, and idempotent retry handling. This is a practical application of algorithmic thinking, data structures, operating systems, and networking toward building reliable software.
