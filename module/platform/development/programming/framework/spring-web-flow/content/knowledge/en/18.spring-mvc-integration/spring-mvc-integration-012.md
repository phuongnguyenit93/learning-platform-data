# Exception Handling at the MVC–Web Flow Boundary

*Chapter: Spring MVC Integration · Module: SPRING_WEB_FLOW*

When Spring Web Flow runs inside Spring MVC, a request traverses multiple layers: servlet container, `DispatcherServlet`, handler mappings, `FlowHandlerAdapter`, `FlowExecutor`, the flow execution, and finally the view. Exceptions can occur in any layer. If every error is treated like a regular controller error, the application can bypass flow state, lose user-entered data, or render an error page that makes no sense for the active step.

Exception handling at the MVC–Web Flow boundary must distinguish flow-journey errors from general web-layer errors. Business exceptions can branch inside the flow; execution errors should be handled in flow context; only exceptions that actually escape the adapter reach Spring MVC's exception resolution mechanism. Failures occurring before `DispatcherServlet`, such as certain authentication or authorization errors in the filter chain, must be handled at the security layer.

The `SPRING_WEB_FLOW` module focuses on modeling multi-step web journeys using states, events, transitions, and subflows, combined with form binding, validation, scope and session management, Spring MVC integration, testing, and flow recovery. This lesson helps you place error handling in the right layer, preserve needed data, and guide users to an understandable outcome when the flow or MVC tier encounters trouble.

After this lesson, you will be able to:

- Describe the path of a flow request through `DispatcherServlet` and `FlowHandlerAdapter`.
- Distinguish binding errors, business errors, `FlowExecutionException`, and MVC errors.
- Choose between exception-based transitions, `FlowExecutionExceptionHandler`, and `HandlerExceptionResolver`.
- Understand `FlowHandler`'s role when a flow finishes or raises a `FlowException`.
- Design safe error responses with proper logging that do not leak internal details.
- Test errors inside flow executions and errors escaping to the MVC boundary.

## 1. Request Path and Where Exceptions Occur

Spring Web Flow integrates into Spring MVC through mapping and adapter components. `FlowHandlerMapping` identifies a URL as belonging to a flow and picks the corresponding handler. `FlowHandlerAdapter` accepts the request and calls `FlowExecutor` to launch or resume an execution. The executor works with the flow definition, active state, scoped data, and submitted event.

Simplified diagram:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Servlet filters]
    B --> C[DispatcherServlet]
    C --> D[FlowHandlerMapping]
    D --> E[FlowHandlerAdapter]
    E --> F[FlowExecutor]
    F --> G[Flow execution and state]
    G --> H[Action, service, binding]
    G --> I[View]
    H --> J{Exception?}
    J -->|Yes| K[Flow-level exception handling]
    J -->|No| I
    K --> L{Handled?}
    L -->|Yes| I
    L -->|No| M[FlowHandler or exception escapes adapter]
    M --> N[Spring MVC HandlerExceptionResolver]
    N --> O[HTTP error response]
~~~

Not all layers share the same context:

| Location | Available context | Example error |
|---|---|---|
| Servlet filter | Request, response, security context | Unauthenticated, access denied |
| `DispatcherServlet` and handler mapping | URL, handler, and MVC config | No handler found, mapping mismatch |
| Flow view binding | Current state, model, and binding result | String fails to parse into `LocalDate` |
| Action or service inside flow | Flow scope, inputs, and business state | Out of stock, stale data, database error |
| Flow execution engine | Flow definition and execution context | Missing state, unsupported event, execution error |
| MVC view rendering | Selected model and view | Missing template, render failure |

Crucially, an exception thrown in an action does not automatically go straight to `@ControllerAdvice`. The flow engine or `FlowHandlerAdapter` may handle it before it ever leaves the handler. Conversely, errors unhandled by the flow that propagate out of the adapter pass through `DispatcherServlet`'s `HandlerExceptionResolver` chain.

## 2. Classifying Errors Before Picking a Mechanism

