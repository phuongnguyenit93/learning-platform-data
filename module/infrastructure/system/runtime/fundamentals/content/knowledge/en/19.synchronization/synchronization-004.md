# Condition Variables, Conditional Waiting, and Rechecking State

## 1. Why Is Conditional Waiting Needed?

In concurrent programs, a thread often needs to wait until a state becomes true: a queue has data, a buffer has free space, a subtask completes, a connection becomes ready, or a resource is freed. If a thread repeatedly polls state in a loop to see whether the condition holds, it is **busy waiting** and consumes CPU cycles without doing useful work.

A more efficient approach is putting the thread to sleep while the condition is false, then waking it when the state may have changed. A **condition variable** provides the mechanism to coordinate this waiting and waking. A thread waits on a condition variable alongside a mutex or equivalent synchronization mechanism; once woken, it reacquires the lock and **rechecks the actual condition** before proceeding.

This lesson belongs to the **Synchronization** chapter of the **RUNTIME_FUNDAMENTALS** module, examining the runtime of programs and software in general, independent of programming language. The focus is distinguishing a condition variable from the condition/predicate a program must protect, understanding why waiting must occur in a loop, avoiding lost wakeups, and organizing notifications, timeouts, and cancellation safely.

| Term | Meaning |
|---|---|
| **Condition variable (CV)** | A mechanism allowing threads to sleep and be woken upon notification of a possible state change |
| **Predicate** | A logical expression describing the condition a thread requires to hold before continuing |
| **Mutex/lock** | Mechanism protecting shared state and coordinating predicate checks/updates |
| **Wait** | Operation that atomically releases the lock per protocol, puts the thread to sleep, and reacquires the lock before returning |
| **Notify/signal** | Notification to one or more waiting threads that state may have changed |
| **Lost wakeup** | Notification occurring when no waiter is registered, causing a thread to subsequently sleep even though the condition is already true |
| **Spurious wakeup** | Wait returning despite no matching notify or without guaranteeing the condition holds |
| **Mesa-style semantics** | A woken thread merely becomes runnable; it must contend for the lock and recheck the predicate |

**A condition variable does not store business state on behalf of the program.** The predicate lives in shared data; the condition variable only supports waiting and waking. A single notification does not by itself prove the condition holds.

## 2. Condition Variables and Predicates Are Two Different Things

Suppose a worker needs to take jobs from a queue. The actual required condition is:

~~~text
predicate: queue is non-empty
~~~

The queue and its item count are business state. The condition variable is the mechanism allowing the worker to sleep when the queue is empty and be notified when a producer adds work.

| Component | Role |
|---|---|
| **Shared state** | Data holding the real state, such as a queue, counter, or completion flag |
| **Predicate** | Rule determining whether a thread may proceed |
| **Mutex** | Protects reads/writes of shared state and coordinates with wait |
| **Condition variable** | Enables threads to wait for changes and receive notifications |

Example:

~~~text
shared:
    queue
    mutex
    not_empty_condition

worker:
    lock(mutex)
    while queue is empty:
        wait(not_empty_condition, mutex)
    item = queue.pop()
    unlock(mutex)
    process(item)
~~~

The worker is not waiting because "the condition variable is true." It waits because the predicate `queue is empty` does not yet permit taking work. After waking and reacquiring the mutex, the worker checks that predicate against the latest state per the synchronization contract.

## 3. Why Must Predicates Be Checked in a `while` Loop?

This is the most important rule when using condition variables:

~~~text
lock(mutex)
while not predicate:
    wait(condition, mutex)
use_shared_state()
unlock(mutex)
~~~

Do not replace the loop with a single `if` check assuming a woken thread can immediately proceed.

### 3.1. Spurious Wakeups

Some condition variable APIs permit **spurious wakeups**: `wait` may return even without a corresponding `notify`. This can stem from runtime/OS implementation details, OS signals, or wakeup policies. Even if a specific API rarely produces spurious wakeups, portable and safe code should always check the predicate in a loop.

If `if` is used, a thread can proceed while the condition is still false:

~~~text
lock(mutex)
if queue is empty:
    wait(condition, mutex)
item = queue.pop()       // queue may still be empty
unlock(mutex)
~~~

This can cause invalid data access, logic errors, or crashes.

### 3.2. One Notify Can Wake Multiple Competing Waiters

Suppose the queue is empty and three workers are waiting. A producer adds one item and notifies one worker. In some APIs or situations, multiple waiters may become runnable; one worker takes the item first, and remaining workers reacquire the mutex later only to find the queue empty again.

