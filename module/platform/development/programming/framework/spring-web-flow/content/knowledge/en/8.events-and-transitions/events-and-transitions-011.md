# Back, Continue, Confirm, and Cancel Events

In the **Events and Transitions** chapter, this lesson implements the common navigation actions of a multi-step journey: the user continues from a form to a review screen, goes back to edit data, confirms to finish, or cancels the workflow. Spring Web Flow models these operations as events and transitions attached to each state. As a result, the control flow of the **SPRING_WEB_FLOW** module is cleanly modeled through states, events, transitions, and subflows instead of letting controllers pick the next step via sprawling conditional branches.

A button only sends an event. The flow definition itself decides what that event means in the current state and where it leads. Separating these two parts helps you design journeys that are readable, testable, and preserve data throughout the session.

## Learning Outcomes

After this lesson, you will be able to:

- Explain the relationship between view-submitted events and transitions in a flow definition.
- Declare continue, back, confirm, and cancel events.
- Fire events from JSP forms using Spring Web Flow's parameter naming convention.
- Preserve form data when the user returns to a previous state.
- Place business operations at confirmation time and handle cancellation per the workflow's lifecycle.
- Diagnose common errors when events fail to match transitions or requests fail to resume the proper flow execution.

## 1. How Do Events and Transitions Work Together?

An **event** is a signal describing what the user just requested, such as **continue**, **return**, **confirm**, or **cancel**. A **transition** is a rule in the flow definition that receives that event and specifies the target state. An event does not navigate to any state by itself; it needs a matching transition in the active state.

For example, when the user is in the **edit** state:

- The **continue** event moves to the **review** state.
- The **cancel** event moves to the **cancelled** end state.

When the user is in the **review** state:

- The **return** event moves back to **edit**.
- The **confirm** event runs the confirmation operation and moves to **completed**.
- The **cancel** event terminates the active workflow.

These event names are application-defined conventions. Spring Web Flow attaches no built-in business meaning to the words **continue**, **return**, **confirm**, or **cancel**. Their meaning is defined by each state's transitions. Hence, the same **cancel** event can be declared in multiple states and all lead to one end state.

Processing a user action can be visualized as follows:

~~~mermaid
flowchart TD
    A[User acts on the view] --> B[Form sends event with flow execution]
    B --> C[Spring Web Flow resumes current execution]
    C --> D{Does event have a transition in current state?}
    D -->|Yes| E[Run transition action if present]
    E --> F[Move to target state]
    F --> G{Target state}
    G -->|View-state| H[Render next view]
    G -->|End-state| I[End flow]
    D -->|No| J[Check event name and transitions]
~~~

A flow continuation request must bind to the exact flow execution. Spring Web Flow views supply the current execution URL; forms must submit requests to that URL so the system knows which workflow instance to resume. Replacing `action` with a fresh launch URL can spawn a new flow execution instead of handling the event in the open journey.

## 2. Declaring a Flow with Four Actions

Suppose an application has an order-creation workflow. The user enters recipient details on the first screen, reviews them on the confirmation screen, and then confirms or cancels.

Create a flow XML file, e.g. **order-flow.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="order" class="com.example.order.OrderForm"/>

    <view-state id="edit" view="order/edit" model="order">
        <transition on="continue" to="review"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="review" view="order/review" model="order">
        <transition on="return" to="edit"/>

        <transition on="confirm" to="completed">
            <evaluate expression="orderService.confirm(order)"/>
        </transition>

        <transition on="cancel" to="cancelled"/>
    </view-state>

    <end-state id="completed" view="order/completed"/>
    <end-state id="cancelled" view="order/cancelled"/>
</flow>
~~~

In this example:

| Component | Meaning |
|---|---|
| **order** | Workflow data object, declared at flow level so it can span multiple states. |
| **edit** | `view-state` for entering or editing details. |
| **review** | `view-state` displaying data for user review. |
| **continue** | Moves from **edit** to **review**. |
| **return** | Moves from **review** back to **edit**. |
| **confirm** | Calls the domain service to confirm, then moves to **completed** if successful. |
| **cancel** | Moves to **cancelled** and terminates the flow. |

The **var** element declares a flow-scoped data object. Thus, when the **return** transition brings the user from **review** back to **edit**, the **order** object stays inside the same flow execution. Users can adjust previously entered fields instead of restarting the process.

