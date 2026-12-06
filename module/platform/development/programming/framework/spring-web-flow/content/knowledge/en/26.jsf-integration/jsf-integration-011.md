# Handling Ajax and Component Updates Within the Same View State

In the **JSF Integration** chapter, this lesson shows how to use JavaServer Faces (JSF) Ajax to process part of a form and update UI components without leaving Spring Web Flow's active `view-state`. In the **SPRING_WEB_FLOW** module, states, events, transitions, and subflows model the multi-step journey; JSF supplies the component tree, binding, validation, and rendering mechanics. Ajax provides fast feedback within a step, while the flow changes state only when the user triggers a defined navigation action.

For example, the user is entering a shipping address. Upon leaving the postal code field, the application can validate the format and update both the error message and the estimated shipping fee preview. The user stays on the address screen; the flow has not yet moved to order review. Only when they choose "Continue" and the matching event is handled does a transition move the flow to another `view-state`.

## Distinguishing Ajax requests from flow transitions

A flow execution can handle many requests within the same `view-state`. Not every request needs to move the flow to a new state.

- **Ajax request within the same `view-state`:** JSF processes part of the component tree, updates the model if validation succeeds, and re-renders the specified regions. The flow stays in the current state.
- **Flow event:** an action such as `continue`, `cancel`, or `confirm` is sent so the flow runs a transition. The flow may switch to another state or end.
- **Full postback:** the browser submits the form and JSF runs the full request lifecycle; the result can re-render the entire view or be routed by Spring Web Flow per the event.

~~~mermaid
flowchart TD
    A["User is in view-state shipping"] --> B{"Action type"}
    B -->|"Enter / edit field"| C["JSF Ajax request"]
    C --> D["Execute selected components"]
    D --> E["Convert and validate"]
    E --> F{"Data valid?"}
    F -->|"Yes"| G["Update model and invoke listener"]
    F -->|"No"| H["Keep errors in JSF component state"]
    G --> I["Render selected components"]
    H --> I
    I --> J["Stay in view-state shipping"]
    B -->|"Continue"| K["Send flow event continue"]
    K --> L["Spring Web Flow processes transition"]
    L --> M["Transition to view-state review"]
~~~

The key point: Ajax partial rendering is part of the JSF lifecycle. It does not by itself trigger a flow transition. A listener can validate or recalculate data, yet without emitting a navigation event the flow stays in the active `view-state`.

## The Ajax lifecycle in JSF

A JSF Ajax request still passes through the JSF lifecycle phases, but only processes components listed in the `execute` attribute. Afterward, JSF renders only the components listed in `render`.

| Phase | What happens during an Ajax request |
|---|---|
| Restore View | Restores the active view's component tree |
| Apply Request Values | Reads submitted values for components in `execute` |
| Process Validations | Converts and validates the executed components |
| Update Model Values | Writes valid values into bound models |
| Invoke Application | Invokes matching listeners or actions if the lifecycle reaches this phase |
| Render Response | Builds the partial response for components in `render` |

If validation fails, JSF does not update the model with the invalid value and normally jumps to Render Response to show errors. The user's newly entered value may remain in component state for re-display even though the server-side model did not accept it.

Two key attributes:

- **`execute`** determines which components participate in request processing.
- **`render`** determines which components are returned in the partial response.

Common keywords include **`@this`** (the component firing the request), **`@form`** (the enclosing form), **`@all`**, and **`@none`**. Specific component IDs can also be listed. Keeping `execute` narrow avoids running unrelated validation; keeping `render` focused minimizes the HTML returned.

## Example: validating a postal code and updating a preview

Suppose a flow has a `shipping` `view-state`, with its model held in flow scope. The user enters a postal code; on blur, Ajax processes only that input and re-renders messages and the preview panel.

Abbreviated flow definition:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="shippingDraft"
         class="com.example.checkout.ShippingDraft" />

    <view-state id="shipping"
                view="shipping.xhtml"
                model="shippingDraft">
        <transition on="continue" to="review">
            <evaluate expression="shippingService.validateAndPrepare(
                flowScope.shippingDraft, messageContext)" />
        </transition>
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="review" view="review.xhtml">
        <transition on="editShipping" to="shipping" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
