# Telemetry Data and Its Role in Understanding System Behavior

## Learning Objectives

After this lesson, learners can:

- Explain what telemetry is and why systems need to collect telemetry during operation.
- Distinguish traces, metrics, and logs by the questions each data type answers.
- Describe how signals are correlated using resource, trace context, and semantic conventions.
- Present the basic path of telemetry from a Java/Spring Boot application through the OpenTelemetry Collector to storage and query systems.
- Use observability data to form hypotheses, isolate root causes, and verify incidents.

## 1. What Is Telemetry?

Telemetry is data generated and emitted by a system to describe its own state and behavior. In a running application, telemetry can show which services an HTTP request passed through, how long each step took, whether error request counts are rising, or whether a database operation is experiencing abnormal latency.

Telemetry is collected while the program is running. It helps development and operations teams observe what happened in real-world environments, even when bugs only appear under a specific load, on a specific version, or in a chain of interactions across multiple services.

A useful distinction:

- **Monitoring** typically focuses on predefined metrics and conditions, such as alerting when the error rate exceeds a threshold.
- **Observability** is the ability to infer the internal state of a system from the data the system emits. When a new problem appears, operators can ask questions and follow evidence rather than only checking a preset list of alerts.
- **Telemetry** is an essential data input for building observability. Having telemetry does not automatically mean the system has good observability; the data must also have complete context, quality, linkability, and queryability.

For example, a checkout page responds slowly. A monitoring alert might indicate that p95 latency has increased. Telemetry helps investigate deeper: the trace of a specific request shows the payment service waiting on the inventory service; metrics show database query duration increasing; logs with the same trace ID record a timeout error. The three perspectives complement one another to explain what is happening.

## 2. The Three Main Signals: Traces, Metrics, and Logs

OpenTelemetry standardizes how to generate, process, and transmit three common observability signals: traces, metrics, and logs. Each type has its own structure and purpose.

### 2.1. Traces — The Journey of a Request

A trace describes the path of a request or an operation across one or more components. A trace consists of spans in a parent-child relationship. Each span represents a unit of work with a start time, an end time, and its own context.

For example, a user places an order via an API. The trace might have the following structure:

~~~text
Trace: POST /orders
|
+-- Span: gateway.handle
    |
    +-- Span: order-service.create
        |
        +-- Span: inventory-service.reserve
        |
        +-- Span: payment-service.authorize
            |
            +-- Span: database.insert-payment
~~~

Traces help answer:

- Which services and operations did the request pass through?
- Which step took the majority of the time?
- Where did the error originate and how did it propagate across services?
- Do two events in two different services belong to the same request?

A span typically contains an operation name, duration, status, attributes, events, and links when needed. The Trace ID identifies the entire trace; the Span ID identifies a single span within the trace. When services propagate trace context properly, spans can be assembled into a unified journey.

A trace is not a recording of every CPU instruction or every line of code executed. Span creation should be intentional: place boundaries around meaningful operations such as handling HTTP, calling a remote service, querying a database, or processing a background job.

### 2.2. Metrics — Trends and Magnitude

A metric is a numerical measurement recorded over time. Metrics are usually aggregated to recognize trends, compare load, and detect abnormal changes.

Common metric types:

| Type | Meaning | Example |
|---|---|---|
| Counter | Monotonically increasing value representing occurrence count or cumulative total | Total HTTP requests |
| Gauge | Value that can increase or decrease, representing state at a point in time | Number of open connections |
| Histogram | Distribution of measurements, suitable for duration or size | Request processing latency |

Metrics help answer:

- What is the current traffic volume and is it rising or falling?
- How is the error rate changing over time?
- Do p50, p95, or p99 latencies exceed service targets?
- How are resources such as memory, CPU, queues, or connections being utilized?

Metrics are suitable for tracking trends across a large set of events. For example, a latency histogram shows that the slowest 5% of requests are taking longer than before. However, aggregated metrics typically do not show which exact individual request was slow; traces can help find that request and the slow step.

When designing metrics, you must control the number of distinct attribute values (cardinality). Attributes with too many values, such as user ID, order ID, or URLs containing identifier codes, can create a huge number of time series, increasing storage and query costs. Prefer dimensions with bounded value sets that are useful for analysis, such as HTTP method, normalized route, status code, or dependent service name.

### 2.3. Logs — Events and Detailed Messages

A log is a record of an event occurring in a program. A record can contain a timestamp, severity level, body/content, logger name, and structured attributes.

Logs help answer:

- What event did the application record at the moment the issue occurred?
- Why was an operation rejected or why did it fail?
- Which business values or states are associated with the event?
- Is there an error message or stack trace that helps determine the root cause?

