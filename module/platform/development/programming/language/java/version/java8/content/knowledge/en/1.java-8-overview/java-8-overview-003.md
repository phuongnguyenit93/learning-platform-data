# Concurrency and Parallelism in Java 8

## Learning Objectives

After this lesson, you will be able to distinguish **concurrency** from **parallelism**, recognize how they relate to threads, tasks, asynchrony, and data safety, explain why two tasks can both make progress on a single CPU core without actually running at the same instant, and choose the right Java tool based on workload characteristics.

## 1. How Do the Two Concepts Differ?

**Concurrency** is the ability of a system to manage multiple tasks whose lifetimes or progress overlap. The system can pause task A, switch to B, and return to A, as long as each task has an opportunity to advance. Concurrency focuses on **how work is structured and coordinated**.

**Parallelism** is the actual execution of two or more tasks **at the exact same moment**, typically on different CPU cores or independent processing resources. Parallelism focuses on **physical simultaneous execution**, usually to reduce runtime for work that can be split.

A system can have concurrency without parallelism. For example, a single thread processes short steps of two requests alternately: A1, B1, A2, B2. Both requests make progress within the same time window, yet at any single instant only one step executes. Conversely, when two CPU cores execute step A and step B at the exact same time, the system exhibits both parallelism and concurrency.

Comparison table:

| Perspective | Concurrency | Parallelism |
| --- | --- | --- |
| Primary question | How can multiple tasks make progress and coordinate together? | How can multiple computations run together to increase compute throughput? |
| Requires multiple CPU cores? | No. A single core can switch back and forth between tasks. | True simultaneous CPU execution requires independent processing resources. |
| Requires multiple Java threads? | Not necessarily; an event loop can also interleave multiple tasks. | Usually uses multiple threads/workers for independent CPU work in Java. |
| Typical challenges | Scheduling, waiting, coordination, shared state, responsiveness. | Work partitioning, load balancing, coordination overhead, resource contention. |
| Typical outcome | Can improve responsiveness or serve multiple requests. | Can reduce runtime for a divisible compute workload. |
| What is not guaranteed | Does not guarantee execution across multiple cores. | Does not guarantee faster execution, especially when tasks are tiny or interdependent. |

Timeline visualization (each cell represents a time slice; diagram is conceptual):

~~~text
One worker:      | A1 | B1 | A2 | B2 |          (interleaved, not simultaneous)
Worker 1:        | A1 | A2 | A3 |                 (can run in parallel)
Worker 2:        | B1 | B2 | B3 |
                   time  ──────────>
~~~

In the first row, each job must be broken into handoff-ready steps. If one step hogs the CPU for too long without yielding, a single worker can still starve the other job. In the last two rows, two workers are eligible to run on different cores; the OS and actual hardware resources determine whether they truly execute in parallel.

## 2. Distinguishing from Multithreading, Asynchrony, and Non-Blocking

These terms are related but not interchangeable:

- **Task:** a unit of work to complete, such as handling a request or summing a sequence of numbers.
- **Thread:** an execution unit schedulable by the OS/JVM. Multiple Java threads enable concurrency and can achieve parallelism on multi-core machines; thread count does not equal CPU core count.
- **Asynchronous:** the caller initiates work and can move on to other things before obtaining the result. Asynchrony describes how **result delivery timing** is coordinated, and does not by itself claim parallel execution.
- **Non-blocking:** a call or mechanism that can proceed without waiting by occupying a thread at a wait point. Not every asynchronous API is non-blocking; for instance, an asynchronously launched task might still perform blocking I/O inside a worker.
- **Multithreading:** using multiple threads. A multithreaded program may still be time-sliced on one core or serialized by locks.

Example: `CompletableFuture.supplyAsync(...)` in Java 8 can schedule a task so the caller can continue; whether that task runs in parallel with another depends on the executor, worker count, CPUs, and load. `CompletableFuture` is not a speed guarantee. Both `Future.get()` and `CompletableFuture.join()` are points where a thread may have to wait for the result.

Likewise, serving two HTTP requests interleaved is concurrency; splitting two independent calculations across two cores is an opportunity for parallelism. A real-world service typically needs **both**: managing many active requests concurrently while applying controlled parallelism to suitable stages.

## 3. Java 8: Concurrency on One Worker by Splitting Steps

The snippet below illustrates how two logical jobs make progress together when only one worker exists. Each step is queued as a separate task; no two steps run simultaneously. This is a simple model to make interleaving visible, not a scheduler preempting a running method on its own.

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class InterleavingDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService worker = Executors.newSingleThreadExecutor();

        try {
            List<Future<?>> steps = Arrays.asList(
                worker.submit(() -> System.out.println("A: step 1")),
                worker.submit(() -> System.out.println("B: step 1")),
                worker.submit(() -> System.out.println("A: step 2")),
                worker.submit(() -> System.out.println("B: step 2"))
            );

            for (Future<?> step : steps) {
                step.get(); // Wait for each step to complete and surface any errors.
            }
        } finally {
            worker.shutdown();
        }
    }
}
~~~

