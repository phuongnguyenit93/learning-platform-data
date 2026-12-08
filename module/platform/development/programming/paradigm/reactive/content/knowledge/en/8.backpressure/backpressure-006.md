# Queues and Asynchronous Boundaries Alter Demand

Backpressure allows a Subscriber to regulate how many elements a Publisher is permitted to emit. However, in a real pipeline, requests do not necessarily travel unmodified from the final Subscriber all the way to the source. Operators may introduce queues, pre-request a batch of data (prefetch), group multiple elements into one result, or process multiple inner Publishers concurrently. These queues and asynchronous boundaries allow parts of a pipeline to operate independently, while also changing how demand propagates and how much data resides in memory.

This lesson belongs to the **Backpressure** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice Mono, Flux, operator composition, schedulers, error handling, and testing Java pipelines. Understanding queues and asynchronous boundaries helps predict pending load, memory bounds, and throttling behavior more accurately.

The code snippets illustrate Reactor APIs. Names such as eventSource, log, metrics, Customer, and blockingRepository represent application components; some imports and domain declarations are omitted to focus on operator behavior.

## Learning Objectives

After this lesson, you will be able to:

- Explain why operators that create asynchronous boundaries usually require a queue between producer and consumer.
- Distinguish downstream demand from requests prefetched upstream.
- Analyze how publishOn, flatMap, and buffer change the amount of data requested or retained.
- Choose prefetch sizes and concurrency limits based on processing capacity and memory.
- Select an appropriate policy when an emitting source cannot slow down: buffer, drop, latest, or error.
- Test demand and cancellation behavior with StepVerifier, and monitor queues in production.

## 1. Why does a pipeline need queues?

In a synchronous processing chain, elements typically flow sequentially through operators. Only after a step finishes the current element does it pass the element to the next step. Without an asynchronous boundary, steps can coordinate directly through calls and signals without maintaining a separate queue solely to decouple execution speeds.

When a step switches to another scheduler, producer and consumer can run on different threads. The producer may emit elements while the consumer is still processing an earlier one. A queue between the two sides temporarily holds pending elements:

~~~text
Producer
   |
   |  emits elements per demand / prefetch
   v
+--------------------+
| Queue at async     |
| boundary           |
+--------------------+
   |
   |  consumer pulls elements
   v
Consumer on another scheduler
~~~

A queue decouples emission time from processing time. If the producer is temporarily faster than the consumer, elements are retained for the consumer to pick up later. If the consumer is faster than the producer, the consumer may have to wait for the next element.

Queues do not increase long-term processing capacity. If the average arrival rate exceeds the consumption rate over an extended period, the number of queued elements grows until the queue is full or memory runs out. Backpressure must work alongside queues to bound pending work or enforce a policy when the source cannot slow down.

## 2. Demand changes across an asynchronous boundary

In Reactive Streams, the final Subscriber sends request(n) upstream. Across a simple synchronous operator chain, requests can propagate relatively directly. Across an asynchronous boundary, an operator may pre-request a batch of elements to fill its queue.

Example with Reactor:

~~~java
Flux<Integer> pipeline =
    Flux.range(1, 100)
        .map(value -> value * 10)
        .publishOn(Schedulers.parallel(), 16)
        .map(value -> expensiveCalculation(value));
~~~

publishOn switches processing of subsequent signals to the specified scheduler. It introduces an asynchronous boundary and uses a queue to transfer elements from upstream to the downstream worker. The parameter 16 is the prefetch: the number of elements publishOn pre-requests from upstream for its queue.

Suppose the final Subscriber has initially requested zero elements. publishOn may still issue an initial request to fill its queue according to its prefetch policy. As the consumer processes and drains elements from the queue, the operator continues requesting more data in batches. Thus, the request count observed at the source can be larger than the current demand sent by the final Subscriber.

Prefetch does not mean the final Subscriber has consumed those elements. It only indicates that the operator has asked upstream for permission to emit a batch in advance to keep ready. Already-emitted elements may still be sitting in the queue waiting for downstream processing.