Logs can be very useful when details of a single event are needed, but fragmented, free-text-only logs are hard to aggregate or correlate. Structured logs with accurate timestamps and consistent attributes are much easier to query.

When possible, logs emitted while handling a request should carry the corresponding trace ID and span ID. This allows investigators to open a trace to view the whole journey or filter logs by trace ID to inspect the detailed events of that exact request.

### 2.4. Comparing and Coordinating the Signals

| Signal | Unit of Observation | Typical Questions | Strengths |
|---|---|---|---|
| Trace | A journey consisting of multiple spans | At which step did a specific request slow down? | Shows relationships and timing across services |
| Metric | Measurement aggregated over time | How frequently is the problem occurring? | Lightweight for tracking trends, alerting, and load |
| Log | An individual event | What was recorded at that moment? | Provides event content and details |

No single signal completely replaces the other two. Metrics usually detect the symptom; traces isolate the path and abnormal span; logs add details about the event. When all three share appropriate context, investigation becomes faster and evidence-based.

## 3. Context for Understanding Data: Resource, Scope, and Attributes

A number or a log is only meaningful when you know where it came from and what operation it describes. OpenTelemetry provides several concepts to attach context to telemetry.

### 3.1. Resource — The Entity Emitting Telemetry

Resource describes the entity producing the data, typically a service or a running process. Commonly used resource attributes include:

| Attribute | Meaning | Example |
|---|---|---|
| service.name | Logical service name | order-service |
| service.version | Running version | 2.3.1 |
| service.instance.id | Identifier of an instance | order-pod-7f9c |
| deployment.environment.name | Deployment environment | production |
| host.name | Host or node name | node-03 |

Resource helps distinguish telemetry across services, versions, environments, and instances. For example, when an error only appears after a deployment, you can filter by service.version to compare the new version with the previous one.

The service name should be stable and reflect the logical service. Do not assign a new value to service.name on each request or use a user ID as the service name. Information that varies per operation belongs on the appropriate span, log, or metric, not on the resource.

### 3.2. Instrumentation Scope — The Component Generating Data

Instrumentation scope indicates which library or instrumentation component produced the telemetry, usually consisting of an instrumentation name and version. It helps distinguish data produced by an HTTP library, a database access library, or internal instrumentation code.

Resource answers "which entity emitted the data?", whereas instrumentation scope answers "which instrumentation component generated the data?". These two concepts serve different purposes.

### 3.3. Attributes and Semantic Conventions

Attributes are key-value pairs attached to a span, metric, or log to add context. For example, a span for an HTTP request may contain method, normalized route, status code, and target service name.

Semantic conventions define attribute names and usage according to a shared standard. When multiple teams use the same attribute name for the same meaning, data can be queried and compared uniformly. If each service invents different names for the same concept, dashboards and aggregate queries become difficult to maintain.

Choose operationally meaningful attributes, keep data types consistent, and avoid putting sensitive data into telemetry. Do not record passwords, access tokens, secret keys, payment information, or unnecessary personal data. For HTTP paths, use route templates like /orders/{orderId} instead of URLs containing actual identifiers.

## 4. Correlating Telemetry Across Services via Context Propagation

In a distributed system, a request may travel from an API gateway to the order service, then call the inventory service and payment service. Each service can create its own spans. For spans to belong to the same trace, tracking context must be passed across process boundaries.

Context propagation is the mechanism for passing execution context between components. For tracing, context usually carries the trace ID, current span ID, and trace flags. W3C Trace Context defines common headers such as traceparent and tracestate so compatible systems can exchange context.

Simple flow:

1. Service A receives a request and creates a root span or continues an existing trace.
2. When A calls service B, instrumentation injects trace context into the call metadata, typically HTTP headers.
3. Service B reads the context and creates an appropriate child or continuation span.
4. When B calls service C, the context continues to be propagated.
5. The backend receives spans sharing the same trace ID and reconstructs the journey.

If one service drops the context, the trace can split into disconnected fragments. Spans may still be collected, but investigators struggle to determine how they relate. Therefore, both sending and receiving sides of context propagation must be verified, especially at gateways, HTTP clients, message brokers, and asynchronous tasks.

Baggage is optional contextual data that can be propagated alongside context, such as a grouping code for processing. Baggage can propagate across many services; only include data that is permitted to be shared and genuinely necessary. Do not transmit tokens, credentials, or sensitive personal data.

## 5. OpenTelemetry in Java/Spring Boot Applications

OpenTelemetry is an open-source set of standards and tools for generating, collecting, and exporting telemetry. OpenTelemetry is not a storage system or dashboard interface. It provides APIs, SDKs, instrumentation, and protocols to send data to appropriate observability systems.

Common components:

- **API** provides interfaces for applications or libraries to create spans, metrics, and logs.
- **SDK** executes collection, applies configuration, processes, and exports data. If an application only has the API without a properly configured SDK, data may not be exported.
- **Instrumentation** adds measurement. Auto-instrumentation can automatically generate telemetry for supported frameworks and libraries; manual instrumentation lets development teams create spans or metrics around custom business logic.
- **Exporter** transfers telemetry from the SDK to a destination, usually via OTLP.
- **OpenTelemetry Collector** receives telemetry, processes it according to configuration, and forwards it to one or more backends.

### 5.1. Getting Started with Spring Boot

With a Spring Boot application, you can use the Java agent to automatically instrument supported components such as HTTP servers, HTTP clients, and certain data-access libraries. This provides baseline traces without manually writing spans for every library call.

Illustrative configuration when running the application:

~~~bash
export OTEL_SERVICE_NAME=order-service
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_RESOURCE_ATTRIBUTES=service.version=2.3.1,deployment.environment.name=staging
export JAVA_TOOL_OPTIONS="-javaagent:/otel/opentelemetry-javaagent.jar"
~~~

These variables illustrate key settings: service name, OTLP receiver endpoint, protocol, resource attributes, and Java agent location. The agent path, endpoint, protocol, and TLS configuration must match the actual deployment environment. In production, authentication and transport encryption must be configured according to infrastructure standards; do not use unencrypted test-environment connection modes.

Auto-instrumentation reveals technical operations such as receiving an HTTP request or making an HTTP client call. However, it does not always understand business meaning. You can add manual instrumentation for an important step, such as validating an order or calculating shipping fees.

### 5.2. Creating a Span for a Business Operation

