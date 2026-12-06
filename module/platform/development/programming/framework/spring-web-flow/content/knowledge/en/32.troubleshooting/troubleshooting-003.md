# Missing Target States and Unmatched Transition Events

In **Spring Web Flow**, a web journey is described using **states** and **transitions**. A user may click Confirm, Cancel, or Back; Web Flow receives an **event**, looks for a matching transition in the active state, and moves to the declared **target state**. When either link in this pair is wrong, the screen can stay stuck, the request can fail, or the application can throw an exception.

Two errors easily confused during development are:

- **Nonexistent target state:** an event matches a transition, but its `to` attribute points to a state ID not defined in the relevant flow.
- **Unmatched transition event:** Web Flow receives an event, yet the current state has no transition handling that event ID or satisfying the transition condition.

Diagnosing the exact error type makes it straightforward to fix the flow definition, form, action, or subflow without adding arbitrary transitions just to silence an exception.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Read an XML flow definition and trace **current state → event → transition → target state**.
2. Distinguish a missing-state error from `NoMatchingTransitionException`.
3. Inspect how HTML/JSP buttons emit events via `_eventId` or `_eventId_<event>`.
4. Analyze events from `action-state`, `decision-state`, and subflow outcomes.
5. Recognize when form binding/validation re-renders the view even though the transition is declared.
6. Narrow down failures using logs, request payloads, flow IDs, state IDs, and Web Flow tests.
7. Write regression cases so the bug does not reappear when renaming states or events.

## 2. How an Event Is Processed

Suppose the user is on `reviewOrder` and clicks Confirm. Web Flow must resolve a sequence of questions:

1. Does the request resume the right **flow execution** and active state?
2. Which **event ID** does the request or internal activity signal?
3. If the state is a `view-state` with a model, do binding and validation allow processing the event?
4. Is there a transition matching the event in the current state (or applicable global transitions)?
5. Does that transition lead to a real, valid **target state**?
6. Upon entering the new state, do its actions, view, or subflow execute successfully?

```mermaid
flowchart TD
    A["Request or action"] --> B{"Event present?"}
    B -->|No| C["Stay in / re-render current view"]
    B -->|Yes| D{"Binding / validation allows?"}
    D -->|No| E["Re-render view and show errors"]
    D -->|Yes or N/A| F{"Matching transition?"}
    F -->|No| G["No transition found"]
    F -->|Yes| H{"Target state exists?"}
    H -->|No| I["Target state resolution error"]
    H -->|Yes| J["Execute transition, enter target state"]
```

The diagram illustrates the typical path for a `view-state`; for an `action-state`, the event comes from the action result and there is no HTML form-binding step. Depending on version, transition style, and how the flow is built, a missing target state may be caught **when loading the definition** or **at runtime**. Always rely on the actual stack trace rather than assuming a single exception class name.

## 3. Quick Symptom Differentiation Table

| Symptom | Primary Suspect | Check First |
| --- | --- | --- |
| Application fails at startup or when loading flow | `to` points to missing state, malformed XML, invalid reference | Target state name and list of `id` attributes in the flow |
| Failure right after Confirm button; logs show `NoMatchingTransitionException` | Event ID not handled by current state | Actual event, current state, and `<transition>` elements |
| Clicking button does not advance page, with no clear exception | Request emits no event or validation blocks transition | Network request, `_eventId`, binding/validation messages |
| Action runs, then reports no matching transition | Action result maps to a different event than `on` | Return type/value of the action |
| Parent flow fails to handle subflow result | Subflow `end-state` returns outcome different from parent transition | Child `end-state` ID and parent `subflow-state` `on` attribute |
| Error appears only after renaming a state | Old `to` reference still remains | All related transitions, decision-states, and navigation branches |
| Template/JSP not found, yet state was entered | View resolution issue, **not** a missing state | `view` attribute on `view-state` and ViewResolver |
| Subflow not found | `subflow` ID absent from registry | `FlowDefinitionRegistry`, not just parent state list |

**Rule of thumb:** Always record at least four values: **flow ID, state ID, event ID, and target state ID (if present)**. Looking only at button labels or URLs is rarely enough to pinpoint the fault.

