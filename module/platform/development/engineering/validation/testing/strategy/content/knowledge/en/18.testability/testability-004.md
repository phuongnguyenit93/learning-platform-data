# Adding Logs, Metrics, and Correlation IDs for Diagnostics

A system can behave properly in a development environment yet become difficult to test and debug when running in integration or production if it leaves insufficient diagnostic trails. Users see only a generic error message; logs do not indicate which session a request belonged to; services use different transaction names; dashboards show only CPU and memory; operations cannot tell which components a request traversed. In such situations, reproducing bugs and finding root causes relies heavily on guesswork.

Diagnosability must be designed alongside functionality. **Logs** record meaningful events, **metrics** show trends and activity levels, and **correlation IDs and traces** link processing steps of the same request across multiple components. When these signals are standardized and propagated properly, teams can answer what the system did, when it happened, how many requests were affected, and where the failure occurred.

Within the `VALIDATION_TESTING_STRATEGY` module, adding diagnostic signals also enables tests to verify behavior in realistic environments. A test can check not only the returned response, but also confirm that the transaction was recorded, metrics were updated, and correlation context was preserved across services or asynchronous tasks.

## 1. Diagnosability and Testability

Diagnosability is the degree to which a system provides sufficiently reliable information for developers, testers, and operators to understand the state and causes of behavior. An easily diagnosable system typically has:

- Events recorded in a structured and meaningful format.
- Metrics reflecting service health and critical journeys.
- Identifiers linking requests, jobs, messages, and traces.
- Context propagated across synchronous and asynchronous boundaries.
- Evidence that can be searched, filtered, aggregated, and traced.
- Policies protecting sensitive data and controlling storage costs.

Diagnosability supports testability in several ways:

1. Testers can verify the system performed required actions, even when those actions run in background services.
2. When a test fails, logs and traces help pinpoint the failing step without reading through scattered, disconnected logs.
3. Metrics indicate whether a failure affects an isolated case or occurs broadly.
4. Correlation IDs allow joining evidence across API gateways, business services, databases, message brokers, and providers.
5. Resilience tests can verify the system records failures, retries, or completes processing according to policy.

Diagnosability should not be equated with logging as much as possible. Excessive duplicate information, lack of structure, or sensitive data increases cost and makes vital signals harder to find.

## 2. Three Primary Signal Groups

| Signal | Question Answered | Common Information Units | Usage |
|---|---|---|---|
| Log | What happened during a specific event? | Event record with timestamp, severity level, and data fields | Investigating a single request, error, or state change |
| Metrics | How is the system behaving over time? | Counter, gauge, histogram, timer | Dashboards, alerts, SLI/SLO, and trend detection |
| Trace | Which components did an operation traverse and where did time go? | Trace, span, parent/child relationship | Finding bottlenecks and errors across services |

Correlation IDs are not an independent signal group. They are metadata that links logs, appropriately labeled metrics, and traces to the same request or workflow.

### 2.1. Logs

A log is a record of an event that occurred. A useful log should state:

- Event timestamp.
- Emitting service or component.
- Severity level.
- Clear event name or message.
- Context such as request ID, correlation ID, trace ID, or appropriate business keys.
- Outcome, state, or failure reason.

For example, a message like "Something went wrong" is very hard to investigate. An event `payment.authorization.failed` with fields `order_id`, `payment_attempt`, `failure_category`, `service`, `trace_id`, and `correlation_id` provides far more insight without logging the entire payment payload.

### 2.2. Metrics

Metrics are measurements collected over time. They are typically aggregated and used to track system health:

- Counts of successful and failed requests.
- Request processing duration.
- Number of pending or active jobs.
- Retry rates.
- Number of active connections in use.
- CPU, memory, or storage utilization.

Metrics help identify trends and scope of impact. A log can show that one request timed out; a timeout-rate metric reveals whether the issue is rising across the entire service.

### 2.3. Traces and Spans

A trace describes the execution journey of an operation across multiple components. A trace consists of spans; each span represents a unit of work such as handling an HTTP request, calling a payment service, querying a database, or processing a message.

