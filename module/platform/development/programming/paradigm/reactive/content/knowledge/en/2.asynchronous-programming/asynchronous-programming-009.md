# Java Virtual Threads: Relationship to Blocking I/O and the Reactive Model

In server programming, a single request often waits on multiple I/O operations: querying a database, calling an HTTP service, reading a file, or receiving socket data. While waiting, the CPU may be idle yet the execution thread remains occupied. This is the intersection of three ways to organize asynchronous work: traditional platform threads, Java virtual threads, and the reactive model based on data streams.

This lesson belongs to the **Asynchronous Programming** chapter of the **REACTIVE_PROGRAMMING** module. The module helps learners understand asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. Virtual threads are an execution-layer option that helps blocking I/O code scale better; they relate to the reactive model in addressing the I/O waiting problem, though the two concepts do not directly replace one another.

## Learning Objectives

After this lesson, you will be able to:

- Explain why blocking I/O limits concurrency when each request occupies a platform thread.
- Describe how the JVM schedules virtual threads onto platform threads and why a virtual thread can yield its platform thread while waiting.
- Use an executor that creates one virtual thread per blocking I/O task.
- Distinguish scalability gained from virtual threads from Reactive Streams backpressure.
- Choose a suitable approach for systems using blocking libraries, reactive systems, and hybrid systems.

## 1. Why Does Blocking I/O Put Pressure on Threads?

Consider a request that needs to fetch customer information and a list of orders:

~~~java
Customer customer = customerRepository.findById(customerId);
List<Order> orders = orderRepository.findByCustomerId(customerId);
return new Dashboard(customer, orders);
~~~

Both repository calls may have to wait for the database to respond. With a blocking JDBC API, the calling thread pauses at the query call until a result arrives, an error occurs, or the call times out. If the two queries are independent, calling them sequentially also increases total response time; we can run them concurrently, yet thread organization governs how many requests the system can sustain at once.

In the traditional model, each request is typically handled by a platform thread. Platform threads map to OS resources and incur costs for creation, stack memory, and context switching. As concurrent requests grow, creating too many platform threads consumes memory and places additional load on the OS scheduler.

A thread pool caps the number of platform threads to control resources. However, when every thread in the pool is waiting on I/O, incoming tasks must queue even if CPU cores sit idle. Increasing pool size merely pushes the limit further out and can overload database or downstream service resources.

The core issue is not that waiting is inherently bad. The issue is that a waiting operation holds onto an expensive execution resource for the entire wait duration.

## 2. How Do Virtual Threads Address Wait Time?

A virtual thread is a lightweight thread managed by the JVM, standardized starting in Java 21. The JVM schedules many virtual threads onto a smaller set of platform threads, known as carrier threads. Consequently, a virtual thread does not remain permanently pinned to a single OS thread throughout its lifetime.

When a virtual thread performs a JDK-supported blocking operation—such as certain I/O or waiting operations—the JVM can unmount the virtual thread from its carrier thread. The carrier thread can then run another virtual thread while the first continues waiting. Once the result is ready, the virtual thread is scheduled to resume from where it paused.

This allows keeping the familiar sequential programming style:

~~~java
String response = httpClient.send(
    request,
    HttpResponse.BodyHandlers.ofString()
).body();

Customer customer = customerRepository.findById(customerId);
~~~

If these blocking calls run on virtual threads and the call path uses APIs capable of yielding the carrier thread, the JVM can manage large numbers of waiting tasks without dedicating one platform thread per task.

### Creating One Virtual Thread per Task

Java provides **Executors.newVirtualThreadPerTaskExecutor()** to create an executor that spawns a virtual thread for each submitted task:

~~~java
ExecutorService ioExecutor =
    Executors.newVirtualThreadPerTaskExecutor();

try {
    Future<Customer> customerFuture = ioExecutor.submit(
        () -> customerRepository.findById(customerId)
    );

    Future<List<Order>> ordersFuture = ioExecutor.submit(
        () -> orderRepository.findByCustomerId(customerId)
    );

    // Both queries have been submitted and can proceed concurrently.
    Customer customer = customerFuture.get();
    List<Order> orders = ordersFuture.get();

    return new Dashboard(customer, orders);
} finally {
    ioExecutor.close();
}
~~~

