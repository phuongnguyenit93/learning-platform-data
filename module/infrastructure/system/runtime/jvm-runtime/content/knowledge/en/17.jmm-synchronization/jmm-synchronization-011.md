# Limits of `sleep()`, `yield()`, and Logging When Verifying Concurrent Programs

When testing a multithreaded program, developers often add `Thread.sleep()`, `Thread.yield()`, or log statements to slow the program down and observe execution order. This can help reproduce certain situations, yet creates no synchronization guarantees. A run that produces the right output after adding `sleep` or logs does not prove the program is safe under concurrent execution.

`sleep()` and `yield()` only affect a thread's scheduling opportunities. They do not by themselves create happens-before relationships, do not protect shared data, and do not make a sequence of operations atomic. Logging is also not a synchronization tool: it can alter timing, partially serialize output, record in an order different from expectations, or make bugs harder to reproduce.

This lesson belongs to the **JMM and Synchronization** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to thread mechanics and resource management, while practicing reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain errors and optimize runtime behavior.

After this lesson, you will be able to:

- Explain accurately what `Thread.sleep()` and `Thread.yield()` do and do not do.
- Distinguish scheduling hints from synchronization and memory visibility.
- Identify why adding `sleep` or `yield` can mask race conditions.
- Explain the observer effect when adding logging to concurrent programs.
- Distinguish log order, timestamps, and happens-before relationships.
- Use `System.nanoTime()` properly to measure elapsed duration.
- Replace arbitrary delays with `CountDownLatch`, `CyclicBarrier`, `BlockingQueue`, `Future`, or `join()`.
- Design concurrency tests with explicit start/completion conditions.
- Combine stress tests, JCStress, thread dumps, and JFR to find bugs without mistaking observed runs for JMM guarantees.

## 1. Problem: Program Works in Debug Yet Fails in Production

A concurrency bug is often hard to reproduce because the outcome depends on how threads interleave. Adding breakpoints, print statements, `sleep`, or running under a debugger changes execution timing. A failing interleaving may stop appearing.

Example:

~~~java
class SharedState {
    int value;
    boolean ready;
}

SharedState state = new SharedState();

// Thread A
state.value = 42;
state.ready = true;

// Thread B
if (state.ready) {
    System.out.println(state.value);
}
~~~

Without an appropriate synchronization mechanism, the program has data races on both fields. Thread B has no JMM guarantee of observing state in the order the author intended.

A developer might add:

~~~java
// Thread B
Thread.sleep(10);

if (state.ready) {
    System.out.println(state.value);
}
~~~

Or add a log before reading:

~~~java
System.out.println("checking state");
if (state.ready) {
    System.out.println(state.value);
}
~~~

Both changes can make the bug appear less frequently, yet do not fix the data race. The new timing merely shifts the probability of a particular execution schedule occurring.

**Rule:** if a program's correctness depends on one thread waiting long enough for another thread to finish its work, the design is missing an explicit coordination or synchronization mechanism.

## 2. What Does `Thread.sleep()` Do?

`Thread.sleep(long millis)` requests the current thread to pause for at least the specified duration, with actual precision depending on the operating system, scheduler, and runtime.

Example:

~~~java
try {
    Thread.sleep(100);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

While sleeping, the thread is typically in the `TIMED_WAITING` state. When the duration elapses, the thread becomes runnable and eligible to be scheduled. Reaching the end of `sleep` does not mean the thread immediately receives CPU time.

### `sleep()` Does Not Guarantee Exact Wake-Up Timing

Calling `sleep(100)` does not imply the thread will resume after exactly 100 ms. It may resume later because:

- CPUs are busy.
- The OS scheduler has not selected that thread yet.
- The thread is throttled by container CPU quotas.
- The host is under load or paused.
- The runtime or OS has different timer resolutions.

Thus, `sleep()` fits intentional delays or controlled polling, not establishing precise ordering across threads.

### `sleep()` Does Not Release Monitors

An important point: `Thread.sleep()` does not release monitor locks currently held by the thread.

~~~java
synchronized (lock) {
    updateState();
    Thread.sleep(1_000); // Still holds the lock for one second.
}
~~~

Other threads wanting to enter a `synchronized` block on the same lock must still wait. Placing `sleep` inside a critical section can prolong contention and increase latency.

When waiting for a condition modified by another thread, use `wait`/`notify`, `Condition`, a latch, or an appropriate queue; those mechanisms carry their own synchronization rules.

### `sleep()` Does Not Create Happens-Before

Calling `sleep()` does not create a happens-before relationship between the sleeping thread and another thread. It is not a memory barrier guaranteeing another thread sees prior writes.

Example:

~~~java
// Thread A
sharedValue = 99;

// Thread B
Thread.sleep(100);
System.out.println(sharedValue);
~~~

Without other synchronization, sleeping 100 ms does not guarantee Thread B observes 99. The JMM does not define `sleep()` as a data publication mechanism.

### `InterruptedException` and Interrupt Status

If a sleeping thread is interrupted, `sleep()` throws `InterruptedException` and clears the thread's interrupt status when throwing.

Common handling pattern when a task should terminate:

~~~java
try {
    Thread.sleep(1_000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Restoring the interrupt status allows higher call layers to still detect the cancellation request. If the method can propagate `InterruptedException` to the caller, consider declaring `throws` rather than catching and ignoring it.

## 3. What Does `Thread.yield()` Do?

`Thread.yield()` is a hint to the scheduler that the current thread is willing to yield execution to another thread. It is only a hint. The JVM and operating system may ignore this hint.

~~~java
while (!condition) {
    Thread.yield();
}
~~~

The snippet above is not a reliable condition-waiting mechanism. It can still burn CPU, offers no guarantee the needed thread will be scheduled, and creates no memory visibility.

### `yield()` Does Not Guarantee Another Thread Runs

There is no guarantee that:

- Another thread will definitely be selected right after `yield()`.
- A lower-priority thread will get to run.
- The current thread will not be immediately re-selected by the scheduler.
- A thread in `WAITING` or `BLOCKED` will be woken up.
- Thread execution order will be stable.

Behavior depends on the scheduler, CPU core count, system load, and how the JVM maps threads.

### `yield()` Is Not Synchronization

~~~java
// Thread A
sharedValue = 10;
Thread.yield();

// Thread B
System.out.println(sharedValue);
~~~

`yield()` does not create a happens-before relationship. If `sharedValue` is not protected by `volatile`, a lock, an atomic, or a safe publication mechanism, Thread B still has no guarantee of seeing the new value.

### Do Not Use `yield()` to Fix Race Conditions

Adding `yield()` can shift interleavings and make a race condition occur more or less frequently. Yet it does not fix the cause.

When waiting for an event, express the event with a synchronization primitive. When protecting state, use locks, atomics, or immutable publication.

## 4. Comparing `sleep()`, `yield()`, and Coordination Mechanisms

| Mechanism | Primary purpose | Guarantees coordination? | Creates memory synchronization? |
|---|---|---|---|
| `Thread.sleep()` | Pause a thread for a duration | No | No |
| `Thread.yield()` | Hint to yield execution opportunity | No | No |
| `Object.wait()`/`notify()` | Wait and signal via a monitor | Yes, when used with proper monitor/condition | Has monitor synchronization rules |
| `CountDownLatch` | Wait for one or more events to complete | Yes | Yes |
| `CyclicBarrier` | Synchronize threads at a meeting point | Yes | Yes |
| `BlockingQueue` | Exchange tasks/data between producer and consumer | Yes | Yes |
| `Future.get()` | Wait for task result completion | Yes | Yes |
| `Thread.join()` | Wait for a thread to terminate | Yes | Yes |

This table does not mean all primitives are interchangeable. Choose according to business meaning: waiting for a task, synchronizing multiple workers, exchanging data, or protecting a critical section.

## 5. Why Does Logging Alter Concurrent Programs?

Logging is real execution work. It consumes CPU, can allocate objects, format strings, acquire internal locks, write to queues, or perform I/O. Those operations alter thread timing.

This is a form of **observer effect**: the observation tool impacts the system it is observing.

### Logging Can Mask Race Conditions

Suppose two threads concurrently update an unprotected data structure. Adding logs before and after each operation:

~~~java
System.out.println("before update");
sharedCounter++;
System.out.println("after update");
~~~

Execution timing shifts. Threads may interleave differently than without logging. A bug can disappear in a debug environment and reappear when logging is turned off.

### Logging Can Introduce Unintended Serialization

A logging backend may use locks, queues, or synchronized appenders. Many log calls can be serialized at a shared bottleneck. That lowers concurrency and alters interleavings.

Do not conclude that business data is protected simply because log output looks sequential. Internal logger mechanics are not a synchronization contract for application fields.

### Async Logging Can Write After the Log Call

An async appender may enqueue events and let another thread write to disk. Then:

- Enqueue order may differ from write-completion order.
- Logs may remain buffered if the process exits.
- Queues may fill up or drop events per configuration.
- The log-writing thread has its own lifecycle.

Reading line order in a file does not always reconstruct the exact order of business operations.

### Logs Can Interleave or Lose Context

If multiple threads log short messages, output can be hard to attribute without thread names, request IDs, or task IDs.

Add identifying context to events, while keeping sensitive data out of logs. In high-concurrency request applications, propagate correlation IDs through appropriate context and manage context lifecycles.

## 6. Log Order Does Not Mean Happens-Before Order

The JMM defines happens-before relationships to determine which actions are guaranteed visible between threads. Timestamps or log line positions do not automatically create this relationship.

Example:

~~~java
// Thread A
sharedValue = 7;
log.info("value written");

// Thread B
log.info("reading value");
int observed = sharedValue;
~~~

Without synchronization between the two threads, A's log appearing before B's log does not automatically prove B sees `sharedValue = 7`.

Even if a logging framework serializes log writes, that only describes how log events are processed. It does not necessarily establish happens-before for application data operations, especially when the two threads do not share an explicit lock or publication mechanism.

### Timestamps Are Not an Absolute Ordering Clock

Timestamps commonly use wall clocks. System clocks can:

- Have finite resolution.
- Be adjusted by NTP or system administration.
- Drift when compared across machines.
- Assign the exact same timestamp to multiple events occurring close together.

A log line with a smaller timestamp is insufficient to conclude the corresponding operation occurred earlier under Java's memory relationships.

### Use Sequence Numbers When Observed Order Is Needed

You can attach an atomically incremented sequence number to events:

~~~java
private static final AtomicLong sequence = new AtomicLong();

static void trace(String message) {
    long id = sequence.incrementAndGet();
    log.info("seq={} thread={} message={}",
            id,
            Thread.currentThread().getName(),
            message);
}
~~~

Sequence numbers help establish issuance order at a single shared point. However, they also create contention on `AtomicLong` and only describe the order of obtaining numbers, not completion order or happens-before for other data.

Use sequence numbers as diagnostic data, not as a replacement for synchronization.

## 7. Measuring Time with `System.nanoTime()`

When measuring elapsed duration, prefer `System.nanoTime()` over subtracting two `System.currentTimeMillis()` values.

~~~java
long start = System.nanoTime();

performOperation();

long elapsedNanos = System.nanoTime() - start;
System.out.println("elapsed ns = " + elapsedNanos);
~~~

`nanoTime()` provides a monotonic time source suited for measuring elapsed time within the same JVM. Returned values are not calendar timestamps and have no meaning if interpreted as time of day.

### Measure Duration, Do Not Use for Synchronization

You can use `nanoTime()` to measure:

- How long a task runs.
- Lock wait duration.
- Request duration.
- A benchmark iteration.

Yet comparing `nanoTime()` across two threads does not create happens-before. It merely provides time measurements from a monotonic clock source per the API contract.

### Be Careful with Very Short Measurements

Very short operations can be affected by:

- Timer resolution and clock call overhead.
- JIT compilation and warm-up.
- CPU frequency scaling.
- GC or safepoints.
- Scheduling and context switches.
- Noise from other processes.

For benchmarks, use JMH with controlled repetitions rather than writing a simple `nanoTime` loop and drawing conclusions.

## 8. Replacing Arbitrary `sleep` with Proper Synchronization Mechanisms

### `CountDownLatch`: Waiting for an Event

If thread B may proceed only after thread A finishes initialization, use `CountDownLatch`:

~~~java
CountDownLatch ready = new CountDownLatch(1);

// Thread A
initializeSharedState();
ready.countDown();

// Thread B
ready.await();
useSharedState();
~~~

`countDown()` decrements the counter; `await()` waits until the counter reaches 0. When `await()` returns after the latch opens, actions before `countDown()` have a happens-before relationship with actions after `await()` under the `CountDownLatch` contract.

There is no need to guess how many milliseconds thread A takes to initialize.

### `CyclicBarrier`: Synchronizing Multiple Workers

When multiple workers must finish one phase before moving together to the next phase:

~~~java
CyclicBarrier barrier = new CyclicBarrier(3);

// Inside each worker
loadPartition();
barrier.await();
processCombinedResult();
~~~

The barrier blocks workers at the rendezvous point until the required number of participants arrive. It suits phased algorithms or round-based parallel processing.

### `BlockingQueue`: Exchanging Data and Handing Off Work

~~~java
BlockingQueue<String> queue = new ArrayBlockingQueue<>(100);

// Producer
queue.put("job-1");

// Consumer
String job = queue.take();
process(job);
~~~

`BlockingQueue` combines storage and synchronization. `put()` can wait when the queue is full; `take()` can wait when the queue is empty. The `BlockingQueue` contract provides a visibility relationship between placing an object into the queue and removing it.

### `Future.get()`: Waiting for a Result

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<Integer> future = executor.submit(() -> calculate());
    Integer result = future.get();
    consume(result);
} finally {
    executor.shutdown();
}
~~~

`get()` waits for task completion and returns the result or throws the corresponding exception. Computation actions have a happens-before relationship with retrieving the result via `Future` per the `Future` contract.

### `Thread.join()`: Waiting for a Thread to Terminate

~~~java
Thread worker = new Thread(() -> {
    result = compute();
});

worker.start();
worker.join();

use(result);
~~~

When `join()` returns normally after the worker terminates, actions of the worker prior to termination happen-before subsequent actions of the thread calling `join()`.

## 9. Protecting Data: `synchronized`, `volatile`, and Atomics

Waiting for the right moment and protecting data are two separate concerns. Coordination primitives control when a task may proceed; memory synchronization primitives ensure state is seen and updated properly.

### `synchronized`

~~~java
class Counter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int get() {
        return value;
    }
}
~~~

Operations sharing this monitor are serialized. Unlocking the monitor happens-before the next lock on the same monitor.

### `volatile`

~~~java
class Worker {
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

`volatile` suits simple state needing visibility and ordering. It does not make compound operations like `count++` atomic.

### `AtomicInteger`

~~~java
AtomicInteger count = new AtomicInteger();

count.incrementAndGet();
~~~

`AtomicInteger` provides atomic update operations on a single value. When an invariant spans multiple fields, use locks or an appropriate data design.

### Key Happens-Before Guarantees

| Mechanism | Guaranteed relationship |
|---|---|
| Unlock monitor then lock same monitor | Actions before unlock happen-before actions after lock |
| Write `volatile` then read same `volatile` field | Volatile write happens-before corresponding subsequent read |
| `Thread.start()` | Actions before `start` happen-before actions in the new thread |
| Thread terminates then another thread successfully joins | Actions before termination happen-before actions after `join` |
| `CountDownLatch` | Actions before `countDown` happen-before actions after `await` opens the latch |
| `BlockingQueue` | Actions before placing an object into queue happen-before actions after another thread takes/accesses it per queue contract |

`Thread.sleep()`, `Thread.yield()`, and logging do not appear in this list of mechanisms replacing the relationships above.

## 10. Flawed Test Example: Using `sleep` to Wait for a Worker

~~~java
class Result {
    int value;
}

Result result = new Result();

Thread worker = new Thread(() -> {
    result.value = 42;
});

worker.start();

Thread.sleep(100);
System.out.println(result.value);
~~~

This snippet has two problems:

1. 100 ms does not guarantee the worker has finished.
2. There is no synchronization relationship publishing the result between `worker` and `main` solely from `sleep`.

A simple fix is `join()`:

~~~java
Result result = new Result();

Thread worker = new Thread(() -> {
    result.value = 42;
});

worker.start();
worker.join();

System.out.println(result.value);
~~~

`join()` both waits for the worker to finish and provides the happens-before relationship required for `main` to observe the result.

When waiting on multiple tasks or a specific condition, choose a latch, `Future`, queue, or corresponding primitive.

## 11. Flawed Test Example: Using `yield` to Wait for a Flag

~~~java
volatile boolean done = false;

// Thread A
doWork();
done = true;

// Thread B
while (!done) {
    Thread.yield();
}
continueWork();
~~~

In this example, `volatile` is the actual visibility mechanism for `done`. `yield()` is only a scheduling hint. If `volatile` is removed, `yield()` does not fix the visibility bug.

Even when `volatile` makes the flag work correctly, the loop can burn CPU during long waits. If a thread must wait for an event, `CountDownLatch` or `BlockingQueue` can be better suited.

~~~java
CountDownLatch done = new CountDownLatch(1);

// Thread A
doWork();
done.countDown();

// Thread B
done.await();
continueWork();
~~~

A latch directly expresses waiting for work completion, avoiding continuous polling.

## 12. When Is Logging Useful and What Should Be Logged?

Logging remains very useful for investigating concurrent systems, provided its limits are understood.

Log details that help correlate events:

- Timestamps for time reference.
- Thread name and thread ID.
- Request ID, correlation ID, or task ID.
- Operation/phase name.
- Sequence number if observed ordering is needed.
- Outcome, status, and duration.
- Lock/resource name where appropriate.

Example:

~~~java
long start = System.nanoTime();

log.debug("task-start taskId={} thread={}",
        taskId,
        Thread.currentThread().getName());

process(task);

long elapsed = System.nanoTime() - start;

log.debug("task-end taskId={} thread={} elapsedNanos={}",
        taskId,
        Thread.currentThread().getName(),
        elapsed);
~~~

This pattern helps observe tasks, yet does not replace synchronization. To prove data is safely published, inspect the JMM mechanism protecting the data.

### Avoid Heavy Logging Inside Critical Sections

~~~java
synchronized (lock) {
    log.info("starting update");
    updateSharedState();
    log.info("finished update");
}
~~~

Logging inside a `synchronized` block prolongs lock hold time and can cause contention. If logging itself does not need protection, keep the critical section short and log events after exiting the lock.

However, if the log must reflect a consistent state, capture the data to log inside the protected region and log outside using that snapshot.

### Be Careful with Asynchronous Logging

Async logging reduces application thread I/O wait in some cases, yet introduces an extra queue and logger thread. Configure:

- Queue capacity.
- Policy when queue is full.
- Flush on shutdown.
- Appender error handling.
- Thread lifecycle.
- Whether events may be dropped.

Do not treat a returned log call as proof that data has been durably written to storage.

## 13. Designing Reliable Concurrency Tests

A good test clearly specifies start conditions, coordination, completion, and expected outcomes.

### Step 1: Identify Invariants

For example, for a counter incremented by N tasks, the invariant is that the final result equals the total number of completed increments.

~~~java
AtomicInteger counter = new AtomicInteger();

Runnable task = () -> counter.incrementAndGet();
~~~

If an experiment uses a plain `int`, decide upfront whether the goal is demonstrating a race condition or verifying a synchronized solution.

### Step 2: Control the Start

`CountDownLatch` can help multiple workers start near the same time:

~~~java
int workers = 8;

CountDownLatch ready = new CountDownLatch(workers);
CountDownLatch start = new CountDownLatch(1);
CountDownLatch done = new CountDownLatch(workers);

for (int i = 0; i < workers; i++) {
    executor.submit(() -> {
        ready.countDown();

        try {
            start.await();
            performConcurrentWork();
        } finally {
            done.countDown();
        }
    });
}

ready.await();
start.countDown();
done.await();
~~~

`ready` waits for all workers to be ready; `start` opens the starting gate; `done` waits for all to finish. This is clearer coordination than `sleep(100)`.

### Step 3: Check Results After Tasks Complete

Use `Future.get()`, `join()`, or a latch to confirm workers have finished before reading results. If worker exceptions must be observed, keep the `Future` and call `get()` so exceptions propagate to the test thread.

### Step 4: Repeat and Apply Pressure

A test passing once does not prove a program is always right. Repeat across different inputs, worker counts, and execution schedules. Still, stress tests do not replace JMM analysis or interleaving-specific tests.

### Step 5: Avoid Machine-Timing-Dependent Tests

Do not write tests like:

~~~java
Thread.sleep(500);
assertTrue(workerFinished);
~~~

500 ms may suffice on a developer laptop yet fail under heavy CI load. Use `await(timeout)`, `Future.get(timeout)`, or a synchronized condition; on timeout, report a clear error and collect thread dumps if needed.

## 14. Verification Tools: JUnit, JCStress, JMH, JFR

Each tool answers a different category of question.

| Tool | Purpose | Should not be used to |
|---|---|---|
| JUnit/TestNG | Verify application outcomes and behavior | Prove all interleavings are safe from a single run |
| JCStress | Explore possible outcomes of concurrency/JMM tests | Benchmark overall throughput |
| JMH | Measure performance with controlled warm-up/forks/measurement | Prove synchronization correctness |
| JFR | Observe runtime, contention, thread activity, and allocations | Replace the JMM specification or synchronization in code |
| Thread dump | Snapshot of stacks/states/locks at one point in time | Prove a race condition cannot occur |

### JCStress

JCStress is an OpenJDK tool for testing concurrency scenarios and the Java Memory Model. It runs actors across many interleavings and classifies observed outcomes.

Conceptual litmus test example:

~~~java
// Shared state
int x = 0;
int y = 0;

// Actor 1
x = 1;
int r1 = y;

// Actor 2
y = 1;
int r2 = x;
~~~

Without synchronization, `r1 = 0` and `r2 = 0` can be a valid outcome under the JMM. A hand-written repeated stress test might never observe this outcome on the current machine; that does not prove it impossible.

JCStress helps verify permitted and forbidden outcomes by test design. When evaluating sensitive concurrency code, use an appropriate test harness rather than relying on `sleep` and print statements.

### JFR and Thread Dumps

Thread dump:

~~~bash
jcmd <pid> Thread.print
~~~

JFR:

~~~bash
jcmd <pid> JFR.start name=concurrency-check settings=profile duration=60s filename=concurrency-check.jfr
~~~

Thread dumps show whether threads are `RUNNABLE`, `BLOCKED`, `WAITING`, or `TIMED_WAITING` and where their stacks are. JFR helps analyze contention, parking, CPU, allocations, and runtime events over time depending on JDK configuration.

These tools show what happened during the observation window; they do not by themselves prove a program has no data races.

## 15. Diagnosing Bugs That Appear Only When Logs Are Disabled

If a bug disappears when debug logging is enabled yet reappears when the log level is lowered, investigate in order:

1. Identify shared fields/objects concurrently read or written by threads.
2. List existing read/write operations and synchronization primitives.
3. Draw happens-before relationships between producer and consumer.
4. Check whether `sleep`/`yield` are used as timing conditions.
5. Check whether the logging backend has locks or async queues altering interleavings.
6. Run concurrent tests with latches/barriers to control starting points.
7. Use JCStress for small, isolated JMM patterns.
8. Use JFR/thread dumps to pinpoint contention, blocking, and thread behavior.
9. Fix the root cause with locks, `volatile`, atomics, or proper safe publication.
10. Re-run tests with logging enabled/disabled and under representative workloads.

Never leave debug logging enabled as a patch for a concurrency bug. Logging can make the bug rarer, yet does not guarantee data correctness.

## 16. Common Mistakes

| Mistake | Why it is wrong | Proper approach |
|---|---|---|
| Sleeping long enough for another thread to finish | No timing guarantee and creates no happens-before | `join`, `Future`, latch, or queue |
| Yielding to hand CPU to a needed worker | Scheduler may ignore the hint | Use an explicit coordination mechanism |
| Sleeping to flush data between two threads | `sleep` is not a memory barrier | `volatile`, locks, or safe publication |
| Adding `println` so a race condition disappears | Logging changes timing and can partially serialize execution | Analyze data races and the JMM |
| Relying on log order to conclude memory write order | Log order does not automatically create happens-before | Use synchronization relationships with contracts |
| Using timestamps to prove Thread A ran before B | Clock resolution/adjustments and concurrency invalidate such conclusions | Use synchronization, or event sequences for observation |
| Using `currentTimeMillis` to measure short durations | Wall clocks can be adjusted | Use `nanoTime` |
| One passing test run means code is safe | One interleaving does not represent all interleavings | Stress tests, JCStress, and JMM analysis |
| Using JMH to prove there are no races | JMH measures performance, not correctness verification | Use JCStress and concurrency tests |
| Logging inside critical sections | Increases lock hold time and contention | Take a snapshot and log outside the critical section |

## 17. Self-Check Exercises

### Exercise 1: Does `sleep` Guarantee Visibility?

Thread A writes `value = 42`. Thread B calls `sleep(100)` and then reads `value`.

**Question:** Why does `sleep` not guarantee B sees 42? Fix it with `volatile` or `CountDownLatch` and explain the happens-before relationship.

**Hint:** Distinguish scheduling from memory visibility.

### Exercise 2: Does `yield` Guarantee Another Thread Runs?

One thread calls `yield()` in a loop waiting for a `done` flag.

**Question:** Is the scheduler required to run the thread setting the flag? Why does `yield` not replace `BlockingQueue` or a latch?

**Hint:** `yield` is only a hint; it does not wake a waiting thread and does not publish data.

### Exercise 3: Logging Makes a Bug Disappear

A race condition appears when lowering the log level, yet disappears when `DEBUG` logging is enabled.

**Question:** In what ways can logging alter interleavings? List ways to test without depending on logs.

**Hint:** Consider logger locks, queues, I/O, and the JMM of business data.

### Exercise 4: Timestamp Ordering

Thread A's log has a smaller timestamp than Thread B's log. You conclude A wrote the data before B.

**Question:** Is this conclusion valid? Distinguish timestamps, sequence numbers, and happens-before.

**Hint:** Event logging order does not automatically create a memory synchronization relationship.

### Exercise 5: Replacing `sleep` with a Latch

A test launches three workers, sleeps 200 ms, and then reads the result.

**Question:** Rewrite it with `CountDownLatch` to ensure the test reads results only after all three workers finish.

**Hint:** A latch counting completed workers; use `await(timeout)` so the test does not hang indefinitely.

### Exercise 6: Choosing a Verification Tool

A team wants to know whether a `volatile`/plain field pattern can produce an unexpected outcome, and also wants to measure the cost of a lock solution.

**Question:** At which step should JCStress and JMH be used? Why do the two tools not replace each other?

**Hint:** JCStress investigates correctness/outcomes; JMH measures performance.

### Exercise 7: Investigating a Bug Appearing Only in Production

A request occasionally reads stale state. Thread dumps show no deadlock, and logs usually record the expected order.

**Question:** Outline a workflow to inspect data races, publication, JFR, thread dumps, and interleaving-controlled tests.

**Hint:** Do not use log order as proof of visibility.

## 18. Takeaways for Verifying Concurrent Programs

When a concurrency bug appears or disappears after adding delays/logs, separate three questions:

1. **Scheduling:** which thread gets a chance to run and when? `sleep`/`yield` only act as hints or pauses.
2. **Memory semantics:** which action happens-before which action? Only JMM/API-specified synchronization mechanisms create required guarantees.
3. **Observation:** how are logs, timestamps, and profilers changing timing or recording order? They aid diagnosis, yet do not prove correctness.

Use `sleep()` for intentional delays, `yield()` only when an unguaranteed scheduling hint is acceptable, and logging to record events with context. When coordinating threads, use latches, barriers, queues, `Future`, or `join()`; when protecting data, use `synchronized`, `volatile`, atomics, or appropriate safe publication. Combine controlled tests, JCStress, JFR, and thread dumps to uncover bugs, then confirm correctness through Java Memory Model reasoning rather than relying on a run that merely looks successful.
