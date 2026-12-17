# Java Threads, Operating System Threads, and the Execution Model

Java allows a program to perform multiple tasks concurrently through threads. One thread can receive requests, while another runs background processing, reads data, or performs computations. However, a `Thread` object in Java does not by itself explain the entire way a program is executed: the JVM must map or schedule threads onto operating system execution threads, and the operating system decides which thread runs on each CPU core.

Understanding the relationship between Java threads, OS threads, and scheduling mechanisms helps explain why an application can experience CPU contention, why a thread is in the `BLOCKED` or `WAITING` state, why a large number of threads consumes significant resources, and when to use platform threads, virtual threads, or thread pools.

This lesson belongs to the **Java Threads** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management. Learners practice reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain errors and optimize the runtime.

After this lesson, you will be able to:

- Distinguish between Java Thread, platform thread, virtual thread, and OS thread.
- Explain how HotSpot typically maps platform threads to native OS threads.
- Describe the roles of the JVM, OS scheduler, CPU cores, and context switches.
- Distinguish Java `Thread` states from operating system thread states.
- Explain the thread lifecycle, `start`, `run`, `join`, `sleep`, and `interrupt`.
- Understand basic happens-before relationships in the Java Memory Model.
- Distinguish between race conditions, visibility, and atomicity.
- Choose a thread pool or virtual threads based on the workload type.
- Read thread dumps and JFR to find contention, blocking, deadlocks, and abnormal thread growth.

## 1. A Thread Is an Independent Unit of Execution

A Java program runs inside a JVM process. Multiple threads can coexist within that process. Each thread has its own execution flow, including the position of the currently executing instruction, stack frames, local variables, and execution state.

Threads in the same process typically share:

- The heap containing Java objects.
- Class metadata and JVM runtime structures.
- Static objects and objects referenced by multiple threads.
- Process resources such as file descriptors or sockets according to how the application manages them.

Each thread has its own private state:

- A program counter or corresponding execution position.
- A Java stack and stack frames of currently executing methods.
- Thread state, interrupt status, and other runtime information.
- For platform threads, a native stack and native resources associated with the corresponding OS thread.

Sharing the heap allows threads to exchange data via object references. However, if multiple threads read and write the same data without proper synchronization, the program can encounter race conditions or visibility bugs.

### How do processes and threads differ?

| Concept | Process | Thread |
|---|---|---|
| Role | Process unit managed by the OS | Execution unit inside a process |
| Address space | Usually has its own private address space | Shares the process's address space |
| Memory | Has heap and process resources | Has its own stack and execution state |
| Data transfer | Usually requires IPC or sharing mechanisms | Can exchange data via shared objects |
| Creation/switching cost | Usually higher than threads in the same process | Usually lighter than a process, but still has cost |
| Failure | A process failure can affect the entire process | A failure in one thread can affect shared state |

A process can contain one or more threads. The JVM is a process; the `main` thread is just one of the threads in that process.

## 2. Java Threads and OS Threads

Java provides the `java.lang.Thread` API for applications to create, control, and observe threads. However, the Java API describes behavior and state at the language/runtime level. How threads are executed on the operating system is a detail of the JVM implementation.

### Platform threads in HotSpot

In modern HotSpot, a platform thread is typically mapped in a 1:1 model to a native OS thread:

~~~text
Java Application
     |
     v
java.lang.Thread
     |
     v
HotSpot runtime
     |
     v
Native OS thread
     |
     v
OS scheduler
     |
     v
CPU core
~~~

When an application creates a platform thread and calls `start()`, HotSpot asks the operating system to create the corresponding native thread. The OS scheduler decides when the native thread runs, is paused, or is resumed on a CPU.

Therefore, a platform thread is not synonymous with a CPU core. Multiple OS threads can compete on the same core; an OS thread can also run on different cores over time as decided by the scheduler.

### A Java thread is not always equivalent to an OS thread

Since Java 21, Java has virtual threads designed to allow a larger number of Java threads than OS threads. Virtual threads are scheduled by the JVM scheduler onto a set of carrier platform threads.

~~~text
Multiple virtual threads
   VT-A   VT-B   VT-C   VT-D
      \    |    /      /
       \   |   /      /
        JVM virtual-thread scheduler
                    |
          Carrier platform threads
               PT-1     PT-2
                 |        |
              OS thread OS thread
                 |        |
                CPU      CPU
~~~

A virtual thread does not need to hold a dedicated OS thread for its entire lifecycle. When a virtual thread performs a supported blocking operation, the JVM can unmount it from its carrier thread so the carrier can run another virtual thread. When the operation completes, the virtual thread can be remounted onto a suitable carrier.

