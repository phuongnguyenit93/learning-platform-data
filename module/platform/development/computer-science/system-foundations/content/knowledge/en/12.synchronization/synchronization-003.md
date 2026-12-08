# Mutexes, Spinlocks, and Choosing Between Busy Waiting and Sleeping

When multiple threads concurrently access a shared variable, queue, or data structure, their execution order can interleave unpredictably. If two threads concurrently update a counter without synchronization, one update can overwrite the result of the other. If one thread reads a data structure while another thread is modifying it, it may observe an incomplete state.

A **lock** is a synchronization mechanism that restricts concurrent access to a protected data region or code segment. Two common types of locks are **mutexes** and **spinlocks**. A mutex typically makes a thread that fails to acquire the lock wait by yielding the CPU; a spinlock typically keeps the thread checking the lock repeatedly in a loop. These two waiting strategies have different costs and use cases.

Choosing the right lock requires understanding lock hold times, contention levels, core counts, preemption behavior, and execution context. A spinlock can be suitable when the critical section is extremely short and the lock-holding thread is running on another core. A mutex is usually more suitable when wait times may be long, when the critical section may block on I/O, or when the system needs to let other threads use the CPU.

## 1. Why Are Locks Needed?

### Shared Data and Critical Sections

**Shared data** is data that can be accessed by multiple threads or processes. An operation that must be executed as a unit without interleaving in a way that corrupts state is commonly called a **critical section**.

For example, suppose two threads concurrently increment the variable **counter**:

~~~text
counter = 10

Thread A: read counter -> 10
Thread B: read counter -> 10
Thread A: compute 10 + 1 -> 11
Thread B: compute 10 + 1 -> 11
Thread A: write counter = 11
Thread B: write counter = 11
~~~

The final result is 11 despite two increments. One update was lost. This is a **race condition**: the outcome depends on how operations from multiple threads interleave.

In source code, incrementing a counter looks like a simple operation, but during execution it may consist of reading the value, computing the new value, and writing it back. Without an appropriate synchronization mechanism, multiple threads can interleave these steps.

### Invariants That Must Be Protected

A data structure typically has conditions that must always hold true, called **invariants**. For example:

- The number of elements in a queue lies between 0 and maximum capacity.
- The head and tail pointers of a linked list always reference a valid structure.
- The total amount across two accounts modified in a transaction must be updated consistently.
- An entry in a lookup table is only considered complete after all related fields have been updated.

If one thread observes or modifies data while another thread is updating it, the invariant may be violated temporarily or permanently. Locks create a window during which only the lock-owning thread executes the protected operations.

### Goals of Synchronization

A good synchronization design typically needs to satisfy:

1. **Mutual exclusion:** prevent multiple threads from simultaneously entering the critical section requiring exclusion.
2. **Correctness:** data and invariants remain valid under all permitted interleavings.
3. **Progress:** if the lock is free and threads need it, the system can allow a thread to proceed.
4. **Reasonable bounded waiting:** avoid starving a thread indefinitely in environments requiring fairness guarantees.

Not all locks guarantee strict fairness. A specific mutex or spinlock may use different wakeup and grant policies; read the API contract rather than assuming the longest-waiting thread always runs first.

## 2. What Is a Mutex?

A **mutex** (*mutual exclusion lock*) is a mutually exclusive lock. At any time, one thread owns the mutex; other threads wanting to acquire the lock must wait until the mutex is unlocked. The owning thread executes the critical section and then unlocks it so another thread can proceed.

A mutex typically has conceptual states:

- **Unlocked:** no thread owns it.
- **Locked:** one thread owns the lock.
- **Contended:** at least one other thread is waiting for the lock.

A typical mutex has an ownership rule: the thread that locked it must be the thread that unlocks it. Another thread arbitrarily unlocking the mutex may violate the API contract or cause undefined behavior, depending on the library.

### Usage Sequence

