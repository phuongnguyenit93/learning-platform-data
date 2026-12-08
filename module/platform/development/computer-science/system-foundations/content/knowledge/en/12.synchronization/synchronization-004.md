# Semaphores, Condition Variables, and Coordinating Wait States

## 1. Why Do Threads Need Wait and Wakeup Mechanisms?

In a concurrent program, multiple threads may need to share resources or coordinate execution order. A thread might have to wait until a buffer slot becomes free, a task appears in a queue, a resource is returned, or a shared state transitions to a desired condition.

If a thread continuously checks a condition in a loop, it is **busy waiting**. This consumes CPU even when there is no work to do. A proper synchronization mechanism lets the thread enter a waiting state and resume only when the required event or state occurs.

Two common mechanisms are:

- **Semaphore**: a synchronization counter tracking the number of available permits or pending events awaiting consumption.
- **Condition variable**: allows a thread to sleep while a condition on shared state is false, then wake up to recheck the condition.

Both support coordinating wait states, yet they store information differently. A semaphore retains permit counts; a condition variable does not store notifications for later use. When using a condition variable, the actual state must be stored in a shared variable or data structure protected by a mutex.

In Computer Science System Foundations, this topic connects processes, threads, critical sections, mutexes, and CPU scheduling to how the operating system places threads onto wait queues, wakes threads, and manages resource access.

## 2. Reviewing Critical Sections and Mutexes

When multiple threads access the same data and at least one thread can modify it, the program risks a **race condition**. Results can depend on how thread operations interleave.

A **critical section** is a code segment accessing shared state that needs protection. A **mutex** (mutual exclusion lock) ensures only one thread at a time owns the lock and enters the critical section protected by that mutex.

For example, two threads concurrently increment a counter:

~~~text
counter = counter + 1
~~~

Incrementing can involve reading, computing, and writing. If both threads read 10 before writing, both may write 11, causing one increment to be lost. Using a mutex around the read-modify-write operation serializes the updates:

~~~text
lock(mutex)
counter = counter + 1
unlock(mutex)
~~~

A mutex solves exclusive access inside a critical section. However, a mutex does not by itself represent the count of available resources or signal that a business condition has become true. Semaphores and condition variables supply that coordination capability.

## 3. What Is a Semaphore?

A **semaphore** is a synchronization object holding a non-negative integer counter and atomic operations to acquire or release permits. Operation names depend on the API, commonly:

- `wait`, `P`, `down`, or `acquire`: takes a permit. If the counter is greater than 0, decrements it and continues; if 0, the thread must wait.
- `post`, `V`, `up`, or `release`: returns a permit by incrementing the counter or waking a waiting thread.

Critically, checking and decrementing the counter must happen atomically. Two threads must never simultaneously see a single remaining permit and both take it.

~~~text
Semaphore S = 2

acquire(S)  -> S = 1, proceed
acquire(S)  -> S = 0, proceed
acquire(S)  -> S = 0, must wait
release(S)  -> hand permit to waiting thread or increment S
~~~

The count represents the number of available permits, not necessarily the number of running threads. When a thread successfully acquires a permit, it has permission to use one unit of a resource or cross a synchronization point according to the program's protocol.

### 3.1. Counting Semaphores

A **counting semaphore** can hold multiple permits. If there are `N` identical resources, the semaphore can be initialized to `N`. Each thread needing a resource must acquire before using it and release when finished.

For example, a service has 5 database connections in a pool:

~~~text
connections = Semaphore(5)

acquire(connections)
try:
    use_one_database_connection()
finally:
    release(connections)
~~~

At most 5 threads can hold permits concurrently. A sixth thread must wait until a permit is returned. In real code, acquiring and returning connections must align properly with resource lifetimes, error handling, and task cancellation.

Counting semaphores can also count items currently in a queue, remaining empty slots, or events emitted but not yet consumed.

### 3.2. Binary Semaphores

A **binary semaphore** has only two count states: 0 or 1. It can signal an event or restrict one thread at a time to pass through a processing step.

A binary semaphore looks similar to a mutex but is not entirely equivalent:

