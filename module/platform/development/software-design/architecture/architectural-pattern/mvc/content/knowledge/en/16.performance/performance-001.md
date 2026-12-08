# Timing Each MVC Processing Stage

## 1. Why Measure Each Stage?

In a Model–View–Controller application, a request passes through multiple components: security filters, data binding, Controller, Service, Model, Repository, the database, and View rendering or response serialization. Users only observe the total wait time, yet the cause of slowness can lie in any stage.

For example, a book list page takes 1.8 seconds to display. If you only measure total duration, the development team still does not know whether to examine SQL queries, external service calls, Service processing, or template rendering. Measuring each stage helps answer:

- Which layer takes most of the time?
- Which stage's latency increases under high load?
- Are there unusually slow requests even when the average time looks good?
- Does an optimization change actually improve the experience, or does it merely shift the cost to another stage?

Timing is the foundation of performance optimization. Define measurement boundaries first, use an appropriate clock, collect metrics at sufficient granularity, and compare under the same load conditions.

## 2. Map of Stages in an MVC Request

A server-side HTML request can be broken down into the following stages:

~~~mermaid
flowchart TD
    A[Browser sends request] --> B[Web server / Filter chain]
    B --> C[Security: authentication, authorization, CSRF]
    C --> D[DispatcherServlet and Handler Mapping]
    D --> E[Binding and validation]
    E --> F[Controller]
    F --> G[Application Service / Domain]
    G --> H[Repository]
    H --> I[Connection pool and Database]
    I --> H
    H --> G
    G --> F
    F --> J[View rendering / JSON serialization]
    J --> K[Response sent back to Browser]
    K --> L[Browser parse, layout, and paint]
~~~

Not every request passes through every stage. A request rejected by a security filter may never reach the Controller; a JSON API does not render HTML templates; a page may call external services or load data asynchronously.

| Stage | Potential Time-Consuming Work |
|---|---|
| Web server and filters | Receiving request, TLS termination at proxy, filters, session, logging, security |
| Routing and binding | Finding handler, type conversion, request validation |
| Controller | Orchestration, DTO mapping, response selection |
| Service and Model | Business rules, computation, use case orchestration |
| Repository | Mapping, query generation, persistence context management |
| Connection pool and database | Waiting for connection, SQL execution, locks, reading data and transferring results |
| External services | DNS, connection, timeouts, processing and responses from other APIs |
| View/serialization | Template rendering, data formatting, JSON serialization |
| Network and browser | Response transfer, loading assets, HTML parsing, layout, paint, and running JavaScript |

Measurement boundaries must be documented explicitly. For example, "repository time" may include waiting for a connection, executing SQL, and mapping Entities; it is not synonymous with database SQL execution time.

## 3. Distinguishing Server-Side Time from Client-Perceived Time

**Server-side latency** measures how long a request is processed within the server or application boundary. It may start at a servlet filter and end when servlet processing completes.

**Client-perceived latency** measures from the moment the browser starts the action until meaningful content is usable. It also includes DNS, TCP/TLS, network, server wait time, static asset loading, JavaScript, layout, and paint.

Therefore, the server returning a response in 150 ms does not guarantee the page displays in 150 ms. A page might load many images or scripts, or JavaScript might block the main thread after the HTML arrives.

For APIs, the client can measure from sending the request until finishing reading the response. For web pages, you can combine the browser Performance API with experience metrics such as Largest Contentful Paint (LCP), Interaction to Next Paint (INP), and Cumulative Layout Shift (CLS). Browser metrics complement server-side metrics; they do not replace them.

## 4. Measuring Duration with a Monotonic Clock

In Java, use `System.nanoTime()` to measure elapsed time. It is a monotonic clock suitable for durations; its value is not wall-clock calendar time and is not used to display dates or times.

~~~java
long startedAt = System.nanoTime();
try {
    processRequest();
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    long elapsedMillis = elapsedNanos / 1_000_000;
    logger.debug("stage=process_request duration_ms={}", elapsedMillis);
}
~~~

`finally` ensures the duration is still recorded when the operation throws an exception. Only log durations when detailed diagnostics are needed; for high-traffic systems, metrics and tracing are usually more appropriate than writing a log entry for every stage of every request.

Do not use `System.currentTimeMillis()` to measure durations because the system clock can be adjusted. Also do not take start and end timestamps from two different machines and subtract them directly without handling clock skew.

## 5. Measuring Total Request Processing Time in Spring MVC

### Measuring Around the Servlet with a Filter

