# Concurrency Differs from Splitting Data for Parallelism

## Two concepts often called by the wrong name

In a Java application, a pipeline can handle many waiting tasks at once without performing computations on multiple CPU cores at the exact same instant. Conversely, a computation can be split into multiple parts and executed genuinely simultaneously across multiple cores. These two organizational approaches solve different problems:

- **Concurrency** is structuring multiple tasks with overlapping execution lifetimes. The system can switch between tasks or let multiple tasks make progress independently. They do not have to execute at the exact same instant.
- **Parallelism** is executing multiple parts of work at the exact same instant, typically across multiple cores or processors. To achieve true parallelism, the system needs simultaneous execution resources and the work must be partitioned appropriately.

Concurrency is about managing many active tasks; parallelism is about whether multiple tasks actually execute at the same instant. A system can support high concurrency on a single event loop thanks to non-blocking I/O. A CPU computation can be split into multiple parts to utilize multiple cores, though splitting also incurs coordination and result-merging overhead.

In Reactive Programming with Java, you must distinguish these two concepts when using `flatMap`, `ParallelFlux`, `Schedulers.parallel()`, `publishOn`, and `subscribeOn`. Operators can create multiple pending tasks, switch execution threads, or split data into rails; those behaviors are not equivalent.

## Concurrency: multiple tasks making progress together

Suppose an API needs to load information from three services: profile, address, and order history. Each call mainly waits for a network response. If executed sequentially, the second call only starts after the first completes, followed by the third. If the clients support asynchronous I/O, all three can be started and awaited together:

```java
import java.util.List;
import reactor.core.publisher.Mono;

Mono<Profile> profile = profileClient.findById(userId);
Mono<Address> address = addressClient.findByUserId(userId);
Mono<List<Order>> orders = orderClient.findRecentByUserId(userId).collectList();

Mono<UserOverview> overview = Mono.zip(profile, address, orders)
    .map(tuple -> new UserOverview(tuple.getT1(), tuple.getT2(), tuple.getT3()));
```

All three publishers can have requests pending simultaneously. While one request waits on the network, the runtime can process signals or other work. This reduces total wait time compared to sequential calls, but does not mean three CPU computations are running in parallel on three cores. Most of the time in this example is spent waiting on I/O.

Concurrency is especially useful for I/O-bound work: HTTP calls, reactive database queries, receiving messages, or waiting on events. In a non-blocking client, many requests can be in-flight simultaneously without dedicating a held thread per request. The event loop can process callbacks when data becomes ready.

### Concurrency does not require multiple threads

A single event loop can interleave callbacks for thousands of connections. At any instant, the event loop runs only one piece of code on one thread, yet many I/O operations are still waiting externally and can complete independently. This is concurrency without CPU parallelism.

Conceptual timeline model:

```mermaid
flowchart TD
    A["Start request A"] --> B["Send I/O A and continue"]
    B --> C["Start request B"]
    C --> D["Send I/O B and continue"]
    D --> E["Handle callback when A is ready"]
    E --> F["Handle callback when B is ready"]
```

Callback steps execute on the event loop in short bursts; meanwhile, I/O operations for A and B can wait externally at the same time. When one callback finishes, the event loop returns to handle the next piece of work. Therefore, you should not judge concurrency merely by thread count.

## Parallelism: splitting work to run across multiple cores

Parallelism fits when work is primarily CPU-intensive and can be divided into relatively independent parts: statistical calculations over large datasets, image transformations, scoring many objects, or processing each record with a CPU-bound function.

If a heavy calculation runs on a single thread, that core executes the steps one after another. When data is divided into parts and run across multiple workers, multiple cores can execute at the same time. Final results usually need to be merged after the parts complete.

```mermaid
flowchart TD
    A["Input dataset"] --> B["Split into parts"]
    B --> C["Part 1 on worker 1"]
    B --> D["Part 2 on worker 2"]
    B --> E["Part 3 on worker 3"]
    C --> F["Merge results"]
    D --> F
    E --> F
```

Splitting data does not guarantee linear speedup. If parts are too small, scheduling and result-merging costs can outweigh the benefit. If parts share mutable state, synchronization or redesign is needed to avoid race conditions. If one part takes much longer than others, remaining workers may have to wait for the slowest part before producing the final result.

## Distinguishing through practical scenarios

