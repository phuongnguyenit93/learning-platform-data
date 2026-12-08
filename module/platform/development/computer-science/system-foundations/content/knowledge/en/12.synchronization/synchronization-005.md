# Monitors and Checking Wait Conditions in a Loop

When multiple threads concurrently access a data structure, mutexes help protect shared data regions from unsafe concurrent operations. However, a lock only answers the question "who may enter the critical section?"; it does not answer "when can a thread proceed?". For example, a consumer wants to take an element from a queue, but the queue is empty. The consumer needs to sleep so it does not occupy the CPU while waiting for a producer to add data, then wake up and recheck the state.

A **monitor** is a synchronization construct combining shared data, operations on that data, and a mutual exclusion mechanism. Inside a monitor, only one thread at a time executes operations protecting the state. To wait on a condition, a monitor typically uses **condition variables**. When calling wait, the thread atomically releases the lock and sleeps; upon waking, it reacquires the lock and checks the condition.

The most important rule is to **always check the condition inside a while loop**. A thread waking up does not mean the condition is already true: it may wake spuriously, another thread may take the resource first, or a signal may have been sent to a waiter while the state changed further. This lesson explains monitors, condition variables, lost wakeups, spurious wakeups, signal/notify semantics, and how to apply the proper wait pattern in producer-consumer.

## Learning Objectives

After this lesson, you can:

1. Explain monitors and their components: shared state, operations, mutex, and condition variables.
2. Distinguish between mutexes, condition variables, and semaphores.
3. Describe the wait operation: releasing the mutex, sleeping, and reacquiring the mutex before proceeding.
4. Explain why the predicate must be checked in a `while` loop.
5. Identify spurious wakeups, lost wakeups, and races between signals and wait operations.
6. Conceptually distinguish Mesa and Hoare semantics.
7. Choose `signal`/`notify` or `broadcast`/`notifyAll` according to the number of waiters and conditions to wake.
8. Implement producer-consumer with a bounded queue using pthread mutexes and condition variables.
9. Explain how Java intrinsic monitors implement `synchronized`, `wait`, `notify`, and `notifyAll`.
10. Design timeouts, shutdown, and state synchronization to avoid deadlocks and wakeup bugs.

## 1. What Is a Monitor?

### 1.1. Monitors Combine Data and Operations

A **monitor** is a synchronization abstraction encapsulating:

- **Shared state:** shared data accessed by multiple threads.
- **Monitor procedures/methods:** operations that read or update that data.
- **Mutual exclusion:** at any time only one thread executes inside the monitor according to monitor semantics.
- **Condition variables:** wait queues allowing threads to sleep when a predicate is unsatisfied.

Monitor example for a bounded queue:

~~~text
Monitor BoundedBuffer
┌────────────────────────────────────────────┐
│ Shared state:                              │
│   buffer, head, tail, count                │
│                                            │
│ Procedures:                                │
│   put(item)                                │
│   take()                                   │
│                                            │
│ Mutual exclusion:                          │
│   one thread manipulates state at a time   │
│                                            │
│ Condition variables:                       │
│   not_empty                                │
│   not_full                                 │
└────────────────────────────────────────────┘
~~~

Producers call `put` to insert an element. If the buffer is full, the producer waits on `not_full`. Consumers call `take` to retrieve an element. If the buffer is empty, the consumer waits on `not_empty`. When state changes, the operating thread can signal the appropriate waiter.

Monitors place data protection rules close to the data itself. Monitor callers do not need to coordinate separate scattered locks manually if the abstraction is well designed.

### 1.2. A Monitor Is Not Just a Mutex

A mutex only provides lock ownership at a given time. It does not inherently express business conditions like "queue is not empty" or "resource is ready".

A condition variable allows a thread to wait until another thread signals that the state may have changed. The actual predicate still resides in shared data.

A monitor typically uses a mutex to protect the predicate and condition variables to wait on predicate changes:

~~~text
                 Mutex
                   │
        ┌──────────┴──────────┐
        │                    │
   Shared state         Condition variable
   predicate             wait / signal
        │                    │
        └──── coordinate ────┘
~~~

### 1.3. Entry Queue and Condition Wait Set

In the classic monitor model, two groups of threads can be pictured:

