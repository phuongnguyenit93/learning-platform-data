# Concurrency and Parallelism: The Role of Execution Threads

In asynchronous programming, multiple pieces of work can make progress without the program having to wait for each one to finish. However, the coexistence of multiple tasks does not mean they actually run at the exact same instant. To design reactive pipelines properly, it is essential to distinguish **concurrency** from **parallelism**, and to understand how execution threads determine which task runs where and when.

This topic belongs to the **Asynchronous Programming** chapter of REACTIVE_PROGRAMMING. When working with event streams, Publisher–Subscriber, Mono, and Flux, we typically describe the *data flow* using operators and control *where execution happens* using schedulers. Those two parts are closely related but are not the same concept: a pipeline can be asynchronous without running in parallel, and switching to another thread does not automatically make every calculation faster.

## How Are Concurrency and Parallelism Different?

**Concurrency** is the ability to manage multiple tasks making progress within the same time span. A scheduler may interleave their execution: task A runs a portion, yields the CPU to wait on I/O, and then task B runs. Tasks can overlap in time even if at any single instant only one task uses a CPU core.

**Parallelism** is executing multiple tasks at the exact same instant, typically across multiple CPU cores or multiple processors. Parallelism is one way to implement concurrency, but concurrency does not require parallelism.

| Aspect | Concurrency | Parallelism |
|---|---|---|
| Meaning | Multiple tasks making progress together | Multiple tasks executing at the same instant |
| CPU | Can interleave on a single core | Usually uses multiple cores |
| Common goal | Organizing multiple activities, waiting on I/O efficiently | Increasing computational throughput |
| Challenges | Coordination, shared state, event ordering | Resource contention, synchronization, coordination overhead |
| Example | One thread handling network responses sequentially as each becomes ready | Multiple threads computing independent partitions of a dataset |

Imagine a service that needs to call three independent APIs. If you send the second request only after the first replies, and then send the third, wait times add up. If you send all three upfront and handle each response as it arrives, the requests progress concurrently. That does not necessarily require three CPU cores: most of the time the tasks are waiting on the network. Conversely, if you need to encrypt three large blocks of data, splitting the computation into independent parts and running them across multiple cores can achieve true parallelism.

## What Is an Execution Thread?

A thread is the unit of execution scheduled by the operating system or runtime. A thread has its own call stack and control flow; multiple threads within the same process usually share the heap and process resources. As a result, they can coordinate through shared objects, yet can also cause race conditions if reading and writing state without proper synchronization.

A **thread** is not synonymous with a **task**. A task is logical work, such as fetching a customer profile or computing an order total. A thread is where that work executes. One thread can handle multiple tasks sequentially; a task can also resume on another thread if the execution model permits. In reactive systems, schedulers usually manage a group of threads and decide where signals are processed.

Java platform threads are typically tied to relatively expensive operating system resources. Consequently, creating a new thread for every event or every request can put pressure on memory, the OS scheduler, and context switching. Thread pools reuse a finite number of threads to handle many tasks. For long-waiting I/O, a non-blocking model allows a single thread to serve many waiting work streams without being held inside a blocking call.

Java also provides virtual threads starting in Java 21, which are lightweight threads managed by the JVM. They make imperative blocking code easier to scale for many concurrent I/O tasks. Virtual threads do not automatically make a single-threaded computation run in parallel; parallelism still depends on core count and how work is partitioned. Nor do they replace managing connection limits, external service limits, or finite-capacity resources.

## Concurrency in a Reactive Pipeline

In Reactive Streams, a Publisher emits signals to a Subscriber according to the contract; Project Reactor's Mono and Flux provide familiar Publisher types. Declaring a chain of operators does not mean each operator creates its own thread. Without a scheduler-switching boundary, steps normally continue on whichever thread emitted the signal. That thread might be the thread that called `subscribe`, the source's emission thread, or a thread used by an upstream operator.

This has two practical consequences:

- A blocking operation in a pipeline can tie up the thread emitting signals. If that is a shared event thread, other tasks can also slow down.
- Adding threads and switching schedulers has overhead. Only switch when there is a clear reason, such as isolating blocking I/O or performing independent computations that can benefit from multiple cores.

### Example: A Chain Running Synchronously on the Calling Thread

```java
import reactor.core.publisher.Flux;

public class ConcurrencyExample {
    public static void main(String[] args) {
        Flux.range(1, 3)
            .map(number -> {
                System.out.println(
                    "value=" + number + ", thread=" + Thread.currentThread().getName()
                );
                return number * 10;
            })
            .subscribe(value -> System.out.println("result=" + value));
    }
}
```

With a synchronous `Flux.range` source and no scheduler-switching operator, the `map` operations and consumer usually run on the thread that calls `subscribe`. Exact thread names depend on how the program is launched, but the steps in the example do not automatically hop to another pool just because they are inside a Flux.

### Example: Isolating a Blocking Operation

When you must call a blocking API or a legacy library that does not support reactive execution, you can shift that work onto `boundedElastic`:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> profile = Mono.fromCallable(() -> legacyClient.loadProfile("user-42"))
    .subscribeOn(Schedulers.boundedElastic());

profile.subscribe(
    value -> System.out.println("Loaded: " + value),
    error -> System.err.println("Load failed: " + error.getMessage())
);
```

`fromCallable` defers the call until subscription occurs. `subscribeOn` specifies the scheduler used to initiate execution of the source portion of the chain; here the blocking call runs on a bounded scheduler meant for work that may block. This prevents tying up sensitive event threads, though it does not turn a blocking API into non-blocking. You still need timeouts, concurrency limits, and error handling tailored to the downstream service.

### Example: Processing Elements on a Parallel Scheduler

For independent CPU-bound computations, `parallel` combined with `runOn` can distribute rails onto a parallel scheduler:

```java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux.range(1, 8)
    .parallel()
    .runOn(Schedulers.parallel())
    .map(ConcurrencyExample::cpuIntensiveCalculation)
    .sequential()
    .subscribe(System.out::println);
