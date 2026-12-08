# Measuring the Cost of Mapping, Copying, and Multiple Forwarding Layers

Layered architecture establishes boundaries that keep code responsibilities clear and make software easier to change. When data crosses those boundaries, the application may need to map DTOs, copy collections, convert types, or pass through multiple services and adapters. These operations have CPU, memory allocation, and latency costs. However, the number of classes in the codebase does not automatically tell you how slow an application is.

Before deciding whether to merge a mapping step or eliminate a forwarding layer, you first need to measure under conditions representative of how the application actually runs. A method call within the same JVM can be very cheap and inlined by the JIT compiler; a call across the network or to a database can take milliseconds. Therefore, you must distinguish the number of steps in a diagram from the actual cost of each step.

In the **Learning Software Organization with Layered Architecture** module, the goal is to keep responsibilities between Presentation, Application, Domain, and Data Access clear while knowing how to evaluate the cost of those boundaries. Evidence-based optimization starts with data, identifies the bottleneck, and changes the exact part causing the cost while preserving contracts and testability.

## 1. Types of costs that can arise

When a request traverses layers, several common cost groups appear:

| Cost source | Examples | Potential impact |
|---|---|---|
| Data mapping | Request DTO to command, entity to response DTO | CPU to read fields, convert types, invoke mappers |
| Data copying | Creating new lists, copying objects or byte arrays | Memory allocation, increased garbage collection pressure |
| Representation conversion | JSON serialization, date/time parsing, currency formatting | CPU, temporary memory, and payload size |
| Multiple in-process hops | Controller calling facade, service, handler, repository adapter | Extra calls, orchestration, potentially extra objects and auxiliary logic |
| Out-of-process communication | HTTP/gRPC, message broker, database | Network latency, serialization, connection pools, timeouts, and retries |
| Excessive querying or data loading | N+1 queries, loading a large aggregate just to display a few fields | I/O, database CPU, and memory |

Not every mapping creates a full deep copy. A mapper might instantiate a new object while reusing immutable references; a conversion might only read a few fields. Conversely, copying a large collection or byte array can be quite expensive. You need to measure the actual operation rather than lumping everything under a single label of "layer overhead".

## 2. Multiple logical layers do not mean multiple network hops

A Spring Boot application can run controllers, application services, domain objects, and repository adapters inside the same JVM. These components may reside in different packages or modules, yet at runtime they are simply in-process method calls.

~~~mermaid
flowchart TD
    C[Controller]
    A[Application Service]
    D[Domain Model]
    R[Repository Adapter]
    DB[(Database)]
    C -->|method call| A
    A -->|method call| D
    A -->|method call| R
    R -->|SQL / network I/O| DB
~~~

Internal calls cost far less than most out-of-process I/O, though they cannot be assumed free. A chain of facades or wrappers might perform logging, validation, object conversions, configuration lookups, or extra allocations. The JIT compiler can inline simple calls when conditions are met, but you should not rely on that assumption to skip measuring.

You should also distinguish two types of "multiple forwarding layers":

- **In-process forwarding:** one method calls another, possibly adding mapping or orchestration.
- **Forwarding across deployment boundaries:** one service calls another HTTP service, database, or broker. Cost typically includes network, serialization, scheduling, and failure modes.

Separating packages or modules to protect dependency direction generally adds no network hops. Conversely, turning a module into a microservice can turn a function call into a network call and substantially alter performance and reliability characteristics.

## 3. Measure at the request level before optimizing a single line of code

Start from a concrete business flow, such as `GET /api/orders/{id}` or `POST /api/orders`. Identify the latency users care about and the main parts of the flow:

1. Receiving the request and parsing the payload.
2. Validation and converting the request DTO into a command/query.
3. Executing Application and Domain logic.
4. Reading or writing data via the repository.
5. Converting the result into a response DTO.
6. Serializing and sending the response.