- **Entry queue:** threads wanting to enter the monitor but waiting for exclusive access.
- **Condition wait set:** threads that entered the monitor, found the predicate false, called `wait`, and slept on a condition.

When a thread leaves the monitor or releases the lock, a thread in the entry queue can be granted entry. When a condition is signaled, a waiter can transition back to ready to contend for re-entry into the monitor. Exact implementation details depend on the language and runtime.

## 2. Predicate: The Actual Condition to Wait On

### 2.1. A Predicate Is State, Not a Signal

A **predicate** is a Boolean expression describing when an operation can safely proceed. For example:

- Consumer: `count > 0` — the queue has at least one element.
- Producer: `count < capacity` — space remains in the queue.
- Worker: `shutdown == true` or `work_available` — work exists or the system is stopping.
- Thread awaiting a result: `result_ready == true`.

A condition variable neither stores a Boolean value nor holds a signal like a token. It is purely a mechanism for threads to sleep and wake up. Meaningful state resides in the predicate protected by the mutex.

### 2.2. Why Check the Predicate Under a Mutex?

Suppose a consumer checks `count == 0` without holding the mutex. Immediately after the consumer sees the queue is empty, the producer might insert an item and send a signal. If the consumer has not actually begun waiting when the signal occurs, it may miss the signal and sleep forever even though the queue has data.

To avoid this race:

1. The consumer acquires the mutex.
2. The consumer checks the predicate.
3. If the predicate is false, the consumer calls `wait` on the condition variable.
4. `wait` releases the mutex and registers the wait atomically according to the API.
5. The producer acquires the same mutex, modifies the predicate, and signals.
6. The consumer wakes up, reacquires the mutex, and checks the predicate again.

The condition and related update operations must obey the same locking rule. Never check the predicate outside the lock and then lock to wait.

## 3. Condition Variables and the `wait` Operation

### 3.1. `wait` Performs Three Coupled Actions

For a condition variable paired with a mutex, the `wait` operation has the general semantics:

1. Put the thread into a waiting state on the condition variable.
2. Release the mutex atomically with starting to wait, so another thread can update the predicate and signal.
3. When woken, reacquire the mutex before `wait` returns control to the program.

~~~text
Consumer thread                Producer thread
---------------                ---------------
lock(mutex)
check count == 0
cond_wait(cv, mutex)
  ├─ register wait
  ├─ release mutex
  └─ sleep                       lock(mutex)
                                 add element
                                 signal(cv)
                                 unlock(mutex)
woken up
reacquire mutex
check count again
proceed if predicate is true
~~~

In POSIX, `pthread_cond_wait(&cv, &mutex)` performs releasing the mutex and waiting in a way that avoids a gap between the two actions. When the function returns, the mutex is locked again by the calling thread.

### 3.2. `wait` Returning Does Not Mean the Predicate Is True

A waiter may wake up and still be unable to proceed. For example, two consumers wait on an empty queue:

1. Producer adds exactly one element and signals.
2. Consumer A wakes up, acquires the mutex, and takes that element.
3. Consumer A releases the mutex.
4. Consumer B also wakes up for another valid reason or a spurious wakeup.
5. Consumer B acquires the mutex, but the queue is empty again.

Thus, when `wait` returns, the program must recheck the predicate. Only proceed when the current state under the mutex actually permits the operation.

### 3.3. Spurious Wakeups

A **spurious wakeup** is when a waiting thread wakes up even though no corresponding `signal`/`notify` made the predicate true. Some APIs allow this phenomenon; programmers must write code that tolerates it.

In addition to spurious wakeups, there are competitive wakeups: a valid signal wakes a waiter, but another thread takes the resource first. Both cases lead to the same rule: recheck the predicate after every `wait`.

## 4. Why Use `while` Instead of `if`?

### 4.1. Incorrect Pattern: Checking Only Once

~~~c
pthread_mutex_lock(&mutex);

if (count == 0) {
    pthread_cond_wait(&not_empty, &mutex);
}

/* Wrong: assumes count > 0 is guaranteed when wait returns */
item = remove_item();

pthread_mutex_unlock(&mutex);
~~~

If the thread wakes spuriously or another consumer already took the element, `count` can still be 0. `remove_item` could read invalid data or corrupt the queue state.

