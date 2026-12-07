# UNSET, OK, and ERROR Statuses and How to Express Outcomes

## Learning Objectives

After this lesson, learners can:

- Explain the meaning of the three span statuses `UNSET`, `OK`, and `ERROR` in OpenTelemetry.
- Distinguish span status from HTTP response codes, business statuses, and log levels.
- Determine when to keep the default status, when to mark an error, and when to explicitly confirm success.
- Use `StatusCode`, status description, `error.type`, and exception events in Java.
- Apply semantic conventions when recording HTTP errors and internal operation errors.
- Design parent-child spans to accurately reflect the outcome of each operation, including retries and handled errors.

## 1. What Does Span Status Express?

A span represents an operation with a start time, an end time, and its own context. For example, a span can represent handling an HTTP request, calling a payment service, querying a database, or validating an order.

Span Status expresses the outcome of the operation described by the span. It helps analysis systems recognize whether the operation ended with an error or was explicitly confirmed as successful by the application.

OpenTelemetry defines three values:

| Status | Meaning | Usage |
|---|---|---|
| UNSET | Default status; no error recorded | Keep when the operation ends with no error to record |
| OK | Application or operator confirms the operation completed successfully | Use when an explicit, intentional confirmation of success is needed |
| ERROR | Operation ended with an error according to the operation's semantics | Use when the operation actually failed |

Status is not a field for describing every detail of an outcome. It is a coarse-grained signal for querying and analysis. Specific details such as HTTP code, error category, cause, business outcome, or dependency name should be represented with appropriate attributes and events.

For example, a span calling an inventory service might have status `ERROR`, attribute `error.type` set to a timeout error type, and an exception event containing exception details. These pieces complement one another: status indicates the operation failed, `error.type` aids grouping, and the exception event records error event details.

## 2. UNSET — the Default Status

When a span is created, its initial status is `UNSET`. If the operation completes without an error that needs recording, normally leave this status unchanged.

`UNSET` does not mean the span did not run, did not finish, or has missing telemetry. A span may have executed completely with duration, attributes, events, and parent-child relationships, while keeping status `UNSET` because no error occurred and no explicit conclusion needs to be assigned.

Example:

~~~text
Span: order.validate
Start: 10:00:00.000
End:   10:00:00.012
Status: UNSET
Attributes:
  order.validation.result = accepted
~~~

The order validation operation completed normally. The application does not need to call `setStatus(OK)` merely to show there was no error. Status `UNSET` is already appropriate here.

### 2.1. When Should UNSET Be Kept?

- The operation completed according to its designed behavior.
- An HTTP request was handled normally per semantic conventions.
- A business outcome is considered a valid response, even if it is not the outcome the user hoped for.
- A transient error was handled or retried successfully and the span describes the completed overall operation.
- There is no evidence that the instrumented operation failed.

For example, a customer sends a request to check a nonexistent order. The API returns `404` per the application's contract. If checking existence is the valid purpose of the request, the server-side operation can complete normally and the server span remains `UNSET`.

### 2.2. Do Not Infer Span Errors Solely from Log Content

An `ERROR`-level log does not automatically mean the current span must carry status `ERROR`. A log might record a handled abnormal condition, a failed retry attempt followed by a successful one, or a business event that did not cause the overall operation to fail.

Identify which operation the span describes and whether that operation actually failed. Log severity and Span Status are two distinct concepts.

## 3. ERROR — Operation Ended with an Error

Use `ERROR` when the operation described by the span ends in error according to the operation's semantics. An error can be expressed via an exception, an error code, or another error outcome.

Examples:

- An HTTP call cannot connect to the target service.
- A database query fails due to a timeout.
- An internal operation throws an exception and fails to complete the requested work.
- A remote service returns a server error per the protocol's semantic conventions.
- A message processing operation fails and the message is not processed successfully.

When recording an error, pair status with appropriate classification information:

| Field | Role | Example |
|---|---|---|
| Span Status | Overall conclusion about operation outcome | ERROR |
| error.type | Queryable error classification | java.net.SocketTimeoutException |
| Status description | Brief, safe, useful supplementary explanation | inventory service unavailable |
| Exception event | Detailed exception info, if appropriate | Exception type, message, and stack trace |