Measure total time and key segments to see where cost is concentrated. An endpoint taking 180 ms does not mean 30 ms of mapping is the primary cause if the database accounts for 150 ms. Optimizing mapping when queries consume nearly all the time may produce no noticeable gain.

Useful metrics:

- **Latency:** time to complete a request; inspect median, p95, and p99 to see the distribution tail.
- **Throughput:** requests completed per second under defined load conditions.
- **CPU time:** CPU time actually spent on processing.
- **Allocation rate:** memory allocated over time or per request.
- **GC activity:** garbage collection frequency and duration.
- **Payload size:** request/response size and data passed between components.
- **Database/network time:** I/O wait time, query count, external service call count.

Do not look only at the average. A mapping may be very fast on small payloads yet cause memory pressure when handling lists of tens of thousands of elements. p95/p99 and allocation rate can expose issues hidden by average latency.

## 4. Use tracing to find costly forwarding steps

Distributed tracing lets you observe a request across multiple spans. In Spring applications, Micrometer Observation and OpenTelemetry can help collect traces; instrumented libraries can automatically create spans for HTTP clients, databases, or message brokers.

A simple trace might show:

~~~text
POST /api/orders                         240 ms
  parse + validation                      4 ms
  map request -> command                  1 ms
  PlaceOrderUseCase                      18 ms
    load product                          9 ms
    domain calculation                    1 ms
    save order                            11 ms
  map result -> response                  1 ms
  JSON serialization                      2 ms
  other / scheduling / network            ...
~~~

The numbers above only illustrate how to read a trace, not timing targets. When analyzing a real trace:

- Look for spans taking a large share of time and spans repeated many times.
- Check whether a single request calls the same repository or API multiple times.
- Spot N+1 queries, unnecessary retries, or sequential calls that could be coordinated.
- Compare I/O wait time with CPU time.
- Use the trace ID to connect logs and metrics without recording sensitive data in spans.

Tracing has overhead, and sampling may skip some requests. When measuring very small latencies, do not conclude the cost of a 20-microsecond mapper solely from heavily instrumented traces. Tracing fits finding flow-level bottlenecks; profiling and microbenchmarks are better suited for analyzing very small pieces of code.

## 5. Use a profiler to measure CPU and memory allocation

Java Flight Recorder (JFR) can capture events for CPU sampling, allocations, garbage collection, locks, and I/O during an application run. Profilers such as async-profiler can also generate flame graphs to show which methods consume CPU or allocate many objects.

When profiling:

- Use data and load close to production, including list sizes and request distributions.
- Run long enough for JIT warm-up and steady workload.
- Inspect both CPU profiles and allocation profiles; a method may use little CPU yet allocate objects continuously.
- Distinguish allocations in application code from allocations in JSON, ORM, or libraries.
- Compare before and after using the same environment, data, and load scenario.

A flame graph showing a wide mapper method does not automatically prove the mapper must be deleted. It shows that the method consumes a portion of CPU in the measured workload. Check call counts, data sizes, and opportunities to reduce work while preserving the contract.

## 6. Microbenchmark mapping properly with JMH

If you need to compare two mapping approaches, such as a hand-written mapper versus a code-generated mapper, you can use JMH. Do not measure by running a loop in `main` and reading wall-clock time, because JIT, dead-code elimination, warm-up, GC, and JVM factors can skew results.

Minimal benchmark example:

~~~java
@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class OrderMappingBenchmark {

    private OrderEntity source;
    private OrderMapper mapper;

    @Setup
    public void setup() {
        source = TestData.largeOrderEntity();
        mapper = new OrderMapperImpl();
    }

    @Benchmark
    public OrderResponse mapWithMapper() {
        return mapper.toResponse(source);
    }

    @Benchmark
    public OrderResponse mapManually() {
        return new OrderResponse(
                source.getId(),
                source.getCustomerName(),
                source.getLines().stream()
                        .map(line -> new OrderLineResponse(
                                line.getProductId(),
                                line.getQuantity(),
                                line.getUnitPrice()
                        ))
                        .toList()
        );
    }
}
~~~