### 4.2. Correct Pattern: Checking in a Loop

~~~c
pthread_mutex_lock(&mutex);

while (count == 0) {
    pthread_cond_wait(&not_empty, &mutex);
}

item = remove_item();

pthread_mutex_unlock(&mutex);
~~~

The loop guarantees:

- The predicate is checked while the mutex is held.
- If the predicate is still false after waking, the thread continues waiting.
- If another thread took the resource first, the remaining waiter does not consume exhausted data.
- Spurious wakeups do not let the program proceed past a false condition.

**Practical rule:**

~~~c
lock(mutex);
while (!predicate) {
    wait(condition, mutex);
}
perform_operation();
unlock(mutex);
~~~

This is the standard pattern for condition variables. Never replace `while` with `if`, even if tests only have one producer and one consumer.

### 4.3. Conditions with Multiple Exit Branches

If a thread may wait for multiple reasons, the predicate should describe all conditions allowing it to proceed or exit. For example, a worker waiting for work or shutdown:

~~~c
pthread_mutex_lock(&mutex);

while (queue_empty() && !shutdown_requested) {
    pthread_cond_wait(&work_available, &mutex);
}

if (queue_empty() && shutdown_requested) {
    pthread_mutex_unlock(&mutex);
    return NULL;
}

/* Work available: fetch and process */
~~~

When shutdown is enabled, the coordinating thread needs to signal or broadcast so sleeping workers wake up and check the shutdown flag.

## 5. Lost Wakeups and How to Avoid Them

### 5.1. What Is a Lost Wakeup?

A **lost wakeup** occurs when a thread needing to wait misses a signal because state checking and wait registration were not coordinated atomically. A signal is not a token saved for latecomers.

An erroneous sequence illustrating lack of proper mutex use:

~~~text
Consumer                         Producer
--------                         --------
reads count == 0
                                 adds item
                                 signal(not_empty)
starts wait(not_empty)
sleeps despite item existing
~~~

The consumer checked the predicate before the producer updated it, yet had not registered to wait when the producer signaled. Because the signal is not retained, the consumer can sleep even though the queue is no longer empty.

### 5.2. Locking the Same Mutex Resolves the Race

Correct sequence:

~~~text
Consumer                         Producer
--------                         --------
lock(mutex)
check count == 0
cond_wait(cv, mutex)
  register wait and release lock
                                 lock(mutex)
                                 add item
                                 signal(cv)
                                 unlock(mutex)
wake up, reacquire lock
check count > 0
take item
unlock(mutex)
~~~

The producer cannot modify the predicate between the consumer's check under the mutex and the moment `wait` atomically releases the mutex. Therefore, the producer must either wait for the consumer to enter `wait` before updating, or the consumer will see the updated predicate before deciding to wait on a subsequent check.

### 5.3. Signals Are Not Data

If there is no waiter, `pthread_cond_signal` does not create a stored signal for a future waiter to receive. This is why programs must always check the predicate even when just calling `wait` or when an event seems to have occurred.

For example, if the producer adds an item before the consumer starts, the consumer acquires the mutex, sees `count > 0`, and skips waiting. It proceeds based on the queue state without needing to receive an old signal.

## 6. Signal and Broadcast

### 6.1. Signal Wakes One Waiter

`pthread_cond_signal` wakes at least one thread waiting on the condition variable if any waiter exists. The API does not promise which waiter will be selected or that the waiter will run immediately.

Use `signal` when a state change typically allows only one thread to proceed, such as adding one element to a queue waking one consumer.

### 6.2. Broadcast Wakes All Waiters

`pthread_cond_broadcast` wakes all threads waiting on the condition variable. They become runnable, yet must acquire the mutex one by one. As each thread acquires the lock, each must still check the predicate.

Broadcast is appropriate when:

- Shutdown changes and all workers must exit.
- A state change may allow multiple waiters to progress.
- It is impossible to determine precisely which waiter needs to wake up.
- A shared predicate may be true for multiple threads.

Broadcast can cause a **thundering herd**: many threads wake up together, contend for the mutex, and most go back to sleep because the condition is no longer true.

### 6.3. Use Separate Condition Variables for Distinct Predicates

