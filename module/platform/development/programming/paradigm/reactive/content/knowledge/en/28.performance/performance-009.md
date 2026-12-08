# Comparing Reactive, Platform Thread, and Virtual Thread Models Under Equal Load

When a service must handle many concurrent operations, three execution models are often compared: the reactive model built on Publishers and event streams, the blocking model using platform threads, and the blocking model using virtual threads. All three can serve the same API and business logic, yet they differ in how they use threads, memory, queues, and I/O resources. Making the right choice requires comparing them under identical load while measuring both latency and resource cost.

This lesson belongs to the **Performance** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice **Mono**, **Flux**, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. This lesson places the reactive model alongside platform threads and virtual threads, highlighting the conditions for fair benchmarks and how to interpret results by workload type.

## Three ways to organize execution

Before comparing, distinguish programming models from thread types. Reactive is a way of modeling asynchronous data, events, demand, and results. It is not a thread type. A Reactor application may run event loops on platform threads, use Schedulers backed by platform thread pools, or integrate some tasks on virtual threads. Conversely, a virtual thread is a JVM `Thread` type typically used to write sequential-style blocking code.

| Model | How an I/O operation is handled | Typical execution unit | What must be managed |
|---|---|---|---|
| Blocking with platform threads | Calling thread is held while waiting on I/O | One platform thread per active request, usually via a bounded pool | Pool size, queues, wait time, and context switches |
| Blocking with virtual threads | Virtual thread can yield its carrier while waiting on supported APIs | One virtual thread per task or request | Downstream resource limits, pinning, task counts, and lifecycle |
| Reactive with non-blocking I/O | Pipeline registers I/O and resumes on signals without holding threads just to wait | Event loops or Schedulers using fewer threads than waiting operations | Backpressure, demand, queues, scheduler boundaries, and cancellation |

A platform thread is scheduled by the OS. It carries a larger stack and management footprint than a virtual thread. In thread-per-request designs, a request waiting on a database or HTTP call typically holds a platform thread for the entire wait.

A virtual thread is a lightweight JVM-managed thread mapped onto platform threads called carriers. On JDK-supported blocking operations, a virtual thread can unmount from its carrier while waiting, freeing that carrier to run another virtual thread. Thus, sequential blocking code can serve many I/O-waiting tasks without creating one platform thread per task.

A reactive pipeline typically registers non-blocking I/O and processes signals once results arrive. One event loop can serve many connections because it is not blocked waiting on sockets. Publisher and Subscriber coordinate demand via Reactive Streams when sources support the protocol.

## Do not confuse the concepts

These three approaches are not strictly mutually exclusive:

- Reactive describes how asynchronous data streams are represented and composed.
- Platform threads and virtual threads describe execution units in the JVM.
- A reactive app can still invoke blocking libraries on platform thread pools or virtual threads.
- A virtual-thread app can still emit events, use `CompletionStage`, or integrate Publishers.

Consequently, benchmarks must specify exact configurations. For instance, WebFlux does not automatically imply an end-to-end non-blocking stack: if a controller calls JDBC directly, event loops can still be blocked. Similarly, virtual threads do not make JDBC non-blocking; they only make blocking waits consume carriers less often when the driver and JVM can unmount virtual threads in that path.

When comparing end-to-end architectures, document:

1. Server framework and request dispatch model.
2. HTTP client, database driver, and whether APIs are genuinely blocking or non-blocking.
3. Schedulers, executors, and concurrency limits.
4. Connection pool sizes, database limits, and shared dependencies.
5. JDK, framework, driver versions, and JVM flags.

## Platform threads: bounded pools and queues

Traditional blocking models commonly use thread pools. Each request occupies a platform thread while running controller logic, calling services, and waiting on I/O. Bounded pools cap active threads, though if all threads block on I/O, new requests must wait in a queue or get rejected.

Example of an executor with bounded workers and queue:

~~~java
ThreadPoolExecutor requestExecutor = new ThreadPoolExecutor(
    32,
    32,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(500),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

This pool has 32 workers and a queue of at most 500 tasks. When both workers and queue fill up, `AbortPolicy` rejects new tasks. This acts as admission control at the executor layer. The application should translate rejections into an appropriate response, such as HTTP 503, rather than allowing unbounded queue growth.

Advantages of this model include simplicity, easy integration with blocking libraries, and explicit resource caps. Drawbacks include holding a platform thread per waiting operation. Sizing the pool too large increases stack memory, context switching, and CPU contention. Sizing it too small leaves requests waiting even when the database still has capacity.

## Virtual threads: keeping blocking style with lower thread cost

Java 21 standardized virtual threads. You can create one virtual thread per task via:

~~~java
try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Customer> customer = executor.submit(
        () -> blockingCustomerClient.findById(customerId)
    );

    Customer result = customer.get();
}
~~~