This is an illustrative skeleton; the data classes, mapper, and JMH build setup must be defined in the project. When running benchmarks, ensure:

- Warm-up iterations so the JVM reaches a relatively stable optimization state.
- Multiple measurement iterations and multiple JVM forks to reduce process-state effects.
- Returning results or using `Blackhole` to avoid compiler elimination of unused work.
- Representative data: small objects, large objects, empty collections, and large collections.
- JMH profilers such as the GC profiler when comparing allocations.
- Comparing on the same Java version, hardware, and JVM configuration.

JMH measures an isolated snippet of code. Its results do not directly state how much faster a production endpoint will be, because the endpoint also includes framework overhead, serialization, database, network, and concurrent load. Use benchmarks to choose an implementation for a specific operation, then verify with load testing or application-level profiling.

## 7. Measure mapping, copying, and allocation separately

To understand the cost, identify precisely what the mapper is doing:

- Is it creating a single new response object or an entire nested object tree?
- Is it copying an entire list or only creating a view/stream?
- Is it converting dates/times, currencies, or enums?
- Is it loading lazy ORM relationships during mapping?
- Is it serializing JSON inside the mapper or in the web layer?
- Is it creating intermediate collections across multiple `stream/map/toList` steps?

For example, mapping a list of orders to responses:

~~~java
List<OrderResponse> responses = orders.stream()
        .map(orderMapper::toResponse)
        .toList();
~~~

This snippet allocates the result list and typically allocates a response object per element. If each response contains a list of order lines, allocated objects can grow with the total line count. If the mapper accesses lazy relationships, conversion may unintentionally trigger multiple queries. Therefore, profiler output and SQL traces should be examined together.

You can optimize by querying a projection containing only the fields needed for display, avoiding loading an unnecessary entity graph. However, do not move complex queries into the controller; keep queries in Application ports and Infrastructure adapters.

Sometimes copying can be avoided by using immutable collections or safely sharing references. Yet if data can be mutated after sharing, skipping a copy can introduce aliasing bugs and race conditions. Performance is not a reason to ignore data ownership and immutability.

## 8. Measuring the cost of multiple forwarding layers

An internal call chain might look like this:

~~~text
Controller
  -> Facade
    -> Application Service
      -> Command Handler
        -> Domain Service
          -> Repository Port
            -> JPA Adapter
              -> Spring Data Repository
                -> Database
~~~

Not every link is redundant. Each component may represent a real boundary: protocol translation, use-case orchestration, rule protection, persistence abstraction, or technology adapter. However, if multiple classes merely pass arguments and results through unchanged—adding no rules, transaction control, dependency protection, or testability—they can add complexity without benefit.

Evaluate each hop with these questions:

1. Does it perform a distinct responsibility and have a reason to exist?
2. Does it instantiate new objects, copy collections, or transform data?
3. Does it perform I/O, locking, validation, or extra lookups?
4. Is it called once or repeatedly inside a loop?
5. Can it be merged without breaking ownership boundaries, dependency direction, or testability?

Do not merge two layers just to save one method call if that layer protects an important contract. Conversely, if a facade merely forwards a single method with no architectural reason, consider removing it after checking callers and module boundaries.

## 9. Optimizing while preserving contracts and responsibilities

Several options are often effective:

| Measured issue | Approach to try | What to preserve |
|---|---|---|
| Mapping creates too many objects | Drop unused fields, use projections, avoid repeated mappings | DTOs stay meaningful and do not expose entities |
| Copying large collections | Pagination, controlled streaming, or batch processing | Do not unsafely share mutable data |
| Reflection mapper uses high CPU | Compare generated mappers like MapStruct or manual mapping | Do not sacrifice readability if the difference is negligible |
| N+1 queries during mapping | Fetch required data, projections, or batch fetching | Queries remain inside adapters/query ports |
| Many pass-through internal hops | Remove classes with no independent responsibility | Keep meaningful boundaries and appropriate tests |
| Multiple network hops | Reduce round trips, combine requests, or adjust communication if suitable | Consider timeouts, retries, coupling, and failure isolation |