| Scenario | Primary need | Reason |
|---|---|---|
| Sending many non-blocking HTTP requests concurrently | Concurrency | Many requests waiting and completing independently |
| Receiving events from many connections on an event loop | Concurrency | One thread multiplexes multiple I/O sources |
| Computing checksums for independent file chunks | Parallelism | CPU computation can be split into parts |
| Summing large datasets across multiple workers | Parallelism | Multiple data chunks processed simultaneously then merged |
| Calling a blocking API on `boundedElastic` | Concurrency isolated via a thread pool | Thread is held while waiting; pool lets other tasks progress on other workers |
| Using `flatMap` to call multiple reactive services | Concurrency | Multiple inner publishers can be active at once |
| Using `ParallelFlux.runOn` to transform CPU-bound elements | Parallelism | Data is split into rails and run across multiple workers |

A real application often needs both. For instance, a system may accept many concurrent requests, and for each request split a large CPU calculation into parallel parts. Both the number of in-flight requests and active CPU tasks must be bounded to prevent overload.

## flatMap creates concurrency, not automatic CPU splitting

`flatMap` takes each element from the main source, creates an inner publisher, and merges signals from those inner publishers. You can limit the number of concurrently active inner publishers with the `concurrency` parameter:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Profile> profiles = userIds.flatMap(
    userId -> profileClient.findById(userId),
    32
);
```

With `concurrency = 32`, Reactor allows up to 32 inner publishers to be subscribed concurrently according to the operator's mechanics. If `profileClient` is a non-blocking reactive client, many requests can wait for responses together. This is useful concurrency for I/O-bound work. Result order may differ from `userIds` order, because results are emitted as inner publishers complete.

`flatMap` does not automatically move each mapping function to a different core. If the inner publisher performs a synchronous calculation on the current thread, increasing `concurrency` does not mean that calculation runs in parallel. Example:

```java
Flux<Integer> calculated = Flux.range(1, 100)
    .flatMap(number -> Mono.just(expensiveCpuCalculation(number)), 8);
```

`Mono.just(...)` receives an argument already evaluated by Java when the expression runs. `expensiveCpuCalculation` therefore runs synchronously on the thread emitting elements; merely adding `flatMap(..., 8)` does not distribute that calculation across eight workers. This is a common mistake when confusing inner-publisher concurrency with computational parallelism.

If each inner publisher represents a non-blocking I/O operation, `flatMap` lets operations progress together. If each element requires an independent CPU calculation, use rail splitting or move the calculation to an appropriate CPU scheduler.

### Concurrency limit is a load limit, not a core count

The concurrency parameter of `flatMap` is typically used to limit active inner publishers. It can be larger or smaller than the CPU core count. For HTTP services, the limit should be based on connection pools, rate limits, target service capacity, and memory. For CPU-bound work, raising inner-publisher count without a parallel scheduler adds no CPU capacity.

For example, if a service only allows up to 20 concurrent requests, `flatMap(..., 20)` limits the branches calling the service. Raising it to 200 can add queueing and load to the target service without improving actual throughput.

## flatMap, flatMapSequential, and concatMap

Three operators are commonly used to compose inner publishers, differing in concurrency and ordering:

| Operator | Inner publisher handling | Output order | When suitable |
|---|---|---|---|
| `flatMap` | Can subscribe to multiple inner publishers at once | By completion/emission time | Independent tasks prioritizing throughput |
| `flatMapSequential` | Can subscribe concurrently but preserves source order when emitting | Input order | Concurrency needed yet output must be ordered |
| `concatMap` | Processes inner publishers sequentially | Input order | Order-dependent tasks or limiting to one branch at a time |

Example using `flatMapSequential` to load multiple profiles concurrently while preserving input ID order:

```java
Flux<Profile> orderedProfiles = userIds.flatMapSequential(
    userId -> profileClient.findById(userId),
    16,
    1
);
```

Inner publishers can complete out of order, yet results are emitted in `userIds` order. This can require buffering if an earlier inner publisher is slower than later ones. Preserving order usually trades off additional memory and latency.

If only one sub-request should be active at a time, `concatMap` expresses that more clearly:

```java
Flux<Receipt> receipts = paymentCommands.concatMap(
    command -> paymentClient.submit(command)
);
```

In this example, the next payment command is only processed after the current command's publisher completes. This caps concurrency at one in that branch; it is not a way to leverage parallelism.

## ParallelFlux: splitting data into rails

Reactor provides `parallel()` to divide a `Flux` into multiple rails (parallel processing lanes). However, calling `parallel()` alone only creates the partitioning structure; `runOn(scheduler)` must be called to specify where the rails execute.

```java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux<Integer> results = Flux.range(1, 1_000)
    .parallel(4)
    .runOn(Schedulers.parallel())
    .map(this::expensiveCpuCalculation)
    .sequential();
