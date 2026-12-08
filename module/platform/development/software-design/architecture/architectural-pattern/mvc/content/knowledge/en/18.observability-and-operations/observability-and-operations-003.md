# Measuring Routing, Business Logic, Query, and Rendering Time

An MVC request can pass through several stages: the server receives the request, the router finds the handler, the Controller transforms data and calls a use case, the business service reads or writes data, and the application generates a response or renders a View. When users report a slow page, knowing only the total request duration is not enough to identify the cause. Latency may lie in route resolution, business processing, waiting for a database connection, query execution, data mapping, or template rendering.

Measuring duration at each boundary helps answer specific questions: which endpoint is slow, which use case takes the most time, which repository produces slow queries, which template is expensive to render, and where requests are waiting. In an MVC application, you should combine request-level metrics, observations/traces at key steps, and logs with correlation context. Each measurement needs a clear definition of its start point, end point, and the work included.

## Viewing a Request as a Chain of Stages

A synchronous request in a Spring MVC application can be visualized in the following sequence:

```mermaid
flowchart TD
    A[Receive HTTP request] --> B[Security filters and web filters]
    B --> C[DispatcherServlet]
    C --> D[HandlerMapping: find handler]
    D --> E[HandlerAdapter and argument binding]
    E --> F[Controller]
    F --> G[Application Service / Use Case]
    G --> H[Domain Model and policy]
    G --> I[Repository / Query]
    I --> J[(Database)]
    G --> K[Use case result]
    K --> F
    F --> L{Response type}
    L -->|Server-side MVC| M[View resolution and template rendering]
    L -->|REST| N[HttpMessageConverter and serialization]
    M --> O[HTTP response]
    N --> O
```

Stages can be nested. For example, application service time includes the repository calls it makes; HTTP request time includes most synchronous processing steps inside. Do not add all measurements together as if they were independent intervals. Use them to find which part consumes time in a trace or to compare trends at each boundary.

| Measurement | Interval to Observe | Question Answered |
|---|---|---|
| HTTP request | From when the server starts processing until the response completes per instrumentation | How long do users/API clients wait? |
| Route mapping | Time for `HandlerMapping` to find the matching handler | Is handler selection abnormal or time-consuming? |
| Handler/Controller | From when the handler is invoked until handler processing ends | How long do binding, Controller, and synchronous calls take? |
| Business use case | Time to execute an application action | Which use case is the bottleneck? |
| Repository/database | Connection wait time, query execution, and result retrieval | Is latency in the pool, database, or data processing? |
| View rendering | From when the Controller returns `ModelAndView` until the View finishes rendering | Is the template or presentation data slow? |
| Response serialization | Time to convert objects into JSON/XML or write the body | Is the REST response spending time on conversion? |

## Distinguishing Metrics, Traces, and Logs

The three types of observability data complement each other:

- **Metrics** are aggregated numbers over time, such as requests per second, error rate, p95 latency, or average query time. Metrics are suited for dashboards, alerting, and trend detection.
- **Traces** record the path of a request across multiple components using spans with parent/child relationships. Traces help find which step in a specific request took the most time and which service caused slowness.
- **Logs** record contextual events, such as route, error code, query timeout, or use case state. Logs assist detailed investigation once you have a trace ID or correlation ID.

For example, metrics show the p95 of `POST /tasks` rising from 250 ms to 1.8 seconds. A trace of a slow request shows the `task.repository.save` span took 1.4 seconds. Logs with the same trace ID show the database was waiting on a lock. Metrics detect the problem; traces locate the slow step; logs add the reason.

Do not choose one data type to replace the other two. Logging every request is not a substitute for metrics; average metrics are not enough to investigate an individual request; traces are not suited for storing all detailed business data.

## Starting with HTTP Request Duration

HTTP request duration is the most important high-level measurement for a web application. With Spring Boot using Actuator and Micrometer, Spring MVC can automatically record server request metrics such as `http.server.requests`. The metric typically has bounded tags such as method, status, URI template, outcome, and exception depending on version and configuration.

The URI template is important: requests `/tasks/42` and `/tasks/87` should be grouped under the route `/tasks/{id}`. Using raw URLs as tags can create a separate time series for every ID, increasing cardinality and consuming memory/costs in the metrics system.

Basic request indicators to monitor:

- Request count and throughput by route and method.
- Rates of successful responses, client errors, and server errors.
- Response times at p50, p90, p95, and p99.
- Number of active/in-flight requests.
- Timeouts, cancelled requests, and connection errors.
- Request/response sizes if operationally meaningful.

Do not look only at the mean. An endpoint where most requests take 50 ms while a small subset takes 8 seconds can still yield a poor experience. Percentiles reveal the tail of the distribution. p95 is the threshold at or below which 95% of observations fall; p99 captures even slower requests.

### Use Built-In HTTP Metrics Before Writing Custom Ones

If Spring Boot Actuator already provides `http.server.requests`, use it as a baseline. Avoid creating a duplicate filter measuring total request duration without a clear need. A custom filter can measure time from where the filter is registered until the chain returns, and its position determines whether it includes Spring Security, proxy integration, or other filters.

If a custom filter is needed, use `System.nanoTime()` to measure elapsed time since it is a monotonic clock suitable for durations:

```java
@Component
public class RequestDurationFilter extends OncePerRequestFilter {
    private final MeterRegistry meterRegistry;

    public RequestDurationFilter(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        long startedAt = System.nanoTime();
        try {
            filterChain.doFilter(request, response);
        } finally {
            long elapsed = System.nanoTime() - startedAt;
            Timer.builder("mvc.request.filter.duration")
                    .tag("method", request.getMethod())
                    .tag("status", Integer.toString(response.getStatus()))
                    .register(meterRegistry)
                    .record(elapsed, TimeUnit.NANOSECONDS);
        }
    }
}
```

The example measures only time within this filter's scope. It does not automatically represent the total time from when the request left the browser until the user received all data; the network, reverse proxy, and client lie outside the measurement. In real implementations, decide how to handle async dispatch, error dispatch, and streaming responses. `OncePerRequestFilter` provides dedicated configuration hooks for async/error dispatch; do not assume `finally` in the first dispatch encompasses all asynchronous work.

## Measuring Routing and Handler Processing Time

### Route Mapping Is Not Controller Time

In Spring MVC, `DispatcherServlet` queries `HandlerMapping` instances to find the matching handler for a request. Handler lookup happens before `HandlerInterceptor.preHandle()` is called. Therefore, the interval from `preHandle()` to `postHandle()` does not include route mapping time.

To measure route mapping separately, instrument around `HandlerMapping`'s handler lookup call or use the framework-provided observation/span at that exact boundary. A decorator/wrapper for `HandlerMapping` can record the duration of `getHandler(request)` and tag it with the mapping type or route pattern after the handler is resolved. The implementation must preserve mapping priority order and must not alter handler selection results.

Do not conclude “route mapping took 20 ms” simply because a metric has the tag `uri=/tasks/{id}`. The URI tag describes the matched route; it is not a separate measurement of route lookup time.

### Measuring Handlers with HandlerInterceptor

A `HandlerInterceptor` can measure the interval from right before the handler is invoked until the handler finishes. `preHandle()` runs before the handler; `postHandle()` runs after the handler finishes processing but before rendering the View; `afterCompletion()` runs after synchronous processing and rendering complete.

Simple example for synchronous requests and server-side MVC:

```java
@Component
public class MvcTimingInterceptor implements HandlerInterceptor {
    private static final String START = "mvc.handler.startedAt";
    private static final String HANDLER_RECORDED = "mvc.handler.recorded";
    private static final String VIEW_START = "mvc.view.startedAt";

    private final MeterRegistry meterRegistry;

    public MvcTimingInterceptor(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {
        request.setAttribute(START, System.nanoTime());
        return true;
    }

    @Override
    public void postHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            ModelAndView modelAndView) {

        Object started = request.getAttribute(START);
        if (started instanceof Long startedAt) {
            recordHandlerDuration(handler, System.nanoTime() - startedAt, "success");
            request.setAttribute(HANDLER_RECORDED, Boolean.TRUE);
        }

        if (modelAndView != null) {
            request.setAttribute(VIEW_START, System.nanoTime());
        }
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception exception) {

        Object started = request.getAttribute(START);
        if (started instanceof Long startedAt
                && !Boolean.TRUE.equals(request.getAttribute(HANDLER_RECORDED))) {
            recordHandlerDuration(
                    handler,
                    System.nanoTime() - startedAt,
                    exception == null ? "success" : "error");
        }

        Object viewStarted = request.getAttribute(VIEW_START);
        if (viewStarted instanceof Long startedAt) {
            Timer.builder("mvc.view.render.duration")
                    .tag("outcome", exception == null ? "success" : "error")
                    .register(meterRegistry)
                    .record(System.nanoTime() - startedAt, TimeUnit.NANOSECONDS);
        }
    }

    private void recordHandlerDuration(
            Object handler, long elapsedNanos, String outcome) {
        String handlerType = handler instanceof HandlerMethod method
                ? method.getBeanType().getSimpleName()
                : "other";

        Timer.builder("mvc.handler.duration")
                .tag("handler", handlerType)
                .tag("outcome", outcome)
                .register(meterRegistry)
                .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }
}
```

