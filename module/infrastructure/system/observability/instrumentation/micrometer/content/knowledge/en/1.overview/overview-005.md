# Scope of Micrometer Metrics, Observation, Tracing, and Context Propagation

Micrometer provides APIs and integrations for Java applications to emit observable signals at runtime. This ecosystem consists of multiple parts with related yet distinct roles: **Metrics** record aggregated measurements, **Observation** describes the lifecycle of an operation, **Tracing** tracks an execution across multiple components, and **Context Propagation** carries context along with work when the execution flow changes threads or models.

Understanding the boundaries between these parts helps choose the right API, avoid producing duplicate data, and design instrumentation that works in both synchronous and asynchronous environments. The scope of this module covers instrumenting Java applications with Micrometer, integrating with Spring Boot, exporting data to monitoring systems, controlling cardinality, testing instrumentation, and interpreting operational measurements.

## 1. Four Concepts Solving Four Different Needs

| Component | Primary question | Typical data | Role |
|---|---|---|---|
| Micrometer Metrics | How is the system performing over time? | Call counts, active task counts, processing duration, data size | Collect aggregated measurements to observe trends, compare, and set alerts |
| Micrometer Observation | How does an operation start, execute, and finish? | Operation name, timestamps, status, errors, and key-values attached to the operation | Provide a unified instrumentation model and extension points for multiple signal types |
| Micrometer Tracing | Which components did a specific request pass through and where did it spend time? | Traces, spans, parent-child relationships, attributes, and propagation data | Track the path of an execution, especially across service boundaries |
| Micrometer Context Propagation | How is the current context preserved when work switches threads or moves to a reactive model? | Trace context, observation context, data attached to ThreadLocal or Reactor Context | Restore the right context wherever work resumes executing |

Imagine an HTTP request entering the application, calling a database, and then sending a message to another service. Metrics tell you how many requests arrived in a minute, what percentile latencies look like, and how many errors occurred. Observation wraps operations such as HTTP handling, database queries, or business processing. Tracing links spans to show the steps a specific request went through. Context Propagation keeps trace or observation context present when the application switches from the request-receiving thread to an executor or reactive pipeline.

These parts collaborate but do not replace one another. A metrics chart does not show details of individual requests. A trace does not inherently provide stable aggregation across all traffic. Context propagation does not generate metrics or spans on its own; it only assists in transferring context used by other mechanisms.

## 2. Micrometer Metrics: Measuring and Aggregating

Metrics are measurements recorded over time. In Micrometer, application code creates meters and registers them in a MeterRegistry. The registry manages meters, receives updates, and transfers data to the target system via the corresponding implementation.

Common meter types include:

- **Counter** counts monotonically increasing events, such as orders created or failed processing attempts.
- **Gauge** observes a value at read time, such as items currently in a queue or active connections in use.
- **Timer** measures duration and how many times an operation is executed. Depending on registry configuration, timers also provide distributions or histograms for latency analysis.
- **DistributionSummary** records the distribution of values that are not necessarily durations, such as payload size or records in a batch.
- **LongTaskTimer** tracks tasks that may run for a long time and are still in progress.

A meter is typically identified by a name together with a set of tags. For example, a meter named **orders.process** with tag **result=success** is a different metric series from the same meter with tag **result=failure**. Designing names and tags is therefore part of designing operational data.

~~~java
Timer timer = Timer.builder("orders.process")
    .description("Order processing time")
    .tag("result", "success")
    .register(meterRegistry);

timer.record(() -> orderService.process(order));
~~~

The snippet above records the duration of each call to **process**. In a real application, the **result** label should reflect the actual outcome; if the operation can fail, record the failure branch separately or use Observation so handlers collect status consistently.

Metrics are suited for aggregated questions: whether traffic is rising or falling, whether latency exceeds thresholds, how error rates are changing, and whether queues are backing up. Metrics are typically stored as time series and queried by a monitoring system. They should not carry a new identifier per request or per user, because each new tag combination can create another time series.

### Cardinality Is a Design Constraint

Cardinality is the number of distinct tag value combinations for a meter. Tags such as **method=GET**, **result=success**, or **region=ap-southeast** usually have finite, easily controlled value sets. Tags such as **user.id**, **order.id**, request ID, URLs containing actual IDs, or custom error messages can produce very large numbers of values.

If every request generates a separate tag combination, the number of time series grows rapidly, increasing storage and query cost while making dashboards hard to read. Therefore:

- Use bounded values such as operation type, HTTP method, status, or outcome group.
- Use route templates such as **/orders/{id}** rather than paths containing actual IDs.
- Put individual execution identifiers into traces when detailed investigation is needed, rather than turning them into metric tags.
- Consider combined cardinality as well: several tags with small individual value sets can still create many combinations.

## 3. Micrometer Observation: Describing Operation Lifecycle

Observation is an instrumentation model centered on an operation that has a start, execution process, and end. An observation has a name, context, and lifecycle; the context can hold state, errors, and key-values describing the operation.

Applications usually create observations at operationally meaningful boundaries, for example:

