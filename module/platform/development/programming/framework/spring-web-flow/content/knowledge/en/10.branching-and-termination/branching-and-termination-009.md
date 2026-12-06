# Preparing Outputs Before Scope Data Is Lost

In the **Branching and Termination** chapter, this lesson focuses on an error-prone moment in Spring Web Flow: data resides in a scope whose lifecycle is about to end, yet the next state, parent flow, or caller still needs to use that data. We will determine when each scope is released, move data to a place with an appropriate lifecycle, and declare outputs at the termination point so results do not vanish along with the flow.

Spring Web Flow orchestrates journeys through states, events, and transitions. Each flow execution has its own data; a subflow has its own lifecycle but can share a conversation with its parent flow. Therefore, when designing branches and termination points, answer two questions: how long does the data live, and who needs to receive it after the current step finishes?

## 1. Why Prepare Outputs Before Leaving a Scope?

A scope determines how long a value remains accessible. Once a scope ends, data inside it is no longer a reliable source for the next step. For example:

- A user picks a time slot in `viewScope`. When the flow leaves the view state, view scope ends; the subsequent review state should not depend directly on a selection sitting inside the closed scope.
- A payment flow keeps a receipt in `flowScope`. When the payment subflow ends, the subflow's flow scope is released; the parent flow needs to receive the receipt via an output.
- A booking flow holds a record in `flowScope`. When the root flow ends, flow scope is released; callers need to receive the booking ID or final result via flow outputs.

What you must do is **transfer or export the value while the source still exists**. You can copy data to a broader scope, declare outputs on an end state, or persist data durably via a service before the flow ends. Never wait until the next request and try to read from an expired scope.

## 2. Understanding the Lifecycle of Each Scope

Spring Web Flow provides these common scopes:

| Scope | Lifetime | When to Use |
| --- | --- | --- |
| `requestScope` | Within the current HTTP request. | Temporary values needed only while handling a single request. |
| `flashScope` | Short-lived across a request boundary, typically to show messages on the next render. | Post-redirect notices or temporary results needed on the immediate next request. |
| `viewScope` | While the current view state remains active. | Screen-specific data, such as temporary selections or display state. |
| `flowScope` | Throughout a single flow execution. | Models and business data needed across multiple states of the same flow. |
| `conversationScope` | Across the root flow and related subflows in the conversation; ends when the root conversation ends. | Data that needs to be shared between parent and child flows. |

You can visualize the lifecycles from shortest to longest as follows:

```mermaid
flowchart TD
    A[HTTP request begins] --> B[requestScope]
    B --> C[flashScope: short-lived transfer across requests]
    C --> D[viewScope: within one view state]
    D --> E[flowScope: within one flow execution]
    E --> F[conversationScope: root flow and subflows]
    F --> G[Conversation ends]
```

The diagram emphasizes relative longevity; `flashScope` is a short-lived transfer mechanism across requests rather than a parent layer enclosing the other scopes. Each scope serves a specific purpose—never pick a scope merely because it lives longer.

`viewScope` requires attention when leaving a screen. `flowScope` requires attention when a flow ends. For subflows, distinguish the subflow's flow scope from shared conversation scope. A value in a subflow's flow scope does not automatically appear in the parent's flow scope.

## 3. Copying Data Before a View State Ends

Suppose a user picks a time slot. The selection data serves only the slot-picking screen, so it is placed in `viewScope`. When the user clicks continue, the flow must move the selection into `flowScope` for the review state to use.

```xml
<view-state id="chooseSlot" view="booking/choose-slot">
    <on-entry>
        <evaluate expression="slotService.createSelection()"
                  result="viewScope.selection" />
    </on-entry>

    <transition on="continue" to="review" />

    <on-exit>
        <evaluate expression="viewScope.selection.slotId"
                  result="flowScope.selectedSlotId" />
    </on-exit>
</view-state>

<view-state id="review" view="booking/review">
    <!-- Use flowScope.selectedSlotId to load or display the selection. -->
</view-state>
```

`on-entry` initializes view-specific data. `on-exit` runs when leaving the state, while the view state's data is still accessible. The action copies `slotId` to `flowScope` so the `review` state can continue using it after `viewScope` ends.

Copy only the fields actually needed, such as an ID or a small DTO, rather than copying an entire UI object loaded with transient display state. If data arrives from a request, validate and move the value into an appropriate scope during that same request before the request ends. Never use `requestScope` to hold data across multiple steps.

If the entire selection must survive after the flow ends, call a service to persist it to business storage before termination and export only a reference code. Web Flow scopes manage navigation state; they do not replace a database.

## 4. Declaring Outputs on an End State

