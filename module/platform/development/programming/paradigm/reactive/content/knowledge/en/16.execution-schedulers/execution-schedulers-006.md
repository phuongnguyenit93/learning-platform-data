# Execution Schedulers

## CPU-Bound Work and I/O-Bound Work

In the **REACTIVE_PROGRAMMING** module, we learn how to organize applications around asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. A reactive pipeline can contain several types of work: some steps need the CPU to compute, while others mainly wait for responses from the network or disk. Choosing the right scheduler for each type helps the system use resources efficiently and avoid stalling threads serving other streams.

**CPU-bound work** spends most of its time performing computations: encryption, compression, image transformation, scoring, data analysis, or running algorithms. **I/O-bound work** spends most of its time waiting for data from a network, database, filesystem, or another service. The two workload types have different resource characteristics and should not be run arbitrarily on the same thread pool.

In Reactor, `Schedulers.parallel()` is usually suited for non-blocking CPU-bound computations; `Schedulers.boundedElastic()` is suited for isolating blocking APIs, especially legacy libraries or synchronous JDBC. For truly asynchronous I/O such as WebClient, there is usually no need to move to bounded elastic merely because it is I/O: the client and event loop already manage waiting without holding a thread per request.

### Learning objectives

After this lesson, you can:

- Distinguish CPU-bound, blocking I/O-bound, and non-blocking I/O-bound work.
- Choose `Schedulers.parallel()` for CPU computation and `Schedulers.boundedElastic()` for blocking calls.
- Use `subscribeOn` and `publishOn` in the right positions to control execution flow.
- Compose I/O and CPU steps in the same pipeline without blocking the event loop.
- Limit concurrency, avoid spawning too many tasks, and understand the impact of scheduler queues.
- Manage custom schedulers according to the application lifecycle.
- Measure and test execution behavior rather than guessing from API names.

## 1. Distinguishing CPU-bound and I/O-bound work

The distinction lies not in whether a function returns `Mono` or `Flux`, but in where execution time is spent.

### CPU-bound work

A CPU-bound task continuously performs computations and requires CPU processing time. Examples:

- Computing checksums or hashes over large data.
- Compressing or decompressing content.
- Transforming images, audio, or video.
- Computing ranking scores over large datasets.
- Complex parsing or data transformation.
- Running optimization algorithms or in-memory computational models.

If a CPU-bound task occupies a thread for too long, other work queued on the same scheduler must wait. Creating more threads does not give the CPU more compute capacity; exceeding available cores usually increases context switching and contention.

### I/O-bound work

An I/O-bound task usually spends much of its time waiting on an external resource:

- Waiting for an HTTP response from another service.
- Waiting for a database to return results.
- Waiting to read or write a file.
- Waiting on a message broker or socket.
- Waiting for a legacy API to invoke a callback.

Two styles of I/O must be distinguished:

1. **Blocking I/O:** the calling thread is held until the operation completes. Examples include synchronous JDBC or a blocking HTTP library.
2. **Non-blocking I/O:** the operation is registered asynchronously; the thread can handle other work while waiting. Examples include WebClient with Reactor Netty or reactive drivers.

Both wait on I/O, yet only the blocking style needs a dedicated thread held while waiting. Therefore, you should not habitually move every network operation onto `boundedElastic()`.

| Characteristic | CPU-bound | Blocking I/O-bound | Non-blocking I/O-bound |
|---|---|---|---|
| Time primarily spent | Computation | Waiting inside a blocking call | Waiting for I/O events without holding a thread |
| Easily saturated resource | CPU, CPU cache, memory | Threads, connections, I/O resources | Connections, event loop, service limits |
| Typical scheduler choice | `parallel()` | `boundedElastic()` | Client's scheduler/event loop |
| Main risk | Oversubscription, CPU saturation | Thread exhaustion, holding threads while waiting | Event loop stalling if any blocking step occurs |
| How to scale capacity | Optimize algorithms, bound parallelism to CPU | Limit concurrency, pools, and timeouts | Regulate demand/concurrency and connections |

One pipeline can combine all three types. For example, the application calls an asynchronous HTTP service, then decodes and computes scores on the CPU, and then writes results using blocking JDBC. We need to place scheduler boundaries per step rather than moving the entire pipeline onto a single scheduler.