The following Java snippet illustrates creating a span around an operation. The example assumes the OpenTelemetry SDK is already configured and the application has an appropriate Tracer:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderService {
    private final Tracer tracer;

    public OrderService(Tracer tracer) {
        this.tracer = tracer;
    }

    public void validateOrder(String orderId) {
        Span span = tracer.spanBuilder("order.validate").startSpan();

        try (Scope scope = span.makeCurrent()) {
            // Only add identifiers if data policy permits.
            span.setAttribute("order.validation.type", "standard");
            validateBusinessRules(orderId);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void validateBusinessRules(String orderId) {
        // Perform business validation.
    }
}
~~~

startSpan() starts timing; makeCurrent() places the span into the current context so nested operations can continue the trace; recordException() records the exception; setStatus() marks the span as failed; end() finishes the span. The try-with-resources block closes the scope to restore the previous context, even when an exception occurs.

In real code, manage the Tracer via configuration or dependency injection and use stable span names. Do not put high-cardinality data or sensitive data into attributes without a clear need and policy approval. For operations already covered by auto-instrumentation, only add a business span when it provides useful new boundaries or context.

## 6. Routing Telemetry Through the OpenTelemetry Collector

The Collector is an intermediary component that can run as an agent near the application or as a shared gateway. It decouples the application from backend details and centralizes receiving, processing, routing, and exporting telemetry.

A Collector pipeline typically consists of:

1. **Receiver** receives data from applications or other systems, such as OTLP over gRPC or HTTP.
2. **Processor** processes data, such as batching, memory limiting, filtering, or sampling according to configuration.
3. **Exporter** sends data to a backend or a downstream destination.
4. **Pipeline** connects receivers, processors, and exporters for each signal type.

Flow diagram:

~~~text
Spring Boot application
  |  traces / metrics / logs
  |  OTLP
  v
OpenTelemetry Collector
  |  receive -> process -> export
  +-----------------------> Trace backend
  +-----------------------> Metrics backend
  +-----------------------> Log backend
~~~

Minimal illustrative configuration to inspect the Collector in a learning environment:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

This configuration receives all three signals over OTLP, batches them, and writes information to the debug output for inspection. It serves to illustrate data flow; a real system needs backend-appropriate exporters, resource limits, filtering policies, network security, authentication, and data retention configuration. Receiver, processor, and exporter names and capabilities depend on the deployed Collector distribution.

The Collector can apply several centralized policies. For example, the batch processor reduces the overhead of sending many small records; the memory limiter helps control memory pressure; filters can drop unnecessary data; sampling can reduce stored trace volume. These policies must be designed carefully so they do not drop data needed for investigation or distort metric interpretation.

## 7. Sampling, Data Quality, and Cost

A high-traffic system can generate a very large volume of spans. Sampling is the technique of selecting a subset of traces to collect or store in order to balance investigative capability, storage cost, and processing load.

Two common approaches:

- **Head sampling** decides whether to sample when the trace starts, based on information available at that moment. This approach is simple and controls data volume early, but does not yet know the final outcome of the trace.
- **Tail sampling** decides after observing the spans of the trace, and can prioritize error traces or slow traces. This approach requires buffering and processing traces in the Collector, thus demanding appropriate resources and configuration.

Sampling can lose evidence if the sampling rate is too low or the policy fails to keep rare but important cases. You need to consider traffic volume, investigative goals, compliance requirements, and costs. Metrics are normally used to observe overall trends; you should not infer an exact error rate solely from sampled trace counts without understanding the sampling policy.

Telemetry quality also depends on:

- **Completeness:** whether critical boundaries are instrumented and whether context is propagated across calls.
- **Consistency:** whether service names, routes, attributes, and semantic conventions are uniform across teams.
- **Accuracy:** whether system clocks, timestamps, measurement units, and error statuses are reliable.
- **Safety:** whether sensitive data is being unintentionally collected or transmitted.
- **Resilience:** whether the application and Collector can handle a slow, disconnected, or overloaded backend.

Telemetry also incurs CPU, memory, network, and storage costs. Adding too many spans, debug-level logs, or high-cardinality metrics can increase costs and impact the application. Measure the impact, set reasonable detail levels, and review actual data after deployment.

## 8. Using Telemetry to Investigate an Incident

Suppose users report that creating an order is slow. An investigation workflow can proceed as follows:

1. **Determine scope:** check traffic, error rate, and latency histogram metrics for the order creation endpoint. Determine when it started and whether the issue affects all requests or only a subset.
2. **Select a representative trace:** open a slow trace from the problematic time window. Inspect individual span durations and parent-child relationships.
3. **Isolate the abnormal step:** if the span calling the inventory service accounts for most of the time, compare other traces to see if they show the same pattern.
4. **Read correlated logs:** filter logs by trace ID or span ID to find timeouts, retries, connection errors, or additional context.
5. **Cross-check context:** inspect resources such as service version, deployment environment, and instance to see whether the issue is concentrated on one version or node.
6. **Verify hypotheses:** compare dependent service metrics, check deployment changes, and reproduce under controlled conditions.
7. **Evaluate after remediation:** continue monitoring metrics and traces to confirm latency has returned to expected levels and no new errors occur.

Do not conclude the root cause from a single span or a single log line. A long span may be caused by a slow target service, queuing, retries, network issues, or resource wait time. Cross-check multiple signals and consider context before making system changes.

## 9. Common Telemetry Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Setting different service.name values across instances of the same service | Hard to group and compare data | Use a stable logical service name; put instance identifiers in a separate attribute |
| Not propagating trace context across HTTP or message brokers | Fragmented traces | Check instrumentation and context inject/extract mechanisms at each boundary |
| Creating spans for every small function | Noisy traces, hard to read, and resource-intensive | Focus on operationally or business-meaningful boundaries |
| Using unique IDs as metric labels | Cardinality and cost grow sharply | Only use dimensions with bounded value sets; use traces or logs for per-entity investigation |
| Writing unstructured logs or missing trace ID | Hard to query and link with traces | Use structured logging and include context in logs when appropriate |
| Sending tokens or personal data into attributes | Data exposure risk | Apply allowlists, filtering, and data checks before exporting |
| Checking only the application while ignoring the Collector | Dropped data, bottlenecks, or export errors go undetected | Monitor Collector health and verify data reaches the backend |
| Inappropriate sampling | Missing critical traces or excessive costs | Choose policies based on operational goals and test the impact |

## 10. Principles for Designing Useful Telemetry

When instrumenting a Java/Spring Boot service, start from the operational questions that need answering. Choose metrics to track traffic, errors, latency, and resources; choose spans around HTTP boundaries, data access, service calls, and critical business logic; use logs to record events that need explanation.

Next, standardize resource and semantic conventions so data across services can be compared. Ensure trace context is propagated across synchronous and asynchronous boundaries. Configure OTLP and the Collector to establish a clear path from the application to the backend while monitoring export errors and resource consumption.

Finally, test telemetry just like testing a system feature: send a sample request, verify the trace has complete spans, metrics have sensible units and labels, logs can be correlated, and the Collector receives and exports data successfully. Test error cases, timeouts, and high load as well. Observability data is only useful when operators can trust it and use it to answer real questions.

## Conclusion

Telemetry provides evidence of system behavior during operation. Traces describe the journey, metrics show quantitative trends, and logs record detailed events. Resource, instrumentation scope, semantic conventions, and context propagation create the context to correlate signals across services. In Java/Spring Boot applications, OpenTelemetry standardizes instrumentation and data export; the Collector ingests, processes, and routes telemetry to backends. Good design balances investigative capability, data quality, security, and cost.
