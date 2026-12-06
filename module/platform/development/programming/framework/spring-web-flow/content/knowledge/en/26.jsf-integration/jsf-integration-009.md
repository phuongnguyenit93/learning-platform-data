# Navigating via Action Outcomes and Component Events

When using JSF as the view technology for Spring Web Flow, users interact with components such as `h:commandButton`, `h:commandLink`, inputs, and Ajax behaviors. JSF fires events during the request-processing lifecycle; an action method can return an outcome string. Inside a Spring Web Flow `view-state`, that outcome is used as an event for the flow to pick the next transition.

To navigate properly, distinguish three concepts: JSF component events, the outcome returned by an action method, and the event the flow uses to find a transition. They are related yet not identical. A component fires an event when the user interacts; an action method returns an outcome; Spring Web Flow's JSF integration translates the outcome into a flow event. The flow definition decides the next state.

## 1. The role of action outcomes in a flow

In JSF, a command component's `action` attribute points to an action method or a static outcome. Action methods normally return a `String`. When the page is rendered by a Spring Web Flow `view-state`, this outcome becomes an event handled by the flow.

For example, the user clicks Continue and the action method returns `continue`:

```java
public class BookingActions {

    public String continueBooking() {
        return "continue";
    }

    public String cancelBooking() {
        return "cancel";
    }
}
```

The flow declares transitions with matching events:

```xml
<view-state id="enterDetails" view="enterDetails.xhtml">
    <transition on="continue" to="prepareReview" />
    <transition on="cancel" to="cancelled" />
</view-state>
```

When the action method returns `continue`, the flow finds `transition on="continue"` and moves to `prepareReview`. When the action returns `cancel`, the flow moves to `cancelled`. The outcome string is the contract between the JSF page and the flow definition.

A component name such as `continueButton` or the ID of `h:commandButton` does not automatically become a flow event. The value used for navigation is the action outcome. Thus, if the method returns `continue` while the flow only declares `transition on="submit"`, the two sides do not match and the journey will not follow the expected transition.

## 2. Connecting command components to action methods

A Facelets page can bind data into flow scope and wire command components to action methods:

```xml
<h:form id="bookingForm">
    <h:panelGrid columns="2">
        <h:outputLabel for="email" value="Email" />
        <h:inputText id="email"
                     value="#{flowScope.booking.email}"
                     required="true" />

        <h:outputLabel for="phone" value="Phone" />
        <h:inputText id="phone"
                     value="#{flowScope.booking.phone}" />
    </h:panelGrid>

    <h:message for="email" />
    <h:messages globalOnly="true" />

    <h:commandButton id="continueButton"
                     value="Continue"
                     action="#{bookingActions.continueBooking}" />

    <h:commandButton id="cancelButton"
                     value="Cancel"
                     immediate="true"
                     action="#{bookingActions.cancelBooking}" />
</h:form>
```

In this example, `bookingActions` is a JSF/Spring-managed bean that can have services injected if needed. `flowScope.booking` is the active flow's data, displayed and updated via EL in the view. The Continue button returns outcome `continue`; the Cancel button returns outcome `cancel`.

The flow definition must declare a `view-state` with the corresponding view. Bean names, scopes, and bean registration depend on the application's JSF/Spring setup; what matters is that JSF can invoke the action method and its outcome matches a flow transition.

Do not use an arbitrary outcome sent directly from the browser. Outcomes should be decided by a server-side action method or a static value declared in the view. Users can tamper with requests, yet they must never be able to jump to an arbitrary flow state by editing a parameter.

## 3. Distinguishing action from actionListener

JSF provides two common attributes on command components:

| Attribute | Typical signature | Purpose |
|---|---|---|
| `action` | Method returning `String` or static outcome | Returns a navigation outcome; inside a Spring Web Flow `view-state`, the outcome becomes a flow event |
| `actionListener` | Method taking `ActionEvent` and returning `void` | Reacts to component events, reads component info, or updates state supporting processing |

Example:

```java
import jakarta.faces.event.ActionEvent;

public class BookingActions {

    public void recordContinueClick(ActionEvent event) {
        // Record the interaction or update required UI state.
    }

    public String continueBooking() {
        return "continue";
    }
}
```

```xml
<h:commandButton value="Continue"
                 actionListener="#{bookingActions.recordContinueClick}"
                 action="#{bookingActions.continueBooking}" />
```

`actionListener` is used for component event handling; it does not return a navigation outcome. `action` is what returns the event string the flow uses to pick a transition. If a listener modifies a property, the action method can read that property and decide the outcome, but never confuse a listener's behavior with a flow event.

The example above uses the `jakarta.faces` package of modern Jakarta Faces. Legacy JSF applications on Java EE may need `javax.faces.event.ActionEvent`; use the namespace matching your running JSF version.

## 4. Common component event types

JSF emits various event types depending on the component and user action:

| Event | Source | Typical use | Automatically selects a flow transition? |
|---|---|---|---|
| `ActionEvent` | Command button or command link | Handling form submission or command triggers | The outcome of the command's action method can become a flow event |
| `ValueChangeEvent` | Input whose value changed | Reacting when a selection or input value changes | Does not automatically become a flow event just because a value changed |
| `AjaxBehaviorEvent` | Component with `f:ajax` | Handling Ajax interactions or partial view updates | Ajax listeners are component events; flow navigation requires an action outcome or matching integration mechanism |
| `PhaseEvent` | JSF lifecycle | Observing a phase of the request lifecycle | Not a user-selected navigation event |

For instance, when the user selects a country, a `ValueChangeListener` can update the province/city list. That is behavior within the current screen. When the user clicks "Continue", the action method returns `continue` so the flow moves to the next state.

Do not attach flow navigation to every input listener. Doing so lets a small change in a form pull the user off the view before completing their data. Only use action outcomes as flow events when the action genuinely represents a navigation step in the journey.

## 5. How the JSF lifecycle affects emitting flow events

When a command component is submitted, JSF processes the request through its main phases:

1. **Restore View:** restores the view's component tree.
2. **Apply Request Values:** reads submitted values and detects the activated component.
3. **Process Validations:** converts and checks data using converters, validators, and component constraints.
4. **Update Model Values:** writes valid values into bound models.
5. **Invoke Application:** invokes action listeners and action methods per the JSF lifecycle.
6. **Render Response:** renders the view or appropriate response.

On a normal submit, the action method runs after validation and model updates finish. If an input is invalid, JSF normally skips invoking the action and re-renders the view with error messages. Because the action method is never called, no outcome is returned and the flow does not receive the navigation event.

This is why a form with errors remains in the current `view-state`. The user can fix the data and resubmit, and only when validation passes does the action method return the outcome for the flow to advance.

## 6. Using immediate for actions that skip validation

The `immediate="true"` attribute causes a component's event to be processed earlier in the JSF lifecycle. A common case is a Cancel or Back button: users can leave the form even if required fields are still incomplete.

```xml
<h:commandButton value="Back"
                 immediate="true"
                 action="#{bookingActions.back}" />
```

The `back` action can return outcome `back`, mapped by the flow to the matching transition. This fits actions that do not need newly entered values and should not be blocked by form validation.

Do not enable `immediate` on the primary submit button just to dodge validation errors. When an action runs early, the model may not yet hold new values and standard checks may be skipped. If the action needs newly entered form data, let the lifecycle run in normal order or design a suitable workflow.

Nor is `immediate` an authorization mechanism. Whether the user clicks Cancel or Back, services must still verify permissions and business preconditions before any operation with side effects.

## 7. Using action outcomes to coordinate business steps

An action method can simply return an event, while business services are invoked in an `action-state` or flow-bound action. This keeps view beans thin and decouples business rules from JSF.

Example flow moving from a form to a state preparing the review screen:

```xml
<view-state id="enterDetails" view="enterDetails.xhtml">
    <transition on="continue" to="prepareReview" />
    <transition on="cancel" to="cancelled" />
</view-state>

<action-state id="prepareReview">
    <evaluate expression="bookingService.prepareReview(flowScope.booking)"
              result="flowScope.review" />
    <transition to="reviewBooking" />
</action-state>

<view-state id="reviewBooking" view="reviewBooking.xhtml">
    <transition on="confirm" to="confirmBooking" />
    <transition on="back" to="enterDetails" />
</view-state>
```

`continueBooking()` returns `continue`; the flow takes the transition and calls `bookingService.prepareReview(...)`. The service can validate business data, load needed details, and return a DTO for the review screen. If business checks forbid continuing, the flow can use a well-defined event or exception handling mechanism to return to the view and show a message.

Do not let a JSF backing bean choose physical view names directly or drive the entire state machine itself. Beans serve component interaction; the flow defines step ordering; services enforce business rules.

## 8. Action outcomes must match transitions

An outcome is part of the contract between the view and the flow. Use short, stable names expressing user intent or action results.

| Action outcome | Transition in `view-state` | Meaning |
|---|---|---|
| `continue` | `<transition on="continue" to="prepareReview" />` | User wants to proceed to review step |
| `back` | `<transition on="back" to="enterDetails" />` | Return to details entry step |
| `cancel` | `<transition on="cancel" to="cancelled" />` | Cancel the journey |
| `confirm` | `<transition on="confirm" to="confirmBooking" />` | Confirm the operation |

Do not use component IDs like `form:continueButton` as a navigation contract without a concrete reason. Component IDs can change when form layout or naming containers change; action outcomes form a clearer contract.

If multiple buttons invoke one method, the method may determine the action from component context or valid parameters. However, separate navigation buttons are usually easier to maintain with dedicated action methods and clear outcomes. Never accept transition names straight from request parameters to jump states arbitrarily.

When an outcome has no matching transition, the flow cannot take the desired branch. Check the exact outcome returned by the action, verify case sensitivity, and confirm the transition belongs to the active `view-state`. Do not assume an application-wide JSF navigation rule will substitute for a flow transition.

