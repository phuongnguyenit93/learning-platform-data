# MDC Correlation and How It Differs from Cross-Service Context Propagation

In Java/Spring Boot applications, MDC attaches metadata to individual log events so operators can find logs related to the same request or operation. OpenTelemetry Context and W3C Trace Context solve a different problem: preserving trace/span relationships as a request traverses multiple services. The two mechanisms work together, but they do not replace each other.

MDC is typically logging data bound to a local thread or execution context. It is not a network transport protocol. When service A calls service B, trace context must be injected into the request carrier, usually HTTP headers; service B extracts that context and creates a linked server span. Within each service, logging instrumentation can read the active span to populate the trace ID and span ID into the log event's MDC.

## 1. What Problem Does MDC Solve?

MDC (Mapped Diagnostic Context) is a key-value map that a logging framework attaches to log events. With SLF4J, applications interact through `org.slf4j.MDC`; Logback and some logging backends support reading these values in patterns or structured output.

For example, a log event may contain:

~~~text
timestamp=2026-12-05T16:30:12.230+07:00
level=INFO
service.name=orders-service
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=00f067aa0ba902b7
order.id=order-742
message=Order confirmation started
~~~

Fields such as `trace_id`, `span_id`, and `order.id` make it easy to locate related log events. When the log backend supports trace linking, operators can open the corresponding trace directly from a log record.

MDC does not create traces, establish parent-child relationships, or propagate metadata to other services. It only helps the logging system attach contextual data to log events where they are created.

## 2. What Do OpenTelemetry Context and W3C Trace Context Do?

OpenTelemetry Context is the mechanism that carries execution context inside an application, typically holding the current span and baggage. When a span is activated, code executing within that scope can retrieve the current span via `Span.current()`.

W3C Trace Context defines how trace identity is transmitted across process boundaries via HTTP headers, primarily:

- `traceparent`: carries the trace ID, parent span ID, and trace flags.
- `tracestate`: carries vendor-specific information in a standard format.

OpenTelemetry propagators read context from an inbound carrier and write context into an outbound carrier. For HTTP, the carrier is typically the request headers.

| Mechanism | Scope | Purpose |
|---|---|---|
| MDC | Logging within the current process/execution | Attach metadata to log events |
| OpenTelemetry Context | Execution within the process | Track the current span and baggage |
| W3C Trace Context | Across service/process boundaries | Propagate trace ID, parent span ID, and flags |
| Baggage | Across service boundaries if a propagator is configured | Propagate additional key-value context |
| Resource | Identifies the service/process emitting telemetry | Provide `service.name`, version, environment |

MDC usually holds a copy of IDs read from the current span. W3C Trace Context is the mechanism that maintains the trace relationship across services.

## 3. How Do MDC, Trace ID, and Span ID Relate?

Trace ID identifies a single trace spanning multiple services. Span ID identifies a specific operation within the trace. When a request flows from service A to service B:

- Trace ID remains unchanged across the entire trace.
- Span ID changes for each operation's current span.
- Service B creates a server span using the parent context extracted from the request.
- Logs inside the span's scope in service B can carry the same trace ID as service A and the span ID of service B's span.

~~~mermaid
flowchart LR
    A["Service A"] --> B["HTTP request + traceparent"]
    B --> C["Service B"]
    A --> D["Log A: trace_id=T, span_id=S1"]
    C --> E["Log B: trace_id=T, span_id=S2"]
    D --> F["Logs backend"]
    E --> F
    A --> G["Trace backend"]
    C --> G
~~~

In the example, the shared trace ID `T` connects logs from both services; span IDs `S1` and `S2` identify the respective operations. MDC merely holds the values so the log backend can query them. The relationship between span A and span B comes from the trace context propagated with the request.

Do not take an arbitrary request ID and place it into `trace_id`. A request ID can be useful as a business/correlation attribute, but it does not replace OpenTelemetry's Trace ID or Span ID.

## 4. Context Propagation Flow Between Two Services

A typical HTTP flow involves these steps:

1. Service A receives a request and instrumentation creates a SERVER span.
2. Code executes inside that span; the current OpenTelemetry Context holds the active span.
3. Service A calls service B; HTTP client instrumentation creates a CLIENT span.
4. The propagator injects the CLIENT span's trace context into HTTP headers.
5. Service B receives the request; HTTP server instrumentation extracts `traceparent` and creates a SERVER span with the appropriate parent.
6. Logging instrumentation in each service populates the active span's trace ID/span ID into MDC or structured log fields.
7. The log backend and trace backend can link data via trace ID/span ID.

~~~mermaid
sequenceDiagram
    participant A as Service A
    participant B as Service B
    participant L as Logs backend
    participant T as Trace backend
    A->>A: Start SERVER span
    A->>A: Start CLIENT span
    A->>B: HTTP + traceparent
    B->>B: Extract context
    B->>B: Start SERVER span
    A->>L: Log with trace_id and span_id
    B->>L: Log with same trace_id and local span_id
    A->>T: Export spans
    B->>T: Export spans
~~~

In applications with the OpenTelemetry Java Agent enabled and compatible instrumentation, span creation and HTTP context inject/extract are usually handled automatically for supported libraries. With a manually configured SDK or libraries not supported by the agent, the corresponding instrumentation/propagators must be configured explicitly.

## 5. `traceparent` Is Not an MDC Header

An HTTP request may carry headers such as:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
~~~

The structure of `traceparent` consists of version, trace ID, parent ID, and trace flags. The example above illustrates a trace marked as sampled.

MDC keys such as `trace_id` and `span_id` are not standard HTTP headers. There is no need to send separate MDC keys to establish trace relationships. Propagators inject `traceparent` and optionally `tracestate` per the standard; the receiving service constructs its span context from those headers.

If the system uses its own business correlation ID, it can be sent in a separate header defined by the API contract. Use a clear name like `x-request-id`, not a name that could be confused with `traceparent`.

## 6. Configuring Logback to Read MDC

In Spring Boot with Logback, a pattern can read MDC using `%X{key}`:

~~~yaml
logging:
  pattern:
    console: "%d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level [trace_id=%X{trace_id} span_id=%X{span_id}] [%thread] %logger{36} - %msg%n"
~~~

Or configure it in `logback-spring.xml`:

~~~xml
<configuration>
    <appender name="CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder>
            <pattern>%d{ISO8601} %-5level [trace_id=%X{trace_id} span_id=%X{span_id}] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
~~~

If the MDC does not contain the corresponding key, the pattern typically prints an empty value. This can happen in startup logs, standalone scheduled tasks, or code running outside a span scope.

The pattern only formats logs. It does not inject `traceparent`, create spans, or export logs over OTLP.

## 7. The Java Agent Can Automatically Populate Trace Fields into MDC

The OpenTelemetry Java Agent includes instrumentation for certain logging frameworks to populate information from the current span into MDC. Key names, supported frameworks, and enable/disable settings depend on the agent version and logging implementation.

With a compatible configuration, log patterns can read keys such as:

- `trace_id`
- `span_id`
- `trace_flags`

Verify the following:

- Whether the Java Agent version supports the logging framework and version in use.
- Whether MDC injection instrumentation is enabled under the current configuration.
- The exact key names produced by the instrumentation.
- Behavior when logs are emitted outside a span scope.
- Behavior in thread pools, callbacks, and reactive pipelines.

Do not add a manual MDC bridge if the Java Agent already injects trace fields into MDC. Two mechanisms writing to the same key can overwrite each other or make it hard to tell where values originate.

## 8. When Should You Manually Populate the Current Span into MDC?

If logging instrumentation is unsupported or the application uses a custom logging mechanism, you can manually populate trace ID/span ID from the current span into MDC within a short synchronous scope.

Illustrative example:

~~~java
static void runWithTraceMdc(Runnable action) {
    Map<String, String> previous = MDC.getCopyOfContextMap();
    SpanContext spanContext = Span.current().getSpanContext();

    try {
        if (spanContext.isValid()) {
            MDC.put("trace_id", spanContext.getTraceId());
            MDC.put("span_id", spanContext.getSpanId());
            MDC.put("trace_flags", spanContext.getTraceFlags().asHex());
        } else {
            MDC.remove("trace_id");
            MDC.remove("span_id");
            MDC.remove("trace_flags");
        }

        action.run();
    } finally {
        if (previous == null) {
            MDC.clear();
        } else {
            MDC.setContextMap(previous);
        }
    }
}
~~~

This code saves the prior MDC map before execution and restores it in `finally`, preventing trace fields from a previous request from leaking into the next task on the same thread. It is only suitable for synchronous execution on the same thread.

In production applications, prefer supported logging instrumentation. If bridging manually, clearly identify where the wrapper is called, avoid wrapping every logger call, and test with reused thread pools.

## 9. MDC Is Thread-Local; OpenTelemetry Context Has Its Own Propagation Mechanism

MDC is typically implemented using thread-local storage or the logging backend's context mechanism. When code switches to another thread, MDC values do not automatically follow.

OpenTelemetry Context also needs to be activated in the right scope when switching threads, and the OpenTelemetry API provides capture/wrap mechanisms to propagate context across task boundaries.

Example with an Executor:

~~~java
Context captured = Context.current();

executor.execute(
    captured.wrap(() -> {
        log.info("Background work started");
        performWork();
    })
);
~~~

The wrapper restores the OpenTelemetry Context while the task runs. If logging instrumentation reads trace fields from the current span, logs inside the task can correlate with the original trace.

This does not automatically propagate every custom MDC key such as `order.id` or `tenant.id`. If custom fields must follow the task, capture and restore MDC separately, and always restore the prior state in `finally`.

## 10. Spring `@Async` and `TaskDecorator`

Spring `@Async` can run methods on a thread pool. Without context propagation, logs inside async methods may miss the trace ID or carry the wrong context.

One way to configure the executor is to use a `TaskDecorator` to capture OpenTelemetry Context when the task is submitted:

~~~java
@Bean
TaskDecorator openTelemetryTaskDecorator() {
    return task -> Context.current().wrap(task);
}

@Bean(name = "applicationTaskExecutor")
ThreadPoolTaskExecutor applicationTaskExecutor(
        TaskDecorator openTelemetryTaskDecorator) {

    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(32);
    executor.setQueueCapacity(200);
    executor.setTaskDecorator(openTelemetryTaskDecorator);
    executor.setThreadNamePrefix("app-async-");
    return executor;
}
~~~

If the Java Agent or Spring instrumentation already propagates context for that executor, check before adding another decorator. Multiple layers of propagation acting on the same task can produce redundant configuration that is difficult to debug.

The `TaskDecorator` above propagates OpenTelemetry Context. Custom MDC values still require their own capture/restore policy if the logging framework or agent does not handle them automatically.

## 11. `CompletableFuture` and Callbacks

`CompletableFuture` can execute callbacks on a different thread. When a callback emits a log, the current span is available only if context was captured and activated properly.

Example:

~~~java
Context captured = Context.current();

return future.thenApplyAsync(
    captured.wrapFunction(result -> {
        log.info("Async result received");
        return transform(result);
    }),
    executor
);
~~~

This code wraps the callback with the Context captured at registration time. When using a custom executor, verify that the executor and callback chain do not lose context in subsequent stages.

Do not call `Context.current()` for the first time inside a callback and expect it to retrieve the original request's context. The callback may execute on an unrelated thread.

## 12. Reactor and Spring WebFlux

Reactor maintains its own `Context` for reactive subscribers. A pipeline can switch schedulers many times, so `ThreadLocal` MDC is not a reliable sole source of context.

With WebFlux:

- Use the Java Agent or instrumentation compatible with the Reactor/Spring versions.
- Verify trace context across `publishOn`, `subscribeOn`, `flatMap`, and error branches.
- Use a compatible context propagation mechanism when MDC is needed in logs.
- Do not hold `ThreadLocal` MDC open across an entire reactive pipeline.
- Do not manually copy MDC without cleaning up when signals terminate.
- Test logging across multiple schedulers and concurrent subscribers.

