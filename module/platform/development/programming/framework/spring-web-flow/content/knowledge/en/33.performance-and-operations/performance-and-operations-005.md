# Measuring Action, Data Query, and View Rendering Time

## 1. Why Separate Timing by Processing Stage?

In **Spring Web Flow**, a journey such as ordering or account registration passes through multiple **states**, **events**, **transitions**, and possibly **subflows**. When a user clicks a button, the request goes through Spring MVC, Web Flow processes the event, runs actions/services, queries the database, binds and validates data, and then renders a view back to the browser.

If you only measure whole-request latency, you know how long the user waited, but not which part caused the slowdown. A 1.8-second request might consist of:

- An action calling an external service taking 1.2 seconds.
- Database queries taking 400 ms.
- JSP or template rendering taking 150 ms.
- The remainder spent on routing, binding, validation, flow orchestration, and other tasks.

To pinpoint bottlenecks, observe at least three categories:

1. **Action/service:** execution time of a business action or operation invoked by the flow.
2. **Data/query:** time spent fetching data via repositories, JDBC, or ORM; query counts and signs of repeated queries.
3. **View rendering:** time Web Flow takes to build the view before sending the response.

These three measurements may occur inside the same request. Do not mechanically add all measurements together to obtain request latency: intervals can overlap, run sequentially, or include one another's work. Define clearly **which code belongs to each Timer**.

## 2. Looking at the Full Path of a Request

Suppose an ordering flow is at the `review` state. The user clicks `confirm`, Web Flow calls an action to save the order, the service queries prices and inventory, and then renders the completion page:

```mermaid
sequenceDiagram
    participant B as Browser
    participant MVC as DispatcherServlet
    participant WF as FlowHandlerAdapter / FlowExecutor
    participant A as Flow Action
    participant S as Order Service
    participant DB as Repository / Database
    participant V as View
    B->>MVC: POST execution URL + confirm event
    MVC->>WF: Dispatch request into flow
    WF->>A: Handle transition/action
    A->>S: confirm(order)
    S->>DB: Read prices and inventory
    DB-->>S: Data
    S-->>A: Business result
    A-->>WF: Success event
    WF->>V: Render completion view
    V-->>B: HTTP response
```

Measurement points should be placed as follows:

| Location | Tool / Attachment Point | Question Answered |
| --- | --- | --- |
| Full request | Servlet Filter or MVC `HandlerInterceptor` | How long did the user wait for a response? |
| Flow lifecycle | `FlowExecutionListener` | Which states/events/transitions executed? |
| Action/service | `Micrometer Timer` around method or action | Which business operation is slow? |
| Database | Timer around repository or DataSource/ORM instrumentation | How long did queries/data access take and how many ran? |
| View | `viewRendering` / `viewRendered` callbacks | How long did Web Flow take to build the view? |
| Browser | Real User Monitoring (RUM) | How long until the user actually sees content and can interact? |

**Request latency is not flow duration.** A flow might span 15 minutes while a user reads and enters data, even though each request takes only 200 ms. This lesson focuses on server processing time per stage; end-to-end user completion time across the entire flow is a separate metric.

## 3. Choosing the Right Clock and Units

In Java, use `System.nanoTime()` to measure elapsed intervals:

```java
long startedAt = System.nanoTime();
try {
    performWork();
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    // Record elapsedNanos into the Timer.
}
```

`nanoTime()` is a monotonic clock suitable for measuring durations; do not use `System.currentTimeMillis()` to compute elapsed intervals because wall-clock time can jump. If you need start/end timestamps to correlate logs, use `Instant.now()` separately; never use it as a substitute for a duration clock.

Micrometer `Timer` tracks measurement count and total time, and can publish histograms/percentile histograms depending on configuration. Instead of looking only at the mean, observe:

- **Count:** how many times the operation was called.
- **Total time:** total time spent during the observation period.
- **Mean:** average duration, useful for spotting trends but prone to hiding slow requests.
- **p95/p99:** duration below which 95%/99% of samples fall; useful for spotting tail latency.
- **Max:** largest sample in the current window/uptime depending on registry and backend; do not use alone as an SLO.

Example:

```text
catalog.search.duration
  count = 2,400
  mean  = 84 ms
  p95   = 210 ms
  p99   = 780 ms
```

