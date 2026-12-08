# Validating Optimizations Through Measurement and Real Resource Limits

Optimizing a reactive pipeline only counts when gains are verified by metrics under representative load. Code with fewer operators does not automatically run faster; raising concurrency may boost throughput within a range, yet can also exhaust connection pools, lengthen queues, and spike p99 latency.

In Project Reactor, performance depends simultaneously on Publisher structure, demand and backpressure, schedulers, active task counts, payload sizes, connection pools, and dependent service capacity. Therefore, measure before changing code, identify resource limits, and re-measure on the exact same workload to confirm whether an optimization truly improves the system or merely shifts the bottleneck elsewhere.

## 1. Start with a hypothesis and a baseline

Do not begin by raising `flatMap` concurrency, swapping schedulers, or adding caches on gut feeling. First describe the observable problem:

- Throughput falls short of targets as concurrent requests increase.
- p95 or p99 latency breaches SLOs even while average latency stays low.
- CPU is low yet requests wait long, possibly due to connection pools or external services.
- CPU is high and processing time scales with payload size.
- Heap or waiting object counts climb over time.
- Schedulers show many pending tasks or client queues grow.
- Timeout, retry, or cancellation rates jump once load crosses a threshold.

Next form a testable hypothesis. For example: "Raising inventory call concurrency from 8 to 16 will increase throughput because the pool has spare capacity, while p99 stays below 500 ms and pending acquire does not grow continuously."

A baseline must record configuration, application version, JVM, CPU/memory limits, instance count, connection pools, schedulers, test data, and load model. Without holding these constant, it is hard to tell which change caused the difference.

A measurement run should answer three questions: how much work the system processes, how long each task takes, and which resource caps the rate.

## 2. Measure the right metrics: throughput, latency, and tail latency

Throughput and latency capture two distinct sides of performance:

- **Throughput:** requests or events completed per unit of time, e.g., requests/second.
- **Latency:** time from receiving a request until producing the result.
- **Tail latency:** high percentiles such as p95, p99, or p99.9 reflecting the slowest requests' experience.

Never report average latency alone. If most requests take 30 ms while a small slice waits 2 seconds, the average hides a user-facing issue.

| Metric | Question to answer |
|---|---|
| Requests/sec or events/sec | How much work does the system complete? |
| p50 | What is the typical median experience? |
| p95 / p99 | Do slow requests breach the SLO? |
| Error rate | How many requests fail or time out? |
| In-flight requests | How many requests are active concurrently? |
| Queue depth / pending acquire | At which layer is work waiting? |
| CPU, heap, allocation, GC | What are computation and memory management costs? |
| Active/pending connections | Does the pool have enough connections or has it become a bottleneck? |

Measure time at the right boundaries. For example, a timer around the entire request reports end-to-end latency; a timer around an inventory call isolates that dependency's duration. Together, they separate internal processing from network or database wait time.

With retries, measure both per-attempt duration and overall request duration. A request succeeding after three retries can still breach an SLO even if each individual call is relatively fast.

## 3. Use benchmarks and load tests for their intended purposes

Microbenchmarks and load tests answer different questions.

**Microbenchmarks** suit comparing narrow processing costs such as object transformations, parsers, compute functions, or CPU-bound pipelines. In Java, JMH manages warm-up, measurement iterations, and forks to reduce JIT compiler bias.

~~~java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(2)
public class EventTransformBenchmark {
    private Event input;

    @Setup(Level.Trial)
    public void setup() {
        input = new Event("account-42", 1250);
    }

    @Benchmark
    public Event transform() {
        return transformEvent(input);
    }

    private Event transformEvent(Event event) {
        return new Event(event.accountId(), event.amount() * 2);
    }
}
~~~

This snippet illustrates JMH setup; `Event` and `transformEvent` are application-defined domain types. When benchmarking a synchronous Reactor pipeline, consume terminal results so actual work executes. `block()` may be used inside an isolated benchmark harness when collecting synchronous results, yet never copy that into an application event loop or request path.

**Load tests** evaluate the complete system: HTTP server, schedulers, connection pools, databases, networks, retries, and dependent services. They need production-like payloads and request distributions, sufficient duration to expose growing queues or resource leaks, and a clearly described load model.

A load test should record:

- Request send rate and actual concurrency.
- Ramp-up, steady-state, and cool-down durations.
- Payload distribution, cache hit/miss ratios, and expected error rates.
- Instance counts, CPU/memory limits, and pool settings.
- Throughput, latency percentiles, error rates, and resource metrics.