This is an illustrative example; add Spring MVC, Servlet, and Micrometer imports and register the interceptor via `WebMvcConfigurer#addInterceptors`. `handlerType` is a class name with a finite value set in the application. If tagging by method, route pattern, or view name, ensure those values come from static mappings and do not contain user-controlled data.

The interval from `preHandle()` to `postHandle()` includes argument binding, invoking the Controller, and synchronous calls made by the Controller, such as application services and repositories. It is not purely the Controller method time. Therefore, place separate metrics on application services and repositories to break that portion down.

The example above applies only to synchronous requests. With async MVC (`Callable`, `DeferredResult`, streaming, or async dispatch), lifecycle callbacks can span multiple threads and multiple dispatches; use `AsyncHandlerInterceptor`, observation context propagation, or instrumentation aligned with the async lifecycle. Do not use this synchronous pattern to infer the completion time of an async task.

## Measuring Business Logic Time in the Application Service

The application service is a good boundary to measure a use case because it represents an application action such as creating a task, completing an order, or approving a request. Measuring here tells you which use case users are waiting on, without tying the metric to a specific Controller.

You can use Micrometer's `Timer`:

```java
@Service
public class CompleteTaskService {
    private final TaskRepository taskRepository;
    private final MeterRegistry meterRegistry;

    public CompleteTaskService(
            TaskRepository taskRepository,
            MeterRegistry meterRegistry) {
        this.taskRepository = taskRepository;
        this.meterRegistry = meterRegistry;
    }

    public void complete(CompleteTaskCommand command) {
        Timer.Sample sample = Timer.start(meterRegistry);
        String outcome = "success";

        try {
            Task task = taskRepository.findById(command.taskId())
                    .orElseThrow(TaskNotFoundException::new);
            task.complete();
            taskRepository.save(task);
        } catch (TaskRuleViolation ex) {
            outcome = "rejected";
            throw ex;
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            sample.stop(Timer.builder("mvc.business.usecase.duration")
                    .tag("use_case", "complete_task")
                    .tag("outcome", outcome)
                    .register(meterRegistry));
        }
    }
}
```

This timer measures the entire use case, including synchronous repository calls. To see which part takes time, also measure repositories or create child trace spans. Do not mechanically subtract total query time from business time because operations can be nested or run in parallel.

The `use_case` tag must be a fixed name like `complete_task`, not a task ID, email, username, or customer name. `outcome` should have a finite set of values such as `success`, `rejected`, `not_found`, or `error`. Do not put arbitrary exception messages into tags.

### Using Micrometer Observation to Combine Metrics and Traces

`Observation` provides an abstraction to record an activity; the registry and configured handlers can create timers, spans, or both. For example:

```java
public TaskDetails handle(GetTaskDetailsQuery query) {
    return Observation.createNotStarted(
                    "mvc.business.usecase", observationRegistry)
            .lowCardinalityKeyValue("use_case", "get_task_details")
            .observe(() -> taskRepository.findDetails(query.taskId())
                    .orElseThrow(TaskNotFoundException::new));
}
```

Observation names and low-cardinality key/values should remain stable across deployments. With Spring Boot and Micrometer Tracing, observations can be wired to a tracing system like OpenTelemetry/OTLP depending on exporter and backend configuration. If only metrics are needed, `Timer` suffices; if you also need the request path, configure tracing and context propagation.

## Measuring Query and Persistence Time

The database can account for most of a use case's duration, yet “database time” is not only SQL execution time. A repository call can involve:

- Waiting to acquire a connection from the connection pool.
- Preparing statements and binding parameters.
- Database query execution time.
- Network data transfer.
- Reading the result set.
- Mapping rows to entities or projections.
- Lazy loading triggering additional queries.
- Flushing and synchronizing changes before commit.

If you only measure total repository method duration, you know the method is slow, not necessarily where it is slow. When investigating, distinguish pool wait time, query time, returned row count, mapping time, and flush/commit time.

### Measuring at the Repository Boundary

A simple approach is to measure each business-meaningful repository method:

```java
public Optional<Task> findById(TaskId id) {
    return Observation.createNotStarted(
                    "mvc.repository.find_task", observationRegistry)
            .lowCardinalityKeyValue("repository", "task")
            .observe(() -> jpaRepository.findById(id.value())
                    .map(mapper::toDomain));
}
```

This measurement covers the Spring Data call and the mapper inside the lambda. It is not necessarily pure SQL time. For deeper analysis, use JDBC/ORM instrumentation or database tracing to create spans for actual queries.

### Monitoring Query Count and N+1

A list page might call only one repository method, yet the ORM emits many SQL queries due to lazy loading inside a loop. Therefore, in addition to latency, monitor query count per request or use case, especially on screens with nested collections.

N+1 example: the application loads 50 tasks in one query, then while rendering each item it accesses `task.owner.name`, issuing 50 more queries. Total duration grows with record count even though the initial query was fast.

Ways to investigate:

- Enable query statistics in test or staging environments.
- Use JDBC/ORM instrumentation or a datasource proxy to record query counts and durations.
- Inspect execution plans for slow queries.
- Check indexes, filter conditions, sorting, and pagination.
- Intentionally use projections, fetch joins, or entity graphs to avoid repeated lazy loading.
- Verify that templates do not accidentally access lazy relationships after the service returns.

Do not turn on full SQL logging with sensitive parameters in production just to track down one issue. Use slow query logs, sampling, or aggregated metrics; when detailed logging is necessary, filter data and limit duration.

### Do Not Put SQL or IDs in Metric Tags

Do not use raw SQL, bind parameter values, dynamic table names, `taskId`, `userId`, or tenant ID as metric tags. Each query or ID can create a new time series, causing very high cardinality and overloading the metrics backend. Use fixed operation names like `find_task_by_id`, `list_tasks_page`, or the repository type.

To find which specific query is slow, use trace spans, filtered slow query logs, or database monitoring tools. Detailed data can be sampled and retained for a shorter period than aggregated metrics.

## Measuring View Rendering Time

### Server-Side Rendering

In server-side MVC, after the Controller returns `ModelAndView`, Spring MVC resolves the View and invokes the renderer/template engine to produce the response body. This is a separate stage from handler execution. Templates can be slow due to complex presentation logic, oversized data, lazy-relation access, or cold template caches.

In a synchronous Spring MVC flow, `HandlerInterceptor.postHandle()` is called after the handler completes and before the View renders; `afterCompletion()` is called after synchronous dispatch/rendering finishes. Therefore, the difference between those two timestamps can approximate render time for responses with a `ModelAndView`, as shown in the interceptor example above.

This is an approximate measurement of the render phase within `DispatcherServlet`, not necessarily pure template engine time. It may include view resolution, interceptors, or auxiliary processing around rendering. To isolate the template engine, instrument `ViewResolver`, `View.render()`, or the observation hook corresponding to your template technology.

Tag with static view names such as `tasks/detail` or `orders/list`, not user-supplied names or data from the model. If view names can grow unboundedly, normalize them to template groups.

### REST Responses Without a View Template

With `@RestController` or `@ResponseBody` handlers, Spring MVC typically serializes the returned object into JSON/XML via `HttpMessageConverter` directly during handler adapter processing. `ModelAndView` is usually `null`, so there is no template rendering interval like in server-side MVC.

In an API, the separate part to measure may be serialization and writing the response body. If this is a bottleneck, instrument the message converter or add a trace span at the HTTP serialization layer. Do not name this metric `view.render` if it is actually measuring JSON serialization.

### Client-Side Rendering

If an MVC application returns HTML and then the browser runs JavaScript, hydration, or asset loading, server-side template time does not reflect when the user sees complete content. To measure end-to-end experience, add Real User Monitoring or browser performance APIs on the client, with metrics such as navigation timing, Largest Contentful Paint, and interaction latency. Client measurements must be collected and data-protected under dedicated policies.