A mean of 84 ms looks good, yet a p99 of 780 ms shows a small subset of users still wait nearly a second. Always inspect distributions and separate operations with different characteristics.

## 4. Measuring Action and Service Duration with Micrometer Timer

### 4.1. Measuring at the Business Operation Boundary

A flow action usually invokes a service to validate data, compute values, or persist changes. A stable measurement point is typically a **service method with a clear business name**, because the same service might be called from another flow, an MVC controller, or a batch job.

Example product search service:

```java
package com.example.catalog;

import java.util.List;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {

    private final ProductRepository repository;
    private final Timer searchTimer;

    public CatalogService(
            ProductRepository repository,
            MeterRegistry meterRegistry) {
        this.repository = repository;
        this.searchTimer = Timer.builder("catalog.search.duration")
                .description("Product search duration")
                .publishPercentileHistogram()
                .tag("operation", "search")
                .register(meterRegistry);
    }

    public List<ProductSummary> search(SearchCriteria criteria) {
        return searchTimer.record(() -> repository.search(criteria));
    }
}
```

`Timer.record(Supplier<T>)` times the supplier execution and returns its result. If the method throws an exception, duration is still recorded before the exception propagates; this helps detect operations that are both slow and failing. If you want to separate success/failure, use two metrics or a result tag with a **bounded set of values**, ensuring both branches record.

### 4.2. Using `Timer.Sample` When Recording in `finally`

When wrapping multiple statements, you can use `Timer.Sample`:

```java
public OrderResult confirm(OrderCommand command) {
    Timer.Sample sample = Timer.start(meterRegistry);
    String result = "success";

    try {
        return orderRepository.confirm(command);
    } catch (RuntimeException ex) {
        result = "error";
        throw ex;
    } finally {
        sample.stop(Timer.builder("order.confirm.duration")
                .tag("result", result)
                .register(meterRegistry));
    }
}
```

In real applications, pre-register Timers for bounded result tags to avoid repeated meter lookups/creation; for example, register two Timers `result=success` and `result=error` during service construction. Never put exception messages, SQL, order IDs, or user IDs into tags.

### 4.3. Measuring in `FlowExecutionListener` to Observe Transitions

`FlowExecutionListenerAdapter` provides `transitionExecuting(...)` and `transitionExecuted(...)` callbacks. They help identify which transitions ran and how long they took at the flow orchestration level. However, a transition may include actions, validation, and other logic; this Timer **does not replace** dedicated service-level Timers.

Listeners can record events/states and provide overall transition timing. When you need to time a specific action, measure right at that action/service rather than tagging by state name and misattributing time.

Never store a `Timer.Sample` in `flowScope` and stop it on a subsequent request. A flow execution can resume on a different thread minutes later; such a Timer would measure user think time rather than server action processing time.

## 5. Measuring Data Queries: Repository, JDBC, and ORM

### 5.1. Measuring at the Repository Boundary

Timing around repository methods reveals how long a data-access use case takes:

```java
public List<ProductSummary> search(SearchCriteria criteria) {
    Timer.Sample sample = Timer.start(meterRegistry);
    try {
        return productRepository.search(criteria);
    } finally {
        sample.stop(repositorySearchTimer);
    }
}
```

The advantage is a business-meaningful metric, such as `catalog.search.repository`. The limitation: method duration may include entity/DTO mapping, lazy loading, multiple SQL statements, or Java logic; it does not necessarily equal the execution time of a single SQL statement in the database.

### 5.2. Measuring at the JDBC/DataSource Layer

When you need to know how long **SQL round-trips** take, instrument at the DataSource/JDBC layer or use a driver-compatible proxy/telemetry library. Measurements should wrap statement execution and result retrieval; avoid writing custom wrappers that fail to handle `PreparedStatement`, batching, connection lifecycles, and exceptions properly.

Common options:

- DataSource proxy to record per-statement duration and call counts.
- APM agent or JDBC tracing to create database spans.
- Connection pool instrumentation to monitor active connections, connection acquisition wait time, and max pool size.
- The database's own metrics/slow query log to inspect execution plans, lock waits, and I/O.

**Pool metrics are not query latency.** For instance, `jdbc.connections.active` shows how many connections are currently checked out, while connection acquisition wait time is a separate metric. An exhausted pool can make repository methods slow even when the SQL itself is fast.

### 5.3. Observing Hibernate/JPA