Not every error requires all of the fields above. Follow the semantic conventions for the operation type and record only necessary data.

### 3.1. ERROR Is Not Synonymous with Every Undesired Outcome

An operation can return an unfavorable outcome while still completing its function properly.

For example, a payment service returns `declined` because the payment method is not accepted. If this is a valid business outcome handled by the service according to contract, the request-handling span can keep `UNSET`. The application can record a bounded-value attribute such as `payment.result = declined` for business outcome analysis.

Conversely, if a call to the payment service times out and receives no response, the dependency call failed. That call's span should be marked `ERROR` with an appropriate `error.type`.

Distinguishing these two cases prevents dashboards from treating every business rejection as a technical incident.

### 3.2. Handled Errors and Retries

Suppose the application calls the inventory service. The first attempt times out, but the application retries and the next attempt succeeds.

If the parent span describes the overall `reserve inventory` operation and the operation ultimately completed successfully, do not mark the parent span `ERROR` just because an intermediate attempt failed. If separate child spans describe individual failed calls, those child spans can reflect the error of their respective attempts.

With HTTP client instrumentation following semantic conventions, each network request attempt is typically represented by its own span. Thus, an attempt receiving `500` can carry `ERROR`, while the retry attempt receiving `200` keeps `UNSET`. The surrounding business span, if created separately, should reflect the final outcome of that workflow.

~~~text
Span: order.reserve-inventory       Status: UNSET
  |
  +-- Span: inventory.attempt-1     Status: ERROR
  |
  +-- Span: inventory.attempt-2     Status: UNSET
~~~

The diagram illustrates the difference between an individual attempt's outcome and the overall operation's outcome. Span boundaries should match the scope of work each span describes.

If an exception is caught and handled so the operation finishes normally, do not record an error on the overall span just because an exception occurred. However, if an individual attempt is measured independently and actually failed, record that attempt's outcome per the corresponding semantic conventions.

## 4. OK — Explicit Confirmation of Success

`OK` indicates that the application or operator explicitly confirmed the operation completed successfully. It is an explicit conclusion, not a status to assign to every successful span.

Per the OpenTelemetry Specification, instrumentation libraries should normally not set `OK` automatically unless explicitly configured or governed by a clear convention. Applications and operators can set `OK` when they want to assert definitively that an operation succeeded.

One case to consider `OK` is when an application actively evaluates the overall outcome of a workflow and wants that conclusion explicitly represented in telemetry. Without such a need, `UNSET` remains the standard choice for error-free operations.

### 4.1. OK Acts as a Final Conclusion

Statuses follow a precedence order:

~~~text
OK > ERROR > UNSET
~~~

This has important implications:

- Setting `ERROR` can override `UNSET`.
- Setting `OK` can override `ERROR` or `UNSET`.
- Once status is set to `OK`, subsequent attempts to set `ERROR` or `UNSET` are ignored according to specification rules.

Therefore, do not set `OK` at the start of an operation or before steps that can still fail. If an application marks `OK` too early and later encounters an error, `ERROR` status may no longer override the `OK` conclusion.

### 4.2. Description Has No Effect with OK

Status description is only used with `ERROR`. With `OK` or `UNSET`, the description is ignored per the specification.

Do not use an `OK` description to record messages like `"processed successfully"`. If additional information is needed, use attributes or events with clear semantics.

## 5. Rules for Deciding Status

Before setting status, answer three questions:

1. Which operation does the span describe and where does that operation's scope end?
2. According to the operation's contract and semantic conventions, is the outcome an error?
3. Is explicit confirmation of success needed, or does `UNSET` already express the outcome accurately?

Decision table:

| Scenario | Typical status | Explanation |
|---|---|---|
| Operation completes normally | UNSET | No error to record |
| Operation ends with an unhandled exception | ERROR | Operation failed |
| Dependency times out and operation does not complete | ERROR | Dependency call failed |
| Transient error retried and overall operation succeeds | UNSET on overall span | Final outcome of the operation is success |
| Business outcome rejected but handled per contract | UNSET | Unfavorable outcome is not necessarily a technical error |
| Application intentionally confirms operation succeeded | OK, if intentional | Explicit confirmation of success |
| ERROR log emitted while operation still completes | Do not automatically change status | Distinguish log severity from span outcome |
| HTTP server returns 4xx under standard convention | UNSET | Server-side 4xx is not a server error by default |
| HTTP client receives 5xx | ERROR | Response indicates a service-side error |

