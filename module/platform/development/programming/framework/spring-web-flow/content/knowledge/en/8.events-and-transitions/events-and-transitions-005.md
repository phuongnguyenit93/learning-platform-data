# Matching Events to Transitions Using the `on` Attribute

In **Spring Web Flow**, a multi-step web journey is modeled using **states**, **events**, and **transitions**. A user can enter information in a `view-state`, submit an action such as **Next** or **Cancel**, and let the flow decide the next step. An `action-state` can also invoke a service and fire a result so the flow branches accordingly. For these steps to coordinate properly, the flow definition must know **which event triggers which transition**.

The `on` attribute of the `<transition>` element is where this link is declared. This lesson belongs to the **Events and Transitions** chapter and focuses on **matching events to transitions using the `on` attribute**: where events originate, which values are matched, the difference between `on` and `to`, how to handle cases when no transition matches, and how to test that entire contract inside a flow execution.

## 1. An Event Is a Signal; a Transition Is a Navigation Rule

Imagine an order checkout flow with an entry screen, a review screen, and a submit step. When the user clicks **Next**, the application fires an event with ID `next`. The flow, currently in `enterDetails`, looks for a transition with `on="next"` and moves to the state declared in `to`.

```mermaid
flowchart LR
    A["Current state<br/>enterDetails"] -->|"Event ID: next"| B{"Find transition<br/>on = next"}
    B -->|"Match"| C["Target state<br/>reviewOrder"]
```

The two concepts play distinct roles:

| Component | Answers the Question | Example |
| --- | --- | --- |
| **Event** | What just happened or was requested? | `next`, `cancel`, `reserved` |
| **Transition** | Where must the flow go when receiving that event? | `on="next" to="reviewOrder"` |
| **Current state** | Which step is the flow waiting on or executing? | `enterDetails` |
| **Target state** | Where will the flow move if the transition is selected? | `reviewOrder` |

**An event does not move the flow to a new state on its own.** It only supplies a signal; the transition in the current state defines the route. The same event ID can have different meanings in different states because each state has its own set of transitions.

## 2. Reading `on` and `to` Syntax Correctly

A basic transition:

```xml
<view-state id="enterDetails" view="checkout/details">
    <transition on="next" to="reviewOrder" />
</view-state>
```

Meaning:

- `on="next"`: this transition responds to an event whose ID is `next`.
- `to="reviewOrder"`: when the transition is selected, the flow moves to the state with ID `reviewOrder`.
- `enterDetails`: the current state containing the transition.

**`on` is the event ID; `to` is the target state ID.** Never swap these two values:

```xml
<!-- Correct: the next event leads to the reviewOrder state. -->
<transition on="next" to="reviewOrder" />

<!-- Semantically wrong if reviewOrder is only a state ID
     and no event has ID reviewOrder. -->
<transition on="reviewOrder" to="next" />
```

In the wrong example, `next` is misused as a target state name, whereas it is normally an event sent by the user. A similar mistake is writing `on="enterDetails"` just because you want to return to the entry state; instead, use a meaningful event like `back` or `edit`, and declare `to="enterDetails"`.

### A State Can Have Multiple Transitions

A `view-state` commonly supports multiple user actions:

```xml
<view-state id="reviewOrder" view="checkout/review">
    <transition on="back" to="enterDetails" />
    <transition on="confirm" to="submitOrder" />
    <transition on="cancel" to="cancelled" />
</view-state>
```

In `reviewOrder`:

- The `back` event returns to `enterDetails`.
- The `confirm` event advances to `submitOrder`.
- The `cancel` event ends at the `cancelled` state.

Event names describe **intent or outcome**, while state names describe **position in the journey**. Naming by role helps readers understand the XML flow without tracing backwards through UI code.

## 3. Where Do Events Come From?

An event can be emitted from several sources. The same ID-based transition mechanism drives navigation, though how an event is created varies by state type.