~~~mermaid
flowchart TD
    A["Thread calls lock()"] --> B{"Is mutex free?"}
    B -->|Yes| C["Acquire ownership"]
    B -->|No| D["Put thread into waiting state"]
    D --> E["Another thread calls unlock()"]
    E --> F["Wake up / allow a waiting thread to retry"]
    F --> C
    C --> G["Execute critical section"]
    G --> H["unlock()"]
    H --> I["Mutex returns to free state or hands chance to waiting thread"]
~~~

A thread that fails to acquire a mutex is typically placed in a wait queue. The operating system may transition the thread to a sleeping (*blocked*) state so the scheduler can run other threads. When the lock is released, one or more waiting threads may be woken up to contend for or receive the lock depending on the implementation.

Waking up does not mean the thread will run immediately. The thread must wait for the scheduler to allocate CPU time, and upon resuming, it may have to check the lock again because another thread acquired the lock first.

### Example Using a Mutex in C++

~~~cpp
#include <mutex>

std::mutex counter_mutex;
long counter = 0;

void increment() {
    std::lock_guard<std::mutex> guard(counter_mutex);
    ++counter;
}
~~~

**std::lock_guard** acquires the mutex upon construction and automatically unlocks it when the object is destroyed at the end of the scope. Scope-based management reduces the risk of forgetting to unlock when a function returns early or throws an exception.

If locking across multiple steps or unlocking before the end of a scope is needed, **std::unique_lock** or an equivalent API can be used. Regardless of the API used, all exit paths from the critical section must ensure the lock is properly released.

### Characteristics of a Mutex

- Waiting threads can sleep, yielding the CPU to other work.
- Suitable for critical sections whose hold time is uncertain or potentially relatively long.
- Usable in standard multithreaded applications; valid APIs and contexts depend on the environment.
- Incurs lock/unlock overhead and may incur thread state transition, wakeup, and scheduling costs under contention.
- Some implementations use user-space optimizations when uncontended; only under contention do they call into the kernel to wait. Thus, not every mutex lock operation results in a system call or context switch.

## 3. What Is a Spinlock?

A **spinlock** is a lock where a waiting thread keeps looping and checking the lock state until it acquires the lock or decides to stop waiting. This waiting method is called **busy waiting**. A thread that fails to acquire the lock continues consuming CPU time while checking.

Spinlocks typically rely on **atomic operations** such as test-and-set or compare-and-swap. Atomic operations ensure that checking and modifying the lock state happen as an operation that no other thread can interleave with in the middle.

### High-Level Operation

~~~mermaid
flowchart TD
    A["Thread calls lock()"] --> B["Attempt atomic operation"]
    B --> C{"Lock acquired?"}
    C -->|No| D["Loop and check / busy wait"]
    D --> B
    C -->|Yes| E["Execute critical section"]
    E --> F["unlock() via atomic operation"]
    F --> G["Other threads can acquire lock"]
~~~

A simple spinlock can be described in pseudocode:

~~~text
lock:
    while atomic_test_and_set(lock_word) == BUSY:
        continue

critical_section()

unlock:
    atomic_clear(lock_word)
~~~

**atomic_test_and_set** must be an atomic operation. If an ordinary boolean variable is used with separate read and write steps, two threads could both see the lock as free and both claim to have acquired it.

### Spinlock Example in C++

~~~cpp
#include <atomic>

class SpinLock {
    std::atomic_flag flag = ATOMIC_FLAG_INIT;

public:
    void lock() noexcept {
        while (flag.test_and_set(std::memory_order_acquire)) {
            // Continue busy waiting while the lock is held.
        }
    }

    void unlock() noexcept {
        flag.clear(std::memory_order_release);
    }
};
~~~

**memory_order_acquire** on lock acquisition and **memory_order_release** on unlock establish the synchronization relation required so operations inside the critical section are observed in the proper order across threads. Having an atomic flag without appropriate memory synchronization rules is not enough to protect ordinary data.

This is a minimal example illustrating the mechanism. A production spinlock may also need CPU pause/yield instructions, backoff, fairness analysis, debugging instrumentation, and rules regarding permitted execution contexts. One should not build custom locks for applications if the standard library or platform already provides an appropriate mechanism.