### Thread mapping models

Three general models can be described:

| Model | Description | Characteristics |
|---|---|---|
| Many-to-one | Multiple user threads are scheduled on one kernel thread | Cannot utilize multiple cores in parallel if there is only one kernel thread; one blocking operation can block the entire group |
| One-to-one | Each user/platform thread corresponds to one kernel thread | Can run in parallel across multiple cores; creating many threads consumes OS resources |
| Many-to-many | Multiple user threads are multiplexed onto a pool of kernel threads | Decouples the number of logical threads from the number of kernel threads |

HotSpot platform threads commonly follow the one-to-one model. Java virtual threads are a multiplexing mechanism at the JVM layer, allowing many virtual threads to share a pool of carrier platform threads; they should not be equated with every detail of the traditional many-to-many model.

## 3. How Do the JVM, OS Scheduler, and CPU Execute Code?

A Java thread may be runnable, yet not necessarily running on a CPU. The JVM manages Java thread states and runtime mechanisms; the operating system manages native threads and CPU scheduling.

### Execution chain

~~~text
Java application
       |
       v
Java Thread / virtual thread
       |
       v
JVM runtime
       |
       v
Runnable platform/carrier thread
       |
       v
OS scheduler
       |
       v
CPU core executes native instructions
~~~

When a thread is selected by the OS scheduler, the CPU executes the thread's native instructions. Those instructions may come from:

- Machine code generated by the JIT compiler.
- The JVM interpreter.
- Native code inside the JVM or JNI/FFM libraries.
- Runtime routines handling synchronization, allocation, or resource management.

A thread can transition between Java and native code segments during a single execution.

### OS scheduler

The OS scheduler decides which thread gets a chance to use the CPU. Factors that can influence this include:

- Priority of the native thread.
- Number of available CPU cores.
- Runnable queue and scheduler policy.
- Affinity, container CPU quota, or cgroups.
- Threads waiting for I/O, locks, or events.
- Load from other processes on the machine.

Java's `Thread.setPriority()` is only an API-level hint/priority and may be mapped differently depending on the JVM and operating system. Priority should not be used as a mechanism to guarantee execution order or fairness.

### Context switch

A context switch occurs when the CPU stops executing one thread and switches to another thread. The OS must save the execution state of the current thread and restore the state of the next thread.

Context switching has costs:

- Saving and restoring registers/context.
- Switching scheduler state.
- Potentially reducing CPU cache effectiveness.
- Potentially adding latency due to cache misses or TLB effects.

More threads do not mean more useful work. If an application creates too many platform threads, the operating system may spend significant time managing and switching between them.

## 4. Parallelism and Concurrency

These two concepts are often used together, but they are not the same.

- **Concurrency:** multiple tasks can make progress over the same time period; they may interleave with one another.
- **Parallelism:** multiple tasks literally run at the same instant on multiple processing units.

For example, a single CPU core can alternate between running thread A and thread B. This is concurrency, because at any instant the core executes only one stream of machine instructions. On a multi-core machine, A and B can run in parallel.

~~~text
One core:
Time  --->

Thread A: [A][A]       [A]
Thread B:       [B][B]     [B]

Two cores:
Core 1:   [A][A][A][A]
Core 2:   [B][B][B][B]
~~~

Concurrency is useful for applications handling many requests, I/O, and tasks with waiting time. Parallelism is useful when there are multiple independent computations that can run simultaneously.

### CPU-bound and I/O-bound workloads

| Workload type | Characteristics | Typically suitable strategy |
|---|---|---|
| CPU-bound | Uses CPU continuously for computation | Bounded number of workers close to available cores, benchmarked under load |
| I/O-bound | Frequently waits for network, disk, or database | High task concurrency; virtual threads can simplify the model |
| Mixed | Involves both computation and I/O waiting | Separate concurrency limits for I/O and CPU parts if needed |

Creating more threads does not make a single-threaded computation run faster. For CPU-bound workloads, having too many runnable threads usually increases CPU contention and context switches.

## 5. Creating and Starting a Java Thread

Basic example:

~~~java
Thread worker = new Thread(() -> {
    System.out.println("Working on " +
            Thread.currentThread().getName());
});

worker.setName("report-worker");
worker.start();
~~~

Calling `start()` asks the JVM to begin a new thread of execution. When the new thread runs, the JVM invokes the task's `run()` method.

### `start()` vs. `run()`

~~~java
Thread worker = new Thread(() -> {
    System.out.println(Thread.currentThread().getName());
});