- An HTTP request is received and handled.
- An HTTP client call or database query is executed.
- A background job starts and completes.
- A business step such as charging, reserving inventory, or confirming an order executes.

ObservationRegistry manages observations and registered ObservationHandlers. Handlers receive lifecycle events from an observation and translate them into the signal types they are responsible for. When configured appropriately, one observation can produce metrics via a metrics handler and spans via a tracing handler. If only one group of handlers is configured, the observation only produces the signals that group supports.

This is an important distinction: Observation describes the operation and provides an integration point; it is not a metrics store, not a tracing backend, and does not automatically ensure every method in the application is measured. Operations must be instrumented directly or through framework integrations.

~~~java
Observation.createNotStarted("inventory.reserve", observationRegistry)
    .lowCardinalityKeyValue("operation", "reserve")
    .highCardinalityKeyValue("order.id", orderId)
    .observe(() -> inventoryService.reserve(orderId));
~~~

This example creates an observation for the inventory reservation operation. **operation=reserve** has a small value set, so it fits low-cardinality key-values. **order.id** can have very many values, so it is placed in the high-cardinality group. Metrics handlers typically use low-cardinality values as tags; tracing handlers can use both groups as span attributes. Exact handling depends on the handlers and integration configuration.

Observation supports extension points to standardize instrumentation:

- **ObservationConvention** determines the standard name and key-values for an observation type. Conventions help multiple places in an application emit consistent data.
- **ObservationFilter** allows modifying the context after an observation is created, before handlers process it.
- **ObservationHandler** receives lifecycle events and creates corresponding signals, such as updating meters or creating spans.
- **ObservationRegistry** brings together configuration and handlers for the application to use observations.

Prefer Observation when an operation has operational significance and may need multiple signal types simultaneously. For a simple measurement serving only metrics, registering a Counter, Gauge, or Timer directly remains a sensible choice. You do not need to create an observation for every line of code; choose boundaries that are explainable operationally.

## 4. Micrometer Tracing: Tracking an Execution

Tracing answers questions about the path of a single execution. A trace consists of one or more spans. Each span represents an operation within the trace, with start and end times, name, attributes, status, and relationships with other spans. Parent-child relationships show how one operation calls or initiates another.

For example, a trace for an order placement request might include:

1. Span receiving the request at the HTTP server.
2. Span checking customer information.
3. Span querying inventory.
4. Span calling the payment service.
5. Span persisting the order result.

Total trace duration indicates observed end-to-end time; child spans help identify which component contributes most to latency. Trace ID links spans belonging to the same execution. Span ID identifies each individual span. Context is propagated across service boundaries so spans in downstream services can attach to the existing trace.

Micrometer Tracing provides an abstract API for tracing operations such as creating spans, getting the current span, managing scopes, and propagating trace context. Integration with a concrete tracing library is done through a bridge, such as a bridge for Brave or OpenTelemetry. The bridge connects Micrometer's API to the tracing implementation; the corresponding exporter or integration sends data to the trace backend.

Tracing and metrics complement each other:

- Metrics show the latency distribution of the entire group of requests over a time period.
- Traces show step-by-step details of an individual request selected for recording.
- Metrics are suited for continuous dashboards and alerting.
- Traces are suited for investigating a slow, failed, or anomalous request.

Tracing usually applies sampling to limit stored traces. Therefore, do not assume every request has a full trace. Span attributes can be more detailed than metric tags, yet size, sensitivity, and data policies still need control. Do not put secrets, tokens, credentials, or unnecessary personal data into spans or baggage.

## 5. Context Propagation: Preserving Context Across Execution Boundaries

Many Java libraries store the current context in ThreadLocal. This works conveniently when the entire operation runs on the same thread. However, modern applications frequently offload work to executors, thread pools, callbacks, or reactive pipelines. ThreadLocal does not automatically carry values from the originating thread to the next executing thread.

Micrometer Context Propagation provides mechanisms to capture, transfer, and restore registered context values. It bridges different context storage models, especially ThreadLocal and Reactor Context.

Main concepts include:

- **ThreadLocalAccessor** describes how to read, write, and clear a context value in ThreadLocal.
- **ContextRegistry** manages accessors so the library knows which context types can be transferred.
- **ContextSnapshot** represents a snapshot of context values at a point in time and can be used to restore them when running a task.
- **ContextSnapshotFactory** creates snapshots according to configured accessors and rules.

For example, when a request submits a task to an executor, the application can capture the current context and wrap the task with the snapshot. When the task runs, registered values are restored for the execution scope and cleaned up afterward. With Reactor, integration mechanisms can transfer values between Reactor Context and ThreadLocal at appropriate execution points.

Context Propagation does not generate traces, record meters, or decide observation contents. It merely ensures registered components continue seeing the right context when execution flow switches threads. Without registering an accessor or enabling the corresponding integration mechanism, an arbitrary value in ThreadLocal will not be transferred automatically.

When using context propagation, pay attention to three things. First, only transfer values truly needed by downstream work. Second, ensure values are restored within the proper scope and cleaned up after the task finishes to prevent leaks across requests sharing a thread. Third, test success, exception, and asynchronous execution cases, because context bugs often appear only when threads switch or when tasks reuse a thread pool.

