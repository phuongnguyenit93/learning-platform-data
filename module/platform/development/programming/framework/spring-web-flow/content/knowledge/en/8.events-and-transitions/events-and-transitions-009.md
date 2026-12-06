# Local Transitions and `global-transitions`

*Chapter: Events and Transitions · Module: SPRING_WEB_FLOW*

In Spring Web Flow, an event signals what just happened, while a transition determines which state the flow moves to in response to that event. A multi-step journey typically has screen-specific events such as **continue**, **back**, or **confirm**. At the same time, some events carry a shared meaning across many steps, such as **cancel**. Spring Web Flow lets you declare transitions inside individual states or group shared transitions into the flow's **global-transitions** section.

The SPRING_WEB_FLOW module focuses on modeling web journeys using states, events, transitions, and subflows—combining form binding, validation, scopes, sessions, Spring MVC, testing, and recovery when a flow encounters errors. This lesson helps you decide which transitions belong on a specific state, which should be shared across the flow, how Spring Web Flow chooses a transition when multiple scopes can handle an event, and how to test those branches.

After this lesson, you will be able to:

- Explain the scope of local transitions and global transitions.
- Declare transitions inside states and inside `global-transitions`.
- Describe what happens when an event matches both a local transition and a global transition.
- Design shared events such as cancelling a workflow while preserving state-specific behavior.
- Avoid overusing global transitions in ways that make workflows obscure or skip required business steps.
- Test local paths, global paths, overrides, and unsupported events.

## 1. Events and Transitions in a Flow

A flow definition describes the states a journey can pass through. When the flow is in a state, it receives an event and searches for a matching transition. A transition usually specifies two things: the event to match via the `on` attribute and the destination state via the `to` attribute.

For example, an ordering workflow might have these states:

1. `cart`: the user reviews the shopping cart.
2. `shipping`: the user enters a shipping address.
3. `review`: the user double-checks the order.
4. `completed`: the order has been confirmed.

In the `cart` state, the `continue` event moves the flow to `shipping`. In `shipping`, the same `continue` event moves the flow to `review`. The `back` event in `shipping` returns to `cart`; the `confirm` event in `review` begins saving the order.

The following diagram illustrates state-specific transitions alongside a potentially shared cancellation path:

~~~mermaid
flowchart TD
    A[cart] -->|continue| B[shipping]
    B -->|continue| C[review]
    B -->|back| A
    C -->|confirm| D[completed]
    C -->|local cancel| E[confirmCancel]
    A -. global cancel .-> F[cancelled]
    B -. global cancel .-> F
    E -->|confirm| F
    E -->|keep| C
~~~

An event does not choose the target state on its own. The meaning of an event depends on the transitions selectable in the current state. Consequently, `continue` can lead to different steps from different states without inventing multiple event names like `continueFromCart` and `continueFromShipping`.

## 2. Local Transitions

A local transition is declared inside the definition of a single state. It is active only while the flow is in the state containing that transition. This is the default choice for navigation steps belonging to a specific screen or part of a workflow.

Example:

~~~xml
<view-state id="cart" view="checkout/cart">
    <transition on="continue" to="shipping"/>
</view-state>

<view-state id="shipping" view="checkout/shipping">
    <transition on="back" to="cart"/>
    <transition on="continue" to="review"/>
</view-state>

<view-state id="review" view="checkout/review">
    <transition on="confirm" to="saveOrder"/>
</view-state>
~~~

In this example:

- `continue` in `cart` means only going to `shipping`.
- `continue` in `shipping` means going to `review`.
- `back` is declared only in `shipping`, so it is an action specific to the address-entry step.
- `confirm` is valid only in `review`, where the user has all information needed to confirm.

Local transitions make a state's behavior readable right where the state is declared. Looking at a `view-state`, a reader immediately sees which events that screen accepts and where each event leads. This is especially valuable when the same event name is reused across multiple states with different destinations.

A transition can also contain actions to execute during the state change. For example, a continue action might call a validator or service before the flow proceeds:

~~~xml
<view-state id="shipping" view="checkout/shipping">
    <transition on="continue" to="review">
        <evaluate expression="shippingService.prepareReview(flowScope.order)"/>
    </transition>
</view-state>
~~~