A span typically contains:

- Operation name.
- Start timestamp and duration.
- Trace ID and Span ID.
- Parent/child relationships or links to other spans.
- Attributes describing the component, operation type, and outcome.
- Events or error details as needed.

Traces help identify slow steps, failure origins, or missing handoffs. A trace can link to multiple logs via trace ID and span ID.

## 3. Designing Structured Logs

### 3.1. Use a Consistent Structure

Structured logs store data in discrete fields instead of concatenating everything into free-form text. JSON is commonly used because it can be parsed, filtered, and aggregated automatically.

Example event:

~~~json
{
  "timestamp": "2026-11-16T07:30:15.482Z",
  "level": "ERROR",
  "service": "order-service",
  "event": "payment.authorization.failed",
  "environment": "staging",
  "service_version": "2.8.1",
  "request_id": "req-7f31",
  "correlation_id": "checkout-4a92",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "order_id": "order-8451",
  "failure_category": "PROVIDER_TIMEOUT",
  "retryable": true
}
~~~

This is illustrative data. In real systems, formats and field names should be standardized across services. Fields with unknown values should be handled consistently: omitted, recorded as null, or given a dedicated status per the chosen schema.

### 3.2. Choose Important Fields

A shared log schema might include:

| Field | Purpose |
|---|---|
| timestamp | Sort events chronologically; prefer standardized time with time zone |
| level | Classify severity such as DEBUG, INFO, WARN, ERROR |
| service | Identify the emitting service |
| environment | Distinguish development, test, staging, and production |
| service_version | Link events to the running version |
| event | Stable, searchable event name |
| request_id | Identify a single request within one processing boundary |
| correlation_id | Link multiple operations belonging to the same workflow |
| trace_id / span_id | Link logs with distributed traces |
| operation | Business or technical operation name |
| outcome | Result such as success, rejected, timeout, or failed |
| duration_ms | Duration when analyzing an operation |
| error_code | Stable error code aligned with error taxonomy |

Not every log needs every field. Define a common minimum schema and allow extra event-specific fields. Field names should stay consistent across applications, collection platforms, and dashboards.

### 3.3. Use Stable Event Names

Event names should describe what happened, for example:

- order.created
- inventory.reservation.rejected
- payment.authorization.started
- payment.authorization.succeeded
- payment.authorization.failed
- notification.delivery.retried

Avoid embedding dynamic values into event names, such as concatenating order IDs or error messages into the name. Dynamic values belong in separate fields for consistent searching and aggregation.

### 3.4. Choose Log Levels

| Level | Purpose | Examples |
|---|---|---|
| TRACE | Very deep detail, usually enabled selectively | Tracking internal steps in an algorithm |
| DEBUG | Information supporting development and investigation | Non-sensitive configuration values, processing branches |
| INFO | Meaningful normal operational events | Order created, job completed |
| WARN | Abnormal situation that can continue or was handled | Retry due to transient error |
| ERROR | Failed operation requiring investigation or handling | Unable to complete payment |

Log levels should reflect the severity and meaning of the event, not solely the exception type. A valid business decline might be INFO or WARN depending on policy; not every rejection is an ERROR.

### 3.5. Avoid Duplicate and Excessive Logging

An error may be logged at multiple layers: client, gateway, service, and global exception handler. If every layer logs the same stack trace, one failure generates duplicate records and obscures the root cause.

Designate where full error details are logged; other layers can emit brief handoff or outcome events. Logs should focus on state transitions, integration boundaries, key decisions, and meaningful failures.

## 4. Designing Actionable Metrics

### 4.1. Basic Metric Types

| Type | Meaning | Examples |
|---|---|---|
| Counter | Monotonically increasing value, counts events | Total requests, total errors, total retries |
| Gauge | Value that can increase or decrease | Pending jobs, open connections |
| Histogram | Value distribution across buckets | Response latency, payload size |
| Timer | Measures duration and usually includes execution count | Payment processing duration |