OpenTelemetry Context and Reactor Context can be bridged via instrumentation or context-propagation support. Specific configuration depends on Reactor, Micrometer Context Propagation, and OpenTelemetry instrumentation versions. Do not enable multiple propagation hooks simultaneously without understanding their ordering and scope.

## 13. Baggage Differs from MDC and Trace Context

Baggage is a set of key-value pairs that propagators can transmit between services if configured. It can carry information useful for cross-service processing, such as an approved tenant classification or business flow.

Distinguish between:

- Trace Context holds the trace ID, parent span ID, and trace flags.
- Baggage holds additional context key-value pairs.
- MDC holds metadata for local log events.
- Resource describes the service/process emitting telemetry.

Baggage does not automatically become a span attribute, metric label, or MDC key unless instrumentation or application code maps it. Avoid copying all baggage into MDC or attributes by default.

Do not put passwords, access tokens, emails, personal data, or secrets into baggage. Baggage can traverse multiple services and organizational boundaries; limit keys/values, enforce trust boundaries, and propagate only data that is genuinely required.

## 14. Resource and Service Identity Are Not MDC

Resource describes the telemetry source, for example:

- `service.name`: stable service name.
- `service.version`: release version.
- `service.instance.id`: instance identifier when disambiguation is needed.
- `deployment.environment.name`: deployment environment.

Resource is attached to telemetry at the SDK/provider level. MDC typically holds per-log-event data. You can include `service.name` in structured logs for backend search, but it should come from unified service identity configuration rather than being set manually in every method.

Do not use Pod ID as `service.name`. The service name should stay stable across replicas so logs and traces aggregate properly.

## 15. Correlating Logs and Traces Across Multiple Services

For logs across multiple services to link to the same trace:

1. Each service must create spans appropriate to its operations.
2. Outbound instrumentation must inject W3C Trace Context into requests.
3. Inbound instrumentation must extract context and create a linked server span.
4. Logging instrumentation must read the current span and populate trace ID/span ID into log events.
5. The log exporter or log collector must preserve correlation fields.
6. The logs backend and traces backend must use the same trace ID representation.

If service A's logs have a trace ID while service B's logs have a different trace ID, check propagation before checking MDC. MDC only reflects the active span within each service; it cannot repair a trace context lost at an HTTP boundary.

If the trace ID is identical but the span ID is the same across every log, logging instrumentation may be reading the wrong scope or code may be copying a static span ID. Span ID should reflect the active span at the moment the log is written.

## 16. Business Correlation IDs and Trace IDs

A system can have several kinds of identifiers:

| Identifier | Purpose | Scope |
|---|---|---|
| Trace ID | Identifies a distributed trace | Multiple services in one trace |
| Span ID | Identifies a single operation | One span |
| Request ID | Identifies a request per application/gateway contract | System-dependent |
| Order ID | Identifies a business entity | Order lifecycle |
| Session ID | Identifies a session | Session lifecycle |

Request ID can be recorded in MDC and sent via a custom header if needed. Trace ID is managed by OpenTelemetry propagators. Do not substitute one identifier type for another simply because both are strings.

If a gateway generates a request ID, downstream services can log it alongside the trace ID. This is helpful when inspecting logs at the gateway layer or in systems that do not support tracing.

## 17. Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Service A logs have trace ID, service B logs do not | `traceparent` not injected/extracted or instrumentation missing | Check HTTP client/server instrumentation and propagator |
| MDC has trace ID, but trace backend has no trace | MDC value set manually or spans not exported | Check current `SpanContext` and exporter |
| Async logs missing trace ID | OpenTelemetry Context not propagated to worker | Wrap tasks or configure `TaskDecorator` |
| Async logs carry previous request's ID | MDC not cleaned up on pooled thread | Capture/restore MDC in `finally` |
| Trace ID changes between services | Context propagation lost or new trace started unexpectedly | Inspect `traceparent` at every hop |
| Span ID does not match operation | MDC bridge reads stale value or wrong scope | Read `SpanContext` at log emission time |
| Baggage missing in target service | Propagator/configuration does not transmit baggage or key filtered | Check baggage propagator and allowlist |
| Log backend cannot open trace | Field name/format does not match backend schema | Standardize `trace_id`/`span_id` mapping |
| Metric cardinality spikes unexpectedly | Trace ID or request ID added to metric labels | Use exemplars or proper correlation; never create per-request labels |