Thus, even when woken by a valid notification, the predicate can still be false by the time a waiter reacquires the lock. The `while` loop puts the thread back to sleep.

### 3.3. Wait Only Signals "Check Again"

An accurate mental model is:

> Wait returning means the thread has a chance to recheck state under the lock; it is not proof that the predicate is true.

This is why condition variables are often described as a **wait on a predicate** mechanism, rather than a self-updating boolean variable.

## 4. How Does Wait Coordinate Unlocking and Sleeping?

### 4.1. The Problem If Unlock and Sleep Are Separate Operations

Suppose a worker executes:

1. Lock mutex.
2. Check that queue is empty.
3. Unlock mutex.
4. Call sleep.

A race window exists between step 3 and step 4. A producer can enqueue an item and send a notify during that gap, before the worker has actually registered as waiting. The worker then goes to sleep and misses the notification that already fired. This is a **lost wakeup**.

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant P as Producer
    W->>W: Check queue empty under mutex
    W->>W: Unlock mutex
    P->>P: Add item
    P->>P: Notify
    W->>W: Begin sleep after notify
    Note over W: Worker may sleep even though queue has an item
~~~

### 4.2. Atomic Wait Under the Condition Variable Protocol

A condition variable API coordinates **releasing the mutex and registering/sleeping on the condition variable** as an atomic operation per API contract. Consequently, a producer obeying the same mutex cannot slip into the gap between checking the predicate and becoming a registered waiter.

General sequence:

1. Waiter locks mutex.
2. Waiter checks predicate.
3. If predicate is false, waiter calls wait.
4. Wait atomically releases mutex and places waiter into the wait mechanism.
5. Producer acquires mutex, updates shared state, and notifies per protocol.
6. Waiter wakes up and contends to reacquire the mutex.
7. Wait returns only after the waiter has reacquired the mutex.
8. Waiter rechecks the predicate.

~~~mermaid
sequenceDiagram
    participant W as Waiter
    participant CV as Condition variable
    participant P as Producer
    W->>W: Lock mutex
    W->>W: Predicate false
    W->>CV: wait(condition, mutex)
    Note over W,CV: Atomically unlock + register/block
    P->>P: Lock same mutex
    P->>P: Update shared state
    P->>CV: Notify
    P->>P: Unlock mutex
    CV-->>W: Wake waiter
    W->>W: Reacquire mutex
    W->>W: Recheck predicate
~~~

The atomic point is the boundary between releasing the lock and becoming a waiter under the condition variable protocol. It does not mean the entire wait, notify, and data update form a single atomic transaction.

## 5. Coordination Rules Among Mutex, Predicate, and Notify

A common pattern:

~~~text
waiter:
    lock(mutex)
    while not predicate(shared_state):
        condition.wait(mutex)
    consume_or_read(shared_state)
    unlock(mutex)

notifier:
    lock(mutex)
    update(shared_state)
    condition.notify_one()
    unlock(mutex)
~~~

Core principles:

- Read and write the predicate under the same mutex or an equivalent synchronization protocol.
- Wait must release and reacquire the exact same lock per API contract.
- Update shared state before notifying in the standard pattern.
- Waiters always recheck the predicate after reacquiring the lock.
- Do not rely on notify to store an event for a future waiter.

### 5.1. Must Notify Always Happen While Holding the Mutex?

Many APIs permit notifying either while holding the mutex or after releasing it. Both can be correct if shared state is properly updated and synchronized. Notifying after unlocking can avoid waking a waiter only to have it immediately block on the mutex still held by the notifier; however, misordering can affect behavior or condition variable lifetime.

What matters is:

1. Update the predicate under the lock.
2. Perform notify according to the API contract.
3. Ensure the condition variable and mutex remain alive while used by waiters/notifiers.

Some libraries recommend notifying inside or outside the lock for performance or clarity. Follow the specific API's documentation without breaking shared-state protection order.

### 5.2. Can an Atomic Predicate Be Used?

Some designs combine atomic state with a condition variable. Doing so requires a careful protocol to avoid lost wakeups between checking the atomic and registering the wait. Merely making the predicate variable atomic does not eliminate the race window. If the API provides wait-on-address/atomic-wait, follow its protocol; with traditional condition variables, protecting the predicate with the same mutex is the simplest and easiest approach to verify.

## 6. Notify One vs. Notify All

### 6.1. Notify One