Choose the metric type based on the question to answer. Counters fit rates; gauges fit instantaneous state; histograms or timers support distribution and percentile analysis.

### 4.2. The RED Method

For request-serving services, the three RED metrics can be used:

- **Rate:** rate of incoming or processed requests.
- **Errors:** count or rate of failed requests.
- **Duration:** request processing time.

RED helps track service health quickly. When error rates spike, filter by endpoint, error type, or version to narrow down the scope.

### 4.3. The USE Method

For resources or infrastructure components, USE can be used:

- **Utilization:** level of resource usage.
- **Saturation:** degree of queuing or demand exceeding capacity.
- **Errors:** resource or component errors.

For example, with a connection pool: active connections reflect utilization; requests waiting for a connection reflect saturation; failures to acquire a connection reflect errors.

### 4.4. Naming and Units

Metric names should clearly reflect quantity and unit, for example:

- http.server.request.duration in seconds.
- http.server.request.count or request counter matching platform conventions.
- payment.retry.count.
- queue.consumer.lag.
- database.connection.active.

Exact names depend on the metrics system and organizational conventions. Never mix seconds and milliseconds in the same metric; never change a metric's meaning while keeping the same name.

### 4.5. Choose Labels with Controlled Cardinality

Labels slice metrics by service, route, method, status, or operation type. However, each label combination can create a distinct time series. Putting `user_id`, `order_id`, email, or request ID into labels causes series count to explode, consuming memory and overloading the metrics backend.

Typically appropriate labels:

- service
- environment
- http_method
- normalized route
- status_class
- operation
- failure_category with a bounded set of values

Labels to avoid in most cases:

- Unique user or order IDs.
- Full URLs containing dynamic path parameters.
- Emails, phone numbers, or tokens.
- Free-form error messages.
- Arbitrary user-supplied input.

Unique identifiers belong in logs or traces for looking up a specific execution, not as labels on aggregated metrics.

## 5. Correlation Identifiers: Request ID, Correlation ID, and Trace ID

These identifiers are often used interchangeably yet serve distinct purposes.

| Identifier | Typical Scope | Purpose |
|---|---|---|
| Request ID | One request at a boundary or single service | Look up logs for a specific request |
| Correlation ID | A business workflow or transaction possibly spanning multiple requests | Link operations sharing one goal |
| Trace ID | One distributed trace | Link spans of a cross-service execution |
| Span ID | One unit of work within a trace | Identify a specific step and parent/child links |
| Business ID | Business entity such as order ID or payment ID | Link long-lived business data |

A checkout journey may generate multiple requests and messages. Each request has its own request ID; the overall workflow uses one correlation ID; each trace has a trace ID; each span has a span ID; the order has an order ID. These identifiers complement one another.

Do not assume correlation ID is always identical to trace ID. A long business workflow can span multiple traces due to delays, retries, or asynchronous jobs. A correlation ID can link those traces if business policies and context require it.

### 5.1. Generating or Accepting Identifiers

At system entry points:

1. If a request arrives from a trusted system with a valid correlation ID, continue using it per contract.
2. Otherwise, generate a new sufficiently unique identifier.
3. Validate format, length, and characters before logging or propagating.
4. Do not treat arbitrary client-supplied values as high-trust data.
5. Place the identifier into the log context and response if allowed by the API contract.

Never log an unbounded header directly. Unvalidated input can be exploited for log injection, bloat storage, or disrupt queries.

### 5.2. Propagating Identifiers Over HTTP

When one service calls another, propagate correlation context per a shared contract. A dedicated header can carry correlation ID alongside W3C Trace Context (`traceparent` and `tracestate` if applicable) for distributed tracing.

Do not manually forge or alter `traceparent` arbitrarily when instrumentation libraries are in use. OpenTelemetry libraries or compatible agents automatically inject/extract trace context. If propagating manually, follow the standard and preserve proper trace/span relationships.

### 5.3. Propagating Identifiers Through Message Queues

For asynchronous processing, place correlation context in message headers/metadata or an envelope matching an agreed schema. Consumers read the context and attach it to logs and traces for the processing task.