Do not route every exception to one generic error page. Classify failures by meaning and recoverability:

| Error category | Examples | Typical appropriate handling |
|---|---|---|
| Binding/conversion | Malformed date, unparseable amount | Keep user on view state, show field-level errors |
| Correctable validation/business error | Missing address, quantity exceeds limit | Add message and ask user to fix input |
| Changed business condition | Out of stock, expired quote | Transition to notice state or re-selection |
| Transient infrastructure failure | External service timeout, brief DB outage | Log, preserve needed data, consider safe retry |
| Execution error | Broken flow definition, invalid state/event | Flow-level handler or appropriate error policy |
| Expired/missing execution | User reopens old tab after long pause | Start new journey or route to recovery page |
| Non-flow MVC error | Regular controller error, missing view | `HandlerExceptionResolver` or `@ControllerAdvice` |
| Security error | Unauthenticated or unauthorized access | Security entry point / access-denied handler |

A user input mistake is usually not a system failure. It should surface as a binding error or validation message so the user can correct it on the spot. Conversely, a serious system failure should never turn into "Invalid data", leaving users unsure whether to retry or contact support.

## 3. Binding and Validation Errors in Flow Views

When a user submits a form, Spring Web Flow binds data into the model before advancing on the event. If conversion fails, binding records an error on that property. Validation can add business errors for converted values. For these errors, standard behavior keeps the user on the current view state and renders appropriate messages.

For example, a view state capturing a booking date:

~~~xml
<view-state id="bookingDetails" view="booking/details">
    <binder>
        <binding property="booking.date"/>
        <binding property="booking.guestCount"/>
    </binder>

    <transition on="continue" to="review">
        <evaluate expression="bookingValidator.validate(
            flowRequestContext, messageContext)"/>
    </transition>
</view-state>
~~~

The validator can add messages to `MessageContext`. If the date fails to parse, binding already registers an error before business validation runs. Never catch a parse error and silently substitute a default like today's date, which would advance the flow with data the user never entered.

Messages should use field codes and localizable message keys. Never display stack traces or exception class names to users. On error, re-render valid entered inputs and clearly mark which field needs correction.

## 4. Handling Business Exceptions with Transitions

Some exceptions represent predictable business outcomes. For example, an inventory service might throw `InventoryUnavailableException` when an item just went out of stock. Here, the flow can define an error branch directly on the action state rather than falling through to a global error page.

Example:

~~~xml
<action-state id="reserveInventory">
    <evaluate expression="inventoryService.reserve(
        flowScope.order)"/>
    <transition to="review"/>
    <transition
        on-exception="com.acme.checkout.InventoryUnavailableException"
        to="inventoryUnavailable"/>
</action-state>

<view-state id="inventoryUnavailable"
            view="checkout/inventory-unavailable">
    <transition on="changeItems" to="cart"/>
    <transition on="cancel" to="cancelled"/>
</view-state>
~~~

A transition with `on-exception` selects that branch when the action throws the specified exception type. This works well for specific, meaningful business exceptions with a clear destination state. Verify exact syntax and behavior for your Spring Web Flow version, especially when calling actions from other state types.

Never declare a catch-all transition for `Exception` that routes to a success state. That masks programming bugs, misconfigurations, or serious data errors. Only catch exception types the flow can genuinely handle and recover from safely.

If the action performs writes, define transaction boundaries carefully. When an exception occurs, the transaction must roll back per policy before transitioning to a notice state. Never let a follow-up screen say "cancelled" while part of the write actually committed.

## 5. FlowExecutionExceptionHandler for Execution Errors

When an error must be handled in the context of a flow execution, Spring Web Flow provides `FlowExecutionExceptionHandler`. A handler decides which exceptions it supports and performs recovery actions using `RequestControlContext`.

A flow can register a handler in its definition:

~~~xml
<flow>
    <exception-handler bean="checkoutFlowExceptionHandler"/>

    <!-- Checkout states and transitions -->
</flow>
~~~