`notify_one`/`signal` wakes one waiting waiter, if any. It fits when a state change produces one unit of work and only one worker needs to proceed.

For example, a producer adds one item to a queue:

~~~text
lock(mutex)
queue.push(item)
not_empty.notify_one()
unlock(mutex)
~~~

One worker wakes up, acquires the mutex, and can pop the item. If no waiter is present, the notification is typically not saved as a "token" for a future worker; future workers must check the predicate directly.

### 6.2. Notify All

`notify_all`/`broadcast` wakes every waiter currently waiting on the condition variable. It fits when a change may satisfy multiple waiters' predicates, or when global state changes such as shutdown.

Example:

~~~text
lock(mutex)
shutdown = true
not_empty.notify_all()
not_full.notify_all()
unlock(mutex)
~~~

All waiting workers wake up, acquire the mutex, observe `shutdown == true`, and exit.

### 6.3. Trade-Offs of Notify All

If many waiters are sleeping for a single item, waking all of them causes all to contend for the mutex and most to go back to sleep. This can create a **thundering herd**: many threads woken when only a few can do work.

| Choice | When Appropriate | Cost/Risk |
|---|---|---|
| **notify_one** | One change requires only one waiter to advance | May be insufficient if multiple waiter types/predicates need waking |
| **notify_all** | Shutdown, state changes affecting multiple waiters | Many threads wake and contend needlessly for the lock |

Do not choose notify arbitrarily. Analyze which waiters' predicates can become true after a transition and whether one woken waiter can trigger further progress for others.

## 7. Complete Example: Bounded-Queue Producer-Consumer

A bounded-capacity queue requires two conditions:

- `not_empty`: queue has at least one item for a consumer to take.
- `not_full`: queue has space for a producer to add an item.

~~~text
shared:
    queue
    capacity
    mutex
    not_empty
    not_full
    shutdown = false

producer(item):
    lock(mutex)
    while queue.size == capacity and not shutdown:
        wait(not_full, mutex)

    if shutdown:
        unlock(mutex)
        return cancelled

    queue.push(item)
    notify_one(not_empty)
    unlock(mutex)
    return success

consumer():
    lock(mutex)
    while queue.empty and not shutdown:
        wait(not_empty, mutex)

    if queue.empty and shutdown:
        unlock(mutex)
        return end_of_stream

    item = queue.pop()
    notify_one(not_full)
    unlock(mutex)
    return item
~~~

### 7.1. Why Two Condition Variables?

Producers wait for space in the queue; consumers wait for items in the queue. The two waiter groups have different predicates. Separating condition variables wakes the relevant group and reduces threads waking up only to find their predicate still false.

One shared condition variable can work if the protocol is designed properly, though that usually requires broadcasting or accepting waking the wrong waiter group. Two condition variables express intent more clearly.

### 7.2. Shutdown Must Wake Both Sides

When the system stops, producers may be waiting on `not_full` and consumers on `not_empty`. Setting `shutdown = true` without notifying leaves threads sleeping forever. Shutdown therefore updates state under the mutex and broadcasts both condition variables.

### 7.3. What Does an Empty Queue on Shutdown Mean?

The example above chooses the policy: consumers continue draining existing items; once the queue is empty and shutdown is set, return `end_of_stream`. Another system might discard remaining items or drain with a timeout. This is a business policy that must be reflected in predicates and post-wait logic.

## 8. Mesa Semantics vs. Hoare Semantics

Condition variables are historically described using two models:

### 8.1. Hoare-Style Semantics

In the Hoare model, when a notifier signals, execution control transfers immediately to a waiter under monitor rules; the waiter can assume the condition was just guaranteed at the moment of handoff. The notifier resumes later.

### 8.2. Mesa-Style Semantics

In the Mesa model, notify merely makes a waiter runnable. The notifier keeps running; the waiter must contend for the mutex afterward. By the time the waiter acquires the lock, state may have changed again.

Many modern condition variable APIs behave closely to Mesa semantics. This is why checking predicates in a `while` loop is an essential rule.

| Characteristic | Hoare-Style | Mesa-Style |
|---|---|---|
| After signal | Waiter is handed execution per monitor semantics | Waiter is only woken/made runnable |
| State when waiter runs | Condition guaranteed by handoff protocol | May have changed before waiter acquires lock |
| Rechecking predicate | Classic model can rely on stronger invariants | Must recheck via loop |
| Prevalence in modern APIs | Less common | Common |