| Feature | Mutex | Binary semaphore |
|---|---|---|
| Primary goal | Protecting critical sections | Permit synchronization or signaling |
| Ownership | Usually has an owner; the locking thread must unlock it | Usually does not bind ownership to the thread calling release |
| State | Locked / unlocked | Counter 0 or 1 |
| Use for data protection | Suitable, has ownership rules | Possible, but easy to misuse the protocol |
| Signaling between two threads | Not its primary purpose | One thread can signal so another proceeds |

When shared data needs protection, prefer a mutex because of its clear ownership rules. When passing a permit or signal between threads, a semaphore may be more suitable.

### 3.3. Semaphores Do Not Automatically Cap Release Counts

A counting semaphore can increment when `release` is called. If a program releases more permits than were acquired, the counter can exceed the actual resource limit. This defeats concurrency limiting. Some APIs enforce a maximum limit and report an error when exceeded; others allow unbounded increments.

The program must ensure each permit is returned exactly once according to protocol. Place release in cleanup paths or `finally` blocks to prevent permit leaks on exceptions, while avoiding double-releasing during error handling.

## 4. Semaphores Coordinating Producer and Consumer

The **producer-consumer** problem features a bounded buffer. Producers create items and insert them into the buffer; consumers remove items for processing.

Two conditions require coordination:

- A producer may only add an item when an empty slot is available.
- A consumer may only take an item when the buffer holds at least one item.

Additionally, operations modifying the queue structure must be protected so two threads do not corrupt shared state.

### 4.1. Three Semaphores for a Bounded Buffer

For a buffer with capacity `N`, we can use:

- `empty = Semaphore(N)`: number of available empty slots.
- `full = Semaphore(0)`: number of available items.
- `mutex = Mutex()`: protects read/write operations on the buffer structure.

Producer:

~~~text
produce(item):
    acquire(empty)       # wait for an empty slot
    lock(mutex)
    buffer.push(item)
    unlock(mutex)
    release(full)        # signal one more item is available
~~~

Consumer:

~~~text
consume():
    acquire(full)        # wait for at least one item
    lock(mutex)
    item = buffer.pop()
    unlock(mutex)
    release(empty)       # signal one more empty slot is available
    return item
~~~

`empty` and `full` represent count conditions; `mutex` protects the queue structure. Producers cannot push when full and consumers cannot pop when empty. Multiple producers and consumers can coexist, while each buffer modification still happens inside the critical section.

### 4.2. Why Does Acquire Order Matter?

Producers acquire `empty` before locking the mutex. Consumers acquire `full` before locking the mutex. If a thread holds the mutex and then waits on a semaphore that only another thread can release, the system can deadlock.

Incorrect example:

~~~text
lock(mutex)
acquire(full)       # may wait while still holding mutex
item = buffer.pop()
unlock(mutex)
~~~

If the buffer is empty, the consumer waits on `full` while still holding the mutex. The producer needs the mutex to add an item and release `full`, so the producer is also blocked. Neither thread can make progress.

The practical rule is never to hold a structure-protecting mutex while waiting on a condition that can only be made true by a thread needing that same mutex. Design acquire/release order so a waiting thread does not hold locks needed by the condition-producing thread.

### 4.3. Buffer Invariants

In a steady state, if the buffer has capacity `N` and current item count `count`, we have:

~~~text
0 <= count <= N
empty_permits = N - count
full_permits  = count
~~~

When a producer takes an `empty` permit, it reserves a slot in advance. When a consumer takes a `full` permit, it reserves an item to consume. Permits already acquired whose push/pop has not yet completed must be viewed as held by those threads; thus, while operations are in flight, semaphore counts may temporarily differ from the actual count visible in the buffer. The protocol must still keep the overall state consistent once operations complete.

If a push or pop operation can fail after acquiring a permit, the program must return the corresponding permit. For instance, if a producer acquires `empty` but fails to create and insert the item, it must release `empty` back; otherwise, an empty slot is permanently lost from the count.

## 5. Using Semaphores for Event Signaling

A semaphore can store a signal that arrives before the receiving thread begins waiting. For example, one thread initializes a resource and releases a semaphore; another thread acquiring it afterward still receives the accumulated permit.

~~~text
Semaphore ready = 0

Thread A: initialize()
          release(ready)

Thread B: acquire(ready)
          use_initialized_resource()
~~~

If Thread A calls release before Thread B calls acquire, the counter becomes 1. When B acquires, it takes the permit and proceeds. This is an important difference from a condition variable: a condition variable notification is not saved as a permit if no thread is currently waiting.

