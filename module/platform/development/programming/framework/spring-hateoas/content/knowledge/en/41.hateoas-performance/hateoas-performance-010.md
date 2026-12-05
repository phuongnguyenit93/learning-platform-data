# Profiling API Responses

A Spring HATEOAS endpoint may return the exact same order data yet exhibit vastly different response times when the collection grows, more links are added, or representations are embedded more deeply. Looking only at total HTTP duration makes it hard to tell whether cost lies in data queries, DTO mapping, link generation, permission checks, HAL serialization, or network payload transfer.

Profiling API responses is the process of measuring and analyzing a real request to locate where time, CPU, memory, or bandwidth is being spent. With Spring HATEOAS, you need to measure the entire response lifecycle and isolate key stages such as the assembler, hypermedia enrichment, and serialization. The goal is to pinpoint bottlenecks using repeatable data, then change one factor at a time and re-measure.

## Which Questions Should Profiling Answer?

Before opening a profiler, describe the symptoms and questions to verify. For example:

- Does `GET /api/orders` have a high p95 when returning 100 items?
- How many bytes do adding self links and action links add to the response?
- Is CPU concentrated in the assembler, the Jackson/HAL serializer, or business services?
- What share of the request is spent waiting on the database or remote services?
- How many objects does one request allocate, and does the allocation rate increase GC activity?
- To what extent does a large payload increase serialization, compression, or network transfer time?

A HATEOAS request typically traverses several layers:

```text
HTTP request
    |
    v
Spring MVC / filters / security
    |
    v
Controller
    |
    v
Service / repository / remote calls
    |
    v
DTO mapping / representation assembler
    |
    v
Link building / affordances / authorization checks
    |
    v
HAL or other hypermedia serialization
    |
    v
Compression / servlet container / network
    |
    v
HTTP response
```

Total response time is the sum of these stages plus scheduling, contention, and I/O. Never assume `WebMvcLinkBuilder`, `methodOn()`, or `Link` instantiation is the cause of slowness. Inspect actual stack traces and timings before drawing conclusions.

## Distinguishing Different Kinds of Time

Different tools measure different time scopes. Do not compare numbers without understanding each measurement's boundary.

| Metric | What Does It Measure? | Common Tools |
| --- | --- | --- |
| Client end-to-end latency | From when the client sends the request until the full response arrives. May include DNS, TCP/TLS, proxies, and network. | k6, Gatling, JMeter, browser/RUM, or HTTP clients. |
| Server request duration | Request processing time inside Spring MVC/server instrumentation. | Spring Boot Actuator, Micrometer. |
| Span duration | Duration of a specific stage such as controller, service, or DB call. | Distributed tracing, Micrometer Observation, OpenTelemetry. |
| CPU time / execution samples | Methods and threads consuming CPU. | Java Flight Recorder, JDK Mission Control, async-profiler. |
| Allocation / GC | Objects allocated, heap pressure, and garbage collection time. | JFR, JMC, JVM metrics. |
| Response size | Body bytes or actual bytes transmitted over the network. | HTTP clients, gateway/proxy metrics, benchmark harnesses. |

For instance, low server duration paired with high client latency can point to network, TLS, gateway, or client-side delays. Conversely, high server duration with low CPU can point to database, socket, or lock waits.

## Start with a Reproducible Baseline

Profiling is meaningful only with a baseline. Record configuration and workload details before changing code.

A solid baseline fixes:

1. JDK, Spring Boot, Spring Framework, and Spring HATEOAS versions.
2. CPU, RAM, container limits, heap size, and GC configuration.
3. Database, dataset, indexes, network, and cache state.
4. Endpoint, media type, page size, sort/filters, and user role.
5. Concurrent client count, warm-up duration, measurement duration, and iterations.
6. Enabled features such as security, compression, tracing, and caching.

Do not measure immediately after JVM startup and treat those numbers as steady state. Warm up the application and workload so the JIT compiler, connection pools, and caches stabilize. If an issue appears only on cold starts, create a dedicated cold-start measurement.

