# Deadlock, Livelock, Starvation, and Distinguishing Symptoms

A learning platform has four workers processing submissions. At times all workers stop at lock acquisition; at times workers keep running and repeatedly retrying while no submission gets graded; and at times most submissions finish normally while **one specific submission waits forever**. All three cases share the symptom of "no progress," yet their causes and fixes can be completely different:

- **Deadlock:** a group of tasks wait on one another in a cycle, and none in the group can advance on its own unless conditions change.
- **Livelock:** tasks keep changing state or reacting, yet that coordination continuously prevents the intended work from **making progress**.
- **Starvation:** a task is repeatedly denied the CPU, lock, or resource it needs, **while other tasks may still make progress**.

These three concepts all belong to the **liveness** class of problems in concurrent systems. They are not synonymous with race conditions, cannot be distinguished solely by asking "is CPU usage high?", and do not automatically disappear when switching from threads to processes, from mutexes to databases, or from synchronous to asynchronous processing.

This lesson belongs to the **Concurrency and Parallelism** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** course. We use reasoning about state, wait conditions, graphs, invariants, scheduling algorithms, and complexity to analyze operating systems, threads, processes, queues, APIs, and database transactions. The Python/SQL examples note their scope of applicability and prefer bounded simulations so they do not intentionally hang the learning environment.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **concurrency** from **parallelism**, and **safety** from **liveness**.
2. Explain deadlock, livelock, and starvation in terms of **state, wait conditions, processing loops, and resource access rights**.
3. Draw a **resource-allocation graph** and a **wait-for graph**, and explain the role of cycles and assumptions about resource types.
4. Analyze the four Coffman conditions and strategies for **deadlock prevention, avoidance, detection, and recovery**.
5. Explain why "polite" yet symmetric retries can cause livelock and why **backoff with jitter**, arbitration, or tie-breaking priorities can help.
6. Recognize starvation caused by **unfair scheduling, locks without ordering guarantees, priorities, queues, and long-held resources**.
7. Distinguish **priority inversion**, lock convoys, races, lost wakeups, I/O waits, and overload from the three core phenomena.
8. Apply mitigations: consistent lock ordering, short critical sections, timeouts/deadlines, safe cancellation, fairness, admission control, and idempotency.
9. Read thread dumps, lock information, wait-for graphs, queue metrics, and logs to **isolate symptoms at the right layer**.
10. Design regression tests for concurrency failures across threads, processes, distributed systems, and databases.

## 1. Concurrency, Parallelism, and Program Progress

**Concurrency** is the structuring of multiple tasks so they can be active and interleave progress over the same time interval. **Parallelism** is the case where computations are genuinely executed simultaneously on multiple execution units, such as multiple CPU cores.

A single-core CPU can interleave two threads, achieving concurrency without executing both CPU instructions at the exact same instant. On a multi-core machine, multiple threads/processes can execute truly in parallel. In both cases, when shared resources exist, interleavings can affect both correctness and progress.

### 1.1. Safety and Liveness Answer Different Questions

| Property | Question | Example |
| --- | --- | --- |
| **Safety** | Does anything **bad** happen? | Two workers never overwrite the same score record thanks to an exclusive lock |
| **Liveness** | Does the expected **good** thing eventually happen? | A submission finishes processing when sufficient resources and valid conditions hold |
| **Fairness** | Does every eligible task receive an appropriate opportunity? | No normal job is starved indefinitely by high-priority jobs |
| **Bounded response** | Does completion occur within a time bound? | The API responds within the SLA deadline |

A program can keep data **never wrong** by holding a lock forever, yet doing so makes it **useless**: safety can be trivially preserved while liveness fails.

Conversely, a program that finishes very fast yet miscounts scores due to a lost update has liveness in the sense of terminating, while **lacking safety** with respect to business logic.

### 1.2. Assumptions Behind "Will Eventually Finish"

In computer science, a liveness statement usually depends on assumptions:

- Tasks are given execution opportunities by the scheduler according to the policy under consideration.
- Needed resources can eventually become available.
- Peers or external services do not fail permanently if the contract requires them to respond.
- No continuous stream of new work consumes all resources indefinitely without a fairness policy.

If the network partitions permanently or a worker crashes without a recovery mechanism, "waiting a very long time" does not necessarily prove a deadlock inside local mutexes.

## 2. Comparing the Three Concepts Side by Side

| Criterion | Deadlock | Livelock | Starvation |
| --- | --- | --- | --- |
| Core essence | Cyclic waiting or a stuck state that cannot release itself | State keeps changing yet fails to complete the task | A task fails to receive execution opportunities/resources even though progress can happen elsewhere |
| Tasks involved | A group stuck waiting on each other | A group keeps reacting without useful progress | One or some tasks are disadvantaged |
| Do threads still use CPU? | Usually no, if blocked on OS locks; polling is an exception | Usually still active, may consume CPU | May or may not; other tasks can still run |
| Final delivery/result? | The deadlocked group does not complete on its own | No useful progress for the involved group | Other tasks may finish; the starved one does not |
| Typical sign | A holds L1 waiting for L2; B holds L2 waiting for L1 | A/B repeatedly yield and switch strategies symmetrically | Old job is skipped as high-priority jobs keep arriving |
| Primary mitigations | Break wait cycles, avoid hold-and-wait, detect and recover | Break symmetry, arbitrate, backoff with jitter, guaranteed progress | Fair scheduling, aging, FIFO/quotas, limit lock hold time |

**Important:** this table compares **typical symptoms**, not a classification rule based solely on CPU charts. For example, livelock can sleep during backoff and show low CPU usage, whereas a deadlock implemented with busy-waiting can cause high CPU usage.

### 2.1. Three Minimal Scenarios

**Deadlock:**

```text
Worker A: holds lock STUDENT, needs lock COURSE
Worker B: holds lock COURSE, needs lock STUDENT

A will not release STUDENT before acquiring COURSE.
B will not release COURSE before acquiring STUDENT.
→ The wait cycle cannot break itself.
```

**Livelock:**

```text
A: Sees B wants the resource → yields.
B: Sees A wants the resource → yields.
A and B retry in lockstep at the same cadence.
Both keep changing state → neither uses the resource.
```

**Starvation:**

```text
Scheduler prioritizes jobs P1, P2, P3... that continuously arrive.
Job LOW has been waiting from the start yet is never selected.
High-priority jobs keep completing.
```

### 2.2. "Hanging" Is Not Enough to Conclude

When operators report "the service is hanging," ask further:

- **How many tasks are not progressing?** One job or the entire system?
- **Are they waiting on locks, I/O, queues, or running retries?**
- **Does the dependency graph contain a cycle?**
- **Are states changing continuously or frozen?**
- **Is another group continuing to finish normally?**

Without this evidence, jumping straight to "deadlock" easily leads to fixing the wrong layer.

## 3. Modeling Resources and Wait States

Suppose there are two workers and two lock resources:

- `W1`: grading worker.
- `W2`: statistics update worker.
- `L_A`: student record lock.
- `L_B`: course record lock.

To reason accurately, distinguish:

1. **Who currently holds which resource?**
2. **Who is currently requesting which resource?**
3. **Once granted the resource, can the task proceed to the release step?**

A wait edge represents the relation "to proceed, A must wait for B to perform some action." With mutexes, that may be waiting for the lock holder to release; with message passing, waiting for a reply from a process; with databases, waiting for a transaction holding a row lock.

### 3.1. Resource-Allocation Graph

In a **resource-allocation graph**:

- **Task vertices** represent workers/threads/processes.
- **Resource vertices** represent locks or resource objects.
- **Task → Resource edge**: the task is requesting the resource.
- **Resource → Task edge**: the resource is currently assigned to the task.

```mermaid
flowchart LR
    W1["Worker W1"] -->|"requests"| LB["Lock L_B"]
    LB -->|"assigned to"| W2["Worker W2"]
    W2 -->|"requests"| LA["Lock L_A"]
    LA -->|"assigned to"| W1
```

In this graph, each lock is a **single vertex**, with both request and assignment edges passing through it:

```text
W1 → L_B → W2 → L_A → W1
```

This is a **wait cycle**. When each resource has a single instance, nobody releases held resources voluntarily, and there is no cancellation/preemption mechanism, this cycle indicates deadlock.

### 3.2. Wait-For Graph

A **wait-for graph** omits resource vertices and connects tasks directly:

```mermaid
flowchart LR
    W1["W1 holds L_A"] -->|"waits for W2 to release L_B"| W2["W2 holds L_B"]
    W2 -->|"waits for W1 to release L_A"| W1
```

When one worker waits on an exclusive lock held by another worker, the edge `W1 → W2` expresses "W1 cannot proceed because W2 has not released the resource."

### 3.3. Cycle Meaning Depends on Assumptions