worker.run();   // Calls run directly on the current thread.
worker.start(); // Starts a new execution thread.
~~~

If you call `run()` directly, no new thread is created. The code executes on the calling thread.

A `Thread` object can only be started once. Calling `start()` a second time throws `IllegalThreadStateException`.

### Using `Runnable` to separate task from thread

~~~java
Runnable task = () -> {
    processOrder();
};

Thread worker = new Thread(task);
worker.start();
~~~

`Runnable` describes the work to be executed; `Thread` describes a thread of execution. Separating the two concepts allows tasks to be submitted to a thread pool or executor instead of being tightly coupled to a specific thread.

### Using `Callable` when a result is needed

~~~java
Callable<Integer> task = () -> {
    return calculateTotal();
};
~~~

`Callable` can return a result and throw checked exceptions. It is typically used through `ExecutorService` and `Future` rather than manually creating `Thread` instances directly.

## 6. Thread Lifecycle and States in Java

`Thread.State` defines six states:

| State | Meaning |
|---|---|
| `NEW` | The Thread object has been created, but `start()` has not been called yet |
| `RUNNABLE` | The thread is executing or ready to be scheduled by the OS/JVM |
| `BLOCKED` | Waiting to acquire an intrinsic monitor lock |
| `WAITING` | Waiting indefinitely for another thread to perform an action |
| `TIMED_WAITING` | Waiting for a bounded period of time |
| `TERMINATED` | `run()` has finished or exited due to an uncaught exception |

~~~text
              new Thread()
                    |
                    v
                   NEW
                    |
                  start()
                    |
                    v
                 RUNNABLE
                /    |    \
               /     |     \
        monitor lock wait   timed wait
             |      |          |
             v      v          v
          BLOCKED WAITING TIMED_WAITING
             \      |          /
              \     |         /
               \    |        /
                back to RUNNABLE
                    |
               run() finishes
                    |
                    v
                TERMINATED
~~~

This is a simplified diagram of common state transitions. A thread can transition back and forth between `RUNNABLE` and waiting states many times before terminating.

### `RUNNABLE` does not mean currently running on a CPU

In the Java API, `RUNNABLE` includes both a thread currently running and a thread ready to run but waiting for a CPU. This is why reading `Thread.getState()` cannot determine whether a thread is actively consuming CPU.

The OS has its own states such as running, runnable, sleeping, or uninterruptible sleep. These OS states do not map one-to-one with Java's `Thread.State`.

### `BLOCKED`

`BLOCKED` typically means a thread is waiting to acquire an intrinsic monitor, for example when another thread holds the lock of a `synchronized` block or `synchronized` method.

~~~java
synchronized (sharedLock) {
    updateSharedState();
}
~~~

If one thread holds `sharedLock` and another thread enters a `synchronized` block on the same object, the second thread can enter the `BLOCKED` state.

### `WAITING` and `TIMED_WAITING`

`WAITING` can occur when a thread calls:

- `Object.wait()` without a timeout.
- `Thread.join()` without a timeout.
- `LockSupport.park()` in certain synchronization mechanisms.

`TIMED_WAITING` can occur when a thread calls:

- `Thread.sleep(duration)`.
- `Object.wait(timeout)`.
- `Thread.join(timeout)`.
- `LockSupport.parkNanos()` or `parkUntil()`.

`WAITING` does not necessarily mean waiting for a monitor lock. The thread may be waiting on a condition, a signal, or another thread's completion.

## 7. `sleep()`, `wait()`, `join()`, and `notify()`

These APIs can all pause a thread's progress for a period of time, but their semantics differ.

### `Thread.sleep()`

~~~java
Thread.sleep(500);
~~~

`sleep()` pauses the current thread for the requested duration (accuracy depends on the operating system and runtime). It does not release any monitor locks that the thread holds.

~~~java
synchronized (lock) {
    Thread.sleep(500); // Still holds the lock while sleeping.
}
~~~

Other threads needing that lock can still become `BLOCKED`.

### `Object.wait()`

`wait()` must be called while the thread owns the object's monitor. When `wait()` is called, the thread releases the monitor and enters a waiting state; when awakened, it must reacquire the monitor before continuing.

~~~java
synchronized (lock) {
    while (!condition) {
        lock.wait();
    }

    consumeData();
}
~~~

Use `while` to recheck the condition because spurious wakeups can occur or the condition may change before the thread reacquires the lock.

### `notify()` and `notifyAll()`

~~~java
synchronized (lock) {
    condition = true;
    lock.notifyAll();
}
~~~