## 2. Why does the right scheduler matter?

A scheduler determines where a portion of reactive work is executed. Choosing the wrong scheduler can create the following problems:

- **Blocking on the event loop:** a JDBC call or `Thread.sleep` blocks the thread handling many connections, increasing latency for many requests simultaneously.
- **CPU work on bounded elastic:** heavy computations occupy workers designed for waiting on blocking I/O, growing queues and creating more threads than the CPU can efficiently utilize.
- **Blocking on parallel:** a long-waiting task holds a worker in the small pool meant for computation, starving other computations.
- **Too many scheduler switches:** each switch can incur scheduling, queueing, and context-switching overhead; do not add `publishOn` at every operator.
- **Unbounded concurrency:** many concurrent inner Publishers can exhaust connections, queues, or CPU even when the right scheduler is chosen.

A scheduler does not make a slow algorithm faster, nor does it turn a blocking API into a non-blocking one. It helps isolate each workload type into an appropriate thread pool so other parts of the system can keep running.

## 3. Schedulers.parallel() for CPU computation

`Schedulers.parallel()` provides a shared scheduler with a bounded number of workers, typically configured based on available CPUs. It is an appropriate default choice for non-blocking computational steps.

For example, the application needs to calculate scores for each record:

~~~java
Flux<Score> scores =
    records
        .publishOn(Schedulers.parallel())
        .map(this::calculateScore);
~~~

`publishOn` moves processing of subsequent downstream signals onto a worker of the parallel scheduler. `calculateScore` is invoked on this scheduler rather than the thread emitting signals upstream.

It is important to understand the limit of this example: a single `publishOn` operator shifts the downstream chain onto one worker and signals on that branch are processed sequentially. It does not automatically split individual elements into multiple parallel calculations. If you only need to keep the computation off the event loop and do not need to process multiple elements simultaneously, this approach may suffice.

### Running multiple independent computations across CPUs

If elements can be computed independently and we want to utilize multiple cores, we can use `ParallelFlux`:

~~~java
Flux<Score> scores =
    records
        .parallel()
        .runOn(Schedulers.parallel())
        .map(this::calculateScore)
        .sequential();
~~~

- `parallel()` splits the stream into rails for parallel processing.
- `runOn(Schedulers.parallel())` distributes the rails across scheduler workers.
- `map` executes the calculation on each rail.
- `sequential()` merges results back into a `Flux`.

The default number of rails is usually based on the scheduler's parallelism. You can specify the rail count if backed by concrete measurement:

~~~java
Flux<Score> scores =
    records
        .parallel(4)
        .runOn(Schedulers.parallel())
        .map(this::calculateScore)
        .sequential();
~~~

Here there are four rails. This number is illustrative; choose based on available CPUs, per-element cost, and load measurements. Increasing rails beyond CPU capacity does not guarantee higher throughput.

When merging with `sequential()`, do not assume the output preserves input order. Rails may complete and emit elements on different schedules. If ordering is a business requirement, choose an order-preserving composition or carry indices to reorder in a controlled way.

### Preserving order during concurrent computation

Another option is creating an inner Publisher per calculation and using `flatMapSequential`:

~~~java
Flux<Score> scores =
    records.flatMapSequential(
        record -> Mono.fromCallable(() -> calculateScore(record))
            .subscribeOn(Schedulers.parallel()),
        4
    );
~~~

At most four inner computations are subscribed concurrently; results are emitted in source order. If the first computation is slower than later ones, early results must wait in a buffer to preserve order. Therefore, preserving order can increase memory usage and output latency.

Choose the approach based on real needs:

- Use `publishOn(parallel())` when shifting a sequential processing chain onto a CPU worker.
- Use `parallel().runOn(...)` when splitting a stream into multiple rails.
- Use `flatMapSequential` when independent tasks can run concurrently but outputs must follow source order.

## 4. BoundedElastic for blocking calls

`Schedulers.boundedElastic()` is meant for tasks that can hold a thread while waiting, such as synchronous JDBC calls, blocking HTTP libraries, or blocking file APIs. This scheduler bounds the number of threads and queued work according to Reactor's configuration. Default limits depend on Reactor version and environment configuration.