If the same condition variable holds multiple waiter types with different predicates, `signal` might wake a waiter unable to progress while an eligible waiter stays asleep.

For example, a bounded queue typically uses two condition variables:

- `not_empty`: consumers wait for items.
- `not_full`: producers wait for space.

Splitting conditions targets signals to the right group. If only one shared condition is used with `signal`, one must prove every wakeable waiter has a chance to progress; otherwise, use `broadcast` or redesign.

## 7. Mesa Semantics and Hoare Semantics

### 7.1. Hoare-Style Monitors

In **Hoare-style** semantics, when a thread calls `signal` on a condition, execution control inside the monitor transfers immediately to the woken waiter. The signaler temporarily yields control to the waiter; afterward, the signaler can continue according to monitor rules.

With this immediate handoff model, the waiter can rely on the condition the signaler just established at handoff time, provided the monitor and protocol are properly designed.

### 7.2. Mesa-Style Monitors

In **Mesa-style** semantics, `signal` merely makes the waiter runnable. The signaler continues holding the monitor until it exits the monitor or releases the lock. The woken waiter must contend to reacquire the lock; meanwhile, the state may change further.

~~~text
Mesa-style:

Signaler:
  lock monitor
  update state
  signal(condition)
  continue running in monitor
  unlock monitor

Waiter:
  woken up
  wait to reacquire monitor lock
  acquire lock
  recheck predicate
~~~

POSIX condition variables and Java intrinsic monitors are typically used in Mesa style: `signal`/`notify` does not immediately hand over the mutex. Therefore, the `while` pattern is mandatory in practice.

### 7.3. Do Not Assume `notify` Transfers the Lock

In Java, calling `notify()` or `notifyAll()` does not make the calling thread release the intrinsic lock at the `notify` statement. The woken thread can only continue after the calling thread exits the `synchronized` block/method and it reacquires the monitor lock.

Similarly, `pthread_cond_signal` does not unlock the held mutex. The woken waiter must reacquire the mutex before `pthread_cond_wait` returns.

## 8. POSIX Example: Producer-Consumer with a Bounded Buffer

### 8.1. The Problem

A queue has a fixed capacity `CAPACITY`. Producers generate numbers and insert them into the queue; consumers retrieve numbers to process.

Two conditions to protect:

- Producers only insert when `count < CAPACITY`.
- Consumers only retrieve when `count > 0`.

We use:

- One mutex protecting `buffer`, `head`, `tail`, `count`, and `done`.
- `not_full` for producers to wait when the queue is full.
- `not_empty` for consumers to wait when the queue is empty or wake up on data/shutdown.

### 8.2. Complete C Code

~~~c
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

#define CAPACITY 4
#define ITEMS 10

static int buffer[CAPACITY];
static int head = 0;
static int tail = 0;
static int count = 0;
static int done = 0;

static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t not_empty = PTHREAD_COND_INITIALIZER;
static pthread_cond_t not_full = PTHREAD_COND_INITIALIZER;

#define CHECK_PTHREAD(call) do {                    \
    int rc = (call);                                \
    if (rc != 0) {                                  \
        fprintf(stderr, #call " failed: %d\n", rc); \
        exit(EXIT_FAILURE);                        \
    }                                               \
} while (0)

static void *producer(void *arg) {
    (void)arg;

    for (int value = 1; value <= ITEMS; ++value) {
        CHECK_PTHREAD(pthread_mutex_lock(&mutex));

        while (count == CAPACITY) {
            CHECK_PTHREAD(pthread_cond_wait(&not_full, &mutex));
        }

        buffer[tail] = value;
        tail = (tail + 1) % CAPACITY;
        ++count;
        int current_count = count;

        CHECK_PTHREAD(pthread_cond_signal(&not_empty));
        CHECK_PTHREAD(pthread_mutex_unlock(&mutex));
        printf("produced %d (count=%d)\n", value, current_count);
    }

    CHECK_PTHREAD(pthread_mutex_lock(&mutex));
    done = 1;
    CHECK_PTHREAD(pthread_cond_broadcast(&not_empty));
    CHECK_PTHREAD(pthread_mutex_unlock(&mutex));

    return NULL;
}

