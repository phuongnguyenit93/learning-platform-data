# Resource Cleanup and Post-Termination Behavior Design

In the **Branching and Termination** chapter, routing a flow to an `end-state` is only part of the design. A multi-step web journey may have created temporary data, placed a reservation hold, acquired a lock, opened a temporary document, or recorded a pending transaction. When the user confirms, cancels, or the flow stops continuing, the application must decide which resources to keep, which to release, and what the user sees afterward.

Spring Web Flow provides end states, lifecycle-bound scopes, and flow-termination hooks. Combining these mechanisms with business services, transactions, and expiration policies helps a **SPRING_WEB_FLOW** application terminate journeys in a controlled manner. This lesson focuses on resource cleanup, returning flow results, distinguishing subflow termination from root flow termination, and handling requests arriving after execution has ended.

## 1. What Does Ending a Flow Mean?

A flow is modeled as states and transitions. When the flow reaches an `end-state`, the current flow session ends. An `end-state` can represent different business outcomes, such as:

- The user completes the process and gets confirmed.
- The user actively cancels.
- The request cannot proceed and ends via a dedicated handling branch.
- A subflow completes and returns results to its parent flow.

All of these can be termination points of a flow session, yet their business meanings differ. For example, completing a booking may need to keep the booking record and finalize the hold; cancelling a booking needs to release the hold; while a service error may need to save state so the user can retry.

Booking flow example:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="bookingForm">

    <view-state id="bookingForm" view="bookingForm">
        <transition on="submit" to="review" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="review" view="review">
        <transition on="confirm" to="confirmed" />
        <transition on="back" to="bookingForm" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="confirmed" view="confirmation" />
    <end-state id="cancelled" view="cancelled" />
</flow>
~~~

The flow has two termination outcomes:

- `confirmed`: the user confirms completion.
- `cancelled`: the user cancels the journey.

Defining two separate end states lets the flow express outcomes clearly. Business actions such as finalizing the booking or releasing the hold must be performed at the right step before the flow ends or inside a state-aware termination hook.

## 2. Distinguishing Termination of Flow Session, Subflow, and Flow Execution

Spring Web Flow supports nested flows. Therefore, understand the scope of a termination:

- A **flow session** is one run of a flow definition. When that flow reaches an `end-state`, that flow session ends.
- A **subflow** is a flow invoked from another flow. When the subflow ends, its outcome is returned to the parent flow so the parent can take a transition. The parent flow can remain active.
- A **root flow** is the flow at the root level of the execution. When the root flow ends and no flow sessions remain to continue, the flow execution completes.

For example, an order placement workflow may invoke an address-verification subflow. The address-verification subflow ends with outcome `addressVerified`; the order flow receives that event and moves to the shipping-fee calculation step. Subflow termination does not mean the entire order workflow has ended.

### Lifecycle Diagram

~~~mermaid
flowchart TD
    A["Root flow starts"] --> B["Invoke address verification subflow"]
    B --> C["Subflow runs verification steps"]
    C --> D["Subflow reaches end-state"]
    D --> E["Return event/result to root flow"]
    E --> F["Root flow continues order processing"]
    F --> G["Root flow reaches end-state"]
    G --> H["Root flow execution completes"]
~~~

When designing cleanup, tie responsibility to the exact flow session that owns the resource. If a subflow creates its own temporary resource, it should release that resource when the subflow ends or explicitly transfer ownership to the parent flow. If the parent flow keeps using the resource, do not release it merely because the subflow ended.

## 3. Scope Lifecycles and Data After the Flow Ends

Spring Web Flow provides scopes for storing data with different lifetimes. Choosing the right scope helps the application avoid holding data too long or losing data before it is needed.

| Scope | Lifetime | Example Usage |
|---|---|---|
| Request scope | Within a single current request | Intermediate data used only during request processing |
| Flash scope | Temporarily across one redirect/render cycle via flash mechanism | Short notification after an action |
| View scope | Within the lifecycle of one `view-state` | Data serving one screen and postbacks on that screen |
| Flow scope | Within a flow session lifecycle | Booking data inside a flow |
| Conversation scope | Within the root flow execution lifecycle, shareable between parent and subflows | Correlation IDs or data shared across nested flows |
| Session scope | Within the HTTP session lifecycle | User preferences or appropriate application-session data |

When a flow session ends, data in that session's flow scope is no longer live data for subsequent requests. When the root flow execution completes, the execution's conversation scope also ends. Data in the HTTP session has a broader lifecycle and does not disappear simply because a flow ended.

Do not put all data into session scope "just to be safe." If temporary state of a flow is stored in session scope, users opening multiple tabs can accidentally share or overwrite each other's data. Use flow scope for journey-specific data; use conversation scope only when parent and subflows genuinely need to share; use session scope for data meaningful at the login-session level.

