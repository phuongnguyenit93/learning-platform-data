# Handling Rendering Errors Without Losing the Root Cause

## Context and Objectives

This lesson belongs to the **Exceptions and Recovery** chapter of the `SPRING_WEB_FLOW` module. Spring Web Flow models multi-step web journeys using states, events, transitions, and subflows. When a flow transitions to a view state, the application must prepare the model, select a view, resolve a template, and write content to the HTTP response. An error at any stage can cause users to see only a generic error page, whereas the real cause lies in a null property, missing template, unresolved message, broken formatter, or dropped connection.

A rendering error often surfaces after the flow has processed an event or even performed a business side effect. If the application catches the exception and merely logs "render failed," replaces the cause with a generic message, or tries re-running the entire transition, investigation becomes harder and duplicate updates may occur. This lesson aims to preserve full technical traces, classify where errors originate accurately, and recover the interface safely.

After this lesson, you will be able to:

- Distinguish errors during flow execution from errors in model preparation, view resolution, and template rendering.
- Preserve the exception cause chain when logging or passing exceptions across layers.
- Record flow ID, state, event, view, and correlation ID for tracing.
- Choose the right error-handling layer: flow handler, Spring MVC, or servlet error handling.
- Return safe messages to users without exposing stack traces or internal data.
- Design recovery and tests without accidentally re-running business side effects.

## 1. Rendering Is a Sequence of Steps, Not a Single Operation

In a multi-step flow, displaying a screen typically passes through these stages:

1. **Request intake:** Spring MVC and the flow handler receive the request, identify the flow execution, and determine the event to process.
2. **Flow execution:** Spring Web Flow restores the execution, processes the event, runs transitions/actions, and determines the current state.
3. **Model preparation:** the application loads required data, prepares form objects, messages, and view attributes.
4. **View selection and resolution:** the flow picks a view ID; the view resolver or integration layer locates the template/rendering target.
5. **Template rendering:** JSP, Thymeleaf, or another view technology accesses the model, message source, formatters, and produces output.
6. **Writing the response:** content is written to the response stream and sent to the browser.

A display error can arise at many points. For example, a data-loading action throws an exception before a view is chosen; a template accesses a nonexistent property; a formatter fails to convert a value; or the client disconnects while the response is being written.

```mermaid
flowchart TD
    A["HTTP request"] --> B["Restore flow execution"]
    B --> C["Process event and transition"]
    C --> D["Prepare model and messages"]
    D --> E["Select view and view resolver"]
    E --> F["Render template"]
    F --> G["Write HTTP response"]
    C -. "Exception" .-> H["Classify and record root cause"]
    D -. "Exception" .-> H
    E -. "Exception" .-> H
    F -. "Exception" .-> H
    G -. "Exception" .-> H
    H --> I["Appropriate recovery or error response"]
```

The key is pinpointing **which stage failed**. If the error happens in a data-preparation action, swapping templates may not solve it. If the template is missing, editing business services only obscures the cause.

## 2. Distinguish Flow Errors from Rendering Errors

Errors during flow execution and errors during rendering can be wrapped in higher-layer exceptions, yet they have different causes and recovery paths.

| Error Group | Examples | Signals to Inspect |
| --- | --- | --- |
| Flow execution | Invalid event, nonexistent transition, error inside action | Flow ID, state ID, event, action, and execution key |
| Model preparation | Service throws exception, null data, database access failure | Model attributes, service calls, transactions, and root cause |
| Binding/formatting | Incompatible type, formatter failure | Field, target type, locale, and masked input value |
| View resolution | View or template not found | View ID, logical view name, resolver, and resource path |
| Template rendering | Expression accesses wrong property, missing fragment, template syntax error | Template, line/fragment, model, and original exception |
| Message/i18n | Message key or bundle not configured as expected | Message code, locale, `MessageSource`, and fallback |
| Response writing | Client closed connection, response already committed, encoding error | Response status, output stream, commit point, and client disconnect |

Some errors may be wrapped by the framework in `FlowExecutionException`, `ServletException`, or view-technology-specific exceptions. Never stop at the outermost exception class. Walk the `cause` chain down to the deepest root cause and read the stack trace to locate the first meaningful origin frame.