static void *consumer(void *arg) {
    (void)arg;

    for (;;) {
        CHECK_PTHREAD(pthread_mutex_lock(&mutex));

        while (count == 0 && !done) {
            CHECK_PTHREAD(pthread_cond_wait(&not_empty, &mutex));
        }

        if (count == 0 && done) {
            CHECK_PTHREAD(pthread_mutex_unlock(&mutex));
            break;
        }

        int value = buffer[head];
        head = (head + 1) % CAPACITY;
        --count;
        int current_count = count;

        CHECK_PTHREAD(pthread_cond_signal(&not_full));
        CHECK_PTHREAD(pthread_mutex_unlock(&mutex));
        printf("consumed %d (count=%d)\n", value, current_count);
    }

    return NULL;
}

int main(void) {
    pthread_t producer_thread;
    pthread_t consumer_thread;

    CHECK_PTHREAD(pthread_create(
        &consumer_thread, NULL, consumer, NULL));
    CHECK_PTHREAD(pthread_create(
        &producer_thread, NULL, producer, NULL));

    CHECK_PTHREAD(pthread_join(producer_thread, NULL));
    CHECK_PTHREAD(pthread_join(consumer_thread, NULL));

    CHECK_PTHREAD(pthread_cond_destroy(&not_empty));
    CHECK_PTHREAD(pthread_cond_destroy(&not_full));
    CHECK_PTHREAD(pthread_mutex_destroy(&mutex));

    return 0;
}
~~~

Compile on Linux:

~~~sh
gcc -std=c11 -Wall -Wextra -O2 -pthread bounded_buffer.c -o bounded_buffer
./bounded_buffer
~~~

The order of produced/consumed lines can vary between runs because the scheduler decides when the two threads execute. However, every value inserted by the producer must be retrieved by the consumer exactly once in this example.

### 8.3. Why Does the Example Use `while`?

Producer:

~~~c
while (count == CAPACITY) {
    pthread_cond_wait(&not_full, &mutex);
}
~~~

Even when a producer is woken up, another producer might have acquired the mutex first and filled the buffer. Therefore, the producer must recheck `count < CAPACITY`.

Consumer:

~~~c
while (count == 0 && !done) {
    pthread_cond_wait(&not_empty, &mutex);
}
~~~

The consumer may only take an element when `count > 0`. If the producer finishes and sets `done`, `broadcast` wakes the consumer so it exits once the queue is empty. If data remains, the consumer still drains all remaining items before exiting.

### 8.4. Why Are State Updates and Signaling Under the Mutex?

In the example, the producer updates `buffer` and `count` while holding the mutex, then signals before unlocking. The consumer only observes these fields while holding the same mutex.

This guarantees:

- No two threads concurrently modify the ring buffer structure.
- The predicate and data are observed consistently.
- There is no gap between checking the predicate and registering the wait.
- The consumer does not read an element before the producer finishes updating it.

POSIX permits signaling a condition variable inside or outside the mutex depending on the protocol, yet predicate updates must be properly synchronized. Holding the mutex while updating and signaling generally makes control flow easier to inspect.

## 9. Monitors in Java

### 9.1. `synchronized` Is a Monitor Lock

Every Java object has an intrinsic monitor. A `synchronized(object)` block or `synchronized` method acquires the object's monitor lock. Only one thread can hold the same intrinsic monitor at a time.

The `wait`, `notify`, and `notifyAll` methods belong to `Object` and must be called while the thread owns the corresponding monitor.

### 9.2. Simple Bounded Buffer Example

~~~java
import java.util.ArrayDeque;
import java.util.Queue;

final class BoundedBuffer<T> {
    private final Queue<T> queue = new ArrayDeque<>();
    private final int capacity;

    BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.capacity = capacity;
    }

    public synchronized void put(T item) throws InterruptedException {
        while (queue.size() == capacity) {
            wait();
        }

        queue.add(item);
        notifyAll();
    }

    public synchronized T take() throws InterruptedException {
        while (queue.isEmpty()) {
            wait();
        }

        T item = queue.remove();
        notifyAll();
        return item;
    }
}
~~~