Never use microbenchmarks to claim how many requests per second a system can serve. Conversely, if load tests show overall slowness, benchmarking a small function can clarify whether a CPU transform is significant.

## 4. Avoid drawing conclusions from a single run

Measurement results can be skewed by JIT warm-up, GC, cold caches, DNS, fresh connections, noisy neighbors, or background load. For fair comparisons:

1. Run warm-up before capturing main metrics.
2. Keep environment and data identical between baseline and candidate.
3. Change one primary factor at a time to isolate causality.
4. Repeat multiple runs and compare distributions rather than a single number.
5. Measure long enough for the system to reach steady state.
6. Record throughput, tail latency, errors, and resources together.
7. Verify after stopping load that queues, pools, and heap return to normal.

Pick a load model matching your goal. Fixed-concurrency models show how the system behaves with a steady count of active requests. Fixed-arrival-rate models test behavior under a predetermined incoming rate. For systems with high tail latency, models pacing new requests on prior responses can mask delays via coordinated omission; configure load generators to account for full wait intervals.

Never push load indefinitely just to quote the highest throughput number. Find where the system starts violating SLOs or exhausting resources, then pick an operating point with headroom.

## 5. Observe Reactor pipelines with metrics

Metrics reveal where time and resources are spent. In Spring applications, Micrometer is commonly used to export metrics to monitoring backends.

You can name a pipeline segment and attach metrics:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import reactor.core.publisher.Flux;
import reactor.core.observability.micrometer.Micrometer;

Flux<EnrichedEvent> measured =
    source
        .name("event-enrichment")
        .tag("stage", "enrich")
        .tap(Micrometer.metrics(registry))
        .map(this::enrich);
~~~

This snippet requires a Reactor version with Micrometer integration and the corresponding dependencies. You can also use framework instrumentation or Micrometer Observation if the app standardizes tracing and metrics that way.

Place metrics at meaningful boundaries: request ingress, external service calls, database queries, CPU-bound transforms, and workflow completion. There is no need to instrument every minor operator if the numbers inform no decisions.

Monitor at least:

- Request rates, active requests, completions, and errors.
- Processing time per dependency and end-to-end per request.
- Retries, timeouts, cancellations, and fallbacks.
- Scheduler workers, pending tasks, and queues where observable.
- Connection pools: acquired, idle, pending acquire, and acquire timeouts.
- JVM: heap, allocation rate, GC pauses, thread counts, and CPU.
- Integration-layer queues/buffers and in-flight item counts.

Avoid high-cardinality tags like user ID, request ID, or order ID on metrics. Those belong in logs or traces. Metrics should use tags with bounded value sets such as operation name, outcome type, or target service.

## 6. Find bottlenecks by correlating metrics

A single metric rarely suffices to draw conclusions. Read metrics together:

| Symptom | Possibilities to check |
|---|---|
| High CPU, flat throughput | CPU-bound transforms, serialization, lock contention, or GC. |
| Low CPU, high latency, rising pending connections | Connection pool or database limiting progress. |
| Active requests rising and p99 climbing continuously | Arrivals exceed completion capacity; queues accumulating. |
| Rising scheduler pending counts | Work piling up on scheduler or blocking calls present. |
| Heap rising over time, frequent GC | Unbounded buffers/caches, large payloads, or retained references. |
| Retries and timeouts rising together | Unstable dependency or concurrency exceeding capacity. |
| Steady throughput yet rising error rate | Hitting a limit or a dependency starting to reject requests. |

Use Java Flight Recorder (JFR), GC logs, or profilers like async-profiler to pinpoint CPU hotspots, allocations, and locks. Heap dumps help when long-lived object retention is suspected. Thread dumps help spot blocked threads or exhausted pools.

With Reactor, BlockHound can be enabled in tests to catch certain blocking calls on threads disallowed from blocking:

~~~java
import reactor.blockhound.BlockHound;

@BeforeAll
static void installBlockHound() {
    BlockHound.install();
}
~~~

BlockHound does not replace profilers or load tests. It catches a class of blocking bugs, while real performance must still be measured under representative workloads.

## 7. Set concurrency bounds according to capacity

`flatMap` lets you limit active inner Publishers within a subscription:

~~~java
Flux<Inventory> inventories = productIds
    .flatMap(
        id -> inventoryClient.lookup(id),
        16,
        1
    );
~~~

Here, at most 16 inner Publishers are subscribed concurrently; the final parameter controls prefetch per inner Publisher. Appropriate values depend on service latency, connection pools, response sizes, and server-side limits.