| Source | How the Event Arises | Example |
| --- | --- | --- |
| User in a `view-state` | Request sends an event ID via Web Flow's mechanism | Button `_eventId_next` fires `next` |
| Action in an `action-state` | Action returns an `Event` with an ID | Inventory reservation service succeeds and returns `reserved` |
| Child flow in a `subflow-state` | Child flow terminates with an outcome | End-state `verified` returns outcome `verified` |
| Exception handling mechanism | Exception transition uses dedicated exception matching | `on-exception`, not a regular event ID |

Some example events:

```text
From the UI:
  next, back, cancel, confirm

From an action:
  success, rejected, unavailable, failed

From a subflow:
  verified, declined, completed
```

Avoid naming every event `success` or `error` if the caller needs to distinguish business outcomes. `unavailable` may have a different recovery path than `declined`; a user-initiated `cancel` differs from a `failed` service failure.

## 4. Matching User-Submitted Events from a `view-state`

With a `view-state`, users usually trigger events using form submit buttons. For example:

```xml
<view-state id="enterDetails"
            view="checkout/details"
            model="checkoutForm">
    <transition on="next" to="reviewOrder" />
    <transition on="cancel" to="cancelled"
                bind="false" validate="false" />
</view-state>
```

In JSP, a common way to submit events is naming buttons using the `_eventId_<eventId>` convention:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label for="quantity">Quantity</label>
    <input id="quantity" name="quantity" type="text" />

    <button type="submit" name="_eventId_next">Next</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

When the user clicks **Next**, the request represents the `next` event; clicking **Cancel** represents the `cancel` event. Web Flow resumes the matching execution, receives the event, and searches for a transition in the current state.

`flowExecutionUrl` is the execution continuation URL provided to the view by Web Flow in the corresponding configuration. Do not hardcode a URL lacking an execution key if the application needs to resume the current execution.

### Event IDs Must Match the XML

| Button/Form Name | Event Sent | Required Transition |
| --- | --- | --- |
| `_eventId_next` | `next` | `<transition on="next" .../>` |
| `_eventId_back` | `back` | `<transition on="back" .../>` |
| `_eventId_confirm` | `confirm` | `<transition on="confirm" .../>` |
| `_eventId_cancel` | `cancel` | `<transition on="cancel" .../>` |

If the UI sends `_eventId_continue` while the XML only declares `on="next"`, the two sides do not match. Rename either the button or the transition so both follow one contract; never add an extra state just to "fix" an event name.

## 5. Matching Events Returned by an `action-state`

An `action-state` typically executes one or more actions without rendering a view. The action can return an event to choose a transition:

```xml
<action-state id="reserveInventory">
    <evaluate expression="inventoryAction.reserve(flowScope.orderForm)" />

    <transition on="reserved" to="completed" />
    <transition on="unavailable" to="reviewOrder" />
    <transition on="failed" to="technicalError" />
</action-state>
```

Java example:

```java
package com.example.checkout;

import org.springframework.stereotype.Component;
import org.springframework.webflow.execution.Event;

@Component("inventoryAction")
public class InventoryAction {

    private final InventoryService inventoryService;

    public InventoryAction(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    public Event reserve(OrderForm form) {
        ReservationResult result =
            inventoryService.reserve(form.getQuantity());

        if (result == ReservationResult.RESERVED) {
            return new Event(this, "reserved");
        }
        if (result == ReservationResult.OUT_OF_STOCK) {
            return new Event(this, "unavailable");
        }
        return new Event(this, "failed");
    }
}
```

Here `new Event(this, "reserved")` creates an event with ID `reserved`. The engine matches that ID against the transitions in `reserveInventory`:

| Event Returned by Action | Selected Transition | Next State |
| --- | --- | --- |
| `reserved` | `on="reserved"` | `completed` |
| `unavailable` | `on="unavailable"` | `reviewOrder` |
| `failed` | `on="failed"` | `technicalError` |

**The event name must serve as a contract between the action and the flow XML.** If Java changes `unavailable` to `outOfStock` while the XML stays unchanged, the old transition will no longer match. Test both the action (returned event) and the flow (resulting state) to catch out-of-sync changes.