### publishOn and subscribeOn serve different roles

- **publishOn** changes the scheduler used for downstream signals starting from where the operator is placed. It creates an asynchronous data-transfer boundary and typically includes a queue and prefetch.
- **subscribeOn** specifies the scheduler that performs the subscription process and requests the upstream source. It is useful for controlling where the source begins executing, especially when source initialization must run on a suitable scheduler.

Example:

~~~java
Mono<Customer> customer =
    Mono.fromCallable(() -> blockingRepository.findById(customerId))
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel())
        .map(this::toCustomerView);
~~~

The blocking repository call executes on boundedElastic. After the publishOn boundary, the view transformation step runs on parallel. Scheduler selection should match the type of work: boundedElastic is suited for isolating potentially blocking tasks; parallel is typically suited for short CPU-bound computations. Do not insert publishOn just hoping to speed things up; every added boundary can introduce a queue and scheduling overhead.

## 3. Prefetch and queue size

Prefetch is the number of elements an operator requests ahead of time so data is ready when downstream needs it. It is usually expressed as an element count, not byte size. With large or unevenly sized elements, the same prefetch count can still consume vastly different amounts of memory.

With publishOn, prefetch can be specified explicitly:

~~~java
Flux<Event> events =
    eventSource()
        .publishOn(Schedulers.parallel(), 32)
        .map(this::enrich);
~~~

The value 32 allows publishOn to pre-request up to a batch according to that prefetch configuration. As downstream consumes data, the operator continues requesting more in batches to keep data ready. Exact replenishment threshold details are operator implementation behavior; when designing applications, rely on contracts and measurements rather than depending on a fixed internal number.

Large prefetch can reduce consumer waiting when the producer can emit fast, but increases the volume of data that can sit in the queue. Small prefetch reduces pre-held data, but can cause the consumer to wait frequently for the source, especially when element creation latency is high.

### Memory estimation

An initial estimate for a queue can use:

\[
\text{Queue memory} \approx
\text{number of held elements} \times
\text{average size per element}
\]

For example, if a boundary holds roughly 32 elements and each element averages 8 KB, the payload portion may be around 256 KB for that queue. This is only an estimate: there are also reference overheads, queue structures, object graphs, and other queues in the pipeline.

If a pipeline has three asynchronous boundaries, each with its own prefetch, the total pending data can be much larger than looking at a single prefetch parameter suggests. When elements hold lists, arrays, or large payloads, measure actual object sizes and consider byte-based limits at the application layer if needed.

## 4. Operators that can alter demand

### buffer: one downstream request can require many upstream elements

buffer(n) collects up to n source elements into a List and emits that List as a single output element. The unit of demand after buffer is a batch, whereas the unit of demand before buffer is an individual element.

~~~java
Flux<List<Integer>> batches =
    Flux.range(1, 100)
        .doOnRequest(n -> log.info("Source received demand: {}", n))
        .buffer(10)
        .doOnRequest(n -> log.info("Batch demand: {}", n));
~~~

If downstream requests one batch, buffer must collect elements to form that batch. For a full batch, one output request can require up to ten input elements. If the source completes before the batch is full, buffer can emit a final batch containing fewer than ten elements.

This demonstrates why request numbers on the two sides cannot be compared directly if operators have changed data structure. Identify the exact unit each stage consumes: a single Event, a List<Event>, or a group of results.

buffer can hold data in memory while downstream has not requested the next batch. For time-based or condition-based buffers, you also need to understand when batches emit and how the final batch is handled. Avoid large batches if individual elements are large or batch processing times are erratic.

### flatMap: multiple inner Publishers and multiple queues

flatMap can subscribe concurrently to multiple inner Publishers. Two key parameters are concurrency and prefetch:

~~~java
Flux<OrderView> views =
    Flux.fromIterable(orderIds)
        .flatMap(
            id -> orderClient.findById(id),
            8,
            4
        );
~~~

In this example:

- 8 limits the number of concurrently subscribed inner Publishers.
- 4 is the prefetch per inner Publisher in how flatMap consumes inner sources.

When there are multiple inner Publishers, each source can have pending data. Total active work depends on concurrency, prefetch, response speed, and internal queues of the involved operators. Increasing concurrency can raise throughput when I/O sources are independent, but also increases connections and pending work. Increasing prefetch can reduce gaps between data fetches, but increases pre-requested data.

If output order must match source order, consider concatMap or flatMapSequential according to business requirements. These operators have different combination and queuing policies. Choose the operator based on ordering requirements and concurrency level, not throughput alone.

### limitRate: splitting large requests

limitRate helps tune how requests are propagated upstream:

~~~java
Flux<Event> events =
    eventSource()
        .limitRate(64)
        .map(this::process);
~~~

When downstream requests a large volume of data, limitRate splits the upstream request into smaller batches per the configured limit. This is useful when the source can satisfy large demand, yet the application wants to avoid requesting too much at once.

limitRate is not a scheduler boundary and does not replace flatMap's concurrency limit. It adjusts how demand propagates, whereas publishOn coordinates execution across an asynchronous boundary and flatMap controls the number of concurrently active inner Publishers.

## 5. When the source cannot slow down

Backpressure works best when the source can obey requests. However, some hot sources or external callback APIs emit events on their own schedule, regardless of how many elements the subscriber is ready to receive.

Examples: a sensor sending periodic samples, a message broker pushing messages at its own pace, or a callback receiving events from a library without Reactive Streams support. When the consumer is slower than the producer, the adapter needs a clear policy for elements arriving when there is no demand.

Reactor provides several operators to select a policy:

| Policy | Operator | Behavior when downstream cannot keep up |
|---|---|---|
| Hold pending elements | onBackpressureBuffer | Stores elements in a queue; a bound should be chosen to avoid unbounded memory growth |
| Discard newly arrived elements | onBackpressureDrop | Drops elements arriving when there is no demand |
| Keep newest value | onBackpressureLatest | Holds the most recent value for downstream to receive when demand returns |
| Signal error | onBackpressureError | Terminates with an error when an element arrives without demand |

The onBackpressure* operators generally request upstream unboundedly and then apply their policy afterward. This means they do not slow the producer down. They control what happens to data when downstream is unready.

### Bounded buffer

~~~java
Flux<MarketTick> ticks =
    hotMarketFeed()
        .onBackpressureBuffer(
            500,
            dropped -> log.warn("Queue full, cannot retain tick {}", dropped)
        );
~~~

The example uses a queue bounded to 500 elements. When the bound is exceeded, the overflow callback is invoked; the operator signals an overflow error per this overload's policy. The application must decide how to handle that error at the appropriate layer—for example, raising an alert, stopping consumption, or switching to a fallback source.

Do not default to an unbounded buffer for hot sources. If the producer keeps running faster than the consumer over a long time, the queue will keep growing and may exhaust the heap. A finite queue forces the application to choose a behavior when full: fail, drop data, or slow down at the source if supported.

### Drop and latest

For data where every event matters, dropping data may be unacceptable. Yet for continuous state data such as current position or the latest sensor reading, retaining every old value is sometimes unhelpful:

~~~java
Flux<SensorReading> latestReadings =
    sensorFeed()
        .onBackpressureLatest();
~~~

If the consumer is busy, the operator retains the newest value instead of accumulating every incoming one. When downstream has demand again, it receives the latest retained state. Intermediate values may be discarded, so this policy is only suitable when business rules permit losing older samples.

onBackpressureDrop fits when excess events can be discarded and the system can record the drop count. Do not use drop to mask a slow consumer in transaction or audit streams that require completeness.

## 6. Full queues and choosing bounds

A full queue signals that the producer has generated data faster than the consumer could process it over some interval. At that point, the system needs an intentional decision:

1. **Slow down upstream:** if the source supports demand or has pause/resume mechanisms, propagate backpressure or pause emission.
2. **Increase consumer capacity:** optimize processing, raise bounded concurrency, or allocate more workers if backend resources allow.
3. **Hold bounded data:** choose capacity suited to the bursts the system must absorb and set an overflow policy.
4. **Selectively drop data:** use only when business rules tolerate losing events, while metering drop counts.
5. **Reject or fail:** if timely processing cannot be guaranteed, fail early and let the caller decide on retry or fallback.

One way to estimate capacity is to look at how many more elements per second the producer emits than the consumer processes and how long the system must absorb a burst:

\[
\text{Required capacity} \approx
(\text{arrival rate} - \text{processing rate})
\times \text{burst duration}
\]

Suppose a producer can send 1,000 events/second, the consumer processes 700 events/second, and the system needs to absorb a burst lasting 2 seconds. The estimated accumulated difference is 600 events. This is an initial reference level; add a safety margin and examine element sizes, actual processing times, and post-burst recovery capacity.

If the producer remains faster than the consumer after the burst ends, the queue continues to grow. No finite capacity can solve a sustained imbalance; either the emission rate or processing capacity must be adjusted.

## 7. Distinguishing queue, prefetch, and backpressure

Three related concepts answer different questions:

| Concept | Question | Example |
|---|---|---|
| Queue | Where are emitted-but-unprocessed elements held? | Queue at publishOn or buffer |
| Prefetch | How many elements does an operator pre-request to keep data ready? | publishOn(scheduler, 16), flatMap(..., 8, 4) |
| Backpressure | How does the Subscriber signal consumption capacity? | request(n), cancel() |

Queues store elements. Prefetch decides how much data is pre-requested to fill a queue or support processing. Backpressure is the mechanism coordinating demand between components. Simply increasing prefetch or capacity without controlling arrival and processing rates can worsen memory issues.

Backpressure also does not mean the entire application has no queues. A pipeline can comply with Reactive Streams at the Publisher–Subscriber boundary yet still accumulate data in queues managed by operators, adapters, clients, or message brokers. Monitor both the pipeline and integrated components.

## 8. Observing queues and demand in operations

To identify a boundary causing a bottleneck, observe metrics on both upstream and downstream sides:

- **Requested elements:** track requests via doOnRequest before and after boundaries.
- **Emission and processing rates:** compare elements/second on both sides of the queue.
- **Queue depth:** measure pending elements if the component exposes this metric.
- **Wait time:** measure how long an element sits in a queue before being processed.
- **Overflows and drops:** count dropped elements or queue-full occurrences.
- **Concurrency and prefetch:** record actual configurations of flatMap, publishOn, and related operators.
- **Memory:** monitor heap, allocation rate, and GC pauses, especially when elements hold large object graphs.

You can attach hooks to observe demand and elements:

~~~java
Flux<Event> pipeline =
    eventSource()
        .doOnRequest(n -> metrics.recordUpstreamRequest(n))
        .doOnNext(event -> metrics.recordReceived())
        .publishOn(Schedulers.parallel(), 32)
        .doOnNext(event -> metrics.recordProcessed());
~~~

The example illustrates probe placement. The metrics names represent application APIs. The hook before publishOn measures receipts from the source; the hook after publishOn measures elements that crossed the boundary and reached subsequent processing. If subsequent processing can fail, cancel, or drop elements in a later operator, add metrics at the exact point you want to count.

Do not measure only total element counts at the end of the pipeline. If output counts drop, the cause could be filtering, dropping, errors, cancellation, or a slow source. Placing metrics at boundaries helps distinguish these cases.

## 9. Testing demand and asynchronous boundaries

StepVerifier allows creating a subscriber with a deterministic initial demand. You can use doOnRequest to observe requests an operator sends upstream.

~~~java
AtomicLong upstreamRequested = new AtomicLong();

Flux<Integer> pipeline =
    Flux.range(1, 100)
        .doOnRequest(upstreamRequested::addAndGet)
        .publishOn(Schedulers.parallel(), 8);