### Characteristics of a Spinlock

- Waiting threads do not sleep; they continue using the CPU to check the lock.
- If the lock hold time is very short and the owning thread runs on another core, a waiting thread can acquire the lock quickly without paying sleep and wakeup costs.
- If the lock is held for a long time, many spinning threads can waste CPU and increase memory/cache synchronization traffic.
- Spinlocks do not inherently guarantee fairness; one thread may repeatedly acquire the lock ahead of others.
- A thread holding a spinlock generally must not sleep-wait or perform blocking operations before unlocking, as doing so can force other threads to spin uselessly for a long time.

## 4. How Do Busy Waiting and Sleeping Differ?

This is the most important distinction when choosing between a spinlock and a mutex.

### Busy Waiting

The waiting thread continuously checks the condition:

~~~text
while (lock_is_busy) {
    // Check again immediately.
}
~~~

The thread remains in a schedulable state and consumes CPU cycles. If the lock is released within a few dozen or a few hundred cycles, the thread can acquire the lock very quickly. If it must wait for milliseconds, spinning can consume substantial CPU without accomplishing useful work.

### Sleeping (Blocking)

With a contended mutex, the thread typically registers as waiting and transitions to a blocked state. The scheduler can run another thread. When the lock is released, the synchronization mechanism wakes a waiting thread or makes it eligible to run again.

Sleeping reduces CPU consumption while waiting, but incurs costs:

- Updating wait state and queue structures.
- Possibly transitioning into the operating system kernel.
- Waking the thread and placing it onto the runnable queue.
- Waiting for the scheduler to allocate CPU time.
- Potentially incurring context switches and cache effects.

Sleeping is usually appropriate when the wait time exceeds the cost of state transitions and wakeups. However, some mutexes use **adaptive spinning**: the thread tries spinning briefly before sleeping, assuming the lock-holding thread may unlock soon. This is an implementation optimization; exact behavior depends on the operating system and library.

### Direct Comparison

| Criterion | Busy waiting / spinlock | Sleeping / mutex |
|---|---|---|
| Waiting method | Loops checking lock status. | Transitions thread to waiting state on contention. |
| CPU while waiting | Continues consuming CPU. | Can yield CPU to other threads. |
| Lock re-acquisition latency | Can be very low if lock is released promptly. | Adds wakeup and scheduling overhead. |
| Suitable wait duration | Very short and predictable. | Uncertain or potentially long. |
| Under high load | Many spinning threads can waste CPU and cause cache contention. | Incurs queue management and wakeup costs, but does not force waiting threads to burn CPU continuously. |
| Can critical section block? | Should not; usually forbidden by spinlock contract. | Yes, if API and context allow. |
| Typical context | Very short segments in kernel or low-level code on multicore systems. | Multithreaded applications, data regions with non-fixed protection times. |

### Example Choice by Wait Duration

Suppose a thread holds a lock for about 200 nanoseconds and another thread needs the lock:

- If the owning thread is running on another core and can unlock on time, short spinning may be cheaper than sleeping and waking up.
- If the owning thread is preempted, waiting on I/O, or holding the lock for 2 milliseconds, a spinlock causes the waiting thread to consume CPU for that entire duration. A mutex is usually more suitable.

There is no fixed time threshold applicable to every machine. Context-switch cost, core count, CPU speed, contention levels, and lock implementation all affect the outcome.

## 5. When Should You Use a Mutex?

A mutex is usually the default choice when shared data needs protection in an application. It is especially suitable when:

- The critical section has a non-fixed execution duration.
- The critical section might call other functions, allocate memory, or perform potentially blocking operations.
- Multiple threads may contend for the lock for a noticeable duration.
- Waiting threads should yield the CPU for other work.
- Integration with a condition variable is needed to wait for a data condition to change.