After a flow ends, if another screen needs business data, fetch it from durable storage using an appropriate identifier. Never rely on an ended flow scope to render a confirmation page or process follow-up actions.

## 4. Using the `on-end` Hook for Termination Work

A flow definition can declare `on-end` to run an action when the flow session ends. This hook fits cleanup tasks tied to the flow lifecycle, such as releasing a temporary hold or logging termination status.

Example:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="bookingForm">

    <var name="booking" class="com.example.Booking" />

    <on-end>
        <evaluate
            expression="bookingLifecycle.cleanupAfterFlow(flowScope.booking)" />
    </on-end>

    <!-- Flow states and transitions -->
</flow>
~~~

The `bookingLifecycle` bean can inspect the booking's status to decide what needs to be done:

~~~java
public void cleanupAfterFlow(Booking booking) {
    if (booking == null) {
        return;
    }

    if (booking.isConfirmed()) {
        // Booking is already finalized; retain needed business data.
        return;
    }

    if (booking.hasPendingHold()) {
        reservationService.releaseIfPending(booking.getHoldId());
    }
}
~~~

This example illustrates a cleanup method that can be called multiple times without corrupting state. In a real application, confirmation status must be durably persisted in the business layer, and releasing a hold must check the current status inside an appropriate transaction.

Do not write an `on-end` hook as an unconditional delete command. The hook runs whenever the flow session ends, whether at a completion `end-state` or a cancellation `end-state`. If you delete data or release resources without checking the business outcome, the application could accidentally cancel a booking that was just confirmed.

You can place explicit business actions on each branch:

~~~xml
<action-state id="commitBooking">
    <evaluate expression="bookingService.confirm(flowScope.booking)" />
    <transition on="success" to="confirmed" />
    <transition on="failure" to="confirmationProblem" />
</action-state>

<action-state id="releaseBooking">
    <evaluate expression="bookingService.cancelAndRelease(flowScope.booking)" />
    <transition on="success" to="cancelled" />
    <transition on="failure" to="cancellationProblem" />
</action-state>

<end-state id="confirmed" view="confirmation" />
<end-state id="cancelled" view="cancelled" />
~~~

In this design, confirmation and cancellation execute as explicit business steps with clear outcomes. The `on-end` hook can still handle cleaning up leftover temporary data, but it does not replace confirmation or cancellation operations that require control and reporting results to the user.

## 5. Do Not Rely Solely on `on-end` to Release Resources

Termination hooks are helpful when a flow session goes through a normal termination lifecycle. However, a web journey can be abandoned: the user closes the browser, loses connectivity, the session expires, the application stops, or the server process crashes. Not every abandonment can be handled immediately by a cleanup command inside the flow.

Therefore, resources outside the flow need safeguards at the resource-owning layer:

- **Reservation holds** should have an expiration time. A background job can find and release expired unconfirmed holds.
- **Business locks** should have a lease duration or timeout mechanism to avoid being held indefinitely.
- **Temporary files** should be created in storage with an expiration-based cleanup policy.
- **Database transactions** should be short and finish within a single business request. Never hold a transaction open while a user navigates across multiple screens.
- **Connection resources** such as connections, streams, or external library sessions should be opened and closed within short operation scopes using mechanisms like try-with-resources.

A flow lasting several minutes must never keep a database connection or transaction open for that entire duration. Instead, each action calls a service in a short transaction, saves the required business state, and returns control to the flow.

### Two Layers of Protection for Temporary Resources

~~~mermaid
flowchart TD
    A["Flow creates reservation hold"] --> B["Save holdId and expiration time"]
    B --> C{"Flow ends normally?"}
    C -->|"Cancel / unconfirmed"| D["on-end or cancel branch releases"]
    C -->|"Confirmed"| E["Finalize booking"]
    D --> F["Service checks status and releases"]
    E --> G["Save confirmed status"]
    H["Periodic background job"] --> I["Find expired holds still pending"]
    I --> J["Release expired holds"]
~~~

Cleanup must be **idempotent**: if the same release request is invoked multiple times, subsequent calls must not corrupt an already completed outcome. For instance, `releaseIfPending(holdId)` releases only if the hold is still pending; if already confirmed or released, it returns an appropriate result without repeating side effects.

## 6. Returning Meaningful Results from `end-state`

A terminating flow often needs to supply a result to the caller or to the final screen. Outcomes can be distinguished by `end-state` ID, such as `confirmed`, `cancelled`, or `rejected`. For flows called as subflows, the termination outcome is returned to the parent flow as an event so the parent can select the next transition.

