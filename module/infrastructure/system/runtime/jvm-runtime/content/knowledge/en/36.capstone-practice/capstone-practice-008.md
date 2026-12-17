# Reproducing Lock Contention, Deadlocks, and Blocked Tasks

A Java service can slow down or stop processing requests even while the process remains alive and CPU usage stays low. A group of threads may contend on the same monitor, two threads may acquire locks in opposite orders and deadlock, or every worker in a thread pool may become occupied by tasks waiting on subtasks sitting in that same pool's queue.

This lab guides you through deliberately reproducing all three situations, collecting thread dumps and JFR, reading thread states and lock ownership, building wait-for graphs, identifying root causes, and verifying fixes. The examples have bounded durations so they can be observed cleanly in a lab environment.

After this lab, you can:

- Distinguish lock contention, deadlocks, thread starvation, and task blocking.
- Create controlled contention using `synchronized`.
- Reproduce a deterministic two-monitor deadlock.
- Reproduce thread-pool starvation when parent tasks wait on child tasks in the same executor.
- Capture multiple thread dumps and identify threads holding or waiting on locks.
- Interpret `BLOCKED`, `WAITING`, and `TIMED_WAITING` alongside stack traces.
- Use JFR/JMC to correlate monitor contention, thread parks, and latency.
- Remediate via lock ordering, shorter critical sections, timeouts, and appropriate executor design.

## 1. Distinguishing the Phenomena

The phenomena below can all reduce throughput, yet their mechanisms differ.

| Phenomenon | What Happens | Common Symptoms |
|---|---|---|
| Lock contention | Multiple threads compete for one lock; some wait for the owner to release | `BLOCKED` threads, monitor wait/enter, elongated critical sections |
| Deadlock | A lock-wait cycle prevents participating threads from making progress | Threads hold and wait in a cycle; thread dumps may flag deadlock |
| Task blocking | A thread waits on a condition, I/O, future, or queue | `WAITING`, `TIMED_WAITING`, sometimes `RUNNABLE` in native I/O |
| Thread-pool starvation | Workers are occupied by unfinished tasks while tasks needed to unblock them sit in the pool queue | Pool fully active, queue growing, parent tasks awaiting child tasks |
| Starvation | A thread/task repeatedly fails to acquire CPU or needed resources | Some tasks advance while others wait very long |
| Livelock | Threads keep running and changing state without completing work | CPU may be high; logs show repeated retries/yielding |

A deadlock is a progress stall featuring a dependency cycle. Starvation can occur without any lock cycle. Nor is a `WAITING` thread always an error: an idle worker waiting for a task is normal.

## 2. Java Thread States and Locks

Java defines observable thread states through `Thread.State`:

| State | Meaning | Example |
|---|---|---|
| `NEW` | Thread created but not yet started | `new Thread(...)` |
| `RUNNABLE` | Executing or ready to execute; may be in native code | Computation, some native I/O |
| `BLOCKED` | Waiting to acquire an intrinsic monitor | Entering a `synchronized` block held by another thread |
| `WAITING` | Waiting indefinitely for another action | `Object.wait()`, `Thread.join()`, `LockSupport.park()` |
| `TIMED_WAITING` | Waiting with a timeout | `sleep()`, `wait(timeout)`, timed park |
| `TERMINATED` | Finished execution | `run()` completed |

### 2.1. BLOCKED vs. WAITING

`BLOCKED` in a thread dump usually means a thread is waiting for the monitor of a `synchronized` block or method. The thread has not entered the critical section because another thread owns the monitor.

`WAITING` describes a thread waiting for an event or condition. Examples:

- `Object.wait()`: thread releases the monitor and waits to be notified.
- `Future.get()`: thread waits for a task result.
- `Thread.join()`: thread waits for another thread to terminate.
- `LockSupport.park()`: thread is parked, commonly inside synchronizers such as `ReentrantLock`.

A thread waiting on a `ReentrantLock` typically shows as `WAITING`/park rather than `BLOCKED`, because `ReentrantLock` uses its own synchronizer mechanism rather than an intrinsic monitor.

### 2.2. Monitor vs. ReentrantLock