For instance, Order Service publishes an `OrderCreated` message; Inventory Service and Notification Service process it later. Consumers should preserve the correlation ID or business ID so operations can locate the entire event chain for the same order.

### 5.4. Propagating Context Across Thread Pools and Background Tasks

In multithreaded applications, thread-local context such as MDC may not automatically transfer across threads. Without handling, background task logs can lose the correlation ID or accidentally inherit leftover context from an earlier task.

Use the framework's context propagation mechanism or pass context explicitly. When a task finishes, restore or clear the context to prevent leakage between requests.

## 6. Distributed Tracing and Relationships Between Steps

### 6.1. Organizing Traces

A trace may look like:

~~~mermaid
flowchart TD
    A["API Gateway<br/>Span: receive checkout"]
    B["Order Service<br/>Span: create order"]
    C["Inventory Service<br/>Span: reserve inventory"]
    D["Payment Service<br/>Span: request payment"]
    E["Payment Provider<br/>Span: external response"]
    F["Notification Worker<br/>Span: send confirmation"]
    A --> B
    B --> C
    B --> D --> E
    B --> F
~~~

The diagram illustrates processing relationships. In practice, branches may run concurrently and background workers may start after messages are published.

### 6.2. Choosing Span Names and Attributes

Span names should describe stable operations such as `POST /orders`, `inventory.reserve`, or `payment.authorize`. Avoid embedding unique IDs in span names.

Attributes may include:

- Service name and service version.
- Normalized operation or route.
- Dependency type such as database, HTTP client, or message broker.
- Outcome or error category.
- Business keys permitted by policy.

Do not add tokens, passwords, card details, or sensitive content to span attributes. Traces may be stored and shared more broadly than application logs, so apply the same data-protection policies.

### 6.3. Span Events and Errors

Span events record occurrences during a span's lifetime, such as a retry starting or a callback arriving. When an operation fails, record the error category and appropriate span status. Do not simply mark an error without classification, yet do not attach full sensitive payloads to exceptions or events.

### 6.4. Sampling

Sampling limits the number of stored traces to control cost. Full traces can be retained in test environments, while appropriate sampling applies in production. With purely random sampling, rare errors might lack traces.

For error investigation, consider tail-based sampling or policies prioritizing error traces, unusually slow latencies, and critical journeys if supported by the platform. Even so, sampling should not be assumed to guarantee every request has a trace.

## 7. Java Example: Attaching Correlation Context to Logs

With SLF4J and MDC, an application can place correlation fields into context so the logging backend outputs them with every record. Simple example:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

public final class RequestHandler {
    private static final Logger log =
        LoggerFactory.getLogger(RequestHandler.class);

    public Response handle(Request request, String correlationId) {
        MDC.put("correlation_id", correlationId);
        try {
            log.info("checkout.started");
            Response response = process(request);
            log.info("checkout.completed");
            return response;
        } catch (RuntimeException ex) {
            log.error("checkout.failed", ex);
            throw ex;
        } finally {
            MDC.remove("correlation_id");
        }
    }

    private Response process(Request request) {
        // Business processing
        return new Response();
    }
}
~~~

This snippet illustrates setting and clearing context on the same execution thread. In real web applications, set correlation context in a filter/interceptor at request boundaries so it applies consistently across handlers. Ensure cleanup runs on every path, including when exceptions occur.

When using thread pools or async tasks, MDC does not propagate safely across all configurations automatically. Use appropriate context propagation mechanisms and test the case where two consecutive requests execute on the same worker thread.

## 8. Java Example: Measuring Duration and Execution Counts

With Micrometer, counters and timers can track operations:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

public final class PaymentMetrics {
    private final Counter authorizationFailures;
    private final Timer authorizationDuration;

    public PaymentMetrics(MeterRegistry registry) {
        this.authorizationFailures = Counter.builder(
                "payment.authorization.failures")
            .description("Number of failed authorization requests")
            .register(registry);

        this.authorizationDuration = Timer.builder(
                "payment.authorization.duration")
            .description("Authorization processing duration")
            .register(registry);
    }