Save as `InterleavingDemo.java` and run:

~~~bash
javac -encoding UTF-8 InterleavingDemo.java
java InterleavingDemo
~~~

Output:

~~~text
A: step 1
B: step 1
A: step 2
B: step 2
~~~

With `newSingleThreadExecutor()`, accepted tasks run sequentially in queued order. Jobs A and B interleave **because the developer explicitly split them into steps**. If A were submitted as a single long task, B would wait for A; merely creating an `ExecutorService` does not turn a long synchronous block into a yieldable workflow.

Key takeaway: concurrency is a property of **structuring work progress**, not a race to spawn as many threads as possible.

## 4. Java 8: Creating Parallelism Opportunities for Independent CPU Work

When work can be divided into independent parts, two workers allow those parts to run on different cores. For example, summing squares from 1 to 100,000 split into two halves:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ParallelWorkDemo {
    private static long sumSquares(long from, long to) {
        long sum = 0L;
        for (long i = from; i <= to; i++) {
            sum += i * i;
        }
        return sum;
    }

    public static void main(String[] args) throws Exception {
        long n = 100_000L;
        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            Future<Long> left =
                workers.submit(() -> sumSquares(1L, n / 2));
            Future<Long> right =
                workers.submit(() -> sumSquares(n / 2 + 1, n));

            long combined = left.get() + right.get();
            long sequential = sumSquares(1L, n);

            System.out.println("Results match: " + (combined == sequential));
        } finally {
            workers.shutdown();
        }
    }
}
~~~

Save as `ParallelWorkDemo.java` and run:

~~~bash
javac -encoding UTF-8 ParallelWorkDemo.java
java ParallelWorkDemo
~~~

Output:

~~~text
Results match: true
~~~

The two `submit` calls send two independent pieces of work to an executor with up to two workers; `Future.get()` waits for each half to return or fail. Only the calling thread adds the two results, so there is no shared sum variable mutated by workers. This example proves **correctness of splitting and combining**, not that it ran faster: tiny workloads can incur more scheduling overhead than benefit, and core count/system load affects actual speed. To compare performance, measure with JVM warmup, multiple iterations, identical datasets, and preferably a microbenchmarking tool like JMH.

A test using `Thread.sleep(...)` measures only overlapping wait times, **not** proof that the CPU computes twice as fast.

## 5. Correctness First, Optimization Second

When multiple threads access shared data, concurrency can introduce a **race condition**: results depend on operation ordering. For example, `counter++` involves reading, incrementing, and writing; two threads can read the same value and lose an increment. Declaring `volatile` ensures update visibility in appropriate situations, but **does not make `counter++` atomic**.

Example using `AtomicInteger` for safe counting:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class SafeCounterDemo {
    public static void main(String[] args) throws Exception {
        AtomicInteger counter = new AtomicInteger(0);
        ExecutorService workers = Executors.newFixedThreadPool(2);

        Runnable increment = () -> {
            for (int i = 0; i < 100_000; i++) {
                counter.incrementAndGet();
            }
        };

        try {
            Future<?> first = workers.submit(increment);
            Future<?> second = workers.submit(increment);
            first.get();
            second.get();
            System.out.println("Total increments: " + counter.get());
        } finally {
            workers.shutdown();
        }
    }
}
~~~

Save as `SafeCounterDemo.java` and run:

~~~bash
javac -encoding UTF-8 SafeCounterDemo.java
java SafeCounterDemo
~~~

Output:

~~~text
Total increments: 200000
~~~

Both workers share `counter`, and `incrementAndGet()` updates it atomically. `Future.get()` both surfaces task exceptions (if any) and establishes a happens-before relationship ensuring visibility of completed work under `java.util.concurrent` memory rules. Conversely, replacing `incrementAndGet()` with a regular read-then-write can lose increments; do not write tests expecting a specific wrong number because scheduling varies.

When designing, prefer **not sharing mutable state**: partition input data, let each worker produce its own result, and combine at a well-defined point. When sharing is necessary, use appropriate constructs like `AtomicInteger`, `ConcurrentHashMap`, `synchronized`, or `Lock` scoped to the exact operations needing protection. These tools ensure correctness when used properly, though by themselves they do not make an application faster.