You must also distinguish rendering errors from business errors. For instance, a reservation confirmation service may have committed successfully, yet the completion page template fails. Seeing an error does not mean the reservation failed. If the user resubmits, the application could create a duplicate transaction. Before retrying, determine whether side effects already occurred.

## 3. Common Rendering Failure Causes

### Missing or Misstructured Model

A template expects `booking.customer.name`, but the model lacks `booking`, `customer` is null, or the property was renamed. Some template engines throw an exception when an expression fails to evaluate; other configurations render empty output. Do not fix this by catching every exception and substituting default values without verifying which data is genuinely required.

How to check:

- Was the model attribute added at the right state?
- Do attribute names match between the flow and the template?
- Did the service legitimately return empty data or did it fail?
- Does the template assume a relationship always exists?
- Was the data deleted or modified between loading and rendering?

### Missing Template or View

The view ID selected by the flow may not match the view resolver config, template filename, or resource location. A file rename or letter-casing mismatch might appear only on case-sensitive deployment operating systems.

Record the logical view name and chosen resolver. Inspect resources packaged inside the deployment artifact, not just files in the development workspace.

### Formatters, Conversion, and Locale

A value may be valid in the model yet unsupported by a formatter under the current locale. For example, a template formats a date or number by locale, while a custom formatter receives a different type or misconfigured locale.

Distinguish input parsing errors during binding from output formatting errors during rendering. Record field, Java type, formatter, and locale; do not log sensitive user values.

### Messages and i18n

A view or validator may request a message code missing from the active locale's bundle. Depending on the `MessageSource` and call site, the framework may use default text, print the key, or throw an exception. Verify message resolver, basename, encoding, locale, and fallback rather than assuming every missing key produces the same error.

### Lazy Loading and Persistence Lifecycle

A template accessing a lazy relationship after the persistence context closed can hit errors like `LazyInitializationException`. Template rendering should not become a place that arbitrarily queries entire entity graphs. Prepare a view model/DTO in the service or query layer with the exact data needed for display.

### Already Committed Response or Client Disconnect

If an error occurs after part of the response has already been sent, the application cannot always replace that response with a complete error page. A client disconnect can also surface as an `IOException` while writing output. Avoid trying to re-render onto the same response or writing stack traces into partially sent output.

## 4. Preserve the Exception Cause Chain

The single most important rule in error handling is never losing the original exception. When catching an error to add context, log the full exception or wrap it in a new exception that retains the cause.

Java example:

```java
try {
    return bookingViewService.prepare(bookingId);
} catch (DataAccessException ex) {
    throw new BookingViewPreparationException(
            "Unable to prepare data for booking screen",
            ex
    );
}
```

The constructor of `BookingViewPreparationException` should pass the cause to the superclass, e.g., `super(message, cause)`. Logs can then show both the application-layer exception and the original database failure.

An approach that loses the cause:

```java
catch (Exception ex) {
    throw new RuntimeException("Render failed");
}
```

This snippet drops `ex`, stripping the original cause from the stack trace. Another harmful habit is logging only `ex.getMessage()` and returning an empty view; a message alone rarely tells you the exact call site and chain causing the error.

If you just need to propagate the original exception, rethrow the exact exception object:

```java
catch (RuntimeException ex) {
    logger.error("Unable to prepare view", ex);
    throw ex;
}
```

Catch only exception types that the current layer can handle or enrich with useful context. Avoid catching `Throwable` and masking severe system failures such as `OutOfMemoryError`. If you catch and wrap a checked exception, preserve its cause.

## 5. Log Enough Context for Tracing

A stack trace is useful only when tied to the flow execution, state, and request that produced the error. Logs should carry structured context fields:

| Field | Meaning |
| --- | --- |
| `timestamp` | Time the error occurred |
| `traceId` / `correlationId` | Links logs across request, flow, and downstream services |
| `flowId` | Active flow definition |
| `stateId` | State at the time of error |
| `eventId` | Event just processed, if any |
| `viewId` / `viewName` | View being selected or rendered |
| `executionRef` | Masked/hashed execution reference for investigation |
| `principalRef` | User identifier minimized per logging policy |
| `locale` | Locale used for rendering |
| `exceptionType` | Outer exception class and root cause |
| `deploymentVersion` | Running application version |