Do not choose concurrency solely from CPU count. An HTTP call typically waits on I/O; suitable concurrency may differ from core count. Conversely, if the mapper runs CPU-bound work, excessive concurrency causes CPU contention and worsens tail latency.

Account for concurrency across multiple requests as well. If each request opens up to 16 inner calls and 100 requests run simultaneously, the system can generate roughly 1,600 active calls at that layer. A local `flatMap` cap is not an application-wide cap.

Use client-layer bulkheads or semaphores to enforce shared limits across all requests. Once limits are reached, define explicit behavior: wait in a bounded queue, reject early, or apply a business-valid fallback.

## 8. Bound schedulers and isolate blocking work

Do not offload everything to `Schedulers.boundedElastic()` just to "run in the background." Schedulers are finite resources with queues; if blocking tasks arrive faster than they complete, pending tasks still build up.

For blocking APIs that cannot yet be replaced, configure an appropriately bounded scheduler:

~~~java
Scheduler legacyIo = Schedulers.newBoundedElastic(
    24,
    200,
    "legacy-io"
);

Mono<Customer> customer =
    Mono.fromCallable(() -> legacyClient.loadCustomer(customerId))
        .subscribeOn(legacyIo);
~~~

Parameters cap workers and queued tasks per Reactor's API. Choose them based on legacy service capacity, process thread limits, and acceptable wait times. When the application shuts down, dispose of custom-created schedulers.

For CPU-bound work, `Schedulers.parallel()` usually fits better because workers align with CPU capacity. Never run JDBC, blocking file I/O, or slow synchronous calls on CPU-bound schedulers or event loops.

A scheduler with a bounded queue helps reject or surface overload sooner. Unbounded queues merely postpone failure and can grow heap until the system becomes unresponsive.

## 9. Bound connection pools and pending acquire

Raising `flatMap` concurrency without checking connection pools can simply leave more requests waiting for connections. Once a pool hits max connections, pending acquire climbs; end-to-end latency grows even while application CPU stays low.

With Reactor Netty, configure pool capacity and wait limits:

~~~java
ConnectionProvider provider =
    ConnectionProvider.builder("inventory")
        .maxConnections(80)
        .pendingAcquireMaxCount(160)
        .pendingAcquireTimeout(Duration.ofSeconds(2))
        .build();

HttpClient httpClient = HttpClient.create(provider);

WebClient inventoryClient = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(httpClient))
    .baseUrl(inventoryBaseUrl)
    .build();
~~~

This is an example configuration; add imports and select values matching target service connection limits, instance counts, timeouts, and real load. With 10 instances each opening up to 80 connections, the dependency could receive up to 800 connections from this application.

`pendingAcquireMaxCount` caps requests waiting for a connection. When that queue fills or times out, acquire errors should be monitored and handled as overload signals. Do not enlarge pools indefinitely to mask a lower-capacity dependency.

Configure distinct connect, response, and overall request timeouts per contract. Overly long timeouts hold in-flight requests and resources too long; overly short timeouts spike retries and can heap extra load onto a struggling dependency.

## 10. Backpressure and bounded queues

Backpressure allows downstream to request the number of elements it can process. Demand-compliant sources and operators adjust emission rates accordingly. However, not every source supports backpressure; hot sources, callback APIs, or message listeners may require explicit buffering, dropping, or pause/resume mechanisms.

A small test can verify demand with `StepVerifier`:

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void downstreamOnlyReceivesRequestedElements() {
    StepVerifier.create(Flux.range(1, 5), 0)
        .thenRequest(2)
        .expectNext(1, 2)
        .thenRequest(3)
        .expectNext(3, 4, 5)
        .verifyComplete();
}
~~~

The test starts with zero demand, then requests two elements followed by three elements. It checks a finite source's demand protocol, yet does not replace load testing a real external source.

For sources that cannot slow down, choose an explicit policy. For example, a bounded buffer emitting an error when capacity is exceeded:

~~~java
Flux<Event> bounded = hotSource
    .onBackpressureBuffer(
        256,
        dropped -> metrics.counter("events.buffer.overflow").increment(),
        BufferOverflowStrategy.ERROR
    );
~~~

Depending on business rules, drop oldest items, keep only the latest value, or reject when full. No single policy fits every event type: dropping a telemetry sample may be acceptable, whereas dropping a payment command is not.

`limitRate` adjusts how Reactor splits upstream requests; it is not a per-second rate limiter. When time-based rate limiting is required, use a token bucket, gateway limiter, or appropriate throttling mechanism. Never confuse demand batching with requests/second limits.