Even if an API offers special semantics, writing a predicate loop is generally easier to maintain and guards against wakeups where the condition is not guaranteed.

## 9. Timed Wait: Waiting with a Deadline

A thread should not always wait forever. **Timed wait** allows waiting until a deadline or timeout:

~~~text
lock(mutex)
deadline = monotonic_now() + timeout

while not predicate:
    result = wait_until(condition, mutex, deadline)
    if result == timeout and not predicate:
        unlock(mutex)
        return timeout

use_shared_state()
unlock(mutex)
~~~

### 9.1. Timeout Does Not Prove the Predicate Is False

A wait may return timeout right as the predicate changed. Or a waiter may be woken yet spend time waiting for the lock until after the deadline passed. Therefore, always recheck the predicate under the lock after wait returns, even if the return code indicates timeout.

### 9.2. Use a Deadline Instead of Re-Adding Timeout Repeatedly

If a loop experiences multiple spurious wakeups, adding the full timeout on every iteration makes total wait time longer than intended. Compute the deadline once and wait on the remaining time per iteration.

### 9.3. Monotonic Clock

If the API lets you pick a clock, timeout deadlines should normally use a **monotonic clock** rather than a wall clock that can jump due to time synchronization or manual clock adjustments. Exact rules depend on the API and platform.

## 10. Cancellation, Shutdown, and Condition Variable Lifetime

### 10.1. Cancellation While Waiting

A waiter may be asked to stop while sleeping. The runtime/API must specify:

- Can wait be interrupted/cancelled?
- On cancel, is the mutex reacquired before cleanup?
- Which callbacks/cleanup handlers must execute?
- Who guarantees waiters no longer use the condition variable after its owning object is destroyed?

Never assume cancellation can happen at arbitrary points or that the mutex is always in a particular state upon API return. Follow the contract of the specific runtime/OS.

### 10.2. Shutdown Is a Predicate, Not Just a Notify

A wakeup notification does not store shutdown intent. State such as `shutdown = true` must be written into shared state; waiters inspect state upon waking and decide to exit.

~~~text
lock(mutex)
shutdown = true
condition.notify_all()
unlock(mutex)
~~~

Merely calling notify without updating `shutdown` causes woken waiters to see the old false predicate and go back to sleep.

### 10.3. Do Not Destroy a Condition Variable While Waiters Remain

Both the condition variable and the mutex must outlive any thread that may wait, notify, or reacquire the lock. Destroying synchronization objects while waiters remain is a lifetime bug causing undefined behavior, crashes, or deadlocks depending on the API.

A shutdown sequence usually requires:

1. Publish the stop state.
2. Notify all relevant waiters.
3. Wait for workers to exit/join or confirm zero remaining waiters.
4. Only then destroy the condition variable, mutex, and shared state.

## 11. Multiple Predicates and Multiple Waiter Groups

A monitor or object may guard multiple conditions:

- Queue not empty.
- Queue not full.
- Task completed.
- Resource unlocked.
- System shutting down.

One or multiple condition variables can be used depending on waiter groups and state transitions. When deciding, examine:

- Which waiters watch which predicates?
- How many predicates can a single state transition satisfy?
- Is notifying one waiter enough to make progress?
- Is there a risk of waking the wrong group only for all to sleep again?
- Can starvation occur if the same group is always woken?

For example, one thread waits on `queue_not_empty` while another waits on `queue_not_full`. When a producer adds an item, only the consumer group needs waking. When a consumer pops an item, the producer group needs waking. On shutdown, both groups need waking.

### 11.1. One Condition Variable for Multiple Predicates

Sharing one CV across multiple conditions is possible, but `notify_one` can wake a waiter whose predicate is still false while the waiter that needs to run stays asleep. Sharing one CV often forces `notify_all` or a design that ensures the right waiter is chosen. Splitting CVs by predicate meaning usually makes the protocol clearer.

### 11.2. Notify Does Not Select Waiters by Predicate

Condition variables generally do not understand each waiter's predicate. They track only a list of waiters. The scheduler or implementation chooses waiters by its own policy; applications should not assume notify wakes the "most suitable" thread unless the API explicitly guarantees it.

## 12. Condition Variables vs. Semaphores, Events, and Sleep

Different synchronization primitives enable waiting with different semantics:

| Primitive | Is State Stored? | Typical Usage |
|---|---|---|
| **Condition variable** | Does not store notifications as tokens; predicate resides in shared state | Waiting on a predicate under a mutex |
| **Semaphore** | Maintains a permit/token counter | Waiting for resource counts or accumulated events |
| **Manual-reset event** | Holds signaled/nonsignaled state until explicitly reset | Multiple waiters can proceed while event remains signaled |
| **Auto-reset event** | Holds signal state and usually releases one waiter per API | Signaling a single event to one waiter |
| **Sleep/timer** | Wait duration | Pausing a thread until a time/interval |
| **Future/promise** | Completion status and result/error | Waiting for an asynchronous operation's outcome |

### 12.1. A Condition Variable Is Not a Stateful Event

If a producer notifies when no waiter is waiting, a condition variable typically does not retain that notification for a later waiter. A semaphore or stateful event can retain tokens/signals per its own semantics. Hence, if the requirement is "an event occurring before the consumer begins waiting must still be observed," store state explicitly or use a primitive with stateful semantics.

### 12.2. Semaphores Can Replace Certain Queue Conditions

In producer-consumer patterns, one semaphore counting available items and another counting free slots can fit well. When evaluating complex predicates over shared state, however, a condition variable paired with a mutex is often easier to express.

### 12.3. Sleep Does Not Synchronize with Predicates

The pattern "check variable then sleep 10 ms" cannot guarantee catching state changes cleanly and adds polling latency. Sleep waits only on time—it establishes no atomic protocol between checking and registering to wait.

## 13. Lost Wakeups: Causes and Prevention

### 13.1. What Is a Lost Wakeup?

A lost wakeup occurs when a notifier updates state and sends a notify while a waiter is not yet registered as waiting; the waiter subsequently sleeps without properly rechecking state. The predicate is already true, yet the waiter stays asleep, potentially forever.

### 13.2. Three Conditions That Commonly Cause the Bug

- The waiter checks the predicate outside the lock or unsynchronized with the notifier.
- The waiter unlocks before registering its wait as a separate step.
- The notifier alters the predicate/notifies without following the corresponding lock or atomic-wait protocol.

### 13.3. How to Prevent It

With traditional condition variables:

1. Protect the predicate with a mutex.
2. Waiter checks the predicate while holding the mutex.
3. If false, call the wait API performing atomic unlock-and-wait.
4. Notifier acquires the same mutex and updates the predicate.
5. Notifier notifies per protocol.
6. Waiter reacquires the mutex and checks the predicate in a `while` loop.

If using atomic wait or futex-like primitives, follow the API's exact compare-and-sleep registration protocol. Do not mix half of a mutex/CV protocol with half of an atomic-wait protocol without proving synchronization.

## 14. Deadlocks and Bugs When Using Condition Variables

### 14.1. Waiting While Holding Another Lock

A thread might hold mutex A and then wait on a condition variable using mutex B, while the notifier needs mutex A to update the predicate. Because the waiter does not release A, the notifier cannot proceed and the waiter is never notified.

### 14.2. Notifying Before Updating State

If a notifier sends notify first and updates the predicate afterward without a clear synchronization protocol, a waiter may wake up, find the predicate false, and go back to sleep; the state then changes with no further notification. The standard pattern is updating state under the mutex first, then notifying.

### 14.3. Forgetting to Recheck the Condition After Wait

If code uses `if` instead of `while`, a waiter may proceed while the predicate is still false due to spurious wakeups, competing waiters, or other state changes.

### 14.4. Notifying the Wrong Condition Variable

If a producer satisfies waiter group A's predicate yet notifies only group B's CV, group A can sleep indefinitely. Map out each predicate, its CV, and every state transition capable of making that predicate true.

### 14.5. Destroying Synchronization Objects Too Early

If a condition variable or mutex is destroyed while waiters still wait or notifiers still use it, behavior may be undefined per API. Complete shutdown and join waiters before destruction.

## 15. Example: Waiting for Task Completion

Suppose a thread launches a background task and waits for its result:

~~~text
shared:
    mutex
    completed_condition
    completed = false
    result
    error

worker:
    value, failure = do_work()

    lock(mutex)
    result = value
    error = failure
    completed = true
    completed_condition.notify_all()
    unlock(mutex)

caller:
    lock(mutex)
    while not completed:
        wait(completed_condition, mutex)

    if error exists:
        outcome = error
    else:
        outcome = result
    unlock(mutex)
~~~

The predicate `completed` guards reads of `result` and `error`. The caller reads the outcome only after reacquiring the mutex and confirming task completion. Notifying without setting `completed = true` causes the caller to wake up and go right back to sleep.