Do not log raw session cookies, CSRF tokens, passwords, access tokens, sensitive form contents, or full execution keys if they could be used to resume the flow. Use a dedicated correlation ID or managed hash to correlate logs without leaking secrets.

### Logging Exceptions Properly

Example with SLF4J:

```java
logger.error(
    "Flow view rendering failed: flowId={}, stateId={}, viewId={}, traceId={}",
    flowId,
    stateId,
    viewId,
    traceId,
    exception
);
```

The final argument is the exception object so the logger captures the stack trace and cause chain. Do not convert the exception to a string with `exception.getMessage()` and drop the object.

Standardize a single place to log each error in full so the same exception's stack trace is not logged repeatedly at every layer. Lower layers can enrich context via cause-preserving exceptions; the layer owning request handling writes the final log with the correlation ID. If an error is handled intentionally and does not merit error level, log at an appropriate level while keeping enough info for diagnostics.

### Correlation IDs Across Layers

A rendering request may invoke multiple services or external dependencies. Generate or accept a correlation ID at the request edge, put it in MDC/log context, and propagate it across downstream calls when the protocol supports it. When the request ends, clean up `ThreadLocal`-style context properly so it never leaks to another request on the thread pool.

For asynchronous work, pass context explicitly; do not assume MDC automatically follows every executor or message queue.

## 6. Choose the Right Exception-Handling Layer

Not every display error should be handled inside the flow definition. Place handlers in the layer that has enough context and appropriate recovery capabilities.

| Layer | Suited For | Responsibility |
| --- | --- | --- |
| Business action/service | Predictable business errors or integration errors convertible to domain outcomes | Return explicit results or throw domain exceptions preserving cause |
| Flow exception handler | Exceptions arising and propagating through flow execution | Pick flow recovery branch, record flow context, route to appropriate error state |
| Spring MVC exception resolver / controller advice | Request/controller/view-integration exceptions managed by MVC | Map exceptions to HTTP responses or error pages |
| Servlet container error handling | Errors escaping application layers or servlet-level request errors | Return final error page per container configuration |
| Logging/monitoring | All errors requiring tracking | Record traces, metrics, and alerts without altering business outcomes |

Spring Web Flow has the `FlowExecutionExceptionHandler` mechanism to handle exceptions routed through flow context. A handler can be configured at flow scope depending on your schema and version, for example declaring a handler bean in the flow definition:

```xml
<flow>
    <exception-handler bean="bookingFlowExceptionHandler"/>

    <!-- Flow states and transitions -->
</flow>
```

This is a conceptual configuration example; verify exact namespace/schema and handler scope in your application's Spring Web Flow version. Do not assume a flow handler catches every view-technology error or errors occurring after the response committed. Some errors are handled by Spring MVC or the servlet container depending on timing and request path.

### What Should a Flow Handler Do?

An appropriate flow exception handler can:

- Identify the flow ID, state ID, and associated execution.
- Distinguish recoverable exceptions from unrecoverable ones.
- Route to a safe error state if the execution can still continue.
- Attach a reference code for the user to contact support.
- Record the original exception or let the logging layer capture it completely.
- Leave committed business state intact; never assume an exception means the transaction rolled back.

A handler should not automatically re-run the failing action if it can cause side effects. Nor should it replace every error with a success transition or swallow exceptions without logging.

## 7. Classify Errors and Choose Recovery Paths

A sound policy does not try to recover every error the same way. Classify by retryability, response state, and whether side effects occurred.

| Group | Example | Handling Approach |
| --- | --- | --- |
| Data/input errors | Unconvertible field, model missing required data | Re-render form with field errors if response can still be sent |
| Config/template errors | Missing template, broken expression, view resolver cannot find view | Log fully, return safe error page; fix deployment defect |
| Transient dependency errors | Read-only data service timed out prior to side effects | Allow bounded retries if operation is safe |
| Business errors | Order already cancelled, permission revoked, resource sold out | Display appropriate business branch; no blind retries |
| Post-commit errors | Transaction saved yet result page failed | Query status by transaction ID/idempotency key; do not recreate |
| Response-writing errors | Client closed connection or response partially committed | Log at suitable level; do not attempt writing a second error page into committed response |

### Retries Must Be Conditional

Retry only when the operation is known to be safely repeatable or idempotent. A timeout does not prove the downstream service did not process the request. If an order-creation request reached the server yet the response dropped, a non-idempotent retry could create a second order.