## 9. Combining Ajax and component events

`f:ajax` enables processing part of a form without re-rendering the entire page. For example, selecting customer type can reveal business registration fields:

```xml
<h:selectOneMenu id="customerType"
                 value="#{flowScope.booking.customerType}">
    <f:selectItem itemValue="PERSON" itemLabel="Individual" />
    <f:selectItem itemValue="BUSINESS" itemLabel="Business" />
    <f:ajax event="change"
            execute="@this"
            render="businessFields" />
</h:selectOneMenu>

<h:panelGroup id="businessFields" layout="block">
    <!-- Fields displayed only when customer type is Business -->
</h:panelGroup>
```

Ajax behaviors serve in-view interactivity. The `change` event and its listener do not automatically mean the flow should change state. When the user completes the step, a command component can still emit outcome `continue` so the flow transitions.

For Ajax submits tied to flow navigation, test how the JSF integration handles partial responses and new states. Ensure required components are inside `execute`, regions needing updates are inside `render`, and the request carries the execution context. Avoid letting a partial request accidentally trigger a transition when the user is only changing a single field.

## 10. Validation and messages on JSF views

JSF has its own converters, validators, and messaging mechanism. When a component is invalid, messages can display via `h:message` for a single field or `h:messages` for the whole view. Spring Web Flow orchestrates transitions after the JSF lifecycle processes the action outcome.

```xml
<h:inputText id="email"
             value="#{flowScope.booking.email}"
             required="true"
             validatorMessage="Invalid email." />
<h:message for="email" />
<h:messages globalOnly="true" />
```

When validation fails, the normal action method is not invoked; hence the flow never receives outcome `continue`. The user stays on the `view-state` and sees the error. When validation passes, the action returns the outcome, the flow picks the transition, and service-level business checks can proceed.

UI validation does not replace server-side business checks. Services must re-verify authorization, state, and invariants before writing data, because requests can be crafted directly or data may have changed since the last render.

## 11. Testing action outcomes and component events

Test the action bean, JSF lifecycle, and flow transitions:

1. Call `continueBooking()` and verify the outcome is `continue`.
2. Submit the command button on the `view-state` and verify the flow moves to the state targeted by `transition on="continue"`.
3. Submit a form with validation errors and verify the action is not invoked, the flow stays on the `view-state`, and messages render.
4. Click a Cancel button with `immediate="true"` and verify the flow follows outcome `cancel` even when required fields are empty.
5. Trigger `ValueChangeEvent` or `AjaxBehaviorEvent` and verify only the expected view region updates without unintended flow transitions.
6. Return an outcome with no matching transition and verify the failure is caught in configuration or integration tests.
7. Verify action listeners run for component events without being mistaken for flow outcome sources.
8. Test multiple command components in the same form to confirm each button emits the right outcome.

Unit tests for action beans verify the returned `String`. Spring Web Flow/JSF integration tests must verify that component events actually pass through the JSF lifecycle, translate into flow events, and select the right transitions. Testing Java methods alone does not prove view and flow configurations align.

## 12. Common mistakes and fixes

- **Outcome does not match transition:** check the string returned by the action method and the transition's `on` attribute.
- **Using component ID as flow event:** distinguish the component ID from the outcome returned by `action`.
- **Expecting `actionListener` to return an outcome:** listeners normally return `void`; use `action` to return a navigation outcome.
- **Validation fails yet expecting action to run:** check the JSF lifecycle, converters, validators, and input messages.
- **Enabling `immediate` on primary submit:** the action can run before the model updates. Use it only for actions like cancel/back when appropriate.
- **Value change navigating the flow automatically:** use value change listeners for component updates; use action outcomes for intentional navigation steps.
- **Ajax request triggering an unintended transition:** inspect which component triggers the request, `execute` scope, and the invoked action.
- **Backing bean holding all business logic:** move business rules and transactions into services, leaving action beans to return flow outcomes.
- **Relying on JSF navigation rules instead of flow transitions:** inside a `view-state`, declare events and transitions explicitly in the flow definition.

## 13. Guidelines for practice

1. Use `action` to return an outcome representing a flow event; declare a transition with the same name in the `view-state`.
2. Use `actionListener`, `ValueChangeListener`, and Ajax listeners for component event handling, never assuming they act as flow navigation.
3. Remember that JSF validation and model updates occur before the action in a normal submit.
4. Use `immediate="true"` only for actions that should bypass form validation, typically cancel or back.
5. Let the flow orchestrate states and let services enforce business rules.
6. Keep outcomes stable, meaningful, and server-determined.
7. Test outcomes, transitions, validation failures, component events, and Ajax behavior in a real integrated setup.

In JSF integration, action outcomes are the direct bridge between user interactions and Spring Web Flow transitions. By distinguishing outcomes from component events, understanding the JSF lifecycle, and declaring matching transitions, JSF screens can participate cleanly in multi-step journeys while the flow retains orchestration and services retain business responsibility.