**end-state** marks the termination point of a flow. Here, **completed** and **cancelled** have dedicated views to show the outcome to the user. Entering an end-state terminates the current flow execution after handling the workflow outcome.

The **orderService.confirm(order)** expression illustrates a business service call. The **orderService** bean must be configured in Spring with the matching method. If confirmation can fail due to changed data, out-of-stock items, or business rule violations, the service must report errors in a way the application handles; only transition to the success screen once the business operation has truly completed.

## 3. Firing Events from Forms

In Spring Web Flow views, submit button names can follow the **_eventId_<event-name>** convention. The part after **_eventId_** is the exact event ID that the transition receives.

### Input Screen

Example JSP **order/edit.jsp**:

~~~jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<h1>Order Details</h1>

<form:form modelAttribute="order"
           action="${flowExecutionUrl}"
           method="post">

    <label for="recipientName">Recipient Name</label>
    <form:input id="recipientName" path="recipientName"/>

    <label for="deliveryAddress">Delivery Address</label>
    <form:input id="deliveryAddress" path="deliveryAddress"/>

    <button type="submit"
            name="_eventId_continue"
            value="continue">Next</button>

    <button type="submit"
            name="_eventId_cancel"
            value="cancel">Cancel</button>
</form:form>
~~~

The **Next** button sends the **continue** event. Spring Web Flow finds the transition with **on="continue"** in the **edit** state and transitions to **review**. The **Cancel** button sends the **cancel** event, moving the flow to the **cancelled** end-state.

The **action="${flowExecutionUrl}"** attribute targets the current flow execution's URL. When rendering the view, Spring Web Flow supplies this URL along with the execution identifier. Preserving the execution URL is essential so POST requests resume the right active flow.

The **modelAttribute="order"** attribute binds the form to the **order** object declared in the flow. The **recipientName** and **deliveryAddress** fields require corresponding properties and getters/setters in the **OrderForm** class. If Spring Security CSRF protection is enabled, the form must also include the CSRF token per your application's security configuration.

### Review and Confirmation Screen

Example JSP **order/review.jsp**:

~~~jsp
<h1>Review Order Details</h1>

<p>Recipient: ${order.recipientName}</p>
<p>Address: ${order.deliveryAddress}</p>

<form action="${flowExecutionUrl}" method="post">
    <button type="submit"
            name="_eventId_return"
            value="return">Back to Edit</button>

    <button type="submit"
            name="_eventId_confirm"
            value="confirm">Confirm Order</button>

    <button type="submit"
            name="_eventId_cancel"
            value="cancel">Cancel Workflow</button>
</form>
~~~

Each button fires its own event. Clicking **Back to Edit** returns the flow to **edit**; clicking **Confirm Order** runs the **confirm** transition's service call; clicking **Cancel Workflow** ends the flow at **cancelled**.

Event names must match the **on** attribute in flow XML. For instance, a button named **_eventId_return** fires **return**, not **back**. If you rename an event in the view, update the corresponding transition too.

## 4. Preserving Data When Going Back

Going back is an ordinary transition in the flow. It does not mean the browser merely reloads a cached page. When the user submits the **return** event, Spring Web Flow transitions the flow execution from **review** back to **edit**.

In our example, **order** is declared at flow scope, so its data persists across the flow execution. The user can edit one field and proceed to the review screen once more.

Distinguish data scopes:

| Scope | Lifetime and Usage |
|---|---|
| **viewScope** | Data tied to a single `view-state`; suited for temporary state belonging only to that screen. |
| **flowScope** | Data living throughout a flow execution; suited for forms retained across multiple states. |
| **conversationScope** | Data shared across a conversation containing a flow; suited when related flows need to share information. |

An object declared with flow-level **var**, as shown above, lives in flow scope. If you place data solely in **viewScope**, do not assume that data remains intact after leaving the state and coming back. Choose the scope matching the required lifetime of the data.

Never use a back event to start a brand-new flow execution. Doing so loses data held in the old execution and spawns two independent journeys. Always send events to the current execution's URL.

In addition, test the application's Back button separately from the browser's Back button. Browser history can re-display stale content or resubmit an earlier request; it does not replace a **return** transition in the state machine.