`notify()` wakes up one thread waiting on the object's monitor condition; `notifyAll()` wakes up all threads waiting on that object. An awakened thread cannot continue immediately: it must compete to reacquire the monitor, and the thread calling `notify` continues holding the monitor until it exits the `synchronized` block.

In many producer-consumer designs, `notifyAll()` is easier to use correctly than `notify()` when there are multiple kinds of waiting conditions, though performance and condition structure should be considered.

### `Thread.join()`

~~~java
Thread worker = new Thread(() -> performTask());
worker.start();

worker.join();
System.out.println("Worker completed");
~~~

`join()` makes the calling thread wait until `worker` terminates. When `join()` returns normally, actions of `worker` before termination have a happens-before relationship with subsequent actions in the joining thread.

### Comparison

| API | Purpose | Releases held monitor? |
|---|---|---|
| `sleep()` | Pauses the thread for a duration | No |
| `wait()` | Waits for a condition on a monitor object | Yes, releases the monitor of the waited object |
| `join()` | Waits for another thread to terminate | Does not automatically release monitors |
| `notify()`/`notifyAll()` | Signals thread(s) waiting on a monitor | Does not release the monitor immediately |

Do not use `sleep()` to synchronize ordering between threads. A delay only alters timing probability and provides no guarantees about visibility or execution order.

## 8. Interrupt Is a Cooperative Request to Stop or Cancel Work

Java does not provide a safe mechanism to forcibly terminate an arbitrary running thread. `Thread.interrupt()` sends a signal requesting that the thread pay attention to cancellation or termination.

~~~java
Thread worker = new Thread(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        doOneUnitOfWork();
    }
});

worker.start();
worker.interrupt();
~~~

This is the cooperative cancellation model: the worker code actively checks its interrupt status and stops at an appropriate point.

### `InterruptedException`

Some blocking methods such as `sleep()`, `wait()`, and `join()` can throw `InterruptedException` when a thread is interrupted while waiting.