For pure rendering errors, usually re-rendering after fixing/refreshing appropriate data suffices; there is no need to re-run the prior business transition. If the model must be reloaded, separate read operations from actions with side effects.

### Already Committed Responses

Once a response has started flushing, status codes and headers may no longer be changeable. In that case, attempting to forward to another error page can cause secondary exceptions or append broken markup onto the partial response. Log the cause, end request processing, and let the next request provide a clean recovery mechanism. Never assume every exception permits returning a brand-new HTML error page.

## 8. Return Safe Messages to Users

Users need to know what happened and what step to take next, without stack traces or internal details.

A rendering error page can show:

- A short description: "Unable to display this step right now."
- Safe guidance: "Please reload the page or return to the list."
- Support reference code: e.g., `ERR-7F2A`.
- A button to return to a valid state if the flow execution remains usable.
- Whether the prior operation completed or needs rechecking, if the application can verify it reliably.

Do not display:

- Stack traces, internal class names, or filesystem paths.
- SQL, database schemas, or query strings.
- Session IDs, CSRF tokens, raw execution keys, or access tokens.
- Other people's personal data.
- Raw exception messages from external services.

If it is unknown whether the business operation completed, explicitly state that status needs verification rather than claiming failure. For example: "Unable to load the confirmation page. Please check your order status before trying again." This prevents users from repeating an operation that already succeeded.

## 9. Example: Transaction Succeeded but Completion View Failed

Suppose an order flow has a confirmation state. The user clicks `confirm`; the action calls the order service, which saves the order and returns an order ID. The flow then transitions to the completion view, where the template mistakenly accesses `order.customer.displayName` while `customer` is null.

If the application simply returns an error page and the user clicks `confirm` again, a second order might be created. A safe design:

1. The service creates the order in a transaction using an idempotency key tied to the confirm action.
2. The success result is persisted or queryable by the idempotency key.
3. The flow stores the order ID or result ID for display.
4. If rendering fails, logs preserve the template exception and cause chain.
5. The error page shows a reference code without claiming the order definitely failed.
6. When the user retries or opens the status page, the application looks up the existing result rather than creating a new order.

Illustrative code for service-layer idempotency intent:

```java
public OrderResult confirmOrder(
        OrderCommand command,
        String idempotencyKey) {

    return orderService.findResult(idempotencyKey)
            .orElseGet(() ->
                    orderService.createOnce(command, idempotencyKey));
}
```

This snippet illustrates the contract only. In concurrent deployments, lookup and creation must be protected by unique constraints, transactions, or appropriate atomic mechanisms; `findResult` followed by `createOnce` does not prevent race conditions on its own without service synchronization.

## 10. Investigation Procedure for a Rendering Error

When a state shows only an error page or a blank screen, follow this sequence:

1. **Capture request info:** obtain trace/correlation ID, timestamp, flow ID, and sanitized URL.
2. **Identify flow context:** active state ID, event ID, execution reference, and active subflow.
3. **Identify the stage:** did it fail while running an action, preparing the model, resolving the view, rendering the template, or writing the response?
4. **Read the exception chain:** locate the root exception, class, message, and first frame in app code or templates.
5. **Inspect model data:** verify required attributes exist, have the expected type, and match lifecycle expectations.
6. **Inspect the view:** verify view ID, template resource, resolver, fragments, and message bundles.
7. **Check locale/formatters:** reproduce with the exact locale and sanitized input data.
8. **Check side effects:** determine whether actions before the failure committed or called external services.
9. **Check the response:** verify whether the response already committed or the client disconnected.
10. **Add a regression test:** reproduce with the same state, event, model, and locale; verify handling preserves the cause without repeating business side effects.

Structured log example:

```text
level=ERROR
traceId=8f2a...
flowId=booking
stateId=confirmation
eventId=confirm
viewId=booking/complete
locale=en
exceptionType=TemplateRenderingException
rootCause=NullPointerException
deploymentVersion=2026.11.25
message="Flow view rendering failed"
```

Values above are illustrative examples. In real logs, execution references and principals should be masked or replaced with safe identifiers; never log tokens or sensitive form payloads.

## 11. Testing to Ensure Root Causes Are Never Lost