- With **a single instance of each resource type** and standard allocation semantics, a cycle in the resource graph is a **necessary and sufficient condition** for deadlock under standard assumptions.
- With **multiple instances of the same resource type**, a cycle may only be a **warning of potential danger**, not proof of deadlock by itself; another instance might still be released.
- In distributed systems, you must know whether edges were observed at a **consistent logical state**; collecting an inconsistent snapshot can produce false conclusions.

Therefore, detecting a cycle yields a solid conclusion only when the **resource model, holding rules, cancellation rules, and observation time** are clearly defined.

## 4. The Four Coffman Conditions for Deadlock

In the classic model for resources that cannot be arbitrarily preempted, deadlock requires four conditions to hold simultaneously:

1. **Mutual exclusion:** at least one resource can be owned by only one task at a time.
2. **Hold and wait:** a task holds at least one resource while requesting additional resources.
3. **No preemption:** the system cannot validly reclaim a resource held by a task without cooperation/recovery.
4. **Circular wait:** there exists a chain of tasks waiting for resources held by other tasks in the chain, forming a cycle.

### 4.1. Preventing Deadlock by Breaking at Least One Condition

| Condition | How to break or reduce risk | Trade-off |
| --- | --- | --- |
| Mutual exclusion | Immutable data, read-only sharing, per-session outputs | Not suitable for every mutable update |
| Hold and wait | Acquire all locks under one protocol, or release and retry if a lock is missing | Longer lock hold times or retry overhead |
| No preemption | Timeouts, aborting transactions and rolling back when recoverable | Not every resource can be safely preempted |
| Circular wait | Enforce a **global lock ordering** | Must follow the ordering across every code path |

**Note:** calling `release` on a held mutex before finishing an update can leave data corrupted. "Preemption" is only a valid strategy if there is a way to **roll back or restore invariants**.

### 4.2. The Four Conditions Guide Reasoning, Not Automatic Log Diagnosis

Having mutexes, a waiting API, and two workers does not automatically mean all four conditions hold in a specific cycle. You must verify the actual wait chain.

Conversely, deadlock can occur via **message passing** or DB transactions without being visible directly through application-level mutexes. What matters is the **dependency relation on resources or completion conditions**, not API names.

## 5. Deadlock Example with Two Mutexes

A common bug:

```python
# PYTHON PSEUDOCODE ONLY: DO NOT RUN DIRECTLY.
#
# lock_student = threading.Lock()
# lock_course = threading.Lock()
#
# Thread A:
#     with lock_student:
#         with lock_course:
#             update_student_then_course()
#
# Thread B:
#     with lock_course:
#         with lock_student:
#             update_course_then_student()
#
# If A holds student while B holds course, both wait on each other.
```

### 5.1. An Execution Trace That Can Deadlock

| Step | Thread A | Thread B |
| --- | --- | --- |
| 1 | Acquires `lock_student` | Not running yet |
| 2 | Holds `lock_student` | Acquires `lock_course` |
| 3 | Wants `lock_course`, starts waiting | Holds `lock_course` |
| 4 | Waits for B to release `lock_course` | Wants `lock_student`, starts waiting |
| 5 | Cannot enter critical section to release | Cannot enter critical section to release |

The system may still have idle CPU, the OS remains responsive, and other processes continue running; yet these two threads **cannot finish on their own** as written.

### 5.2. Deadlock Does Not Necessarily Consume 100% CPU

When threads block inside an OS lock primitive, the scheduler typically **does not schedule them on the CPU to retry continuously**. A low-CPU graph alongside long-hanging requests can fit deadlock, just as it can fit I/O wait or an empty queue.

### 5.3. Do Not Reproduce by Hanging the Learning Environment

For learning, inspect traces, build wait-for graphs, or use **acquire with timeout**. There is no need to spawn two non-daemon threads waiting forever so the test program cannot exit.

## 6. Common Prevention: Consistent Lock Ordering

If every update path acquires `lock_student` **before** `lock_course`, a thread cannot hold `lock_course` and wait for `lock_student` **under that rule**.

```python
import threading

lock_student = threading.Lock()
lock_course = threading.Lock()

state = {"student_updates": 0, "course_updates": 0}


def update_both() -> None:
    # Every task needing BOTH locks acquires student then course.
    with lock_student:
        with lock_course:
            state["student_updates"] += 1
            state["course_updates"] += 1


if __name__ == "__main__":
    threads = [threading.Thread(target=update_both) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    print(state)
    # {'student_updates': 8, 'course_updates': 8}
```

### 6.1. Ordering Must Be Followed Everywhere

Fixing one function is insufficient if another function still acquires `lock_course` before `lock_student`. A useful approach in larger projects is **defining lock ranks**:

```text
RANK_STUDENT = 10
RANK_COURSE  = 20
RANK_REPORT  = 30

Rule: a thread may only acquire an additional lock with a higher rank than any lock it currently holds.
```

If every path needing multiple locks follows strict ascending order, **wait cycles formed by those locks are eliminated**. However, this rule alone does not eliminate other cycles involving callbacks, messages, transactions, or external resources.

### 6.2. Do Not Re-Acquire the Same Lock Carelessly

Python's `threading.Lock` is **not reentrant**. A thread holding a `Lock` that attempts to acquire the same `Lock` again can self-deadlock. If reentrancy is needed, `RLock` has different semantics, though it still does not fix cycles across multiple locks.

Only use `RLock` when there is a clear design reason; it can mask convoluted call graphs instead of clarifying critical-section boundaries.

### 6.3. Keep Lock Scope Short

Avoid holding a mutex while:

- Calling a network API that might time out.
- Waiting on an empty queue.
- Waiting for user input.
- Running long CPU work that does not require protecting shared state.

Prepare data first, acquire the lock briefly to perform the update, then release; when multiple resources must be updated **consistently together**, choose the appropriate scope rather than shrinking it in a way that breaks invariants.

## 7. Timeouts Prevent Infinite Waiting, Not Deadlock Itself

A lock acquisition with a timeout can report **failure to acquire within the allowed window**:

```python
import threading

lock = threading.Lock()


def bounded_update() -> bool:
    acquired = lock.acquire(timeout=0.2)
    if not acquired:
        return False

    try:
        # Perform a small update while holding the lock.
        return True
    finally:
        lock.release()
```

Here, timeout only prevents the single `acquire` call from waiting forever; it does not guarantee that important work eventually completes.

### 7.1. What If Another Lock Is Already Held?

If a worker already holds `L1` and times out waiting for `L2`, it must **release `L1` on the error path**, and if state was partially modified, it must **roll back or finalize according to contract**. Returning an error while keeping `L1` held can make the incident worse.

### 7.2. Overall Deadline Differs from Per-Step Timeout

A request with a 2-second deadline might perform:

```text
acquire lock: 1.5s
DB call:      1.5s
send response:0.5s
```

If each step uses an independent 2-second timeout, total elapsed time can exceed the deadline. A better design tracks the **remaining time budget** across steps, subtracting elapsed cost.

### 7.3. Timeout Is a Symptom, Not the Root Cause

A lock acquisition timeout can result from:

- A real deadlock.
- A long critical section.
- The scheduler not granting CPU to the holder.
- Storage/network delays blocking the holder.
- Starvation of the waiter.
- System overload.

Thus a "lock timeout" report should record **who holds the lock, what it is doing, wait duration, and other dependencies**.

## 8. Deadlock Prevention, Avoidance, Detection, and Recovery

No single strategy fits every system. Approaches are typically grouped as:

### 8.1. Prevention: Design So Necessary Conditions Cannot Form

Examples:

- Global lock ordering.
- Avoiding holding locks across external service calls.
- Reducing shared mutable state.
- Using properly scoped transactions instead of application mutexes spanning multiple operations.

Prevention simplifies reasoning, though it can sometimes reduce concurrency if resources must be acquired together.

### 8.2. Avoidance: Grant Resources Only in Safe States

A classic algorithm is the **Banker's algorithm**, which assumes advance knowledge of tasks' **maximum resource demands**, available resources, and current allocations.

A state is **safe** if there exists a completion sequence in which each task can obtain its remaining needed resources, finish, and return resources so subsequent tasks can proceed.

This is a valuable teaching model for deadlock avoidance, yet **hard to apply directly** to many real services because maximum needs and return times are unknown in advance.

### 8.3. Detection: Inspect Wait States

A system can:

1. Collect which task owns which resource.
2. Collect which request each task is waiting on.
3. Build a wait-for graph.
4. Search for cycles under the appropriate resource model.
5. Identify participating transactions/threads.

For a **single-instance-per-resource** model, a DFS with active-path ("visiting") tracking detects cycles in `O(V + E)` where `V` is vertices and `E` is edges.

### 8.4. Recovery: Choosing How to Exit Once Deadlock Exists

In operating systems or DBMSs, recovery may include:

- Aborting a task/transaction as a **victim** to free resources.
- Rolling back uncommitted changes.
- Restarting work under controlled policies.
- Involving operators when safe automated recovery is impossible.