Actions inside a transition must have clear responsibilities. If the operation can fail, define how errors are surfaced back to the flow and view. Avoid stuffing long business rules into XML expressions; move calculations, data checks, or system calls into Spring beans.

Local transitions fit when:

- An event is valid only in one state or a specific subset of states.
- The destination depends on the current step or data.
- The user can return to the immediately preceding step.
- Each state has different validation or data-checking rules.
- The team wants to see all navigation behavior of a state in one place.

If an event makes sense at only one step, do not promote it to flow-wide scope. For instance, `confirmPayment` should appear only in the payment confirmation state—never as a global transition, because other states lack the context to perform that action.

## 3. Global Transitions

A global transition is declared at the flow level inside the `global-transitions` element. It can be used from multiple states within the same flow definition. This suits events whose meaning spans the journey, such as a request to cancel the workflow.

Example:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="cart" view="checkout/cart">
        <transition on="continue" to="shipping"/>
    </view-state>

    <view-state id="shipping" view="checkout/shipping">
        <transition on="back" to="cart"/>
        <transition on="continue" to="review"/>
    </view-state>

    <view-state id="review" view="checkout/review">
        <transition on="confirm" to="saveOrder"/>
        <transition on="cancel" to="confirmCancel"/>
    </view-state>

    <view-state id="confirmCancel" view="checkout/confirmCancel">
        <transition on="keep" to="review"/>
        <transition on="confirm" to="cancelled"/>
    </view-state>

    <action-state id="saveOrder">
        <evaluate expression="checkoutService.confirm(flowScope.order)"/>
        <transition to="completed"/>
    </action-state>

    <end-state id="completed" view="checkout/completed"/>
    <end-state id="cancelled" view="checkout/cancelled"/>

    <global-transitions>
        <transition on="cancel" to="cancelled"/>
    </global-transitions>
</flow>
~~~

The global `cancel` transition supplies a default cancellation route across the flow's states. In `cart` and `shipping`, there is no local transition for `cancel`, so the global transition handles it and sends the flow to `cancelled`. In `review`, the flow has a local `cancel` transition to `confirmCancel`; the review step's custom behavior is preserved. When the user confirms cancellation on that screen via `confirm`, the local transition routes the flow to `cancelled`.

`global-transitions` is neither an independent flow nor an application-wide setting. It belongs to a specific flow definition. If an application has multiple flows, each flow must declare the global transitions it supports.

Global transitions fit:

- Cancelling a journey from multiple steps.
- A shared exit when the user deliberately leaves the workflow.
- A common navigation event clearly defined for every relevant state.
- A recovery action that can safely execute from many points in the flow.

Think carefully before making an event global. Declaring a global event does not automatically render UI buttons, set up timers, or fire events on its own. Views, integration layers, or application code still have to send the event to the flow. A global transition only defines how the flow reacts when that event is received.

## 4. How Spring Web Flow Chooses a Transition

When a flow is in a state and receives an event, Spring Web Flow searches for a matching transition in the context of the current state. Local transitions take precedence. If the current state has no local transition matching the event, the flow falls back to a matching global transition if one exists.

This rule can be illustrated as follows:

~~~text
Flow is in state S and receives event E
             |
             v
   Is there a local transition for E?
        /           \
      Yes            No
      |               |
      v               v
 Run local       Is there a global transition
 transition         for E?
                    /    \
                  Yes     No
                  |        |
                  v        v
             Run global   No matching
             transition   transition
~~~

This precedence rule lets a flow define default behavior while still customizing states that need special handling. In the checkout example, global `cancel` exits the workflow; `review` alone defines a local `cancel` to ask for confirmation first.

If both a local transition and a global transition declare `cancel`, the current state's local transition wins. Therefore, whenever you add a new local transition, verify whether it intentionally overrides default behavior. A small change in a state can divert an event from the global path onto a local path.

If neither a local nor a global transition matches, the flow has no rule to transition on that event. Depending on the event source and integration setup, the request may be rejected or the execution may raise a no-matching-transition error. Never rely on this default behavior for business control flow; only send events the current state is designed to accept and log enough details when unexpected events occur.

## 5. Firing Events from Views

Spring Web Flow views send events to the active flow execution. In JSP, a submit button can use a parameter name following the `_eventId_` convention:

~~~jsp
<form method="post">
    <button type="submit" name="_eventId_continue">Next</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
~~~

The Next button fires `continue`; the Cancel button fires `cancel`. The same Cancel button can appear across many views of the same flow. When the event arrives at the flow, the current state determines which local transition can handle it; if none matches, a global transition may be used.

Event names in views must match the `on` values in the flow definition. For example, `cancel` and `cancelOrder` are two different events. If the button sends `cancelOrder` while the flow only declares `on="cancel"`, that transition will not be selected.

With HTML, Thymeleaf, or JavaScript, how requests are built varies by integration. Regardless of view technology, ensure the request resumes the right flow execution, sends the right event, and follows the application's request-protection mechanisms. Never assemble URLs or execution keys manually in ways that bypass Spring Web Flow's flow management.

## 6. Designing Global Events Without Breaking Business Rules

Global transitions reduce XML repetition, yet sharing an event creates a contract: every state capable of receiving that event must behave validly. Before making an event global, ask these questions:

1. Does the event genuinely carry the same meaning in every supported state?
2. Does any state need to ask for confirmation, save a draft, or roll back before leaving?
3. Must any operation finish before transitioning to the target state?
4. Could the event arrive while an operation is running or before data has been initialized?
5. When a user sends the event repeatedly, is the behavior safe and consistent?

For example, `cancel` can cancel data entry in `cart` and `shipping`. Yet at `review`, the user has spent time reviewing the order; product requirements may demand a confirmation screen. In that case, a local transition in `review` overrides the global behavior to open `confirmCancel`.

Never use a global transition to bypass resource cleanup or rollback steps. If the workflow has already reserved inventory, created a temporary record, or opened a transaction, cancelling must invoke the service responsible for undoing those effects. Establish a clear cleanup point, ensure it can be called safely regardless of which branch ended the flow, and avoid releasing resources that were already successfully committed.

Guidelines for organizing events:

- Use specific, self-explanatory event names such as `cancel`, `back`, `continue`, and `confirm`.
- Reserve global transitions for genuinely shared behavior, not just to trim a few lines of XML.
- Keep business events such as `approvePayment` and `submitAddress` as local transitions on states that have full context.
- Avoid having multiple global transitions compete to handle the same event.
- Whenever a local transition overrides a global transition, document the reason right in the flow or design docs.
- Name target states clearly to reflect outcomes, such as `cancelled`, `completed`, or `recovery`.

## 7. Global Transitions and Subflows

Each flow definition has its own global-transition scope. When a parent flow launches a subflow, the subflow runs according to its own definition and states. Therefore, never assume the parent flow's global transitions will replace event-handling rules inside the child flow.

For example, the checkout flow invokes an address subflow:

~~~xml
<subflow-state id="collectAddress" subflow="address">
    <input name="customer" value="flowScope.customer"/>
    <transition on="completed" to="review"/>
    <transition on="cancelled" to="cart"/>
</subflow-state>
~~~

The `address` flow must define how to handle its own events, including cancellation if the subflow supports it. Only when the subflow ends and returns the `cancelled` outcome event does the parent flow, sitting at `collectAddress`, handle that end event via its corresponding local transition. This is the contract between the two flows: subflow name, inputs, end events, and outputs must agree.

If the same cancellation semantics are supported in both parent and child flows, declare and test the behavior in each flow. Repeating an event name does not cause two flows to automatically share transitions or scopes.

## 8. Global Transitions and Error Recovery

A user-sent cancel event and a service-thrown exception are two distinct scenarios. A global transition for an event runs only when the flow receives that corresponding event. It does not automatically catch all exceptions, nor does it replace Spring's or the application's error-handling mechanisms.

When a service inside a transition raises an error, classify the failure:

- Invalid user input: surface messages back to the appropriate view and allow editing data.
- Business precondition no longer met (e.g., out of stock): keep the flow at a step that can explain the situation and offer alternatives.
- Transient system error: log it, preserve needed data, and route the user to a retry branch or an appropriate notice.
- Expired or non-existent flow execution: handle as a session-recovery scenario rather than assuming global transitions from an old execution can still run.

If your Spring Web Flow version and project setup support exception-based transitions, you can use them to route a defined set of exceptions to an error state. Clearly declare the exception type, catch scope, and recovery action. Never catch all exceptions and jump straight to a successful end state or silently ignore data-write failures.