A solid test suite verifies both user behavior and diagnostic fidelity:

| Test Case | How to Induce Error | What to Verify |
| --- | --- | --- |
| Model missing attribute | Omit a model attribute required by the view | Log contains state/view and root cause; response hides internal details |
| Null property | Supply null for an optional relationship in template | Template handles cleanly or error logs full context |
| Template missing | Point view ID at missing resource | View resolution error recognized with safe error response |
| Message key missing | Remove key in test bundle | Fallback or error logged per chosen policy |
| Formatter failure | Pass type/locale unsupported by formatter | Pinpoints exact field, formatter, and locale |
| Service fails before commit | Read service throws exception | Retry allowed if safe; cause chain intact |
| Service fails after commit | Write transaction succeeds yet rendering fails | User cannot create duplicate records on check/retry |
| Response committed | Simulate error while writing response | Does not attempt writing a second error page; failure logged |
| Client disconnect | Drop connection while response writes | Logs distinguish connection failure from template errors |
| Subflow rendering error | Trigger error in child flow view | Logs identify child flow/state and execution |
| Different locales | Render same view under multiple locales | Messages/formatters diagnosed per locale |
| Cause chain | Wrap service exception in flow/view exception | Root cause remains visible in logs or telemetry |

Testing the flow handler alone does not replace Spring MVC/view rendering tests. Likewise, testing templates in isolation does not prove the flow execution maintains valid state when rendering fails. Run integration tests over real requests covering flow handler, security filters, view resolver, and template engine.

## 12. Implementation Checklist

- [ ] Clearly understand every stage from flow execution to writing the HTTP response.
- [ ] Log flow ID, state ID, event ID, view ID, and correlation ID.
- [ ] Pass exception objects to loggers to preserve stack traces and cause chains.
- [ ] Always preserve `cause` when wrapping exceptions.
- [ ] Never catch every exception and return an empty view or fake success outcome.
- [ ] Distinguish `FlowExecutionException` from view/MVC/servlet errors by origin.
- [ ] Configure flow exception handlers for appropriate errors and verify scope in your version.
- [ ] Have error resolvers or error pages at the MVC/servlet layer for errors outside flow handlers.
- [ ] Never re-run actions with side effects just because rendering failed.
- [ ] Enforce idempotency on resubmittable write operations.
- [ ] Never attempt writing a new error page after the response has committed.
- [ ] Never log tokens, session cookies, raw execution keys, or sensitive data.
- [ ] Include reference codes and clear guidance in user-facing messages.
- [ ] Test models, templates, formatters, messages, subflows, and post-commit failures.

## 13. Practice Exercise

Build a booking flow with steps to select a slot, confirm, and finish. On confirmation, the service saves the booking successfully; the completion view can fail if customer info is missing.

1. Induce one error in model preparation and a separate error in template rendering. Document which stage each occurs in.
2. Wrap a service exception in a domain exception while preserving its cause; verify logs retain the original root cause.
3. Add a flow exception handler for flow-scoped exceptions and configure MVC-layer error handling for appropriate view errors.
4. Generate a correlation ID and log flow ID, state ID, event ID, view ID, and the full exception.
5. Simulate the service committing while the completion template fails. Verify the user cannot create a second booking upon retrying.
6. Simulate an already committed response or client disconnect; verify the application does not try writing a second error page.
7. Verify user messages contain no stack traces, session IDs, tokens, or internal details.
8. Write regression tests for errors in both the parent flow and a subflow across at least two locales.

**Acceptance criteria:** learners distinguish flow errors from rendering errors, trace cause chains to their origin, log enough context to pinpoint the exact execution/state/view, pick the right handling layer, and prove recovery neither drops the root cause nor repeats side effects.

## Conclusion

Rendering errors must be investigated by the exact stage where they arise: flow execution, model preparation, view resolution, template rendering, or writing the response. Preserve the exception cause chain, log flow/state/event/view alongside a correlation ID, and handle failures at the appropriate layer. Flow exception handlers, Spring MVC, and servlet error handling have distinct scopes; never assume one handler catches everything. Most importantly, a rendering failure does not prove business side effects failed. By checking transaction status, enforcing idempotency on writes, and returning safe messages, the application recovers user experience while keeping the trace evidence needed to fix the root cause.