## 4. First Error: `to` Points to a Nonexistent State

### 4.1. Failing Example

Suppose a checkout flow has states `reviewOrder` and `confirmed`:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="reviewOrder">
        <!-- Wrong: there is no state id="confirmation". -->
        <transition on="confirm" to="confirmation" />
    </view-state>

    <end-state id="confirmed" />
</flow>
```

When the `confirm` event is processed, Web Flow tries to transition to `confirmation`. However, the flow only declares `confirmed`. **The state name must match the ID**; it is never inferred from view names, button labels, page titles, or service method names.

Fix it to:

```xml
<view-state id="reviewOrder">
    <transition on="confirm" to="confirmed" />
</view-state>

<end-state id="confirmed" />
```

Every state ID in the same flow must be defined consistently. When renaming `confirmed` to `orderCompleted`, update every reference pointing to the old ID.

### 4.2. Do Not Confuse State `id` with the `view` Attribute

```xml
<view-state id="collectAddress"
            view="forms/shippingAddress">
    <transition on="next" to="reviewOrder" />
</view-state>

<view-state id="reviewOrder"
            view="orders/review" />
```

In this example:

- `collectAddress` and `reviewOrder` are **state IDs** used in `to`.
- `forms/shippingAddress` and `orders/review` are **view/template names** resolved and rendered by the ViewResolver.
- `to="orders/review"` is wrong unless the flow actually has a state whose ID is literally `orders/review`.

If `to="reviewOrder"` is right but the template `orders/review` is missing, that is a **view resolution** error, not a missing target state error.

### 4.3. The Error May Be Caught at Load Time or Runtime

Web Flow must build and resolve the flow definition from XML. With a static invalid target, the configuration may be rejected during building or when executing the transition, depending on version and resolution strategy. With a dynamic target via expression, the broken path may surface only for a specific data branch.

**Do not diagnose based on a guessed exception name.** Inspect the error message and cause chain to locate the unresolved state ID, flow definition file, and source transition.

### 4.4. Step-by-Step Fix Procedure

1. Locate `<transition ... to="...">` on the relevant state.
2. Compare the `to` value against state IDs declared in the **same flow**.
3. If the target is a subflow, identify which `<subflow-state>` ID the parent defines; `to` references the **parent state ID**, while `subflow` references the **flow definition ID** in the registry.
4. If the target is an `end-state`, ensure it has the intended outcome name.
5. If a state was renamed, search for all stale references across transitions and related decision-states.
6. Reload the flow definition and run tests covering the fixed path.

## 5. Transition Does Not Match the Current Event

In Web Flow, `<transition on="submit" to="reviewOrder"/>` means: **when the state containing this transition receives event ID `submit`**, this transition can be selected to move to `reviewOrder`.

### 5.1. Example: Event and `on` Differ

```xml
<view-state id="editOrder">
    <transition on="proceed" to="reviewOrder" />
</view-state>

<view-state id="reviewOrder" />
```

Yet the form sends event `continue`:

```html
<form method="post" action="${flowExecutionUrl}">
    <button type="submit"
            name="_eventId_continue"
            value="Continue">Continue</button>
</form>
```

Here, **state `editOrder` receives `continue` while only declaring `proceed`**. If the event was signaled and no matching transition exists in the active scope, Web Flow throws `NoMatchingTransitionException`, typically tied to the specific flow/state/event.

There are two ways to fix it, depending on which contract you want to keep:

```xml
<!-- Keep the event name sent by the UI. -->
<transition on="continue" to="reviewOrder" />
```

Or update the UI side:

```html
<button type="submit" name="_eventId_proceed" value="Proceed">
    Continue
</button>
```

There is no universal rule requiring `submit`, `next`, `proceed`, or `continue`. What matters is that the **same event ID** is used from the UI all the way to the transition.

### 5.2. Button Label Does Not Determine the Event

```html
<button type="submit"
        name="_eventId_confirm"
        value="Confirm Order">
    Pay Now
