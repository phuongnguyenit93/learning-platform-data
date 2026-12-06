# The JSF Lifecycle and Its Boundary with the Flow Lifecycle

In the **JSF Integration** chapter, it is essential to understand that a JSF screen and a Spring Web Flow flow have two related yet distinct lifecycles. JSF processes the component tree, data conversion, validation, model updates, and UI rendering within each HTTP request. Spring Web Flow manages the business journey through states, events, and transitions; a flow execution can span many requests until it reaches an end state.

In **SPRING_WEB_FLOW**, coordinating both lifecycles enables multi-step forms to work properly: JSF handles form processing, while Web Flow decides when the user moves to the next step. This lesson uses a reservation details screen to trace a render, a postback, a validation error, and an actual transition.

## 1. Two lifecycles serving two purposes

JSF is a component-based UI framework. Each JSF request passes through several phases to restore the component tree, read parameters, convert and validate data, update the model, and invoke actions. JSF then renders the full or partial view.

Spring Web Flow is a process orchestrator. A flow definition describes states; a `view-state` displays a screen, events from the user can trigger transitions, and an `end-state` ends the flow. The flow executor receives requests, resumes the flow execution, and persists state so subsequent requests can continue.

| Aspect | JSF Lifecycle | Spring Web Flow Lifecycle |
|---|---|---|
| Unit of management | A single JSF request/view processing cycle. | A flow execution spanning multiple requests. |
| Primary state | `FacesContext`, `UIViewRoot`, component tree, view state, and backing bean data. | Flow execution, current state, flow variables, and flow scopes. |
| Data processing | Convert, validate, and update models from component inputs. | Bind `view-state` models and coordinate actions/transitions per events. |
| Navigation | JSF action outcomes and navigation handler. | Events matched against transitions of the current state. |
| Termination | Request ends once response is rendered. | Flow ends when reaching an end state or terminated by execution management. |

A JSF postback does not mean the flow changed state. It is merely a request submitting a view again. The flow changes state only when an event is fired and a matching transition is selected.

## 2. JSF phases within a single request

A full JSF request normally runs through six phases in order:

1. **Restore View:** restores the prior view's component tree or builds a new view on the initial request.
2. **Apply Request Values:** reads browser-submitted values into components and queues component events.
3. **Process Validations:** converts data types and runs component validators.
4. **Update Model Values:** writes valid values from components into models or backing beans.
5. **Invoke Application:** invokes action methods and processes application events.
6. **Render Response:** generates the HTML response or partial response for AJAX.

If conversion or validation fails, JSF flags errors, skips the normal model-update and action-invocation phases, and jumps to Render Response to re-display the view with error messages. Because the action was not invoked, the flow navigation event usually has not fired either. That is why an invalid form stays on the current screen.

```mermaid
flowchart TD
    A[Restore View] --> B[Apply Request Values]
    B --> C[Process Validations]
    C --> D{Conversion or validation error?}
    D -->|Yes| R[Render Response with errors]
    D -->|No| E[Update Model Values]
    E --> F[Invoke Application]
    F --> G{Action outcome matches transition?}
    G -->|Yes| H[Web Flow processes event and changes state]
    G -->|No| I[Keep view or handle JSF navigation]
    H --> J[Render view of current state]
    I --> J
```

The diagram shows the typical path when using JSF with Web Flow. The concrete integration uses Web Flow's navigation handler and view factory to translate JSF outcomes into flow events.

## 3. Lifecycle of a flow execution

A flow has its own lifecycle and is not recreated just because JSF re-renders a view. A simple journey can proceed as follows:

1. The browser opens the flow URL; the flow executor creates a new flow execution.
2. The flow enters its initial state, typically a `view-state`.
3. The JSF-integrated view factory renders that state's page.
4. The user submits the form; JSF restores the view and runs request phases.
5. If the form is valid, the action outcome becomes a flow event. Web Flow finds a transition whose `on` matches the event and moves to the target state.
6. The flow executor saves execution state so the next request can resume.
7. When the flow reaches an `end-state`, the execution ends and no longer accepts events as an active flow.

Reservation flow example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="booking" class="com.example.booking.BookingForm" />

    <view-state id="enterDetails" view="bookingDetails.xhtml" model="booking">
        <transition on="continue" to="reviewBooking" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="reviewBooking" view="bookingReview.xhtml">
        <transition on="confirm" to="completed" />
        <transition on="back" to="enterDetails" />
    </view-state>

    <end-state id="completed" view="bookingConfirmation.xhtml" />
    <end-state id="cancelled" view="bookingCancelled.xhtml" />
</flow>
```

`enterDetails` and `reviewBooking` are flow states. `bookingDetails.xhtml` and `bookingReview.xhtml` are the JSF views rendered in those respective states. The `continue` transition is chosen only when the JSF action emits an outcome of the same name and the request passes validation.

## 4. From JSF action outcome to flow event

In Spring Web Flow's JSF integration, a component's action outcome can serve as the event ID. For example, an action method returns `"continue"`; Web Flow's navigation handler receives that outcome and matches it with `transition on="continue"` in the active view state.

```xhtml
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="http://xmlns.jcp.org/jsf/html">
<h:head>
    <title>Reservation Details</title>
