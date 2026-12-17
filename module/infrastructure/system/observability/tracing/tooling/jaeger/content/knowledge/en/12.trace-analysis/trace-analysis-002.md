# Viewing Span Attributes, Events, Error Status, and Resource Information

When opening a trace in Jaeger, each span shows where an operation took place, during which time interval, and what the outcome was. To understand why a request was slow or failed, you need to read four groups of data properly: **Attributes** describing the operation, **Span Events** recording point-in-time occurrences, **Status** indicating the span outcome, and **Resource** identifying the service or process that produced the span.

Jaeger v2 uses the OpenTelemetry trace data model and displays OpenTelemetry terminology in its UI. This matters when reading older documentation: Attributes were previously called Tags, Span Events were called Span Logs, and Resource was called Process in legacy Jaeger formats. The concepts correspond to one another, but the names differ. [Jaeger v2 — Terminology](https://www.jaegertracing.io/docs/2.23/architecture/terminology/).

This lesson explains how to read those four data groups, identify useful signals when investigating errors and latency, add attributes/events using the OpenTelemetry Java API, and inspect the results in the Jaeger UI. The scope covers Jaeger v2 as the backend receiving traces via OTLP, storing them, and serving queries; analysis quality depends on instrumentation and the data emitted by the application.

## 1. Data Structure of a Span

A span represents a unit of work with a start and end time, such as handling an HTTP request, querying a database, sending a message, or computing a business step. Multiple spans can be nested in parent-child relationships to form a trace.

An OpenTelemetry span has the following main components:

| Component | Meaning | Question during analysis |
|---|---|---|
| Name | Operation name | What work is the span describing? |
| Span Context | TraceId, SpanId, trace flags, and trace state | Which trace does the span belong to, and what is the sampling decision? |
| Parent | Parent span if present | Where was the operation called from? |
| Kind | Span role such as SERVER, CLIENT, INTERNAL, PRODUCER, or CONSUMER | Is this inbound, outbound, or internal processing? |
| Start/End time | Start and end timestamps | How long did the operation last? |
| Attributes | Key/value pairs describing the operation | What characteristics do the request, dependency, or outcome have? |
| Events | Timestamped occurrences | What happened while the span was running? |
| Links | References to other spans | Are there causal relationships outside the parent-child model? |
| Status | Unset, Ok, or Error | Was the operation marked as failed? |
| Resource | Entity producing telemetry | Which service, instance, pod, or host did the span come from? |

A span can be visualized as follows:

~~~text
Trace
  |
  +-- Span: POST /orders/{orderId}
        Context:
          trace_id = ...
          span_id  = ...
          parent   = ...
        Resource:
          service.name = checkout-api
          service.version = 2.4.1
          k8s.namespace.name = commerce
        Attributes:
          http.request.method = POST
          http.route = /orders/{orderId}
          http.response.status_code = 503
        Events:
          order.validation.started
          exception
        Status:
          ERROR
~~~

These data groups complement each other. Attributes describe the operation, events mark a point in time, status indicates the outcome, and Resource identifies the source emitting the span. Do not cram all information into a single group. [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/).

## 2. Attributes: Properties Describing the Operation

Attributes are key/value pairs attached to a span. They describe characteristics of the operation and help operators filter, search, group, or compare spans.

For example, an HTTP handling span might have:

~~~text
http.request.method = "POST"
http.route = "/orders/{orderId}"
http.response.status_code = 503
server.address = "orders.internal"
server.port = 8080
error.type = "java.net.SocketTimeoutException"
~~~

A database span might have attributes describing the database system, operation, and connection target. A business span might have attributes such as order type, payment method, or processing group, provided those values are permitted to be collected.

### 2.1. Choosing Meaningful Attributes

A useful attribute typically answers at least one investigation question:

- Which HTTP method and route did the request use?
- Which dependency did the service call?
- What type of database operation was it?
- What was the protocol outcome?
- Which exception type caused the operation to fail?
- In which environment or version did the request run?

Prefer OpenTelemetry Semantic Conventions when corresponding conventions exist. Conventions standardize attribute names so multiple languages, frameworks, and backends share the same meaning. For example, HTTP instrumentation should use standardized HTTP attributes rather than inventing inconsistent custom keys. [OpenTelemetry — Trace semantic conventions](https://opentelemetry.io/docs/specs/semconv/general/trace/).

| Category | Example attributes | Purpose |
|---|---|---|
| HTTP | http.request.method, http.route, http.response.status_code | Identify request type and HTTP outcome |
| Network | server.address, server.port, network.protocol.name | Identify destination or protocol |
| Database | db.system.name, db.operation.name | Analyze database dependencies |
| Error | error.type | Categorize operation errors |
| Application | order.type, payment.method | Analyze business flows |
| Runtime/SDK | telemetry.sdk.language, telemetry.sdk.name, telemetry.sdk.version | Identify telemetry-generating tooling |

Exact attribute names depend on the Semantic Conventions version and instrumentation type. When upgrading the OpenTelemetry SDK or instrumentation libraries, check migration notes because older keys may be replaced or deprecated.

### 2.2. Attributes Describe the Whole Operation; Events Mark Points in Time

Use an attribute when data describes the span as a whole, such as route, HTTP method, database type, or payment type. Use an event when you need to know something happened at a specific timestamp, such as starting a retry, receiving a callback, or completing a validation step.

Examples:

| Information | Recommended | Reason |
|---|---|---|
| HTTP method is POST | Span attribute | Describes the operation |
| Route is /orders/{orderId} | Span attribute | Describes the request |
| Second retry attempt started | Span event | A point-in-time occurrence during the span |
| Payment result received | Span event | Has its own timestamp |
| Payment provider type | Span attribute | Describes the operation |
| Exception occurred | Exception event and Error status when appropriate | Has a timestamp and failure outcome |

If a value changes multiple times during a span, do not repeatedly overwrite an attribute expecting to recover history. Use an event for each meaningful change.

### 2.3. Cardinality and Attribute Size

Attributes make traces easier to investigate, but too many unique values increase storage costs and make querying hard to control.

Examples to consider carefully:

- order.id has a nearly unique value for every request.
- user.id can create very high cardinality.
- Full URLs may contain variable query strings.
- SQL statements may contain literals or sensitive data.
- Request or response bodies can be very large.

Prefer attributes with stable categorical values such as http.route, db.system.name, error.type, or payment.method. If correlation IDs or order IDs are needed to investigate a specific case, evaluate backend retention, indexing, and data protection policies before collecting them broadly.

Do not use span names to hold variable IDs. For example, use **GET /orders/{orderId}** instead of a new span name for every order. Attributes can hold an ID if truly needed and allowed, whereas span names should represent a stable class of operations.

### 2.4. Do Not Put Sensitive Data in Spans

Traces may be accessed by multiple operations teams and retained in storage for a long time. Avoid recording:

- Passwords, access tokens, API keys, session cookies, or private keys.
- Payment card numbers and authentication credentials.
- Request/response bodies containing personal data.
- SQL containing literals with user information.
- Stack traces or exception messages containing sensitive data if uncontrolled.

Use an attribute allowlist instead of capturing all headers or payloads. If a reference identifier is needed, prefer a pseudonymized ID or one that does not reveal identity.

## 3. Span Events: Occurrences During a Span

A Span Event is a timestamped annotation attached to a span. It represents a meaningful event occurring at a point in time during the operation, rather than describing the entire operation.

For example, an order processing span might record:

~~~text
Span: checkout.process
  22:10:01.120  order.validation.started
  22:10:01.145  payment.authorization.started
  22:10:01.390  payment.authorization.completed
  22:10:01.410  order.persisted
~~~

Each event has a name, a timestamp, and optional attributes of its own. Events help answer "what happened while the span was running?" without needing to create a child span for every small checkpoint.

### 3.1. When Should You Use an Event?

Use an event when an occurrence has its own timestamp and does not need a new span with a duration:

- A retry attempt begins.
- A business state changes.
- An important callback is received.
- An exception is raised during the operation.
- A validation step completes.
- A message is acknowledged or moved to a dead-letter queue.

Use a child span when work has its own start/end times or is a sub-operation worth analyzing independently, such as calling a payment gateway, running a SQL query, or calling another service.

Use an attribute when the information describes the operation in general and does not need its own timestamp. Do not emit an event for every log line or every loop iteration; too many events make traces bloated and hard to read.

### 3.2. Adding Events with the OpenTelemetry Java API

Example of adding events to the current span:

~~~java
span.addEvent("payment.authorization.started");

span.addEvent(
    "payment.authorization.completed",
    Attributes.of(
        AttributeKey.stringKey("payment.provider"), "example-pay",
        AttributeKey.stringKey("payment.result"), "accepted"
    )
);
~~~

The second event has its timestamp recorded by the SDK at the moment `addEvent` is called. Event attributes describe only that occurrence; they do not automatically become span attributes.

If you need to pass a custom timestamp, the OpenTelemetry API provides an overload accepting a timestamp. Only use an external timestamp when the source system has a reliable event time and time units are converted accurately.

### 3.3. Exception Events

An unhandled exception when a span ends that causes the operation to fail should be recorded according to exception semantic conventions. The event is named **exception**; common attributes include:

- exception.type: the exception type.
- exception.message: the error message.
- exception.stacktrace: the stack trace if permitted and useful.

The OpenTelemetry Java API provides **span.recordException(exception)** to record an exception event in a standardized way. When the operation genuinely fails, also set the span status to ERROR. Not every caught and successfully handled exception should mark the span as Error; decide based on the outcome of the operation the span represents. [OpenTelemetry — Exceptions](https://opentelemetry.io/docs/specs/otel/trace/exceptions/).

An exception event can contain a long stack trace or sensitive information. Limit data, control access, and avoid re-recording the same exception at every layer if doing so only creates duplicate entries with no added value.

## 4. Status: Outcome of the Operation

OpenTelemetry defines three span status values:

| Status | Meaning | How to read |
|---|---|---|
| Unset | Default state, no explicit status set | Do not automatically treat as an error |
| Ok | Operation explicitly marked as successful | Explicit success determination |
| Error | Operation failed | Check exception, error.type, and related events |

A new span normally has status Unset. You do not need to set OK for every successful operation; Unset is the default and is usually sufficient when there is no error. OK is useful when the application wants to assert an explicit success outcome. Error is used when the operation fails according to that operation's semantics. [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/).

### 4.1. Status Differs from HTTP Response Code

The HTTP response code is an attribute describing the protocol outcome. Span status is the conclusion about the operation the span represents. The two are related, not identical.

For example:

- An HTTP server span returning 503 usually indicates the request-handling operation failed and can be marked Error.
- An HTTP client span receiving 404 might be an error or a normal business outcome depending on operation semantics.
- A search endpoint returning an empty list with 200 can be a normal completion.
- A client-canceled request may require specific interpretation depending on instrumentation and context.

Do not apply a blanket rule that "every 4xx code is Error" across all span types. Follow HTTP Semantic Conventions and the meaning of the operation. The attribute http.response.status_code tells you the protocol code; Error status expresses the span's failure conclusion.

### 4.2. Setting Error Status in Java

Example of recording an error when calling a dependency:

~~~java
Span span = tracer.spanBuilder("payment.authorize").startSpan();

try (Scope scope = span.makeCurrent()) {
    authorizePayment();
} catch (PaymentException exception) {
    span.recordException(exception);
    span.setAttribute("error.type", exception.getClass().getName());
    span.setStatus(StatusCode.ERROR, "Payment authorization failed");
    throw exception;
} finally {
    span.end();
}
~~~

In this example, the exception event stores error details, error.type aids categorization, and status ERROR marks the operation as failed. Do not write exception contents into the status description if it could contain tokens, personal data, or disallowed internal details.

If an exception is handled and the operation still completes successfully per the method contract, do not automatically mark the span Error just because an exception was caught. Conversely, if an error falls back but the business outcome still fails requirements, determine status from the operation's meaning rather than solely whether the code threw an exception.

### 4.3. Status Message and error.type

Status can include a description when the Error code is set. error.type is a Semantic Conventions attribute useful for grouping errors by kind. exception.type describes the specific exception class inside an exception event.

Do not overload a single field for all error information. For example:

| Field | Illustrative value | Purpose |
|---|---|---|
| Status | ERROR | Operation failed |
| Status description | Payment authorization failed | Summary of failure outcome |
| error.type | timeout | Error categorization per operation convention |
| exception.type | java.net.SocketTimeoutException | Exception type |
| exception.message | Read timed out | Detailed message; check for sensitive data |

The name and value of error.type should follow the applicable convention if one exists; avoid inventing multiple inconsistent formats for the same error kind.

## 5. Resource: Information About the Entity Creating the Span

Resource describes the entity emitting telemetry. Multiple spans from the same service instance can share one Resource. Resource is usually configured on the SDK/provider or enriched by the Collector, rather than attaching service attributes repeatedly to every span.

Commonly useful Resource attributes:

| Attribute | Meaning | Example |
|---|---|---|
| service.name | Stable service name | checkout-api |
| service.version | Application version | 2.4.1 |
| service.instance.id | Instance identifier | checkout-api-7f8d9c |
| service.namespace | Logical service group or namespace | commerce |
| deployment.environment.name | Deployment environment | production |
| k8s.namespace.name | Kubernetes namespace | commerce |
| k8s.pod.name | Pod name | checkout-api-7f8d9c-x2m4p |
| host.name | Host name | node-03 |
| telemetry.sdk.language | SDK language | java |
| telemetry.sdk.name | SDK name | opentelemetry |
| telemetry.sdk.version | SDK version | version in use |

Resource identifies which service or instance created the span. Span attributes describe characteristics of that service's specific operation. Do not duplicate service.name as a span attribute on every span if it is already present in Resource.

### 5.1. Configuring Resource for a Java Application

Resource can be set via OpenTelemetry environment variables:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.version=2.4.1,service.namespace=commerce,deployment.environment.name=production
~~~

In Kubernetes, Resource can be enriched with pod and namespace metadata via an OpenTelemetry SDK resource detector or the Collector's Kubernetes Attributes Processor. Exact configuration depends on the deployment pattern and components in use.

Keep service.name stable across replicas so Jaeger groups the service properly. Use service.instance.id or k8s.pod.name to distinguish instances. Do not set service.name to the pod name, because when pods rotate, the UI will treat each pod as a separate service.

### 5.2. Resource Differs from Baggage

Resource describes the entity producing telemetry; Baggage is metadata propagated across services via distributed context. For example:

- service.name belongs in Resource.
- service.version belongs in Resource.
- tenant.tier can be Baggage if it needs to propagate across services and is permitted.
- http.route belongs in span attributes.
- payment.authorization.started is a span event.

Do not put service-identifying attributes into Baggage as a substitute for Resource. Baggage can originate from a remote caller; Resource must accurately reflect the service instance emitting the span.

### 5.3. Process in Legacy Jaeger Documentation

When reading legacy Jaeger docs or JSON, you may see a Process section containing serviceName and tags. In the OpenTelemetry model, the corresponding concept is Resource. Jaeger v2 uses OpenTelemetry names in the UI; legacy APIs/storage may still use Process or Tags in certain schemas. [Jaeger v2 — Terminology](https://www.jaegertracing.io/docs/2.23/architecture/terminology/).

## 6. Viewing Data in the Jaeger v2 UI

The Jaeger Query Extension provides the Jaeger UI to search traces and inspect spans. Once the application exports OTLP successfully and storage has persisted the data, open the UI and follow this sequence:

1. Select the service to investigate.
2. Select an operation if you need to narrow the scope.
3. Set the time range covering when the request occurred.
4. Use duration or relevant attributes to filter traces.
5. Open a matching trace and select the span to analyze.
6. Expand the span details section to view Attributes, Events, Status, and Resource.
7. Cross-check the span against its parent, children, and related services in the same trace.

Exact labels and layout may vary by UI version, but Jaeger v2 uses OpenTelemetry terminology for trace data. Do not confuse OpenTelemetry Events with standalone application logs; they are timestamped occurrences attached to the span. [Jaeger v2 — Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/).

### 6.1. Reading Attributes

When opening span details, review attributes by group:

- HTTP method, route, and response status.
- Dependencies such as server.address, server.port, or database operation.
- error.type if the span failed.
- Business attributes needed to classify the operation.
- Resource attributes identifying service, version, namespace, and instance.

Look for attributes directly relevant to your investigation hypothesis. If a database call span took a long time, focus on database operation and dependency; if a request returned an error, check response code, error.type, and exception events. You do not need to read every attribute in order if it does not serve the question being investigated.

### 6.2. Reading Events Along the Timeline

Events help pinpoint milestones within an operation. Compare event timestamps with the span's start/end time:

- An event right at the start of the span may mark an initialization step.
- An event in the middle of the span may indicate a retry or waiting on a dependency.
- An event near the end of the span may record an outcome or exception.
- An event occurring later than expected may point to an elongated processing step.

If a span has multiple events with the same name, inspect each event's attributes to distinguish attempts, states, or dependencies. Do not infer the duration of a sub-operation solely from two events if there is no child span or complete timestamps.

### 6.3. Reading Status and Relationship to Child Spans

If a span has Status ERROR, check the exception event and error.type first. Then inspect child spans to determine whether the error originated in the current service or a downstream dependency.

A parent span can have Error because a child operation failed, but not every child Error forces the parent to be Error. This depends on whether the parent operation handled the error and fulfilled its contract. For example, a service might retry a failed database call and then complete the request successfully; the trace will show one failed child span and one successful retry child span, while the parent span may still succeed.

### 6.4. Reading Resource to Identify the Origin

When multiple replicas handle requests, Resource helps distinguish which service instance emitted a span. Compare service.name, service.version, service.instance.id, namespace, and pod name to determine:

- Is only one application version failing, or are all replicas affected?
- Are errors concentrated on a specific pod or node?
- Was the trace generated in staging or production?
- Did two spans with the same name actually come from the same service instance?

If service.name is unstable, Jaeger may display multiple separate services for the same application. If Resource lacks instance metadata, it becomes difficult to isolate a misbehaving replica.

## 7. Example: Analyzing a Failed Payment Request

Suppose a POST request to checkout-api returns 503. In Jaeger, the trace has the following spans:

~~~text
checkout-api: POST /orders/{orderId}          SERVER   ERROR
  checkout-api: order.validate                INTERNAL OK
  checkout-api: payment.authorize             INTERNAL ERROR
    payment-gateway: POST /authorize          CLIENT   ERROR
  checkout-api: order.persist                 INTERNAL UNSET
~~~

When opening the `payment.authorize` span, we observe:

**Resource**

~~~text
service.name = checkout-api
service.version = 2.4.1
deployment.environment.name = production
k8s.namespace.name = commerce
k8s.pod.name = checkout-api-7f8d9c-x2m4p
~~~

**Attributes**

~~~text
payment.provider = example-pay
payment.method = card
server.address = payment-gateway.internal
error.type = timeout
~~~

**Events**

~~~text
payment.authorization.started
exception
~~~

**Status**

~~~text
ERROR
description = Payment authorization timed out
~~~

From this data, an investigation path emerges:

1. The request was handled by checkout-api version 2.4.1 in a specific pod.
2. Validation completed, so the error did not originate in order validation.
3. The `payment.authorize` span failed while calling the payment gateway.
4. `error.type` and the exception event point to a timeout.
5. The payment gateway CLIENT span helps identify wait duration and target endpoint.
6. If the error only occurs on one pod, check the node, network, or instance-specific configuration.

This is an illustrative example. Actual values depend on instrumentation and Resource detectors; do not fabricate attributes or status just to make traces resemble an example.

## 8. Adding Attributes, Events, and Status in Java

The following example illustrates how to instrument a business operation. In real applications, use automatic instrumentation for HTTP server/client and only create custom spans for logic requiring separate analysis.

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderService {

    private final Tracer tracer;

    public OrderService(Tracer tracer) {
        this.tracer = tracer;
    }

    public void authorizeOrder(String orderType) {
        Span span = tracer.spanBuilder("order.payment.authorize")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.type", orderType);
            span.setAttribute("payment.provider", "example-pay");

            span.addEvent("payment.authorization.started");

            authorizeWithProvider();

            span.addEvent(
                    "payment.authorization.completed",
                    Attributes.of(
                            AttributeKey.stringKey("payment.result"),
                            "accepted"
                    )
            );
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setAttribute(
                    "error.type",
                    exception.getClass().getName()
            );
            span.setStatus(
                    StatusCode.ERROR,
                    "Payment authorization failed"
            );
            throw exception;
        } finally {
            span.end();
        }
    }

    private void authorizeWithProvider() {
        // Call the corresponding payment provider or service.
    }
}
~~~

Key points in the example:

- The span name is a stable operation name without an order ID.
- SpanKind is chosen according to the operation's role. If this is an outbound network call, client instrumentation should create a separate CLIENT span.
- order.type and payment.provider are span attributes.
- Two events mark the start and completion of authorization.
- The exception is recorded, error.type is set, and status transitions to ERROR.
- Scope is closed via try-with-resources; the span is ended in `finally`.

Do not create a custom span wrapping an operation that is already auto-instrumented if it only produces two duplicate spans without increasing analytical value. If there is a CLIENT child span from HTTP instrumentation, an INTERNAL business span can wrap it to represent a higher-level business step.

## 9. Reading Resource and Configuring the SDK in Java

With the OpenTelemetry SDK, Resource is normally configured during SDK initialization or via autoconfiguration. There is no need to add service.name to individual spans.

Example environment configuration for the application:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.version=2.4.1,service.namespace=commerce,deployment.environment.name=production
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger.observability.svc.cluster.local:4318
~~~

When running in Kubernetes, pod name can be added via the Downward API or the Collector's Kubernetes Attributes Processor. For example:

~~~yaml
env:
  - name: OTEL_SERVICE_NAME
    value: checkout-api
  - name: OTEL_RESOURCE_ATTRIBUTES
    value: service.version=2.4.1,deployment.environment.name=production
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
~~~

For POD_NAME and POD_NAMESPACE to appear in Resource, you must configure a Resource detector or appropriate mapping mechanism. Merely declaring environment variables does not automatically turn them into Resource attributes.

If the Collector enriches Kubernetes metadata, grant the minimum required RBAC permissions to read pod metadata and verify that the processor only attaches metadata to the correct source pod. Avoid accidentally attaching the Collector pod's metadata onto application spans.

## 10. Diagnosing Missing or Confusing Span Data

| Symptom | Possible cause | What to check |
|---|---|---|
| Expected attribute missing | Instrumentation did not record it, SDK had no value, or Collector processor filtered it | Check code, instrumentation, and traces pipeline |
| Attribute has wrong value | Key overwritten or Resource/Span attribute confused | Check origin and enrichment processors |
| Exception event does not appear | Exception was handled, instrumentation did not record, or events hit limits | Check exception path and span limits |
| Span failed but Status is Unset | Code only logged the exception without setting span status | Check instrumentation and error handling |
| Status is Error without exception event | Non-exception failure or event not recorded | Check operation semantics and event policy |
| Resource shows wrong service | Unstable service.name or configuration overridden | Check SDK Resource and environment variables |
| Each pod appears as a separate service | service.name set to pod name | Use a stable service.name; put pod in service.instance.id or k8s.pod.name |
| Trace has fewer attributes than expected | SDK span limits or Collector filter/drop | Check dropped attribute/event counts and processors |
| Trace does not appear in Jaeger | Sampling dropped span, exporter error, or storage did not ingest | Check sampling, OTLP receiver, and exporter metrics |
| Trace is too large and hard to read | Too many attributes, events, or stack traces | Reduce data, record only meaningful occurrences, and set limits |

### 10.1. Checking Dropped Counts

The OpenTelemetry data model includes counters for the number of attributes, events, or links dropped due to configured limits. If a span has a dropped attribute count or dropped event count greater than 0, data was discarded before reaching Jaeger. This is a sign to review span limits, instrumentation, or telemetry recording practices.

Do not raise limits blindly. First determine what data is actually useful. If a span contains hundreds of events from a loop, reducing events or summarizing results may be better than increasing memory usage and trace size.

### 10.2. Distinguishing Sampling from Missing Instrumentation

If a trace is absent in Jaeger, it may be due to sampling or export failure. If the trace exists but is missing a span, a service may lack instrumentation, context propagation may be broken, a filter processor may have dropped the span, or the exporter may have failed. If the span exists but lacks attributes, check instrumentation and attribute limits.

Do not conclude storage lost data just from an empty field. Trace each stage: SDK span creation, sampler retention, exporter OTLP transmission, Jaeger receiver ingestion, pipeline processing, and storage write.

## 11. Naming and Data Organization Principles

So traces can be analyzed consistently across multiple services:

- Name spans after stable, readable operations without variable IDs.
- Prefer Semantic Conventions for HTTP, database, messaging, and RPC.
- Use Resource to describe service, version, instance, and environment.
- Use span attributes to describe the operation.
- Use events for timestamped occurrences.
- Set Error status when the operation fails according to its semantics.
- Record an exception event when an unhandled exception causes the operation to fail, per current conventions.
- Control cardinality, size, and sensitive data.
- Avoid creating spans that duplicate automatic instrumentation.
- Check dropped counts to see whether data was capped before export.

## 12. Workflow for Analyzing a Span in Jaeger

When investigating a slow or failing request, proceed in order:

1. **Locate the trace:** choose the appropriate service, operation, and time range.
2. **Select the span:** find the span with abnormal duration or Error status.
3. **Check Resource:** identify service, version, instance, pod, and environment.
4. **Read Attributes:** inspect route, dependency, protocol result, and error.type.
5. **Read Events:** identify retries, state changes, exceptions, or checkpoints by timestamp.
6. **Read Status:** distinguish Unset, Ok, and Error; cross-check with protocol response.
7. **Expand child spans:** pinpoint the specific dependency or operation causing slowness/errors.
8. **Compare replicas:** see whether errors cluster on one instance or version.
9. **Correlate logs/metrics:** use TraceId to find corresponding logs and metrics to confirm prevalence.
10. **Assess data quality:** check sampling, missing spans, dropped counts, and storage limits.

This reading approach helps avoid jumping to conclusions from a single attribute or isolated HTTP code. An Error span must be placed in the context of its parent, children, Resource, and the operation it represents.

## 13. Completion Checklist

- [ ] Distinguished Attributes, Span Events, Status, and Resource.
- [ ] Understood Jaeger v2 mapping: Attributes/Tags, Events/Span Logs, Resource/Process.
- [ ] Identified TraceId, SpanId, Parent, and SpanKind.
- [ ] Attributes use Semantic Conventions where applicable.
- [ ] Span names are stable and free of variable IDs.
- [ ] Events only record occurrences with clear timestamps and meaning.
- [ ] Exceptions are recorded per convention and Error status is set when operations fail.
- [ ] HTTP response code is not confused with span status.
- [ ] Resource contains consistent service.name, version, and environment.
- [ ] service.name does not change per pod or instance.
- [ ] No secrets or personal data are placed into spans.
- [ ] Attribute/event cardinality and size have been checked.
- [ ] Checked dropped attribute/event/link counts if data is missing.
- [ ] Cross-checked parent-child spans and dependencies in the Jaeger UI.
- [ ] Checked sampling and export when traces or spans do not appear.

## References

- [Jaeger v2 — Terminology](https://www.jaegertracing.io/docs/2.23/architecture/terminology/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/)
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
- [OpenTelemetry — Trace data model](https://opentelemetry.io/docs/specs/otel/trace/data-model/)
- [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)
- [OpenTelemetry — Exceptions](https://opentelemetry.io/docs/specs/otel/trace/exceptions/)
- [OpenTelemetry — Trace semantic conventions](https://opentelemetry.io/docs/specs/semconv/general/trace/)
- [OpenTelemetry — Semantic conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/)
