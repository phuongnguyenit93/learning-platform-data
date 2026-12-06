# Cleaning Up Data on Step Transitions, Flow End, or Session Expiration

In the **Data and Scopes** chapter, choosing the right scope keeps data alive for the exact timespan of a web journey. In **SPRING_WEB_FLOW**, data can live in `request`, `flash`, `view`, `flow`, or `conversation` scope. Each scope has its own lifecycle. When users transition between steps, finish a flow, or let their HTTP session expire, temporary data and resources must be released promptly to avoid retaining information too long, wasting memory, or leaving half-finished business state behind.

This lesson uses a booking process as an example. During input, the flow may hold a draft, search results, and a temporary reservation hold ID. We will determine which data expires automatically with its scope, which data requires proactive removal, and which resources must be cleaned up even when a session disappears abruptly.

## 1. Scope Lifecycles

Spring Web Flow provides multiple scopes to store data for different durations:

| Scope | Lifecycle | Suitable example |
|---|---|---|
| `requestScope` | Within the current HTTP request. | Values used only while handling one request, such as input for a single action. |
| `flashScope` | Short-lived data crossing a flow pause point and cleared after the flow resumes and renders. | A one-time message to display on the next view. |
| `viewScope` | While the flow stays in the same `view-state`; destroyed when leaving the view state. | Temporary UI state of a single screen, such as an active tab. |
| `flowScope` | Throughout one flow execution; released when the flow ends. | A booking draft or data needed across multiple steps of the same flow. |
| `conversationScope` | Throughout the conversation starting from the top-level flow, including subflows; released when the root flow ends. | Data genuinely shared between the parent flow and subflows. |

Pick the shortest-lived scope that satisfies your requirement. For example, search results used only on the current screen belong in `viewScope`; a draft spanning multiple screens belongs in `flowScope`. Do not place everything in `conversationScope` or store everything in the HTTP session, as that keeps data alive longer than necessary.

Note that `requestScope`, `flashScope`, `viewScope`, `flowScope`, and `conversationScope` are Web Flow-managed scopes. Their lifecycles differ from Spring session-scoped beans or `HttpSession` itself.

## 2. Data Automatically Released on Step Transitions

Not all data requires manual deletion calls. When placed in the right scope, Web Flow handles most of the lifecycle automatically:

- When a request completes, data in `requestScope` is not carried to the next request.
- When the flow resumes and renders, one-time data in `flashScope` is cleared per the flash lifecycle.
- When the flow leaves a `view-state`, that state's `viewScope` ends.
- When a flow finishes, that flow's `flowScope` ends.
- When the top-level flow finishes, the conversation's `conversationScope` ends, including data shared with subflows.

For example, tab state needed only on the details screen can live in view scope:

```xml
<view-state id="enterDetails">
    <on-entry>
        <set name="viewScope.activeTab" value="'contact'" />
    </on-entry>

    <transition on="continue" to="review" />
</view-state>
```

When the flow moves from `enterDetails` to `review`, `viewScope.activeTab` from the old screen is no longer part of the new view state. No extra delete statement is needed for this UI value.

Short-lived notifications can be placed in flash scope before moving to the next view:

```xml
<transition on="save" to="saved">
    <set name="flashScope.notice" value="'Draft saved.'" />
</transition>
```

The target view can display the message on the next resume. Flash scope fits one-time display data; never use it to hold long-lived business state.

## 3. Removing Data Early When Leaving a Step

Sometimes data belongs to `flowScope` yet is needed only for part of the journey. For instance, a list of search results is needed only on the room-selection screen. Once the user picks a room, you can remove it immediately to shorten retention.

You can use transition actions or a state's `on-exit` for cleanup. Example using `on-exit`:

```xml
<view-state id="chooseRoom">
    <on-exit>
        <evaluate expression="flowScope.remove('searchResults')" />
        <evaluate expression="flowScope.remove('temporaryFilters')" />
    </on-exit>

    <transition on="selected" to="guestDetails" />
</view-state>
```

Upon leaving `chooseRoom`, both attributes are removed from flow scope. Use `flowScope.remove('attributeName')` when a specific attribute must be cleared before the whole flow finishes. If the data belongs strictly to one screen, consider placing it in `viewScope` from the start so Web Flow releases it automatically when the state ends.

Another option is placing the action directly on a transition so cleanup ties to a specific event:

```xml
<transition on="selected" to="guestDetails">
    <evaluate expression="flowScope.remove('searchResults')" />
</transition>
```

Delete data only after it is no longer needed. If the target state or a downstream action still requires that data, keep it in the appropriate scope or transfer needed results to an attribute with a longer lifecycle.

## 4. Cleanup When the Flow Ends

When a flow reaches an `end-state`, Web Flow terminates the flow execution and releases `flowScope`. If it is a top-level flow, its conversation also ends. However, a flow often creates resources outside flow memory—such as an inventory hold ID, a temporary uploaded file, or a database draft record. Those external resources do not disappear automatically just because scopes are destroyed.

A flow definition can use the `<on-end>` callback to run cleanup logic before the flow ends:

```xml
<flow>
    <var name="booking" class="com.example.booking.BookingDraft" />

    <on-end>
        <evaluate expression="bookingFlowCleanup.releaseTemporaryResources(flowRequestContext)" />
    </on-end>

    <!-- Flow states and transitions -->
</flow>
```

The cleanup bean can read the resource ID from flow scope, call a service to release it, and remove unneeded references:

```java
public class BookingFlowCleanup {

    private final ReservationService reservationService;

    public BookingFlowCleanup(ReservationService reservationService) {
        this.reservationService = reservationService;
    }

    public void releaseTemporaryResources(RequestContext context) {
        String holdId = (String) context.getFlowScope().get("temporaryHoldId");

        if (holdId != null) {
            reservationService.releaseIfActive(holdId);
            context.getFlowScope().remove("temporaryHoldId");
        }
    }
}
```

In real configuration, the `bookingFlowCleanup` bean must be registered so flow expressions can resolve it. `releaseIfActive` should be idempotent: calling it again after the resource was already released remains safe. This matters because users can cancel the flow, resubmit requests, or hit errors partway through.

`<on-end>` is the right place to release temporary resources tied to normal flow completion. Do not rely on this callback to cover every abrupt session loss; session timeouts or unexpected server shutdowns can prevent the flow from passing through a normal end state.

## 5. Parent Flow and Subflow Scopes

A subflow has its own `flowScope`, whereas `conversationScope` is shared across the same conversation. Therefore, when a subflow ends:

- Data in the subflow's `flowScope` is released.
- Data in `conversationScope` stays usable by the parent flow and other subflows until the top-level flow finishes.
- Data mapped via subflow `input`/`output` is received by the parent flow per the `subflow-state` configuration.

For example, the booking flow calls a payment subflow. A temporary transaction token used only inside the subflow belongs in the subflow's `flowScope`; a reference code the parent flow needs to show on the confirmation page should return via `output` or live in the parent flow's scope.

```xml
<!-- Inside the payment flow -->
<end-state id="paid">
    <output name="paymentReference" value="payment.reference" />
</end-state>

<!-- Inside the booking flow -->
<subflow-state id="payment" subflow="payment">
    <transition on="paid" to="completeBooking" />
    <transition on="cancelled" to="cancelBooking" />
</subflow-state>
```

Do not wipe data in `conversationScope` inside a subflow's end callback if the parent flow still needs it. Whenever a shared value must be cleared early, document clearly which flow owns it and when other flows stop reading it.

## 6. What Happens When the HTTP Session Expires?

In standard setups, Web Flow's repository stores flow execution state in association with the HTTP session. When the session expires or is invalidated, the browser no longer has a valid session to resume the old flow execution. Session-bound data is also discarded along with the session lifecycle.

This differs from a flow reaching an `end-state`:

| Situation | What happens | How to handle |
|---|---|---|
| User clicks Cancel or completes normally | Flow passes through transitions and an end state; end callbacks can run. | Use explicit transitions and `<on-end>` to release temporary resources. |
| User closes the browser or abandons the flow | Flow receives no further requests and never reaches an end state. | Assign expiration times to drafts and temporary holds; release on expiry. |
| HTTP session expires | Session is invalid; session-backed flow executions cannot resume. | Allow starting a fresh flow and clean external resources via TTL or background cleanup. |
| Server stops abruptly | Flow callbacks may not execute. | Never rely solely on callbacks; use recovery and safely repeatable cleanup. |