| Characteristic | `synchronized` | `ReentrantLock` |
|---|---|---|
| Lock type | Intrinsic monitor | Explicit lock |
| Release | Automatic on exiting synchronized block/method | Must call `unlock()`, typically in `finally` |
| Timeout on acquisition | No direct timeout API | Has `tryLock(timeout, unit)` |
| Interruptible acquisition | No API to interrupt monitor wait | Has `lockInterruptibly()` |
| Conditions | `wait/notify/notifyAll` on the monitor | Can create multiple `Condition` objects |
| Diagnostics | Thread dump displays monitor ownership | `jstack -l` can display ownable synchronizers |

Do not pick explicit locks merely because they have more APIs. `synchronized` fits many short, easy-to-audit critical sections. Choose explicit locks when you need timeouts, interruptible acquisition, or multiple conditions.

## 3. Preparing the Lab Environment

You need a JDK with:

- `java` and `javac`.
- `jps`, `jstack`, or `jcmd`.
- JFR and Java Mission Control if you plan to analyze recordings.

Verify:

~~~bash
java -version
javac -version
jcmd -h
jps -h
~~~

Run examples in dedicated processes, never against a production service. Deadlock programs intentionally stall threads; the examples below use daemon threads or bounded run durations so the lab exits cleanly.

Record JDK vendor/version, OS, CPU quota, and command lines. Thread dump and JFR event details can vary across JDK versions.

## 4. Lab A — Reproducing Lock Contention with synchronized

In this example, multiple workers update a counter guarded by a single monitor. We intentionally hold the monitor during `Thread.sleep()` to create clear wait intervals. This simulates contention; in real applications, avoid sleeping or performing I/O inside critical sections whenever unnecessary.

Create `LockContentionDemo.java`:

~~~java
import java.util.concurrent.CountDownLatch;

public final class LockContentionDemo {
    private static final Object LOCK = new Object();
    private static int counter;