</button>
```

The event sent to Web Flow is **`confirm`**, not `Pay Now` and not `Confirm Order`. Display text can be localized into multiple languages; `on="confirm"` in XML stays stable.

### 5.3. Two Ways to Emit Events from an HTML Form

**Approach A — event-named buttons** (suited for forms with multiple actions):

```html
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

```xml
<view-state id="editOrder">
    <transition on="next" to="reviewOrder" />
    <transition on="cancel" to="cancelled" />
</view-state>
```

**Approach B — hidden input** (suited for single-action forms):

```html
<form method="post" action="${flowExecutionUrl}">
    <input type="hidden" name="_eventId" value="next" />
    <button type="submit">Continue</button>
</form>
```

If the request contains no valid event parameter, the view may simply re-render with **no event to match against transitions**. That is different from an event being signaled and failing to match.

When using JavaScript/Ajax, inspect the actual payload in the Network tab: attribute names, form serialization, HTTP method, and flow continuation URL. Do not assume the server received `_eventId` just because a button was clicked.

## 6. Why Does `NoMatchingTransitionException` Appear?

`NoMatchingTransitionException` belongs to package `org.springframework.webflow.engine`. It is thrown when **no transition can be found for a signaled event in the current state**. Always check both the event and the state together, because an event may be valid in state A while unsupported in state B.

Example flow:

```xml
<view-state id="editOrder">
    <transition on="next" to="reviewOrder" />
</view-state>

<view-state id="reviewOrder">
    <transition on="confirm" to="confirmed" />
    <transition on="back" to="editOrder" />
</view-state>

<end-state id="confirmed" />
```

If the user is in `editOrder` and sends `confirm`, it **does not match**, even though the flow has `on="confirm"` in `reviewOrder`. Web Flow looks up transitions on the **active state**, not across all states in the flow.

### 6.1. Conditions Also Affect Transition Selection

A transition can carry a guard expression:

```xml
<view-state id="reviewOrder">
    <transition on="confirm"
                if="orderReady"
                to="confirmed" />
</view-state>
```

If the condition evaluates to false, this transition cannot be taken. Distinguish **wrong event name** from **right event name blocked by a guard/criteria**. Do not "fix" this by deleting business conditions before understanding why they returned false.

If the requirement is to tell the user why they cannot proceed yet, return a validation message or structure an explicit branch rather than letting the event fall through with no available transition.

## 7. Action-State Emits Events Differently from HTML Buttons

A `view-state` normally receives events from requests, whereas an `action-state` produces events from **action execution results**.

Example:

```xml
<action-state id="checkAvailability">
    <evaluate expression="inventoryService.isAvailable(cartId)" />
    <transition on="yes" to="reviewOrder" />
    <transition on="no" to="outOfStock" />
</action-state>
```

If `isAvailable` returns `boolean`, Spring Web Flow maps `true` to **`yes`** and `false` to **`no`**. Mistakenly writing `on="true"` or `on="false"` causes an unmatched transition error.

| Action Return Type | Event ID by Standard Mapping Rules | Matching Transition |
| --- | --- | --- |
| `String "approved"` | `approved` | `on="approved"` |
| `boolean true` | `yes` | `on="yes"` |
| `boolean false` | `no` | `on="no"` |
| Enum `APPROVED` | `APPROVED` | `on="APPROVED"` |
| Other types without specialized event mapping | Typically `success` | `on="success"` |

Mapping rules are documented in Spring Web Flow under **Action Outcome Event Mappings**. For custom actions returning an `Event` object directly, the event's own ID is used.

### 7.1. Example of an Action Returning String

Java:

```java
public String checkOrder(Long orderId) {
    return orderService.isPayable(orderId)
            ? "approved"
            : "rejected";
}
```

XML:

```xml
<action-state id="checkOrder">
    <evaluate expression="checkoutAction.checkOrder(orderId)" />
    <transition on="approved" to="payment" />
    <transition on="rejected" to="reviewOrder" />
</action-state>
```

If Java changes the return value from `approved` to `accepted` while XML still keeps `on="approved"`, the error happens right after the action executes. Check the **actual event value produced by the action**, not only the XML.

### 7.2. Do Not Omit Service Failure Branches