~~~java
try {
    Thread.sleep(10_000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

If you catch `InterruptedException` but cannot handle it further, you should usually restore the interrupt status via `Thread.currentThread().interrupt()` and then exit or propagate the signal to the caller. If you simply swallow the exception, upstream code may lose the cancellation signal.

### Interrupt does not kill a thread immediately

If a thread is executing a computational loop that never checks for interruption, calling `interrupt()` does not automatically stop that loop. Similarly, certain native blocking operations may react to interruption differently depending on the API.

Task design should include:

- Interrupt check points.
- Timeouts for I/O and locks where appropriate.
- Resource closing mechanisms to cancel blocking operations.
- A state cleanup procedure before termination.

## 9. Java Memory Model and Visibility Between Threads

Threads share the heap, but not every write by one thread is immediately observed by another thread in the way a programmer might expect. Compilers and CPUs can reorder operations while preserving single-threaded semantics. The Java Memory Model (JMM) defines relationships so concurrent programs have consistent behavior.

### Race condition example

~~~java
class Counter {
    int value = 0;

    void increment() {
        value++;
    }
}
~~~

If two threads call `increment()` on the same `Counter`, the result may be smaller than the expected number of calls.

The reason is that `value++` is not a single atomic operation. It consists of read, add, and write steps:

~~~text
Thread A: read value = 0
Thread B: read value = 0
Thread A: write value = 1
Thread B: write value = 1
~~~

After two increments, the value is still 1. This is a lost update, a form of race condition.

### Using `synchronized` to protect a critical section

~~~java
class Counter {
    private int value = 0;

    synchronized void increment() {
        value++;
    }

    synchronized int get() {
        return value;
    }
}
~~~

The same monitor protects both read and write operations. Only one thread can enter a `synchronized` method when it acquires the monitor; unlocking and subsequently locking the same monitor establishes a happens-before relationship.

### Using `AtomicInteger`

~~~java
import java.util.concurrent.atomic.AtomicInteger;

class Counter {
    private final AtomicInteger value = new AtomicInteger();

    void increment() {
        value.incrementAndGet();
    }

    int get() {
        return value.get();
    }
}
~~~

`AtomicInteger` provides atomic update operations for a single numeric value. When multiple fields must be updated as one consistent unit, an atomic for a single field cannot replace locks or immutable design.

### `volatile` for visibility and ordering

~~~java
class Service {
    private volatile boolean running = true;

    void stop() {
        running = false;
    }

    void runLoop() {
        while (running) {
            doWork();
        }
    }
}
~~~

`volatile` guarantees that reads and writes of that field have visibility and ordering semantics under the JMM. When one thread writes to a `volatile` field, a thread that subsequently reads that `volatile` field can observe the new value according to the happens-before rule.

However, `volatile` does not make compound operations like `count++` atomic. If multiple threads update the same counter, use `AtomicInteger` or a lock.

## 10. Important Happens-Before Relationships

Happens-before is an ordering relationship in the JMM that determines when actions performed by one thread are guaranteed to be visible to another thread.

Some commonly used rules:

| Relationship | Meaning |
|---|---|
| Program order | Within a single thread, an earlier action happens-before a later action in program order |
| Monitor unlock → subsequent lock | Unlocking a monitor happens-before every subsequent lock on that same monitor |
| Volatile write → subsequent volatile read | Writing to a volatile field happens-before every subsequent read of that same volatile field |
| `Thread.start()` | Actions before `start()` happen-before any actions in the started thread |
| Thread termination → successful `join()` | Actions in a thread before termination happen-before another thread returns from `join()` |
| Happens-before transitivity | If A happens-before B and B happens-before C, then A happens-before C |

### Example: publishing data before `start()`

~~~java
class Worker extends Thread {
    private final String message;

    Worker(String message) {
        this.message = message;
    }

    public void run() {
        System.out.println(message);
    }
}

Worker worker = new Worker("ready");
worker.start();
~~~

Initializing `message` before `start()` is guaranteed to be visible inside the new thread thanks to the `Thread.start()` happens-before relationship.

### Example: reading a result after `join()`

~~~java
class ResultWorker extends Thread {
    int result;

    public void run() {
        result = 42;
    }
}

ResultWorker worker = new ResultWorker();
worker.start();
worker.join();

System.out.println(worker.result); // 42
~~~

After `join()` succeeds, the joining thread sees the actions performed by `worker` before it terminated.

Happens-before does not require all operations to occur in exact physical wall-clock time as a single sequential trace. It defines what the program is guaranteed to observe.

## 11. Locks, Contention, and Deadlock

Locks protect shared data, but improper locking can cause threads to wait on each other or create deadlocks.

### Lock contention

Contention occurs when multiple threads simultaneously want to acquire a single lock or limited resource. Threads having to wait reduces throughput and increases latency.

~~~java
synchronized (accountLock) {
    updateBalance();
    writeAuditLog();
    callRemoteService();
}
~~~

If `writeAuditLog` or `callRemoteService` is slow, the lock is held for a long time. Other threads needing `accountLock` must wait even though updating the balance itself may be very brief.

Good design typically keeps critical sections short and avoids I/O or remote service calls while holding a lock.

### Deadlock

Deadlock occurs when threads wait for resources in a circular dependency and no thread can make progress.

Example:

~~~java
// Thread A
synchronized (lock1) {
    synchronized (lock2) {
        doWork();
    }
}

// Thread B
synchronized (lock2) {
    synchronized (lock1) {
        doOtherWork();
    }
}
~~~

If A holds `lock1` and waits for `lock2`, while B holds `lock2` and waits for `lock1`, the two threads can deadlock.

### How to reduce deadlock risk

- Define a consistent lock acquisition order.
- Avoid holding multiple locks when unnecessary.
- Keep critical sections short.
- Do not invoke external code while holding a lock if its behavior cannot be controlled.
- Use `tryLock` with a timeout when appropriate.
- Analyze thread dumps when deadlock is suspected.

The JVM can detect certain monitor-related deadlocks and display them in thread dumps. Deadlocks across multiple resource types or custom waiting logic can be harder to detect automatically.

## 12. Platform Thread Pools

Creating a new platform thread for every task can be resource-intensive when the number of tasks is large. A thread pool reuses a group of threads to execute tasks.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService executor = Executors.newFixedThreadPool(4);

try {
    executor.submit(() -> processRequest());
} finally {
    executor.shutdown();
}
~~~

A thread pool limits the number of platform threads and coordinates the task queue. However, the choice of queue and rejection policy also matters.

### Bounded queues and backpressure

A `ThreadPoolExecutor` can be configured to bound the thread count and queue capacity:

~~~java
import java.util.concurrent.*;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.CallerRunsPolicy()
);
~~~

In this example:

- Core pool has 4 threads.
- Maximum is 8 threads.
- Queue holds up to 200 tasks.
- When overloaded, `CallerRunsPolicy` asks the submitting thread to run the task if the executor has not shut down.

Bounding the queue prevents the system from accumulating tasks indefinitely. `CallerRunsPolicy` is a simple form of backpressure; real-world selection must weigh caller latency and request architecture.

### Managing the executor lifecycle

An executor must be shut down when no longer needed:

~~~java
executor.shutdown();

if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
~~~

`shutdown()` stops accepting new tasks while allowing already submitted tasks to continue running. `shutdownNow()` attempts to interrupt running tasks and returns unstarted tasks; it does not guarantee that every task stops immediately.

## 13. Virtual Threads in Modern Java

Virtual threads were introduced as a preview feature in JDK 19, continued in preview in JDK 20, and became a standard feature in JDK 21. They allow creating many Java threads at lower cost than platform threads for workloads with many waiting operations.

### Creating virtual threads

~~~java
Thread virtual = Thread.ofVirtual().start(() -> {
    handleRequest();
});
~~~

Or use an executor that creates one virtual thread per task:

~~~java
try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> future = executor.submit(() -> fetchData());
    System.out.println(future.get());
}
~~~