For example, a thread acquires a mutex to update a shared user list. If the update involves multiple steps and may need memory allocation, the lock hold time is no longer a fixed handful of machine instructions. A mutex lets other threads sleep instead of spinning for that entire time.

### A Mutex Does Not Make All Code Safe

A lock only protects operations where all involved threads obey the same rule. If one thread reads data outside the mutex while another modifies it inside the mutex, race conditions can still occur.

It is necessary to clearly specify:

- Which data is protected by the mutex?
- Which read and write operations must acquire the lock?
- Which functions can be called while holding the lock?
- Where is the lock acquired and released?
- Are there multiple mutexes and a lock acquisition order that must be followed?

A shared mutex should have a clear scope and lifetime. Do not destroy a mutex while other threads might still use or wait on it.

## 6. When Should You Use a Spinlock?

Spinlocks are appropriate under narrow conditions:

- The critical section is very short, with bounded operations and predictable hold time.
- The system has multiple cores so the lock-holding thread can continue running while others spin.
- Sleep and wakeup costs would exceed the expected wait time.
- The execution context does not permit sleeping, provided the specific spinlock API is designed for that context.

For example, in an operating system kernel, a short code path may update a data structure shared across CPUs. If that path is not allowed to sleep and consists of just a few simple operations, a spinlock may be appropriate.

### Spinlocks Are Not Always the "Faster" Lock

Spinlocks avoid sleep/wakeup overhead when wait times are very short. However, as contention rises, multiple CPUs may continuously write to or read the same cache line holding the lock variable. Cache coherence must coordinate ownership of that cache line across cores, increasing interconnect traffic and degrading performance.

When many threads spin, they not only consume CPU but can also slow down the lock-holding thread due to resource contention. Thus, a spinlock can worsen the very contention it attempts to resolve.

### Note on Single-Core Systems

On a single-core system, if a thread holding a spinlock is preempted and a waiting thread runs in a non-preemptible context, the waiting thread can spin while the owning thread has no chance to run and unlock. Therefore, kernel spinlocks typically pair with preemption disabling while the lock is held or use synchronization suited to the kernel configuration. In user-space programs, the scheduler can switch the CPU back to the owning thread after the waiting thread's time slice ends; however, spinning still wastes CPU time and increases latency.

On multicore systems, spinlocks can still cause issues if the lock-holding thread is preempted, interrupted, or does not receive CPU time quickly enough. A high core count does not automatically make every spinlock efficient.

## 7. Locks in the OS Kernel and Interrupt Contexts

Operating system kernels have special execution contexts such as process context, softirqs, hard interrupts, or internal handlers. Not every synchronization mechanism is permitted in every context.

A mutex can sleep-wait, so it is typically disallowed in non-sleepable contexts such as hard interrupt handlers. If such a context needs short-term data protection, the kernel may provide a spinlock or another suitable mechanism.

### Spinlocks and Preemption

In some kernels, holding a spinlock prevents the current thread from being preempted until unlock. This prevents a scenario where the lock holder is paused and another thread on the same CPU spins waiting for it. Details depend on the kernel and API.

### Spinlocks and Interrupts

If an interrupt handler on the same CPU can access data protected by a spinlock held by normal code, interrupts must be disabled appropriately or an interrupt-safe lock variant must be used. Otherwise, the following situation can occur:

1. Normal code on the CPU acquires the spinlock.
2. An interrupt arrives on the same CPU.
3. The handler tries to acquire the same spinlock.
4. The handler spins waiting for normal code to unlock, but normal code cannot resume until the handler finishes.

This is an interrupt-context deadlock. APIs such as `spin_lock_irqsave` in some kernels both save the interrupt state and disable local interrupts when acquiring the lock, then restore the state upon unlocking. Do not automatically apply this API name or assumption to every operating system.

### Do Not Sleep While Holding a Spinlock

A thread holding a spinlock should not invoke operations that may sleep, wait for I/O, wait on a mutex, or perform prolonged work. If the thread sleeps while holding the lock, other CPUs may spin waiting until it wakes up; in some contexts, sleeping is strictly forbidden and can cause severe errors.