</h:head>
<h:body>
    <h:form id="bookingForm">
        <h:panelGrid columns="3">
            <h:outputLabel for="customerName" value="Full name" />
            <h:inputText id="customerName"
                         value="#{flowScope.booking.customerName}"
                         required="true"
                         requiredMessage="Please enter your full name." />
            <h:message for="customerName" />
        </h:panelGrid>

        <h:commandButton id="continue"
                         value="Continue"
                         action="continue" />
        <h:commandButton id="cancel"
                         value="Cancel"
                         action="cancel"
                         immediate="true" />

        <h:messages globalOnly="true" />
    </h:form>
</h:body>
</html>
```

In this example, `flowScope.booking.customerName` is a model property held in flow scope. JSF reads the value into the component, validates it, and updates the property when the request is valid. Action outcome `continue` triggers the matching transition. JSF namespace syntax and view declarations depend on the JSF version in use; align `javax.*` or `jakarta.*` namespaces with your runtime version and integration library.

If the application uses an action method instead of a static outcome, the method can return an event string:

```java
@Named
@RequestScoped
public class BookingActions {

    public String continueBooking() {
        return "continue";
    }

    public String cancelBooking() {
        return "cancel";
    }
}
```

```xhtml
<h:commandButton value="Continue"
                 action="#{bookingActions.continueBooking}" />
```

Action methods should only decide navigation outcomes or invoke operations appropriate to their role. Critical business changes should live in Spring-managed services with transactions at business boundaries. The flow remains responsible for selecting the next state.

## 5. JSF validation vs. flow validation

JSF can validate data directly on components via `required`, converters, and validators. For instance, `required="true"` blocks the action if the field is left empty. Errors are stored in the JSF request context and displayed using `<h:message>` or `<h:messages>`.

Spring Web Flow can also bind the `view-state` model and run validation per flow or model configuration. Both validation layers can coexist, but responsibilities should be separated:

- JSF validation suits UI-layer input checks, type conversion, and component-bound messages.
- Server-side business validation must be enforced in the flow/service, even when requests do not arrive from the normal JSF UI.
- Services must still verify critical invariants right before persisting data, because data can change between rendering the form and user confirmation.

When JSF validation fails, the action outcome is not emitted and the flow stays on the view state. When JSF validation passes yet flow business validation fails, Web Flow can also keep the user on the current view state and show matching messages. Never rely solely on client-side or JSF component validation to protect data integrity.

## 6. Why does the Cancel button often use `immediate="true"`?

A form with required fields can prevent users from cancelling before filling in inputs. On a Cancel button, we usually want to skip validation and model updates and immediately fire the `cancel` event:

```xhtml
<h:commandButton value="Cancel"
                 action="cancel"
                 immediate="true" />
```

`immediate="true"` causes the action event to be processed earlier in the JSF lifecycle, typically during Apply Request Values. Thus JSF does not wait for Process Validations and Update Model Values like a normal submit. This is ideal when cancelling does not need the newly typed input values.

Do not put `immediate="true"` on a Save or Continue button if new form values must be validated and applied to the model before the action runs. If the action runs too early, the flow could transition with stale model values.

In the flow definition, you can skip flow validation on a cancel transition if business behavior requires it:

```xml
<view-state id="enterDetails" view="bookingDetails.xhtml">
    <transition on="continue" to="reviewBooking" />
    <transition on="cancel" to="cancelled" validate="false" />
</view-state>
```

`immediate="true"` controls JSF phases; `validate="false"` controls Web Flow transition validation. They operate at two different layers. Using only one of them does not disable checks at the other layer.

## 7. Distinguishing JSF view scope from Web Flow view scope

Scope names across the two frameworks can be confusing. JSF manages backing beans and view state over the lifetime of a JSF view. Spring Web Flow manages data over the lifetimes of flow states and flow executions.

| Scope | Lifecycle | When to use |
|---|---|---|
| JSF `@ViewScoped` | Bean tied to a JSF view and can survive postbacks of that view; ends with the JSF view lifecycle. | Keeping UI state or data supporting postbacks on the same page. |
| Web Flow `viewScope` | Data tied to the flow's active view state; ends when the flow leaves that state. | Holding data needed only within one step of a flow journey. |
| Web Flow `flowScope` | Persists across the flow execution, spanning multiple view states. | Holding drafts or business models needed across multiple steps. |
| Web Flow `conversationScope` | Shared across a conversation covering a top-level flow and its subflows; ends when the conversation ends. | Data genuinely needing to be shared across related flow executions. |
| JSF `FacesContext` and request scope | Exists only within the current request. | Accessing request info, messages, and component tree during current processing. |

A JSF postback can remain inside the same flow view state. Conversely, when the flow transitions to another state, the flow's view state changes even though the application still uses JSF to render. Do not treat JSF `@ViewScoped` and Web Flow `viewScope` as the same store; pick the scope based on which framework owns the data and its required lifetime.

## 8. AJAX and partial lifecycle

JSF AJAX allows submitting part of a form and re-rendering selected components rather than reloading the entire page. The `execute` attribute specifies which components participate in request processing; `render` specifies which components update in the response.

```xhtml
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="http://xmlns.jcp.org/jsf/html"
      xmlns:f="http://xmlns.jcp.org/jsf/core">