This executor is closed using try-with-resources; `close()` waits for submitted tasks to complete per the `ExecutorService` contract.

### Virtual threads and carrier threads

Virtual threads are mounted onto carrier platform threads by the JVM scheduler for execution. When a virtual thread encounters a blocking operation supported by the runtime, it can unmount and yield the carrier to another virtual thread.

This enables a large number of virtual threads to wait on I/O without requiring the same number of native OS threads.

### Which workloads suit virtual threads?

Suitable when:

- There are very many concurrent requests.
- Each request performs blocking I/O such as network or database calls.
- Sequential code is easier to read and maintain than callbacks or reactive chains.
- The application needs high concurrency where platform thread-per-request puts pressure on resources.

Virtual threads are not an automatic speedup for every program. For CPU-bound work, the number of concurrently executing virtual threads is still bounded by the number of carriers and CPU cores; spawning millions of parallel computations does not give the CPU extra processing power.

### Do not pool virtual threads like platform threads

A common principle is to create a virtual thread per task rather than pooling a fixed group of virtual threads. If you need to limit the number of requests to a database or external service, limit that resource using a semaphore, connection pool, or admission control rather than using a thread pool to limit virtual threads.

### Pinning and JDK versions

Virtual threads can sometimes become pinned to a carrier, preventing the carrier from being released while the virtual thread blocks. Causes and frequency of pinning depend on the JDK version and the type of operation.

- In JDK 21–23, blocking inside certain `synchronized` regions can pin a virtual thread to its carrier.
- Starting in JDK 24, JEP 491 changes monitor management to eliminate most cases of pinning caused by `synchronized`.
- Native or foreign code operations and certain special runtime situations still need to be evaluated against the documentation of the JDK in use.

If virtual threads are pinned frequently in a blocking-heavy workload, the number of available carriers can drop and concurrency degrades. Use JFR and the corresponding JDK documentation to diagnose rather than assuming all `synchronized` blocks cause pinning across all versions.

## 14. Choosing Platform Threads or Virtual Threads?

| Criterion | Platform thread | Virtual thread |
|---|---|---|
| Common mapping in HotSpot | 1:1 with OS thread | Many virtual threads multiplexed onto carrier platform threads |
| Creation cost | Higher | Significantly lower |
| Concurrency count | Usually needs bounding | Can be very large if workload is mostly waiting |
| CPU-bound | Suitable when bounding workers by CPU | Does not add CPU capacity; still needs bounding |
| Blocking I/O | Can hold an OS thread while waiting | Can unmount to yield carrier when operation is supported |
| Thread-local | Tied to platform thread | Virtual thread has its own state; count and footprint must be considered |
| Use case | Worker pools, CPU tasks, long-lived managed threads | Requests/tasks with lots of blocking I/O |

The choice should be based on workload, libraries in use, compatibility, and how downstream resources are bounded.

## 15. `ThreadLocal` and Per-Thread State Cost

`ThreadLocal` provides a separate value for each thread:

~~~java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

REQUEST_ID.set("req-123");

try {
    process();
} finally {
    REQUEST_ID.remove();
}
~~~

`ThreadLocal` is useful when passing context down a call stack without adding parameters to every method. However, it can retain objects longer than expected if not removed, especially with platform thread pools because threads are reused.

With virtual threads, each virtual thread has its own `ThreadLocal`. If a very large number of virtual threads are created and each holds heavy objects in `ThreadLocal`, the total footprint can still be large. Lower thread creation cost does not mean per-thread state is free.

When using `ScopedValue` in Java versions that support it, you can consider scoped immutable data propagation instead of some `ThreadLocal` use cases. However, this is a version-dependent API and does not change the principle that data lifetimes must be managed.