**Never simply unlock** half-updated shared state. You must account for **rollback, consistency, and retry idempotency**.

### 8.5. A Deadlock Error Does Not Mean Data Corruption

A database with deadlock detection can abort one transaction and **roll it back per DB guarantees**. The remaining transactions proceed, and the application decides whether to retry. This differs from a deadlock in native code holding mutexes around non-transactional in-memory mutations with no rollback mechanism.

## 9. Livelock: Continuous Activity Without Progress

Livelock differs from deadlock in that **tasks are not frozen waiting**. They keep observing, changing decisions, releasing and re-acquiring, retrying, or stepping aside, yet those actions **produce no useful completion**.

The classic analogy is two people meeting in a narrow hallway: both step left to yield, then both step right, repeatedly blocking each other.

### 9.1. Bounded Simulation

```python
def simulate_polite_livelock(rounds: int = 6) -> None:
    side_a = "left"
    side_b = "left"

    for round_no in range(1, rounds + 1):
        # Both follow the exact same rule in lockstep,
        # so they always pick the same side and collide again.
        collision = side_a == side_b
        print(round_no, side_a, side_b, "blocked" if collision else "pass")
        if not collision:
            return

        side_a = "right" if side_a == "left" else "left"
        side_b = "right" if side_b == "left" else "left"

    print("No progress in", rounds, "simulation rounds")


simulate_polite_livelock()
```

This is a **deterministic state model**, not an actual two-thread program. It illustrates the core idea: **each round executes activity and state transitions**, yet the goal state ("pass") is never reached.

### 9.2. In Real Systems, Livelock Can Look Like Symmetric Retries

```text
Worker A sees lock B is held → releases lock A and retries immediately.
Worker B sees lock A is held → releases lock B and retries immediately.
Both workers loop in lockstep.
→ States keep changing, yet neither worker finishes.
```

Not every `try_lock` failure loop is livelock. If one worker succeeds after a few tries, that is just **contention** or normal retry. Look at **the trend of useful progress**.

### 9.3. Livelock Does Not Require High CPU

If each retry includes a short `sleep`, two workers can use little CPU while still waking up together, yielding together, and failing together. Low CPU **does not rule out livelock**.

## 10. Fixing Livelock: Breaking Symmetry and Bounding Retries

Common strategies:

1. **Arbitration / tie-breaker:** worker ID or resource rank decides who yields and who proceeds.
2. **Backoff with jitter:** randomized wait intervals reduce the chance parties collide in lockstep.
3. **Fair queues:** replace chaotic retries with ordered entry.
4. **Timeouts and retry budgets:** return a meaningful error when progress stalls instead of retrying forever.
5. **Contention-reducing design:** partition resources, shrink critical sections, batch valid operations.

### 10.1. Fixing the Hallway Simulation with an Asymmetric Rule

```python
def choose_side(person_id: int) -> str:
    return "left" if person_id % 2 == 0 else "right"


side_a = choose_side(100)
side_b = choose_side(101)

print(side_a, side_b)  # left right
```

In this simple model, two people with differing ID parity pick opposite sides. This is **not** a universal traffic protocol; it illustrates that **a stable tie-breaking rule breaks symmetry**.

### 10.2. Backoff with Jitter

A retry policy often defines a delay bound:

$$
d_k = \min(d_{\max}, d_0\cdot 2^k),
$$

then picks a random delay within the interval or applies suitable jitter.

Illustration of **delay calculation** (does not send requests itself):

```python
import random


def retry_delay(attempt: int, base: float = 0.05, cap: float = 2.0) -> float:
    if attempt < 0:
        raise ValueError("attempt must be non-negative")
    window = min(cap, base * (2 ** min(attempt, 30)))
    return random.uniform(0.0, window)


for attempt in range(4):
    print(attempt, retry_delay(attempt))
```

Jitter makes parties **less likely to resynchronize at the same instant**; it does not strictly guarantee every worker succeeds. Always bound **attempt counts, total deadline, and resource access rate**, and only retry truly retryable errors.

### 10.3. Retries Can Introduce New Risks

If a DB write **already committed yet the client missed the response**, uncontrolled retries can create duplicate records or repeated side effects. You need **idempotency keys, transactions, and outcome-lookup contracts**. Fixing livelock via retries must not trade away data correctness.

## 11. Starvation: One Task Goes Unserved While Others Run

**Starvation** occurs when an eligible task wants to proceed yet is repeatedly preempted or bypassed by other tasks under current policy.

Starvation can happen in:

- **CPU scheduling:** low-priority tasks receive insufficient CPU for long periods.
- **Lock acquisition:** one thread waits for a lock indefinitely as other threads repeatedly snatch it.
- **Queue scheduling:** jobs at the tail or in a lower-priority class are never picked.
- **Network/DB pools:** one group of requests continuously consumes limited slots.
- **Reader–writer locks:** readers or writers starve depending on lock preference policy.

### 11.1. A Scheduler Always Favoring New Work

```python
def simulate_starvation(slots: int = 8) -> None:
    low_priority_job_waiting = True

    for slot in range(slots):
        high_priority_job = f"HIGH-{slot}"
        # Each slot receives a new high-priority job;
        # the scheduler always picks high_priority_job.
        print("slot", slot, "runs", high_priority_job)

    print("LOW still waiting:", low_priority_job_waiting)


simulate_starvation()
```

This bounded simulation demonstrates **the mechanism creating starvation risk**: if high-priority jobs arrive indefinitely, the low-priority job may never be selected. It does not claim all priority schedulers starve; many systems employ **aging, quotas, or CPU shares** to protect fairness.

### 11.2. The Whole System Need Not Stall

A service can sustain 2,000 jobs/minute overall while jobs from one tenant wait hours because resources always favor another tenant. **High aggregate throughput does not disprove starvation of a subset.**

### 11.3. Starvation Is Relative to a Task and Policy

You must specify **who** is starved and **what criterion** shows lack of service. A 10-second wait under a 100-second deadline may merely be temporary delay; concluding starvation requires evidence of **unbounded or prolonged unfair delay** when the task ought to be served.

## 12. Fairness: Multi-Level Remedies for Starvation

**Fairness** has several forms:

- **FIFO fairness:** earlier arrivals are considered before later ones in a defined queue.
- **Bounded waiting:** every eligible request waits at most a bounded number of turns/time under assumptions.
- **Proportional sharing:** allocating CPU/quotas by weight.
- **Aging:** increasing effective priority as wait duration grows.
- **Work conservation:** never leaving a resource idle while eligible work waits.

These properties are **not synonymous**. A scheduler can be work-conserving while still starving low-priority jobs.

### 12.1. Logical FIFO Queue Example

```python
from collections import deque

pending = deque(["LOW", "HIGH-1", "HIGH-2", "HIGH-3"])

while pending:
    job = pending.popleft()
    print("process:", job)
```

Each job appearing once with finite processing reaches its turn in FIFO order. In real systems, however:

- Jobs arrive at different times.
- One job can take a long time and block subsequent jobs.
- Multiple workers may finish in a different order than dequeue order.
- Retries, deferrals, or dependencies complicate service order.

FIFO governs **dispatch order**, not automatically deadlines or fairness in **CPU time**.

### 12.2. Aging

Suppose a system increases priority with wait time:

$$
p_{\text{effective}}(t) = p_{\text{base}} + \alpha\cdot \text{wait}(t),
$$

with `α > 0` and appropriate priority caps. As a job waits longer, it gradually becomes competitive against newly arriving higher-priority jobs.

This is an **illustrative model**; implementations must guard against overflow, unbounded priority growth, and starving another class of jobs.

### 12.3. Fair Locks Are Not Guaranteed by Every Library

Python's `threading.Lock` does not advertise a contract that **the longest-waiting thread always acquires the lock first**. Do not claim it is FIFO merely from observing ordered behavior in a single run.

When fairness is a business requirement, use a primitive, queue mechanism, or algorithm with **documented fairness guarantees**. Also weigh performance: strict fairness can lower throughput on certain workloads.

## 13. Priority Inversion: Related, Not Synonymous with Starvation

**Priority inversion** occurs when a high-priority task is delayed by a low-priority task, typically because the low-priority task holds a resource the high-priority task needs.

Example:

```text
LOW:    acquires mutex L, updating state.
HIGH:   needs mutex L, so blocks.
MEDIUM: repeatedly takes CPU because its priority exceeds LOW.
LOW:    cannot run enough to release L.
HIGH:   waits despite having the highest priority.
```

The root cause is the **dependency chain plus scheduling policy**: HIGH waits for LOW to release the lock, while LOW lacks CPU because of MEDIUM.

### 13.1. Priority Inversion Is Not Necessarily Deadlock

If LOW eventually runs, releases the lock, and HIGH proceeds, that is **priority-inversion delay**, not a deadlock wait cycle.