StepVerifier.create(pipeline, 0)
    .thenRequest(1)
    .expectNext(1)
    .thenCancel()
    .verify();

assertTrue(upstreamRequested.get() > 0);
~~~

The final subscriber starts with zero demand. Even so, publishOn can prefetch from the source per its configuration of 8 elements to fill its queue. The test only asserts that upstream received requests; avoid relying on an exact internal number in case Reactor versions or pipeline structure change.

Testing demand-unit changes across buffer:

~~~java
AtomicLong sourceDemand = new AtomicLong();

Flux<List<Integer>> batches =
    Flux.range(1, 20)
        .doOnRequest(sourceDemand::addAndGet)
        .buffer(4);

StepVerifier.create(batches, 0)
    .thenRequest(1)
    .expectNext(List.of(1, 2, 3, 4))
    .thenCancel()
    .verify();

assertTrue(sourceDemand.get() >= 4);
~~~

One batch request requires the source to supply elements to form the batch. The example verifies that demand propagated to the source while also checking the emitted batch values. If operators or prefetch settings change, re-evaluate the measured boundary instead of hardcoding assumptions about total requests.

For hot sources or schedulers with their own execution timing, avoid testing with sleep. Use StepVerifier, TestPublisher, or Reactor's virtual scheduler where appropriate to control time and signals deterministically.

## 10. Process for choosing queues and prefetch

When adding an asynchronous boundary to a pipeline, answer these in order:

1. **Why separate schedulers?** Identify which step needs to run on a different thread, such as blocking I/O or CPU computations.
2. **How large is each element?** Assess the actual heap a queue could retain.
3. **How much ready data does the consumer need?** Start with a small prefetch, then measure wait times and throughput.
4. **How many boundaries and inner Publishers exist?** Account for the total queues that can exist, plus concurrency and prefetch of each branch.
5. **Does the source obey requests?** If yes, let backpressure throttle. If not, choose a bounded buffer, drop, latest, or error per business requirements.
6. **What happens when the queue is full?** Define how to fail, retry, reject, or drop data.
7. **Where to measure?** Track demand, input/output rates, queue depth, wait latency, and memory.

Do not increase prefetch just to make a short benchmark faster. Test steady load, bursts, slow consumers, source errors, and cancellation scenarios. A sound configuration maintains adequate throughput without letting latency and memory grow out of control.

## 11. Practice exercise

A system receives 2,000 order events per second from a hot source. An enrichment service processes 1,500 events per second on average, though it can burst to 2,200 events per second briefly. Each enriched event occupies an average of 4 KB in memory. Final clients sometimes request data only in batches of 50 elements.

Design the pipeline and queue policy:

1. Choose where to place publishOn if the enrichment step must run on a separate scheduler. Pick an initial prefetch and explain its impact on pending data.
2. Determine whether to use buffer(50) to build batches for the client. Explain why one request for a batch differs from demand for a single event.
3. If using flatMap to call the enrichment service asynchronously, choose concurrency and prefetch based on connection limits and service capacity.
4. Since the hot source cannot slow down, choose among a bounded buffer, drop, latest, or error. Explain the business impact of dropping events.
5. Estimate queue memory during a burst and propose metrics to alert when the queue approaches capacity.
6. Write a StepVerifier test starting with zero demand, requesting one batch, and asserting that the source receives requests across the buffer boundary.

A good solution clarifies where data is held, the unit of demand at each layer, the full-queue policy, and how the system recovers after a burst. There is no single prefetch number right for every application; start from resource limits and validate with load measurements.

## Conclusion

Queues decouple emission and consumption rates at asynchronous boundaries. Prefetch lets operators pre-request data to keep work moving, while operators like buffer and flatMap change the unit of demand or degree of concurrency. When a source cannot obey requests, the application must choose an explicit policy for excess data: buffer with bounds, drop, keep the latest value, or signal an error. Understanding these boundaries helps control memory, latency, and backpressure throughout a Reactor pipeline.