~~~

This definition establishes the boundary between the two steps. The `continue` event triggers the transition to `review`; Ajax requests within `shipping` only process view components. Exact validator details and conditions blocking transitions on error must match your Web Flow/JSF version and application integration.

A Facelets page can be declared as:

~~~xhtml
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="http://xmlns.jcp.org/jsf/html"
      xmlns:f="http://xmlns.jcp.org/jsf/core">
<h:head>
    <title>Shipping Address</title>
</h:head>
<h:body>
    <h:form id="shippingForm">
        <h:messages id="globalMessages" />

        <h:outputLabel for="postalCode" value="Postal code" />
        <h:inputText id="postalCode"
                     value="#{flowScope.shippingDraft.postalCode}"
                     required="true">
            <f:ajax event="blur"
                    execute="@this"
                    render="postalCodeMessage globalMessages shippingPreview" />
        </h:inputText>

        <h:message id="postalCodeMessage" for="postalCode" />

        <h:panelGroup id="shippingPreview" layout="block">
            <h:outputText value="Estimated shipping fee: " />
            <h:outputText
                value="#{flowScope.shippingDraft.estimatedShippingFee}" />
        </h:panelGroup>

        <h:commandButton id="continue"
                         value="Continue"
                         action="continue" />

        <h:commandButton id="cancel"
                         value="Cancel"
                         action="cancel" />
    </h:form>
</h:body>
</html>
~~~

When the input loses focus, `f:ajax` sends a request with `execute="@this"`. JSF processes `postalCode`, runs component conversion/validation, and updates the model if valid. `postalCodeMessage`, `globalMessages`, and `shippingPreview` re-render. Because the request does not emit `continue` or `cancel`, the user stays in `view-state` `shipping`.

When the user clicks Continue, action outcome `continue` maps to the flow's `transition on="continue"`. That is a navigation action, distinct from the blur Ajax request. Syntax and outcome mapping must match your JSF version and Spring Web Flow integration.

## Using a listener to recalculate dependent data

Some UIs recalculate data when a user changes a field. For example, postal code and delivery method may affect shipping cost. An Ajax listener can be attached to the component firing the request:

~~~xhtml
<h:selectOneMenu id="deliveryMethod"
                 value="#{flowScope.shippingDraft.deliveryMethod}">
    <f:selectItems value="#{shippingView.deliveryMethods}" />
    <f:ajax event="change"
            execute="@this"
            listener="#{shippingView.refreshQuote}"
            render="shippingPreview globalMessages" />
</h:selectOneMenu>
~~~

A JSF listener can accept `AjaxBehaviorEvent`:

~~~java
import jakarta.faces.event.AjaxBehaviorEvent;

public void refreshQuote(AjaxBehaviorEvent event) {
    shippingDraft.setEstimatedShippingFee(
            shippingService.calculateEstimate(shippingDraft));
}
~~~

The Java snippet uses the Jakarta Faces namespace. If a project runs JSF 2.x on Java EE, the corresponding import belongs to `javax.faces` instead of `jakarta.faces`. Use the namespace matching your deployed platform version. The `shippingView` bean must resolve via JSF EL and have access to the active draft; business services should be injected from the Spring container per the app's integration config.

Listeners should perform short, safely repeatable operations without committing final business state. If calling an external quoting service, handle timeouts/errors and never let a single blur trigger an irreversible transaction. Estimated values rendered back to the UI must still be verified on the server when the user confirms the order.

## Choosing the right execute scope

If a form has several required fields, setting `execute="@form"` on every blur can trigger validation on fields the user has not reached yet. That makes field-by-field interaction frustrating.

| Need | Recommended `execute` | Notes |
|---|---|---|
| Validate a single input | `@this` | Processes only the component firing Ajax |
| Recalculate from a few inputs | IDs of relevant inputs | Ensures all dependent values travel in the request |
| Validate entire form before review | `@form` | Appropriate when the user actively submits the form |
| Re-render a UI region only | `execute="@none"` where appropriate | No inputs processed; listener must not depend on new form values |