Element names and registration must match your Spring Web Flow schema and version. The handler bean must live in the Spring application context visible to the flow.

Example handler structure:

~~~java
public class CheckoutFlowExceptionHandler
        implements FlowExecutionExceptionHandler {

    @Override
    public boolean canHandle(FlowExecutionException exception) {
        return hasCause(
                exception,
                InventoryUnavailableException.class);
    }

    @Override
    public void handle(
            FlowExecutionException exception,
            RequestControlContext context) {

        context.getFlashScope().put(
                "flowError",
                "Unable to reserve inventory at this moment.");

        // Redirect to a recovery response suited to the application.
        context.getExternalContext()
                .requestExternalRedirect("/checkout/problem");
    }

    private boolean hasCause(
            Throwable exception,
            Class<? extends Throwable> expectedType) {
        Throwable current = exception;
        while (current != null) {
            if (expectedType.isInstance(current)) {
                return true;
            }
            if (current.getCause() == current) {
                break;
            }
            current = current.getCause();
        }
        return false;
    }
}
~~~

This is an illustrative structure; final navigation must match your URL mappings, `FlowHandler`, and active API version. A handler should claim only errors it understands. If it cannot handle an error, let it propagate to higher layers instead of pretending it was handled.

Guidelines when writing handlers:

- Walk the cause chain because the flow engine may wrap the original exception in `FlowExecutionException`.
- Put only safe user-facing messages into flash or model scope; keep technical details in logs.
- Never store `Throwable`, request objects, or resource handles in `flowScope`.
- Preserve required draft data when the user can continue.
- Never automatically retry an operation with side effects without ensuring idempotency.
- If the handler redirects, ensure the destination URL cannot loop back into the failing flow.

`FlowExecutionExceptionHandler` handles errors in execution context. It does not replace Spring MVC's entire exception resolver chain.

## 6. FlowHandler and FlowHandlerAdapter at the Web Boundary

`FlowHandlerAdapter` is Spring MVC's adapter for flows. It receives requests mapped by `FlowHandlerMapping` and calls `FlowExecutor` to launch or resume the flow. When the flow ends, the adapter coordinates with `FlowHandler` to determine the next HTTP response or view. When a `FlowException` occurs at this boundary, `FlowHandler` can provide custom handling.

`FlowHandler` is useful when a single flow needs specialized web behavior:

- Determining the flow ID for a URL.
- Building an input map from the launch request.
- Choosing the redirect URL or view after flow completion.
- Customizing the response when the flow throws a `FlowException`.

For instance, an appointment flow can redirect to the appointment details page upon successful completion. If the execution expired, the handler can guide the user back to the booking start page with a clear notice. Never try to resume an execution missing from the repository by reconstructing an old execution key.

Not every application needs a custom `FlowHandler`. Defaults suffice when flows share uniform outcome behavior. Create a custom handler only when routing or error responses genuinely differ.

## 7. Spring MVC HandlerExceptionResolver and @ControllerAdvice

Spring MVC uses a chain of `HandlerExceptionResolver` beans to handle exceptions escaping from handlers. `@ExceptionHandler` inside `@ControllerAdvice` is a common way to centralize controller error responses. These remain valuable in Spring Web Flow apps, especially for regular controllers, view rendering failures, or exceptions unhandled by the flow/`FlowHandler` that actually escape to `DispatcherServlet`.

Example:

~~~java
@ControllerAdvice
public class WebExceptionAdvice {

    @ExceptionHandler(CustomerNotFoundException.class)
    public ModelAndView handleCustomerNotFound(
            CustomerNotFoundException exception) {

        ModelAndView model = new ModelAndView("errors/not-found");
        model.addObject(
                "message",
                "Customer information could not be found.");
        return model;
    }

    @ExceptionHandler(Exception.class)
    public ModelAndView handleUnexpected(Exception exception) {
        String referenceId = UUID.randomUUID().toString();
        // Log exception along with referenceId here.

        ModelAndView model = new ModelAndView("errors/unexpected");
        model.addObject("referenceId", referenceId);
        return model;
    }
}
~~~