## Using Traces to See Parent/Child Relationships

Metrics answer trends; traces show where a specific request went. An MVC trace might have the structure:

```mermaid
flowchart TD
    A[HTTP server span: POST /tasks]
    A --> B[Spring MVC handler span]
    B --> C[Use case: create_task]
    C --> D[Repository: save_task]
    D --> E[Database client span]
    C --> F[External notification span]
```

Each span has a start time, duration, status, and attributes. Child spans typically fall within the parent span's time window. If a request calls multiple services in parallel, spans can overlap; the sum of child span durations can therefore exceed the parent span duration.

In the Spring ecosystem, Micrometer Observation/Tracing can integrate with an OpenTelemetry bridge/exporter and send traces to an OTLP-compatible backend. You can use the OpenTelemetry Java agent to instrument certain libraries automatically, or instrument manually for special use cases. Avoid creating spans for every getter or every line of code; choose boundaries that answer operational questions.

### Context Propagation

Trace ID and span ID must be propagated across synchronous calls and over propagation-supporting protocols. For service-to-service HTTP, W3C Trace Context is usually transmitted via `traceparent` and `tracestate` headers as configured. For message queues or asynchronous tasks, inject/extract context through message metadata or create appropriate linked traces.

Do not store trace IDs in mutable fields of singleton Controllers/services. Use context propagation provided by Micrometer/OpenTelemetry. With self-managed thread pools or `@Async`, verify context is propagated and cleaned up properly; otherwise, traces can break or attach to the wrong request.

### Sampling

Recording every trace at high traffic volume can consume storage and cost. Sampling selects a subset of requests to store detailed traces. You can prioritize keeping error or slow traces depending on backend/tail-based sampling capabilities. Even with sampling, aggregated metrics should still record all traffic or follow metric policy so trends are not missed.

Do not set the sampling rate too low without checking your ability to find rare requests; nor do you need to keep every payload. Trace attributes must avoid personal data, tokens, form contents, or secret data.

## Choosing Low-Cardinality Metrics

A metrics backend stores each combination of metric name and tags as a time series. If tags have millions of distinct values, cardinality grows very quickly.

| Tags Usually Safe When Normalized | Tags Not to Use |
|---|---|
| HTTP method (`GET`, `POST`) | Raw URL with IDs or query strings |
| URI template (`/tasks/{id}`) | `taskId`, `userId`, `email` |
| Status code or outcome | Arbitrary exception messages |
| Fixed use case (`complete_task`) | Customer names or request data |
| Fixed repository operation | Raw SQL and bind parameters |
| View name from static template set | User-submitted file names or paths |
| Normalized error category | Stack traces or request bodies |

If you need to look up a specific request, use the trace ID in logs or the trace backend. Do not turn unique IDs into metric tags.

## Measuring Distributions and Setting Latency Targets

A Micrometer `Timer` records measurement count and total duration, and can export histograms/percentiles depending on registry configuration. Histograms allow the backend to compute percentiles across observations; client-side percentiles and server-side percentiles can differ due to aggregation methods.

When setting latency targets, define:

- Which endpoints or use-case groups are in scope.
- The measurement window, e.g., 5 minutes or 30 days.
- Which percentiles to track.
- Which request types are excluded, such as health checks or streaming.
- Whether success and error responses are counted together.
- Whether the target is a user-facing SLO or an operational alert threshold.

For example, an SLO might require 95% of detail-read requests to complete under 300 ms over a 30-day window. This is just an example; thresholds must be based on product requirements, user experience, and system capacity. Do not apply a single blanket threshold to every route: file uploads, large reports, and detail reads have different characteristics.

### Histograms and Percentiles

With histograms, the backend can aggregate buckets from multiple instances to calculate percentiles. Client-side percentiles computed at each individual instance usually cannot be accurately aggregated by averaging the percentiles. When distributed dashboards are needed, configure histograms appropriate for the backend and use query functions matching the data type.

Do not enable histograms on every high-cardinality metric without reviewing cost. Choose metrics needed for SLOs or latency investigation, limit tag counts, and monitor the number of time series created.

## Measuring Asynchronous and Streaming Duration