A semaphore only indicates that a permit or signal exists; actual data and memory synchronization relations must still be managed properly. In standard synchronization APIs, release/acquire operations generally establish required memory synchronization, though the program must use proper primitives rather than non-atomic ordinary counters.

## 6. Condition Variables

A **condition variable** is a primitive allowing a thread to wait until a condition on shared state may have changed. It is typically paired with a mutex:

- The mutex protects the state and the condition being checked.
- The condition variable provides wait and wakeup operations.
- A variable or data structure stores the actual state, e.g., whether a queue is empty.

A condition variable neither stores the condition nor acts as an event counter. It is purely a coordination mechanism allowing waiting threads to sleep while the condition is unsatisfied.

For example, a consumer needs to wait until a queue has an item. The real condition is `!queue.empty()`; the queue and condition check are protected by a mutex.

### 6.1. `wait` Must Coordinate Atomically with the Mutex

A standard wait operation performs two coupled actions:

1. Places the thread into a waiting state on the condition variable.
2. Releases the mutex atomically with entering the wait.

Upon wakeup, the thread must reacquire the mutex before `wait` returns control to the caller. Consequently, the thread rechecks the state under mutex protection.

Atomicity between releasing the lock and beginning to wait prevents **lost wakeups**: if the consumer checked that the queue is empty and still holds the mutex, the producer cannot sneak in and modify the queue before the consumer registers to wait. When the consumer calls wait, it releases the mutex and enters the wait queue atomically; only then can the producer acquire the mutex, insert an item, and notify.

### 6.2. Proper Usage Pattern: Check the Predicate in a Loop

Common pattern:

~~~cpp
#include <condition_variable>
#include <mutex>
#include <queue>
#include <utility>

std::mutex m;
std::condition_variable cv;
std::queue<Item> queue;

Item consume() {
    std::unique_lock<std::mutex> lock(m);

    while (queue.empty()) {
        cv.wait(lock);
    }

    Item item = queue.front();
    queue.pop();
    return item;
}

void produce(Item item) {
    {
        std::lock_guard<std::mutex> lock(m);
        queue.push(std::move(item));
    }
    cv.notify_one();
}
~~~

The consumer acquires the mutex and checks the predicate `queue.empty()`. If empty, `wait` releases the mutex and sleeps. The producer acquires the mutex, inserts an item, releases the mutex, and calls `notify_one`. The consumer wakes up, reacquires the mutex, and checks the queue again before removing an item.

The overload `wait(lock, predicate)` can be used to let the library run the loop:

~~~cpp
cv.wait(lock, [&] { return !queue.empty(); });
~~~

This overload is conceptually equivalent to:

~~~cpp
while (!predicate()) {
    cv.wait(lock);
}
~~~

The predicate must be checked while holding the exact mutex protecting the state. Never read `queue.empty()` outside the lock and then decide whether to wait.

### 6.3. Why Use `while` Instead of `if`?

A woken thread does not guarantee the condition still holds when it reacquires the mutex. Several reasons explain this:

- **Spurious wakeup**: APIs allow a thread to wake up without a corresponding notification.
- Multiple consumers may wake up; another thread might take the item first.
- A notification may wake a thread, yet the state changes before that thread reacquires the mutex.
- The predicate may combine multiple conditions, and only some of them changed.

Therefore, always recheck the predicate in a loop. If the condition is still false, the thread continues waiting. Using only `if` can cause a thread to read from an empty queue or proceed when the condition is unmet.

## 7. `notify_one` and `notify_all`

Condition variables typically provide two wakeup operations:

- `notify_one`: wakes one waiting thread, if any.
- `notify_all`: wakes all waiting threads.

Choose the operation based on the state change and how many threads can proceed:

| Scenario | Common choice | Reason |
|---|---|---|
| Producer adds one item to queue | `notify_one` | One consumer can take the new item |
| State change enables multiple waiters to qualify | `notify_all` | All waiters need to re-evaluate the predicate |
| A single resource is returned | `notify_one` | Usually only one thread can use that resource |
| System transitions to closed state and all waiters must exit | `notify_all` | All waiters must wake up to observe the closed state |