For example, if shipping cost depends on both `postalCode` and `deliveryMethod`, yet only `postalCode` is executed, the `deliveryMethod` read by the listener may still hold an old value if the user just changed it without an updating request. In that case, include both components in `execute` or use `@form` on an explicit recalculate action.

## Choosing the right render targets

`render` selects which parts of the component tree JSF serializes into markup in the partial response. Usually you render error messages, computed results, and regions directly dependent on the action taken.

Key points:

- Target components must exist in the component tree at render time. For conditionally displayed regions, wrap content inside a `panelGroup` that is always rendered so it has a stable ID.
- Relative IDs resolve within the nearest naming container. If a component is not found, use an absolute client ID starting with a colon and check the real form/table structure.
- Rendering a parent container updates all child components inside its markup; avoid listing redundant overlapping targets.
- When displaying an input's errors, render its `h:message` component and any `h:messages` summary area.
- Never mutate DOM content via JavaScript without keeping JSF's component tree in sync. Later requests can restore server state and overwrite ad-hoc DOM changes.

Example with components inside a form:

~~~xhtml
<h:panelGroup id="quotePanel" layout="block">
    <h:outputText value="#{flowScope.shippingDraft.estimatedShippingFee}" />
</h:panelGroup>

<h:commandButton value="Recalculate">
    <f:ajax execute="@form"
            listener="#{shippingView.refreshQuote}"
            render="quotePanel globalMessages" />
</h:commandButton>
~~~

If a target component sits inside another naming container, a relative ID may fail to resolve. Inspect the rendered HTML client IDs and naming container hierarchy instead of guessing IDs.

## Validation and messages in Ajax requests

Ajax does not bypass validation. When an input is inside `execute`, JSF still converts and validates it via converters, validators, and `required`. On error, the model is not updated with that value; message components must be in `render` so the user sees how to fix it.

You can use standard or custom validators:

~~~xhtml
<h:inputText id="postalCode"
             value="#{flowScope.shippingDraft.postalCode}"
             required="true"
             requiredMessage="Please enter a postal code">
    <f:validateRegex pattern="[0-9]{5,6}" />
    <f:ajax event="blur"
            execute="@this"
            render="postalCodeMessage globalMessages" />
</h:inputText>
<h:message id="postalCodeMessage" for="postalCode" />
~~~

In multilingual applications, validator messages should resolve from a resource bundle for the active locale. Partial rendering does not alter message-code or translation management rules. Tests should verify error codes, sources, and state preservation; translated text can be tested separately per locale.

If an Ajax request fails validation, a listener in Invoke Application normally does not run because the lifecycle short-circuits to Render Response to show errors. Do not assume a listener always runs when data is invalid. If processing must occur in all cases, design listeners and phases per the JSF API, and think carefully before using `immediate`, since it shifts event processing and can skip desired validation/model update phases.

## Preventing Ajax from accidentally triggering a transition

A common design mistake is using the same button or action for both updating a UI region and switching states. When the user only wants to preview shipping fees, the request must not emit an event moving the flow to `review`.

Separate user intent:

- Ajax blur/change: update or validate a subset of data inside the `view-state`.
- Recalculate button: run listener, render result region, return no navigation outcome.
- Continue button: emit `continue` so the flow validates the full step and transitions state.
- Cancel button: emit `cancel` so the flow handles the cancel branch.

If an Ajax action genuinely needs to navigate, treat it as an intentional flow event and test it separately. JSF partial responses and Web Flow navigation responses must be handled properly by your active integration; do not craft redirects or manipulate URLs inside a listener to mimic a transition.

## Relationship to flow states and data

Data bound via JSF normally lives in the model used by the `view-state`. When the model sits in `flowScope`, valid values survive leaving the `view-state` and returning within the same execution. However, an Ajax request only updates components in `execute`; fields outside that scope may not have been bound in the current request.

Never use Ajax to mutate the state machine directly. If a user's selection requires branching the flow, emit an explicit event and let a transition or `decision-state` handle it. If only a display region needs updating, keep the operation inside the `view-state` and re-render components.

Distinguish JSF component state from `flowScope` data. When validation fails, a component can hold a submitted/local value for re-display while the flow model retains its pre-request value. When navigating or resetting a form, test how component state and model state reset so stale values or cleared errors do not reappear.