## 11. Estimating memory from in-flight data

A pipeline can retain data in many places: scheduler queues, operator prefetch, inner Publishers, response connections, buffers, and caches. Memory depends not only on request counts, but also on payload sizes and object graphs.

An initial estimate can use:

`Active data memory ≈ in-flight elements × average retained size per element + queue and object overhead`

This is only an estimate. Object graphs can share references, payloads can be compressed or backed by native buffers, and each operator maintains its own queues. Inspect retained heap, allocations, and direct memory with runtime tooling.

For instance, if 500 requests simultaneously hold responses averaging 200 KB, payloads alone can occupy around 100 MB before counting other objects, buffers, and queues. This is an illustrative calculation, not a universal prediction for every JVM.

Ways to ease memory pressure:

- Bound concurrency and prefetch to capacity.
- Use buffers with max sizes and overflow policies.
- Avoid `collectList()` on unbounded sources.
- Cache intentionally with size or TTL bounds.
- Release buffers/reference-counted resources when discarded.
- Map large payloads into compact DTOs if downstream does not need the entire object graph.
- Measure both heap and direct/native memory when using Netty.

## 12. Validating optimizations in an iterative loop

An optimization cycle can follow these steps:

1. **Define the target:** e.g., p99 under 400 ms at 300 requests/second with error rate below 0.1%.
2. **Capture baseline:** throughput, latency percentiles, errors, CPU, heap, GC, pending connections, and queues.
3. **Locate the bottleneck:** use metrics, traces, JFR, or profilers to find the constrained layer.
4. **Form one hypothesis:** e.g., reduce prefetch to cap queued payloads.
5. **Change one variable:** keep all other settings unchanged.
6. **Rerun the same workload:** identical warm-up, ramp-up, and measurement duration as baseline.
7. **Compare both gains and costs:** throughput, p99, error rate, CPU, memory, and queues.
8. **Test above target load:** check whether overload stays controlled or queues grow endlessly.
9. **Verify post-load recovery:** queues must drain, connections return to pools, and heap stabilize per application characteristics.

Report tables should record both configuration and results:

| Version | Concurrency | Throughput | p95 | p99 | Error rate | CPU | Pending queue |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | Measured value | Measured value | Measured value | Measured value | Measured value | Measured value | Measured value |
| Candidate | Measured value | Measured value | Measured value | Measured value | Measured value | Measured value | Measured value |

Never fill reports with guessed numbers. If throughput rises yet p99 or error rate breaches thresholds, the candidate fails the goal. If latency drops while CPU or memory exceeds quota, assess operational cost and headroom before accepting.

## 13. Testing behavior under overload

A healthy system is not merely fast at low load; it must respond predictably when demand exceeds capacity.

Increase load step by step and observe:

- Are requests rejected early when bulkheads or pools fill?
- Are queues bounded or growing endlessly?
- Do timeouts fire before requests tie up resources too long?
- Do retries amplify load against dependencies?
- Does cancellation release connections and buffers?
- Does the service recover once load drops?
- Does one slow dependency exhaust resources for unrelated requests?

Overload should surface clear signals such as 429/503 responses, categorized timeouts, overflow metrics, or pending acquire counts. Unbounded queue growth drives latency ever higher and can lead to memory exhaustion. Resource bounds let the system shed excess work to keep serving the rest.

## 14. Checklist before accepting an optimization

- Is there a baseline and a measurable hypothesis?
- Does the workload reflect real payloads, error rates, and concurrency?
- Were measurements warmed up and repeated in the same environment?
- Were p95/p99 inspected instead of averages alone?
- Were throughput, error rate, and cancellation measured together?
- Were CPU, heap, allocations, GC, and direct memory observed?
- Does `flatMap` concurrency align with dependency capacity?
- Do schedulers bound workers and queues?
- Do connection pools and pending acquire have limits?
- Do buffers, prefetch, and caches enforce size/TTL/overflow policies?
- Was backpressure verified under realistic demand?
- Under overload, does the system reject or shed load cleanly?
- After load drops, do queues and resources return to steady state?

In reactive Java applications, an optimization is validated only when metrics prove improvement on a representative workload and resource bounds remain respected. Measure a baseline, pinpoint the bottleneck, change one thing under a hypothesis, and re-measure throughput, tail latency, errors, and resource usage. `Mono`, `Flux`, schedulers, and backpressure provide the orchestration tools; metrics, benchmarks, load tests, and capacity bounds tell you whether a pipeline meets real operational conditions.