To wrap a blocking call, use `Mono.fromCallable` or `Mono.fromRunnable` and attach `subscribeOn`:

~~~java
Mono<Customer> customer =
    Mono.fromCallable(() -> legacyCustomerDao.load(customerId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

`fromCallable` defers the call until subscription. `subscribeOn` places source subscription and callable execution onto the bounded elastic scheduler. While the callable waits on the database, a thread from this pool is held; the event loop or CPU workers remain free to process other work.

An example with a blocking API performing a write:

~~~java
Mono<Void> save =
    Mono.fromRunnable(() -> legacyDao.save(entity))
        .subscribeOn(Schedulers.boundedElastic());
~~~

If the blocking API can throw an exception, Reactor turns that exception into an `onError` signal. It can be handled in the pipeline with `onErrorMap`, `onErrorResume`, or bounded retries per business policy.

### Do not wrap blocking calls with Mono.just

The following code does not defer the call:

~~~java
Mono<Customer> wrong =
    Mono.just(legacyCustomerDao.load(customerId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

Java evaluates `legacyCustomerDao.load(customerId)` before calling `Mono.just`. Thus, the blocking operation happens immediately during assembly, potentially blocking the thread constructing the pipeline. `subscribeOn` attached afterward cannot retroactively move a call that already occurred onto another scheduler.

Use:

~~~java
Mono<Customer> correct =
    Mono.fromCallable(() -> legacyCustomerDao.load(customerId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

Both source laziness and scheduler placement are required: `fromCallable` defers the work, while `subscribeOn` selects where the work executes.

### Limits and timeouts for blocking I/O

Bounded elastic is not an infinite resource. If the application receives more blocking tasks than available workers and queue capacity, work will have to wait or be rejected once limits are exceeded. You should:

- Set an upstream concurrency limit with `flatMap(..., concurrency)`.
- Set operation timeouts if the library or calling layer supports them.
- Configure connection pools to match the number of workers that may call the database.
- Monitor queue depth, worker wait times, and rejected tasks.
- Avoid creating a new scheduler for each request.

Example limiting active blocking queries:

~~~java
Flux<Customer> customers =
    customerIds.flatMap(
        id -> Mono.fromCallable(() -> legacyCustomerDao.load(id))
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(2)),
        12
    );
~~~

The parameter `12` limits the number of concurrently active inner Publishers in `flatMap`. It is not necessarily the thread count of bounded elastic; the scheduler may share workers and has its own queue. Choose concurrency alongside connection pool limits and database capacity.

Timeout emits an error when the deadline expires and sends cancellation upstream. A blocking library only stops genuinely if it supports interruption or cancellation. Do not assume every JDBC driver or blocking API stops immediately when its subscription is cancelled.

## 5. Non-blocking I/O usually does not need boundedElastic

A reactive HTTP client such as WebClient can perform asynchronous I/O on the event loop. While waiting on the server, a thread is not held exclusively for that request. Therefore, there is no need to move the request to bounded elastic merely because it makes a network call:

~~~java
Mono<Customer> customer =
    webClient.get()
        .uri("/customers/{id}", customerId)
        .retrieve()
        .bodyToMono(Customer.class);
~~~

This Publisher can be composed directly with other reactive steps. WebClient manages I/O registration and emits signals when data arrives.

A problem arises if we put a blocking function inside a callback running on the event loop:

~~~java
Mono<CustomerView> wrong =
    webClient.get()
        .uri("/customers/{id}", customerId)
        .retrieve()
        .bodyToMono(Customer.class)
        .map(customer -> legacyCustomerDao.loadExtra(customer.id()))
        .map(this::toView);
~~~

If `loadExtra` is blocking JDBC, it can hold the event loop while waiting on the database. Other connections sharing that event loop are affected.

Isolate the blocking step specifically:

~~~java
Mono<CustomerView> customerView =
    webClient.get()
        .uri("/customers/{id}", customerId)
        .retrieve()
        .bodyToMono(Customer.class)
        .flatMap(customer ->
            Mono.fromCallable(() ->
                    legacyCustomerDao.loadExtra(customer.id())
                )
                .subscribeOn(Schedulers.boundedElastic())
                .map(extra -> toView(customer, extra))
        );
~~~

The HTTP request continues using non-blocking I/O. Only the JDBC call is moved onto bounded elastic. When it finishes, the result is merged back into the pipeline.

If a blocking library can be replaced by a reactive driver or non-blocking API, that is usually the better choice in a reactive application. Bounded elastic is a useful compatibility boundary for blocking components that cannot yet be replaced, though it still needs load limits and monitoring.

## 6. subscribeOn and publishOn in mixed pipelines

Both operators deal with schedulers but have different effects.

- `subscribeOn(scheduler)` controls where subscribing to the upstream source takes place. With deferred sources like `fromCallable`, it determines the thread running the source work.
- `publishOn(scheduler)` creates an execution boundary for subsequent downstream signals. Operators after it run on the chosen worker until another `publishOn` boundary is encountered.

Example combining blocking I/O and computation:

~~~java
Mono<Report> report =
    Mono.fromCallable(() -> legacyDao.loadData(reportId))
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel())
        .map(this::calculateReport);
~~~

Sequence:

1. Upon subscription, `fromCallable` runs on bounded elastic.
2. The read data result is emitted downstream.
3. `publishOn` shifts downstream signals onto the parallel scheduler.
4. `calculateReport` runs on a worker dedicated to CPU work.

If the pipeline goes on to call another blocking API, that step must be isolated again using a deferred source and an appropriate scheduler. Do not assume `publishOn(parallel())` automatically moves later blocking operators onto bounded elastic.

An example with non-blocking I/O, CPU computation, and blocking write:

~~~java
Mono<Void> workflow =
    webClient.get()
        .uri("/transactions/{id}", transactionId)
        .retrieve()
        .bodyToMono(Transaction.class)
        .publishOn(Schedulers.parallel())
        .map(this::calculateRisk)
        .flatMap(risk ->
            Mono.fromRunnable(() -> legacyAuditDao.save(risk))
                .subscribeOn(Schedulers.boundedElastic())
        );
~~~

Each boundary is placed where the workload type changes. The HTTP client uses its non-blocking mechanism; the risk calculation shifts to a CPU worker; the blocking audit write is isolated on bounded elastic.

Do not add `subscribeOn` or `publishOn` just "to be safe". Each boundary carries scheduling overhead and may create queues. Place them along genuine blocking/CPU boundaries, then measure.

## 7. Concurrency differs from parallelism

These two concepts are related but not identical:

- **Concurrency:** multiple tasks are in progress during overlapping time intervals; they may take turns waiting on I/O.
- **Parallelism:** multiple tasks are physically executing at the exact same instant across multiple CPU cores.

A pipeline can have high concurrency yet low parallelism. For example, hundreds of non-blocking HTTP requests waiting for responses do not need hundreds of threads. Conversely, a CPU-bound computation needs a worker count aligned with CPU cores to run in parallel effectively.

For I/O, `flatMap` concurrency allows multiple inner requests to be active:

~~~java
Flux<Response> responses =
    requestIds.flatMap(
        id -> webClient.get()
            .uri("/items/{id}", id)
            .retrieve()
            .bodyToMono(Response.class),
        64
    );
~~~

The number 64 is a limit on concurrent inner Publishers, not the number of threads. If set too high, the remote service or connection pool can be overwhelmed.

For CPU, the number of tasks actually running in parallel should stay close to CPU capacity and calculation characteristics. Use `parallel()` or bounded concurrency on the parallel scheduler; avoid queueing thousands of pending CPU tasks without measurable benefit.

## 8. Managing shared schedulers and custom schedulers

Reactor provides shared schedulers such as:

- `Schedulers.parallel()` for CPU-bound work.
- `Schedulers.boundedElastic()` for blocking work.
- `Schedulers.single()` for work requiring a single sequential worker.
- `Schedulers.immediate()` to execute immediately on the current thread in special situations.

Shared schedulers are managed by Reactor. Normally, do not dispose them after each request or subscription.

If you need to isolate a group of blocking APIs with dedicated limits, you can create a custom scheduler:

~~~java
Scheduler legacyIo =
    Schedulers.newBoundedElastic(
        20,
        500,
        "legacy-io"
    );
~~~

The example creates a scheduler with at most 20 threads and a limit of 500 queued tasks per backing thread per this API's contract. The numbers are illustrative; choose them based on connection counts, blocking duration, and service capacity.

Use that scheduler for calls belonging to the legacy group:

~~~java
Mono<Data> data =
    Mono.fromCallable(() -> legacyClient.fetch(key))
        .subscribeOn(legacyIo);
~~~

A custom scheduler needs a lifecycle owner. Dispose it when the application shuts down or the owning component stops:

~~~java
@PreDestroy
void shutdown() {
    legacyIo.dispose();
}
~~~

Do not create a new scheduler on every method invocation:

~~~java
// Avoid: each request creates an additional scheduler.
Mono<Data> load(String key) {
    Scheduler scheduler = Schedulers.newBoundedElastic(10, 100, "request-io");
    return Mono.fromCallable(() -> legacyClient.fetch(key))
        .subscribeOn(scheduler);
}
~~~

This easily increases thread counts, queues, and unreleased resources. Create schedulers at the application or component level with a clear lifecycle, reuse them across many subscriptions, and dispose them when the owner terminates.

## 9. Virtual threads and bounded elastic

In Reactor versions that support virtual threads and run on Java 21 or later, bounded elastic can be configured to use a virtual thread per task. Some versions use the system property:

```text
reactor.schedulers.defaultBoundedElasticOnVirtualThreads=true
```

This option depends on Reactor version and JVM configuration. Check the documentation for your version before enabling it.

Virtual threads can reduce thread-holding overhead for many blocking tasks, but they do not make external resources infinite. Databases still have connection limits; HTTP services still have quotas; CPUs still have a finite number of cores. Therefore, concurrency limits, timeouts, and queue controls are still necessary where appropriate.

Do not assume enabling virtual threads automatically turns every blocking API into reactive non-blocking. The execution model differs, yet the call remains blocking in its usage and still consumes resources while waiting.

## 10. Common design mistakes

### Running JDBC on parallel

~~~java
Mono<Customer> customer =
    Mono.fromCallable(() -> jdbcTemplate.queryForObject(sql, mapper))
        .subscribeOn(Schedulers.parallel());
~~~

JDBC is blocking. Running it on a CPU-oriented scheduler can hold workers while waiting on the database and stall other computations. Move it to bounded elastic or use a reactive driver.

### Running heavy computations on bounded elastic

~~~java
Mono<Score> score =
    Mono.fromCallable(() -> expensiveCalculation(input))
        .subscribeOn(Schedulers.boundedElastic());
~~~

The code may still run, yet bounded elastic is not designed to optimize CPU computations. Many computational tasks can occupy workers and inflate blocking queues. Use parallel for non-blocking computations, with appropriate concurrency.

### Thinking publishOn makes the source call run on the new scheduler

~~~java
Mono<Data> data =
    Mono.just(legacyClient.fetch())
        .publishOn(Schedulers.boundedElastic());
~~~

`legacyClient.fetch()` already ran before `Mono.just` was created. `publishOn` only affects downstream signals after its boundary. Use `fromCallable` combined with `subscribeOn`.

### Blocking threads inside a reactive pipeline

Do not use `block()`, `Thread.sleep()`, or wait on `Future.get()` on the event loop or parallel scheduler. If integrating a blocking API is required, wrap it in a deferred source and isolate it on bounded elastic.

### Creating too many scheduler boundaries

Each `publishOn` can introduce queues and worker-switching costs. If a pipeline switches schedulers repeatedly without clear workload boundaries, latency and complexity increase. Place boundaries by workload type, not per operator.

### Leaving concurrency unbounded

Even when a scheduler bounds threads, upstream can still spawn too many inner Publishers and grow queues. Limit `flatMap` concurrency, connection pools, and pending data; observe all queue layers, not just thread counts.

## 11. Measuring to validate scheduler choices

You cannot conclude a scheduler is appropriate merely because a pipeline runs successfully. Measure behavior under representative load.

| Metric | What to observe | Signs needing investigation |
|---|---|---|
| CPU utilization | CPU usage over time | CPU consistently saturated while throughput stops increasing |
| Thread count | Active and waiting threads | Growing continuously or exceeding expectations |
| Scheduler queue | Tasks waiting for workers | Queue growing steadily, long wait times |
| I/O pool | Active connections, pending acquires, timeouts | Pool exhausted even while CPU remains low |
| Latency | p50, p95, p99 | Tail latency rising as load increases |
| Throughput | Completed work per second | Offered load increases while completed throughput plateaus |
| Rejections/errors | Rejected tasks, timeouts, pool errors | Overload or resource limits reached |
| GC and heap | GC frequency, memory held by queues | Large queues causing heap growth and pauses |

An experimental process can proceed as follows:

1. Measure a baseline under light load with the current configuration.
2. Gradually increase arrival rate or concurrent requests.
3. Observe CPU, queues, threads, connection pools, and latency percentiles.
4. Change one factor at a time, such as concurrency or pool limits.
5. Re-run the same scenario and compare throughput alongside p95/p99.
6. Keep a configuration only when it improves goals without increasing errors or exceeding resource limits.

Do not optimize solely for peak throughput. Production load must sustain SLOs, wait times, and error rates over a sufficiently long duration.

## 12. Testing pipelines that switch schedulers

You can test output logic using `StepVerifier`, while observing threads when execution boundaries need verification. Avoid assertions tied to exact thread names if those names vary across versions or environments.

Example testing the output of a wrapped blocking task:

~~~java
Mono<String> result =
    Mono.fromCallable(() -> "loaded")
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel())
        .map(String::toUpperCase);

StepVerifier.create(result)
    .expectNext("LOADED")
    .verifyComplete();
~~~

This test verifies the pipeline's signals and output. To confirm scheduler policies, you can use a thread-observation hook or a test helper recording thread names; prefer checking general properties such as the thread not being the event loop, rather than depending on a specific name.

For parallel computations, you can test the maximum number of simultaneously active tasks using an atomic counter, just like measuring concurrency in a `flatMap` pipeline. For blocking I/O, use a fake with controllable wait times and verify cancellation/timeouts according to the adapter's contract.

When tests use a custom scheduler, dispose the scheduler in `finally` or fixture teardown. Do not leave schedulers and workers alive across tests if shared state could affect results.

## 13. Practice exercise

An invoice-processing pipeline consists of three steps:

1. Call WebClient to fetch invoice data.
2. Use a legacy library to read additional data from JDBC.
3. Compute taxes and risk scores over a large dataset.

Design the scheduling strategy:

1. Does the WebClient step need to be moved to bounded elastic? Explain in terms of I/O mechanics.
2. Which Publisher wraps the JDBC call and which scheduler should be chosen?
3. Where should `publishOn` or `subscribeOn` boundaries be placed so CPU computations do not run on the event loop?
4. If multiple invoices must be computed concurrently, choose `parallel()`, `flatMap`, or `flatMapSequential`? What is the condition for preserving order?
5. Which limits should govern the concurrency of the JDBC step?
6. If JDBC is slow, do timeouts and cancellation guarantee the query stops immediately?
7. Which metrics should be monitored to tell if a scheduler is becoming a bottleneck?

**Hint:** keep WebClient on the client's non-blocking mechanism; wrap JDBC with `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())`; move CPU computations onto `Schedulers.parallel()`. If computing multiple invoices concurrently, bound concurrency by CPU, connection pool, and ordering requirements. Measure queues, connections, CPU, and p95/p99 before adjusting worker counts.

## Conclusion

CPU-bound work needs workers aligned with CPU capacity and typically uses `Schedulers.parallel()`; blocking I/O-bound work needs isolation on `Schedulers.boundedElastic()`; non-blocking I/O should generally stay on the reactive client's event loop. Use `fromCallable` to defer blocking calls, `subscribeOn` to select where the source executes, and `publishOn` to shift downstream steps. When mixing multiple workload types, limit concurrency, manage schedulers according to the application lifecycle, and measure queues, resources, and latency under load. Making the right choices keeps `Mono`/`Flux` pipelines responsive without stalling threads serving other streams.