Note: the Java snippet assumes `ReservationResult` and `InventoryService` are application components. If an action throws an exception instead of returning an `Event`, use a proper exception-handling mechanism such as an `on-exception` transition; do not assume exceptions automatically turn into a `failed` event.

## 6. Matching Outcomes from a `subflow-state`

When a parent flow calls a child flow, the child flow finishes at an `end-state` and returns an outcome. The parent flow uses `on` in the `subflow-state`'s transitions to respond to that outcome:

```xml
<subflow-state id="verifyAddress" subflow="addressVerification">
    <input name="address"
           value="flowScope.checkoutForm.shippingAddress" />

    <transition on="verified" to="reviewOrder" />
    <transition on="rejected" to="editAddress" />
</subflow-state>
```

Inside the child flow:

```xml
<end-state id="verified" />
<end-state id="rejected" />
```

When the child flow ends at `verified`, the `verified` outcome returns to the parent flow and matches `on="verified"`. If it ends at `rejected`, the parent flow picks the corresponding transition.

**A subflow outcome is a result at the boundary between two flows**, not a state ID in the parent flow. `to="reviewOrder"` must still reference a state defined in the parent flow. If the child flow emits an outcome for which the parent flow has no matching transition, the parent flow has no declared route for that outcome.

When a child flow needs to return additional data such as a normalized address, declare a separate output mapping. The `on` attribute only matches the outcome/event; it does not automatically transfer the child flow's data attributes.

## 7. Distinguishing Event IDs, Event Attributes, and Business Conditions

An `Event` has an **ID** and may carry **attributes**. The `on` attribute matches by event ID, not by arbitrarily comparing arbitrary data inside attributes.

Suppose the `reserved` event also carries `reservationId` so a later step can record the reservation code: the `on="reserved"` transition is still chosen by the `reserved` ID; it does not inspect `reservationId`.

If a routing decision depends on a value such as `eligible`, `amount`, or `riskLevel`, evaluate the condition using a **decision-state**, have the action emit distinct meaningful events, or use an appropriate transition criteria mechanism. Do not pack business conditions into the event name string. When data needs to travel from a child flow back to a parent flow, declare output mappings; the `on` attribute does not replace that data contract.

If a routing decision depends on a value like `eligible`, `amount`, or `riskLevel`, express the condition via a **decision-state**, meaningful action events, or an appropriate transition criteria mechanism. Do not cram business conditions into event name strings.

Example using `decision-state`:

```xml
<decision-state id="checkEligibility">
    <if test="flowScope.customer.eligible"
        then="reviewOrder"
        else="notEligible" />
</decision-state>
```

Here a boolean condition decides the next state. This is not a scenario where a user button needs to fire an event to match via `on`.

## 8. Events Are Evaluated in the Current State

Transitions are declared inside a state; therefore an event must be interpreted **in the context of the active state**.

Example:

```xml
<view-state id="editAddress" view="checkout/address">
    <transition on="next" to="reviewOrder" />
    <transition on="cancel" to="cancelled" />
</view-state>

<view-state id="reviewOrder" view="checkout/review">
    <transition on="back" to="editAddress" />
    <transition on="confirm" to="submitOrder" />
</view-state>
```

The `next` event in `editAddress` leads to `reviewOrder`. If `reviewOrder` does not declare a `transition on="next"`, you cannot assume that event still leads to `reviewOrder` just because it did in the previous state.

| Current State | Event | Target State per Configuration |
| --- | --- | --- |
| `editAddress` | `next` | `reviewOrder` |
| `editAddress` | `cancel` | `cancelled` |
| `reviewOrder` | `back` | `editAddress` |
| `reviewOrder` | `confirm` | `submitOrder` |

**There is no automatic global transition table applied to every state by default.** If an event truly needs shared behavior across many states, consider `global-transitions` for genuinely common behavior; if targets differ by state, declaring per-state transitions is clearer.