A request may return a response before the business work finishes. For instance, an endpoint accepting a report generation request returns `202 Accepted`, and then a worker generates the report in 30 seconds. The HTTP request may take only 80 ms; looking only at HTTP metrics hides the report wait time.

Measure separately:

- Time to accept and enqueue the job.
- Wait time in the queue.
- Worker execution time.
- Time from when the request is received until the work finishes.
- Number of failed, retried, or backlogged jobs.

With `Callable`, `DeferredResult`, SSE, or streaming responses, when the handler returns can differ from when the response finishes. Choose instrumentation that supports async lifecycles and records accurately when the task/stream ends or is cancelled. Do not wrap a method returning `DeferredResult` in a timer and treat it as business completion time.

Streaming responses may hold connections open for a long time while sending small, steady chunks of data. Analyze them via duration, active connections, bytes sent, write errors, and idle time; do not compare them directly with short JSON request latency.

## Structured Logs and Request Correlation

Logs should help connect an error with its corresponding request and trace. Useful fields include:

- Timestamp and log level.
- Service name, environment, and instance.
- Trace ID, span ID, or correlation ID.
- HTTP method and URI template.
- Status code and outcome.
- Fixed use case or operation.
- Duration and normalized error code.

Structured log example:

```json
{
  "timestamp": "2026-11-19T10:15:30Z",
  "level": "WARN",
  "service": "task-web",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "route": "/tasks/{id}",
  "useCase": "get_task_details",
  "durationMs": 842,
  "outcome": "success"
}
```

Values in the example illustrate structure only. Do not log tokens, session IDs, passwords, form data, document contents, or sensitive personal data. If a resource identifier is needed for investigation, use an identifier allowed by policy, restrict log access, and set an appropriate retention period.

### Correlation ID and Trace ID

Correlation ID is an application identifier used to connect logs or events within a process. Trace ID is the distributed trace identifier under the tracing model. Trace ID can serve as correlation ID if the system has standardized propagation; if a separate ID is used, log both and define how it is created, validated, and propagated.

Do not trust an arbitrary correlation ID header for identity or access control. Clients can send colliding IDs or malicious content; enforce length/character limits, generate a new ID if invalid, and never use it for authorization decisions.

## Dashboards by MVC Layer

A useful operational dashboard should allow drilling down from overview to detail:

| Area | Metric or Chart | What to Detect |
|---|---|---|
| HTTP | Request rate, error rate, p95/p99 by route | Slow endpoints or rising errors |
| Routing/handler | Handler duration, mapping duration if instrumented | Abnormal route matching or handlers |
| Use case | Duration and outcome by use case name | Specific business actions slowing down or increasing rejections |
| Database | Query duration, query count, pool active/pending, timeouts | Slow queries, N+1, pool exhaustion, or lock contention |
| View/serialization | Template render or JSON serialization duration | Oversized presentation data or slow templates |
| Async | Queue depth, wait time, job duration, retry count | Slow workers or growing backlog |
| Runtime | CPU, heap, GC pauses, thread pools, connection pools | Resource exhaustion or application bottlenecks |

Dashboards should have filters for environment, service, instance, and normalized route. Avoid turning every user or ID into a filter option from metric tags.

## Symptom- and SLO-Based Alerting

Good alerts reflect user impact or operational risk, not every metric crossing an arbitrary number.

Examples:

- 5xx error rate rises significantly over a sustained period.
- p95 of a critical route continuously breaches its SLO.
- Database pool has many requests waiting for connections.
- Queue backlog grows and oldest job age exceeds limits.
- A provider's timeout rate increases.
- Application approaches heap exhaustion or thread pool saturation.

Use stable time windows and thresholds to avoid flapping alerts. For long-term SLOs, error budgets/burn rates can detect abnormal error budget consumption speed. Alerts should point directly to relevant dashboards, sample traces/logs, and follow-up investigation steps.

Do not create dedicated alerts for every query or rare route. Prioritize critical endpoints and actionable symptoms. Health checks should also be separated from user metrics if health check traffic skews distributions.

## Process for Investigating a Slow MVC Request

When p95 increases or slow pages are reported, investigate in order:

1. **Define scope:** route, method, environment, instance, time window, and affected user group.
2. **Check HTTP metrics:** did latency increase at p50 or only p95/p99; how did error rate and throughput change?
3. **Open representative traces:** pick slow requests and see which span takes the most time.
4. **Check handler/use case:** determine binding/controller and application service durations; compare against baseline.
5. **Check database:** inspect query count, query duration, connection pool wait, locks, and execution plans.
6. **Check View or serialization:** determine whether template rendering, lazy loading, or JSON conversion takes significant time.
7. **Check infrastructure:** CPU, heap, GC, thread pools, network, reverse proxy, and external dependencies.
8. **Cross-reference logs:** use trace/correlation ID to find timeouts, retries, or errors at the same timestamp.
9. **Verify after changes:** compare the same route, percentiles, load, and time window before and after fixing.

For example, if a request takes 1.2 seconds, the use case span takes 1.1 seconds, the repository span takes 900 ms, and query count jumps from 2 to 52, that suggests N+1 or lazy loading. If the repository takes only 40 ms while View rendering takes 700 ms, check the template and data passed to the View. If all application spans are short yet the HTTP request remains long, inspect filters, response streaming, proxy, or network.

## Common Mistakes When Measuring Duration

- **Measuring only total request time:** does not point to the slow stage. Add spans/timers at key use cases, repositories, and rendering.
- **Confusing route tags with routing duration:** URI templates only identify the matched route. Instrument properly around `HandlerMapping` if separate lookup duration is needed.
- **Adding nested timers together:** business time already includes repository time. Use traces to understand relationships rather than summing into a false total.
- **Using `currentTimeMillis()` to measure duration:** the system clock can jump. Use `System.nanoTime()` or `Timer`/`Observation`.
- **Measuring the Controller method and calling it business time:** handler duration includes binding and synchronous calls. Measure the use case separately.
- **Measuring `postHandle` to `afterCompletion` for all responses and calling it View render:** REST responses may have no View; async has a different lifecycle. Apply only to synchronous server-side `ModelAndView`.
- **Using raw URL/ID/SQL as metric tags:** cardinality explodes rapidly. Use route templates and fixed operations.
- **Looking only at averages:** tail latency is hidden. Track histograms and percentiles.
- **Turning on full SQL logging in production:** risks leaking data and creating heavy I/O. Use sampling, slow query logs, and data filtering.
- **Ignoring async jobs:** fast HTTP response does not mean the work is done. Measure queues and workers separately.
- **Not measuring client experience:** fast server rendering does not guarantee fast browser display. Add RUM when evaluating end-to-end experience.

## Instrumentation Design Checklist

Before adding a metric or span, determine:

1. **Operational question:** do we need to know which request, route, use case, query, or render is slow?
2. **Measurement boundary:** what are the start/end timestamps and which steps are included?
3. **Signal type:** metric for trends, trace to break down a request, or log to record events?
4. **Names and tags:** are they stable, low-cardinality, and free of user data?
5. **Async:** does the measurement end when the work actually finishes?
6. **Cost:** do instrumentation, histograms, sampling, and logs impact performance?
7. **Security:** might tokens, personal data, SQL parameters, or payloads be recorded accidentally?
8. **Dashboard/alert:** where will numbers be viewed and what threshold requires action?
9. **Verification:** can you issue sample requests, inspect traces, and verify measurements match boundaries?

## Self-Assessment Questions

1. Which stages does the HTTP request metric cover in your current application configuration?
2. Why is a URI template safer than a raw URL as a metric tag?
3. Does `HandlerInterceptor.preHandle()` start after or before handler lookup?
4. Does the interval from `preHandle()` to `postHandle()` include synchronous application service calls?
5. Why is `postHandle()` to `afterCompletion()` only an estimate of rendering for synchronous server-side MVC?
6. Where is REST serialization measured when there is no View template?
7. How do you distinguish a slow query from connection pool wait time?
8. Why must query count be monitored alongside latency to detect N+1?
9. How do metrics, traces, and logs support each other when investigating slow requests?
10. What needs to be measured separately for asynchronous tasks and streaming responses?

Measuring duration by boundary moves an MVC application from noticing “slow requests” to pinpointing the slow piece of work. HTTP metrics show overall trends; instrumentation around `HandlerMapping`, handlers, use cases, repositories, and Views breaks down execution time; traces show step relationships; logs provide investigative context. When boundaries are well-defined, cardinality is bounded, and async/streaming are handled separately, measurements become reliable enough to improve performance and operations without creating unnecessary observability overhead.