### Choose Representative Scenarios

For an order management API, you can define a matrix:

| Scenario | Size | What to Observe |
| --- | --- | --- |
| Single item read | 1 item | Baseline cost of DTO, self link, and serializer. |
| Small collection | 10 items | Assembler cost and links per item. |
| Medium collection | 50–100 items | Growth in CPU, allocations, and payload. |
| Large collection | Maximum supported page size | Upper-bound cost and pagination behavior. |
| Embedded representation | With customer/line items | Cost of embedded mapping and serialization. |
| Rich affordances | Permission/state-based action links | Cost of policy checks and link enrichment. |
| Multiple media types | HAL and other supported media types | Serializer cost and size per format. |

Vary only one variable at a time when isolating causes. For example, keep the dataset and permissions constant, increase page size from 10 to 50, and re-measure.

## Reading Latency Correctly

Never look solely at averages. Averages can hide a group of very slow requests.

| Statistic | How to Read It |
| --- | --- |
| p50 | A typical request at the middle of the distribution. |
| p90 | 90% of requests complete no slower than this value. |
| p95 | Useful for evaluating common tail latency. |
| p99 | Reveals the slowest requests and tail latency issues. |
| Throughput | Requests processed per second at the chosen load level. |
| Error rate | Percentage of failed or timed-out requests in the workload. |

Record p50/p95/p99 alongside throughput and error rate. A change that lowers p95 while dropping throughput or raising error rate cannot yet be considered an optimization.

## Using Spring Boot Actuator and Micrometer

Spring Boot automatically instruments Spring MVC requests when Actuator/Micrometer are configured properly. The default metric is `http.server.requests`; standard tags typically include method, status, outcome, and URI template. A URI template such as `/api/orders/{id}` has much lower cardinality than URIs containing real IDs.

Add Actuator and a registry matching your metrics backend. Diagnostic endpoints can be exposed in internal environments:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
```

Do not expose actuator endpoints to the public Internet without appropriate authentication, authorization, and network policies. The `metrics` endpoint can reveal application structure and internal activity.

If the backend supports histograms, configure buckets/SLOs for request duration to track percentiles in your monitoring system:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms,250ms,500ms,1s
```

Buckets should match realistic SLOs. Histograms increase time-series counts and storage costs, so enable them only for metrics that need them. Percentiles computed from histograms can be approximations depending on backend and configuration.

You can inspect metrics via the internal endpoint:

```http
GET /actuator/metrics/http.server.requests?tag=method:GET&tag=status:200
```

Add the `uri` tag using the URI template when analyzing a specific endpoint. The metric name used in `/actuator/metrics` is the raw Micrometer name, not necessarily identical to the normalized name exported to Prometheus or other backends.

### Choose Low-Cardinality Tags

Metric tags must have a bounded, controllable set of values. Values such as HTTP method, status, outcome, URI template, and representation kind are usually appropriate. Avoid values that vary per request:

- Order ID, customer ID, user ID, or tenant ID.
- Full URLs with query parameters.
- Individual link `href` values.
- Trace ID, request ID, or session ID.
- Search terms or user-submitted data.

High-cardinality data belongs in controlled traces or logs, never as separate metric time series per ID. Doing so increases memory usage, query cost, and risk of exposing personal data.

## Measuring Assembler Cost Separately

The aggregate `http.server.requests` metric shows an endpoint is slow, not how long the assembler took. You can wrap a Micrometer `Timer` around converting entities into representation models.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;

@Component
class TimedOrderAssembler {

    private final OrderModelAssembler delegate;
    private final Timer assemblyTimer;

    TimedOrderAssembler(
            OrderModelAssembler delegate,
            MeterRegistry meterRegistry) {
        this.delegate = delegate;
        this.assemblyTimer = Timer.builder("hateoas.assembly")
            .description("Time spent assembling an order representation")
            .tag("model", "order")
            .register(meterRegistry);
    }