With Hibernate, use statistics or compatible instrumentation to inspect query counts, cache hits/misses, flushes, and ORM metrics. Enable comprehensive statistics in development/staging for diagnostics; evaluate overhead before enabling in high-traffic production.

To break down a slow repository method, separate:

1. Time waiting for a connection.
2. Time the database spends executing the SQL.
3. Network transfer time from the database.
4. ORM entity hydration and persistence context management time.
5. Entity-to-DTO mapping and post-query processing time.

Do not conclude "the database is slow" solely from a Timer around a repository method. If SQL takes 20 ms while the method takes 600 ms, the culprit may be lazy loading, N+1 queries, mapping, or connection pool waits.

### 5.4. Detecting N+1 Queries and Repeated Queries

Suppose an order list screen renders 30 rows. If each row accesses lazy `customer` and `items` associations, a single request can trigger dozens of SQL statements.

| Symptom | Likely Cause | Investigation Path |
| --- | --- | --- |
| Repository method query count scales with record count | N+1 queries | Use fetch joins/entity graphs or appropriate DTO projections |
| Individual SQL queries are fast, but total method is slow | Too many round-trips | Count queries per request and inspect traces |
| Identical query with same parameters repeats | Repeated service calls or view property access triggering lazy loads | Inspect call trees and view-model mapping |
| Only the first page is slow, later pages are fast | Caching or initialization overhead | Compare cold/warm paths; do not rely on a single sample |
| p99 rises alongside pending connection pool requests | Pool contention or DB saturation | Correlate pool waits, active connections, and DB load |

Fix the root cause first: reduce query counts, fetch only needed columns, paginate, and avoid accessing lazy entities in views. Enlarging the connection pool does not fix N+1 queries; sometimes it overloads the database further.

## 6. Measuring Spring Web Flow View Rendering Time

Spring Web Flow provides callbacks on `FlowExecutionListener` to observe view lifecycles:

- `viewRendering(RequestContext, View)` is called before the view renders.
- `viewRendered(RequestContext, View)` is called after Web Flow renders the view.

This is the right hook for measuring **rendering time at the Web Flow layer**. It does not measure browser loading of fonts, JavaScript, images, or pixel painting; nor does it necessarily include full network transmission time of the response.

### 6.1. Listener Measuring Render Duration

The following example uses Spring Web Flow 3.x and Micrometer:

```java
package com.example.observability;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.webflow.execution.RequestContext;
import org.springframework.webflow.execution.View;
import org.springframework.webflow.execution.listener.FlowExecutionListenerAdapter;

public final class ViewTimingListener
        extends FlowExecutionListenerAdapter {

    private static final String START_KEY =
            ViewTimingListener.class.getName() + ".startedAt";

    private final MeterRegistry registry;

    public ViewTimingListener(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public void viewRendering(RequestContext context, View view) {
        context.getRequestScope().put(START_KEY, System.nanoTime());
    }

    @Override
    public void viewRendered(RequestContext context, View view) {
        Object value = context.getRequestScope().get(START_KEY);
        if (!(value instanceof Long)) {
            return;
        }

        long elapsed = System.nanoTime() - (Long) value;

        Timer.builder("webflow.view.render.duration")
                .description("Spring Web Flow view render duration")
                .publishPercentileHistogram()
                .tag("flow", context.getActiveFlow().getId())
                .register(registry)
                .record(elapsed, TimeUnit.NANOSECONDS);
    }
}
```

The snippet stores a unique key in `requestScope` because both callbacks execute within the same view-handling request. If your application supports nested rendering or a single request can trigger multiple view callback pairs, use a stack/collection of timestamps in request scope instead of a single value. Request scope ends after the turn, so timestamps do not leak into subsequent resumes.

`context.getActiveFlow().getId()` tags the metric with the flow active at render time. If you need to distinguish root flows from subflows, clarify your intent: the active flow metric carries the subflow ID, whereas root-level attribution follows the parent session. Do not mix both classifications on the same chart.

### 6.2. Registering the Listener with `FlowExecutor`

Creating the listener bean is not enough; register it with the executor:

```java
@Configuration
public class WebFlowMetricsConfig extends AbstractFlowConfiguration {

    @Bean
    public ViewTimingListener viewTimingListener(
            MeterRegistry meterRegistry) {
        return new ViewTimingListener(meterRegistry);
    }

    @Bean
    public FlowExecutor flowExecutor(
            FlowDefinitionRegistry flowRegistry,
            ViewTimingListener viewTimingListener) {
        return getFlowExecutorBuilder(flowRegistry)
                .addFlowExecutionListener(viewTimingListener)
                .build();
    }
}
```

This example assumes `flowRegistry` is already configured and the application provides a `MeterRegistry`. If the project already has a `FlowExecutor` bean, add the listener to the existing executor's builder; do not create a second executor solely for timing renders.

### 6.3. View Timing Is Not Response Timing

`viewRendered` measures Web Flow's rendering phase. Several pieces remain outside this measurement:

- Filters, security filters, or servlet wrappers running before/after the handler.
- Response compression, buffer flushing, and socket transmission.
- Network speed and browser resource fetching time.
- JavaScript execution, layout, paint, and time to user interactivity.

To measure server response time, use a Servlet Filter or MVC `HandlerInterceptor`. To measure actual user experience, use browser RUM/Web Vitals. Never use a render Timer to claim browser LCP or page load times.

## 7. Measuring Total Request Time for Correlation

A `HandlerInterceptor` can measure how long MVC spends invoking the flow handler:

```java
package com.example.observability;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.servlet.HandlerInterceptor;

public class FlowRequestTimingInterceptor implements HandlerInterceptor {

    private static final String START_KEY =
            FlowRequestTimingInterceptor.class.getName() + ".startedAt";

    private final MeterRegistry registry;

    public FlowRequestTimingInterceptor(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) {
        request.setAttribute(START_KEY, System.nanoTime());
        return true;
    }

    @Override
    public void afterCompletion(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler,
            Exception exception) {
        Object value = request.getAttribute(START_KEY);
        if (!(value instanceof Long)) {
            return;
        }

        long elapsed = System.nanoTime() - (Long) value;
        String result = exception == null ? "success" : "error";

        Timer.builder("webflow.http.request.duration")
                .tag("result", result)
                .register(registry)
                .record(elapsed, TimeUnit.NANOSECONDS);
    }
}
```

This example targets Spring MVC with Jakarta Servlet. For projects on Spring Framework 5 / Web Flow 2.x, change the Servlet imports to `javax.servlet.*` to match your dependencies.

The interceptor must be registered in MVC configuration. Its measurement covers the time MVC spends in the handler; this includes flow processing and view rendering, though not necessarily the full filter chain or response network flush. To measure from before security filters until after the response commits, place a Servlet Filter at the right position in the filter chain.

## 8. Reading the Three Metric Groups Together

Suppose a dashboard shows:

<text color="secondary" size="sm">Illustrative example, not benchmark numbers.</text>

| Metric | p50 | p95 | p99 |
| --- | ---: | ---: | ---: |
| Flow request | 420 ms | 1,600 ms | 2,800 ms |
| Action `order.confirm` | 180 ms | 950 ms | 1,700 ms |
| Repository `order.load` | 70 ms | 620 ms | 1,100 ms |
| View render | 95 ms | 210 ms | 350 ms |

Interpretation:

- View render is fairly steady; not yet showing signs of being the primary bottleneck.
- The action has high p95; inspect traces inside the action, external services, and repositories.
- The repository has a sharp jump at p95; check query counts, SQL latency, pool wait, and ORM mapping.
- Request p95 exceeds all individual measurements above due to other stages such as security, binding, validation, flow execution, and response preparation.

Do not subtract Timer p95s to find "the remainder". Percentiles are independent quantiles that can come from different requests; total p95 does not equal the sum of component p95s. To break down a specific request, use distributed traces/spans sharing a trace ID and parent-child relationships.

### Quick Decision Table

| Observation | Next Step |
| --- | --- |
| Request slow, action slow, queries fast | Inspect external services, CPU, validation, and Java logic |
| Request slow, repository slow, SQL fast | Inspect ORM, lazy loading, mapping, and connection pool |
| Request slow, view render slow | Inspect JSP/taglibs, templates, view data, and render loops |
| Request slow, all three groups fast | Measure security/filters, binding, serialization, network, and uninstrumented gaps |
| Only p99 rises, mean steady | Look for tail latency, locks, GC pauses, pool waits, or downstream timeouts |
| Query count scales with displayed rows | Check N+1 queries and lazy loading in the view |

