# Accessing the Model and Binding in MVC Views

In the **Spring MVC Integration** chapter, Spring Web Flow can use views rendered by Spring MVC and leverage Spring's form tags, binding, type conversion, and error display. When a `view-state` declares a model, that object is exposed to the render context so the MVC view can display and bind input fields. When the user submits a flow event, Spring Web Flow processes the request, binds data to the model per configuration, and then decides the transition.

The `SPRING_WEB_FLOW` module focuses on modeling multi-step web journeys using states, events, transitions, and subflows; practicing form binding, validation, scope and session management; Spring MVC integration; testing; and error recovery. Understanding how a model flows from the flow definition to the MVC view helps organize multi-step forms cleanly, take advantage of familiar binding tools, and strictly control which fields can be updated at each step.

## 1. How Spring MVC Participates in a Flow Request

In an integrated web application, Spring MVC's `DispatcherServlet` receives the HTTP request. `FlowHandlerMapping` recognizes the request as belonging to a flow, and `FlowHandlerAdapter` hands processing over to `FlowExecutor`. The flow engine restores or initializes the execution, processes the event, executes actions/transitions, and asks to render the current view state. The view is resolved through the application's view resolver infrastructure.

High-level flow:

```mermaid
flowchart TD
    A[Browser sends HTTP request] --> B[DispatcherServlet]
    B --> C[FlowHandlerMapping]
    C --> D[FlowHandlerAdapter]
    D --> E[FlowExecutor]
    E --> F[Bind model and handle event]
    F --> G[Select state or transition]
    G --> H[ViewResolver]
    H --> I[JSP or MVC view]
    I --> J[Return response to browser]
```

With this integration, controllers no longer have to coordinate each step of a long journey themselves. Flow definitions manage states and events; Spring MVC continues providing the HTTP infrastructure, view resolution, and shared web components.

In Java or XML configuration, the application registers the flow registry, flow executor, `FlowHandlerMapping`, and `FlowHandlerAdapter` according to the Spring Web Flow version. High-level XML example:

```xml
<webflow:flow-registry id="flowRegistry" base-path="/WEB-INF/flows">
    <webflow:flow-location-pattern value="/**/*-flow.xml" />
</webflow:flow-registry>

<webflow:flow-executor id="flowExecutor" flow-registry="flowRegistry" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

This snippet illustrates the core components. Namespaces, mapping order, view resolvers, security, and extra properties must be configured to match your framework version and application structure.

## 2. Exposing the view-state Model to the MVC View

A `view-state` can declare a `model` attribute identifying the object used as the view's model. That object is usually declared as a flow variable or prepared by an action before entering the view state.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="bookingForm" class="com.example.web.BookingForm" />

    <view-state id="enterDetails"
                view="booking/details"
                model="bookingForm">
        <transition on="continue" to="review" />
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" view="booking/confirmation" />
</flow>
```

Here, `bookingForm` is the data object backing the `booking/details` view. When the state renders, Spring Web Flow places the model into the view context so JSP or another MVC view technology can access it by model name. When the `continue` event is submitted, form data is bound back into `bookingForm` before the flow moves to `review`.

A `view-state` model is the binding model for the current view. It is not synonymous with a `ModelMap` created by a Spring MVC controller for a single request. The flow engine manages execution and scope lifecycles; the MVC view receives what it needs to render. Do not use a controller model as a state store in place of `flowScope`.

A dedicated form object/DTO is usually preferable to binding directly onto a domain entity. It limits the data the browser is allowed to submit and keeps form structure decoupled from the persistence model.

## 3. Using Spring Form Tags in JSP

For JSP, Spring provides the `spring-form` tag library to bind inputs to model properties. In a flow-rendered view, the `modelAttribute` of `<form:form>` must match the model name declared on the `view-state`.

Example `booking/details.jsp` view:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<h1>Booking Information</h1>