This example assumes both repositories use blocking APIs and the relevant types are declared. Both tasks are submitted before retrieving results, allowing them to proceed concurrently. **Future.get()** waits for each task's outcome; if the calling thread is itself a virtual thread, waiting can yield its carrier thread per JVM scheduling.

In production applications, manage executor lifecycles alongside the owning component or application lifecycle. There is no need to create a new executor per HTTP request. Close the executor when its owning component shuts down so pending tasks are handled and resources are released promptly.

An important point: this executor does not maintain a small pool to reuse virtual threads. It creates a new virtual thread per task. That fits the **one thread per task** principle; do not mechanically apply platform thread-pool sizing habits to virtual threads.

### Virtual Threads Do Not Make the CPU Faster

Virtual threads mainly help organize many tasks involving I/O wait time. They do not speed up CPU-bound calculations or add CPU compute capacity. If tasks are primarily computational, concurrency still must align with CPU core counts and load characteristics.

Nor should you assume unlimited tasks can be spawned without bounds. Although virtual threads are lighter than platform threads, each task still consumes memory and can hold application resources. In particular, databases, connection pools, external APIs, and quotas still have finite capacities.

## 3. Bounding Resources When Using Virtual Threads

Virtual threads lower the cost of waiting, yet they do not automatically protect downstream systems. If a service can process at most 40 concurrent calls, sending 5,000 tasks to it can still create bottlenecks even if all 5,000 tasks run on virtual threads.

Bound resources at the exact constrained point. The following example uses a **Semaphore** to cap concurrent calls to a dependent service:

~~~java
private final Semaphore partnerPermits = new Semaphore(40);

String callPartner(Request request) throws InterruptedException {
    partnerPermits.acquire();
    try {
        return blockingPartnerClient.call(request);
    } finally {
        partnerPermits.release();
    }
}
~~~

Each task can still run on a virtual thread, yet at most 40 tasks enter the service call region simultaneously. In real applications, pair concurrency limits with timeouts, cancellation handling, and error policies. When using connection pools, understand pool sizes and connection hold times to avoid building massive queues in front of the pool.

Several operational points to monitor:

- **Thread-local:** virtual threads support **ThreadLocal**, yet storing large values per thread can raise memory usage when many virtual threads exist. Avoid using **ThreadLocal** to cache heavy objects or shared resources in ways originally designed for small pools.
- **Pinning:** on some older JDK releases, a virtual thread could hold its carrier thread when blocked inside a **synchronized** block; this is called pinning. JDK 24 improved monitor behavior, though native or foreign function calls can still pin a carrier. When suspecting pinning, inspect using diagnostic tools matching your JDK version.
- **Timeouts and cancellation:** virtual threads do not replace timeouts for HTTP, JDBC, or remote calls. Set timeouts at the communication layer and specify how work stops when a user request is cancelled.
- **Pressure on downstream systems:** monitor active connections, queues, concurrency bounds, error rates, and latency for databases as well as external services.

Avoid wrapping a long I/O call inside a **synchronized** block unnecessarily. Beyond pinning risk on certain JDK versions, holding a lock while waiting prevents other threads from entering the guarded region.

## 4. At Which Layer Does the Reactive Model Solve the Problem?

The reactive model organizes data and events into asynchronous streams. Rather than issuing a synchronous call and waiting for a result, the program describes how data flows through a pipeline and how components coordinate on items, errors, or completion signals.

Reactive Streams defines the Publisher–Subscriber contract with four primary roles:

- **Publisher:** emits data to subscribed subscribers.
- **Subscriber:** receives subscription, data, error, or completion signals.
- **Subscription:** links publisher and subscriber and lets the subscriber request items or cancel subscription.
- **Processor:** acts as both subscriber and publisher, commonly used to transform or relay a data stream.

The basic signal sequence is:

1. Subscriber calls **subscribe** on Publisher.
2. Publisher calls **onSubscribe** and supplies a Subscription.
3. Subscriber calls **request(n)** to announce readiness for up to **n** items.
4. Publisher emits data via **onNext** according to requested demand, or terminates with **onComplete** or **onError**.

The Subscriber can also call **cancel()** to stop receiving further data. After a terminal signal, the publisher must not continue emitting **onNext** for that subscription.