This illustrates a handler for normal controllers and a fallback for unexpected errors. In production apps, log stack traces, correlation IDs, request paths, and diagnostic context per security policy. Never pass `exception.getMessage()` directly into views, as messages can leak SQL, internal paths, or sensitive data.

Important caveat: `@ControllerAdvice` is not guaranteed to intercept every exception raised inside a flow. `FlowExecutionExceptionHandler` or `FlowHandler` may handle it earlier. MVC resolvers only see exceptions delivered to `DispatcherServlet` after the handler adapter rethrows them. Always test the actual exception path for each error group rather than assuming annotations catch everything.

If configuring custom resolvers, check their order in the `HandlerExceptionResolver` chain. Returning `null` usually means the resolver declined the exception so the next resolver can try. Returning a `ModelAndView` or handled response concludes resolution.

## 8. Security Errors and Pre-DispatcherServlet Failures

Some requests are rejected in the servlet filter chain before ever reaching `DispatcherServlet`. For instance, Spring Security may require login or deny access. Handle those through `AuthenticationEntryPoint` or `AccessDeniedHandler` per error type instead of expecting flow exception handlers or `@ControllerAdvice` to catch them.

For flow requests:

- Unauthenticated: redirect to the login page or configured authentication mechanism.
- Authenticated but unauthorized: return 403 or an appropriate access-denied page.
- Execution key belonging to another flow or invalid: never disclose details of that execution.
- User returns to an old URL after session timeout: offer a clear restart path.

Never render flow IDs, execution keys, security tokens, or stack traces on error pages. Never use an exception handler to bypass authorization checks or automatically start a new flow populated with sensitive data from a stale request.

## 9. Recovering When an Execution Expires or Disappears

Flow executions have a lifecycle and are persisted/restored via `FlowExecutionRepository`. When a user reopens an old tab, resubmits, or resumes after session timeout, the execution key may no longer be valid. This is a session recovery scenario—not a validation error and not necessarily a business error.

The application should:

1. Detect when the execution no longer exists or has expired.
2. Log necessary diagnostics without logging sensitive tokens in usable form.
3. Inform the user that the previous session is no longer active.
4. Offer a path to restart or reload saved drafts if business rules permit.
5. Re-verify access rights and data state when the user starts a new execution.

If draft data must outlive the HTTP session, persist drafts in a dedicated store with a TTL and keep only the draft ID inside the flow. On restart, a service loads the draft by ID and verifies ownership and status before allowing continuation.

Never reuse old execution keys or spin up a new flow execution blindly without validating data. Doing so can create duplicate orders, double reservations, or expose a draft belonging to someone else.

## 10. Logging and Safe Error Responses

Users need a concise message and an actionable next step. Operations teams need enough context to pinpoint root causes. Serve these two audiences via separate channels:

| Audience | What they should receive |
|---|---|
| End user | Clear explanation, reference ID, how to retry or contact support |
| Application logs | Root exception, stack trace, flow ID, state ID, correlation ID, and timestamp |
| Monitoring | Error rate per flow, exception type, latency, and impacted executions |

Never log passwords, access tokens, session IDs, payment details, or raw form payloads. If logging execution identifiers for investigation, follow security policy and mask or hash values that could resume sessions.

Each failure should carry a correlation ID linking logs across MVC, `FlowHandlerAdapter`, flow services, and external systems. When requests span multiple services, propagate trace context via your application's tracing setup.

## 11. Retries, Transactions, and Idempotency

Not every exception should offer a "Retry" button. Retrying is safe for reads, whereas writes or payment calls might have succeeded externally even if the response timed out.

Before designing retries, determine:

- Whether the operation has side effects.
- Whether the transaction committed or rolled back.
- Whether downstream systems support idempotency keys.
- Whether status can be queried before resubmitting.
- Whether flow data is still fresh and authorized.