A Servlet Filter can wrap the servlet processing chain. This is an appropriate place to measure server-side time from when the request enters the filter until the processing chain returns control:

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class RequestTimingFilter extends OncePerRequestFilter {
    private static final Logger log =
            LoggerFactory.getLogger(RequestTimingFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        long startedAt = System.nanoTime();
        try {
            filterChain.doFilter(request, response);
        } finally {
            long elapsedNanos = System.nanoTime() - startedAt;
            log.debug(
                    "http_method={} status={} duration_ms={}",
                    request.getMethod(),
                    response.getStatus(),
                    elapsedNanos / 1_000_000.0);
        }
    }
}
~~~

The snippet requires `Logger` and `LoggerFactory` imports from SLF4J. The filter covers filters after it and the servlet processing invoked within `filterChain.doFilter`. Where the filter is registered in the chain affects the measurement scope; clearly determine whether the filter runs before or after Spring Security and other filters.

For asynchronously processed requests, `doFilterInternal` may return when the request switches to async while the actual work continues. In that case, the duration in `finally` only reflects the initial dispatch. Use an async listener or instrumentation compatible with the async lifecycle to measure until completion; do not treat the initial duration as the entire latency.

A filter also cannot measure the time for the browser to receive all bytes, parse HTML, or paint. If there is a reverse proxy or load balancer, also inspect metrics at those layers to separate queueing and network time.

### Measuring MVC Processing with a HandlerInterceptor

Spring MVC `HandlerInterceptor` can measure from before the handler is invoked until after the View is rendered. `preHandle` stores the start timestamp; `afterCompletion` computes the duration:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;

@Component
public class MvcTimingInterceptor implements HandlerInterceptor {
    private static final String STARTED_AT =
            MvcTimingInterceptor.class.getName() + ".startedAt";

    private final MeterRegistry registry;

    public MvcTimingInterceptor(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {
        request.setAttribute(STARTED_AT, System.nanoTime());
        return true;
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception exception) {
        Object value = request.getAttribute(STARTED_AT);
        if (!(value instanceof Long startedAt)) {
            return;
        }

        Timer.builder("mvc.stage.duration")
                .tag("stage", "handler_and_view")
                .tag("method", request.getMethod())
                .tag("status", Integer.toString(response.getStatus()))
                .register(registry)
                .record(System.nanoTime() - startedAt,
                        TimeUnit.NANOSECONDS);
    }
}
~~~

To register the interceptor, add it in `WebMvcConfigurer#addInterceptors`. The example requires Micrometer imports `MeterRegistry`, `Timer`, and `TimeUnit` from `java.util.concurrent`. This spans from after Spring MVC selects the handler until handler execution and View rendering complete; it does not include filters running before `DispatcherServlet` or wait time before the request reaches the interceptor.

Example registration configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class MvcTimingConfiguration implements WebMvcConfigurer {
    private final MvcTimingInterceptor timingInterceptor;

    public MvcTimingConfiguration(MvcTimingInterceptor timingInterceptor) {
        this.timingInterceptor = timingInterceptor;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(timingInterceptor);
    }
}
~~~

`afterCompletion` is called for synchronous processing after the handler finishes, including when exceptions are handled by the MVC pipeline. For async requests, the lifecycle can involve multiple dispatches; measure async completion separately and avoid recording twice for the same logical request.

## 6. Measuring Controller, Service, and Repository Separately

To find bottlenecks, total request time is not enough. Place markers at meaningful boundaries. You do not need to measure every line of code; measure operations that are likely to be expensive or have external dependencies.

### Timing a Use Case with Micrometer Timer

Spring Boot typically integrates Micrometer. `Timer` records invocation counts and durations, enabling observation of total time, maximum time, and duration distribution when an appropriate histogram is configured.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Service;

@Service
public class TimedBookQueryService {
    private final MeterRegistry registry;
    private final BookRepository books;

    public TimedBookQueryService(
            MeterRegistry registry,
            BookRepository books) {
        this.registry = registry;
        this.books = books;
    }