### Backpressure Is a Key Differentiator

Backpressure is the mechanism allowing the consumer to regulate how much data the producer may send. A subscriber can request slices of data matching its processing capacity, instead of letting a producer push data faster than the consumer can absorb.

In Project Reactor, **Mono<T>** represents at most one element, while **Flux<T>** represents zero to many elements. Both implement Reactive Streams contracts and provide operators to combine, transform, filter, or handle errors.

For example, if two repositories return **Mono**, results can be combined without calling blocking APIs:

~~~java
Mono<Dashboard> dashboard =
    Mono.zip(
        customerRepository.findById(customerId),
        orderRepository.findByCustomerId(customerId)
    )
    .map(tuple ->
        new Dashboard(tuple.getT1(), tuple.getT2())
    );
~~~

**Mono.zip** subscribes to both sources and produces the combined result once both provide values. The example assumes the repositories are reactive repositories returning **Mono<Customer>** and **Mono<List<Order>>**. If the actual repositories use blocking JDBC, the snippet above does not magically turn JDBC into non-blocking I/O.

For a multi-element stream, you can limit how many inner tasks run concurrently:

~~~java
Flux<Customer> customers =
    Flux.fromIterable(customerIds)
        .flatMap(customerClient::findById, 32);
~~~

The parameter **32** caps how many inner publishers **flatMap** subscribes to concurrently. This is one way to control concurrency inside a pipeline; backpressure continues propagating demand across operators under the Reactive Streams contract. Concurrency limits still must align with downstream service capacity.

## 5. Virtual Threads vs. Reactive: Similarities and Differences

Both approaches are useful when an application performs many I/O operations and needs to serve many concurrent tasks. The difference lies in how work is expressed and how rate control works.

| Aspect | Virtual threads | Reactive model |
|---|---|---|
| Authoring style | Sequential, imperative; each task can run on one virtual thread | Declarative asynchronous pipelines using Publishers and operators |
| Blocking I/O | Can keep familiar blocking calls; JVM yields carrier when API supports it | Typically uses non-blocking I/O APIs so processing threads are not held waiting |
| Flow control | No automatic backpressure; needs semaphores, concurrency bounds, queues, or admission control | Reactive Streams provides **request(n)** and **cancel()** for demand propagation and cancellation |
| Error model | Exceptions, **try/catch**, **Future**, or task cancellation | **onError** signals and in-pipeline error-handling operators |
| Library integration | Convenient with synchronous libraries like JDBC or blocking clients | Suited to reactive-enabled libraries and continuous data pipelines |
| Watchouts | Downstream resource limits, ThreadLocal, pinning, executor lifecycles | Schedulers, subscription cancellation, backpressure, error handling, avoiding blocking calls on event loops |

You can think of virtual threads as reducing the cost of **waiting inside a task**, whereas reactive provides a contract for **propagating data and demand across an entire pipeline**. Both approaches can coexist in one system, provided boundaries are clearly defined.

### When to Choose Virtual Threads

Virtual threads are usually well suited when:

- The existing application uses JDBC, blocking HTTP libraries, or other synchronous APIs.
- Each request has a workflow naturally expressed as sequential steps.
- The team wants higher concurrency without rewriting the entire codebase into callback chains or reactive pipelines.
- Work is largely I/O-bound and dependencies can be protected with concurrency bounds, timeouts, and connection pools.

### When to Choose Reactive

Reactive is usually well suited when:

- Data arrives continuously, requiring stream processing or combining multiple event sources.
- The system needs end-to-end backpressure to regulate producers and consumers.
- Communication libraries, data-access drivers, and pipeline components all support non-blocking I/O.
- Composing, transforming, retrying, timing out, cancelling, and handling errors across a data stream are central to the business logic.

Neither choice is universally superior in every scenario. Weigh workload shape, existing libraries, streaming requirements, downstream capacity, and the team's operational readiness.

## 6. Combining Virtual Threads with the Reactive Ecosystem

An application can contain both blocking code and reactive code. What must be avoided is running blocking operations arbitrarily on a reactive framework's event loop. If an event loop is held inside a long JDBC query, it cannot process other events on time and can widen latency across requests.