<form:form modelAttribute="bookingForm"
           action="${flowExecutionUrl}"
           method="post">

    <div>
        <label for="guestName">Guest Name</label>
        <form:input path="guestName" id="guestName" />
        <form:errors path="guestName" cssClass="field-error" />
    </div>

    <div>
        <label for="checkIn">Check-in Date</label>
        <form:input path="checkIn" id="checkIn" />
        <form:errors path="checkIn" cssClass="field-error" />
    </div>

    <div>
        <label for="guestCount">Guest Count</label>
        <form:input path="guestCount" id="guestCount" />
        <form:errors path="guestCount" cssClass="field-error" />
    </div>

    <button type="submit" name="_eventId_continue">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form:form>
```

Key details:

- `modelAttribute="bookingForm"` links the form to the view-state's model.
- `path` refers to a property on the form object, not an arbitrary HTML element name.
- `action="${flowExecutionUrl}"` posts the form back to the current flow execution URL.
- Button name `_eventId_continue` triggers event `continue`; `_eventId_cancel` triggers event `cancel`.
- `form:errors` displays binding/validation errors for the property via Spring MVC view integration's binding status.

If using plain HTML, you can submit events using input names following `_eventId_<eventId>`. Keep event names matched with transition `on` attributes. Never hardcode execution URLs or execution keys in views; use the flow-provided attributes so requests resume the right execution.

## 4. Property Binding and Allowlisting

Spring Web Flow lets you configure a `<binder>` inside `view-state` to specify exactly which properties may be bound. This is an important way to restrict the data surface clients can update.

```xml
<view-state id="enterDetails"
            view="booking/details"
            model="bookingForm">
    <binder>
        <binding property="guestName" required="true" />
        <binding property="checkIn" required="true" />
        <binding property="guestCount" required="true" />
    </binder>

    <transition on="continue" to="review" />
    <transition on="cancel" to="cancelled"
                bind="false" validate="false" />
</view-state>
```

The binder declares which properties the view is allowed to bind. For sensitive fields like `ownerId`, `approved`, `totalPrice`, `paymentStatus`, or user roles, never include them in the binding list merely because they exist on the object. Those values must be determined by the server and enforced in the service/domain layer.

`required="true"` in a binding declaration marks the property as required by the binder configuration. It does not replace full business validation, such as checking valid dates, count bounds, or booking availability.

If the application omits an explicit binder, the default binding scope depends on version mechanisms and configuration. To avoid accidentally allowing overly broad binding, explicitly define allowed properties for forms with sensitive data and verify with integration tests.

## 5. Type Conversion and Data Formatting

HTML forms send data as strings. Java models may use `LocalDate`, `BigDecimal`, enums, or numeric types. Binding needs converters/formatters to parse strings into the target types and format values when rendering views.

For instance, a date field may appear in the form formatted as `yyyy-MM-dd` and convert into a `LocalDate`. For currency, consider locale, decimal separators, and rounding rules. Avoid writing ad-hoc date or money parsing in controllers when Spring's `ConversionService`/Formatters can handle it consistently.

In a Spring Web Flow application, a conversion service can be configured through flow builder services; Spring MVC integration can also reuse MVC formatter/converter configuration. Make sure both sides use consistent rules so displayed values and bound values do not unexpectedly diverge.

When conversion fails, the model does not receive an invalid typed value and a binding error is recorded in the error context for display. For example, `"abc"` cannot be converted into a guest count. Users should see a clear message and the flow must remain on the view state so they can correct it.

## 6. Displaying Binding and Validation Errors in MVC Views

Spring form tags support per-property error rendering. `form:errors` can sit right beneath an input so users know which field to fix. General form errors can be presented in a summary banner via the application's message mechanism.

Example:

```jsp
<form:form modelAttribute="bookingForm"
           action="${flowExecutionUrl}"
           method="post">
    <form:errors path="*" cssClass="form-error-summary" />

    <form:label path="guestName">Guest Name</form:label>
    <form:input path="guestName" />
    <form:errors path="guestName" cssClass="field-error" />

    <button type="submit" name="_eventId_continue">Continue</button>