## 5. Confirm and Cancel Must Have Clear Business Semantics

The **confirm** event is usually the boundary where temporary form data turns into a binding business operation—such as placing an order, booking a reservation, or recording a transaction. Therefore, never treat a button click as proof that the operation is valid. Server-side services must still verify data, user permissions, and current preconditions before persisting results.

In the sample flow, confirmation is invoked right inside the transition:

~~~xml
<transition on="confirm" to="completed">
    <evaluate expression="orderService.confirm(order)"/>
</transition>
~~~

The **evaluate** command runs when the transition triggers. If the service confirms successfully, the flow advances to **completed**. If the service throws an exception or detects invalid conditions, the application needs an error-handling strategy so the user sees a message and can continue or fix data. Never show a success screen before the confirmation action has completed.

For actions susceptible to duplicate submissions via double-clicks, page reloads, or flaky networks, domain services should enforce safe repeatability (idempotency). For instance, a unique order key or request token can prevent creating two orders from one confirmation intent. This safeguard belongs in the business and persistence layers; merely disabling a button after the first click is not enough to guarantee no duplicates occur.

The **cancel** event must also be defined in context:

- If the user is simply leaving an unsaved form, cancelling can end the flow and discard temporary data.
- If the flow holds temporary resources like a reservation lock or saved draft, cancelling may need to call a service to release the lock or mark the draft cancelled.
- If an order has already been confirmed, cancelling that order is a separate business workflow requiring status checks, permissions, fees, or reversal rules. Never use an unconfirmed-flow end transition to mimic cancelling an already-committed transaction.

In the sample flow, **cancelled** simply means the open workflow ended by cancellation. It does not automatically roll back a transaction already committed to the system.

## 6. Testing All Four Events

Test each event in the exact state where it fires, then verify the data and resulting state. Below is a minimum test matrix for the **order** flow:

| Current State | Sent Event | Expected Result |
|---|---|---|
| **edit** | **continue** | Moves to **review**; entered data is shown for review. |
| **edit** | **cancel** | Terminates flow at **cancelled**. |
| **review** | **return** | Returns to **edit**; data in flow is preserved. |
| **review** | **confirm** | Confirmation service is called; on success, flow reaches **completed**. |
| **review** | **cancel** | Terminates flow at **cancelled** per workflow cancellation policy. |

When testing in a browser, inspect the execution URL and preserve session cookies between requests. In automated tests, simulate the sequence of POSTs on the same flow execution rather than testing isolated URLs. Assertions should verify the resulting state or view, data preservation after going back, and that the confirmation service runs only when the **confirm** event is sent.

Error scenarios to test:

| Symptom | Causes to Investigate |
|---|---|
| Clicking button does not change state | Wrong parameter naming convention, event ID mismatch with transition, or form not submitting POST. |
| Request launches a new flow | Form submits to the launch URL instead of the current execution's **flowExecutionUrl**. |
| Going back loses data | Data stored in a scope shorter-lived than the flow, or form binding did not update the target object. |
| Confirming twice produces two results | Business service does not handle duplicate requests safely (idempotently). |
| Cancelling leaves temporary resources behind | Cancellation path omitted required release or cleanup actions. |
| User navigates back after flow already ended | Old execution is no longer active; start a fresh workflow or show an appropriate completion status. |

## 7. Principles for Designing Maintainable Transitions

Name events after actions users understand, keeping naming consistent between views and flow XML. An event expresses intent, while a transition specifies in which state that intent is valid and where it leads.

Place data-mutating business operations on the appropriate transition or inside a dedicated `action-state` whenever the workflow needs multiple success/failure branches. Critical checks—such as confirmation authorization, data validity, and order status—must happen on the server side. The view only fires signals; it never decides business outcomes.

Store multi-screen data in **flowScope** or another suitable scope, and place data in **conversationScope** only when it truly needs to be shared across related flows. Keep the meaning of **cancel** in an incomplete flow separate from the business workflow of cancelling an already-confirmed transaction. This ensures transitions accurately reflect the workflow's lifecycle.

When expanding the journey, extract shared groups of steps into subflows—such as address verification or payment method selection. The parent flow stays responsible for high-level navigation events like continue, back, confirm, and cancel; the subflow handles specialized work and returns its outcome to the parent flow.