A flow can also declare output data on an `end-state`. Example:

~~~xml
<end-state id="bookingConfirmed" view="confirmation">
    <output name="bookingId" value="flowScope.booking.id" />
</end-state>
~~~

Here, `bookingConfirmed` expresses the flow outcome, while `bookingId` is the output data selected to return to the caller. Export only necessary values; do not return entire flow objects or unnecessary internal data.

When using a subflow, the parent flow can rely on the termination event to distinguish outcomes:

~~~xml
<subflow-state id="booking" subflow="booking">
    <input name="customerId" value="flowScope.customerId" />

    <transition on="bookingConfirmed" to="showConfirmation" />
    <transition on="bookingCancelled" to="showCancellation" />
</subflow-state>
~~~

Corresponding `end-state`s in the subflow must have IDs matching the events the parent handles. If output data is needed, declare outputs explicitly and map data according to the contract between parent and subflow. This prevents the parent flow from directly accessing internal state of an ended subflow.

A good output contract has these traits:

- Output names clearly express business meaning, such as `bookingId`.
- Output values contain the minimum data needed for the next step.
- Each termination outcome has a clear meaning and is handled by the parent flow.
- Critical data has already been durably persisted before the flow returns a success outcome.

## 7. Designing Pages After the Flow Terminates

After a user completes or cancels a flow, the UI must clearly answer what happened and what the user can do next.

| Flow Outcome | Appropriate UI Behavior |
|---|---|
| Confirmed | Display confirmation code, summary details, and link to view details |
| Cancelled | Confirm cancellation succeeded and provide a link back to the feature |
| Ineligible | Explain the reason at an appropriate level and guide next steps |
| Temporary error | Inform user the operation did not complete and provide retry guidance |
| Expired | Explain the old journey is no longer valid and allow starting a new flow |

Do not let the post-termination page depend on flow scope data after the flow has ended. Instead, the confirmation page can use selected outputs or re-query business data using a durable identifier.

For POST requests that end a flow, consider the **Post/Redirect/Get** pattern. After processing succeeds, the application redirects the browser to a safe result URL so refreshing does not resubmit the POST operation. The result page should fetch data from the persisted business identifier while verifying that the current user has permission to view that result.

If the application uses an `end-state` with a directly rendered view, understand how Spring MVC integration handles subsequent requests and browser refresh behavior. You can choose a dedicated result page or a redirect appropriate to your application's view and handler configuration.

## 8. Handling Requests to an Already Terminated Execution

Once a root flow ends, that journey's execution key is no longer a valid way to continue an active flow. Users can still press Back, refresh, or open an old bookmark. Those requests may carry an expired execution key or reference an execution the repository no longer serves.

The application must design clear behavior for these situations:

1. **Refreshing the result page**: re-display the result from persisted business data or the result URL; do not re-run the confirmation action.
2. **Pressing Back to an old screen**: if the execution has ended, inform the user the old journey is no longer valid and provide a link to start over.
3. **Resubmitting an old form**: check business status and request ID to prevent duplicate operations.
4. **Opening a bookmark containing an old execution key**: direct the user to a valid entry point or an expiration notice page.
5. **Session expiration**: require re-authentication if needed, then verify business status before allowing continuation.

Never forge a new execution key by editing an old key or try to resume an ended execution. When starting over is needed, open the flow launch URL so the framework creates a new execution. If a journey can resume from saved data, design a new flow with a step that reloads business state and checks permissions.

### Distinguishing Expiration Errors from Business Errors

| Scenario | Meaning | How to Respond |
|---|---|---|
| Execution key no longer valid | Flow execution is no longer available | Direct to entry point or result page |
| Booking already confirmed | Business process already finished | Display existing result, avoid confirming again |
| Booking already cancelled | Business process ended via cancel branch | Display cancelled status |
| Service did not respond | Unclear whether operation succeeded | Look up by request ID before allowing retry |

This last point is vital: when a request times out, you cannot conclusively assume the business operation failed. The server may have saved the result while the response never reached the browser. Look up status by request ID or transaction ID before letting the user resubmit.

## 9. Error Handling and Observing Termination Timing

Errors can occur before a flow reaches an `end-state`. For example, the booking confirmation service throws an error, or releasing a resource fails. The flow should have appropriate error-handling branches so users understand the state and the system can record follow-up work.

For recoverable errors, transition to a state displaying a notice and allowing retry. For unrecoverable errors, terminate the flow via an error `end-state` after saving appropriate business state. Never swallow an exception and show success if the operation was not confirmed.