    public List<Book> search(String query) {
        Timer.Sample sample = Timer.start(registry);
        try {
            return books.search(query);
        } finally {
            sample.stop(Timer.builder("mvc.stage.duration")
                    .tag("stage", "service")
                    .tag("operation", "book_search")
                    .register(registry));
        }
    }
}
~~~

The example requires importing `List` and the types `Book`, `BookRepository`. `Timer.Sample` is stopped in `finally`, so both successful calls and calls that throw an exception are counted. `operation` is a fixed application-defined name; do not put search keywords, emails, user IDs, or URLs containing IDs into tags.

To measure the Repository separately, place a Timer around the repository call or use instrumentation at the JDBC/JPA layer. If a Service timer wraps a Repository timer, the two measurements are nested intervals. Do not sum them to compute total request time, as that would double-count time.

### Distinguishing Repository Time from SQL Time

The time of a repository call can consist of:

1. Waiting to acquire a connection from the pool.
2. Preparing statements and binding parameters.
3. Database executing the SQL statement, waiting for locks, or reading data.
4. Transferring results over the network.
5. ORM mapping results into Entities/DTOs.
6. Loading lazy relationships or executing additional secondary queries.

To see where the database is actually slow, inspect driver/database-side SQL duration, connection pool wait, query count, and mapping time. A repository method can be slow due to N+1 queries even when each individual SQL statement is fast.

With JPA, SQL may be executed lazily at flush time or when accessing lazy relationships. Measuring around `save()` or `findById()` does not always cover every SQL statement emitted in a transaction. Use JDBC tracing/instrumentation and inspect actual queries to understand the full picture.

## 7. Measuring View Rendering and Response Serialization

In a server-rendered MVC application, View rendering occurs after the Controller returns a View name or `ModelAndView`. If measured in `HandlerInterceptor#afterCompletion`, the time typically includes both handler processing and View rendering, without separating the two.

To separate them, you can instrument the template engine, view resolver, or specific rendering step depending on the framework. Before adding custom instrumentation, check what metrics/traces the framework already provides to avoid duplicate measurements.

For REST APIs, response serialization can be expensive if DTOs are large, deeply nested, or require formatting many fields. You can measure the converter/serialization separately if data shows it is a bottleneck. Do not assume that when the Controller finishes, the response has already been serialized and sent.

Slow rendering can be caused by:

- Templates with many fragments or expressions calling methods repeatedly.
- Lazy loading triggering additional queries during rendering.
- Formatting dates, currencies, or large content.
- Serializing a very deep object graph or one with too many elements.
- Compressing the response or writing the response over a slow network.

Small, clear View Models help prevent templates from accidentally accessing persistence data or triggering extra queries.

## 8. Metrics, Logs, and Distributed Tracing

These three observability signals serve different purposes:

| Tool | Question Answered | Example |
|---|---|---|
| Metrics | How is the system behaving over time? | p95 request latency, requests/second, errors by status |
| Logs | What happened for a specific event or request? | Request ID, business error, database timeout |
| Traces | Which components did a request pass through and how long did each take? | HTTP server → Service → JDBC → HTTP client |

Metrics are suited for detecting trends and alerting. Logs provide context for a specific event. Traces show nested spans and relationships across services within the same request.

### Default Spring Boot Metrics

When an application has Spring Boot Actuator and an appropriate Micrometer registry, Spring Boot can provide HTTP server request metrics, typically named `http.server.requests`. This timer supports analyzing request counts and durations by tags such as method, status, outcome, and URI template depending on version/configuration.

To view latency distributions, configure a histogram or percentiles suited to your metrics backend. Example configuring a percentile histogram for a custom MVC timer:

~~~java
Timer.builder("mvc.stage.duration")
        .tag("stage", "service")
        .tag("operation", "book_search")
        .publishPercentileHistogram()
        .register(registry);
~~~

Histograms generate additional time series and storage costs. Enable them only for metrics requiring distribution analysis, keep the tag set small, and configure appropriate retention policies.

### Distributed Tracing

In systems calling multiple services, a request may traverse a gateway, MVC application, database, and external services. Distributed tracing attaches spans to a trace context to view the entire journey.

An example trace might show:

- HTTP server span: 900 ms.
- Service span: 820 ms.
- Database span: 120 ms.
- External API span: 650 ms.
- Remainder: in-application processing and serialization.

Spans can be nested or run in parallel; do not add durations of all spans to infer total latency. Use the trace timeline and parent-child relationships to understand which time sits inside which span.

Spring Boot can integrate Micrometer Observation and an appropriate tracing bridge to propagate trace context. For asynchronous tasks, propagate context across executors or use a context propagation mechanism; if trace context is lost, the task's span can become detached from the original request.

## 9. Reading Numbers: Average, p50, p95, and p99

Average time is useful for viewing overall trends but can hide slow requests. If 99 requests take 50 ms and one request takes 5 seconds, the average can still look acceptable while some users experience a very poor response.

- **p50 (median):** half of the requests are faster than or equal to this value.
- **p95:** 95% of requests are faster than or equal to this value; 5% are slower.
- **p99:** 99% of requests are faster than or equal to this value; 1% are slower.
- **Maximum:** the largest value observed during the measurement window; sensitive to outliers and sample size.

Example:

| Metric | Before Optimization | After Optimization |
|---|---:|---:|
| p50 | 90 ms | 75 ms |
| p95 | 850 ms | 260 ms |
| p99 | 2,400 ms | 900 ms |

In the example, p95 and p99 improved more than p50. This may indicate the optimization reduced slow cases in the tail of the distribution. These are illustrative numbers only; in real comparisons, use the same workload, observation window, and environmental conditions.

Do not compare percentiles computed from overly small sample sizes or different time windows. With histogram metrics, backend-side percentiles may be estimated from buckets; accuracy depends on bucket configuration.

## 10. Cardinality and Cost of Instrumentation

Tagged metrics enable grouped analysis, but each tag combination can create a time series. If a tag contains continuously changing values such as user ID, email, order ID, search query, or raw URL, cardinality can grow very large.

Tags should use bounded or finite sets of values:

| Good Tag | High-Risk Tag |
|---|---|
| `method=GET` | `user_id=...` |
| `status=200` | `email=...` |
| `uri=/books/{id}` | `uri=/books/938472` |
| `stage=repository` | `sql_parameter=...` |
| `operation=book_search` | `query=java+architecture...` |

Do not put personal data or secrets into metric tags. If you need to investigate a specific request, use a trace ID or correlation ID in logs/tracing with appropriate access controls and retention policies.

Instrumentation also carries CPU, memory, allocation, and network export costs. Measuring too many tiny blocks or creating metrics dynamically inside loops can alter the very performance being measured. Measure at valuable boundaries, sample tracing under high traffic, and verify overhead before broad rollout.

## 11. Finding Bottlenecks from Measurements

Suppose a book list request has these measurements:

| Stage | Example Duration |
|---|---:|
| Filter and security | 18 ms |
| Binding and Controller | 12 ms |
| Service | 35 ms |
| Repository and database | 420 ms |
| Template rendering | 65 ms |
| Total server-side | 550 ms |

In this example, Repository/database accounts for most of the time. Inspect query plans, indexes, query counts, connection pool, and N+1 before optimizing templates or Controllers.

If the database takes only 30 ms but Service takes 500 ms, check computations, API call loops, in-application locks, or resource waits. If server-side is only 100 ms but browser LCP is 3 seconds, inspect images, CSS, JavaScript, fonts, CDN, and render blocking.

Do not optimize based on gut feeling or a single request. A sound workflow:

1. Identify the slow endpoint and user behavior.
2. Collect a baseline in a representative environment and workload.
3. Use traces to identify the stage taking the most time or showing high variance.
4. Measure deeper in the suspect stage: queries, connection wait, external API, rendering, or serialization.
5. Change one cause backed by evidence.
6. Re-run the same workload and compare p50/p95/p99, throughput, and error rate.
7. Monitor after deployment to verify the improvement in production.

## 12. Measuring in Development Environments vs. Realistic Load

Measuring on a personal machine is useful for catching obvious bugs, but it does not fully represent production. JIT warm-up, cold caches, small datasets, unsaturated connection pools, and low request counts can produce results far from real load.

When benchmarking or load testing:

- Use data sizes and distributions close to reality.
- Start the application and run warm-up before taking samples.
- Increase concurrency in steps to see where throughput stops rising while latency increases.
- Measure throughput, error rate, CPU, heap/GC, thread pool, and connection pool together.
- Keep the same code version, configuration, database, and workload when comparing before/after.
- Run long enough to observe caches, GC, and pools under steady load.
- Do not run heavy benchmarks directly against production without an impact control plan.

Load tests reveal system behavior under synthetic load; production metrics/traces reveal real behavior with real request distributions and data. Both must be combined.

## 13. Common Mistakes

- **Measuring only total request time:** does not pinpoint the slow stage.
- **Using a wall-clock calendar timer for durations:** the clock can shift, making results unstable.
- **Summing nested timers:** double-counts Service, Repository, and SQL time.
- **Calling repository time SQL time:** ignores connection pool, mapping, and lazily triggered queries.
- **Measuring `afterCompletion` and treating it as total client latency:** excludes network and browser rendering.
- **Ignoring the async lifecycle:** the timer may stop while background work is still running.
- **Looking only at averages:** misses tail latency at p95/p99.
- **Tagging metrics with IDs or raw URLs:** creates high cardinality and can leak data.
- **Logging every small block at INFO level:** increases I/O and creates log noise.
- **Optimizing before establishing a baseline:** makes it hard to prove a change helped.
- **Benchmarking with tiny datasets or without warm-up:** results do not represent real load.

## 14. Conclusion

Timing each MVC stage helps identify whether a request is slow in filters/security, binding, Controller, Service, Repository, database, external services, or View. Use `System.nanoTime()` for durations in Java; use a Filter to observe servlet scope and a HandlerInterceptor to observe handler and rendering in synchronous MVC; use Micrometer Timers and distributed tracing to track over time and across components.

When analyzing, distinguish server latency from browser experience, never sum nested intervals, track p50/p95/p99, and keep metric tags low-cardinality. Baselines, traces, and load testing support evidence-based optimization decisions and verify whether changes improve actual behavior.