- `synchronized` protects `queue` and `capacity`.
- `wait` releases the intrinsic monitor lock when the thread sleeps.
- Upon wakeup, the thread must reacquire the monitor lock before `wait` returns.
- `notifyAll` wakes threads waiting on the same monitor; each thread must wait to acquire the lock and recheck the predicate.
- `while` handles spurious wakeups and resource contention.

The example uses a single monitor and `notifyAll` for simplicity. For systems needing high throughput, `java.util.concurrent` provides implemented and tested structures such as `ArrayBlockingQueue`, `BlockingQueue`, and synchronization primitives.

### 9.3. `notify` and `notifyAll`

- `notify()` wakes an arbitrary single waiter on the monitor.
- `notifyAll()` wakes all waiters on the monitor.

If one monitor has multiple waiter types with different predicates, `notify()` might wake the wrong thread type. For instance, producers and consumers wait on the same object; `notify` might pick another producer waiting for buffer space while a consumer needs data. If the chosen waiter cannot progress and no subsequent signal arrives, the system can stall.

Using separate conditions like `Condition notFull` and `Condition notEmpty` in `ReentrantLock`, or using `notifyAll` when appropriate, avoids this problem. `notifyAll` can wake many threads unnecessarily, so correctness and overhead must be balanced.

## 10. Timeouts and Time-Limited Waiting

### 10.1. Timed Wait

Some systems allow a thread to wait until a predicate becomes true or a timeout expires:

- POSIX: `pthread_cond_timedwait`.
- Java: `Object.wait(timeout)` or `Condition.await(timeout, unit)`.

Timed waits are useful when an application needs to bound response times, perform periodic checks, or cancel requests past a deadline.

### 10.2. Timeouts Do Not Replace Predicates

When a timed wait returns due to timeout, the state may have just changed. The thread must still acquire the mutex and check the predicate. Never infer solely from a timeout that the condition is definitely false or the resource is definitely unavailable.

In POSIX, `pthread_cond_timedwait` uses an absolute timestamp according to the clock configured on the condition variable; the mutex is reacquired when the function returns, including on timeout. Code must check both the return code and the predicate according to protocol.

### 10.3. Use a Monotonic Clock for Timeouts

If the deadline represents a wait duration, the system wall clock can be adjusted by time synchronization or administrators. A monotonic clock is better suited for measuring wait durations because it does not jump backward on civil clock adjustments.

POSIX allows configuring the clock for a condition variable using `pthread_condattr_setclock` on supported systems. APIs and support depend on the platform.

## 11. Shutdown and Canceling Waiting Threads

A worker system needs a way to signal that no new work will arrive. A shutdown flag is part of the predicate:

~~~c
while (queue_empty() && !shutdown_requested) {
    pthread_cond_wait(&work_available, &mutex);
}

if (queue_empty() && shutdown_requested) {
    /* exit worker */
}
~~~

The coordinating thread must:

1. Acquire the mutex.
2. Update `shutdown_requested`.
3. Signal or broadcast the appropriate condition.
4. Release the mutex.
5. Join the workers to wait for them to finish.

If you set the shutdown flag without waking sleeping workers, workers may never recheck the flag. Conversely, if you broadcast without updating state under the mutex, waiters may wake up, still see the old predicate, and go back to sleep.

Asynchronously canceling a thread while it holds a mutex can leave the lock permanently unreleased. Prefer cooperative cancellation: update state, wake waiters, let threads exit cleanly at a safe point, and then join.

## 12. Memory Visibility and the `happens-before` Relation

A mutex does more than prevent two threads from modifying data simultaneously. Unlock and lock operations also create a synchronization relation so updates made before unlock are observed by the thread acquiring the same mutex after lock under the platform's memory model.

With condition variables, wakeup signals do not replace data synchronization. The predicate and shared state must still be protected by a mutex or properly designed atomic memory ordering.

Avoid:

- Writing a `ready` flag unsynchronized and merely signaling the condition.
- Reading the queue outside the mutex because "a notify was received".
- Using `volatile` as a replacement for mutexes/atomics in C/C++ multithreaded programs.
- Assuming CPU cache coherence automatically creates synchronization ordering not guaranteed by the language.

The easiest approach to verify is keeping the predicate and related data under the same mutex, updating state before signaling, and always rechecking the predicate after `wait`.

## 13. How Do Monitors, Semaphores, and Events Differ?