## 6. How Components Connect in an Application

The conceptual flow below shows where each component participates. Business code can record meters directly or create observations. Observation handlers convert operations into metrics and/or spans. Context propagation helps preserve context as work crosses execution boundaries.

~~~mermaid
flowchart TD
    A["Application code and framework"] --> B["Micrometer Metrics API"]
    A --> C["Observation API"]
    B --> D["MeterRegistry"]
    D --> E["Metrics system"]
    C --> F["ObservationRegistry"]
    F --> G["ObservationHandler for metrics"]
    F --> H["ObservationHandler for tracing"]
    G --> D
    H --> I["Micrometer Tracing"]
    I --> J["Tracing bridge and exporter"]
    J --> K["Tracing system"]
    A -. "thread switch / reactive" .-> L["Context Propagation"]
    L -. "restore context" .-> A
~~~

The diagram also shows that the Metrics API and Observation API can coexist. An application can use meters directly for simple measurements and use observations for operations that need uniform handling by metrics or tracing. Using both should be deliberate to avoid measuring the same operation twice and creating meters with inconsistent names or meanings.

## 7. Integrating with Spring Boot

Spring Boot Actuator and Micrometer dependencies help applications enable instrumentation and export data with less manual configuration. Depending on classpath dependencies and configuration, Spring Boot can auto-configure MeterRegistry, ObservationRegistry, handlers, and instrumentation for common components such as HTTP servers, HTTP clients, or data access.

A typical setup needs to clarify the following parts:

1. **Actuator and registry**: add Actuator alongside the registry appropriate for the target metrics system. The registry determines data format and export mechanism.
2. **Observation**: use ObservationRegistry and corresponding handlers. For custom instrumentation, choose meaningful names, conventions, and key-values.
3. **Tracing**: add Micrometer Tracing, the corresponding bridge, and trace export configuration. Standardize trace context propagation across services.
4. **Context Propagation**: enable integration appropriate for executors or reactive stacks when work can switch threads.
5. **Endpoints and access control**: only enable necessary management endpoints. Actuator's metrics inspection endpoint serves diagnostics; a registry's export endpoint is a separate integration mechanism, depending on the backend.

During deployment, verify the actual auto-configuration of the Spring Boot version and dependencies in use. Having a library on the classpath does not mean every signal type is already exported to a backend. For instance, creating an observation does not guarantee spans appear without an appropriate tracing handler and bridge; having meters in a registry does not guarantee the backend receives data if the registry is not configured properly.

## 8. Testing and Interpreting Results

Instrumentation must be tested as part of application behavior. Tests should verify not only that the code runs, but also that emitted data has the right name, tags, status, and lifecycle.

- For metrics, use an in-memory registry like SimpleMeterRegistry to verify counters increment properly, timers record counts and durations, gauges observe the right data source, and tags hold expected values.
- For observations, verify observations are created, started, stopped, and record errors properly. Test conventions and filters if the application customizes them.
- For tracing, verify parent-child relationships, error status, required attributes, and trace context propagation across service boundaries.
- For context propagation, verify values appear in tasks running on another thread, are restored properly after exceptions, and do not leak to subsequent tasks on the same thread.

When reading dashboards, relate metrics to system behavior. A rapidly rising counter may reflect growing traffic, but can also indicate retries or repeated errors. A timer rising at high percentiles can show a subset of slow requests even while the average remains low. A gauge is only meaningful when you understand how the value is read and the observed object's lifecycle. When metrics point to an abnormal time window, traces can help locate the slow step if corresponding traces were sampled and retained.

Do not interpret a single metric in isolation from context. Cross-reference traffic, latency, error rate, resource utilization, and representative traces. Also distinguish application-side numbers from numbers aggregated by the registry or backend, because sampling, histogram buckets, units, and query windows can affect displayed results.

## 9. Module Scope Boundaries

The module focuses on instrumenting and observing Java applications with Micrometer:

- Designing and using Counter, Gauge, Timer, DistributionSummary, and appropriate meters.
- Organizing MeterRegistry, configuring registries, and exporting metrics to monitoring systems.
- Understanding Observation, lifecycle, context, conventions, filters, and handlers.
- Distinguishing metrics from tracing; creating and propagating span context across components.
- Preserving context across executors, thread pools, and reactive streams.
- Integrating with Spring Boot, controlling cardinality, and safeguarding observability data quality.
- Testing instrumentation and interpreting measurements to support operations.

Choosing, installing, and operating a concrete backend product can vary by environment. The module aims to help learners understand Micrometer's API contracts, data structures, and integration points so they can apply them with an appropriate backend. Product-specific query, dashboard, alerting, and storage details are addressed according to the target system.

When designing instrumentation, start from the operational question to answer, pick the appropriate signal, establish naming and labeling conventions, and verify data via tests and the backend. Metrics provide the aggregated picture, Observation provides a unified operation lifecycle, Tracing explains the path of each execution, and Context Propagation keeps context consistent as work moves across threads and execution models.