This is general guidance. For HTTP, database, messaging, and RPC, apply semantic conventions matching the exact version and span kind.

## 6. HTTP Status and Span Status

An HTTP response status code and Span Status are two distinct fields. The HTTP status code records the protocol code sent or received; Span Status expresses the operation outcome according to the span's semantics and perspective.

Do not blindly convert every HTTP code `>= 400` into `ERROR` for all spans. Semantic conventions distinguish HTTP server spans from HTTP client spans.

### 6.1. Common HTTP Rules

| HTTP response | HTTP SERVER span | HTTP CLIENT span |
|---|---|---|
| 1xx, 2xx, 3xx | UNSET, unless another error occurs | UNSET, unless another error occurs |
| 4xx | UNSET by general convention | SHOULD ERROR by general convention |
| 5xx | SHOULD ERROR | SHOULD ERROR |
| Request/response not sent/received due to network error | ERROR | ERROR |
| Client intentionally cancels request and instrumentation detects it | Contextual; not an error by default | UNSET, do not set `error.type` |

The 4xx convention must be understood in context. For example, `404` can be an expected result when checking whether a resource exists. If instrumentation knows that context, it can express status more accurately. A client 4xx is generally treated as a client operation error, though specific request semantics should not be ignored.

For an HTTP server span, an invalid request sent by a client usually does not mean the server suffered an internal error. Therefore, 4xx does not automatically make a server span `ERROR`.

If HTTP `200` is received but the connection drops while reading the response body, the operation can still fail. When instrumentation detects a transmission error, the span should be marked `ERROR` with an appropriate `error.type`.

If an HTTP client detects that a request was intentionally canceled by the caller, such as context cancellation or an abort signal, that cancellation should not be classified as an error. In that case, status should remain `UNSET` without setting `error.type`.

### 6.2. Do Not Repeat Information Already Present

If the cause can be inferred from `http.response.status_code`, there is no need to duplicate the HTTP code in the status description. For example, if a span already has status code `503` and an appropriate `error.type`, leave description empty if no useful extra info is needed.

Use:

- `http.response.status_code` to store the HTTP code.
- `error.type` to classify errors per convention.
- Status description for non-sensitive supplementary info when genuinely needed.

## 7. Status Description and Expressing Errors

Status description is supplementary explanation for an `ERROR` status. It is not the place to dump an entire stack trace or duplicate every error attribute.

A good description is:

- Short and clear.
- Semantically stable and easy to analyze.
- Supplementary information not inferable from status code or `error.type`.
- Free of tokens, personal data, sensitive queries, or payloads.
- Free of per-request dynamic content unless necessary.

Examples:

| Description | Assessment |
|---|---|
| inventory service unavailable | Acceptable if adding needed context |
| HTTP 503 | Usually redundant if `http.response.status_code` is already `503` |
| TimeoutException | Usually better placed in `error.type` for classification |
| Payment request failed for user 928371 | Avoid; contains personal identifier and hurts grouping |
| Connection timed out while contacting inventory | Can be useful if no sensitive data is exposed |

When an error originates from an exception, semantic conventions suggest the description may use the exception message. However, inspect exception contents because messages may contain input data, credentials, or sensitive business data. Filter or use safe messages before emitting them to telemetry.

## 8. error.type and Exception Events

Status `ERROR` indicates the operation failed. The `error.type` attribute classifies the error category with a queryable value.

Example:

~~~text
error.type = java.net.SocketTimeoutException
~~~

The `error.type` value should be predictable and low-cardinality. Avoid using raw exception messages, full URLs, request IDs, or per-call dynamic strings as `error.type`.

Exception events add detailed info about an exception occurring during the span. In Java, the `Span` API provides `recordException` to record an exception event. Recording an event does not automatically replace setting Span Status; when an operation fails, apply appropriate status rules as well.

Typical exception fields include:

- `exception.type`: exception type.
- `exception.message`: exception message.
- `exception.stacktrace`: stack trace if recorded.