| Primitive | State represented | Commonly used for |
| --- | --- | --- |
| **Mutex** | Lock ownership | Protecting shared data regions |
| **Condition variable** | Stores no predicate; has waiter queue | Sleeping until state may have changed |
| **Monitor** | Data + operations + mutual exclusion + conditions | Encapsulating synchronization protocol for an object |
| **Semaphore** | Token counter | Limiting resource counts or signaling work unit counts |
| **Event** | Event flag or state per API | Signaling an event occurred; sticky/reset semantics depend on type |
| **Barrier** | Number of threads needed at sync point | Waiting for a group of threads to reach a phase together |

Semaphores have a counter: when there is no waiter, a `post` can increment the token count for a future waiter to receive. Condition variables do not work that way; signaling without waiters is typically not saved. Thus, you cannot substitute a condition variable for a semaphore or vice versa without examining the state protocol.

## 14. Deadlocks and Bugs When Using Monitors

### 14.1. Forgetting to Release the Lock

If a thread exits a function while still holding a mutex, other threads may wait forever. Use cleanup constructs, RAII in C++, or `try`/`finally`/`synchronized` in Java to ensure the lock is properly released.

### 14.2. Waiting on a Condition Without Holding the Mutex

POSIX requires the mutex passed to `pthread_cond_wait` to be locked by the calling thread. Java requires the thread to own the intrinsic monitor before calling `wait`/`notify`. Violations can cause errors or exceptions.

### 14.3. Signaling Without Updating the Predicate

Signaling does not automatically make a predicate true. If a waiter wakes up, checks state, and finds the condition still false, it must keep waiting. Clearly define which state changes and who has authority to update it.

### 14.4. Nested Locking in the Wrong Order

If Monitor A calls Monitor B while another thread holds B and calls A, a wait cycle and deadlock can form. Establish a global lock order or avoid calling external code while holding a monitor.

### 14.5. Calling Slow Functions Inside a Monitor

I/O, network calls, or long processing inside a monitor blocks other threads from entering protected operations. Keep critical sections short; if needed, take a state snapshot and process outside the lock when safe.

## 15. Process for Designing Safe Condition Waits

When building a monitor, check step by step:

1. Identify shared state and invariants that must always hold.
2. Write exact predicates for each wait operation.
3. Choose the mutex protecting the predicate and related data.
4. Choose separate condition variables for distinct waiter groups if needed.
5. Upon entering the operation, lock the mutex and check the predicate in a `while` loop.
6. If the predicate is false, call `wait` to atomically release the lock and sleep.
7. When `wait` returns, recheck the predicate.
8. Update shared state under the mutex.
9. Signal one waiter if only one unit of resource/work became available; broadcast when multiple waiters need to wake or during shutdown.
10. Release the mutex on all exit paths.
11. Check timeouts, interruption, cancellation, and shutdown.
12. Test with multiple producers/consumers, contending loads, and data-race detection tools.

### 15.1. Checklist for Each Condition Variable

| Question | What to confirm |
| --- | --- |
| What is the predicate? | State expression permitting continuation |
| Who updates the predicate? | All updates obey the same mutex or clear atomic protocol |
| Is `wait` inside a `while`? | Yes, rechecked after every wakeup |
| Which mutex does `wait` use? | The mutex protecting the predicate |
| When to signal? | After updating state that may make the predicate true |
| Signal or broadcast? | Matches waiter count and predicate type |
| Does shutdown wake waiters? | Yes, shutdown flag updated and broadcast |
| How are timeouts handled? | Check return code and predicate after reacquiring mutex |
| Is a lock held during slow calls? | Avoid if unnecessary |
| Does any exit path forget to unlock? | Check all branches and error paths |

## 16. Self-Check Exercises

### Exercise 1: Monitor and Mutex

A mutex only allows one thread to hold the lock at a time. Why does a monitor also need condition variables?

**Hint:** The mutex protects exclusive access; the condition variable lets a thread sleep when the predicate is false and wake up when the state may have changed.

### Exercise 2: `while` or `if`?

A consumer calls `pthread_cond_wait` because the queue is empty. After waking up, the queue is still empty. Give two possible causes.

**Hint:** Spurious wakeup; or another waiter took the element first. Hence `while` is needed to recheck the predicate.