    public void recordFailure() {
        authorizationFailures.increment();
    }

    public void recordDuration(long durationNanos) {
        authorizationDuration.record(durationNanos, TimeUnit.NANOSECONDS);
    }
}
~~~

The example separates instrumentation from business logic. In production code, prefer wrapping operations directly with timer utilities to avoid inaccurate manual timing. Tags with bounded value sets such as `provider`, `outcome`, or `environment` can be added; never add `order_id` or `customer_id` as tags because cardinality can grow unchecked.

## 9. Example: Creating Spans with OpenTelemetry

The OpenTelemetry API creates spans around an operation. The code below illustrates the principle; tracer initialization and exporter configuration depend on the application:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class PaymentService {
    private final Tracer tracer;

    public PaymentService(Tracer tracer) {
        this.tracer = tracer;
    }

    public PaymentResult authorize(PaymentRequest request) {
        Span span = tracer.spanBuilder("payment.authorize").startSpan();
        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("payment.provider", request.provider());
            PaymentResult result = callProvider(request);
            span.setAttribute("payment.outcome", result.outcome());
            return result;
        } catch (RuntimeException ex) {
            span.recordException(ex);
            span.setStatus(StatusCode.ERROR);
            throw ex;
        } finally {
            span.end();
        }
    }

    private PaymentResult callProvider(PaymentRequest request) {
        // Call provider adapter
        return PaymentResult.pending();
    }
}
~~~

`Scope` makes the current span visible to subsequent instrumented operations during execution. In real applications, favor automatic instrumentation for HTTP servers/clients, databases, and frameworks where appropriate; create manual spans only for business operations that automatic instrumentation cannot sufficiently describe.

## 10. Data Protection and Signal Reliability

Logs, metrics, and traces can leak information or incur heavy costs if poorly designed.

### 10.1. Do Not Log Sensitive Data

Never log directly:

- Passwords, access tokens, refresh tokens, or API keys.
- Payment card numbers, security codes, or authentication credentials.
- Unnecessary personal data such as emails, phone numbers, or full addresses.
- Payloads containing secrets or customer data.
- Secrets in URLs, headers, or exception messages.

When linking to a business entity is needed, prefer approved internal identifiers or pseudonymized values. Apply masking at the source and enforce access controls on the collection platform; do not rely merely on dashboard users not expanding a field.

### 10.2. Preventing Log Injection

User-supplied values can contain newlines, control characters, or content masquerading as log fields. Use a logging framework with safe encoding, enforce length limits, and sanitize inputs. Do not concatenate untrusted input in ways that can forge fake log records.

### 10.3. Managing Retention and Access Control

Define retention periods for logs, metrics, and traces based on investigation needs, data policies, and cost. Restrict access by role, audit access where needed, and purge expired data systematically.

### 10.4. The System Must Continue Processing When Telemetry Fails

If a log exporter or telemetry backend is temporarily unavailable, the application should not fail entire business workflows merely because a diagnostic record failed to ship, unless explicitly required by a compliance control. Configure buffers, timeouts, retries, and resource caps so telemetry does not cause stalls or unbounded latency.

### 10.5. Time Synchronization

Timestamps from multiple hosts require clocks synchronized closely enough to order events. Use standardized timestamps with time zones, typically UTC, and monitor clock skew. Traces establish parent/child links, yet skewed clocks still complicate duration and sequence analysis.

## 11. Testing Diagnostic Signals

Do not deploy instrumentation and assume it works. Test content, context propagation, and behavior when telemetry is unavailable.

### 11.1. Testing Logs

- Verify critical events are logged at the right level.
- Verify event names and required fields are present.
- Verify correlation IDs and trace IDs are attached accurately.
- Verify errors carry taxonomy codes and stack traces where appropriate.
- Verify secrets and sensitive data do not appear.
- Avoid assertions coupled to full log wording unless wording is a public contract.

Assert on structured fields rather than comparing full raw log lines. This reduces test fragility when teams refine wording.