If delayed indefinitely, HIGH may suffer starvation under an unsuitable scheduling policy. Naming should reflect the **specific causal mechanism**, not just high-latency graphs.

### 13.2. Priority Inheritance

Some mutex/scheduler implementations support **priority inheritance**: when HIGH waits on a lock held by LOW, LOW temporarily inherits enough priority to run and release the lock, reducing preemption by MEDIUM.

Whether this is supported and effective depends on the **OS, primitive, configuration, and scheduler**. Never assume a generic Python `threading.Lock` provides priority inheritance.

### 13.3. Priority Ceiling and Critical-Section Discipline

Real-time systems may use the **priority ceiling protocol** or related rules to bound priority blocking. In typical web applications, a simpler step is **never holding locks across network calls or I/O waits**, and measuring lock hold duration.

## 14. Similar Symptoms That Are Different Bugs

| Symptom | Could be | Distinguishing question |
| --- | --- | --- |
| Two threads wait on each other across two locks | Deadlock | Is there a wait-for cycle? |
| Repeated acquire/release and retries never finish | Livelock | Is state changing without commits/completions? |
| One job never gets CPU or a lock | Starvation | Are other jobs continuously getting served? |
| Counter total is less than increment count | Race / lost update | Is read–modify–write unsynchronized? |
| Consumer waits even though producer signaled | Lost wakeup or broken condition protocol | Is the predicate checked under lock in a `while` loop? |
| All requests slow due to one long-held lock | Lock contention / convoy | Is the holder actively running and making progress? |
| Many workers wake up and fight over one job | Thundering herd | Are too many waiters awakened for one resource? |
| API waits on network/DB with no reply | I/O wait, partition, timeout, or hang in another service | Is there a dependency cycle or just an unresponsive peer? |
| CPU 100%, throughput near 0 | Busy spin, livelock, heavy algorithm, or retry storm | What is the CPU doing, and do retries yield useful state progress? |

**Rule:** do not classify solely by CPU utilization, thread count, or "feels stuck." Identify the **work progress condition**, inspect **where tasks wait**, and measure **useful outputs**.

## 15. Condition Variables: Avoiding Another Kind of Infinite Wait

A **condition variable** waits for a predicate over shared data, such as "the queue has an item," "the resource is ready," or "the task finished."

Learners often make this mistake:

```text
Consumer: checks that queue is empty.
Producer: appends item and sends notify.
Consumer: calls wait AFTER notify already happened.
→ Consumer may wait forever if no further notify arrives.
```

This is a **lost wakeup** or broken condition-wait protocol, not necessarily a deadlock with a **lock-holding cycle**.

### 15.1. Check the Predicate Under the Same Mutex

A Python pattern using `Condition`:

```python
import threading
from collections import deque

condition = threading.Condition()
queue = deque()
closed = False


def producer() -> None:
    global closed
    with condition:
        queue.append("grade-submission-71")
        closed = True
        condition.notify_all()


def consumer() -> list[str]:
    completed = []
    with condition:
        while not queue and not closed:
            condition.wait()

        while queue:
            completed.append(queue.popleft())

    return completed


if __name__ == "__main__":
    worker = threading.Thread(target=producer)
    worker.start()
    print(consumer())  # ['grade-submission-71']
    worker.join()
```

Key points:

- Check `queue` and `closed` while holding the condition's mutex.
- `wait` atomically releases the mutex while waiting and reacquires it before returning.
- Recheck the predicate in a **`while` loop**; never assume waking up guarantees data is present.
- The producer modifies state and notifies under the same protocol.

This illustrates **one producer / one consumer, one batch**. For continuous streams of items, loop consumption with proper queue-closing semantics; `completed` storage and shutdown logic must match real workload volume.

### 15.2. Why Recheck in a Loop?

A consumer can wake up when:

- A signal occurred, yet another consumer took the item first.
- The state changed again between notify and lock reacquisition.
- The primitive permits wakeups when the condition does not hold (*spurious wakeup*).

Hence **the predicate is the source of truth**, not the `notify` event alone.

### 15.3. Do Not Equate `notify_all` with Fairness

Waking many threads does not guarantee the longest-waiting thread gets the mutex first. When many consumers compete for a single item, `notify_all` can also trigger a **thundering herd** and waste overhead.

## 16. Deadlocks and Cyclic Waits in Asynchronous Programs

**Async/await** lets a task yield control while waiting for I/O or runtime events. It **does not eliminate logical dependency cycles**.

### 16.1. Two Coroutines Waiting on Each Other

Pattern:

```text
Task A only completes after seeing event B_done.
Task B only completes after seeing event A_done.

Neither task sets its own event before the other's condition is met.
→ Both tasks wait cyclically and cannot finish on their own.
```

This can occur on **one event loop, one thread, one CPU**. Concurrency does not require multi-core parallelism to deadlock.

### 16.2. Python Async Example with Timeout to Avoid Hanging

```python
import asyncio


async def wait_for_other(
    name: str,
    other_done: asyncio.Event,
    my_done: asyncio.Event,
) -> str:
    await other_done.wait()
    my_done.set()
    return name + " finished"


async def demo() -> None:
    done_a = asyncio.Event()
    done_b = asyncio.Event()

    task_a = asyncio.create_task(
        wait_for_other("A", done_b, done_a)
    )
    task_b = asyncio.create_task(
        wait_for_other("B", done_a, done_b)
    )

    try:
        await asyncio.wait_for(
            asyncio.gather(task_a, task_b),
            timeout=0.1,
        )
    except asyncio.TimeoutError:
        print("The two tasks cannot trigger each other")


asyncio.run(demo())
```

This is a **logical-condition deadlock**, without needing two mutexes. `wait_for` lets the example exit via **cancellation** on timeout. Production systems must inspect held resources/transactions and handle cancellation cleanly rather than swallowing timeouts.

### 16.3. Avoid Holding Async Locks Across Uncontrolled Awaits

A coroutine holding `asyncio.Lock` while `await`-ing a call may wait on another task needing that very lock, forming a dependency cycle. If a lock must span an `await`, prove that the awaited work cannot inversely depend on the held lock.

**Never treat thread locks and async locks as interchangeable**: each primitive has its own waiting model and scope. `asyncio.Lock` is not an inter-process mutex.

### 16.4. Cancellation Is Not Automatic Rollback

If a coroutine updates the DB and is cancelled before returning a response, the write may already be committed. Deadlines and cancellation must be designed alongside **consistency and idempotency**, especially for side-effecting operations.

## 17. Thread Pools: Starvation-Deadlock on Same-Pool Tasks

Two mutexes are not required for deadlock. A **bounded thread pool** can deadlock if jobs occupying all workers wait on other jobs that **can only run inside that same pool**.

### 17.1. A Worker Waiting on a Child Task

This is a **broken pattern for analysis, do not run directly**:

```python
# DO NOT RUN: pool has only 1 worker.
#
# from concurrent.futures import ThreadPoolExecutor
#
# def parent_job(pool):
#     child_future = pool.submit(lambda: 42)
#     return child_future.result()  # Waits for child to run.
#
# with ThreadPoolExecutor(max_workers=1) as pool:
#     result = pool.submit(parent_job, pool)
#     print(result.result())
#
# The sole worker is running parent_job.
# child must wait for a free worker.
# parent_job must wait for child.
# → Dependency cycle cannot progress.
```

### 17.2. Dependency Graph

```mermaid
flowchart LR
    P["Parent task holding the sole worker"] -->|"waits for result"| C["Child task queued to run"]
    C -->|"needs a free worker"| P
```

The bottleneck is **pool execution slots**, not an explicit lock created by the programmer.

### 17.3. Remedies

- Never block a pool worker waiting on a future submitted to the same pool in a way that can exhaust all slots.
- Structure work as chained stages that do not occupy a worker while waiting.
- Use separate executors appropriately and keep the task dependency graph acyclic.
- Increase worker count **only when** dependency depth permits bounded progress and resources allow; if arbitrary nesting occurs, adding workers is not a durable fix.
- Set deadlines, and monitor queue depth and blocked worker counts.

### 17.4. Starvation in Thread Pools

A thread pool without deadlock can still starve low-priority jobs if its queue or scheduler continuously favors other jobs. **Full workers** and a **non-shrinking queue** alone do not distinguish deadlock from overload or starvation.

## 18. IPC and Two Processes Waiting on Each Other

Deadlock also occurs in **inter-process communication (IPC)**:

```text
Process A: waits for B to send "ready".
Process B: waits for A to send "config".
Neither sends first.
→ Both wait indefinitely under the protocol.
```

This is a **protocol ordering bug**, even though the processes have separate address spaces and share no mutexes.

### 18.1. Fix with an Explicit Exchange Protocol

```text
A: send config   ───► B: receive config
A: wait ready    ◄─── B: validate then send ready
A: send job      ───► B: process job
A: recv result   ◄─── B: send result
```

The protocol must specify:

- Which side sends first?
- Which fields belong in each message?
- What happens if the peer closes the connection or sends invalid data?
- Are deadlines enforced?
- Can multiple requests be pipelined, and how are replies correlated?

### 18.2. Pipes, Sockets, and Buffers Can Create Wait Cycles

A child process writes large data to its stdout pipe; the parent waits for the child to exit **without draining stdout**; the pipe buffer fills, blocking the child on write so it cannot exit. This is a **resource/process wait cycle**.

With Python's `subprocess.Popen`, `communicate` is often suitable for exchanging pipe data while waiting for exit. For huge outputs, however, stream incrementally or redirect to files; buffering unbounded stdout in memory risks resource exhaustion.

### 18.3. Shutdown Is Also a Protocol

A consumer waiting on a queue whose producer exited without sending a sentinel or closing the write end can hang forever. Before calling it deadlock, determine whether there is a **true circular dependency** or simply a **missing termination signal / crashed peer**.

Not every indefinite wait is a circular deadlock.

## 19. Deadlocks in Databases

Databases have locking, transaction, and deadlock-detection mechanisms that vary by engine and configuration. A classic pattern is two transactions updating records in **opposite orders**.

### 19.1. Simulating Transaction Interleaving

Suppose a table exists:

```sql
CREATE TABLE course_progress (
    learner_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    completed_count INTEGER NOT NULL,
    PRIMARY KEY (learner_id, course_id)
);
```

Two transactions update two rows identified by `A` and `B`:

```text
Transaction T1              Transaction T2
BEGIN                       BEGIN
UPDATE row A  (holds A)
                            UPDATE row B (holds B)
UPDATE row B  (waits on B)
                            UPDATE row A (waits on A)

T1 → T2 → T1: deadlock
```

This is a **conceptual execution schedule**; whether a given SQL statement acquires row locks, lock granularity, and blocking behavior depend on the **DBMS, isolation level, indexes, execution plan, and update form**. Do not assume one uniform lock model across all databases.

### 19.2. Databases Can Detect and Pick a Victim

A DBMS with a deadlock detector can abort one transaction to free resources and let the other proceed. The application receives a specific error code (a **deadlock victim** error) and must decide how to retry.

This **does not mean the aborted transaction half-committed**: rely on the engine's rollback guarantees and transaction boundaries.

### 19.3. Ways to Reduce Risk

1. Update rows in a **consistent key order** whenever possible.
2. Keep transactions short and avoid network calls while holding row locks.
3. Use appropriate indexes/query predicates to avoid unnecessarily wide lock ranges.
4. Choose an isolation level matching your consistency contract.
5. Catch specific transient/deadlock errors and **retry the entire transaction** with bounded deadline and backoff.
6. Ensure external side effects outside the DB are not wrongly duplicated on retry.

### 19.4. Retry at the Proper Transaction Scope

Never retry just **the final UPDATE statement** after the DB has already marked the transaction rolled back or aborted. In most databases, you must **start a fresh transaction** and rerun the operation sequence per contract.

Pseudocode example:

```text
for attempt in 0..MAX_ATTEMPTS:
    BEGIN TRANSACTION
    try:
        read required state
        validate business preconditions
        update in consistent order
        COMMIT
        return SUCCESS
    catch DEADLOCK_VICTIM:
        ROLLBACK / close failed transaction per API
        if deadline exceeded: return meaningful error
        sleep backoff with jitter
        continue with a NEW TRANSACTION
```

**Never blindly retry validation errors, permission errors, or schema errors** as if they were transient deadlocks.

### 19.5. DB Lock Waits Alone Do Not Prove Deadlock

A slow transaction waiting for another transaction to release a lock may simply be **contention** or slow processing without a cycle. Inspect engine-specific **deadlock reports, lock/wait views, and transaction traces** to confirm.

## 20. Distributed Deadlock and Multi-Service Systems

In distributed systems, dependencies can span **multiple processes, hosts, and services**.

Example:

```mermaid
flowchart LR
    A["Service A holds profile update lock"] -->|"RPC waits for B"| B["Service B holds course lock"]
    B -->|"RPC waits for A"| A
```

If A cannot release what it holds until B replies, and B cannot release what it holds until A replies, you have a **distributed wait cycle**. A single log entry on A saying "RPC timeout" is insufficient to reveal the cycle.

### 20.1. Network Partitions Differ from Deadlock

If A waits on B while B has crashed or the network is partitioned, A may wait until timeout. B need not be **waiting back** on A. That is a **failure/partition**, not a deadlock.

In distributed systems, you cannot always distinguish a slow peer from a dead peer within a finite silence window. Thus you need **deadlines, retry policies, health/failure detection, and recovery mechanisms** matching the failure model.

### 20.2. Collecting a Distributed Wait-For Graph Is Harder

A distributed detector might observe:

- A reports waiting on B at time `t1`.
- B reports waiting on A at time `t2`.

If one dependency cleared between `t1` and `t2`, the two reports may not belong to **one consistent global snapshot**. Algorithms must account for timestamps, versions, or distributed snapshot protocols to avoid phantom cycles.

### 20.3. Long Transactions Across RPCs Increase Risk

Holding DB locks while calling another API and waiting for its reply creates hard-to-control wait chains. If the remote service calls back or holds its own locks, deadlocks and timeouts cascade across services.

Design strategies:

- Narrow transaction scope.
- Avoid holding locks across network calls whenever possible.
- Split workflows via messages/queues and durable intermediate state where appropriate.
- Use idempotency and versions/fencing tokens to guard retries and stale workers.

### 20.4. Sagas / Compensation Are Not System-Wide ACID Transactions

A **saga** coordinates steps with compensating actions on failure, yet compensation cannot always restore the world as if no side effect happened. For example, a sent email cannot be fully "unsent" simply because a DB step rolled back.

Replacing deadlocks with workflow decomposition must align with the **business consistency model**.

## 21. Distinguishing Deadlock from Overload and I/O Wait

A system with a growing backlog may appear stalled because **arrival rate exceeds service rate**, not because of deadlock.

Suppose an API receives `λ=160` jobs/sec and workers process `μ=120` jobs/sec total. Under a simple load model:

$$
\frac{dQ}{dt} \approx \lambda-\mu = 40\ \text{jobs/sec}.
$$

After 5 minutes:

$$
\Delta Q \approx 40\cdot300 = 12\,000\ \text{jobs}.
$$

If **workers steadily finish 120 jobs/sec**, the system **is making progress**; the issue is backlog growth and queue latency violating requirements. This should not be called deadlock.

### 21.1. Queue Wait Time vs. Service Time

Separate two measurements:

- **Queue wait time:** from job acceptance until a worker begins processing.
- **Service time:** from when a worker starts until processing finishes.

If queue wait grows while service time stays stable, examine **capacity, admission control, priorities, and fairness**. If service time grows due to lock contention or I/O, investigate inside the worker.

### 21.2. Little's Law

In a **long-run stable** system with consistent measurement boundaries:

$$
L=\lambda W,
$$

where `L` is average items in the system, `λ` is long-run throughput/arrival rate under applicable assumptions, and `W` is average time an item spends in the system.

This law relates backlog and latency under stability; it **does not prove deadlock** and must not be applied mechanically to unboundedly growing queues.

### 21.3. Head-of-Line Blocking

A single very slow job at the head of a queue can delay short jobs behind it. This is **head-of-line blocking** and causes high tail latency even with zero wait cycles.

Remedies include separate queues by task class, bounded execution times, more workers, or deadline-aware scheduling—depending on fairness and correctness requirements.

## 22. Gathering Evidence from Thread Dumps, Wait States, and Locks

When an application appears stuck, collect **point-in-time evidence** before restarting if safe and permitted.

### 22.1. What Does a Thread Dump Show?

Depending on runtime, a dump may report:

- Stack trace of each thread.
- Thread state such as **RUNNABLE, WAITING, BLOCKED**, etc.
- Call sites of `acquire`, `join`, `wait`, socket reads, or future awaits.
- Held or awaited locks, if the tooling tracks them.

Do not assume `RUNNABLE` always means 100% CPU usage or `WAITING` always means deadlock. State semantics depend on runtime and OS.

### 22.2. Python: Inspecting Thread Stacks

Example diagnostic helper inside an **application you control**:

```python
import faulthandler
import sys
import threading


def dump_thread_diagnostics() -> None:
    for thread in threading.enumerate():
        print(
            "thread:",
            thread.name,
            "ident:",
            thread.ident,
            "alive:",
            thread.is_alive(),
        )
    faulthandler.dump_traceback(
        file=sys.stderr,
        all_threads=True,
    )
```

Invoke this from a **controlled admin/diagnostic endpoint**. It shows current stacks; it **does not automatically know who owns every `threading.Lock`** and does not prove deadlock from stack traces alone.

### 22.3. Thread Dumps Differ from Heap Dumps