### Exercise 3: Lost Wakeup

A consumer checks that the queue is empty without locking the mutex. The producer adds an item and signals before the consumer calls `wait`. What can happen?

**Hint:** The consumer misses the signal and sleeps even though the queue already has an item. Predicate checking and waiting must be coordinated with the same mutex and an atomic lock-release/wait-registration operation.

### Exercise 4: Signal Does Not Store Tokens

A producer signals a condition variable when no consumer is waiting. Does a consumer arriving later receive the old signal?

**Hint:** No. The consumer must check the predicate; if the queue already has an item, take it directly; otherwise, wait.

### Exercise 5: Signal or Broadcast?

A system sets `shutdown = true`; all workers waiting on a condition variable must wake up to exit. Which operation should be used?

**Hint:** Broadcast/`notifyAll` to wake all waiters, after updating the shutdown flag under the mutex.

### Exercise 6: Mesa Semantics

In Java, a thread calls `notify` and continues running inside the `synchronized` block. Can the woken waiter immediately access the state?

**Hint:** No. The waiter must wait for the notifier to exit the monitor and for the waiter to reacquire the lock. Meanwhile, the state may change, so use `while`.

### Exercise 7: Two Condition Variables

In a bounded buffer, why should there be separate `not_empty` and `not_full` conditions?

**Hint:** Consumers and producers have different predicates. Separating conditions lets you signal the right waiter group, avoiding waking the wrong thread type.

### Exercise 8: Timeout

`pthread_cond_timedwait` returns `ETIMEDOUT`. Can you conclude the predicate is definitely false?

**Hint:** No. The state may have changed around the timeout moment. The mutex has been reacquired; check the predicate and handle the return code.

### Exercise 9: Shutdown

A worker is sleeping in a `while` loop while the queue is empty. Main sets the shutdown flag without signaling/broadcasting. Why might the worker never terminate?

**Hint:** The worker does not wake up to check the flag. Main must update the state under the mutex and then broadcast the appropriate condition.

### Exercise 10: Distinguishing Semaphores and Condition Variables

A semaphore gets value 1 when a producer posts even if no consumer is waiting. A condition variable is signaled when no waiter exists. Are the two cases the same?

**Hint:** No. Semaphores keep tokens in a counter; condition variables do not store signals for future waiters. Predicates must be stored in separate shared state.

## 17. Core Terminology

| Term | Meaning |
| --- | --- |
| **Monitor** | Abstraction encapsulating shared state, operations, and mutual exclusion |
| **Mutex** | Lock protecting shared data regions |
| **Condition variable** | Mechanism to sleep/wake when state may have changed |
| **Predicate** | Boolean condition determining when an operation is allowed to proceed |
| **Wait set** | Set of threads waiting on a condition |
| **Entry queue** | Threads waiting for permission to enter a monitor |
| **Spurious wakeup** | Thread waking up even though the predicate has not become true |
| **Lost wakeup** | Missed signal due to a race between state checking and wait registration |
| **Signal** | Wakes one waiter if present |
| **Broadcast** | Wakes all current waiters |
| **Mesa semantics** | Signal makes waiter runnable; waiter must reacquire lock and recheck predicate |
| **Hoare semantics** | Signal transfers monitor control directly to waiter in a theoretical model |
| **Bounded buffer** | Queue with a finite capacity |
| **Producer-consumer** | Pattern with data-producing threads and data-consuming threads |
| **Timed wait** | Waiting with a time limit |
| **Happens-before** | Synchronization ordering relation ensuring update visibility between threads |
| **Thundering herd** | Many waiters waking together while most cannot progress |
| **Priority inversion** | High-priority thread indirectly delayed by a low-priority thread holding a resource |

Monitors encapsulate data and synchronization rules into a verifiable abstraction. Mutexes protect shared state; condition variables let threads wait; predicates determine when operations may proceed. Because signals do not store tokens and waiters can wake spuriously or lose the chance to claim a resource, **always wait in a `while` loop whenever the predicate is false, under the same mutex protecting the predicate**. When this rule is applied properly, producer-consumer queues, worker pools, and many other synchronization protocols avoid lost wakeups, invalid state accesses, and a class of hard-to-reproduce race bugs.