## 9. Avoiding Misleading Measurements and Overhead

### 9.1. Do Not Use High-Cardinality Tags

Metric labels must be a small, stable set of values:

**Recommended:**

- `flow`: `checkout`, `signup`, `searchCatalog`.
- `operation`: `order.confirm`, `catalog.search`, `address.verify`.
- `result`: `success`, `error`, `cancelled`.
- `view`: static view IDs, if few and controlled.

**Avoid:**

- execution keys, session IDs, user IDs, emails, order IDs, booking IDs.
- full URLs with query strings or dynamic paths.
- raw SQL, SQL parameters, exception messages.
- user-supplied state/view names.

High cardinality inflates memory, registry size, and metrics backend costs. Identifying details needed for investigation belong in access-controlled logs/traces, not metric labels.

### 9.2. Do Not Measure the Same Operation at Many Layers and Sum Them

For instance, a call to `orderRepository.save()` may execute inside `orderService.confirm()`, with both wrapped in Timers. These are nested intervals:

```text
order.confirm.duration
└── order.repository.save.duration
```

Adding both totals double-counts the save time. Use high-level metrics to monitor use cases and low-level metrics to isolate root causes; never sum them into total server time.

### 9.3. Avoid Logging Every Query in Production Unless Needed

Full SQL logging generates heavy I/O, increases processing overhead, and risks exposing parameter values. Prefer aggregated metrics, trace sampling, and thresholded slow-query logs. When investigating an issue, enable detailed logging for a bounded window, protect access, and disable it once done.

### 9.4. Never Let Instrumentation Break Business Logic

- Timers must have low overhead and never make synchronous remote calls inside callbacks.
- If the metrics backend experiences a temporary outage, business requests must still succeed.
- Never throw exceptions from listeners simply because the registry is unavailable.
- Never keep timestamps or `Timer.Sample` across multiple flow requests.
- Never leave `ThreadLocal` values behind after a request finishes.
- Never execute extra queries solely to generate metrics; instrumentation must observe existing work.

## 10. Combining Logs and Tracing to Find Slow Requests

Metrics reveal aggregate trends; logs/traces identify **a specific request**. With distributed tracing, a trace might look like:

```text
HTTP POST /checkout (server span)
├── FlowExecutor.resume
├── order.confirm (service span)
│   ├── inventory.check
│   │   └── SELECT inventory ...
│   └── orderRepository.save
│       └── INSERT orders ...
└── View render checkout/complete
```

This structure distinguishes self-time from downstream wait time. However, not every Web Flow version creates spans for every callback automatically. When you need dedicated spans for flow actions or views, instrument in services/listeners and propagate trace context properly across requests; never assume an execution stays on the same thread across requests.

A useful diagnostic log entry may include:

- Correlation/trace ID generated by the observability platform.
- Static flow ID and state ID.
- Standardized operation name.
- Duration, result, and exception class.
- UTC timestamp for cross-referencing database/app logs.

Never log execution keys or entire `flowScope` contents. If you need to link requests belonging to the same flow, use a protected internal run ID—never turn that ID into a metric label or treat it as an authentication token.

## 11. Investigation Workflow When p95/p99 Spikes

When a dashboard alerts that flow requests exceed thresholds:

1. **Scope the issue:** which flow, endpoint, timeframe, and any preceding deploys.
2. **Check request latency:** compare p50/p95/p99, error rates, and request volume.
3. **Check action Timers:** find operations with elevated p95, inspect traces and downstream dependencies.
4. **Check repository/queries:** review query counts, SQL duration, pool waits, DB CPU/locks, and ORM mapping.
5. **Check view Timers:** inspect templates, taglibs, loops, item counts, and lazy loading during rendering.
6. **Check runtime:** CPU, heap, GC, thread pools, connection pools, network, and timeout errors.
7. **Create a reproducer:** use representative data and realistic load; measure before/after under identical conditions.
8. **Verify impact:** latency drops while business results, validation, transactions, and error handling remain intact.

Do not optimize based on a single sample request. Use hourly/daily baselines and look at full distributions. If a view is slow due to rendering 1,000 rows, swapping template engines may not address the root cause; pagination or reducing rendered data is usually more effective.

## 12. Testing Instrumentation

Testing verifies that metrics are recorded both when operations succeed and when exceptions occur. With Micrometer, `SimpleMeterRegistry` is well suited for unit tests without needing a real Prometheus server.