If an action returns `error` or `rejected`, there must be a matching transition on `action-state` whenever that outcome is possible. A payment flow with only `on="success"` breaks poorly when the service deliberately returns `error`.

Example:

```xml
<action-state id="submitPayment">
    <evaluate expression="paymentAction.submit(payment)" />
    <transition on="success" to="paymentComplete" />
    <transition on="rejected" to="editPayment" />
    <transition on="temporaryFailure" to="retryPayment" />
</action-state>
```

Only declare outcomes the service can actually return. Do not equate a thrown `Exception` with an `error` event: exceptions should be caught, converted into business outcomes, or handled through an appropriate exception handler.

## 8. Decision-State: Check Both `then` and `else`

A `decision-state` picks the next state via a conditional expression rather than HTML buttons:

```xml
<decision-state id="chooseNext">
    <if test="cart.total &gt; 0"
        then="payment"
        else="emptyCart" />
</decision-state>
```

If the flow definition has no `emptyCart` state, only sessions where `cart.total` is not greater than 0 hit the error branch. This is a classic example of a **missing target state in a rarely tested branch**.

Fix it by adding the valid state or pointing the branch to an existing state:

```xml
<view-state id="emptyCart" />
```

In some configurations, the builder detects missing references when loading the flow; in others, the failure appears only when the condition selects that branch. Create tests for **both `then` and `else` branches**.

## 9. Subflow: Flow ID, State ID, and Outcome Are Three Different Things

Spring Web Flow lets a parent flow call a child flow with `<subflow-state>`:

```xml
<subflow-state id="shippingStep" subflow="shipping-address">
    <input name="orderId" value="flowScope.orderId" />
    <transition on="selected" to="reviewOrder" />
    <transition on="cancelled" to="reviewOrder" />
</subflow-state>
```

In this example:

| Element | Value | Role |
| --- | --- | --- |
| State ID in parent flow | `shippingStep` | Parent state used in `to="shippingStep"` |
| Child flow definition ID | `shipping-address` | ID that must be recognized by the registry |
| Child outcome | `selected`, `cancelled` | `end-state` IDs of the child flow |
| Parent transitions | `on="selected"`, `on="cancelled"` | Reaction when the child finishes |
| Next parent state | `reviewOrder` | ID that must exist in the parent flow |

Child flow:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="orderId" type="long" required="true" />
    <view-state id="chooseAddress">
        <transition on="confirm" to="selected" />
        <transition on="cancel" to="cancelled" />
    </view-state>
    <end-state id="selected" />
    <end-state id="cancelled" />
</flow>
```

Three errors have distinct natures:

1. Parent transitions `to="shippingStep"` while the state is actually `id="shipStep"`: **missing target state in parent**.
2. Parent state exists, but `subflow="shipping-address"` is not registered in the registry: **child flow definition not found**.
3. Child ends with `id="addressChosen"` while parent only declares `on="selected"`: **outcome does not match `subflow-state` transition**.

When tracing an error, determine precisely whether execution is currently in the parent flow or the child flow, since both maintain separate sets of state IDs.

## 10. Validation Keeps the View Stationary Despite a Valid Transition

A commonly misdiagnosed symptom: the form sends `_eventId_next`, the state declares `<transition on="next"...>`, yet the screen does not move.

Example:

```xml
<view-state id="editShipping" model="shippingForm">
    <transition on="next" to="reviewOrder" />
    <transition on="cancel" to="cancelled"
                bind="false" validate="false" />
</view-state>
```

With `model="shippingForm"`, Web Flow performs binding and validation before allowing state transition processing. If a required field is missing or type conversion fails, the view usually re-renders so the user can fix the input. This **does not mean** `on="next"` or `to="reviewOrder"` is wrong.

Verification steps:

1. Confirm the request includes `_eventId_next` and resumes the right execution.
2. Check binding/validation error messages on `shippingForm`.
3. Check whether submitted form field names match model properties.
4. Check converters/formatters for special types such as dates, enums, or currency amounts.
5. Only after binding/validation permits event processing should you investigate transition/target matching.

### 10.1. Using Cancel or Back Buttons

A Cancel button should not be blocked because the form is incomplete. Disable binding and validation on that transition:

```xml
<transition on="cancel" to="cancelled"
            bind="false" validate="false" />