MapStruct typically generates Java code at compile time, avoiding some runtime reflection overhead of dynamic mappers. However, it does not eliminate object creation, collection conversion, or calling getters that may trigger lazy loading. Benchmark with real data and inspect the allocation profile before choosing.

Projections can reduce the amount of data read and objects constructed. Because projections are tied to specific queries, place them in suitable query contracts rather than treating them as shared domain models.

## 10. Example measurement plan in a Spring application

You can combine three observation levels:

**At the endpoint level:** use Micrometer metrics to track request latency and throughput by route or operation. Avoid putting user ID, `orderId`, or unbounded values into metric tags because high cardinality consumes metrics system resources.

**At the flow level:** use tracing to measure spans such as application use case, repository query, and HTTP client. Spans need stable names and sufficient attributes to diagnose causes without containing sensitive data.

**At the code level:** use JFR or async-profiler to find CPU hot spots and allocations. If you need to compare specific mappers, use JMH with warm-up and a representative workload.

A measurement plan might include:

1. Record baselines for p50, p95, p99, throughput, CPU, allocation, and GC.
2. Pick a problematic endpoint and collect traces of representative requests.
3. Profile to identify methods or operation groups causing CPU/allocation cost.
4. Make a small change with a clear hypothesis, such as eliminating one collection mapping pass.
5. Re-run the exact scenario and compare the metrics.
6. Run functional tests and verify contract correctness after optimization.

Do not measure in production by enabling every heavy profiler without evaluating overhead. JFR can be used with appropriate settings, tracing should be sampled as needed, and detailed benchmarks should run in controlled environments. The goal is to gather sufficient evidence without substantially altering the observed workload.

## 11. Balancing performance with maintainability

Some mappings and forwarding layers exist to protect independence between layers. For example, separating Presentation DTOs from Domain entities lets the API rename fields without forcing the business model to change. An Application port lets you swap storage adapters without leaking framework concerns into use cases. These boundaries have value even with a small amount of conversion work.

Conversely, meaningless abstractions can force readers through many files just to understand a simple action. The decision to keep or remove a class should consider both runtime cost and cognitive, testing, and change costs.

You can apply these principles:

- Keep a boundary when it protects semantics, ownership, or dependency direction.
- Simplify mapping when data is converted repeatedly without adding meaning.
- Use projections or pagination when overfetching is a measured cause.
- Merge a forwarding layer when it has no distinct responsibility and merging does not invert dependency direction.
- Avoid turning an internal call into a network hop without a clear deployment reason.

## 12. Cost evaluation checklist

Before changing architecture to optimize, ask yourself:

1. Is the issue in CPU, allocation, GC, database, network, or scheduling?
2. What do p95/p99 and throughput figures indicate as notable?
3. Does mapping instantiate large object trees or copy large data?
4. Does mapping trigger lazy queries or unnecessary serialization?
5. Are the hops internal method calls or network calls?
6. Does the intermediate layer have an independent responsibility or only forward?
7. Can projections, pagination, batching, or a generated mapper be tried?
8. Does the change preserve contracts, dependency direction, and data correctness?
9. Are before-and-after benchmarks/profiles run under identical conditions?
10. Do functional and load tests confirm the improvement does not break behavior?

Measuring the cost of mapping, copying, and multiple forwarding layers helps the team see what actually impacts performance. Layered architecture does not require minimizing layer count at all costs; it requires each boundary to have a clear reason. When data shows a step causes significant cost, optimize that step and re-verify with the same measurement method while preserving the contracts needed to keep the system understandable and easy to change.