`notify_all` can cause a **thundering herd** on the waiter side: many threads wake up at once, contend for the mutex, yet only a few can proceed. Therefore, use `notify_one` when one change enables only a single waiter to progress, and use `notify_all` when all waiters need to check the new state.

Notification does not hand over the mutex to the woken thread. That thread merely becomes runnable/ready and must contend to reacquire the mutex; it only continues after `wait` finishes and mutex ownership is re-established.

## 8. Lost Wakeups and Spurious Wakeups

These two phenomena are often confused, yet they are distinct:

- **Lost wakeup**: a notification happens during a window before the thread has registered as waiting, causing the thread to miss the signal and potentially sleep forever even though the condition is true.
- **Spurious wakeup**: a waiting thread wakes up without a corresponding notification or without a change to the predicate it requires.

### 8.1. Lost Wakeup Example Without Mutex Coordination

Suppose a consumer acts improperly:

~~~text
if queue_is_empty():
    wait(cv)
~~~

If the consumer checks that the queue is empty, and then the producer inserts an item and notifies before the consumer actually registers to wait, the notification can be lost. The consumer proceeds to wait even though the queue now has data.

To prevent this bug, producer and consumer must protect the predicate with the same mutex. The consumer holds the mutex while checking the condition; `wait` atomically releases the mutex and begins waiting; the producer can only modify the predicate after acquiring the mutex. This establishes a strict ordering between checking and registering to wait.

### 8.2. Spurious Wakeups Are Not Program Bugs

A condition variable API may permit spurious wakeups. Calling code must be written to tolerate them by rechecking the predicate in a loop. Never assume returning from `wait` automatically implies an item, permit, or resource is available.

### 8.3. Notifications Are Not Stored

If no thread is waiting when `notify_one` is called, the notification is not saved for a thread arriving later. This causes no bug if the program relies on a predicate protected by a mutex:

- If the producer already added an item before the consumer starts, the consumer acquires the mutex, sees the queue is non-empty, and does not wait.
- If the consumer already saw the queue is empty, it calls `wait` while holding the mutex; the producer must wait until `wait` releases the mutex before adding the item and notifying.

This differs from a semaphore: `release` can increment the counter, so the permit persists if no thread has called `acquire` yet.

## 9. Using Condition Variables with Multiple Predicates

One condition variable can serve multiple conditions, provided they are clearly managed under the same mutex or according to API-supported synchronization rules.

For example, a queue might have two predicates:

- `!queue.empty()`: data is available for consumers to take.
- `closed || !queue.empty()`: consumers can proceed because data is available or the queue is closed.

Consumers must exit when the queue is closed and empty:

~~~cpp
std::unique_lock<std::mutex> lock(m);
cv.wait(lock, [&] {
    return closed || !queue.empty();
});

if (queue.empty() && closed) {
    return; // no work left and queue is closed
}

Item item = queue.front();
queue.pop();
~~~

The thread closing the queue must update `closed` under the same mutex and then call `notify_all`, giving all waiting consumers a chance to check the predicate and exit.

If multiple kinds of waiters share a condition variable with different predicates, `notify_one` might wake an ineligible thread while an eligible thread remains asleep. In that case, consider `notify_all`, splitting condition variables by predicate type, or redesigning the protocol so notifications wake the right waiter group.

## 10. Timed Waits and Canceling Waits

Some APIs provide `wait_for` or `wait_until` so a thread waits at most for a duration or until a deadline. A wait timeout does not mean the predicate is true; the thread must still recheck the state.

Conceptual example:

~~~cpp
std::unique_lock<std::mutex> lock(m);
bool ready = cv.wait_for(
    lock,
    std::chrono::milliseconds(500),
    [&] { return !queue.empty() || closed; }
);

if (!ready) {
    // Timed out while predicate is still false.
}
~~~

On timeout, the program must decide whether to return an error, retry under another policy, or cancel the task. When using `wait_until`, prefer a monotonic clock deadline when the API provides an appropriate clock so wall-clock adjustments do not skew wait durations.

Canceling a waiting thread also requires clear design. A common approach is updating a cancellation predicate (e.g., `cancelled = true`) under the mutex and calling `notify_all`; waiters wake up, check the cancellation flag, and exit safely. Do not forcibly terminate a thread while it holds a mutex or modifies data structures.

## 11. How Do Semaphores and Condition Variables Differ?