</form:form>
```

When view-state validation fails, the transition does not execute; the current view re-renders with the model and error messages. This keeps the multi-step form experience seamless. Error messages should guide the user to fix their input without exposing stack traces, class names, or internal system details.

If using Thymeleaf or another view technology, error rendering follows that view's integration. The principle remains the same: the model and errors are provided in the render context, the view associates errors with their fields, and the flow decides whether advancing is allowed.

## 7. Per-Event Binding and Validation

A single view can have multiple buttons with different semantics. Event `continue` needs binding and validation; `back` may bind to preserve edits while skipping validation; `cancel` can skip both binding and validation.

```xml
<view-state id="enterDetails"
            view="booking/details"
            model="bookingForm">
    <transition on="continue" to="review"
                bind="true" validate="true" />

    <transition on="back" to="chooseOptions"
                bind="true" validate="false" />

    <transition on="cancel" to="cancelled"
                bind="false" validate="false" />
</view-state>
```

| Event | Binding | Validation | Expected outcome |
|---|---:|---:|---|
| `continue` | Yes | Yes | Moves to review only when data is valid |
| `back` | Yes | No | Preserves newly entered values and returns to previous step |
| `cancel` | No | No | Ignores submitted edits and takes the cancel branch |

`bind="false"` does not wipe the existing model or revert already saved data; it simply skips view binding for that transition. `validate="false"` does not bypass authorization or service-level business checks. Actions like canceling a booking must still verify permissions and resource state.

## 8. MVC Views and Flow Scope Have Different Lifecycles

The model passed to a view is the data needed for rendering and binding at the current state. `flowScope` lives for the duration of a single flow execution, retaining drafts across requests. `requestScope` exists only for the request currently being processed. An HTTP session can hold multiple executions and multiple browser tabs for the same user.

| Component | Role | Used for |
|---|---|---|
| `view-state` model | Object bound and rendered by the current view | Form objects like `bookingForm` |
| `requestScope` | Temporary data for the current request | Display flags or notices used only for this render |
| `flowScope` | Data bound to a single flow execution | Multi-step drafts and data shared across states |
| `conversationScope` | Data shared across a parent/subflow conversation | Information shared among related flows |
| HTTP session | State tied to the user's HTTP session | Locale or session preferences per application design |

Avoid storing a shared attribute like `currentBooking` in the HTTP session if multiple tabs can run independent booking flows. Each execution should keep its own model/draft in the appropriate scope. When the flow ends, durable data must be persisted to a repository/domain model rather than relying on view models or flow scope.

## 9. Integrating MVC Views with Spring Security

A form submitting a flow event is an HTTP POST and must comply with the application's request protection rules. When Spring Security enables CSRF protection, views must submit the token in the manner required by Spring Security and the view technology in use. Never disable CSRF just to make flow forms work.

Key guidelines:

- Keep the form action pointing to `${flowExecutionUrl}` so the right execution continues.
- Ensure the CSRF token renders inside the form per Spring Security configuration.
- Never treat a flow execution key as proof of authentication or authorization.
- Check record access rights in the service/domain layer for every operation.
- Restrict bindable properties via `<binder>`/form DTOs; never bind admin or server-derived fields.
- Never put sensitive data into hidden inputs merely to retain state across views.

The flow orchestrates the journey, while Spring Security authenticates and authorizes requests. These mechanisms complement each other without replacing one another.

## 10. Testing Models and Binding in MVC Views

Tests should verify that the model is exposed under the expected name, fields bind properly, events reach the flow, and errors display when data is invalid. You can combine flow execution tests with MVC view/rendering tests.

| Scenario | What to verify |
|---|---|
| Initial `view-state` render | `bookingForm` model attribute is present and view resolver locates the right view |
| Submit valid `continue` | Form fields bind and flow moves to `review` |
| Submit wrong data type | Binding error is recorded and current view re-renders |
| Validation failure | Transition is blocked and field/global errors render properly |
| Submit `cancel` | Binding does not overwrite the model from form payload per transition config |
| Submit event with no matching transition | Flow handles invalid event per policy without mis-transitioning |
| Binder receives non-allowlisted field | Field is ignored or rejected per binder configuration |
| Two executions in same session | Models and flow scopes remain isolated across tabs |
| Missing or invalid CSRF token | Security layer rejects the request per policy |

Spring Web Flow provides test support to start flows, send events, and inspect states/models. Spring MVC also provides tools for controller and view integration testing. Exact APIs depend on version. Include integration tests for actual forms or view templates to confirm `modelAttribute`, `path`, event parameters, and error rendering work together.

Example test assertions (pseudocode):

```java
// Valid form: continue event moves flow to review.
assertThat(flow.currentState()).isEqualTo("review");
assertThat(flow.flowScope().get("bookingForm").getGuestName())
        .isEqualTo("Lan");