```

`parallel()` splits the stream into rails; `runOn` specifies the scheduler executing the rails; `sequential()` merges the results back into a Flux. Emission order after merging should not be assumed to match input order. If each calculation depends on a prior result or mutates shared state, splitting rails can alter behavior or introduce synchronization bugs. Only use this approach when the work is sufficiently independent and the splitting/merging overhead is smaller than the gain.

## `subscribeOn` and `publishOn` Control Threads at Different Points

Two common operators in Reactor are `subscribeOn` and `publishOn`:

| Operator | Primary Effect | How to Read It in a Pipeline |
|---|---|---|
| `subscribeOn(scheduler)` | Controls the scheduler used for subscription and starting source emission | Place near the source to state clearly where the source should start running |
| `publishOn(scheduler)` | Shifts processing of downstream signals starting from the operator's position | Creates a thread-switching boundary for subsequent steps |

The following example illustrates that boundary:

```java
Mono.just("order-17")
    .doOnNext(id -> log("source", id))
    .publishOn(Schedulers.parallel())
    .map(id -> enrichOrder(id))
    .doOnNext(id -> log("after publishOn", id))
    .subscribe();
```

Steps before `publishOn` handle signals on the upstream emission thread; steps after it are scheduled on the chosen scheduler. `publishOn` does not force each element onto its own thread, nor does it guarantee an element always gets a brand-new thread. Schedulers typically reuse threads from a pool.

If you place `subscribeOn` in multiple positions, remember that it affects subscription to the source and does not create a downstream boundary like `publishOn`. In most pipelines, a single `subscribeOn` near the source suffices to express intent. Both operators can be combined when you need to control where the source starts and where downstream processing continues, provided each boundary has a specific reason.

## Choosing an Execution Model by Workload Type

| Workload Type | Characteristics | Selection Direction |
|---|---|---|
| Non-blocking I/O | Waits on sockets or events without holding a thread while waiting | Keep an event-driven model; avoid unnecessary scheduler switches |
| Blocking I/O | Call holds the thread until completion | Isolate with `boundedElastic` or consider virtual threads in a suitable architecture |
| CPU-bound | Continuously consumes CPU, can be split into independent chunks | Consider `Schedulers.parallel()` or an executor bounded by CPU capacity |
| Sequential by lock or state | Operations must stay ordered or update shared state together | Preserve sequentiality at needed boundaries; design explicit synchronization if sharing state |

Do not pick a scheduler solely by name. Check whether the task is blocking, CPU-intensive, order-sensitive, and what limits downstream resources impose. For instance, offloading thousands of blocking calls onto an unbounded pool can exhaust database connections even as thread count grows. A scheduler only coordinates execution; it does not automatically provide backpressure at every boundary and does not replace application concurrency limits.

## Common Design Mistakes

**Equating asynchronous with parallel.** An API returning `Mono` or `Flux` does not mean work runs across multiple threads. Identify the signal-emitting source and scheduler boundaries before drawing conclusions about execution threads.

**Blocking the event-loop thread.** Calling `block()`, `Thread.sleep()`, or a blocking library inside a callback running on an event thread can stall many requests. Prefer non-blocking APIs; if you must use a blocking library, isolate the exact call site and bound in-flight tasks.

**Creating too many threads or pools.** Every pool carries overhead and its own limits. Creating a new scheduler per request makes lifecycle management difficult and wastes resources. Use appropriate shared schedulers, and manage disposal if the application creates custom schedulers.

**Assuming order under parallel processing.** Elements may finish in a different order than the input. If business rules require ordering, choose order-preserving operators and strategies or design an explicit sorting/merging step.

**Sharing mutable state.** Multiple rails or threads writing to the same `ArrayList`, counter, or mutable object can cause race conditions. Prefer immutable transformations, collect results within the pipeline, or use proper synchronization primitives when sharing is genuinely necessary.

**Increasing concurrency without load limits.** Many concurrent tasks can overload external services. Use concurrency limits, timeouts, controlled retries, and backpressure at boundaries supporting Reactive Streams.

## How to Observe and Verify

When investigating a pipeline, log thread names at key points using `Thread.currentThread().getName()` or `doOnNext` with logging. Place logs before and after `publishOn`, inside the source, and inside subscription callbacks to spot thread-switching boundaries. For performance problems, measure wait times, CPU usage, active task counts, queue depths, and end-to-end latency; looking only at thread count is insufficient to conclude a system is healthy.

A practical way to verify a design is to start from business questions: can tasks run independently, must order be preserved, is anything blocking, and which resources are bounded? Then pick a scheduler or stay on the current thread, and measure behavior under representative load. Measured results tell you whether switching schedulers improved throughput or merely added context-switching overhead.

## Self-Check

1. An application sends 100 concurrent non-blocking HTTP requests on a single event loop. Is this parallelism? Explain based on thread count and wait time.
2. An independent image calculation is split into four parts and executed across four cores. What characteristic makes this parallelism?
3. Why should a blocking JDBC call be isolated from the event thread in a reactive pipeline?
4. In a pipeline with `publishOn`, how are downstream operators affected? What does `subscribeOn` solve differently?
5. When using `parallel()` and `runOn`, why should you not assume results will be emitted in the exact input order?

Once you distinguish logical tasks from execution threads and recognize where a pipeline switches schedulers, you can choose the right model for I/O and CPU computation, avoid blocking event-processing threads, and keep load under better control.