```

`parallel(4)` splits the source into four rails. `runOn(Schedulers.parallel())` schedules processing of the rails on the scheduler meant for CPU work. `map` runs within those rails; `sequential()` merges the results back into a single `Flux` so downstream operators can continue processing as one signal stream.

`sequential()` does not restore the source's original ordering. Rails can process and emit results at different speeds; when merged, the overall order may differ from input order. If business rules require ordering, attach indices and sort after completion, or choose another order-preserving strategy. Sorting everything again requires holding data in memory and has its own cost.

### parallelism and rail count

The number of rails does not always have to equal the CPU core count. `Schedulers.parallel()` is designed for short computational tasks and has a default worker count based on available processors. The rail count determines how data is partitioned; worker count and scheduler capacity determine actual execution. If you create more rails than workers, some rails must wait to be scheduled.

Start with parallelism close to available cores for CPU-bound computations, then measure throughput, latency, CPU utilization, and memory cost. Do not increase rail counts just to make concurrency numbers look bigger.

## publishOn is not synonymous with parallel

`publishOn(scheduler)` shifts processing of downstream signals onto a scheduler worker. For a normal subscription, downstream signals are processed sequentially on that worker. `publishOn` creates an execution boundary and may use a prefetch queue, but does not automatically split an element into parts or run downstream operators across multiple cores simultaneously.

```java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux<Integer> values = Flux.range(1, 10)
    .map(number -> number + 1)
    .publishOn(Schedulers.parallel())
    .map(this::expensiveCpuCalculation);
```

In this example, the first step may run on the thread performing subscription; steps after `publishOn` run on the selected worker. Even though the scheduler is named `parallel`, a single pipeline with one `publishOn` still passes that subscription's signals through one worker at a time. It does not automatically split the ten elements into multiple rails.

To run elements across multiple rails, use `parallel().runOn(...)`. To merely move a pipeline segment onto another worker, use `publishOn`. The two tools solve two different needs.

## subscribeOn and where the source executes

`subscribeOn(scheduler)` schedules the subscription process and upstream source execution on the specified scheduler. It is commonly used when a source starts with a synchronous or blocking call that needs to run off the calling thread:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Record> record = Mono.fromCallable(() -> legacyRepository.load(recordId))
    .subscribeOn(Schedulers.boundedElastic());
```

`fromCallable` defers calling `legacyRepository.load` until subscription. `subscribeOn(boundedElastic())` moves execution of that call onto an appropriate scheduler to isolate the blocking task. It does not make the repository API non-blocking; the worker thread remains held while the method waits for I/O.

If the source is already a non-blocking reactive client, there is no need to move it to `boundedElastic` just because it performs I/O. Let the client use the event loop or scheduler designed by the library. Using `boundedElastic` for blocking APIs is an isolation measure when non-blocking drivers cannot yet be used.

## Choosing a scheduler by workload type

Reactor has schedulers serving different execution models:

| Scheduler | Common purpose | What to avoid |
|---|---|---|
| `Schedulers.parallel()` | Short, non-blocking CPU-bound work | Blocking I/O or long-waiting tasks on workers |
| `Schedulers.boundedElastic()` | Isolating blocking tasks, such as JDBC APIs or legacy libraries | Replacing non-blocking reactive clients; spawning unbounded tasks |
| `Schedulers.single()` | Work requiring sequential execution on one worker | Putting long blocking tasks that stall all work on that scheduler |
| `Schedulers.immediate()` | Immediate execution on the current thread | Expecting thread switching or creating concurrency |

A scheduler determines where a task executes; it does not automatically decide into how many parts data is split. `parallel` is a CPU worker pool, yet a pipeline using `publishOn(parallel())` still does not automatically become multi-rail. `boundedElastic` can run multiple blocking tasks across different workers, creating concurrency, yet is not the optimal choice for splitting a CPU calculation into multiple parts.

## I/O-bound and CPU-bound need different strategies

**I/O-bound** work usually spends most of its time waiting on external systems: network, disk, database, or message broker. The goal is typically having many active requests without holding a thread per wait. Prefer non-blocking reactive APIs and tune concurrency to service limits, connection pools, and backpressure.

**CPU-bound** work spends most of its time computing: encryption, compression, image transformation, statistics, or algorithms. The goal is efficiently utilizing available cores. Splitting data into rails with `ParallelFlux` or using a bounded parallel executor mechanism can be appropriate.

| Characteristic | I/O-bound | CPU-bound |
|---|---|---|
| Bottleneck | Network, disk, or service wait time | CPU compute capacity |
| How to scale serving capacity | Many in-flight non-blocking operations | Splitting work across multiple cores |
| Common Reactor tools | Reactive clients, `flatMap` with bounded concurrency | `parallel().runOn(Schedulers.parallel())` |
| Key configuration | Timeouts, connection pools, concurrency, demand | Rail count, worker count, chunk size |
| Risk | Overloading target services, growing request queues | Oversubscription, contention, result-merging overhead |