// Type error or validation error: flow stays on enterDetails.
assertThat(invalidFlow.currentState()).isEqualTo("enterDetails");
assertThat(invalidFlow.messageContext().hasErrorMessages()).isTrue();
```

This pseudocode illustrates what to assert; sending requests, reading the model, and checking message contexts must use the test APIs of your active version. Test services separately to verify authorization and business rules independently of whether calls originate from an MVC view or another caller.

## 11. Common Integration Mistakes

### Model Name Mismatch

`view-state model="bookingForm"` while the JSP uses `modelAttribute="booking"`. Spring form tags cannot locate the expected model or fail to build binding status. Keep model names consistent between the flow definition and the view.

### Form Sends the Wrong Event

A submit button is named `_eventId_next` while the flow declares `on="continue"`. The flow finds no matching transition. Event names in HTML must match transitions exactly.

### Hardcoding the Flow Execution URL

The execution URL can contain continuation identifiers that change on each request. Use the flow-provided `${flowExecutionUrl}` instead of constructing URLs manually.

### Binding Directly to Domain Entities

A form payload can include properties not rendered in the UI. Use form DTOs and binder allowlists, then transfer allowed values to domain objects via a service.

### Treating MVC Model as Flow State

A request-scoped rendering model is not meant to hold multi-step state. Data needed across requests must live in flow scope or an appropriate store.

### Missing Converters or Formatters

Dates, currencies, or enums may render nicely yet fail on bind due to format mismatches. Configure conversion services and formatters consistently between flow and MVC, and test both rendering and submission.

### Running Validation Only in Controllers

Flows may bypass the controller method expected for individual steps. Place validation on transitions/view-states or in the service/domain layer as appropriate; do not rely on a controller handler that never participates in flow requests.

## 12. Checklist When Building MVC Views for Flows

Before finalizing a `view-state`, check:

1. The flow is registered and requests route properly through `FlowHandlerMapping`/`FlowHandlerAdapter`.
2. The `view-state` has a valid model initialized in the proper scope.
3. `modelAttribute` on Spring form tags matches the model name in the flow definition.
4. Each input's `path` matches a valid property on the form object.
5. The form action uses `${flowExecutionUrl}` and submit buttons send exact `_eventId_<eventId>` names.
6. The binder allows only necessary fields; sensitive fields remain server-managed.
7. Converters, formatters, and validation are configured consistently.
8. Binding and validation errors render clearly in the view.
9. Back, Continue, and Cancel have appropriate binding/validation policies.
10. CSRF and authorization are enforced at the proper layers.
11. Tests cover rendering, submission, binding errors, validation errors, and concurrent executions.

## Conclusion

In Spring MVC integration, a `view-state`'s model is exposed to the view so Spring form tags or another view technology can render and bind data. Forms post to `${flowExecutionUrl}` with event `_eventId_<eventId>`; Spring Web Flow receives the request, binds according to the binder and transition, runs validation, and only then transitions states. `FlowHandlerMapping` and `FlowHandlerAdapter` connect MVC requests to `FlowExecutor`, while view resolvers render the view.

Keep model names consistent, use form DTOs and binder allowlists, configure converters/formatters with clear error messages, and control binding per event. Flow scope manages multi-step drafts; the service/domain layer remains responsible for authorization, invariants, and durable persistence. This division lets you leverage the Spring MVC ecosystem while keeping multi-step journeys clear and testable.