```

If a Back button needs to keep entered values without running business validation, you can disable only validation, depending on requirements:

```xml
<transition on="back" to="previousStep"
            validate="false" />
```

When input has an invalid type and binding itself fails, disabling validation alone may not suffice to proceed. Choose `bind` and `validate` behavior intentionally.

## 11. Diagnostic Workflow from Request to Target

Rather than immediately editing XML when a screen refuses to advance, gather evidence in this order:

### Step 1 — Confirm the Flow Execution Is Still Active

Check that the request targets the right flow continuation URL, with an execution key if required by Web Flow. A request accidentally hitting a fresh URL can **launch another flow**, leaving the active state different from what you expect.

If logs report the execution is no longer in the repository or the session expired, address execution lifecycle first; that is not a simple `on`/`to` mismatch.

### Step 2 — Identify the Active Flow ID and State ID

Record the actual IDs, for example:

```text
flowId  = checkout
stateId = reviewOrder
```

Do not rely solely on template filename `review.jsp`. The same view can be shared by multiple states.

### Step 3 — Record the Actual Event ID

In Developer Tools → Network, inspect form/query parameters:

```text
POST /checkout?execution=...
_eventId_confirm=
```

Here the event ID is `confirm`. If the parameter is `_eventId=confirm`, it likewise means `confirm`. If no event parameter is present, inspect how the view constructs the request, whether JavaScript intercepts submit, and binding/validation status.

In an `action-state`, the event comes from the action's return result rather than an HTML parameter. In that case, trace the method's return value/type.

### Step 4 — Check Applicable Transitions

Read `<transition>` elements inside the **current state**, then check `<global-transitions>` if the flow uses global transitions. For each candidate, check:

- Does `on` match the event ID?
- Is there an `if` condition or criteria preventing selection?
- Does a state-level transition override or alter handling of a shared event?
- If a subflow, is that event the exact `end-state` ID the child just returned?

### Step 5 — Verify `to` and the State Definition

Once the right transition is found, check that `to` points to an **existing state ID in the appropriate flow**. For dynamic targets, inspect what ID the expression actually evaluates to for the failing data.

### Step 6 — Check Actions and Views in the Next State

If the transition matches and the target exists yet the request still fails, inspect entry actions on the target state, the view resolver, subflow registry, and service exceptions. Do not rename `to` when evidence shows the failure happened **after entering the target**.

## 12. Using Controlled Logging and Instrumentation

In development, enable selective `DEBUG` logging for Spring Web Flow to observe event reception, transition selection, and state changes clearly:

```properties
# Spring Boot example; enable only during diagnosis to avoid large logs.
logging.level.org.springframework.webflow=DEBUG
```

Exact logger names and message formatting vary by framework version. Do not assert against hardcoded log text in tests; focus on **flow ID/state ID/event ID/target ID** and stack traces showing the root cause.

### 12.1. A Listener That Logs Only Navigation Metadata

If the application uses `FlowExecutionListener`, you can record events and states without copying form data:

```java
public final class TransitionTraceListener
        implements FlowExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(TransitionTraceListener.class);

    @Override
    public void eventSignaled(RequestContext context, Event event) {
        String flowId = context.getActiveFlow().getId();
        String stateId = context.getCurrentState() == null
                ? "(starting)"
                : context.getCurrentState().getId();

        log.debug("flow={} state={} event={}",
                flowId, stateId, event.getId());
    }
}
```

This snippet assumes `FlowExecutionListener`, `RequestContext`, `Event`, and SLF4J imports exist in the project and the listener is registered with the executor. On older Web Flow versions, signatures/adapter interfaces may differ; check the API Javadoc of your dependency version.

Never log full request parameters, OTPs, passwords, tokens, or `flowScope` objects just to debug an event. Navigation IDs and correlation IDs are usually sufficient for initial triage.

## 13. Complete Reference Example

The following flow illustrates a clean path: `editOrder` → `reviewOrder` → `checkOrder` → `confirmed` or back to `reviewOrder`. The example assumes the corresponding views exist and bean `orderAction` provides the referenced methods.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="orderAction.newOrderForm()"
                  result="flowScope.orderForm" />
    </on-start>

    <view-state id="editOrder" model="orderForm">
        <transition on="next" to="reviewOrder" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="reviewOrder">
        <transition on="confirm" to="checkOrder" />
        <transition on="back" to="editOrder" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <action-state id="checkOrder">
        <!-- checkOrder returns literally "approved" or "rejected". -->
        <evaluate expression="orderAction.checkOrder(orderForm)" />
        <transition on="approved" to="confirmed" />
        <transition on="rejected" to="reviewOrder" />
    </action-state>

    <end-state id="confirmed" />
    <end-state id="cancelled" />
</flow>
```