<h:form id="emailForm">
    <h:inputText id="email" value="#{flowScope.booking.email}" />
    <h:message id="emailMessage" for="email" />
    <h:messages id="messages" />

    <h:commandButton value="Check Email" action="checkEmail">
        <f:ajax execute="@form" render="email emailMessage messages" />
    </h:commandButton>
</h:form>
</html>
```

The `checkEmail` event is sent only when the action is invoked and its outcome is handled by Web Flow. An AJAX request that merely updates components does not automatically mean the flow changed state.

When an AJAX action triggers a transition to another state, Web Flow must render the new view or response suited to the configured JSF integration. Do not assume any component can still be partially updated after the flow has left the old view state; the rendered target must exist in the new view and fit a partial response.

## 9. When a flow ends or a request is interrupted

JSF ends its request-processing lifecycle once the current response is built. A flow execution can remain alive afterward waiting for the next request. When the flow reaches an end state, Web Flow terminates the execution; the JSF request rendering the final page still completes normally.

If the user closes the tab or the HTTP session expires, the flow may never receive another event to reach an end state. Do not rely on JSF `@PreDestroy` or view-destruction callbacks to perform all flow business cleanup. Use normal flow termination logic for resources tied to an end state, and TTLs or independent cleanup jobs for external resources that might remain if a session is lost.

After a flow ends, a postback from an old page cannot resume the finished flow execution. The application must handle invalid executions cleanly by showing an informative message or letting the user start a new journey. Never try to dispatch events into an already terminated flow.

## 10. Testing the boundary between JSF and the flow

Tests should verify both JSF behavior and Web Flow orchestration results:

| Scenario | Check on JSF side | Check on Web Flow side |
|---|---|---|
| Open first screen | View and component tree render. | Execution enters the expected `view-state`. |
| Valid submit | Convert/validate succeed, model updates, action runs. | Outcome becomes an event and transition moves to the right state. |
| Required field left empty | JSF message created, action does not run. | Flow stays in current state. |
| Unconvertible value | Converter reports error and view re-renders. | Normal navigation event does not fire. |
| Click Cancel on incomplete form | `immediate` allows cancel action to run in early phase. | `cancel` event routes to cancel branch; transition can skip flow validation. |
| AJAX validating a field | Only executed/rendered components process and update. | Transitions only if action outcome emits a flow event. |
| Flow ends | JSF renders final result page. | Execution reaches end state and accepts no further events. |

You can test flows using Spring Web Flow test support and `MockExternalContext` to verify states/events without a browser. For the JSF component tree, converters, validators, and AJAX rendering, add JSF-layer tests matching your application version. The two test groups complement each other: flow tests protect the state graph, while JSF tests protect how forms actually process data.

## 11. Common errors

| Symptom | Causes to check |
|---|---|
| Clicking Continue leaves flow on same state | JSF validation failed, action not invoked, outcome mismatches `transition on`, or navigation handler not wired properly. |
| Model still holds old values | Request never reached Update Model Values, component excluded from `execute`, or wrong binding expression. |
| Cannot cancel when required field is blank | Cancel button missing `immediate="true"`, or cancel transition still runs unwanted validation. |
| Cancel still saves new form data | Cancel action ran early yet code depended on updated model; avoid reading new form data in cancel branch. |
| JSF view scope loses data across flow steps | JSF bean lives only for the view; data spanning multiple flow states belongs in flow scope or persistent storage. |
| AJAX updates components but does not advance flow | Request only ran partial lifecycle without emitting an action outcome matching a transition. |
| Postback from old page fails after completion | Flow execution has ended or session expired; a new flow must be started. |

When debugging, identify which JSF phase stopped the request, whether the action method ran, what outcome was returned, and which state the flow is in. Do not start by editing transitions if JSF validation blocked the action earlier.

## 12. Practice

Build a reservation flow with an entry screen, a review screen, and a final result page using JSF.

1. Declare `view-state` `enterDetails` with a model in `flowScope` and view `bookingDetails.xhtml`.
2. Create a JSF form with a required field, a message component, and action outcome `continue`.
3. Submit valid input; confirm JSF updates the model before Web Flow moves to `reviewBooking`.
4. Submit without a full name; confirm JSF displays an error, the action does not run, and the flow remains on `enterDetails`.
5. Add a Cancel button with `immediate="true"` and a `cancel` transition with `validate="false"`; test cancelling while the form is empty.
6. Add an AJAX action to validate email; confirm partial rendering does not change state unless an event fires.
7. Complete the flow and try submitting a postback from the old page; confirm the application handles the finished execution safely.

You have completed this lesson when you can distinguish the six JSF phases from Web Flow states/transitions, explain why validation can block events, and choose the right scope for UI state versus data that must span the entire journey.