## 9. Binding and Validation Can Prevent an Event from Reaching a Transition

For a `view-state` with a model, a request sending an event may simultaneously send form data. Before a transition proceeds under normal settings, Web Flow runs the corresponding binding, conversion, and validation. Consequently, **sending an event does not guarantee the transition will execute**.

```xml
<view-state id="enterOrder"
            view="checkout/order"
            model="orderForm">
    <binder>
        <binding property="quantity" required="true" />
    </binder>
    <transition on="next" to="reviewOrder" />
    <transition on="cancel" to="cancelled"
                bind="false" validate="false" />
</view-state>
```

Scenarios:

| Request | Event ID | Result |
| --- | --- | --- |
| `quantity=3`, valid form | `next` | Can advance to `reviewOrder` |
| `quantity=abc`, unconvertible | `next` | Binding error; stays on form to fix |
| `quantity=-2`, converts fine but fails validation | `next` | Validation error; does not move to review |
| Incomplete form | `cancel` | Can cancel because the transition skips binding/validation |

This is why tests must verify **event, form errors, and active state** together. Merely asserting that the request includes `_eventId_next` does not prove the flow transitioned states.

## 10. Unmatched Event Transitions: Symptoms and Causes

If a submitted event has no matching transition in the current state, the flow has no declared navigation rule for that situation. Depending on timing and error-handling setup, the engine may raise an error indicating **no matching transition was found** (such as `NoMatchingTransitionException`).

Common causes:

1. **Mismatched event names:** the UI sends `continue` while the XML uses `next`.
2. **Wrong state:** an event valid in `enterDetails` is sent while the execution is in `reviewOrder`.
3. **Action changed its event ID:** Java returns `outOfStock` while the XML still expects `unavailable`.
4. **Unhandled subflow outcome:** the child flow ends in `cancelled`, yet the parent flow only handles `verified` and `rejected`.
5. **Case or spelling mismatch:** the two sides do not use the exact same ID string.
6. **Request did not send the event per convention:** the form is missing `_eventId_<id>` or sends the wrong parameter.
7. **Event blocked before transition:** binding/validation errors keep the flow in the view-state; developers mistakenly think `on` stopped working.

### Diagnostic Table

| Symptom | Check First |
| --- | --- |
| Button clicked, stays on form with field errors | Binding, conversion, validation |
| Button clicked, no field errors, flow reports no transition | Actual event ID and transitions in current state |
| Action runs, does not reach expected state | Event ID returned by action and `on` attributes in action-state |
| Child flow finishes, parent flow errors | End-state outcome and transitions in subflow-state |
| Event name matches, wrong destination state | `to` attribute and existing state IDs |
| Fails only on certain requests after Back/Refresh | Current state, execution key, and re-submitted event |

## 11. Complete Example: Navigation Events in Checkout

The following flow combines events from forms and actions, covering success, rejection, back navigation, and error paths:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="orderForm" class="com.example.checkout.OrderForm" />

    <view-state id="enterDetails"
                view="checkout/details"
                model="orderForm">
        <binder>
            <binding property="quantity" required="true" />
        </binder>
        <transition on="next" to="reviewOrder" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="reserveInventory" />
    </view-state>

    <action-state id="reserveInventory">
        <evaluate expression="inventoryAction.reserve(flowScope.orderForm)" />
        <transition on="reserved" to="completed" />
        <transition on="unavailable" to="reviewOrder" />
        <transition on="failed" to="technicalError" />
    </action-state>

    <view-state id="technicalError" view="checkout/error">
        <transition on="retry" to="reserveInventory" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="completed" view="checkout/completed" />
    <end-state id="cancelled" />