A **thread dump** inspects control flow and waits; a **heap dump** inspects objects and memory. A memory leak can trigger heavy GC and spike latency, yet that is a different problem from circular mutex waits. Use the right diagnostic tool.

### 22.4. Never Collect Diagnostics Using Untrusted Code

Debug commands, tracing tools, or diagnostic scripts may require elevated privileges and expose sensitive data. Run them only on authorized systems, account for performance impact, and scrub secrets/PII before sending dumps to shared logs.

## 23. Metrics That Separate Forms of Stalled Progress

A dashboard can track:

| Metric | What it helps identify | Interpretation caveat |
| --- | --- | --- |
| `completed_jobs_per_sec` | System-wide useful progress | Can hide starvation of a subgroup |
| `oldest_job_wait_seconds` | Longest-waiting job age | High under overload, priority skew, or deadlock |
| `lock_wait_duration` | Resource wait duration | Does not distinguish deadlock from contention alone |
| `lock_hold_duration` | Duration each holder keeps a lock | Long holds delay other tasks |
| `retry_attempts_per_job` | Retries on contention/failure | High retries alone do not confirm livelock |
| `state_changes_without_commit` | Activity producing no committed result | Suggests livelock / retry storm |
| `per_tenant_wait_p99` | Fairness across job groups | Compare by workload/priority |
| `thread_states` | Ratio of blocked/waiting/runnable | Snapshot only |
| `DB_deadlock_count` | Deadlocks detected by DB engine | Depends on engine and measurement setup |
| `queue_depth` | Backlog and capacity balance | High depth alone does not prove deadlock |

### 23.1. Using Progress Traces

A job log might show:

```text
17:00:00 accepted job=9381
17:00:00 waiting lock_student
17:00:01 acquired lock_student
17:00:01 waiting lock_course
... no completed/failed for a long time ...
```

If another job traces:

```text
17:00:00 acquired lock_course
17:00:01 waiting lock_student
```

then you have evidence of a wait cycle. Include **lock/resource IDs and holders**, not generic "waiting" lines.

### 23.2. Use Distributions Rather Than Averages Alone

In starvation, most jobs may finish fast while a few wait hours. **Average wait time** hides outliers. Inspect p95/p99, max, oldest-job age, and distributions per tenant/priority.

### 23.3. High CPU Can Reflect Useful or Useless Work

When CPU is high, distinguish:

- Computing heavy algorithms and producing results.
- Busy spinning with no output.
- Retrying the same failing operation endlessly.
- GC or logging dominating CPU time.

**Useful output per unit of CPU work** is a better diagnostic indicator than CPU utilization alone.

## 24. Decision Flowchart When a Service "Hangs"

```mermaid
flowchart TD
    A["Are requests/jobs failing to complete?"] --> B{"Is the system still producing useful outputs?"}
    B -- "Yes" --> C{"Is a specific group waiting abnormally long?"}
    C -- "Yes" --> D["Suspect starvation, priority, queue, or isolated dependency"]
    C -- "No" --> E["Check SLAs, backlog, contention, and overload"]
    B -- "No" --> F{"Are tasks changing state / retrying?"}
    F -- "Yes" --> G["Suspect livelock / retry storm; inspect state cycles"]
    F -- "No" --> H["Inspect stacks, wait-for graph, I/O, peers, and owners"]
    H --> I{"Is there an unbreakable wait cycle?"}
    I -- "Yes" --> J["Suspect deadlock; verify model and snapshot consistency"]
    I -- "No" --> K["Suspect I/O hang, dead peer, missing signal, or starvation"]
```

This flowchart structures investigation; **it is not an automated classifier**. A system can experience **deadlock in one group and starvation in another**, or local livelock causing queues to back up globally.

### 24.1. Practical Investigation Sequence

1. **Define useful progress:** commits, responses, job completion, lock release?
2. **Determine impact scope:** everyone or a subgroup?
3. **Observe wait states and activity:** threads/queues/CPU/I/O.
4. **Search for dependency cycles:** lock owners, futures, transactions, RPCs.
5. **Measure wait times per group:** who is starving?
6. **Inspect retries and state transitions:** cycling without commits?
7. **Determine safe recovery:** rollback, cancel, restart, failover?
8. **Create reproduction tests and prevention rules.**

### 24.2. When Not to Restart Immediately?

Restarting can wipe **thread dumps, wait-for snapshots, and in-memory logs**; yet recovery cannot wait if outage impact is severe. Operational policy should balance **preserving evidence** with **restoring service**, capturing key diagnostics quickly when authorized.

## 25. Case Study A: Deadlock Between Profile and Course Updates

In the learning platform:

- API `enroll_student` updates the student profile then the course record.
- Worker `update_course_stats` updates course stats then the student profile.

Suppose both need exclusive locks on both resources.

### 25.1. Initial Design

```text
API:
    acquire(student_lock)
    acquire(course_lock)
    update enrollment
    release(course_lock)
    release(student_lock)

Worker:
    acquire(course_lock)
    acquire(student_lock)
    update statistics
    release(student_lock)
    release(course_lock)
```

This protocol is unsafe because acquisition orders are inverted. If both pause before their second acquire, a wait-for cycle forms.

### 25.2. Diagnosis via Logs

```text
API:  acquired student_lock
WORK: acquired course_lock
API:  waiting course_lock
WORK: waiting student_lock
```

After confirming neither has a release/timeout path, there is solid evidence to infer **deadlock**.

### 25.3. Fixing the Design

- Standardize acquiring **student before course** on all update paths.
- Re-examine whether both locks truly must be held simultaneously.
- Avoid long I/O inside critical sections.
- Add timeouts with recovery if policy requires detection over infinite wait.
- Write tests running conflicting updates concurrently many times and checking invariants.

If state lives in a multi-process DB, apply the same principle to **transactions and query access order**, not merely single-process mutexes.

## 26. Case Study B: Livelock from Both Workers Yielding

Two workers need both resources A and B. Wanting to avoid deadlock, developers write:

```text
Worker X:
  acquire A
  try_acquire B
  if failed: release A, retry immediately

Worker Y:
  acquire B
  try_acquire A
  if failed: release B, retry immediately
```

This avoids **blocking-lock circular wait** in some cases, yet risks **livelock** if both loop symmetrically.

### 26.1. Characteristic Trace

```text
t0: X acquires A, Y acquires B
t1: X try B fails, Y try A fails
t2: X releases A, Y releases B
t3: X re-acquires A, Y re-acquires B
t4: back to state t0
```

If this trace repeats **many times with zero useful output**, it signals livelock rather than blocked deadlock.

### 26.2. Sensible Solutions

- **Fixed lock ordering** remains simplest if both sides genuinely need both locks.
- Use **randomized retry delays**, backoff, and a retry budget.
- If business logic requires one winner, use an **ordered queue/arbitrator** or ownership token.
- Measure retry counts and commit counts, not just CPU.

Do not increase retry speed hoping to "break free faster": both workers may simply amplify contention.

## 27. Case Study C: Starvation in Priority Grading

A queue holds two job classes:

- `URGENT`: live exams in progress, high priority.
- `NORMAL`: practice exercises, normal priority.

The scheduler always picks `URGENT` before `NORMAL`. During an exam window, `URGENT` jobs arrive continuously.

### 27.1. Symptoms

```text
System-wide throughput: steady, many URGENT submissions graded.
NORMAL queue oldest age: rises from 2 minutes to 40 minutes.
Some NORMAL jobs: never dispatched.
Worker CPU: busy producing valid grading results.
```

This indicates **starvation of the NORMAL class**, not deadlock: many jobs are completing.

### 27.2. Fixes Aligned with Business Requirements

- Reserve a **minimum quota** for NORMAL.
- Use weighted fair scheduling.
- Apply aging so long-waiting NORMAL jobs gain priority.
- Partition pools when resource isolation is required.
- Enforce max-wait SLAs and admission control for URGENT.

### 27.3. Evaluating Trade-Offs

Allocating capacity to NORMAL may raise URGENT latency. Fairness is not an absolute detached from business goals; publish explicit **priority guarantees and wait bounds**, then test under representative load.

### 27.4. Monitor Per Tenant

Even within NORMAL, one heavy tenant can submit floods of jobs that starve another tenant's small batch. Track fairness per **tenant, user, or priority group** whenever that boundary matters.

## 28. Design Checklist to Prevent Lost Progress

| Question | If the answer is "unclear" |
| --- | --- |
| Who holds each resource and when is it released? | Document ownership/lifetime and cleanup paths |
| Does any function acquire two locks in opposite orders? | Define a global lock ordering |
| Are locks held while awaiting I/O, RPCs, or futures? | Shrink lock scope or redesign protocol |
| Can a task occupy the last pool slot and wait on another task in the same pool? | Refactor the task dependency graph |
| Do retries alter progress conditions or just loop symmetrically? | Add arbitration, backoff/jitter, and retry limits |
| Can any task class never be picked by the scheduler? | Add fairness, quotas, or aging |
| Are overall deadlines and safe cancellation paths defined? | Add timeouts plus rollback/cleanup |
| Can a retry follow a lost-response commit? | Build idempotency / lookup by `request_id` |
| Are wait states observable? | Instrument lock owners, job age, traces, and wait metrics |
| Was concurrency tested under load and faults? | Build controlled tests, not only happy paths |