Companion Java code:

```java
public String checkOrder(OrderForm orderForm) {
    return orderService.canConfirm(orderForm)
            ? "approved"
            : "rejected";
}
```

Easy-to-verify invariants:

| Current State | Event | Target |
| --- | --- | --- |
| `editOrder` | `next` | `reviewOrder` |
| `editOrder` | `cancel` | `cancelled` |
| `reviewOrder` | `confirm` | `checkOrder` |
| `reviewOrder` | `back` | `editOrder` |
| `checkOrder` | `approved` | `confirmed` |
| `checkOrder` | `rejected` | `reviewOrder` |

In a real design, the business confirmation method should also verify authorization, current order state, and transactions in the service layer. This lesson focuses on path correctness between states.

## 14. Designing Tests to Prevent Regressions

Web Flow provides flow testing utilities such as `AbstractXmlFlowExecutionTests`, `MockExternalContext`, and current-state assertions. For this problem class, testing **actual execution paths** matters far more than plain text checks on XML strings.

### 14.1. Testing the Happy Path

An illustrative flow test structure:

```java
// Inside a test extending AbstractXmlFlowExecutionTests,
// with the XML flow configured and orderAction mocked in the test fixture.
public void testReviewToConfirmation() {
    startFlow();
    assertCurrentStateEquals("editOrder");

    signalEvent("next");
    assertCurrentStateEquals("reviewOrder");

    signalEvent("confirm");
    // orderAction.checkOrder(...) returns "approved" in this test.
    assertFlowExecutionEnded();
    assertFlowExecutionOutcomeEquals("confirmed");
}
```

This is an illustrative skeleton. The fixture must supply the `orderForm` model, mocked services/beans, and required views; check assertion APIs against your test library version. The goal is to verify both view-triggered events **and** action-returned events.

### 14.2. Failure Scenario Test Matrix

| Test Case | Input / Trigger | Expectation |
| --- | --- | --- |
| Valid event in right state | `next` at `editOrder` | Transitions to `reviewOrder` |
| Event unsupported in current state | `confirm` at `editOrder` | Clearly exposes missing transition; never confirms silently |
| Wrong event name from HTML | UI sends `continue` instead of `next` | Integration test catches request lacking expected path |
| Form validation fails | `next` with empty required field | Stays in `editOrder` with validation errors |
| Action returns success branch event | `checkOrder` returns `approved` | Ends at `confirmed` |
| Action returns rejection branch event | `checkOrder` returns `rejected` | Returns to `reviewOrder` |
| Action returns unhandled event | `checkOrder` returns `pending` | Test detects undeclared branch |
| Missing target state reference | `to="confirmation"` when only `confirmed` exists | Flow loading/execution fails per resolution mechanism; test catches it |
| Decision takes rare branch | Input leads to `else="emptyCart"` | Valid `emptyCart` state exists |
| Subflow returns new outcome | Child returns `addressChosen` | Parent handles explicitly or test catches missing transition |
| Session/execution expired | Submit URL with stale execution key | Reports lifecycle error separately, not misattributed to transition |

### 14.3. Configuration and Integration Testing

At the definition level, ensure **every static `to` / `then` / `else` target** resolves to a valid state in the flow or per active resolution rules. If dynamic targets are used, supply representative inputs covering every value the expression can produce.