</flow>
```

Reading the events in order:

| State | Event Source | Event ID | Target State |
| --- | --- | --- | --- |
| `enterDetails` | User clicks Next | `next` | `reviewOrder` |
| `enterDetails` | User clicks Cancel | `cancel` | `cancelled` |
| `reviewOrder` | User clicks Back | `back` | `enterDetails` |
| `reviewOrder` | User clicks Confirm | `confirm` | `reserveInventory` |
| `reserveInventory` | Inventory action | `reserved` | `completed` |
| `reserveInventory` | Inventory action | `unavailable` | `reviewOrder` |
| `reserveInventory` | Inventory action | `failed` | `technicalError` |
| `technicalError` | User clicks Retry | `retry` | `reserveInventory` |
| `technicalError` | User clicks Cancel | `cancel` | `cancelled` |

One event ID can be reused across multiple states while having **different destinations via each state's transition**. For instance, `cancel` in `enterDetails` and `technicalError` both end at `cancelled` in this example; if cancellation policies differ, you can declare different target states while keeping meaningful event names.

### Naming Events by Convention

Choose short, action- or outcome-descriptive names and apply them consistently:

| Group | Suitable Names | Avoid If Ambiguous |
| --- | --- | --- |
| User | `next`, `back`, `edit`, `confirm`, `cancel` | `button1`, `click2` |
| Business | `reserved`, `declined`, `unavailable`, `approved` | `success2`, `result` |
| Integration | `accepted`, `rejected`, `completed` | `done` for multiple distinct outcomes |

Event IDs do not have to match Java method names. A `reserve` method can return a `reserved` event; what matters is that the contract is documented and tested consistently.

## 12. Normal Events and Exception Transitions Are Two Separate Mechanisms

The `on` attribute matches event IDs. Java exceptions are handled by a separate mechanism, such as `on-exception`:

```xml
<action-state id="chargePayment">
    <evaluate expression="paymentAction.charge(flowScope.orderForm)" />
    <transition on="charged" to="completed" />
    <transition on="declined" to="editPayment" />
    <transition
        on-exception="com.example.checkout.PaymentGatewayUnavailableException"
        to="paymentUnavailable" />
</action-state>
```

| Result | Attribute Used to Handle It |
| --- | --- |
| Action returns `Event(this, "charged")` | `on="charged"` |
| Action returns `Event(this, "declined")` | `on="declined"` |
| Action throws `PaymentGatewayUnavailableException` and Web Flow handles it accordingly | `on-exception="..."` |

If an action catches an exception and returns `Event(this, "failed")`, the flow receives a `failed` event; you must then have `on="failed"` to route it. Do not both catch the exception and expect `on-exception` to match an exception that is no longer thrown.

Similarly, standard binding/validation errors should not be mistaken for an `error` event. They are normally handled within the view-state lifecycle and message context so the user can correct input.

## 13. Testing the Event and Transition Contract

Tests should cover **both the event producer and the event consumer**. You can unit-test actions to verify returned event IDs, then use Spring Web Flow's test support to run the real flow definition and assert target states.

### 13.1. Testing That an Action Returns the Right Event

An action unit test can check the event ID:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.webflow.execution.Event;

class InventoryActionTest {

    @Test
    void returnsUnavailableWhenStockIsInsufficient() {
        // inventoryService in test is configured to return OUT_OF_STOCK.
        Event event = inventoryAction.reserve(orderForm);

        assertEquals("unavailable", event.getId());
    }
}
```

This tests the **event producer**. It does not yet prove the XML contains `<transition on="unavailable" .../>`.

### 13.2. Testing That Flow Execution Selects the Target State

With Spring Web Flow 2.x test support, you can start the flow, send events through a mock external context, and assert the state:

```java
// Sketch in the style of AbstractXmlFlowExecutionTests.
// Resources, action beans, and test framework must be configured
// for the project's Web Flow version.
public void testNextMovesToReviewOrder() {
    startFlow();

    MockExternalContext context = new MockExternalContext();
    context.setEventId("next");
    resumeFlow(context);

    assertCurrentStateEquals("reviewOrder");
}
```

In this test, the `next` event is dispatched to the execution. To test the action-state, a fake `inventoryAction` can return `reserved`, `unavailable`, and `failed` in turn; after each run, assert the corresponding destination state.