### 28.1. The Goal Is Not "Zero Waiting"

Waiting is **normal** in concurrent systems: a consumer waits on a queue, a thread waits milliseconds for a mutex, a request waits on a DB. Distinguish:

- Bounded waits with **clear release conditions and acceptable duration**.
- Excessive waits due to **contention or overload**.
- Infinite waits caused by **dependency cycles**.
- Continuous activity yielding **no useful progress**.
- One group **unfairly denied service**.

Good design does not abolish waiting; it **bounds and observes progress conditions**.

## 29. Testing Liveness Without Hanging the Test Suite

Concurrency testing differs from pure unit testing: failures depend on **interleavings, timing, load, and runtime scheduling**. One passing run does not prove absence of deadlock, livelock, or starvation.

### 29.1. Testing Levels

| Level | Purpose | Example |
| --- | --- | --- |
| Unit test | Check protocols and small invariants | Lock-rank enforcement, retry stop conditions |
| Controlled scheduling | Force dangerous interleavings deterministically | A holds L1 and B holds L2 before acquiring next lock |
| Stress test | Run many iterations across many workers | Thousands of concurrent updates |
| Integration test | Exercise real locks, transactions, and queues | Two DB transactions updating in opposite orders |
| Fault injection | Crash, delay, or drop replies from tasks | Worker dies after commit before ACK |
| Soak test | Verify long-term behavior under realistic load | Check if p99/oldest job age climbs unboundedly |

### 29.2. Tests Must Have Outer Timeouts

If a test attempts to reproduce a deadlock, **never leave non-daemon threads or hanging transactions inside the shared test runner**. Options include:

- Simulating wait-for graphs and checking for cycles without blocking on real locks.
- Running test subprocesses under a **deadline** and collecting dumps before killing.
- Using barriers or events to force interleavings while bounding all waits.
- Cleaning up resources in `finally` and verifying child processes exit.

A bare timeout in a slow environment does not prove deadlock by itself; capture **wait-state traces** to explain why it timed out.

### 29.3. Testing Lock Ordering

A preventive check wraps locks to **track the ranks held by each thread** and fail immediately if a lower-ranked lock is requested. This catches protocol violations **at call time** rather than waiting for production hangs.

In multi-library codebases, you may not control every external lock. Observe behavior across API/DB boundaries and avoid holding your locks across arbitrary callbacks.

### 29.4. Testing Livelock

Set up two workers hitting repeated conflicts, cap retry attempts, and measure:

- Total retry count.
- Success count.
- Time per task until completion.
- CPU fraction spent retrying.

When fixing with jitter or fairness, tests should verify **progress under stated assumptions**, not merely that `sleep` was called.

### 29.5. Testing Starvation

Sustain a steady stream of high-priority work while submitting a low-priority job; measure dispatch latency. If policy specifies **bounded waiting**, verify the bound under representative load and document legitimate exceptions.

Measure **per group/tenant and oldest job**, not merely global throughput.

## 30. Reasoning with States and Graphs

With two tasks A, B and two locks X, Y, a state can be represented as:

$$
S=(\operatorname{owner}(X),\operatorname{owner}(Y),
\operatorname{wait}(A),\operatorname{wait}(B)).
$$

For example:

$$
S_1=(A,B,Y,X).
$$

This means A owns X and waits for Y; B owns Y and waits for X. If neither lock is preempted and neither releases its held lock before acquiring the missing one, this is a **deadlock state**.

### 30.1. Deadlock Is a State with No Useful Outgoing Transitions

In state `S_1`, the transition "A acquires Y" is disabled because B holds Y; "B acquires X" is disabled because A holds X. Neither task reaches its release step, so **transitions leading toward completion** are blocked.

### 30.2. Livelock Is a State Cycle with Transitions That Miss the Goal

Let `P` be "both step left" and `Q` be "both step right":

```text
P --both switch side--> Q --both switch side--> P --...--> Q ...
```

Transitions `P ↔ Q` continue occurring, yet the system **never enters the goal state** "one party passes." Unlike deadlock, transitions keep happening.

### 30.3. Starvation Is a Property of an Infinite Execution Path

Suppose the scheduler always picks A:

```text
S0 --A--> S1 --A--> S2 --A--> S3 --A--> ...
                        B always remains runnable/waiting
```

The system makes overall progress, yet **B gets no transition**. Fixing starvation is not just finding lock cycles; it requires changing the **task selection rule** to guarantee appropriate fairness.

### 30.4. Why Do the Three Phenomena Sometimes Overlap?

A starved worker gets no CPU to release a lock, causing other workers to wait indefinitely. If other workers simultaneously form wait cycles, deadlock coexists with starvation. Or two livelocked workers burn retries, inflating queues and starving low-priority tasks.

**Classify by root cause and scope**, rather than forcing a single label onto the whole system.

## 31. Choosing Mutexes, Queues, Transactions, or Shared-Nothing Design

Design strategies that reduce risk up front:

### 31.1. Pure Functions and Immutable Data

If each worker receives an independent input slice and returns a result, locking needs shrink substantially:

```python
def compute_score(correct: int, total: int) -> float | None:
    if not 0 <= correct <= total:
        raise ValueError("Input out of valid range")
    if total == 0:
        return None
    return correct / total
```

This function updates no global state and runs safely across workers on independent inputs. You still need a **well-structured output write path** to prevent duplicates or lost updates.

### 31.2. Message Passing Instead of a Global Mutex

If a single worker is the **owner** of a state table, other workers send messages to it. This reduces lock contention among multiple writers in memory.

In return, the owner can become a **bottleneck**, its queue needs backpressure, and owner crashes must be handled.

### 31.3. Database Transactions Instead of Cross-Service Mutexes

For durable state, **transactional locking, unique constraints, and optimistic versioning** generally outperform holding a Python mutex across requests.

However, DBs also face deadlocks, retries, isolation anomalies, and throughput limits; understand your specific engine's guarantees.

### 31.4. Partitioning Locks and Data

One global lock can be replaced by **per-course or per-student locks** when operations are independent. This lowers contention, though operations touching **multiple locks simultaneously** must still enforce lock ordering.

**More locks** are not automatically better: they can complicate wait graphs and verification.

## 32. Practice Exercises with Suggested Answers

### Exercise 1 — Name the Phenomenon

Two workers remain alive, yet each waits on a mutex held by the other with no timeouts and no releases. Is this deadlock, livelock, or starvation?

**Answer:** **deadlock**, because there is an unbreakable cyclic wait for resources.

### Exercise 2 — Switching Sides Repeatedly

Two tasks both yield a resource and immediately retry; attempt counts rise with zero successes. What is the typical phenomenon?

**Answer:** **livelock**. State changes and activity continue without useful progress.

### Exercise 3 — One Job Never Gets Its Turn

A queue continually drains incoming HIGH jobs. A LOW job has waited one hour while HIGH jobs complete steadily. Is this a system-wide deadlock?

**Answer:** no; this is **starvation** of LOW caused by priority scheduling while the rest of the system makes progress.

### Exercise 4 — Coffman Conditions

Name the four necessary conditions in the classic resource deadlock model.

**Answer:** mutual exclusion, hold and wait, no preemption, circular wait.

### Exercise 5 — Wait-For Graph

A holds L1 and waits for L2; B holds L2 and waits for L3; C holds L3 and waits for L1. Draw the wait-for edges.

**Answer:** `A → B → C → A`. With single-instance locks, no voluntary releases, and no recovery mechanism, this is a deadlock cycle.

### Exercise 6 — Multiple Instances

In a resource-allocation graph with multiple instances per resource type, is detecting a cycle always sufficient to conclude deadlock?

**Answer:** **no**. You must account for instance counts, current allocations, and whether another holder can finish and release an instance.

### Exercise 7 — Fixing Lock Ordering

Thread A acquires L1 then L2; B acquires L2 then L1. Propose a rule preventing deadlock from these two locks.

**Answer:** every code path needing both locks must acquire **L1 before L2** and release safely preserving invariants; no path acquires L2 then waits for L1.

### Exercise 8 — Why Timeout Alone Is Not Enough

A thread holds L1, times out waiting for L2, returns an error, and forgets to release L1. Did the timeout solve the problem?

**Answer:** no. L1 remains held, blocking other tasks indefinitely. The error path must **clean up / roll back** per contract.

### Exercise 9 — Python GIL and Deadlock

A Python program with the GIL acquires two `threading.Lock` objects in opposite orders. Does the GIL prevent deadlock?