If you must invoke a blocking library from Reactor, isolate that call on a scheduler meant for blocking work:

~~~java
Mono<Customer> customer =
    Mono.fromCallable(() -> blockingCustomerRepository.findById(customerId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

**fromCallable** defers the call until subscription; **subscribeOn** specifies the scheduler executing the pipeline's source section. **boundedElastic** is designed to isolate potentially blocking work with its own resource limits. This avoids occupying event loops, though it does not turn JDBC operations into non-blocking I/O and does not provide backpressure to the database itself.

If an entire processing path uses blocking APIs and business logic reads naturally sequentially, consider using virtual threads throughout that layer. If the system already has reactive drivers and pipelines need stream-level rate control, keeping the pipeline reactive is usually simpler. Avoid hopping back and forth between both models across too many layers, because context switching makes errors, cancellation, and timeouts harder to trace.

## 7. Evaluating Choices in a Real System

When assessing a change, trace the path of a concrete request:

1. List all I/O operations and identify which ones block.
2. Check whether libraries in use are synchronous or reactive; verify whether an API is genuinely non-blocking or merely a wrapper around a blocking API.
3. Measure wait time, CPU time, concurrent request counts, and connection pool utilization.
4. When using virtual threads, monitor waiting task counts and apply bounds for dependent services.
5. When using reactive, verify how demand propagates through the pipeline, which schedulers run each stage, and whether any blocking calls leak onto event loops.
6. Load-test both normal conditions and scenarios where dependencies slow down, fail, or exhaust connections.

Useful metrics include throughput, p50/p95/p99 latency, CPU and heap usage, thread counts, active connections, queue depth, and timeout/error rates. Never judge scalability solely by thread count: a system can spawn vast numbers of virtual threads and still stall at a connection pool or backend API.

## 8. Common Misconceptions

**"Virtual threads are reactive."** No. Virtual threads are an execution and thread-scheduling mechanism managed by the JVM. Reactive is a programming paradigm based on asynchronous data streams and the Publisher–Subscriber contract.

**"With virtual threads, concurrency limits are unnecessary."** Incorrect. Virtual threads cut waiting overhead, yet they do not expand database capacity, external APIs, or memory. Resource bounds at bottlenecks are still required.

**"Blocking libraries can be used anywhere in a reactive application."** Avoid this. Blocking calls on an event loop hold the processing thread and delay many other requests. Use reactive APIs or isolate blocking segments onto an appropriate scheduler.

**"Reactive is always faster than virtual threads."** Cannot be assumed without measurement. Effectiveness depends on workload type, implementation, libraries, dependency latency, and code maintenance costs.

**"Virtual threads speed up CPU-bound computations."** No. They help utilize platform threads better while tasks wait. Heavy computational work still requires scheduling according to CPU capacity.

## 9. Applied Exercise

An endpoint must call three services: customer profile, payment history, and shipment list. All three currently expose only synchronous HTTP clients. Each call averages 150 ms, though occasionally one service takes up to 2 seconds. The system has a limit of 60 concurrent connections per service.

Design two approaches:

- **Option A:** use virtual threads, dispatch the three independent calls concurrently, aggregate results, and enforce appropriate limits per service.
- **Option B:** use WebClient or an equivalent reactive client, combining the three sources with Reactor operators.

When comparing, answer:

1. In each option, which operation waits on I/O and which thread is held while waiting?
2. Where is the 60-connection limit enforced? What happens if 500 concurrent requests hit the endpoint?
3. If payment history responds slowly, how does each approach throttle queued work and how does each propagate backpressure?
4. When an HTTP request is cancelled or times out, how are child calls stopped?
5. Which metrics will you measure to verify the chosen option improves latency without overloading downstream services?

A solid design explains both the execution model and resource limits. Base your decision on system characteristics and load-test measurements rather than thread counts or operator counts in source code.

## Conclusion

Virtual threads allow Java to handle many blocking I/O tasks using familiar sequential code while the JVM manages yielding and reusing carrier threads. Reactive Streams organizes data into asynchronous pipelines and adds backpressure so subscribers regulate received data volume. Understanding both layers enables choosing virtual threads for blocking-library stacks, reactive for flow-controlled data pipelines, or combining them across explicitly controlled boundaries.