A flow can have a global transition for the `cancel` event alongside a separate error-handling mechanism. Separating these two concerns makes it obvious to readers how an intentional user cancellation differs from a system inability to proceed.

## 9. Testing Local and Global Transitions

Transition tests should verify the state before sending the event, the event sent, and the state after the flow handles it. In Spring Web Flow, you can use flow test support to start an execution, set an event on the external context, and resume the flow. Exact APIs should match the library version used by your project.

The table below shows a minimum test matrix for the checkout example:

| Current State | Event | Expected Transition | Target State |
|---|---|---|---|
| `cart` | `continue` | Local | `shipping` |
| `cart` | `cancel` | Global | `cancelled` |
| `shipping` | `back` | Local | `cart` |
| `shipping` | `continue` | Local | `review` |
| `shipping` | `cancel` | Global | `cancelled` |
| `review` | `confirm` | Local | `saveOrder`, then `completed` |
| `review` | `cancel` | Local overriding global | `confirmCancel` |
| `confirmCancel` | `keep` | Local | `review` |
| `confirmCancel` | `confirm` | Local | `cancelled` |

Beyond the happy path, verify these cases:

- An event declared only locally cannot accidentally be triggered from another state.
- Global transitions work in states that do not declare a local transition for the same event.
- Local transitions take precedence when both local and global transitions exist for the same event.
- When no matching transition exists, the application captures the relevant event and state for diagnostics.
- Actions inside a transition run the expected number of times, and action failures are handled as designed.
- Cancelling from each state does not skip required rollbacks or resource releases.
- Subflows handle their own events, and the parent flow handles the returned end events accurately.

Do not check only the final state. If a transition has side effects, verify that data is saved or rolled back properly, services are not invoked redundantly, and the flow leaves no orphaned temporary records behind.

## 10. Common Design Mistakes

| Issue | Consequence | Fix |
|---|---|---|
| Making every event global | States can receive events unsuitable for their business context | Use global transitions only for truly shared behavior |
| Repeating identical transitions in many states | Verbose XML and branches diverge over edits | Consider moving shared behavior into `global-transitions` |
| Unaware that local overrides global | State edits silently alter behavior unnoticed | Check for colliding event names and document intentional overrides |
| Using generic event names for different business actions | Hard to tell what an event means at each step | Name events after specific business actions |
| Assuming global transitions fire events automatically | Flow hangs because nothing ever sends the event | Check views, requests, or event-emitting components |
| Using `cancel` to handle all exceptions | System errors are masked or data is improperly recovered | Separate user events from exceptions and design dedicated error branches |
| Not asserting current state | Tests may traverse a different branch than intended | Assert state before and after every event |
| Ignoring subflow events | Parent and child flows have inconsistent contracts | Test child flows independently and end-event transitions in the parent |

## 11. Process for Deciding Transition Scope

When adding a new event, follow this sequence:

1. Identify which states can trigger the event and what it means in each state.
2. If the event is valid in only one state, declare a local transition inside that state.
3. If the event has the same meaning and handling across many states, consider declaring a global transition.
4. Check whether any state requires special handling; if so, declare a local transition for it and document the intentional override of global behavior.
5. Check actions, validation, cleanup, and business preconditions before the flow moves to the target state.
6. Test every state that might receive the event, including local, global, and unmatched cases.
7. If the event involves a subflow, clearly determine which flow emits the event and which handles the end event.

When reviewing a flow definition, a reader should be able to answer three questions: which events are accepted in the current state, which transition will be chosen, and what conditions must hold before moving to the target state. If the answers depend on hard-to-find global transitions or actions hidden inside controllers, reorganize the flow for clarity.

## Conclusion

Local transitions describe state-specific behavior; `global-transitions` describe shared behavior within a single flow definition. Spring Web Flow prioritizes local transitions whenever an event matches both scopes, enabling a flow to establish a default route while still allowing specific states to override it when business rules require.

Keep local transitions for context-dependent steps, use global transitions for cross-cutting events with consistent semantics, and thoroughly test precedence order. Combined with well-scoped services, proper scope management, and dedicated error handling, this organization keeps multi-step journeys readable, testable, and easy to recover when users or systems must leave the normal path.