**Answer:** no. The GIL does not prevent wait cycles among application mutexes.

### Exercise 10 — Async on One Thread

Two coroutines on the same event loop each wait for an event emitted by the other, and neither emits first. Can deadlock happen with only one thread?

**Answer:** yes; that is a **logical dependency cycle** in an async system.

### Exercise 11 — Single-Worker Thread Pool

A job occupies the sole worker, submits a child job to the same pool, and waits on `future.result()`. Why can this deadlock?

**Answer:** the child needs a free worker, yet the sole worker is held by the parent waiting on the child.

### Exercise 12 — Lost Wakeup

A consumer checks that a queue is empty, the producer sends a notify, and only then does the consumer call wait. Why can the consumer wait indefinitely despite an item existing?

**Answer:** the data check and `wait` were not coordinated under the mutex, losing the meaningful signal. Check the **predicate in a `while` loop** under the condition protocol.

### Exercise 13 — Lock Wait Duration

Acquiring a lock takes 500 ms. Does this figure alone prove deadlock?

**Answer:** no. It could be a long critical section, scheduler delay, I/O, or contention. Inspect **the holder and dependency graph**.

### Exercise 14 — DB Transaction

T1 updates row A then B; T2 updates B then A. The DB picks T2 as deadlock victim and rolls it back. How should the application retry?

**Answer:** check the specific error code, start a **new transaction**, and safely retry the whole unit within deadline/backoff limits while preserving side-effect idempotency.

### Exercise 15 — Priority Inversion

LOW holds a mutex, HIGH waits, and MEDIUM keeps taking the CPU so LOW cannot release the mutex. What is this phenomenon, and one mitigation?

**Answer:** **priority inversion**; mitigations include priority inheritance/ceiling where supported, shrinking lock hold times, and adjusting scheduling.

### Exercise 16 — Livelock and Fixed Sleep

Why might adding the same fixed `sleep(0.1)` to both symmetric workers fail to eliminate livelock?

**Answer:** both sides can still wake up in lockstep. Backoff with jitter or an arbitration rule **breaks synchronization**, paired with retry limits.

### Exercise 17 — High CPU

Service CPU is 100%, retries are climbing, throughput is near 0. Is it guaranteed to be livelock?

**Answer:** not yet. It could be a retry storm, busy spin, CPU-heavy bug, or GC thrashing; inspect **state sequences, success conditions, and useful outputs**.

### Exercise 18 — Bounded Waiting

A lock advertises FIFO service. Can you deduce every request will always finish under 100 ms?

**Answer:** no. FIFO governs **service order**, not lock hold duration, I/O latency, or OS scheduling.

### Exercise 19 — Addressing Starvation

Under continuous high-priority arrivals, propose two ways to protect normal jobs.

**Answer:** aging, minimum quotas, weighted fair queues, or dedicated resource pools; choose based on SLAs.

### Exercise 20 — High Throughput Yet Long Wait

A service completes 1,000 jobs/minute steadily while tenant B's jobs wait over an hour. Is aggregate throughput sufficient as a metric?

**Answer:** no. Monitor wait distributions per **tenant/priority**, oldest-job age, and tenant B dispatch counts; starvation may be occurring.

### Exercise 21 — Network Partition

Service A calls B and times out. B might be dead or unreachable. Can you conclude distributed deadlock automatically?

**Answer:** no. Evidence of a **dependency cycle** is required. A timeout from network partition or a silent peer is not automatically deadlock.

### Exercise 22 — Code Review

A callback runs `with lock: response = requests.get(url)`. Name two risks and an improvement.

**Suggested answer:** holding the lock across I/O increases blocking time; the remote peer/callback could inversely depend on the lock, causing a cycle. Take a snapshot and release the lock before the network call, apply deadlines, and protect consistency when applying results.

### Exercise 23 — Observability Plan

You have `job_started` logs without `job_completed` for some IDs. List at least four pieces of data to add for diagnosis.

**Suggested answer:** stack traces, wait state, lock owner/rank, retry count, wait duration, queue position, job/tenant/priority, DB transaction wait graph, RPC correlation/deadlines, and peer health.

### Exercise 24 — Designing a Grading Feature

A learning platform processes high-priority exam jobs and normal practice jobs. Some operations update both `submission` and `course_progress` tables. Propose one way to prevent deadlock, one way to prevent starvation, and one retry rule.

**Suggested answer:** update rows/locks in a consistent order with short transactions; enforce quotas or fair scheduling for normal jobs; perform bounded retries on transient errors in a fresh transaction using an idempotency key so scores are never recorded twice.

## 33. Live Incident Diagnosis Checklist

When receiving a "service is hanging" report, record structured observations:

1. **Time and scope:** when did it start, which processes/hosts, all tasks or a subset?
2. **Definition of progress:** what counts as useful forward progress?
3. **Thread/task state:** blocked, waiting, runnable, polling, or actively computing?
4. **Wait dependencies:** who waits on whom, and which lock/transaction/future/RPC?
5. **Resource owners:** who holds each lock, pool slot, transaction session, or file handle?
6. **Cycles:** is there a wait-for cycle consistent with the resource model?
7. **Retry loops:** are tasks repeatedly acquiring/releasing and failing, at what rate?
8. **Fairness:** is a specific job/tenant/priority skipped while others complete?
9. **Critical sections:** are lock hold durations above normal baselines?
10. **Pools/queues:** queue depth, busy/waiting worker counts, oldest queued job age?
11. **I/O:** status of network, DB, filesystem, DNS, and peer health?
12. **Deadlines:** which timeouts fired, and were any errors swallowed?
13. **Recovery mechanisms:** can tasks roll back or cancel without breaking invariants?
14. **Durable state:** did DB writes commit, risking duplicate side effects on retry?
15. **Evidence:** stack traces, dumps, lock logs, transaction traces, correlation IDs?
16. **Test plan:** can it be reproduced safely in a controlled test without hanging production?

## 34. New Concurrent Feature Design Checklist

1. **Data ownership:** can shared mutable state be avoided via pure functions or message passing?
2. **Locks:** are global lock ordering and reentrancy rules established?
3. **Lock hold time:** is any I/O, future wait, or `await` inside a critical section?
4. **Task graph:** can a task wait on another task restricted to the same bounded pool?
5. **Wait conditions:** are predicates checked in a `while` loop with the proper mutex/condition?
6. **Timeouts:** are overall deadlines and cleanup/rollback paths defined?
7. **Retries:** do retries include jitter, attempt budgets, and transient vs. permanent error checks?
8. **Idempotency:** can operations safely repeat after lost responses or crashes?
9. **Fairness:** do long-waiting jobs have aging, quotas, or clear service policies?
10. **Priorities:** is priority inversion possible, and does the OS/runtime mitigate it?
11. **Bounded resources:** are thread pools, DB pools, queues, and CPU capped appropriately?
12. **Transactions:** are DB locks and transactions ordered with clean boundaries?
13. **Observability:** are lock waits, task states, retries, oldest wait age, and completions/sec logged?
14. **Testing:** do tests cover controlled interleavings, stress, crashes, overload, and starvation?
15. **Compatibility:** what guarantees do the runtime/OS lock and scheduler actually provide?
16. **Security:** prevent untrusted peers from holding resources via unbounded requests?
17. **Recovery:** if a worker is aborted, is state safe and can work resume?
18. **Simplicity:** can you reduce locks, shared states, and cyclic dependencies instead of layering more retries?

## 35. Summary: Three Phenomena, Three Modes of Reasoning

**Deadlock** is a **wait-relationship and resource** problem: look for wait cycles, identify holders, enforce lock ordering, and ensure safe rollback/release. **Livelock** is an **activity-without-progress** problem: look for retry loops, symmetry, attempt counts, and success conditions; break symmetry with arbitration or appropriate backoff. **Starvation** is a **fairness and service-opportunity** problem: inspect per-job/tenant/priority wait times, oldest-job age, aging/quotas, and scheduler guarantees.

All three affect **liveness**, yet none can be reliably diagnosed from CPU usage or a single timeout message alone. A long wait may be contention or I/O; a deep queue may be overload; a service completing thousands of jobs may still starve a subgroup; a single-threaded async system can still deadlock.

Before tuning parameters or adding workers, build a **state model and dependency graph**, measure **useful progress**, verify **data invariants and transactional consistency**, and apply the fix matching the actual cause. On a learning platform combining APIs, grading, analytics, and databases, these principles prevent both hangs and incident fixes that corrupt scores or duplicate results.

**Key takeaway:** **deadlock = cyclic waiting unable to advance; livelock = active state changes without progress; starvation = one task denied turns while others may advance**. Diagnose by combining **wait-for graphs, thread/task states, retry traces, per-group fairness, and business outputs**, never CPU level alone. Prevent by favoring **consistent lock ordering, short critical sections, clear wait protocols, bounded retries, idempotency, and fair service policies**.