`FlowExecutionListener` helps observe the lifecycle of flow executions and flow sessions—such as start events, event processing, state transitions, session termination, or exceptions. Listeners are suitable for logging, timing, and attaching correlation IDs. Do not use listeners as the sole mechanism to release critical business resources, because cleanup must be protected by transactions, idempotency, and expiration policies at the resource-owning layer.

Logs should record helpful fields such as flow ID, state ID, event ID, business request ID, and termination outcome. Avoid logging sensitive form data, tokens, credentials, or entire execution contexts. If execution keys are logged for diagnostics, follow the application's security and log-retention policies.

## 10. Testing Cleanup and Post-Termination Behavior

A flow can run cleanly to an `end-state` yet still leave behind temporary resources or allow duplicate operations. Therefore, tests must cover both resource lifecycles and post-termination requests.

| Scenario | What to Verify |
|---|---|
| User confirms successfully | Business data committed; retained resources are not cleaned up |
| User cancels | Reservation hold or temporary resources are released |
| Subflow ends | Parent receives right event and outputs; subflow's own resources are handled |
| Root flow ends | Flow scope and conversation scope are no longer used as live state |
| Cleanup called twice | Does not mistakenly release finalized resources and causes no duplicate-call error |
| User closes browser | Temporary resources are released via TTL or background job |
| Old execution key resubmitted | Does not resume ended flow and does not repeat business operation |
| Response times out after commit | Retry request looks up existing status instead of creating a second transaction |

At the unit-test level, test the cleanup service across `pending`, `confirmed`, `cancelled`, and `expired` states. At the flow-test level, drive confirm and cancel events, then verify the ending state, outputs, and service calls. At the integration level, send follow-up requests with an old execution key and verify the application responds with the designed behavior.

Also test cleanup failure cases. For instance, the service releasing a reservation hold is unreachable. The application must record a retry need or rely on TTL later, rather than silently ignoring it and treating the resource as released.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Single `end-state` for every outcome | Hard to distinguish confirmation, cancellation, and error | Define `end-state`s per business outcome |
| Using `on-end` to delete all data | May delete data that was just confirmed | Perform conditional cleanup based on business status |
| Cleaning up only on normal flow end | Resources linger when users abandon or server crashes | Use TTL, leases, and background jobs |
| Keeping a transaction open across the flow | Long locks, wasted connections, easy contention | Use short transactions per operation |
| Putting temporary flow data in session scope | Tabs can overwrite each other's state | Use flow scope or conversation scope appropriately |
| Parent assumes subflow ending ends root flow | Parent journey stops or loses results | Handle subflow event/output and continue parent flow |
| Result page reads expired flow scope | Data lost or errors on refresh | Persist data durably and use an identifier |
| Resubmitting POST after timeout without status lookup | Risk of duplicate transactions | Use idempotency keys and check status before retrying |

## 12. Practice: Safely Terminating a Booking Flow

Extend the booking flow from the beginning of the lesson to handle confirmation, cancellation, and temporary resources.

1. When starting the flow, create a time-limited reservation hold in the business layer and store `holdId` in flow scope.
2. Create a `confirmed` branch that calls the service to finalize the booking and stores `bookingId`.
3. Create a `cancelled` branch that calls the service to release a still-pending hold.
4. Declare `on-end` calling a safe cleanup method that checks status and can be invoked multiple times.
5. Declare output `bookingId` on the success `end-state` so the parent flow or result page receives the needed identifier.
6. Create a result page reading booking data from storage using `bookingId`, independent of the ended flow scope.
7. Try refreshing the result page and confirm the confirmation action does not re-run.
8. Resubmit a request with an old execution key and verify the application directs the user to appropriate expiration behavior.
9. Simulate user abandonment; confirm the background job releases the hold after TTL expires.
10. Call cleanup twice and verify resource state remains correct.

After practicing, answer for yourself:

- When a subflow reaches an `end-state`, what happens to the parent flow?
- How long do data in flow scope and conversation scope survive?
- Why can you not rely solely on `on-end` to clean up all resources?
- When a user refreshes after the flow ends, where should the result page load data from?
- How do you prevent confirming a booking twice if the first request times out?

## 13. Key Takeaways

An `end-state` terminates the current flow session; if it is a subflow, the parent flow can receive the event and outputs and continue. When the root flow ends, the execution completes and scopes tied to that execution are no longer state storage for a new journey. Choose `end-state`s according to business outcomes, use outputs to return minimal data, and use `on-end` for conditional cleanup.

Critical resources must be managed in the business layer with short transactions, idempotent operations, and expiration times where needed. Post-flow pages should load persisted data by durable identifiers; requests carrying old execution keys must be handled as an already-ended journey. This design helps **SPRING_WEB_FLOW** terminate cleanly, protect resources, and maintain consistent behavior when users go back, refresh, or abandon a workflow.