Each task executes on a virtual thread. When `findById` blocks on a compatible blocking API, the JVM can unmount the virtual thread from its carrier so the carrier runs other work. Application code stays sequential and can use familiar `try/catch`, `try-with-resources`, and blocking libraries.

Do not pool virtual threads for reuse as done with platform threads. The standard pattern is creating a virtual thread per task while the JVM manages and reuses carriers. To bound concurrent calls to a dependency, use semaphores, bulkheads, connection pools, or business-layer concurrency limits.

For example, if a service permits at most 40 concurrent blocking calls, use a semaphore as a bulkhead:

~~~java
private final Semaphore permits = new Semaphore(40);

Customer findCustomer(String id) throws InterruptedException {
    permits.acquire();
    try {
        return blockingClient.findCustomer(id);
    } finally {
        permits.release();
    }
}
~~~

A virtual thread can wait in `acquire()` without holding a carrier the way a blocked platform thread holds an OS thread in compatible situations. The semaphore limits calls entering the dependency; it does not limit how many virtual threads are created. To prevent spawning too many tasks waiting on permits, add admission control at request ingress.

Virtual threads cut the cost of waiting threads, yet they do not add capacity to databases, HTTP services, or CPUs. If 10,000 virtual threads wait on a 50-connection pool, most still wait for connections. If they execute heavy CPU math, abundant virtual threads cannot make the CPU run faster than its core count.

Key caveats to watch:

- Avoid holding monitors or running native/foreign calls in ways that pin a virtual thread to its carrier while waiting. Pinning behavior depends on JDK version; on JDK 21–23, blocking while holding a `synchronized` monitor can pin the carrier. JDK 24 substantially improves monitor-related pinning per JEP 491, though native/foreign calls and other cases still require version-specific verification.
- ThreadLocal works with virtual threads, yet creating vast numbers of virtual threads carrying large ThreadLocal values can increase memory usage. For per-task context, mind object lifetimes and sizes.
- Never use virtual thread counts as a dependency concurrency limit. Enforce explicit resource limits.
- Task cancellation or interruption does not guarantee every blocking library stops immediately. Cancellation behavior still depends on APIs and drivers.

## Reactive: many waiting operations on few threads

In the reactive model, a request can be represented as a `Mono` or `Flux`. With non-blocking clients and drivers, the pipeline registers I/O and continues when signals arrive. Event-loop threads do not sit idle waiting for each request's response.

Example with WebClient:

~~~java
Mono<CustomerView> customer =
    webClient.get()
        .uri("/customers/{id}", customerId)
        .retrieve()
        .bodyToMono(Customer.class)
        .map(CustomerView::from);
~~~

The Publisher describes the operation; I/O executes upon subscription. When the client is truly non-blocking, no thread is held merely waiting for the response. If downstream calls a blocking API, that segment must be isolated:

~~~java
Mono<CustomerView> customer =
    Mono.fromCallable(() -> legacyClient.findById(customerId))
        .subscribeOn(Schedulers.boundedElastic())
        .map(CustomerView::from);
~~~

This second example remains a blocking operation. `boundedElastic` isolates it from the event loop, yet a worker thread is still held while the library waits. Hence, reactive benchmarks must distinguish fully non-blocking stacks from reactive pipelines wrapping blocking adapters.

Reactive Streams adds a demand mechanism for Publishers and Subscribers. With backpressure-compliant sources, downstream can request element batches and throttle emission rates. This benefits data streams, though it does not replace concurrency bounds, buffer bounds, or admission control on sources that cannot throttle.

## Predicting performance by workload type

No single model wins in every scenario. Outcomes depend on the ratio of I/O wait time to CPU time, concurrency levels, drivers, and resource bounds.