For example, when confirming an order, the service should use a unique request ID or idempotency key to prevent duplicate orders on resubmission. The flow transitions to the completed state only after the service confirms the final outcome. If a timeout leaves status uncertain, direct the user to an order-status check screen rather than immediately reissuing the create command.

## 12. Testing Exceptions at Each Boundary

A solid test suite verifies not only the error page, but also which layer handled the exception and the resulting flow state.

| Scenario | Test layer | What to verify |
|---|---|---|
| Malformed date string | Flow view binding | User stays on view; error binds to the field |
| Business validation failure | Flow test | Does not advance to the next state |
| `InventoryUnavailableException` in action | Flow test | Picks matching transition or flow exception handler |
| `FlowExecutionException` handled by handler | Flow integration test | Handler accepts error type and sets safe message |
| Handler declines exception | Integration test | Exception propagates to the next appropriate layer |
| Exception escapes `FlowHandlerAdapter` | MVC integration test | `HandlerExceptionResolver` or `@ControllerAdvice` builds response |
| Flow execution expired | Web integration test | User is guided to restart safely |
| Unauthenticated or unauthorized | Security integration test | Entry point / access-denied handler triggers |
| Timeout after write operation | Service and flow test | Retry causes no duplicate side effects |
| View rendering failure | MVC integration test | Proper error response returned and correlation ID logged |

At the flow level, assert the active state before and after sending events or triggering failing actions. At the MVC level, send real requests through `DispatcherServlet` to confirm adapters and exception resolvers execute in the expected order. Calling `@ExceptionHandler` methods directly does not prove the full MVC pipeline works.

## 13. Common Design Pitfalls

| Practice | Risk | Adjustment |
|---|---|---|
| Relying on `@ControllerAdvice` for all flow errors | Flow may handle exceptions before MVC resolvers ever see them | Place handlers at the right layer and test real exception paths |
| Catching every `Exception` inside the flow | Hides programming bugs and continues in an unsafe state | Catch only meaningful exceptions with explicit recovery branches |
| Displaying `exception.getMessage()` | Leaks SQL, file paths, class names, or sensitive details | Show safe user messages and reference IDs |
| Retrying every timeout | Can cause duplicate writes | Query status and enforce idempotency |
| Treating expired execution as validation error | Users are stuck and do not know what to do | Provide a restart path or durable draft recovery |
| Skipping rollback when transitioning to error state | Data may remain partially committed | Define transaction boundaries and verify commit/rollback |
| Logging full request payloads | Exposes personal data or tokens | Log only necessary metadata and redact sensitive values |

## 14. Exception-Handling Design Workflow

When adding an error-prone operation to a flow, follow this sequence:

1. List expected failures from binding, validation, business rules, external systems, and execution management.
2. Classify which errors users can fix, which require business branches, and which must exit the flow.
3. For expected business errors, define explicit transitions or recovery states.
4. For execution errors, consider `FlowExecutionExceptionHandler` handling only exceptions it understands.
5. For errors escaping the adapter, use `FlowHandler` or Spring MVC exception resolution per app responsibilities.
6. For filter/security errors, configure matching entry points and access-denied handlers.
7. Define transactions, rollbacks, retries, and idempotency for every operation with side effects.
8. Write tests at the right layers proving exceptions are handled once and users get clear responses.

During code reviews, answer three questions: which layer raised the error, which layer handles it last, and what state are the flow and session left in afterward? If you cannot answer those, the exception-handling boundaries are not clear enough.

## Conclusion

At the MVC–Web Flow boundary, exception handling must respect each layer's context. Binding and validation errors should return to the view state; expected business errors can route via transitions; execution errors may need `FlowExecutionExceptionHandler`; web-integration `FlowException` cases may use `FlowHandler`; and only exceptions truly escaping the adapter reach `HandlerExceptionResolver` or `@ControllerAdvice`. Security errors in the filter chain belong to security handlers.

By classifying errors clearly, preserving needed data, managing transactions and retries carefully, and separating user messages from diagnostic logs, applications can recover flows predictably while staying secure and diagnosable.