## 8. Memory Semantics: Acquire and Release

Synchronization does not only decide who enters the critical section. It must also ensure data read and write operations are observed in the proper order across CPU cores.

CPUs and compilers can reorder certain operations when doing so preserves single-threaded behavior. Without synchronization constraints, another thread may observe state in an unexpected order.

Two common concepts:

- **Acquire:** lock acquisition ensures reads/writes after acquiring the lock are not moved before the acquire operation under the memory model rules.
- **Release:** unlock ensures reads/writes before unlocking are published before the release operation under the memory model rules.

When one thread unlocks with release semantics and another thread acquires the same lock with acquire semantics, the protected updates become properly visible according to the synchronization relation.

In C++, standard mutexes provide memory synchronization according to the library contract. For custom locks built on atomics, the correct memory order must be chosen. Using **volatile** alone does not replace atomics or mutexes and does not guarantee mutual exclusion between threads.

## 9. Common Bugs When Using Locks

### Deadlock

**Deadlock** occurs when threads wait for each other in a cycle such that no thread can proceed. For example:

~~~text
Thread A: locks M1 -> waits for M2
Thread B: locks M2 -> waits for M1
~~~

If A holds M1 and B holds M2, both may wait indefinitely. One way to reduce this risk is enforcing a system-wide lock acquisition order: all threads must acquire M1 before M2. Other techniques include reducing the number of locks held simultaneously, avoiding uncontrolled callbacks while holding locks, and using deadlock detection tools.

### Forgetting to Unlock

If a thread leaves a critical section without unlocking the mutex, other threads may wait indefinitely. Using RAII in C++ or equivalent cleanup constructs helps release locks automatically on all valid exit paths.

With spinlocks, forgetting to unlock also causes waiting threads to spin continuously and consume CPU.

### Holding Locks Too Long

Long critical sections increase wait times for other threads. Computation independent of shared data should be performed outside the lock, acquiring the lock only for the protected read/write segment.

Do not hold a lock while waiting on the network, reading slow files, or calling another service if those steps can be separated. An external operation can take unbounded time and stall all threads needing the lock.

### Starvation and Lack of Fairness

**Starvation** occurs when a thread repeatedly fails to acquire a lock even though the system continues making progress. A simple spinlock typically does not guarantee FIFO order; a thread that just ran may re-acquire the lock ahead of a thread that has waited longer.

Some mutexes or locks provide fairer queuing, though specific policies depend on the implementation and may reduce throughput under certain workloads. Choose according to application needs: fairness, low latency, or throughput.

### Priority Inversion

**Priority inversion** occurs when a high-priority thread must wait for a lock held by a low-priority thread. If a medium-priority thread continuously occupies the CPU, the low-priority thread cannot run to unlock, leaving the high-priority thread blocked.

Some real-time systems support **priority inheritance**: temporarily raising the priority of the lock-holding thread so it can complete its critical section and release the lock. This mechanism depends on the mutex type and operating system.

### Recursive and Nested Locks

Ordinary mutexes do not allow the same thread to lock the same mutex again. Doing so can cause the thread to wait on itself. Some APIs provide recursive mutexes for necessary cases, but recursive locking can hide complex nested call designs and make lock hold times harder to control.

When multiple locks are needed, define clear ordering and scope. Do not use recursive mutexes as a blanket cure for deadlock.

## 10. Reducing Contention and Designing Critical Sections

Choosing the right lock type solves only part of the problem. Data design and synchronization scope also heavily impact performance.

- **Shrink critical sections:** hold locks only around operations that truly require atomicity.
- **Reduce hold time:** prepare data before locking; avoid I/O or slow function calls while locked.
- **Reduce sharing:** use thread-local data and aggregate results afterward if the problem allows.
- **Lock striping:** use multiple locks for independent parts of a data structure to reduce contention.
- **Use atomic operations:** for simple counters or flags, atomics can be more suitable than mutexes if the memory model and data requirements permit.
- **Read-heavy, write-light:** consider a read-write lock when many threads read concurrently and writes are rare, while evaluating overhead and writer starvation risk.
- **Avoid false sharing:** data belonging to different threads located on the same cache line can trigger unnecessary cache transfers even without sharing logical variables.