Remaining risks: two tasks acquiring locks in opposite order can cause deadlock; too many CPU-bound workers increase context switching; many I/O-blocking tasks on a small pool cause starvation; and data dependencies between parts can prevent parallelism from paying off.

## 6. Choosing Tools by Workload Type

**CPU-bound work** (compression, computation, independent data processing): check whether the dataset can be partitioned; use a worker count suited to CPU capacity, minimize shared data, and benchmark speed only after verifying correctness. `ExecutorService`, `ForkJoinPool`, and parallel stream operations are available in Java 8. Never assume `parallelStream()` always beats `stream()`: for small data, lightweight operations, poorly splittable sources, or stateful processing, coordination costs can outweigh gains.

**I/O-bound work** (network calls, reading data, waiting on external services): the goal is usually serving more requests while others are waiting. Java 8 provides `ExecutorService`, `CompletableFuture`, and case-specific async I/O APIs. Use bounded pools, timeouts, backpressure/queue limits, and explicit error handling; spawning huge numbers of threads will not fix bottlenecks in a database or downstream service.

**Dependent task chains**: if B needs A's result, that dependency must wait; adding workers will not produce B's input sooner. With `CompletableFuture`, methods like `thenApply` chain result processing; `thenCombine` merges independent results. Distinguish `*Async` variants from non-Async ones, and pay attention to which executor is used. Do not call `get()`/`join()` prematurely and accidentally block the caller right where the task was created.

**Note on modern Java environments:** Java 8 is the context of these examples, while the principles still apply to newer JDKs. Virtual threads in Java 21+ offer a modern option for high-concurrency I/O-waiting tasks, yet they do not create extra CPU cores or speed up CPU-bound code; nor are they a Java 8 API. On newer JVMs, evaluate tools suited to your deployment version instead of assuming every problem needs a traditional thread pool.

## 7. Misconceptions to Avoid

1. **"Two threads mean parallelism."** Not necessarily: the machine may interleave them, or one thread may be waiting on a lock or I/O.
2. **"Concurrent means simultaneous."** In programming, progress windows can overlap while execution steps remain sequential.
3. **"Asynchronous means non-blocking and running on another core."** These are independent properties; inspect the specific API and executor.
4. **"More threads mean faster execution."** Extra threads increase overhead, contention, and memory pressure; proper worker sizing depends on CPU, I/O, and system limits.
5. **"`parallelStream()` is safe for any operation."** Side effects on `ArrayList`, `HashMap`, or shared accumulators can be unsafe; prefer stateless transformations and proper collectors.
6. **"`volatile` solves all race conditions."** `volatile` does not make read–modify–write sequences atomic.
7. **"One fast run proves speedup."** Measurements depend on JIT, GC, data size, hardware, and background tasks; verify correctness before benchmarking.
8. **"`Future.get()` just retrieves a value."** The call can block, throw exceptions, and act as a synchronization barrier; where you call it affects task overlap.

## 8. Practice Scenarios and Self-Check

**Scenario A.** An application on a single CPU core receives two requests. While the first waits on the network, the application processes the second. This demonstrates **concurrency**; there is not enough evidence to claim two CPU segments run in parallel.

**Scenario B.** A calculation splits into two completely independent halves, runs on two CPU cores, and combines into the exact sequential result. This applies **parallelism**; actual speedup still depends on the non-divisible fraction and coordination overhead.

**Scenario C.** One task appends elements to an `ArrayList` while another reads or modifies the same list without coordination. Whether the system has one core or many, incorrect results can occur due to unsynchronized shared state.

**Hands-on practice:**
1. In `InterleavingDemo`, change the submission order to A1, A2, B1, B2. Observe how interleaving changes with the same single worker. Then try combining A1 and A2 into one task and explain why the worker does not switch to B between the two statements.
2. In `ParallelWorkDemo`, increase `n` to a larger value that still keeps the sum of squares within `long` range. Compare splitting into 1, 2, and more parts; verify results match the sequential version before measuring.
3. In `SafeCounterDemo`, explain why calling `get()` on both futures before reading `counter` verifies completion of the total, and why `AtomicInteger` is required when updating one variable concurrently.

**Review questions:** Can a single-core CPU system be concurrent? **Yes**, by time-slicing or interleaving steps. Do two pending `Future`s prove two CPUs are running in parallel? **No**. Does increasing thread count make a single database query faster? **Not by default**; the bottleneck may be the query or the database server.

## Key Takeaway

**Concurrency = managing multiple tasks in progress. Parallelism = executing multiple tasks genuinely at the same time.** Concurrency aids organization and responsiveness; parallelism can increase compute throughput. In Java, identify whether work is dependent or independent, CPU-bound or I/O-bound, and whether state is shared—then pick the appropriate executor/tool and verify correctness before benchmarking performance.