### 13.3. Minimum Test Matrix

| Initial State | Event / Action Result | Outcome to Verify |
| --- | --- | --- |
| `enterDetails` | `next`, valid form | `reviewOrder` |
| `enterDetails` | `next`, form validation error | Remains in `enterDetails`, errors present |
| `enterDetails` | `cancel`, incomplete form | `cancelled` if transition skips binding/validation |
| `reviewOrder` | `back` | `enterDetails` |
| `reviewOrder` | `confirm` | `reserveInventory` executes |
| `reserveInventory` | `reserved` | `completed` |
| `reserveInventory` | `unavailable` | `reviewOrder` |
| `reserveInventory` | `failed` | `technicalError` |
| `technicalError` | `retry` | `reserveInventory` is re-invoked per policy |
| `technicalError` | `cancel` | `cancelled` |
| `reserveInventory` | Event with no transition | Test catches missing event/transition contract |

Beyond the active state, verify **service invocation counts**, scoped values, and side effects. For inventory-reservation or payment actions, retry tests must confirm idempotency or duplicate-processing guards at the business layer.

## 14. When No Matching Transition Exists

If an event ID is not handled by a matching transition in the current state, the flow cannot continue along any declared path. In such cases, inspect:

1. What event did the engine actually receive? Read the event ID from the request or action result.
2. What state is the execution currently in? Do not infer state from the URL or an old screen.
3. What transitions does that state declare?
4. Was the event blocked by binding/validation before reaching the transition step?
5. Does the event from an action have the right type and ID?
6. If it is a subflow, are the end-state and outcome correct?
7. If the event resulted from an exception, was `on` mistakenly used instead of `on-exception`?

Never add a catch-all transition just to silence errors before understanding where the event came from. An overly broad fallback can hide contract mismatches between views, actions, and flows.

### XML Review Checklist

```text
□ Every UI event has a name consistent with its `on` attribute.
□ Every action-state has a known list of output events.
□ Every subflow outcome has a matching transition in the parent flow.
□ `on` holds an event ID; `to` holds a state ID.
□ Target states exist in the right flow definition.
□ Binding/validation is accounted for before the `next` transition runs.
□ `cancel`/`back` have clear binding/validation policies.
□ Exceptions are handled with `on-exception` when truly exceptional.
□ Tests cover both success and error branches.
```

## 15. Hands-On Exercise: Syncing Events Across UI, Actions, and Flow

Build a `checkout` flow with `enterDetails`, `reviewOrder`, `reserveInventory`, `technicalError`, and end-states. Implement these requirements:

1. The form has `next` and `cancel` buttons; ensure the HTML sends the exact event IDs declared in XML.
2. From `reviewOrder`, the `back` and `confirm` buttons lead to two different target states.
3. `inventoryAction.reserve` returns `reserved` on reservation success, `unavailable` when out of stock, and `failed` for business failures classified as events.
4. Declare the exact three transitions in `reserveInventory` and test each destination state.
5. Temporarily change the Java event from `unavailable` to `outOfStock` without editing XML; confirm tests catch the mismatch.
6. Create a subflow returning `verified` and `rejected` outcomes; verify the parent flow has corresponding transitions.
7. Submit `next` with invalid data; confirm validation keeps the user on the form even though the event was sent.
8. Try an undeclared event in the current state and confirm the error mechanism is caught in tests.
9. Write a unit test for the action event ID and a flow-execution test for the target state.

You are done when every event has a **well-defined source**, **consistent ID**, and **accurate transition in the current state**. A reader should be able to trace the XML to see where any button or service outcome takes the flow.

In Spring Web Flow, the `on` attribute is the contract connecting an **event ID** to a **transition** in the current state. `to` specifies the target state; events can come from view requests, action results, or subflow outcomes. By naming consistently, distinguishing events from exceptions, handling binding/validation at the right moment, and testing both producers and receiving states, multi-step journeys remain readable, maintainable, and free of unexpected routing bugs.