Lock-free or atomic approaches are not always faster than mutexes. Lock-free algorithms may require retry loops, repeated compare-and-swap operations, and complex memory allocation handling. Measure on representative workloads before switching.

## 11. Example: Protecting a Shared Queue

Suppose multiple threads produce and consume elements in a bounded-capacity queue. The queue has two pieces of state to protect: its elements and the current element count.

### Using a Mutex and Condition Variables

A common design uses a mutex to protect state and condition variables so threads sleep when the queue is empty or full:

~~~cpp
#include <cstddef>
#include <condition_variable>
#include <mutex>
#include <queue>

std::mutex m;
std::condition_variable not_empty;
std::condition_variable not_full;
std::queue<int> q;
const std::size_t capacity = 100;

void produce(int value) {
    std::unique_lock<std::mutex> lock(m);
    not_full.wait(lock, [] { return q.size() < capacity; });
    q.push(value);
    lock.unlock();
    not_empty.notify_one();
}

int consume() {
    std::unique_lock<std::mutex> lock(m);
    not_empty.wait(lock, [] { return !q.empty(); });
    int value = q.front();
    q.pop();
    lock.unlock();
    not_full.notify_one();
    return value;
}
~~~

This example focuses on the synchronization mechanism; a complete program needs error handling, thread shutdown, and lifetime management for shared objects.

A condition variable is not a lock. It lets a thread sleep until notified that a condition may have changed. When calling wait, the thread releases the mutex and enters the waiting state coordinated by the condition variable; before wait returns, the thread reacquires the mutex. The predicate overload is equivalent to checking the condition in a loop: as long as the condition is false, keep waiting. This is necessary because of possible **spurious wakeups** (waking up even though the desired condition is not true) or another thread taking the item before the newly woken thread reacquires the mutex. Reading and updating condition state variables must be protected by the same mutex to avoid lost signals between checking and waiting; notification can happen after unlocking the mutex as shown in the example.

### Why Not Spin When the Queue Is Empty for Long?

If a consumer spins continuously checking whether the queue is empty, it consumes CPU even when no new items exist. When producers may take milliseconds to generate data, sleeping with a condition variable is usually much more efficient. Spinning is only justifiable when data is expected almost immediately and ultra-low latency is critical, after measurement and verification.

## 12. Process for Choosing a Mutex or Spinlock

The following questions can guide an initial choice:

| Question | If answer is "yes" | Direction to consider |
|---|---|---|
| Can the critical section perform I/O, sleep, or blocking calls? | Yes | Use a mutex or suitable sleeping mechanism; do not hold a spinlock across it. |
| Is lock hold time long or unpredictable? | Yes | Prefer a mutex. |
| Do waiting threads need to yield CPU for other work? | Yes | A mutex is usually more suitable. |
| Is the critical section only a few operations, very short, and measured? | Yes | Can evaluate a spinlock if context permits. |
| Does the system have multiple cores where the lock holder can run alongside waiters? | Yes | A spinlock may be worth considering for very short waits. |
| Does the code run in a non-sleepable context? | Yes | Must use a synchronization mechanism allowed by the platform in that context; spinlock may be an option. |
| Is contention high or are many threads waiting? | Yes | Revisit data design, shrink critical sections, and measure both mutexes and alternatives. |

A useful rule of thumb: start with a mutex or high-level verifiable primitive. Only switch to a spinlock when metrics show sleep/wakeup overhead is a bottleneck and spinlock prerequisites are met. Do not optimize with a spinlock simply because its name sounds fast.

## 13. Measuring Lock Effectiveness

When an application is slow due to synchronization, overall CPU utilization may not reveal the full problem. Observe:

- **Lock wait time:** total time threads spend waiting for locks.
- **Hold time:** duration a thread holds a lock.
- **Contention rate:** frequency at which multiple threads contend simultaneously.
- **Waiter count:** number of threads waiting at a given time.
- **Context switches:** number of thread switches, especially on contended mutexes.
- **CPU time spent spinning:** CPU time consumed by waiting loops.
- **Throughput and tail latency:** completed work items and response times at p95/p99.

A spinlock might lower average latency at low load while sharply spiking CPU usage under high load. A mutex might slightly increase hot-path latency while improving overall throughput because waiting threads yield the CPU. Therefore, measure across multiple load levels and thread counts.

### Controlled Experiments

When comparing two lock types:

1. Use the same data structure and workload.
2. Test with one thread, a few threads, and more threads than cores.
3. Vary lock hold times from very short to longer durations.
4. Measure throughput, p50/p95/p99 latency, CPU usage, and lock wait time.
5. Repeat tests to reduce noise from background load and cache state.
6. Verify correctness by checking total update counts or data invariants.

Benchmarks do not represent every application. Results depend on CPU, OS, libraries, cache architecture, and data access patterns.

## 14. Common Misconceptions

- **Assuming mutexes always make system calls:** many implementations handle uncontended paths entirely in user space; only contended paths may require kernel assistance.
- **Assuming spinlocks are always faster than mutexes:** spinlocks only pay off for very short waits; long waits waste CPU and increase cache contention.
- **Assuming a sleeping thread runs immediately upon wakeup:** the thread only becomes runnable; it must still wait for the scheduler to allocate CPU time.
- **Assuming `volatile` suffices for synchronization:** `volatile` provides neither atomicity nor synchronization relations between threads.
- **Assuming locks protect data even if one thread skips locking:** all potentially conflicting access paths must follow the same protection rule.
- **Assuming you can sleep while holding a spinlock:** this is usually forbidden or stalls CPUs spinning on the lock.
- **Assuming condition variables store event state:** condition variables do not replace state variables; always check the predicate under a mutex.
- **Assuming fair locks always perform best:** fairness can reduce starvation but adds coordination overhead and can lower throughput.
- **Assuming adding more locks always reduces contention:** more locks increase complexity, deadlock risk, and lock-ordering management overhead.

## 15. Self-Check Comprehension

Try explaining the following scenarios:

1. Why can incrementing a counter cause a lost update when two threads run concurrently?
2. What does a mutex guarantee regarding ownership and waiting threads?
3. What atomic operation does a spinlock use to prevent two threads from acquiring the lock simultaneously?
4. Why can a spinlock be suitable when lock hold time is a few hundred nanoseconds, yet unsuitable when the lock holder waits on I/O?
5. How can a contended mutex put waiting threads to sleep? Why does waking up not mean running immediately?
6. Why should blocking operations not be called while holding a spinlock?
7. On a single CPU, what can happen if a spinlock holder is preempted and a waiting thread spins?
8. Distinguish between deadlock, starvation, and priority inversion.
9. Why must a condition variable recheck its predicate in a loop?
10. If CPU usage is high but throughput does not increase, which lock metrics should be measured?

If you can explain lock acquisition/release mechanics, distinguish busy waiting from sleeping, and connect the choice to lock hold times, contention levels, and execution context, you have grasped the foundations for using mutexes and spinlocks safely.

## Conclusion

Both mutexes and spinlocks provide mutual exclusion, but they organize waiting time differently. A mutex typically puts contending threads to sleep to yield the CPU; a spinlock keeps threads looping to check lock status. Sleeping incurs wakeup and scheduling overhead, while busy waiting consumes CPU while waiting.

Mutexes suit most shared data regions with uncertain or potentially long lock hold times. Spinlocks should only be considered for very short critical sections, in permitted contexts, and after benefits are measured. Regardless of lock choice, the design must protect data invariants, control lock acquisition order, avoid deadlocks, and measure contention. Understanding these mechanisms helps build more correct and efficient multithreaded programs and operating systems.