Example test for a service Timer:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class CatalogServiceMetricsTest {

    @Test
    void recordsSearchInvocation() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        ProductRepository repository = criteria -> List.of();
        CatalogService service = new CatalogService(repository, registry);

        service.search(new SearchCriteria());

        assertEquals(1.0,
                registry.get("catalog.search.duration")
                        .tag("operation", "search")
                        .timer()
                        .count());
    }
}
```

This is a condensed example; in real projects, provide a repository stub matching your interface and import `List`/`SearchCriteria` properly. Beyond unit tests, include these checks:

| Test | What to Verify |
| --- | --- |
| Action succeeds | Timer count increments once, result tag is correct |
| Action throws exception | Duration is still recorded, exception still propagates |
| Repository executes multiple queries | Query count and duration match chosen instrumentation |
| Normal view render | Callback pair records one view duration sample |
| Render throws exception | Exception is observed; no stale timestamp leaks to another request |
| Subflow render | Metric is tagged with flow/subflow per chosen policy |
| Two concurrent requests | No timestamp sharing via `ThreadLocal` or mutable fields |
| Metrics registry unavailable | Business behavior does not change or fail due to instrumentation |

Listener tests should initialize a flow execution or mock callbacks matching the API in use; testing Timers in isolation does not prove the listener is registered on `FlowExecutor`. Include an integration test that launches flow XML, renders a view, and verifies the metric actually appears.

## 13. Practice Exercise

A `checkout` flow has steps `cart → address → review → complete`. Users report that the review screen occasionally loads very slowly. Design the instrumentation:

1. Measure total HTTP request time via an MVC interceptor or filter.
2. Measure services `checkout.calculateTotal` and `checkout.confirm` with Micrometer Timers.
3. Measure repositories reading products, inventory, and saving orders; if needed, add JDBC/DataSource tracing to see true SQL time.
4. Register a `FlowExecutionListenerAdapter` and measure `viewRendering` to `viewRendered` for the review view.
5. Build a dashboard displaying count, mean, p95, and p99 by operation/flow.
6. Use traces to determine whether a slow review request stems from N+1 queries, connection pool waits, or template rendering.
7. Verify metric labels contain no order ID, user ID, execution key, or SQL parameters.
8. Write unit tests with `SimpleMeterRegistry` and an integration test verifying the listener is wired to the executor.

**Acceptance criteria:** distinguishes request latency, service/action duration, SQL/query duration, and view render duration; explains nested intervals; identifies bottlenecks from traces rather than summing percentiles; and instrumentation does not alter flow behavior.

## 14. Takeaways

- Measure **actions/services**, **repositories/databases**, and **view rendering** separately to pinpoint which stage causes slowness.
- Use `System.nanoTime()` or `Micrometer Timer` to measure durations; rely on p95/p99 percentiles alongside counts, not mean alone.
- `FlowExecutionListenerAdapter` provides `viewRendering`/`viewRendered` callbacks to measure rendering inside Web Flow; callbacks do not capture browser painting or full network transfer.
- Measure services at operation boundaries; instrument SQL at DataSource/JDBC/ORM layers when deeper analysis is required.
- `FlowExecutionListener` observes lifecycles; Timers for a specific action belong on that action/service.
- Never carry `Timer.Sample` or timestamps across multiple flow requests; each request may execute on a different thread.
- Never use execution keys, session IDs, user IDs, order IDs, SQL, or exception messages as metric tags.
- Metrics show trends, traces/logs diagnose specific requests; never sum nested Timers or layer percentiles.
- Check connection pools, N+1 queries, ORM mapping, templates, and runtime conditions before deciding on optimizations.

### References

- [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/): flow execution lifecycle, listeners, views, and Spring MVC integration.
- [FlowExecutionListenerAdapter Javadoc](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/listener/FlowExecutionListenerAdapter.html): callbacks for transitions, states, view rendering, and sessions.
- [Micrometer – Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Timer, count, total time, histograms, and percentiles.
- [Micrometer – MeterRegistry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html): registering and managing meters.
- [Spring Framework – JDBC](https://docs.spring.io/spring-framework/reference/data-access/jdbc.html): data access and JDBC integration.
- [Hibernate ORM – Statistics](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#statistics): ORM activity statistics for query investigation.