## Testing Ajax within the same view-state

Tests must verify three things: JSF processes the right components, the partial response updates the right regions, and the flow does not change state unexpectedly.

An integration scenario:

1. Launch the flow and open the `shipping` `view-state`.
2. Send an Ajax blur with a malformed postal code.
3. Verify the response is a JSF partial response, the error message renders, and the flow remains on `shipping`.
4. Enter a valid code and send Ajax again.
5. Verify the model updates and the preview region re-renders.
6. Change the delivery method, verify the listener recalculates the fee, and confirm only the affected regions update.
7. Click Continue; confirm the flow emits `continue` and transitions to `review`.
8. Return to `shipping`; confirm `flowScope` data renders according to the application's data policy.

You can inspect partial request parameters such as `javax.faces.partial.ajax`, `javax.faces.source`, `javax.faces.partial.execute`, and `javax.faces.partial.render` in the request. In the response, check the `partial-response` XML for `<update>` elements targeting the right client IDs. These parameter names are JSF protocol details; avoid coupling business tests to full HTML strings or exact ordering.

| Scenario | Expected result |
|---|---|
| Input blur with valid value | Model updates; `view-state` unchanged |
| Input blur with invalid value | Model rejects invalid value; message renders; state unchanged |
| Listener recalculates fee | Preview region updates; order is not committed |
| Wrong render ID | Test catches un-updated component or component lookup error |
| Click Continue | Flow processes event and moves to `review` if validation passes |
| Click Cancel | Flow executes declared cancel branch |
| Two consecutive Ajax requests | Earlier response does not unintentionally overwrite newer data |

## Troubleshooting common issues

| Symptom | Possible cause | How to check |
|---|---|---|
| Ajax request returns component-not-found error | Wrong render ID or different naming container | Check client IDs and form/table hierarchy |
| Input changed yet model did not update | Input omitted from `execute` or validation failed | Check `partial.execute`, conversion, and messages |
| Message does not appear | Message component missing from `render` | Add message ID to `render` and check message source |
| Fee preview does not update | Listener did not run, `execute` missed dependent input, or wrong render target | Inspect request payload, lifecycle, and render target |
| Blur triggers errors on untouched fields | `execute` too broad, e.g., `@form` | Narrow `execute` to `@this` or required input group |
| Ajax accidentally switches to another state | Component emits a flow outcome/action | Separate Ajax listener from transition action |
| Old value reappears after render | Component local/submitted value out of sync with model | Check validation, state reset, and processing order |
| Listener skipped when form has errors | Lifecycle stopped at validation/render response | Identify listener phase and design proper error handling |

When debugging, start with the request in the Network tab: confirm it is an Ajax request, which source component fired it, and what `execute` and `render` values were sent. Next inspect server logs, conversion/validation messages, and listeners. Finally verify whether the flow execution stayed in the intended `view-state` or received a navigation event.

## Implementation checklist

Before adding Ajax to a JSF `view-state`, verify:

- [ ] Ajax handles only local update intent, while flow events drive navigation.
- [ ] `execute` includes all required inputs without triggering out-of-scope validation.
- [ ] `render` includes messages and all dependent regions needing updates.
- [ ] Render targets have stable IDs and correct naming containers.
- [ ] Listeners are brief and never commit business state merely on blur/change.
- [ ] Validation errors render cleanly; never assume the model accepted invalid values.
- [ ] Messages resolve according to the active locale.
- [ ] Model and component state stay synchronized when users edit or navigate back.
- [ ] JSF version and `javax`/`jakarta` namespaces match the platform.
- [ ] Partial requests, partial responses, and flow state are tested after each interaction.

## Summary

- JSF Ajax can process and render part of the component tree while remaining in Spring Web Flow's active `view-state`.
- **`execute`** selects which components are processed; **`render`** selects which components update in the partial response.
- Validation still runs for components inside `execute`; errors can block model updates and later-phase listeners.
- Use listeners for local calculations; use flow events and transitions for navigating between states.
- Match render IDs to naming containers, keep update regions stable, and test with real requests and responses.