## 16. Thread Dump: Viewing the Application's Execution State

A thread dump is a snapshot of thread states at a point in time. It typically contains thread names, states, stack traces, and monitor/lock information depending on the JVM.

Take a thread dump using `jcmd`:

~~~bash
jcmd <pid> Thread.print
~~~

Or use `jstack`:

~~~bash
jstack <pid>
~~~

On HotSpot, a thread dump can show:

- Which threads are `RUNNABLE`.
- Which threads are `BLOCKED` and which monitor they are waiting for.
- Which threads are `WAITING` or `TIMED_WAITING`.
- Stack traces showing which methods threads are executing.
- Which monitors are held or waited on.
- Deadlocks detected by the JVM, if any.

### Reading example

Suppose a thread dump shows a group:

~~~text
"worker-17" #45 ... WAITING
   java.lang.Thread.State: WAITING (parking)
   at jdk.internal.misc.Unsafe.park(...)
   at java.util.concurrent.locks.LockSupport.park(...)
   at java.util.concurrent.LinkedBlockingQueue.take(...)
~~~

This may be an idle worker waiting for a task in a queue. `WAITING` is not an error by default.

Another thread:

~~~text
"worker-18" #46 ... BLOCKED
   java.lang.Thread.State: BLOCKED (on object monitor)
   at com.example.Account.update(Account.java:42)
   - waiting to lock <0x...>
~~~

This thread is waiting for a monitor. You need to find the thread holding the monitor and inspect its stack trace to see where the lock is held.

### Do not draw conclusions from a single thread dump

A `WAITING` thread can be completely normal. To identify bottlenecks:

1. Take multiple thread dumps spaced apart by a time interval.
2. Compare stack traces and states of the same threads.
3. Check which threads remain `RUNNABLE` and consume CPU.
4. Check groups of threads `BLOCKED` on the same monitor.
5. Correlate with CPU, request latency, queue length, and JFR.

## 17. Observing Threads with Java Flight Recorder

JFR can record events related to thread lifecycle, contention, parking, scheduling, and virtual threads depending on the version.

Start a recording:

~~~bash
jcmd <pid> JFR.start name=thread-study settings=profile duration=60s filename=thread-study.jfr
~~~

View a summary:

~~~bash
jfr summary thread-study.jfr
~~~

In JDK Mission Control, inspect event groups such as:

- Thread start/end.
- Java monitor enter or monitor wait.
- Thread park and sleep.
- Thread CPU load.
- Thread allocation.
- Virtual thread pinning, if supported by the JDK and recording profile.

Event names and default configurations can vary between versions. Check the event metadata of the running JDK and enable only the recording detail needed to avoid unnecessary overhead.

### Combining thread dumps and JFR

A thread dump is a point-in-time snapshot; JFR records events over time. Using both helps distinguish:

- A brief lock wait vs. prolonged contention.
- A worker waiting for tasks vs. a stuck worker.
- Threads created and terminating normally vs. continuously growing threads.
- A virtual thread waiting normally on I/O vs. a pinned carrier.
- A CPU-bound thread vs. a thread mostly waiting on resources.

## 18. Common Issues When Working with Threads

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| High CPU, many `RUNNABLE` threads | Computational loop, contention spinning, or too many workers | Multiple thread dumps, JFR, OS thread CPU |
| Many `BLOCKED` threads | Intrinsic monitor contention | Check lock owner, stack trace, and critical section |
| Many `WAITING` threads | Could be idle workers, queues, or waiting conditions | Inspect stack traces and queue/task metrics |
| Hanging requests | Deadlock, I/O without timeout, or unnotified condition wait | Thread dumps, timeouts, and JFR |
| Incorrect counter after multiple updates | Race condition or visibility bug | Check JMM, use locks/atomics/volatile properly |
| Unbounded thread growth | Creating threads per request without limits | Thread metrics, executor lifecycle, admission control |
| Thread pool queue growing | Submission rate exceeds processing rate | Backpressure, bounded queue, downstream latency |
| Virtual threads not achieving expected concurrency | Pinned carrier, bounded downstream resource, or non-unmounting blocking op | JFR, JDK version, connection pool, and semaphores |
| Application does not exit | Non-daemon thread or executor not shut down | Thread dump and lifecycle management |
| Context leaking across requests | `ThreadLocal` not removed on reused workers | Check cleanup in `finally` |

## 19. Daemon Threads and Process Lifecycle

A Java thread can be daemon or non-daemon.

- Non-daemon threads generally keep the JVM alive until they finish.
- When all non-daemon threads finish, the JVM can begin shutting down; daemon threads do not keep the JVM alive.