## 18. Security and Trust Boundaries

MDC and baggage can contain data supplied by requests or other services. Treat externally received data as untrusted input.

- Do not log tokens, passwords, cookies, or secrets into MDC.
- Do not transmit sensitive personal data in baggage.
- Accept custom correlation headers only via an allowlist.
- Limit the length and allowed characters of request IDs.
- Do not use arbitrary header values as metric labels.
- Avoid logging full request headers.
- Consider trust boundaries when accepting `traceparent` from external clients.
- Configure sampling and propagation according to system policy.

Trace ID and Span ID are observability identifiers, not authentication credentials. Never use them to grant permissions or establish user identity.

## 19. Testing MDC and Distributed Context Propagation

Test the two mechanisms separately first, then test the end-to-end flow.

### Local MDC Testing

1. Create a span and activate its scope.
2. Emit a log inside the scope.
3. Verify the log contains the matching trace ID/span ID.
4. Close the scope and emit a log outside the span.
5. Confirm the log outside the span does not retain old IDs.
6. Run two concurrent tasks on a thread pool and verify MDC values do not mix.

### Cross-Service Propagation Testing

1. Send a request to service A.
2. Confirm service A creates a SERVER span.
3. Call service B through an instrumented HTTP client.
4. Verify the outbound request includes `traceparent`.
5. Confirm service B creates a SERVER span in the same trace.
6. Check that logs in A and B share the same trace ID while having span IDs matching each operation.
7. Send a request without `traceparent` and verify service B starts a new trace according to policy.
8. Test malformed headers and confirm the application handles them safely.
9. Verify baggage contains only permitted keys.
10. Verify the backend can open the trace from a log record.

Use an in-memory exporter or test backend to compare against actual `SpanContext` values. Do not merely assert that a log contains a 32-character string; match the trace ID against the exported trace.

## 20. Implementation Checklist

- [ ] Distinguish MDC, OpenTelemetry Context, W3C Trace Context, baggage, and Resource.
- [ ] Use MDC only to attach metadata to local log events.
- [ ] Source `trace_id` and `span_id` from the current `SpanContext`.
- [ ] Ensure Logback/Log4j2 patterns or JSON layouts include the right correlation fields.
- [ ] Verify Java Agent logging instrumentation for the version in use.
- [ ] Do not enable multiple MDC bridges simultaneously that overwrite each other.
- [ ] HTTP client injects and HTTP server extracts W3C Trace Context.
- [ ] Do not send an MDC map over HTTP as a replacement for `traceparent`.
- [ ] Test Executor, `@Async`, `CompletableFuture`, and Reactor propagation.
- [ ] Capture/restore and clean up custom MDC values.
- [ ] Allowlist and bound baggage, keeping sensitive data out of it.
- [ ] Keep Resource service identity consistent across services.
- [ ] Keep Request ID and Trace ID as two distinct identifiers.
- [ ] Do not use trace ID/request ID as high-cardinality metric labels.
- [ ] Include end-to-end tests from logs to the trace backend.

## 21. Conclusion

MDC and distributed context propagation serve two different layers. MDC attaches trace ID, span ID, and business metadata to log events for searching within a service. OpenTelemetry Context tracks the active span during execution; W3C Trace Context propagators inject/extract trace relationships across HTTP headers so services continue the same trace.

When integrating with Spring Boot, let the Java Agent or compatible instrumentation manage spans and HTTP propagation; logging instrumentation can populate IDs from the current span into MDC. With async executors and Reactor, propagate OpenTelemetry Context across execution boundaries and restore custom MDC values to avoid data leaks between requests. Do not treat MDC as a network protocol, do not replace Trace ID with request ID, and do not place sensitive data into baggage. Keeping these boundaries clear allows logs across services to correlate accurately with distributed traces while preserving the business metadata needed for diagnosis.