Not every exception needs to be recorded in telemetry. Consider whether the exception truly represents an operation failure, whether it was handled or successfully retried, and whether the exception data contains sensitive information.

## 9. Practice in Java/Spring Boot

In OpenTelemetry Java, you can use `StatusCode.UNSET`, `StatusCode.OK`, and `StatusCode.ERROR` to set span status. Normally, only call `setStatus` when an operation ends in error or when the application intentionally confirms success with `OK`.

### 9.1. Recording a Failed Operation

The following example illustrates calling an inventory service. When the call fails with an exception, the span records an exception event, `error.type`, and `ERROR` status:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class InventoryService {
    private final Tracer tracer;
    private final InventoryClient inventoryClient;

    public InventoryService(Tracer tracer, InventoryClient inventoryClient) {
        this.tracer = tracer;
        this.inventoryClient = inventoryClient;
    }

    public Reservation reserve(String sku) {
        Span span = tracer.spanBuilder("inventory.reserve").startSpan();

        try (Scope scope = span.makeCurrent()) {
            return inventoryClient.reserve(sku);
        } catch (InventoryUnavailableException exception) {
            span.recordException(exception);
            span.setAttribute("error.type", exception.getClass().getName());
            span.setStatus(StatusCode.ERROR, "inventory service unavailable");
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

`InventoryClient`, `Reservation`, and `InventoryUnavailableException` are illustrative application types. The example assumes the exception contains no sensitive data; if the message or stack trace contains data disallowed from collection, filter it before recording the exception event.

`Scope` places the span into the current context so instrumentation of nested operations can continue the trace. The `finally` block ensures the span is ended whether the operation succeeds or fails. `ERROR` status is set only in the error branch.

### 9.2. Operation Completing Normally

For error-free operations, no status needs to be set:

~~~java
public Order validate(Order order) {
    Span span = tracer.spanBuilder("order.validate").startSpan();

    try (Scope scope = span.makeCurrent()) {
        return validationService.validate(order);
    } finally {
        span.end();
    }
}
~~~

When `validationService` completes normally, the span ends with status `UNSET`. There is no need to add `setStatus(StatusCode.OK)` just to mark normal completion.

### 9.3. Intentional OK Confirmation

If the application has a reason to explicitly confirm a successful outcome, set `OK` after all work has completed:

~~~java
Span span = tracer.spanBuilder("report.publish").startSpan();
try (Scope scope = span.makeCurrent()) {
    reportPublisher.publish(report);
    span.setStatus(StatusCode.OK);
} catch (PublishException exception) {
    span.recordException(exception);
    span.setAttribute("error.type", exception.getClass().getName());
    span.setStatus(StatusCode.ERROR, "report publication failed");
    throw exception;
} finally {
    span.end();
}
~~~

The snippet illustrates setting `OK` after the operation succeeds. In practice, only use `OK` if explicit confirmation is needed; otherwise leaving `UNSET` is enough. Setting `OK` before a step that can still fail can prevent a subsequent error from being reflected as `ERROR` due to status precedence rules.

### 9.4. Recording Business Outcomes

A business operation can return several valid outcomes. For instance, a payment check returns `approved` or `declined`. Express the outcome via a bounded-value attribute:

~~~java
span.setAttribute("payment.result", "declined");
~~~

If the service processed the request and returned `declined` per contract, the span can keep `UNSET`. If calling the payment service failed due to a timeout or connection failure, that call's span should be marked `ERROR`.

Do not put card numbers, customer IDs, tokens, or credentials into attributes. Choose stable attribute names and values with appropriate cardinality.

## 10. Parent and Child Span Statuses

Each span has its own status. A child span's status does not automatically overwrite the parent span's status, and vice versa.

For example, an order creation request might call the inventory service and then the payment service. Inventory succeeds, but payment fails:

~~~text
Span: POST /orders                  ERROR
  |
  +-- Span: order.validate          UNSET
  |
  +-- Span: inventory.reserve       UNSET
  |
  +-- Span: payment.authorize       ERROR
~~~

In this example, the payment span reflects the dependency error; the root span can also carry `ERROR` because the overall order creation operation failed. The validation and inventory spans remain `UNSET` because they completed normally.

Another case: the payment service returns `declined` as a validly handled business outcome. Then `payment.authorize` can keep `UNSET`, and `POST /orders` also keeps `UNSET` if the API completed per contract. The `payment.result` attribute describes the specific outcome.

Status assignment should be based on the scope of each span's operation. Do not mark every span in a trace as `ERROR` just because the root span failed.

## 11. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Setting `OK` on every successful span | Loses meaning of default status and may mask subsequent errors | Keep `UNSET` unless explicit confirmation is needed |
| Marking every HTTP 4xx as `ERROR` | Misclassifies server errors and business outcomes | Apply rules by `SERVER`/`CLIENT` and context |
| Only logging the exception without setting status | Analysis tools cannot easily identify failed spans | Set `ERROR` when the operation actually fails |
| Marking parent span `ERROR` when a retry succeeded | Inflates error rate of the overall operation | Distinguish attempt spans from the overall operation span |
| Setting `OK` before the operation completes | Later `ERROR` may fail to override `OK` | Only set `OK` after confirming the final outcome |
| Recording exception messages containing sensitive data | Leaks data through telemetry backend | Filter messages and control exception events |
| Putting dynamic messages in `error.type` | Increases cardinality and hinders query aggregation | Use stable error types or error codes |
| Using status description to repeat HTTP code | Duplicate data with little analytical value | Keep the code in `http.response.status_code` |
| Treating log severity as Span Status | Misclassifies operation outcomes | Evaluate status according to span scope |

## 12. Checking Span Status Quality

After instrumenting, exercise representative scenarios and check traces in the backend:

1. **Normal success:** operation finishes; span has status `UNSET`.
2. **Technical failure:** operation times out or hits an unhandled exception; span has status `ERROR` and appropriate `error.type`.
3. **Unfavorable business outcome:** operation handles `declined` or `not found` per contract; status reflects semantics and an attribute records the outcome.
4. **Successful retry:** overall span is not marked `ERROR` merely because an intermediate attempt failed; child spans are designed per attempt if observation is needed.
5. **HTTP server/client:** status follows semantic conventions for each `SpanKind` and response type.
6. **Status description:** appears only when status is `ERROR`, and content is safe and adds value.
7. **Exception event:** recorded only when needed, without exposing tokens, personal info, or sensitive payloads.
8. **Parent-child spans:** each span reflects the outcome of the specific operation it describes.

When viewing dashboards, cross-check statuses against attributes, events, HTTP response codes, and logs with the same trace ID. If the `ERROR` rate rises without corresponding error logs, instrumentation may be classifying errors too broadly or missing context. If logs show many exceptions while spans remain `UNSET`, verify whether the exceptions actually caused operations to fail or were handled.

## 13. Principles for Expressing Outcomes

A good span clearly communicates the operation, outcome, and context without duplicating information or leaking data.

- Keep `UNSET` for operations completing with no error to record.
- Use `ERROR` when the operation fails per contract and semantic conventions.
- Only use `OK` when the application intentionally confirms success explicitly.
- Use `error.type` for stable, low-cardinality error classification.
- Use status description for safe supplementary info without repeating error codes.
- Use exception events when exception details are needed and data policies permit.
- Set business attributes for valid outcomes such as `approved`, `declined`, or `not_found`.
- Keep each span's status aligned with the scope of the operation that span describes.

For Java/Spring Boot applications, apply these principles uniformly across automatic instrumentation and team-created business spans. When using HTTP, database, or messaging instrumentation, follow the matching version of semantic conventions to avoid defining conflicting rules.

## References

- [OpenTelemetry Tracing API — Span Status](https://opentelemetry.io/docs/specs/otel/trace/api/#set-status)
- [OpenTelemetry Semantic Conventions — Recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/)
- [OpenTelemetry Semantic Conventions — HTTP spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)
- [OpenTelemetry Traces concepts](https://opentelemetry.io/docs/concepts/signals/traces/)

## Conclusion

`UNSET` is the default status and suits operations completing with no error to record. `ERROR` indicates an operation failed according to its semantics; `OK` is an explicit confirmation of success that acts as a final conclusion. Selecting status requires considering span scope, operation type, semantic conventions, and business context. Combining status with `error.type`, status descriptions, exception events, and attributes lets traces express outcomes clearly and aids cross-service error investigation in Java/Spring Boot applications.