    EntityModel<OrderView> toModel(Order order) {
        return assemblyTimer.record(() -> delegate.toModel(order));
    }
}
```

This timer measures strictly the `delegate.toModel(...)` call. If the assembler runs policy checks or service calls, those costs are included in this measurement. Never attach order IDs or user IDs as tags. You can create a separate timer for collection assembly if you need to distinguish the two workloads.

Do not mechanically wrap the same method with multiple `@Timed`/`@Observed` annotations. Spring MVC already instruments the request; enabling extra annotation instrumentation on the same operation can produce duplicate observations. Keep clean boundaries between overall requests and internal stages.

## Using Distributed Tracing to Locate Slow Stages

Metrics show trends across many requests; traces show which services and stages a single request passed through. A trace might contain these spans:

```text
HTTP GET /api/orders
  ├── order.search
  │    └── database SELECT
  ├── order.toView
  ├── hateoas.collectionAssembly
  │    ├── order.itemAssembly
  │    └── authorization.check
  └── http.responseSerialization
```

Span names here are application-defined examples. Traces help answer which service or database is slow, which assembler takes time, and which remote calls stretch the request. Never record payloads, tokens, emails, or full `href` values with sensitive queries in span attributes.

Spring Boot uses Micrometer Observation for metrics and tracing. Spring MVC requests are instrumented automatically when observability is configured. Business stages can be instrumented with Observation or tracing APIs matching your stack. Use low-cardinality key values for metrics; add high-cardinality values to traces only when justified and free of sensitive data.

## Profiling CPU and Allocations with Java Flight Recorder

When metrics reveal high CPU or allocations on an endpoint, Java Flight Recorder (JFR) helps identify the offending methods and call stacks. JFR collects events for execution samples, allocations, GC, threads, locks, and I/O. You can inspect recordings in JDK Mission Control (JMC) or via the `jfr` CLI.

### Capture a Short Profile

Find the JVM PID and start a time-bounded recording:

```bash
jcmd <pid> JFR.start name=orders-api settings=profile duration=2m filename=orders-api.jfr
```

The `profile` preset collects richer data than the default configuration and carries higher overhead. Record only over short windows under representative load. For continuous or production recordings requiring low overhead, consider `default.jfc` and appropriate operational policies.

Inspect the summary and selected events:

```bash
jfr summary orders-api.jfr
jfr print --events jdk.ExecutionSample,jdk.ObjectAllocationSample,jdk.GarbageCollection orders-api.jfr
```

JMC opens `.jfr` files to display hot methods, call trees, allocation profiles, GC activity, and thread/lock events. Never draw conclusions from a single stack sample; confirm across multiple captures and correlate with request metrics.

### Interpret Results Hypothesis by Hypothesis

| Symptom in Recording | What It May Indicate | Next Thing to Check |
| --- | --- | --- |
| Many CPU samples in Jackson/HAL serializer | Serializing body or hypermedia model is CPU-heavy. | Compare payload size, link count, embedded depth, and media type. |
| Many samples in assembler/mapping | DTO mapping, affordance creation, or policy checks are CPU-heavy. | Measure stage timers and check for repeated logic in assembler. |
| High allocations in `Link`, collections, maps, or strings | Request allocates many objects building representations. | Measure allocations/request, inspect item/link counts and intermediate structures. |
| GC pauses rising alongside allocation rate | Heap pressure is inflating tail latency. | Inspect allocation profile, object lifetimes, and heap usage. |
| Threads waiting on monitors/locks | Contention or serialized critical sections. | Inspect lock owners, synchronized blocks, and shared mutable state. |
| Threads waiting on sockets/database | Slow I/O or downstream services. | Inspect DB queries, connection pools, remote calls, and network. |

Execution samples only sample threads actively running code. When threads block on I/O, locks, or sockets, inspect wait/blocked events rather than looking only at hot methods.

## Measuring Response Size and Link Density

Hypermedia adds metadata to payloads. A 100-item collection can include 100 self links plus multiple action links. Body size depends on item count, link count, URI length, link titles, embedded resources, and JSON structure.

Track at minimum:

- Body bytes before and after compression.
- Number of returned items.
- Average links per item and at the collection level.
- Depth and count of embedded resources.
- Number of advertised affordances/action links.
- Serialization time and response transfer time.

`Content-Length` may be absent when responses use chunked transfer encoding or proxy compression. Gateway metrics usually reflect actual wire bytes better; application metrics can measure serialized bytes before compression. Keep those two figures distinct.

Do not add a filter that buffers entire responses solely to count bytes in production without evaluating impact. Approaches like `ContentCachingResponseWrapper` can hold the entire body in memory and alter streaming behavior. In controlled tests or benchmarks, you can count bytes from the HTTP client after receiving the response.

### Comparing Payloads With and Without Hypermedia

To understand link overhead, construct workload variants with identical data fields and page size:

1. Plain DTO JSON as baseline.
2. HAL with collection self link and item self links.
3. HAL with state-based action links.
4. HAL with embedded resources.

Compare response bytes, serialization time, allocations/request, and end-to-end latency. This measures the cost of hypermedia features in a specific workload; it is not an excuse to delete links required by the API contract.

## Separating Link-Building Cost from Data-Query Cost

Calling `linkTo(...)` or `methodOn(...)` does not automatically execute SQL queries. If the profile shows the database dominates request time, inspect repositories, lazy associations, services, and authorization lookups. If CPU concentrates in the serializer or assembler, focus measurements on those stages.

For collections, more items typically mean more mapping calls and more links. Measure across page sizes and determine whether cost scales linearly or worse than expected. If query count grows with item count, that is a data-access issue to fix in the repository/service layer; do not conclude the link builder causes N+1 merely because the issue surfaces during a HATEOAS request.

## Designing Controlled Benchmarks

An endpoint benchmarking process can run as follows:

1. Prepare an environment close to production in JDK, container limits, DB, proxy, and compression.
2. Load a fixed dataset and establish warm/cold cache states.
3. Select a specific endpoint and media type.
4. Warm up with light load for a fixed interval.
5. Run identical concurrency levels and durations for each version.
6. Record latency percentiles, throughput, error rate, CPU, heap, GC, DB latency, and response bytes.
7. Capture JFR during a representative run.
8. Repeat multiple times and compare distributions rather than picking the best run.
9. Change one factor, rerun the exact workload, and verify improvements do not break correctness.

Keep the request mix constant. For instance, do not compare an old build doing only single-item GETs against a new build doing collection GETs with embedded customers. Control data distribution, auth roles, sorting, filtering, and compression.

### JMH or HTTP Load Test?

| Tool | When to Use | What It Cannot Answer Alone |
| --- | --- | --- |
| JMH | Measuring a pure JVM method such as a mapper, converter, or relation builder. | Does not fully represent servlets, network, DB, or end-to-end HTTP. |
| HTTP load test | Measuring an endpoint through server/container with real concurrency, network, and serializer. | Does not automatically identify which JVM method is slow. |
| JFR/JMC | Finding CPU hot paths, allocations, GC, locks, and I/O waits under load. | Does not replace reproducible workloads and latency metrics. |
| Distributed tracing | Breaking down time by service/span and downstream calls. | Does not replace method-level CPU/allocation profiling. |

Combine tools according to the question. JMH is not a replacement for API load testing; JFR is not a load generator.

## Interpreting Bottlenecks and Choosing Optimizations

After profiling, match symptoms to candidate fixes:

| Confirmed Bottleneck | Candidate Optimization |
| --- | --- |
| High database/query time | Optimize queries/indexes, projections, batch fetching, or reduce fetched data. |
| High mapping/assembler CPU | Eliminate duplicate mapping, avoid recomputing the same metadata per request, use clean DTOs. |
| Expensive policy/authorization checks | Batch permissions or cache decisions within request scope when semantics permit. |
| High HAL serialization cost | Trim unnecessary embedded payloads, bound page sizes, avoid deep object graphs, and review serializer config. |
| Large response bytes | Use pagination, lean DTOs, appropriate compression, and drop unexposed fields. |
| High allocations/GC | Reduce intermediate objects, temporary collections, and repeated string building; verify with allocation profiles. |
| High network/downstream wait | Check connection pools, timeouts, DNS, proxies, remote services, and payload size. |
| Tail latency from lock contention | Shrink critical sections, avoid shared locks on request paths, and inspect thread dumps / JFR lock events. |

Do not optimize merely because a method appears frequently in a profile. A method with many samples might simply be called often; compute cost per request and invocation count. If `toModel()` takes 0.1 ms but runs 500 times, total impact differs from a single call taking 10 ms.

## Common Profiling Mistakes

| Mistake | Why It Misleads | Better Practice |
| --- | --- | --- |
| Measuring only average latency | Hides tail latency. | Record p50, p95, p99 alongside throughput and error rate. |
| Profiling right after startup | JIT, connection pools, and caches are still cold. | Separate cold-start tests from steady-state tests. |
| Using MockMvc alone to judge network performance | MockMvc bypasses real sockets/networks unlike external clients. | Use an embedded/production-like server and HTTP load tests. |
| Using JMH to claim an endpoint is faster | JMH skips HTTP, DB, container, and network. | Use JMH for methods; use load tests for endpoints. |
| Putting IDs into metric tags | Causes huge cardinality and may leak data. | Use URI templates and low-cardinality tags. |
| Running heavy profilers for long periods | Instrumentation can alter system behavior. | Use short recordings and document profiler settings and overhead. |
| Looking only at CPU hot methods | Misses I/O waits, locks, and DB latency. | Combine JFR, traces, and database metrics. |
| Measuring pre-compression payload and calling it wire bytes | Does not reflect actual transmitted bytes. | Distinguish serialized bytes from transmitted bytes. |
| Caching assembled models with incomplete keys | Can return links/affordances for the wrong user, host, or tenant. | Cache only when keys cover every varying dimension and semantics are safe. |
| Optimizing before establishing a baseline | Cannot tell whether changes helped. | Measure first, change one factor, re-measure with the same workload. |

## Pre- and Post-Optimization Checklist

**Before making changes:**

- [ ] Choose endpoint, media type, and request mix.
- [ ] Record runtime versions, configuration, and dataset.
- [ ] Warm up and run a steady workload.
- [ ] Record p50/p95/p99, throughput, error rate, and response bytes.
- [ ] Inspect traces and JFR to identify suspect stages/methods.
- [ ] Formulate a testable hypothesis.

**After making changes:**

- [ ] Re-run the exact same workload and conditions.
- [ ] Compare latency distributions, throughput, and errors.
- [ ] Compare CPU, allocations, GC, and response bytes.
- [ ] Verify HAL links, relations, affordances, and data remain accurate.
- [ ] Verify authorization and tenant isolation.
- [ ] Document changes, measurements, and limitations of the results.

## Takeaways

- Profiling must start from a question and a reproducible baseline.
- Distinguish client latency, server duration, span duration, CPU, allocations, and response bytes.
- Spring Boot Actuator/Micrometer provides `http.server.requests` to observe Spring MVC requests.
- Use dedicated timers for assemblers or key stages; never put IDs in metric tags.
- Distributed tracing breaks requests into stages and surfaces downstream waits.
- JFR/JMC locates hot methods, allocations, GC, lock contention, and I/O waits.
- Measure link counts, embedded depth, and payload bytes to understand hypermedia overhead.
- Use load tests for HTTP endpoints, JMH for pure methods, and JFR to diagnose JVM causes.
- Change one factor at a time and compare before/after under identical workloads.
- Preserve link, affordance, authorization, and representation correctness while optimizing performance.

## References

- [Spring Boot Reference – Metrics and Actuator](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot Reference – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Framework Reference – Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html)
- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – RepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [Oracle Java 26 – Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Oracle JDK – jcmd Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/jcmd.html)