Never treat a session timeout as a flow transition. To give a friendly response, the app can send the user to a session-expired page with instructions to start over. That belongs to web-layer session and security handling, not an event dispatched to a lost flow execution.

To observe session invalidation, an app can register Servlet listeners such as `HttpSessionListener`. However, a listener only receives session lifecycle events in a running process; it does not replace durable cleanup when a server crashes or resources were created in external systems.

## 7. Designing Durable Cleanup for External Resources

Resources in databases, file stores, or external services can outlive a flow. Design cleanup independently of the HTTP session lifecycle:

1. When creating a temporary resource, store an expiration timestamp (`expiresAt`) alongside its status.
2. When the user completes or cancels, update status and release the resource through a service.
3. Run a periodic job to find expired temporary resources that have not yet been released.
4. Use idempotent operations and controlled status transitions so repeated cleanup runs never corrupt data.
5. Delete data only after confirming no active flow or valid business process still needs it.

For example, a hold record might use statuses `ACTIVE`, `CONFIRMED`, or `RELEASED`. The confirmation flow transitions it to `CONFIRMED`; the cancellation flow moves it to `RELEASED`; a background job releases expired `ACTIVE` holds. That way, even if a session disappears before callbacks run, resources are still reclaimed.

For file uploads, save temporary files in storage with a TTL policy and keep only the file ID in flow scope. On flow completion, promote the file to permanent storage; on abandonment, a background job deletes expired temporary files. Avoid keeping large byte arrays in flow or conversation scope, which bloats stored state.

## 8. Lifecycle and Cleanup Diagram

```mermaid
flowchart TD
    A[Top-level flow starts] --> B[Flow scope and conversation scope exist]
    B --> C[User is in a view-state]
    C --> D[View scope exists]
    D --> E{Transition to another state?}
    E -->|Yes| F[Old view scope ends]
    F --> G[Flow scope continues]
    G --> C
    E -->|End flow| H[Run on-end on normal completion]
    H --> I[Release flow scope]
    I --> J[Top-level flow ends: release conversation scope]
    B --> K[HTTP session expires or is invalidated]
    K --> L[Session-bound flow execution cannot resume]
    L --> M[Clean external resources via TTL and independent job]
```

The diagram highlights two distinct ending paths: normal flow termination can run callbacks; session loss happens outside the flow's lifecycle. Critical resource cleanup must handle both paths.

## 9. Common Mistakes

| Symptom | Cause to check |
|---|---|
| Stale data still appears on another screen | Data placed in `flowScope` or `conversationScope` even though needed only on one view; consider `viewScope` or early removal. |
| Shared data vanishes when a subflow ends | Data stored in the subflow's `flowScope` instead of `output` or `conversationScope`. |
| Temporary resources leak when users close browsers | Cleanup placed only in cancel transitions or `<on-end>`; the flow never received an event to trigger them. |
| Flow cannot resume after inactivity | HTTP session expired or flow execution evicted from repository. Guide user to restart and recover needed data from durable storage. |
| Repeated cleanup runs cause errors | Resource-release service is not idempotent or state updates are non-atomic. |
| Memory climbs with many open flows | Bulky or unneeded data retained in flow/conversation scope; store IDs or references where possible. |

When investigating, identify which scope holds the data, which flow owns it, and when its lifecycle ends. Then check whether resources live outside flow memory and whether cleanup can repeat safely.

## 10. Practice Exercise

Build a booking flow with steps for room search, guest details, and confirmation.

1. Place `activeTab` in the `viewScope` of the guest-details screen and confirm the value is gone after leaving the state.
2. Place `bookingDraft` in `flowScope` because the draft must survive across multiple steps.
3. Put a one-time notice in `flashScope` when saving the draft and display it on the next view.
4. When the user selects a room, remove `searchResults` from flow scope using `on-exit` or a transition action.
5. Create `BookingFlowCleanup` and call it from `<on-end>` to release temporary reservation holds on normal flow end.
6. If the flow invokes a payment subflow, return the transaction reference via `output`; keep data needed by the parent flow in parent scope or `conversationScope` as appropriate.
7. Attach `expiresAt` to reservation holds and simulate session expiration before confirmation. Verify an independent cleanup task still releases expired holds.

You complete this lesson when you can explain the lifecycles of all five scopes, distinguish flow-end cleanup from session-expiration cleanup, and design temporary resource reclamation even when users abandon the journey partway.