| Workload type | Platform threads | Virtual threads | Reactive |
|---|---|---|---|
| Blocking I/O, moderate concurrency | Simple, though threads stay held while waiting | Often serves many waiting tasks using fewer carriers | Can be efficient with non-blocking I/O; blocking adapters still hold workers |
| Blocking I/O, very high concurrency | Can require excessive threads and memory | Typically fits blocking code with high wait counts | Fits well when the entire I/O path supports non-blocking and backpressure |
| CPU-bound | Needs a pool sized near useful core count | Adds no CPU capacity; excess virtual threads may contend for CPU | CPU-bound schedulers must also be bounded by core count |
| Large data streams | Needs queues and batch processing | Can use blocking iterators, yet still requires bounded buffers | Demand/backpressure throttles flow when sources support it |
| Legacy blocking-only libraries | Natural integration | Natural integration, lowers waiting thread cost | Requires isolation on a blocking Scheduler |
| Needs composition, cancellation, and stream processing | May require manual callback or queue management | Can use blocking APIs / structured concurrency | Built-in operators for stream composition, errors, demand, and cancellation |

For workloads dominated by I/O waits, virtual threads can provide a simple programming model with high concurrency. Reactive can excel when the I/O stack is genuinely non-blocking, streams require backpressure, or multiple asynchronous sources must be composed. For CPU-bound workloads, all three models are bounded by core count and algorithmic efficiency; switching thread models never replaces computation optimization.

## Designing a fair benchmark

A useful benchmark keeps business logic and external conditions identical. If one variant uses a 200-connection pool and another uses 20, results no longer isolate the execution model. Likewise, if one variant returns cached data while another queries the database, throughput cannot be directly compared.

Establish an identical workload:

1. Identical endpoints, input data, payloads, and business logic.
2. Identical databases, dependent services, networks, and connection pools.
3. Identical timeouts, retries, deadlines, request limits, and error policies.
4. Identical machine resources: CPU, RAM, container limits, and JVM heap.
5. Identical JDK version, or document version differences explicitly when testing JDK-dependent features.
6. Identical warm-up durations, measurement durations, and repetition counts.
7. Identical load-generation tool and generator placement.

Separate at least two test profiles:

- **I/O-bound:** each request waits on one or more external services with controlled response times and error rates. Used to evaluate handling many concurrent waits.
- **CPU-bound:** each request runs a deterministic amount of computation without network dependencies. Used to observe CPU limits, schedulers, and coordination overhead.

Test both steady load and bursts. A system with strong steady-state throughput can still collapse when requests arrive in bursts. Observe queue growth duration, rejection behavior, and post-burst recovery speed.

### Closed-loop vs. open-loop load

A closed-loop load generator sends a new request only when a previous one completes or a client slot frees up. This suits measuring throughput at fixed concurrency, though when the server slows down, send rate drops automatically.

An open-loop load generator sends requests at a scheduled arrival rate independent of previous completion times. This is useful for verifying SLAs under a target arrival rate and exposing queue growth when the system falls behind. The tool must account for latency accurately to avoid coordinated omission—ignoring intervals where clients skipped sending only because they awaited older requests.

State the load model clearly in reports. Never compare closed-loop throughput of one model against open-loop latency of another.

## Metrics to measure

Requests per second is one metric, not the whole verdict. Measure simultaneously:

| Group | Metrics | Meaning |
|---|---|---|
| Throughput | Throughput, completed tasks/second | Processing capacity at tested load |
| Latency | p50, p95, p99, max | Typical experience and tail latency |
| Errors | Error rate, timeouts, rejections, retries | Processing quality as load rises |
| Threads | Platform thread count, virtual thread count, carrier utilization | Execution environment overhead and utilization |
| CPU | CPU utilization, CPU time per request | Core utilization and orchestration cost |
| Memory | Heap, live set, allocation rate, GC pauses | Cost of retaining requests, queues, and objects |
| Queues | Queue depth, queue age, pending tasks | Backlog state and waiting delay |
| I/O | Connection pool active/pending, sockets, database latency | Dependency bottlenecks |

Pay close attention to p99. A system with good p50 yet spiking p99 may suffer from queueing, pool exhaustion, GC, or slow dependency waits. Higher throughput accompanied by climbing error rates is not an improvement.

## Example organizing the same I/O task

Suppose a task reads a profile from a synchronous client. A platform-thread version can use a bounded executor:

~~~java
ExecutorService platformPool =
    Executors.newFixedThreadPool(32);

Future<Customer> platformResult =
    platformPool.submit(() ->
        blockingClient.findCustomer(customerId));
~~~

Virtual-thread version:

~~~java
ExecutorService virtualExecutor =
    Executors.newVirtualThreadPerTaskExecutor();