When a flow is about to end, `flowScope` still holds data for output expressions to read. Declare the values to return right on the `end-state`:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="details" view="booking/details">
        <transition on="review" to="review" />
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="confirm" to="complete" />
    </view-state>

    <end-state id="complete" view="booking/complete">
        <output name="bookingId" value="flowScope.booking.id" />
        <output name="confirmationCode" value="flowScope.booking.confirmationCode" />
    </end-state>
</flow>
```

Each `output` element names a value exported from the flow. `name` is the output key used by the receiver; `value` is the expression reading data from the flow context. The expression is evaluated when the flow enters the end state, before the flow's state is released. Therefore, read outputs directly from scopes that are still alive at that moment.

Export only data needed by the caller. For the booking example, `bookingId` and `confirmationCode` are usually more useful than the entire `Booking` object. The receiver can use the ID to fetch the latest record through a service. This reduces data crossing flow boundaries and avoids leaking internal properties.

Terminating a root flow in Spring MVC usually renders a view or redirects according to the flow handler configuration at the same time. Declaring outputs does not mean Spring MVC automatically turns those attributes into JSON or appends them to the response body. If launching the flow via programmatic APIs, the caller can read outputs from the flow execution outcome; if using MVC, explicitly decide which view or handler receives the result.

## 5. Returning Outputs from a Subflow to a Parent Flow

A subflow is an independent flow invoked from a `subflow-state`. The child flow has its own `flowScope`. When the child flow ends, data in its private scope is lost along with that execution. For the parent flow to receive results, declare outputs on the child flow's end state and read event attributes in the `subflow-state` transition.

Example child flow `payment` exporting a receipt number:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="pay" view="payment/pay">
        <transition on="success" to="paid" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="paid">
        <output name="receiptNumber" value="flowScope.receipt.number" />
    </end-state>

    <end-state id="cancelled" />
</flow>
```

The parent flow passes the booking ID into the child flow and receives the receipt when the child flow emits termination event `paid`:

```xml
<subflow-state id="payment" subflow="payment">
    <input name="bookingId" value="flowScope.booking.id" />

    <transition on="paid" to="complete">
        <evaluate expression="currentEvent.attributes.receiptNumber"
                  result="flowScope.receiptNumber" />
    </transition>

    <transition on="cancelled" to="review" />
</subflow-state>
```

The names `paid` and `cancelled` correspond to the IDs of the end states in the child flow. The end state's output attributes are placed into the attributes of the subflow termination event. The `paid` transition reads `receiptNumber` from `currentEvent.attributes` and saves it into the parent's `flowScope`. Once the transition finishes, the parent flow can display the receipt or export it on its own end state.

Both outcome streams can be handled differently: `paid` continues to completion; `cancelled` goes back to review. If the child flow ends at another end state for which the parent lacks a matching transition, add an appropriate branch or handling rule so the result does not fall into an unexpected state.

## 6. Distinguishing Outputs from Shared Scopes

`conversationScope` allows parent and subflows to access shared data within the same conversation. That is useful when two flows need to collaborate on a shared context, but it does not replace output mapping.

| Need | Appropriate Approach |
| --- | --- |
| Parent flow needs an explicit result after a subflow ends. | Declare `<output>` on the subflow's end state and read `currentEvent.attributes` in the parent's transition. |
| Parent and subflow need shared access to data while both are running. | Use `conversationScope` if the data genuinely belongs to the entire conversation. |
| Next state needs data from the view state just exited. | Copy from `viewScope` to `flowScope` in an action before view scope is released. |
| Caller needs results after the root flow ends. | Declare outputs on the root flow's end state and read from the execution outcome if launched programmatically. |
| Data must outlive the session or be used in another request/device. | Persist via a service into durable storage; export an ID or reference code. |

Sharing scopes and exporting outputs serve two different goals. Shared scopes allow accessing data while related flows are still active. Outputs define what data crosses the termination boundary and gets handed to the caller. If you only need to return a few results from a subflow, output mapping clarifies the parent/child contract far better than letting the parent arbitrarily read numerous variables from conversation scope.

## 7. Combining Termination Branches and Outputs

A flow can have multiple end states for different business outcomes. Each end state should export values fitting that outcome.

```xml
<decision-state id="checkAvailability">
    <if test="bookingService.hasCapacity(flowScope.booking)"
        then="confirm"
        else="unavailable" />
</decision-state>

<view-state id="confirm" view="booking/confirm">
    <transition on="submit" to="completed" />
</view-state>

<end-state id="completed" view="booking/completed">
    <output name="result" value="'CONFIRMED'" />
    <output name="bookingId" value="flowScope.booking.id" />
</end-state>

<end-state id="unavailable" view="booking/unavailable">
    <output name="result" value="'UNAVAILABLE'" />
    <output name="bookingId" value="flowScope.booking.id" />
</end-state>
```