### 11.2. Testing Metrics

- Verify counters increment when corresponding events occur.
- Verify timers record durations for operations.
- Verify successes and errors are classified accurately.
- Verify tags use only bounded value sets.
- Verify metrics are not double-counted due to retries or duplicate recording.
- Verify consistent naming and units.

In unit tests, an in-memory registry like `SimpleMeterRegistry` can read metric values without connecting to a real backend.

### 11.3. Testing Correlation and Traces

- A request traversing multiple services retains the correlation ID per contract.
- Spans belonging to the same trace share the same trace ID.
- Child spans link accurately to parent spans.
- Message consumers receive context injected into messages.
- Asynchronous tasks neither drop context nor inherit context from another request.
- Traces record error status and required attributes when operations fail.

With OpenTelemetry, an in-memory exporter can verify spans and required attributes in tests. Avoid requiring every internal implementation detail to appear in traces unless specifically targeted.

### 11.4. Testing Telemetry Platform Failures

Simulate temporary collector or backend unavailability, full buffers, or exporter timeouts. Verify the application follows chosen policy, avoids hanging requests indefinitely, does not leak resources, and recovers cleanly.

## 12. End-to-End Example: Diagnosing a Checkout Journey

Suppose a customer places an order and pays via an external provider. The journey traverses API Gateway, Order Service, Inventory Service, Payment Service, and Notification Worker.

### 12.1. Attaching Context at Entry

API Gateway receives the checkout request. If no valid correlation ID is present, the gateway generates a new ID; simultaneously, trace instrumentation creates or continues trace context. Identifiers are placed into request context and responses per contract.

### 12.2. Logging at Business Boundaries

Order Service logs `order.created` with order ID and correlation ID. Inventory Service logs `inventory.reservation.succeeded` or `inventory.reservation.rejected`. Payment Service logs `payment.authorization.started` and the final outcome based on provider state.

Services do not need to log entire payloads. Log business keys, outcomes, error categories, and fields needed for investigation.

### 12.3. Measuring Metrics

Teams track:

- Checkout rate.
- Checkout failure rate.
- Processing latency p50, p95, and p99.
- Payment timeout rate.
- Retry counts.
- Notification Worker queue lag.

If payment timeouts spike, dashboards show scope and timing. Teams can pivot to traces to locate the slow provider or API call.

### 12.4. Tracing a Specific Transaction

When a customer reports order `order-8451` is stuck, investigators search logs by order ID or correlation ID. From matching records, they grab the trace ID to open the trace and see:

1. API Gateway received the request.
2. Order Service created the order.
3. Inventory Service reserved inventory successfully.
4. Payment Service called the provider and timed out.
5. Worker retried per policy.
6. A success callback arrived afterward and updated the status.

If steps used separate unlinked IDs without propagating context, linking them to one workflow would be hard. If logs merely recorded "payment failed", investigators could not distinguish a timeout before the provider received the request from a timeout after the transaction was already processed.

### 12.5. Verifying via Tests

An integration test can trigger checkout with a simulated timeout from the provider, followed by a success callback. The test verifies order status, payment record count, key event logs, timeout/retry metrics, and correlation context on messages. The test need not depend on log prose; it verifies the agreed schema and diagnostic attributes.

## 13. Process for Adding Diagnosability

### Step 1: Choose Journey and Investigation Questions

Pick a high-risk or error-prone journey. Write down the questions that must be answered during an incident: where did the request go, which step failed, how long did it take, how many transactions were affected, and were retries attempted?

### Step 2: Identify Boundaries and Identifiers

List participating APIs, services, messages, jobs, and providers. Define request ID, correlation ID, trace ID, business ID, and how each propagates across every boundary.

### Step 3: Standardize Log and Metric Schemas

Select event names, required fields, log levels, metric names, units, and allowed labels. Document which fields may contain sensitive data and how they are stripped.

### Step 4: Instrument Key Points