Both mechanisms can put threads to sleep and wake them up, but their usage models differ:

| Criterion | Semaphore | Condition variable |
|---|---|---|
| Information stored | Current permit count | Does not store notification count |
| Signal before waiter arrives | Permit stays stored in counter | Notification is not retained |
| Actual condition | Usually represented by permit count | Predicate resides in shared state |
| Accompanying mutex | May be needed to protect data structures; semaphore manages permits itself | Must usually use a mutex to protect predicate |
| Form of waiting | Acquire until a permit is available | Wait while predicate is false |
| Common uses | Resource pools, item counting, event synchronization | Queues, readiness states, close/cancel, complex conditions |

Choose the primitive matching the semantics of the state:

- If counting resources or unconsumed events, a semaphore expresses this more directly.
- If waiting on a logical expression over multiple state variables, a condition variable with a mutex is usually more suitable.
- If protecting data in a critical section, use a mutex. Do not use a binary semaphore just because it has two states when the API already offers a mutex with clear ownership rules.

### 11.1. Example: A Completion Signal

With a semaphore initialized to 0:

~~~text
worker:
    perform_task()
    release(done)

main:
    acquire(done)
    continue_after_task()
~~~

If `worker` finishes before `main` calls `acquire`, the permit is retained. `main` does not miss the event.

With a condition variable, the completion state must be stored separately:

~~~cpp
std::mutex m;
std::condition_variable cv;
bool done = false;

void worker() {
    perform_task();
    {
        std::lock_guard<std::mutex> lock(m);
        done = true;
    }
    cv.notify_one();
}

void main_thread() {
    std::unique_lock<std::mutex> lock(m);
    cv.wait(lock, [&] { return done; });
    lock.unlock();
    continue_after_task();
}
~~~

If `worker` sets `done = true` and notifies before `main` waits, `main` still sees the predicate is true and does not sleep. The notification is not stored, but the `done` state is stored and checked under the mutex.

## 12. Monitors: Combining Mutexes and Condition Variables

A **monitor** is a synchronization pattern that encapsulates shared state alongside the operations accessing that state. Only one thread executes inside the monitor at a time; threads can wait on condition variables when predicates are unsatisfied.

A monitor typically has:

- Hidden and protected internal data.
- Public operations to read or modify data.
- One or more condition variables for waiting on state.
- Clear rules regarding predicates and notification timing.

For example, a thread-safe queue class can hold a mutex, a queue, a `closed` flag, and condition variables. The `push` method inserts an element under the lock and notifies; the `pop` method waits until the queue has data or is closed. Callers use the queue API without directly manipulating mutexes or condition variables.

Encapsulating synchronization protocols prevents different parts of a program from locking and notifying in inconsistent orders. It also enables verifying data invariants at a central point.

## 13. Wait Queues and Thread States

When a thread calls semaphore acquire with no permit or condition variable wait when the predicate is false, it does not need to occupy the CPU polling continuously. The synchronization system places the thread into a wait queue attached to the primitive.

A general lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Running
    Running --> Blocked: acquire with no permit / wait with false predicate
    Blocked --> Ready: release or notify
    Ready --> Running: scheduler allocates CPU
    Running --> Blocked: continue waiting
    Running --> [*]: completed
~~~

Being notified or receiving a permit does not mean the thread runs immediately. The thread typically transitions to the ready state, after which the scheduler selects it to run. With a condition variable, the thread must also reacquire the mutex before continuing after `wait`.

Operating systems and libraries may use kernel queues, futexes, or user-space optimizations. Implementation details depend on the platform; at the programming level, it is vital to obey the API contract and never assume `notify` immediately runs the woken thread.

## 14. Fairness, Starvation, and Priority Inversion

Semaphores and condition variables do not necessarily guarantee waiters are served in FIFO order. When multiple threads wait on the same primitive, which thread wakes up or gets a permit first depends on the API, implementation, and CPU scheduling.

### 14.1. Starvation

**Starvation** occurs when a thread repeatedly fails to receive a permit or acquire a mutex even though other threads continue making progress. If an application requires fairness, choose a primitive or queuing policy with appropriate guarantees, or build a FIFO queue at the application layer.

Do not assume `notify_one` wakes the longest-waiting waiter or `release` hands the permit to the head of the queue unless the API documentation guarantees it.