The flow terminates with `completed` when capacity is available and the user confirms; it terminates with `unavailable` when booking is no longer possible. Callers can distinguish the result by end state or the `result` output. Each end state should export only data meaningful to that outcome. If a cancel branch has no valid booking ID, do not try to export a dummy value just to make every output look identical.

For termination branches, check:

1. Every business branch reaches a declared state or end state.
2. Output expressions reference only data guaranteed to exist on that branch.
3. Return values have consistent names and data types across branches when receivers expect a uniform contract.
4. Data needing long-term persistence has been durably saved before ending the flow.

## 8. Handling Missing or Invalid Data Cases

Not every termination has complete data to export. For instance, the user cancels before finishing the form, the session expires, or a service fails to create the record. Output design must reflect these cases.

- **Cancellation before business data exists:** use a dedicated cancel end state; export a reference code only if one was validly created.
- **Validation failure:** keep the flow on the view state or return to an input state. Do not terminate the flow successfully just to carry an error message.
- **Service failure before saving:** route to a retryable error branch or terminate with a defined error outcome. Never export the ID of a record that does not exist.
- **Service saves successfully but response is interrupted:** use a request/idempotency key to query back the result, avoiding creating a second record or payment.
- **Expired execution:** treat the old flow as no longer usable; guide the user to restart and look up durable data by reference code if business rules allow.

Output expressions should be safe for the branch they belong to. If a property can be `null`, explicitly decide whether the output may be null or needs a default value. Never let an expression traverse deep properties on an uninitialized object, because an output evaluation error can prevent the flow from ending as expected.

## 9. Testing Data Transfer Across Scope Boundaries

A test that only asserts the final state is not enough. You must verify that values are transferred at the right moment and the receiver actually reads them.

| Scenario | What to Verify |
| --- | --- |
| Leaving slot-selection view state | Value is copied from `viewScope` to `flowScope`; review state reads the exact ID. |
| Subflow ends successfully | End state exports receipt; subflow event carries the attribute; parent flow stores the value. |
| Subflow is cancelled | Parent flow takes the `cancelled` branch; does not retain stale receipts from another run. |
| Root flow completes | End state output contains the exact booking ID and confirmation code. |
| Flow ends with error or cancellation | Output contains no dummy data or unsaved IDs. |
| Execution expires | Application handles expired state and does not attempt to read old scopes. |

Test examples for subflows should use recognizable dummy data, such as `receiptNumber = "R-1008"`. After the child flow ends with `paid`, assert that the parent flow's `flowScope.receiptNumber` equals that exact value. A separate test for `cancelled` must verify the transition back to review and that no receipt is assigned.

For root flows launched via `FlowExecutor`, inspect the output map of the execution outcome. With MVC integration tests, send consecutive requests carrying the Web Flow-managed execution key, verify the final view displays the required data, and do not assume the output map automatically appears in the HTTP response. Also test repeated requests to verify data writes are not executed twice.

## 10. Common Mistakes When Preparing Outputs

- Reading `viewScope` in the next state after the view state has ended. Copy the value in `on-exit` or an action before leaving the state.
- Reading variables from a subflow's `flowScope` inside the parent flow as if both flows shared the same flow scope. Export values in the end state and read event attributes.
- Ending the flow and only then calling a service to look up data that existed solely in a scope. Persist durably before ending or export an ID while the scope is alive.
- Putting everything in `conversationScope` just to avoid losing values. This extends data lifetimes unnecessarily and blurs the output contract between flows.
- Exporting an entire entity even though the receiver only needs an ID. Pick minimal output fields.
- Declaring outputs on one end state while forgetting another termination branch. Audit every path, including cancellations and errors.
- Using flash scope as a multi-step data store. Flash scope is only suitable for short-lived transfers across a request.
- Failing to check for null or business state before evaluating output expressions. Ensure source data exists on each branch.

## 11. Hands-on Workflow

For a booking flow, you can implement in this order:

1. Create the time-slot selection in `viewScope` and transfer `slotId` to `flowScope` upon leaving the view state.
2. Use `flowScope` to display the review screen and confirm business rules.
3. Extract payment into a subflow, passing `bookingId` into the child flow.
4. On the subflow's success end state, export `receiptNumber`; on the cancel end state, export no receipt.
5. In the parent flow, read the output from `currentEvent.attributes` and save the result in the parent's `flowScope`.
6. Before the root flow terminates, ensure business data is durably persisted and export the necessary `bookingId` and `confirmationCode`.
7. Test success, out-of-capacity, cancellation, service failure, repeated requests, and expired execution branches.

Once finished, every lifecycle boundary has a clear data-transfer strategy: screen data moves into flow scope before the view closes; subflow data returns via outputs; root flow data exports at the end state; long-lived data is saved via services. That way, transitions and termination branches can evolve without losing the business results that need to be handed off.