Future<Customer> virtualResult =
    virtualExecutor.submit(() ->
        blockingClient.findCustomer(customerId));
~~~

Reactive version requiring a non-blocking client:

~~~java
Mono<Customer> reactiveResult =
    reactiveClient.findCustomer(customerId);
~~~

These three snippets merely illustrate dispatching the same operation; they are not complete benchmarks. When measuring, submit identical request counts, target identical servers and data, enforce identical dependency bounds, await results, and collect metrics. If using a blocking client inside the reactive variant:

~~~java
Mono<Customer> reactiveAdapter =
    Mono.fromCallable(() ->
            blockingClient.findCustomer(customerId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

Report it clearly as a reactive adapter over blocking I/O. Never lump its results with a variant using a native non-blocking reactive client.

The platform pool and virtual executor snippets illustrate dispatch only. In real applications, manage executor lifecycles, handle rejections or interruptions, and ensure every variant enforces identical concurrent-operation limits into dependencies. Do not compare a variant with bounded queues/rejections against one accepting unbounded tasks without noting differing admission policies.

Across all three variants, if a database permits only 40 concurrent connections, bound concurrency or configure pools to that same limit. Virtual threads can spawn many tasks waiting for connections; reactive pipelines can likewise spawn many subscriptions waiting for connections. Neither model makes database limits vanish.

## Interpreting results and choosing a model

A good benchmark report answers "which model fits this workload and these constraints?" rather than ranking a single number.

- If platform threads hit target throughput and steady p99 with a small pool, their simplicity may be sufficient.
- If the workload is mostly blocking I/O needing high concurrency, virtual threads can cut thread overhead without forcing a full reactive rewrite.
- If pipelines require stream processing, demand, multi-source composition, cancellation, and non-blocking drivers, reactive offers strong flow control and thread efficiency.
- If a reactive stack contains JDBC or blocking SDKs, measure held workers and `boundedElastic` limits separately; never assume returning `Mono` eliminates blocking.
- If CPU is the bottleneck, optimize algorithms, batching, data, and core allocation before changing thread models.

Beyond raw performance, weigh operational complexity, debuggability, library support, team familiarity, transaction models, and compatibility requirements. A good choice meets SLAs and resource budgets at an acceptable operational cost.

## Common benchmarking mistakes

| Mistake | Why results mislead | Fix |
|---|---|---|
| Using different data or dependencies | Measures database/cache/network differences instead | Use identical dependencies and data state |
| Comparing JDBC-backed reactive vs. non-blocking reactive without noting it | Two configurations have distinct I/O behavior | Label native non-blocking vs. blocking adapters |
| Spawning unbounded virtual threads and claiming infinite scaling | Databases, pools, CPU, and memory remain finite | Apply concurrency caps and measure queues/pools |
| Reporting only requests/second | Hides p99, errors, and queueing delays | Report throughput, latency percentiles, and error rates |
| Running only steady load | Misses behavior during bursts or overload | Test steady-state, ramp-up, and bursts |
| Comparing open-loop with closed-loop | Arrival rates and latency accounting are incomparable | Use the same load model and document settings |
| Skipping warm-up and JIT | Measures an unstabilized build | Warm up sufficiently and repeat runs |
| Using `Thread.sleep` as the sole stand-in for I/O | Fails to model connection pools, sockets, drivers, and cancellation | Use test dependencies resembling real behavior |
| Ignoring queues and pools | Unclear whether bottleneck sits in executors or dependencies | Collect queue depth, pool pending, and worker utilization |

## Selection guidelines

Before deciding among reactive, platform threads, and virtual threads, determine:

1. Is the workload primarily I/O-waiting or CPU-consuming?
2. Do drivers and libraries offer genuinely non-blocking APIs?
3. What are concurrency levels and connection pool limits?
4. Are backpressure and stream processing needed across layers?
5. Where are queues, concurrency, timeouts, and cancellation controlled?
6. Do benchmarks share identical loads, dependencies, resources, load models, and warm-up?
7. Do results include p95/p99, errors, CPU, memory, threads, and queues?
8. Does each option's implementation and operational complexity fit the team?

Reactive, platform threads, and virtual threads address different facets of concurrency. Platform threads fit blocking models with controlled pools; virtual threads preserve blocking style under high wait concurrency; reactive coordinates event streams and demand cleanly when I/O sources support non-blocking. Only benchmarking under equal load, identical resource limits, and measuring both tail latency and operational cost reveals which model suits a real service.