One pipeline can include both types. For example, downloading documents over HTTP is I/O-bound; decompressing and computing checksums after download is CPU-bound. You can use a non-blocking client for the download step, then move data to a bounded CPU-processing segment. Control how many documents are downloaded concurrently so a huge backlog of pending CPU tasks does not pile up behind it.

## Example combining concurrency and parallelism

Suppose an application needs to download multiple files and compute a checksum for each file. Downloading files is I/O-bound, while checksumming is CPU-bound. You can limit concurrent downloads and move calculation to a CPU scheduler:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Flux<ChecksumResult> checksums = fileIds.flatMap(
    fileId -> fileClient.download(fileId)
        .publishOn(Schedulers.parallel())
        .map(content -> checksumCalculator.calculate(fileId, content)),
    12
);
```

`flatMap(..., 12)` limits up to 12 active download/processing branches per inner publisher. `fileClient.download` is assumed to be a non-blocking reactive client. `publishOn(Schedulers.parallel())` moves subsequent processing to a CPU worker; however, in this example each inner-publisher branch still processes sequentially on its assigned worker rather than splitting a single file's content across multiple rails. Multiple branches may execute across different workers, yet concurrency limits and schedulers still need measurement.

If each file's checksum is large enough and can be divided into independent blocks, a separate parallel data-splitting layer can be designed. Do not apply `parallel()` simply to run many HTTP requests; non-blocking requests typically need concurrency, whereas parallelism should be reserved for actual computation.

## Trade-offs when increasing concurrency or parallelism

Increasing concurrency can raise in-flight requests and help hide I/O wait times. Yet if raised too high, the application may hold large buffers, issue more requests than a service's limit, increase pressure on connection pools, or raise queueing latency.

Increasing parallelism can utilize more cores for CPU-bound work. Yet if too many workers or rails are created, threads compete for CPU, context switching rises, and performance can degrade. For small tasks, splitting, scheduling, and merging costs can exceed the benefit.

When tuning, measure at least:

- Number of in-flight I/O operations and active inner publishers.
- Average latency, high percentiles, and queue wait times.
- CPU utilization, busy worker counts, and scheduling wait times.
- Buffer sizes, prefetched elements, and memory retained.
- Error rates, timeouts, cancellations, and rate limits from target services.

Do not pick concurrency and parallelism solely from a default number. Start with conservative bounds, measure under realistic load conditions, and adjust according to observed bottlenecks.

## Common misconceptions

- **Concurrency means parallelism:** multiple tasks making progress together does not mean they execute at the exact same instant across multiple cores.
- **`flatMap` automatically splits CPU work across threads:** `flatMap` composes inner publishers; it does not automatically move synchronous functions to a parallel scheduler.
- **`Schedulers.parallel()` makes the whole pipeline run in parallel:** the scheduler provides workers; `publishOn` moves one subscription to a worker, whereas `parallel().runOn(...)` splits data into rails.
- **Increasing `flatMap` concurrency increases core count:** concurrency bounds active inner publishers, which can exceed core count when branches mainly wait on I/O.
- **`boundedElastic` turns blocking into non-blocking:** it isolates blocked threads in a bounded pool; the underlying API remains blocking.
- **Parallelism is always faster:** scheduling, contention, synchronization, and merging costs can slow down small or unevenly divisible work.
- **`sequential()` restores input order:** it merges rails into a `Flux`, but does not guarantee original order.

## Process for choosing an execution model

When designing a Reactor pipeline, first determine whether the work primarily waits on I/O or consumes CPU. For non-blocking I/O, use reactive publishers and bound `flatMap` branches to match the target system's capacity. For blocking APIs that cannot yet be replaced, isolate them with `fromCallable` combined with `subscribeOn(Schedulers.boundedElastic())` and set appropriate timeouts.

For CPU computations that can be partitioned independently, consider `parallel().runOn(Schedulers.parallel())`, choose a sensible rail count, and decide how to merge results. Use `publishOn` when only switching the worker for downstream; do not treat it as a data-splitting mechanism. Finally, check ordering, demand, prefetch, cancellation, and pending data volume to ensure the execution model fits business requirements.

Concurrency enables multiple tasks to progress together and utilize wait time; parallelism splits work so multiple processors truly execute at once. Distinguishing these two goals helps select the right operators and schedulers, avoid unnecessary threads, and control reactive pipeline load in Java applications.