~~~java
Thread monitor = new Thread(() -> monitorLoop());
monitor.setDaemon(true);
monitor.start();
~~~

Daemon threads are suitable for certain background tasks that do not have to finish before the process exits. Do not use daemon threads for work that must guarantee data writes, transaction commits, or resource release before shutdown.

A thread inherits the daemon status of the thread that creates it unless explicitly overridden. Configure it explicitly when creating threads.

## 20. Workflow for Diagnosing Thread Issues in the JVM

When an application is slow, hangs, or uses too many threads, follow these steps:

1. **Identify symptoms:** high CPU, increased latency, request timeouts, growing thread count, or deadlock.
2. **Record runtime configuration:** JDK, available CPUs, container quotas, thread pool sizes, and virtual thread usage.
3. **Take thread dumps:** use `jcmd Thread.print` or `jstack`.
4. **Take multiple snapshots:** identify which threads keep the same stack, stay `RUNNABLE`, or wait on the same lock.
5. **Correlate with the OS:** check native thread count, per-thread CPU, and core utilization.
6. **Record JFR:** analyze monitor contention, parking, thread lifecycle, and CPU.
7. **Inspect synchronization:** find long critical sections, lock ordering, and race conditions.
8. **Inspect blocking I/O:** verify timeouts, cancellation, and how APIs interact with virtual threads.
9. **Inspect executors:** check whether queues are bounded, whether tasks finish, and whether executors shut down.
10. **Fix and re-measure:** use the same workload to compare latency, throughput, CPU, thread count, and queue length.

If deadlock is suspected, inspect the thread dump section reporting deadlocks and the lock owner/waiter chain. If a thread-related memory leak is suspected, use a heap dump to find `Thread`, `ThreadLocalMap`, context class loaders, and the object graph retaining references.

## 21. Self-Check Exercises

### Exercise 1: Java threads and OS threads

An application creates 200 `Thread` objects and starts all of them.

**Question:** For platform threads in HotSpot, how does the number of native OS threads relate to the number of Java threads? Why can we not conclude there are 200 CPU cores?

**Hint:** Distinguish thread mapping from how the scheduler allocates CPU time.

### Exercise 2: Concurrency and parallelism

A machine has only one available CPU core, yet the application has 10 runnable threads.

**Question:** Can the threads make concurrent progress? Can they run truly in parallel?

**Hint:** The scheduler can interleave threads on one core, but one core does not execute two machine instruction streams simultaneously.

### Exercise 3: Thread states

One thread waits to acquire a `synchronized` lock; another thread calls `Object.wait()`; another calls `Thread.sleep()`.

**Question:** What Java state can each thread be in? Which case releases the monitor?

**Hint:** `BLOCKED`, `WAITING`, and `TIMED_WAITING` have different semantics; `sleep` does not release a monitor, while `wait` releases the object's monitor.

### Exercise 4: Race condition and happens-before

Two threads increment an `int` field concurrently without synchronization.

**Question:** Why can the result be wrong? Fix it using `synchronized` or `AtomicInteger` and explain the difference.

**Hint:** Distinguish atomicity from visibility.

### Exercise 5: Platform threads or virtual threads?

A service handles tens of thousands of concurrent requests, each typically waiting on database and HTTP calls.

**Question:** How can virtual threads help? Which resources must still be bounded even if many virtual threads can be created?

**Hint:** Threads do not replace connection pools, rate limits, or semaphores.

### Exercise 6: Reading a thread dump

A thread dump shows many workers `BLOCKED` on the same monitor; the thread holding the monitor is making a remote call.

**Question:** Why does throughput drop? Propose a change to the critical section scope and the data to re-measure.

**Hint:** Do not hold a lock while waiting on I/O if you do not need to protect state across that entire operation.

## 22. Takeaways When Analyzing the Thread Execution Model

When investigating concurrency, distinguish four layers:

1. **Java thread:** the object and API used by the program.
2. **JVM scheduling:** how the runtime manages platform threads, virtual threads, and carriers.
3. **OS scheduling:** how native threads are distributed across CPU cores.
4. **Synchronization and JMM:** rules protecting data and guaranteeing visibility between threads.

HotSpot platform threads are typically attached to native OS threads; virtual threads allow many Java threads to share a pool of carriers. The OS scheduler decides when native threads run, while the Java Memory Model defines guarantees on ordering and data visibility. Combine thread dumps, JFR, and OS metrics to determine whether threads are running, waiting for CPU, waiting on locks, or waiting on I/O before changing thread counts or synchronization mechanisms.