Add logs at request entry, business decisions, state transitions, dependency calls, retries, and completion. Add metrics for rate, errors, duration, queues, and saturation. Create spans for cross-service or significant operations.

### Step 5: Propagate Context End-to-End

Verify propagation across HTTP, message brokers, thread pools, and schedulers. Ensure context is restored or cleared promptly with no cross-request leakage.

### Step 6: Test and Observe

Run success, error, timeout, retry, duplicate callback, and async scenarios. Inspect logs, metrics, traces, and access controls in a representative environment.

### Step 7: Build Dashboards and Alerts

Design dashboards around operational questions and set alerts on SLOs or meaningful thresholds. Avoid paging on every isolated error that requires no action; alerts need clear owners, investigation paths, and runbooks.

### Step 8: Review with Changes

When adding services, changing protocols, or altering journeys, update schemas, propagation, and telemetry tests. Diagnosability is part of system design and must be maintained alongside source code.

## 14. Common Pitfalls

- **Logging only free-form messages:** hard to filter and aggregate due to inconsistent names and formats.
- **Missing shared identifiers:** logs across services cannot be stitched into one journey.
- **Using one ID for every purpose:** request, correlation, trace, and business IDs have distinct scopes.
- **Putting unique IDs in metric labels:** creates high cardinality and overloads the metrics backend.
- **Logging excessive data:** increases storage cost and risks exposing sensitive information.
- **Failing to clear MDC or context:** subsequent requests inherit a prior request's ID when threads are reused.
- **Dropping context across messages:** traces break during asynchronous processing.
- **Measuring averages only:** hides tail latency and slow request cohorts.
- **Not logging final outcomes:** logging only starts without success, failure, or duration.
- **Overusing ERROR:** expected business declines generate noisy alerts.
- **Relying solely on sampling:** traces for rare bugs may be dropped.
- **Letting telemetry disrupt business flows:** broken exporters can cause stalls if timeouts and buffers are unbounded.
- **Not testing instrumentation:** field names, context, or metrics can be wrong while functional tests still pass.

## 15. Checklist for Logs, Metrics, and Correlation

- [ ] Every service records its name, version, and environment consistently.
- [ ] Logs include timestamp, level, event name, and required fields.
- [ ] Event names are stable and free of dynamic values.
- [ ] Log levels accurately reflect event significance.
- [ ] Error logs contain classification codes and investigation details.
- [ ] Request ID, correlation ID, and trace context are clearly distinguished.
- [ ] Incoming identifiers are validated and length-bounded.
- [ ] Context propagates across HTTP, messages, and background tasks.
- [ ] MDC or equivalent context is cleaned up after processing.
- [ ] Metrics have suitable types, names, units, and labels.
- [ ] Unique IDs and personal data are never used as metric labels.
- [ ] Dashboards track rate, errors, duration, and key resources.
- [ ] Traces represent span hierarchies and critical dependency calls.
- [ ] Sampling and retention fit investigation needs and cost budgets.
- [ ] Secrets and sensitive data are stripped or masked at the source.
- [ ] Telemetry backend failures do not stall or break business workflows outside policy.
- [ ] Tests verify log schemas, metrics, and context propagation.

## 16. Relationship Between Diagnostic Signals and Test Quality

~~~mermaid
flowchart TD
    A["Request or business event"]
    B["Context: request ID, correlation ID, trace context"]
    C["Services and processing tasks"]
    D["Structured logs"]
    E["Metrics"]
    F["Traces and spans"]
    G["Log search, dashboards, and trace views"]
    H["Root-cause investigation and impact assessment"]
    I["Improve tests, instrumentation, and behavior"]
    A --> B --> C
    C --> D
    C --> E
    C --> F
    D --> G
    E --> G
    F --> G
    G --> H --> I
~~~

Logs explain specific events, metrics show trends and scope of impact, and correlation IDs together with traces connect processing steps into an investigable story. When signals are standardized, data-protected, and routinely tested, systems become easier to understand in both testing and operations. That enables teams to reproduce bugs faster, pinpoint problematic boundaries accurately, and improve product quality based on evidence.