If only one caller waits, `notify_one` can suffice. If multiple callers wait on the same completion state, `notify_all` is appropriate since all can read the result.

## 16. Diagnosing and Observing Condition Variables

When a thread hangs or system throughput drops, check:

| Question | Signals to Look For |
|---|---|
| Which predicate is the thread waiting on? | Queue empty, queue full, completed, shutdown, or resource available |
| Which lock protects the predicate? | Do waiters and notifiers follow the same protocol? |
| Is state updated before notify? | Log ordering of update vs. notify |
| Does wait use a loop? | Is the predicate rechecked after every return? |
| Is there a lost wakeup? | Predicate is true yet waiter remains asleep |
| Was the wrong group notified? | Does the notified CV match the predicate that just changed? |
| Is there a deadlock? | Lock owner waiting on another lock or waiting on the waiter itself |
| Is there a thundering herd? | Many waiters wake up and most return to sleep |
| Is there starvation? | One waiter repeatedly not chosen or unable to progress |
| Is shutdown complete? | Were waiters broadcast and joined prior to destruction? |

### 16.1. Logging State Transitions

In diagnostic environments, you can record:

- ID of the condition variable or monitor.
- Predicate before and after state transitions.
- Current waiter count if exposed by the runtime.
- Thread/task issuing notify and notify type.
- Timestamps when wait starts, finishes, or times out.
- Time spent waiting for the lock after waking.

Avoid logging every poll or high-frequency wakeup in production if logging alters timing and adds contention. Use sampled tracing or aggregate counters instead.

### 16.2. Distinguishing Wakeup Latency from Lock Contention

A waiter may be notified on time yet still wait long to reacquire the mutex because the notifier or other threads hold the lock. When measuring, separate:

- Time from notify until the thread becomes runnable.
- Time waiting for the scheduler to allocate CPU.
- Time waiting to reacquire the mutex.
- Time from lock acquisition until the predicate allows progress.

This identifies whether the bottleneck lies in the scheduler, lock contention, or predicate logic.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "A condition variable stores true/false state." | The predicate lives in shared state; the CV only coordinates waiting and waking. |
| "Notify means the condition is true." | Notify only signals state may have changed; waiters must recheck. |
| "Once wait returns, data can be used immediately." | Wait normally returns after reacquiring the lock; the predicate must still be rechecked. |
| "Using `if` is sufficient." | A `while` loop is required to handle spurious wakeups and competing waiters. |
| "Notifications are saved for future threads." | CVs generally do not store notifications as tokens; state must be stored separately. |
| "Wait can unlock then sleep via any two commands." | Atomic unlock-and-wait is required to prevent lost wakeups. |
| "`notify_all` is always safer and better." | It can cause thundering herds and lock contention. |
| "`notify_one` always wakes the best-suited waiter." | CVs generally do not understand individual waiter predicates. |
| "An atomic predicate alone prevents lost wakeups." | A proper atomic wait/compare-and-block protocol is needed; an atomic alone is insufficient. |
| "Periodic sleep equals condition wait." | Sleep does not coordinate atomically with predicates and adds latency. |
| "Condition variables replace mutexes." | Mutexes protect state; CVs coordinate waiting/waking on that state. |
| "Destroying sync objects once a shutdown flag is set is enough." | Ensure no waiters or notifiers remain using the objects prior to destruction. |

## 18. How to Think About Conditional Waiting

~~~text
       SHARED STATE + PREDICATE
                |
           LOCK MUTEX
                |
       IS PREDICATE TRUE?
          /         \
        Yes          No
        |              |
   Use shared     WAIT(CV, MUTEX)
     state             |
        |        Atomically unlock + sleep
        |              |
        |          NOTIFY / WAKE
        |              |
        |        Reacquire mutex
        |              |
        +------ RECHECK PREDICATE
                       |
                 Loop if still false
~~~

A condition variable is not where the condition is stored. **The predicate is the truth the program must verify; the mutex protects the state used to evaluate the predicate; the condition variable lets a thread wait without busy-waiting and wake when state may have changed.** Wait must coordinate unlocking and sleeping atomically, then reacquire the lock and recheck the predicate in a loop.

When designing a waiting mechanism, define **what the exact predicate is, who updates it, which lock protects it, which state transitions must notify, whether to wake one or all waiters, and how shutdown/cancellation ends waiter lifetimes**. Clarifying these points prevents lost wakeups, spurious-wakeup bugs, deadlocks, and thundering herds in the runtime of software in general, independent of any specific programming language.