    public static void main(String[] args) throws Exception {
        int workers = 6;
        int iterations = 80;
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        Thread[] threads = new Thread[workers];

        for (int i = 0; i < workers; i++) {
            final int workerId = i;
            threads[i] = new Thread(() -> {
                ready.countDown();
                try {
                    start.await();
                    for (int n = 0; n < iterations; n++) {
                        synchronized (LOCK) {
                            counter++;
                            // Intentionally hold monitor to observe contention.
                            Thread.sleep(25);
                        }
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }, "contender-" + workerId);
            threads[i].start();
        }

        ready.await();
        start.countDown();
        for (Thread thread : threads) {
            thread.join();
        }
        System.out.println("counter=" + counter);
    }
}
~~~

Compile and run:

~~~bash
javac LockContentionDemo.java
java LockContentionDemo
~~~

Because each worker must enter the same monitor and holds the lock for 25 ms per iteration, other threads appear in the `BLOCKED` state. The run lasts long enough to capture dumps while contention is active.

### 4.1. Observing While the Program Runs

Open another terminal and find the PID:

~~~bash
jps -lv
~~~

Capture a thread dump:

~~~bash
jcmd <pid> Thread.print -l
~~~

Or:

~~~bash
jstack -l <pid> > contention-1.txt
~~~

Locate threads named `contender-*`. You should observe:

- One thread inside the synchronized block owning the monitor.
- Other threads in `BLOCKED`.
- `waiting to lock` lines pointing to the held monitor.
- A `locked` line in the owner's stack indicating the monitor that thread owns.

Take multiple dumps a few seconds apart. If threads repeatedly hold the same lock for long stretches while other threads consistently wait on that monitor, that is evidence of recurring contention.

### 4.2. Interpreting the Results

Answer:

1. Which thread holds the monitor?
2. Which threads are waiting on the monitor?
3. How long is the critical section held?
4. Is there work inside the lock that does not require protection?
5. Does increasing worker count increase throughput proportionally?

In this example, more workers do not increase speed because only one thread can enter the critical section at a time. Adding workers only increases the number of waiting threads.

## 5. Lab B — Creating a Two-Monitor Deadlock

A classic deadlock occurs when two threads acquire two locks in opposite orders:

- Thread A holds Lock A and waits for Lock B.
- Thread B holds Lock B and waits for Lock A.

~~~mermaid
flowchart LR
    A["Thread A"] -->|"holds"| LA["Lock A"]
    A -->|"waits for"| LB["Lock B"]
    B["Thread B"] -->|"holds"| LB
    B -->|"waits for"| LA
~~~

### 5.1. Synchronized Timing Reproduction Code

Create `DeadlockDemo.java`:

~~~java
import java.util.concurrent.CountDownLatch;

public final class DeadlockDemo {
    private static final Object LOCK_A = new Object();
    private static final Object LOCK_B = new Object();
    private static final CountDownLatch BOTH_HOLD_FIRST_LOCK =
            new CountDownLatch(2);

    private static void runA() {
        synchronized (LOCK_A) {
            BOTH_HOLD_FIRST_LOCK.countDown();
            awaitOtherThread();
            synchronized (LOCK_B) {
                System.out.println("A acquired both locks");
            }
        }
    }

    private static void runB() {
        synchronized (LOCK_B) {
            BOTH_HOLD_FIRST_LOCK.countDown();
            awaitOtherThread();
            synchronized (LOCK_A) {
                System.out.println("B acquired both locks");
            }
        }
    }

    private static void awaitOtherThread() {
        try {
            BOTH_HOLD_FIRST_LOCK.await();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws Exception {
        Thread a = new Thread(DeadlockDemo::runA, "deadlock-A");
        Thread b = new Thread(DeadlockDemo::runB, "deadlock-B");
        // Daemon threads so the lab process exits after the observation window.
        a.setDaemon(true);
        b.setDaemon(true);
        a.start();
        b.start();

        BOTH_HOLD_FIRST_LOCK.await();
        Thread.sleep(20_000);
        System.out.println("Lab observation window ended");
    }
}
~~~

Compile and run:

~~~bash
javac DeadlockDemo.java
java DeadlockDemo
~~~

`CountDownLatch` ensures both threads acquire their first lock before either proceeds to the second lock. Once the latch releases, each thread attempts to acquire the lock held by the other. The two daemon threads stall, while the main thread finishes after 20 seconds so the lab process exits cleanly.

### 5.2. Confirming the Deadlock via Thread Dump

During the 20-second window:

~~~bash
jps -lv
jcmd <pid> Thread.print -l
~~~

HotSpot typically detects monitor deadlocks and prints a summary of the participating threads. Look for:

- `deadlock-A` holding Lock A and waiting for Lock B.
- `deadlock-B` holding Lock B and waiting for Lock A.
- `waiting to lock` and `locked` lines.
- The deadlock summary section at the end of the dump if detected by the VM.

### 5.3. Why Is This a Real Deadlock?

Seeing a thread in `BLOCKED` is not enough to conclude a deadlock. Here, there is a dependency cycle:

1. A can progress only if it acquires B.
2. B can progress only if it acquires A.
3. A keeps holding A while waiting for B.
4. B keeps holding B while waiting for A.
5. Neither thread can release the lock it already holds on its own.

No external condition can break this cycle, so neither thread can make progress.

### 5.4. Coffman Conditions

Deadlocks are commonly described by four conditions that must hold simultaneously:

- **Mutual exclusion:** a resource can be used by only one thread at a time.
- **Hold and wait:** a thread holds one resource while waiting for another.
- **No preemption:** resources cannot be forcibly taken away from their owner.
- **Circular wait:** a cycle of threads exists where each waits for a resource held by another.

Designs reduce deadlock risk by breaking at least one condition—commonly enforcing consistent lock ordering or avoiding holding locks while waiting on other resources.

## 6. Lab C — Thread-Pool Starvation from Waiting on Child Tasks

Not every blocked task is a lock deadlock. Another common failure occurs when workers in a bounded thread pool submit child tasks to the same pool and call `Future.get()`. If all workers are waiting on child tasks, no workers remain to run the child tasks waiting in the queue.

Create `PoolStarvationDemo.java`:

~~~java
import java.util.concurrent.*;

public final class PoolStarvationDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch parentsStarted = new CountDownLatch(2);

        for (int i = 0; i < 2; i++) {
            final int parentId = i;
            pool.submit(() -> {
                parentsStarted.countDown();
                Future<String> child = pool.submit(
                    () -> "child-result-" + parentId
                );
                try {
                    System.out.println(
                        Thread.currentThread().getName()
                        + " waiting for child"
                    );
                    System.out.println(child.get());
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } catch (ExecutionException e) {
                    throw new RuntimeException(e.getCause());
                }
            });
        }

        parentsStarted.await();
        System.out.println("Both parent tasks started");
        // Keep an observation window to capture a thread dump.
        Thread.sleep(15_000);
        pool.shutdownNow();
        pool.awaitTermination(5, TimeUnit.SECONDS);
    }
}
~~~

Run:

~~~bash
javac PoolStarvationDemo.java
java PoolStarvationDemo
~~~

Two workers execute the parent tasks. Each parent submits a child task to the same executor and waits for the child to complete. Because both workers are waiting, child tasks have no worker available to execute them. After 15 seconds, main calls `shutdownNow()` to interrupt the parent tasks and terminate the lab.

### 6.1. Symptoms in the Thread Dump

The thread dump typically shows both pool workers:

- Not `BLOCKED` on a Java business-lock monitor.
- `WAITING` or `TIMED_WAITING` inside `FutureTask.get()`/AQS.
- Stack traces showing the parent task and future wait.
- Executor queue still holding unexecuted child tasks.

This is thread-pool starvation caused by synchronous dependency design, not a monitor deadlock. Thread dumps may print no deadlock summary because no monitor ownership cycle exists.

### 6.2. Why Increasing Pool Size Is Not a General Fix

Raising worker count from two to three might allow one child to run in this simple example. However, if child tasks submit further subtasks and wait, or if concurrent parent tasks exceed pool size, starvation returns.

A better design avoids blocking waits between dependent tasks on the same bounded executor. Use asynchronous composition, separate executors by work type, or structure tasks so they do not submit and block on child tasks.

## 7. Reading Thread Dumps Systematically

A thread dump is a snapshot of thread states, stacks, and partial synchronization details at capture time. One dump helps orient you; multiple dumps taken a few seconds apart reveal whether states are stuck or progressing.

### 7.1. Capturing Dumps with jcmd

~~~bash
jcmd <pid> Thread.print
jcmd <pid> Thread.print -l
~~~

`-l` requests additional lock information on supported JDKs. Check:

~~~bash
jcmd <pid> help Thread.print
~~~

### 7.2. Capturing Dumps with jstack

~~~bash
jstack -l <pid> > thread-1.txt
~~~

On Windows PowerShell:

~~~powershell
jstack.exe -l 12345 | Out-File -Encoding utf8 thread-1.txt
~~~

Capture additional dumps after a short interval:

~~~bash
jstack -l <pid> > thread-2.txt
jstack -l <pid> > thread-3.txt
~~~

Avoid polling at excessively high frequencies. Choose an interval long enough to see whether state changes and record timestamps.

### 7.3. Important Lock Lines

An illustrative dump snippet looks like:

~~~text
"worker-2" #18 prio=5 os_prio=0 tid=0x... nid=0x... waiting for monitor entry
   java.lang.Thread.State: BLOCKED (on object monitor)
        at com.example.Service.update(Service.java:42)
        - waiting to lock <0x00000000abc> (a java.lang.Object)

"worker-1" #17 prio=5 os_prio=0 tid=0x... nid=0x... runnable
   java.lang.Thread.State: RUNNABLE
        at com.example.Service.update(Service.java:38)
        - locked <0x00000000abc> (a java.lang.Object)
~~~

This is simulated output to explain reading:

- `worker-2` is waiting for the monitor with identity `0x...abc`.
- `worker-1` holds that same monitor.
- Stack traces show the call site where the waiter paused and where the owner is executing.

Identities displayed in dumps are VM diagnostic identifiers, not stable addresses across runs. Never compare object IDs across two processes or after object lifecycles change.

### 7.4. Ownable Synchronizers

For `ReentrantLock` or AQS-based synchronizers, `jstack -l` may display an ownable synchronizers section showing which thread owns the synchronizer. Field names and formatting vary across JDKs.

If you only scan for `BLOCKED`, you will miss threads parked waiting on explicit locks. Inspect all of:

- Thread state.
- Stack frames in `LockSupport.park`, AQS, or `ReentrantLock`.
- Ownable synchronizers section.
- Owning thread and waiting threads.

### 7.5. Thread Dumps Are Not CPU Profiles

`RUNNABLE` does not guarantee a thread is actively consuming CPU. It may be in native code or merely ready to run. To find CPU-consuming threads:

1. Use OS tools to find which native thread ID is consuming CPU.
2. Match against `nid` in the thread dump.
3. Capture JFR execution samples or a profiler to locate hot stacks.

## 8. Building a Wait-For Graph

When multiple threads and locks are involved, represent dependencies as a graph:

- Thread nodes: T1, T2, T3.
- Lock/resource nodes: L1, L2, L3.
- Edge thread → lock: thread is waiting for lock.
- Edge lock → thread: lock is held by thread.

Example:

~~~mermaid
flowchart LR
    T1["T1"] -->|"waits for"| L2["L2"]
    L2 -->|"held by"| T2["T2"]
    T2 -->|"waits for"| L3["L3"]
    L3 -->|"held by"| T3["T3"]
    T3 -->|"waits for"| L1["L1"]
    L1 -->|"held by"| T1
~~~

The cycle T1 → L2 → T2 → L3 → T3 → L1 → T1 demonstrates circular wait. When resources are monitors and ownership is fully established, this is strong evidence of a deadlock.

### 8.1. Do Not Confuse a Graph with a Contention Queue

Many threads waiting on one lock may merely be contention if the owner keeps progressing and eventually releases the lock. Deadlock requires an unbreakable cycle. A long queue or many `WAITING` threads alone does not form a deadlock.

### 8.2. Non-Monitor Resources

Wait-for graphs can include:

- Java monitors.
- Explicit locks.
- Semaphores or permits.
- Connection pool slots.
- Thread pool workers.
- Future/task dependencies.
- I/O or remote responses.

Thread dumps may show only part of the graph. To see queues, permits, and remote dependencies, add application metrics and tracing.

## 9. Using JFR to Measure Contention and Blocking

JFR adds a time dimension to thread dumps. Thread dumps give snapshots; JFR reveals recurring events, durations, and stacks over an interval.

Capture a recording:

~~~bash
jcmd <pid> JFR.start name=locking-lab settings=profile duration=2m filename=locking-lab.jfr
~~~

Or control step by step:

~~~bash
jcmd <pid> JFR.start name=locking-lab settings=profile
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=locking-lab filename=locking-lab.jfr
jcmd <pid> JFR.stop name=locking-lab
~~~

Check commands supported on your JDK:

~~~bash
jcmd <pid> JFR.help
jcmd <pid> help JFR.start
~~~

### 9.1. Events to Observe

Event names and thresholds depend on JDK and recording settings. Useful groups include:

| Event Group | Question |
|---|---|
| Java monitor enter/contention | Which threads waited on intrinsic monitors and for how long? |
| Java monitor wait | Which threads called wait and how long did they wait? |
| Thread park | Which threads parked in synchronizers or wait mechanisms? |
| Thread CPU load/execution samples | Which threads consumed CPU and on which stacks? |
| Thread start/end | Is there abnormal thread creation/destruction? |
| Socket/file I/O | Are threads waiting on I/O or holding locks during I/O? |

In JMC, select the time range with elevated latency, filter monitor/park events, sort by duration, and group by thread and stack trace. Correlate events with thread dumps from the same timestamps.

### 9.2. Thresholds and Event Coverage

Some duration events are recorded only when exceeding a threshold. If short contention does not appear, you cannot conclude there is no lock contention. Inspect recording settings, thresholds, and JDK event availability.

The default JFR `profile` does not record every event at every threshold. When finer detail is needed, use controlled custom JFR settings and measure overhead.

### 9.3. Correlation Does Not Prove Causation

Monitor contention rising alongside p99 may be related, yet you still must verify which requests waited, what the lock owner was doing, and whether the critical section lies on the request path. High contention on a background housekeeping monitor may not affect the slow endpoint.

## 10. Analyzing Contention: From Symptom to Root Cause

A practical workflow:

1. Identify the affected endpoint/task and latency-spike time window.
2. Capture thread dumps at least at two or three timestamps.
3. Group threads by state, stack, and lock identity.
4. Identify the most heavily contended monitor/synchronizer.
5. Locate the owner and measure how long it holds the lock.
6. Inspect source code along acquisition and release paths.
7. Check whether the critical section performs I/O, sleeps, logging, callbacks, or calls external code.
8. Correlate with JFR durations, request traces, and pool metrics.
9. Propose the minimal change to shorten lock hold time.
10. Re-measure under the same workload.

### 10.1. Lock Convoy

A lock convoy happens when many threads queue behind a single lock. When the owner releases it, the next thread acquires it, runs a long critical section, and remaining threads keep waiting. Queueing reduces throughput and raises latency.

If a critical section holds a lock for 20 ms, a single monitor cannot allow multiple threads to execute that protected code in parallel. Increasing thread count lengthens the queue without increasing throughput.

### 10.2. Overly Broad Critical Sections

Operations that generally should not sit inside a synchronized block unless state protection requires it:

- Network calls.
- File I/O.
- Database queries.
- Sleeps or waiting on futures.
- Heavy serialization/compression.
- Callbacks into uncontrolled external code.

Holding a lock while waiting on external resources extends ownership time and can trigger cascading blocking.

### 10.3. Lock Granularity

A single global lock is simple to reason about, yet it can serialize all operations. Consider:

- Partitioning locks by key or shard.
- Using concurrent collections.
- Using immutable snapshots with atomic references.
- Shrinking the protected state.
- Moving heavy work outside the critical section.

Lock striping increases concurrency at the cost of added complexity; test carefully for race conditions and lock ordering.

## 11. Resolving Deadlocks with Lock Ordering

A common fix is defining a global ordering for locks. Every code path must acquire multiple locks in the exact same order.

Example transferring money between two accounts:

~~~java
final class Account {
    final long id;
    long balance;

    Account(long id, long balance) {
        this.id = id;
        this.balance = balance;
    }
}

static void transfer(Account from, Account to, long amount) {
    Account first = from.id < to.id ? from : to;
    Account second = from.id < to.id ? to : from;

    synchronized (first) {
        synchronized (second) {
            if (from.balance < amount) {
                throw new IllegalStateException("Insufficient funds");
            }
            from.balance -= amount;
            to.balance += amount;
        }
    }
}
~~~

Because every transfer locks accounts in ascending ID order, two threads transferring in opposite directions still follow the same lock order. This breaks circular wait in this design.

Preconditions: IDs must be unique and immutable; every code path acquiring account locks must follow the same ordering. If a third lock is involved, it must also belong to the global order.

### 11.1. Using tryLock with Timeouts

With `ReentrantLock`, you can attempt lock acquisition within a time limit:

~~~java
boolean firstLocked = false;
boolean secondLocked = false;
try {
    firstLocked = firstLock.tryLock(200, TimeUnit.MILLISECONDS);
    if (!firstLocked) {
        return false;
    }

    secondLocked = secondLock.tryLock(200, TimeUnit.MILLISECONDS);
    if (!secondLocked) {
        return false;
    }

    performUpdate();
    return true;
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return false;
} finally {
    if (secondLocked) {
        secondLock.unlock();
    }
    if (firstLocked) {
        firstLock.unlock();
    }
}
~~~

Timeouts prevent indefinite waits and allow releasing previously acquired locks. They do not replace lock ordering: multiple threads timing out and retrying in lockstep can cause livelock or starvation. Add backoff, retry caps, and metrics.

### 11.2. Avoiding Holding Locks While Waiting

Never hold a monitor across network calls or future waits. If external data is required:

1. Read/prepare external data outside the lock.
2. Enter a short critical section to check and update state.
3. Exit the lock.
4. Send notifications or perform I/O after releasing the lock if semantics allow.

Preserve state invariants; never move code outside a lock mechanically if doing so introduces a race condition.

## 12. Resolving Thread-Pool Starvation

For parent/child tasks, avoid holding a worker while synchronously waiting on child tasks in the same bounded executor.

### 12.1. Using Asynchronous Composition

Example with `CompletableFuture`:

~~~java
CompletableFuture<String> child =
    CompletableFuture.supplyAsync(this::computeChild, executor);

CompletableFuture<Result> result =
    child.thenApply(this::combine);
~~~

Callbacks form a pipeline instead of blocking a worker in `get()`. Pay attention to which executor is supplied and whether callbacks block; `thenApplyAsync` with an explicit executor controls where callbacks run.

### 12.2. Separating Executors by Work Type

You can separate:

- CPU-bound tasks into a CPU-sized pool.
- Blocking I/O tasks into an executor designed for blocking.
- Scheduled tasks into a dedicated scheduler.
- Child tasks into an executor with explicit capacity/lifecycle.

Pool isolation reduces cross-impact, though it does not automatically prevent deadlocks across executors if they wait on each other.

### 12.3. Bounded Queues and Backpressure

Unbounded queues can turn starvation into memory growth. Use bounded-capacity queues, suitable rejection policies, timeouts, and admission control. Under overload, controlled rejection or deferral is usually better than accumulating unbounded unrunnable tasks.

## 13. Other Wait States to Recognize

Not every blocked task is caused by a Java lock.

| Common Stack/State | Possibility | Additional Data |
|---|---|---|
| `BLOCKED` at `synchronized` | Monitor contention | Owner, lock identity, multiple dumps |
| `WAITING` in `FutureTask.get` | Waiting on task/future | Executor active count and queue |
| `WAITING` in `LockSupport.park` | Explicit lock, condition, or queue | Ownable synchronizers, JFR park |
| `WAITING` at `Object.wait` | Waiting on notify/condition | Producer/consumer protocol |
| `TIMED_WAITING` at `sleep` | Intentional delay or retry/backoff | Timers, retry policies |
| `RUNNABLE` in native socket read | Likely waiting on I/O in native layer | JFR I/O, OS/network metrics |
| Thread pool worker with no task | Normal idle state | Queue depth and active count |

### 13.1. Object.wait and notify

When calling `wait()`, the thread must own the monitor; it then releases the monitor and enters wait state. Upon notification, the thread must re-acquire the monitor before continuing.

Never use `if` to check the condition before `wait()`; use a `while` loop because spurious wakeups can occur and the condition may no longer hold when the thread reacquires the monitor:

~~~java
synchronized (lock) {
    while (!condition) {
        lock.wait();
    }
    consume();
}
~~~

### 13.2. I/O Blocking

Threads waiting on sockets or files do not necessarily appear as `BLOCKED`. Inspect native stacks, JFR I/O events, socket metrics, timeouts, and downstream servers. If a thread holds a monitor while waiting on I/O, an I/O slowdown can cascade into lock contention.

## 14. From Thread Dump to Fix: Case Study

Suppose an API updating two accounts experiences rising p99 and occasional timeouts.

### Initial Evidence

- Thread dumps 1 and 2 both show `transfer-17` waiting on account B's monitor.
- `transfer-09` holds account B's monitor and waits on account A's monitor.
- Another thread holds A and waits on B.
- JFR shows monitor contention duration rising in the same time range.

### Analysis

Two code paths lock accounts in different orders. A cycle exists:

~~~text
transfer-09: holds B -> waits for A
transfer-17: holds A -> waits for B
~~~

This is a deadlock, not merely a slow lock holder. If many threads waited on B while the owner kept progressing, that would be contention.

### Fix

Standardize lock acquisition order by ascending account ID across all transfers. Add concurrent tests running A→B and B→A transfers with timeouts to catch stalls.

### Verification

- Run repeated high-concurrency workloads.
- Capture multiple thread dumps under high load.
- Confirm no monitor ownership cycles remain.
- Measure monitor contention duration and request p99.
- Verify account balances and business invariants after tests.

Do not merely confirm timeouts disappeared; verify data correctness after synchronization changes.

## 15. Capstone Practice Scenario

Execute in sequence:

### Step 1: Run the Lock Contention Demo

Compile and run `LockContentionDemo`. While running, capture at least two thread dumps a few seconds apart. Record the owning thread, waiting threads, and monitor identity.

### Step 2: Run the Deadlock Demo

Run `DeadlockDemo`. Capture a thread dump within the observation window. Draw the wait-for graph and identify the cycle. Record the deadlock summary if printed by the JVM.

### Step 3: Run the Pool Starvation Demo

Run `PoolStarvationDemo`. Identify parent tasks waiting on futures and unexecuted child tasks. Explain why no monitor deadlock exists.

### Step 4: Capture JFR

Re-run the contention demo with JFR recording enabled. In JMC:

- Select the time range where workers contend for the lock.
- Filter monitor contention/park events.
- Sort by duration.
- Group by thread and stack.
- Correlate with thread dumps.

### Step 5: Apply Fixes

- For contention: shrink the critical section and remove sleeps/I/O from inside the lock.
- For deadlock: enforce consistent lock ordering.
- For pool starvation: eliminate synchronous child waits or separate executors.

### Step 6: Re-Run the Same Workload

Hold worker count, iteration count, inputs, and environment identical to baseline. Compare:

- Completion time.
- Throughput.
- p95/p99 latency if measuring requests.
- Count and duration of `BLOCKED`/parked threads.
- Queue depth/active workers.
- Deadlock detection.
- Data correctness.

## 16. Evidence and Decision Matrix

| Evidence | Possible Interpretation | Next Action |
|---|---|---|
| Multiple threads BLOCKED on same monitor, owner progresses | Contention | Measure hold time, shrink critical section |
| Cycle of threads holding/waiting on monitors | Deadlock | Standardize lock ordering or change protocol |
| Pool workers WAITING in Future.get, child tasks in queue | Pool starvation | Do not block workers waiting on same-pool tasks |
| Thread parked long while pool queue is empty | Possibly normal condition/lock wait | Inspect stack and protocol |
| Thread RUNNABLE on same stack across dumps, high CPU | Likely compute loop / hot path | JFR execution samples / profiler |
| Thread RUNNABLE in native socket read, low CPU | Likely I/O wait | JFR I/O and downstream telemetry |
| High contention duration while p99 stays flat | Lock may not lie on the critical path | Map request path before optimizing |

## 17. Diagnostic Mistakes

- Concluding deadlock solely because a thread is `BLOCKED`.
- Concluding a thread is burning CPU solely because its state is `RUNNABLE`.
- Capturing only one thread dump and inferring a persistent stall.
- Failing to identify the lock owner.
- Confusing `ReentrantLock` parking with monitor `BLOCKED`.
- Reading thread dumps while ignoring executor queues and future dependencies.
- Increasing thread pool size without checking task dependencies.
- Holding locks while calling networks, databases, or uncontrolled callbacks.
- Fixing lock ordering on one path while missing another code path.
- Using timeouts with tight retries, causing livelock.
- Enabling dense JFR events without accounting for overhead and event thresholds.
- Verifying only that timeouts vanished without checking data invariants.

## 18. Before-and-After Checklist

### Before Fixing

- [ ] Identified process, JDK, and workload.
- [ ] Recorded symptom timestamps and affected requests/tasks.
- [ ] Captured at least two timestamped thread dumps.
- [ ] Identified thread states, stacks, and lock owners.
- [ ] Checked ownable synchronizers if using explicit locks.
- [ ] Checked executor active count, queue depth, and task dependencies.
- [ ] Captured JFR if durations, stacks, and timelines are needed.
- [ ] Drew a wait-for graph if deadlock is suspected.
- [ ] Distinguished contention, deadlock, starvation, and I/O waits.

### After Fixing

- [ ] Re-ran identical workload and concurrency.
- [ ] Confirmed no deadlock cycles remain.
- [ ] Confirmed lock hold/wait durations decreased.
- [ ] Confirmed worker pool executes child tasks.
- [ ] Verified timeout, interruption, and cancellation behavior.
- [ ] Verified data invariants and checked for race conditions.
- [ ] Compared throughput, p95/p99, and error rates.
- [ ] Verified queues do not grow unboundedly.
- [ ] Preserved thread dumps/JFR and documented test configuration.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| BLOCKED and WAITING are the same | BLOCKED typically waits on an intrinsic monitor; WAITING waits on a condition/event |
| Every WAITING thread indicates a problem | Idle workers or threads awaiting queues can be normal |
| Many threads waiting on one lock is a deadlock | It may just be contention if the owner keeps progressing |
| Deadlocks always drive high CPU | Deadlocked threads typically consume negligible CPU |
| No deadlock summary in thread dump means no deadlock | There may be logical/resource deadlocks not caught by the detector |
| Waiting on ReentrantLock always shows BLOCKED | It commonly shows WAITING/park via AQS |
| Future.get is a monitor deadlock | It can cause task dependency stalls or pool starvation |
| Adding more workers always fixes starvation | Parent tasks can still occupy the whole pool even if larger |
| tryLock timeout eliminates all deadlocks | Un-backed-off retries can cause livelock; lock ordering is still needed |
| Thread dumps measure CPU time accurately | Use OS metrics/JFR profilers to measure CPU |
| One dump suffices to prove a thread is stuck | Multiple snapshots establish whether state progresses |
| Removing synchronized always makes apps faster | It can introduce race conditions and corrupt invariants |

## Takeaways

Lock contention occurs when multiple threads compete for one lock; deadlock is a dependency cycle leaving participating threads unable to progress; task blocking and thread-pool starvation can happen without any monitor deadlock. Always read thread states alongside stack traces, lock owners, and executor queues. `BLOCKED` points to intrinsic monitors; `WAITING`/park can stem from futures, explicit locks, or conditions; `RUNNABLE` alone does not prove CPU-bound execution.

Controlled reproduction sharpens pattern recognition: hold one monitor for long stretches to see contention, lock two monitors in opposite orders to trigger deadlock, and block bounded-executor parents on children to cause pool starvation. Capture multiple thread dumps, use `jstack -l`/`jcmd Thread.print -l`, JFR, and JMC to correlate events with incident timestamps. Remediate using lock ordering, short critical sections, sound timeouts/backoff, asynchronous composition, and backpressure. After fixing, re-run the exact workload and verify thread progress, latency/throughput, and data correctness.