### 14.2. Priority Inversion

**Priority inversion** occurs when a high-priority thread must wait for a resource held by a low-priority thread, while a medium-priority thread continuously occupies the CPU, preventing the low-priority thread from running to release the resource. Some operating systems and mutexes support **priority inheritance**: temporarily raising the priority of the lock-holding thread so it can complete its critical section and unlock.

Priority inheritance is a property of certain mutex types or system configurations, not a general guarantee of every semaphore or condition variable. Real-time systems must carefully review scheduling policies and synchronization attributes supported by the platform.

## 15. Common Synchronization Bugs

| Bug | Cause | Prevention |
|---|---|---|
| Race condition | Unprotected access to shared state | Use a mutex or appropriate atomic operations |
| Deadlock | Holding a lock while waiting on a condition needing that lock, or circular lock order | Design consistent lock ordering; avoid waiting for permits while holding unnecessary locks |
| Lost wakeup | Checking predicate and registering to wait are not coordinated atomically | Protect predicate with a mutex and use `wait` per API rules |
| Spurious wakeup | Thread wakes up even though condition is false | Recheck predicate in a loop |
| Permit leak | Acquiring without releasing on error | Use cleanup/`finally` or RAII |
| Double release | Returning the same permit multiple times | Track permit ownership according to protocol |
| Incorrect semaphore count | Release/acquire counts mismatch actual resources | Define invariants and state transition points |
| Starvation | No fairness guarantee or threads repeatedly bypassed | Choose a fair policy if needed |
| Thundering herd | `notify_all` when only one waiter can progress | Use `notify_one` when suitable; partition waiter groups |
| Using notifications instead of state | Assuming condition variable stores signals | Store predicate in shared data and check under mutex |

### 15.1. Lock Ordering Rules

If an operation requires multiple mutexes, establish a consistent lock acquisition order across the entire program. For example, if all threads always acquire `account_mutex` before `audit_mutex`, wait cycles caused by a thread acquiring them in reverse order are avoided.

Do not hold a mutex while calling potentially long-blocking operations such as I/O, waiting on a semaphore, or waiting on another thread, unless the protocol proves it safe. Keep critical sections short to reduce contention duration.

## 16. Memory Synchronization Relations

Synchronization does not only control which thread runs; it must also ensure the receiving thread sees data updated by the sending thread.

For example, a producer writes an item into a queue and notifies a consumer. The consumer must see the written item contents before reading them. Mutexes typically provide a synchronization relation between `unlock` and the subsequent `lock` on the same mutex. Semaphores and atomics have their own memory ordering rules; use the right APIs to establish release/acquire relations.

With condition variables, the predicate and related data must be protected by the mutex. The producer updates data while holding the mutex, then unlocks; consumer `wait` reacquires the mutex before reading data. Notifications only wake waiters; never rely solely on `notify_one` or `notify_all` as a substitute for data protection.

Do not use ordinary variables shared across threads as replacements for semaphores or locked predicates. If using atomics, choose the correct memory ordering and synchronization protocol; atomics only guarantee atomicity of operations on that object, without automatically protecting a multi-field data structure.

## 17. Guide to Choosing Primitives

| Need | Suitable primitive | Reason |
|---|---|---|
| Only one thread modifies shared data at a time | Mutex | Expresses ownership and protects critical section |
| Limit at most N tasks concurrently using a resource | Counting semaphore | Each permit represents one resource slot |
| Signal an event that may occur before waiter starts waiting | Semaphore initialized to 0 | Permit is stored in the counter |
| Wait for queue not empty | Condition variable + mutex | Predicate resides in queue state |
| Wait for one of multiple states or close/cancel flag | Condition variable + mutex | Predicate can express complex logic |
| Wake all threads on system shutdown | Condition variable + `notify_all` | All waiters need to observe closed state |
| Count items produced but not yet consumed | Counting semaphore | Counter represents corresponding permit count |

No single primitive replaces all others. A program may use a mutex to protect data, condition variables to wait on states, and semaphores to limit independent resources within the same component.

## 18. Common APIs

Operation names and handling details depend on language, library, and operating system. Representative APIs:

| Platform | Semaphore | Condition variable |
|---|---|---|
| POSIX threads | `sem_t`, `sem_init`, `sem_wait`, `sem_post` | `pthread_cond_t`, `pthread_cond_wait`, `pthread_cond_signal`, `pthread_cond_broadcast` |
| C++ | `std::counting_semaphore`, `std::binary_semaphore` (C++20) | `std::condition_variable` |
| Python | `threading.Semaphore`, `threading.BoundedSemaphore` | `threading.Condition` |

In POSIX, semaphores can be configured for use across threads within one process or across processes sharing memory, depending on initialization. Some system calls may be interrupted by signals; the program must handle error codes according to API documentation. With C++ condition variables, `wait` typically takes a `std::unique_lock<std::mutex>` because `wait` needs to release and reacquire the mutex.

C++20 example with counting semaphore:

~~~cpp
#include <semaphore>

std::counting_semaphore<5> permits(5);

void use_resource() {
    permits.acquire();
    try {
        use_one_resource();
    } catch (...) {
        permits.release();
        throw;
    }
    permits.release();
}
~~~

This snippet illustrates acquiring and returning a permit. In real programs, RAII or a permit-management wrapper is safer because it guarantees `release` across multiple exit branches or exceptions.

## 19. Testing and Debugging Synchronized Programs

Synchronization bugs often depend on scheduling and may not appear in a single run. When testing:

- Define data invariants, such as the queue item count always lying between 0 and capacity.
- Document which mutex protects each predicate and which data is read/written under lock.
- Count `acquire`/`release` or `wait`/`notify` calls in test environments to detect leaked or over-released permits.
- Test with multiple producer/consumer threads, high load, empty/full queues, and close/cancel scenarios.
- Test timeouts, exceptions, and early return paths to ensure locks and permits are properly released.
- Use data-race detection tools such as ThreadSanitizer when supported by the platform; such tools help catch some races but do not prove the program is free of deadlock or starvation.

When a program hangs, capture stack traces of all threads and identify which thread holds each mutex and which thread waits on semaphores, condition variables, or I/O. A lock-order and wakeup-condition diagram often speeds up locating wait cycles.

Never add `sleep` to "fix" a race condition. Sleep durations only alter the probability of a given execution schedule; they create no synchronization guarantee or ordering relation between operations.

## 20. Self-Check

1. How does a counting semaphore differ from a binary semaphore?
2. Why can a semaphore retain a permit if `release` occurs before `acquire`?
3. Why are mutexes and binary semaphores not completely equivalent?
4. In producer-consumer, what are the roles of `empty`, `full`, and `mutex`?
5. Why must producer-consumer acquire the semaphore before locking the mutex?
6. Does a condition variable store a notification if no waiter is present?
7. Why must the predicate be checked in a loop when using a condition variable?
8. How does a lost wakeup differ from a spurious wakeup?
9. When should `notify_one` be used versus `notify_all`?
10. Why might a notified thread not run immediately?
11. Can retries or `sleep` replace mutexes and condition variables? Why or why not?
12. How do semaphores, mutexes, and condition variables play different roles inside a concurrent component?

**Answer hints:** Counting semaphores hold multiple permits while binary semaphores restrict states to 0/1; permits are stored in the counter so prior signals are still received; mutexes have ownership whereas semaphores usually do not; `empty` counts free slots, `full` counts available items, `mutex` protects the structure; acquire semaphores before the mutex to avoid holding the lock while waiting on a condition another thread needs the lock to produce; condition variables do not store notifications; predicates must be rechecked due to spurious wakeups and contention; lost wakeup is missing a notification whereas spurious wakeup is waking without a corresponding notification; `notify_one` wakes one waiter while `notify_all` wakes all waiters; the scheduler decides execution timing and waiters must reacquire the mutex; `sleep` creates no synchronization; mutexes protect data, semaphores count permits, and condition variables coordinate waiting on predicates.

## 21. Conclusion

Semaphores and condition variables both allow threads to wait without continuously occupying the CPU, yet they represent state differently. Semaphores hold permit counts and suit counting resources or signals. Condition variables pair with mutexes to wait on predicates over shared state; notifications are not stored, so threads must check predicates in a loop. The producer-consumer problem shows how semaphores can manage empty slots and available items, while condition variables suit queues and complex logical states. Using the right primitives, lock ordering, and wakeup rules helps prevent race conditions, deadlocks, lost wakeups, permit leaks, and starvation.