At the HTTP level, submit real forms with `_eventId_*` buttons and verify the resulting view/state. Unit testing XML alone without testing templates can miss misnamed buttons; testing UI alone without exercising action branches can miss service-returned events.

## 15. Quick Fixes That Hide Underlying Problems

**Adding a "catch-all" transition for every unknown event.** This may silence the exception while sending mistyped events to the wrong screen. Standardize valid events and handle unsupported ones deliberately.

**Disabling validation when the Continue button does not advance.** If the cause is an invalid form, turning off validation lets bad data leak into later steps. Disable validation only for events like Cancel/Back when business rules permit.

**Renaming `view` instead of `to`.** If the bug is a missing state ID, editing the JSP/template path will not solve it. Verify the two concepts separately.

**Changing subflow `output` instead of outcome.** The parent flow selects transitions based on the child's `end-state` ID; an output attribute named `status` does not automatically turn into event `selected`.

**Catching exceptions and immediately jumping back to `start-state`.** This erases the failing path and can cause users to submit payments or registrations multiple times. Handle business errors and transaction state appropriately.

**Editing XML while testing only the first screen.** Missing targets in an `else` branch or `rejected` outcome stay hidden if tests always follow the happy path.

## 16. Practice Exercise

You are handed a broken flow:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <view-state id="shipping">
        <transition on="submit" to="review" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="review">
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="complete" />
    <end-state id="cancelled" />
</flow>
```

The form in `shipping` submits:

```html
<button type="submit" name="_eventId_continue">
    Continue
</button>
```

**Tasks:**

1. Identify the **unmatched transition event** between the form and state `shipping`.
2. Identify the **missing target state** between `review` and end-state `complete`.
3. Fix both while preserving the `continue` event and `complete` outcome; rewrite the two transitions accurately.
4. Explain why submitting event `confirm` directly from the `shipping` screen remains invalid after the fix.
5. Write three tests: entering `review`, ending at `complete`, and signaling an invalid event at `shipping`.

**Check your answer:** the fixed flow must contain:

```xml
<transition on="continue" to="review" />
<transition on="confirm" to="complete" />
```

In production you would also add actions/validation to process the order properly, but these two lines resolve both navigation bugs in the exercise.

## 17. One-Minute Diagnostic Checklist

1. **Flow ID?** Which flow is running; is a subflow involved?
2. **Current state ID?** Does the active state match the screen being observed?
3. **Event ID?** Did it come from `_eventId`, an action result, or a child outcome?
4. **Binding/validation?** Was the event actually processed, or did an invalid form hold back the view?
5. **Transition?** Is there a matching `on` attribute, and does any `if` condition evaluate to true?
6. **Target?** Does `to`/`then`/`else` point to a real state ID rather than a view or flow ID?
7. **After transition?** Is the failure inside the new state, view resolver, service, or registry?
8. **Regression tests?** Have success, rejection, cancellation, and rare branches all been tested?

## 18. Key Takeaways

- `NoMatchingTransitionException` means **an event could not find a matching transition in the active state**—not the same thing as a missing target state.
- `to`/`then`/`else` point to **state IDs**; `view` maps to templates; `subflow` points to a **flow definition ID** in the registry.
- In HTML views, events typically come from `_eventId=name` or `_eventId_<name>`; button display labels do not determine the event.
- In `action-state`, events map from Java return values: Strings stay as-is, Booleans map to `yes/no`, Enums use the enum name, and many other types map to `success`.
- Model binding and validation can prevent a transition and re-render the view even when `on` and `to` are completely valid.
- Diagnose along **flow → state → event → transition → target → next step**, then lock the failing path with tests.

### References

- [Spring Web Flow Reference Guide 3.0.x — Essential language elements, transitions, actions, view events](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/)
- [`NoMatchingTransitionException` — Spring Web Flow 3.0.1 API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/engine/NoMatchingTransitionException.html)
- [`TransitionableStateDefinition` — Spring Web Flow 3.0.1 API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/definition/TransitionableStateDefinition.html)
- [`RequestContext` — Spring Web Flow API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/RequestContext.html)
