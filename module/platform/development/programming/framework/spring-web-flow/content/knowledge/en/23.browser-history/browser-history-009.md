# The history attribute of transitions and navigation options

> **Chapter:** Browser History  
> **Module:** SPRING_WEB_FLOW

In the **SPRING_WEB_FLOW** module, you learn how to model multi-step web journeys using states, events, transitions, and subflows; organize form binding, validation, scopes, and sessions; integrate Spring MVC; and test and recover flows when errors occur. As a flow moves across multiple screens, users frequently use the browser's Back or Forward buttons to revisit a previous step. Spring Web Flow supports recording the history of view-states and lets you specify which transitions preserve, discard, or invalidate that history.

The **history** attribute lets you choose the navigation policy for each transition. This lesson explains the three options **preserve**, **discard**, and **invalidate**, how to distinguish an in-UI Back button from the browser's Back button, and how to test behavior when users navigate back, reload pages, or resend an old request.

## Objectives

After this lesson, you will be able to:

- Explain why Spring Web Flow supports returning to previously visited view-states.
- Distinguish browser history from flow execution snapshot history.
- Configure `history="preserve"`, `history="discard"`, and `history="invalidate"` on transitions.
- Choose the appropriate policy for data entry, review, payment, and completion steps.
- Distinguish a `back` event inside the flow from a browser Back action.
- Verify the impact of Back, Forward, Refresh, and duplicate submits.
- Design safe recovery when a user opens an old or expired execution.

## 1. Why does a flow need to manage history?

A multi-step web journey typically follows a pattern like:

1. The user enters information.
2. The user reviews the data.
3. The user confirms.
4. The application processes business logic and displays the result.

Along the way, the user may realize they need to fix info from an earlier step. If browser Back can restore the view-state and entered data, the experience is smoother. However, once the user confirms a payment or completes a transaction, returning to an old screen and resubmitting data can cause confusion or produce requests that are no longer valid.

Spring Web Flow manages flow executions and can save snapshots of view-states to support backtracking. When the user clicks Back, the browser navigates to a previous history entry; the subsequent request can reference the corresponding flow execution state. The history policy determines whether a view-state's snapshot is retained or discarded when a transition leaves that state.

Conceptual model:

~~~mermaid
flowchart TD
    A[Data-entry view-state] -->|next| B[Review view-state]
    B -->|back| A
    B -->|confirm| C[Completion view-state]
    B -.->|Browser Back if history preserved| A
~~~

Solid arrows represent transitions defined in the flow. Dashed arrows represent navigating back via the browser's view-state history. These are two different mechanisms and must be tested separately.

## 2. Three options of the history attribute

The **history** attribute is configured on a view-state's transition. Spring Web Flow provides three policies:

| Value | Effect when leaving the view-state | When appropriate |
|---|---|---|
| **preserve** | Retains the view-state's history to support backtracking. This is the default behavior if no other policy is specified. | Data entry or review steps where users may need to go back. |
| **discard** | Discards the history of the view-state being exited, preventing returning to that view via flow history. | Temporary steps or steps where returning is no longer appropriate. |
| **invalidate** | Invalidates the history of the view-state being exited along with all previously displayed view-states. | A point of no return, such as after confirming a transaction. |

The key difference between **discard** and **invalidate** is scope:

- discard removes the history of the view-state being exited.
- invalidate removes the history of that view-state and all preceding view-states in the journey.

Do not interpret invalidate as clearing the browser's entire browsing history or clearing history in other tabs. It is a backtracking history policy managed by Spring Web Flow for the flow execution.

## 3. preserve: keeping the ability to go back

If the history attribute is omitted, Spring Web Flow preserves view-state history by default so users can go back with the Back button. You can write preserve explicitly to make the intent clear to readers of the flow:

~~~xml
<view-state id="enterBooking" model="booking">
    <transition on="next" to="reviewBooking"
                history="preserve"/>
</view-state>

<view-state id="reviewBooking" model="booking">
    <transition on="back" to="enterBooking"
                history="preserve"/>
    <transition on="confirm" to="bookingConfirmed"/>
</view-state>
~~~

Here, the user can move from enterBooking to reviewBooking. The entry step's history is retained to support backtracking. The browser's Back button can take the user back to the prior view-state according to the snapshot saved by the flow.

The preserve policy is typically appropriate for:

- Multi-step input forms.
- Review screens before submission.
- Search filters that users may want to adjust.
- Steps that have not yet produced irreversible business effects.

When going back, verify that data is restored as expected. Spring Web Flow has a snapshot mechanism for flow executions; whether specific data is restored also depends on whether the data lives in a managed scope and how the application binds the model.

### In-UI Back button vs. browser Back button

An application-provided Back button typically emits an event such as **back**. That event must have a matching transition in the view-state:

~~~xml
<view-state id="reviewBooking" model="booking">
    <transition on="back" to="enterBooking"/>
</view-state>
~~~

In the view, a button can emit the back event:

~~~html
<button type="submit" name="_eventId_back" value="back">
    Back to entry step
</button>
~~~

This button sends a request to the current flow execution. It is a business event processed by the flow and can run actions or validation depending on the transition configuration.

The browser's Back button traverses browser navigation history and may restore an earlier snapshot. It does not necessarily send an event with id back. Thus, the two operations can yield different results: the back event follows the declared transition; browser Back follows the flow execution's history policy.

## 4. discard: removing history of a single view-state

Use **history="discard"** when the user should not return to the view-state just exited, while earlier steps may still be worth keeping for backtracking.

For example, after a user cancels a delivery-method selection step, the application wants to drop the selection screen just left:

~~~xml
<view-state id="chooseDelivery" model="deliveryForm">
    <transition on="continue" to="reviewDelivery"/>
</view-state>

<view-state id="reviewDelivery" model="deliveryForm">
    <transition on="cancel" to="deliveryCancelled"
                history="discard"/>
</view-state>
~~~

When the cancel transition executes, the history of the reviewDelivery view-state is discarded. Prior view-states are not wiped wholesale as under the invalidate policy.

discard is appropriate when:

- A view only makes sense during a short segment of the flow.
- The user has left a step and data on that step should no longer be restored via browser Back.
- The application switched to an alternative branch and does not want the user returning to the exact screen just exited.

Do not use discard as a way to delete business data. It adjusts backtracking history; it does not delete database records, remove objects from flow scope, or replace temporary-data cleanup. If data is no longer needed, handle the scope or model explicitly.

## 5. invalidate: marking a point of no return

Use **history="invalidate"** when the flow crosses a point beyond which prior view-states are no longer allowed to be restored via the flow's backtracking mechanism.

For example, after confirming a booking, the application moves to the completion screen:

~~~xml
<view-state id="reviewBooking" model="booking">
    <transition on="confirm" to="bookingConfirmed"
                history="invalidate">
        <evaluate expression="bookingService.confirm(flowScope.booking)"/>
    </transition>
</view-state>

<view-state id="bookingConfirmed">
    <on-entry>
        <evaluate expression="confirmationService.load(flowScope.booking.id)"
                  result="viewScope.confirmation"/>
    </on-entry>
</view-state>
~~~

When the confirm event is processed and the transition leaves reviewBooking, the history of the current view-state and all previously shown view-states is invalidated. Users can no longer use flow backtracking history to return to those steps as before.

invalidate is typically suitable for:

- Confirming that an order has been recorded.
- Completing a payment or submitting a request that cannot be undone by going back to the form.
- Crossing a business boundary where earlier data is no longer a resumable state.
- Process-completion steps where the application wants the user to start a new flow if another operation is needed.

Apply invalidate at the right moment. Placed too early, users lose the ability to edit data before confirming. Placed too late, users can return to old screens after the business action has already completed.

### invalidate is not an anti-fraud mechanism

Invalidating flow history does not replace authorization checks, order status checks, or duplicate-submit prevention. Clients can still manually send requests or replay old ones; business services must verify current status and ensure write operations are safe when called again.

## 6. Choosing a policy per transition

Choose history based on what backward navigation business rules allow:

| Scenario | Suggested policy | Reason |
|---|---|---|
| Entering personal details | preserve | Users can go back to edit. |
| Reviewing order before confirming | preserve | No irreversible effect has occurred yet. |
| Leaving a skipped intermediate screen | discard | No need to restore the exited view, though earlier steps may still be useful. |
| Payment confirmed successfully | invalidate | Prior entry and confirmation steps are no longer resumable states. |
| Displaying completion result | Depends on next transition | This is a new view; policy is decided on the transition leaving this view. |
| Canceling flow and returning to list page | Depends on goal | Use discard to drop only the current view; use invalidate to block backtracking across the entire prior journey. |

Example combining all three policies:

~~~xml
<view-state id="enterDetails" model="booking">
    <transition on="next" to="review"
                history="preserve"/>
</view-state>

<view-state id="review" model="booking">
    <transition on="back" to="enterDetails"
                history="preserve"/>
    <transition on="cancel" to="cancelled"
                history="discard"/>
    <transition on="confirm" to="confirmed"
                history="invalidate"/>
</view-state>
~~~

In this flow:

- next preserves history of the entry step so users can go back.
- back is a UI-emitted event transitioning back to the entry step.
- cancel discards the review view's history upon leaving it.
- confirm invalidates the history of review and preceding views.

Remember that history is an attribute of a transition on a view-state. Do not place history on HTML buttons or assume it is a general attribute of action-states. If history needs to change based on logic in an action-state, reconsider the flow structure so the policy sits on the transition leaving the appropriate view-state; do not assume action-states support this same attribute.

## 7. Impact on data, scopes, and business state

Navigation history and flow data are related, yet not identical.

| Component | Role | When using discard/invalidate |
|---|---|---|
| Browser history | Navigation entries recorded by the browser | The browser may still hold old URL entries; the flow may no longer allow restoring the corresponding view-state. |
| Flow execution history | Snapshots of view-states in the execution | Snapshots are retained, discarded, or invalidated per the history policy. |
| flowScope | Data living for the flow lifecycle | Not automatically cleared merely because history was discarded or invalidated. |
| viewScope | Data bound to a view-state | Lifecycle depends on the view-state and flow transitions; do not treat history policy as a data-deletion command. |
| Database/service | Durable business state | Unchanged solely by history policy; services must verify and write data transactionally. |

For instance, the flow may have saved a booking in flowScope. If a transition uses history="invalidate", that does not automatically delete the booking from flowScope or cancel the database record. If you want to clear temporary data after completion, do so explicitly with an action or appropriate lifecycle hook.

Conversely, if the user returns to a snapshot kept via preserve, the application needs to know which data is restored and which data must be reloaded. Information may have changed in external systems; never treat an old snapshot as proof that prices, inventory, permissions, or business status are still valid.

## 8. Browser Back, Forward, and Refresh

### Browser Back

When the user clicks Back, the browser navigates to the previous history entry. If that entry corresponds to a retained view-state history, Spring Web Flow can restore the matching flow state. If history was discarded or invalidated, the return request may fail to restore that state; exact behavior depends on framework version, execution repository, and session state.

Do not assert that the browser will be unable to display the old page. Browser caches may still display saved content. What must be verified is whether subsequent requests are accepted by the flow and can perform business operations.

### Browser Forward

After clicking Back, the user may click Forward to return to the next history entry. If the flow execution has already changed or history is no longer valid, the Forward request may be unable to resume under the old state. The application needs clear handling for expired or invalid executions.

### Refresh

Spring Web Flow typically uses client-side redirects when entering a view-state. When a request stays in the same view-state, post-processing redirects also help limit POST resubmission warnings when users refresh. Exact behavior depends on request type, Ajax/embedded mode, and flow configuration.

When testing Refresh, verify save or payment operations do not execute repeatedly. Redirects do not replace service idempotency. For critical write operations, use transactions, locks, or an appropriate unique request ID to prevent duplicate processing.

### Back after submit

A form submission request may mutate data or call services. When a user returns to an old snapshot, displayed data may reflect the moment that snapshot was taken. Services must check current status before allowing another submit.

## 9. Handling old executions and invalid states

A flow execution URL can remain in browser history, bookmarks, or another tab. After the flow ends, expires, or is evicted from the repository, requests to that URL may no longer be valid.

The application should define recovery behavior:

- Display a message that the journey has ended or expired.
- Direct the user back to an appropriate starting page.
- Guide launching a new flow when they need to act again.
- Query current business status before allowing a new request to be created.
- Avoid exposing old execution data to users who no longer have access.

Never assemble or modify flow execution keys to force a flow back to a desired state. An execution key is orchestration metadata, not proof of authorization. Sensitive operations must still authenticate the user and verify resource permissions.

## 10. Testing history policies

Test both normal paths and browser actions. You can use a scenario table:

| Scenario | How to execute | Expected result to verify |
|---|---|---|
| Preserve | Go from view A to B then click Back | Flow restores view A from the retained snapshot. |
| Discard | Leave view B via `history="discard"` transition, then click Back | View B is no longer restorable via flow history; earlier views may remain depending on history. |
| Invalidate | Leave view B via `history="invalidate"` transition, then click Back | View B and preceding views are no longer restorable via flow history. |
| Back event | Click the in-UI Back button | Flow processes the `back` event per declared transition. |
| Forward after Back | Click Back then Forward | Verify current execution and view remain valid per policy. |
| Refresh | Refresh after entering view-state | Does not re-execute unintended write operations. |
| Duplicate submit | Double-click confirm button or resend request | Service creates no duplicate transactions. |
| Expired execution | Open old flow URL in another tab | Application shows appropriate recovery, leaks no data. |

In Spring Web Flow integration tests, start the flow, send events for each transition, and assert state. For real browser Back/Forward, end-to-end browser testing is needed because flow-execution-level tests do not fully simulate browser history.

When using a browser, open Developer Tools and inspect Network:

1. Record the URL and request of each view-state.
2. Identify redirects returned after each transition.
3. Observe requests when clicking Back or Forward.
4. Check whether requests resume the right flow execution or get rejected.
5. Verify actions/services are not invoked again unexpectedly.
6. Check displayed data after snapshot restoration.

Do not record full flow execution keys, session cookies, or personal information in test reports.

## 11. Common issues

| Symptom | Possible cause | Fix direction |
|---|---|---|
| Browser Back returns to an already confirmed form | Transition did not use invalidate or policy set on wrong transition | Place `history="invalidate"` on the transition leaving the view-state at confirmation. |
| Back cannot return to a step needing edits | Used discard or invalidate too early | Change to preserve on steps where editing is still allowed. |
| Only one view lost while earlier steps remain reachable | Used discard | That is the expected scope; use invalidate to drop all prior history. |
| Data still remains after invalidate | History policy does not clear flowScope or database | Clean temporary data separately; manage records through services. |
| Clicking Back button does not change state | Event id does not match transition | Check event name in form and `on` attribute. |
| Back shows old page yet submit errors | Browser cache holds content while execution was discarded/invalidated or expired | Check new request and display an appropriate recovery message. |
| Refresh runs write action multiple times | Service design lacks duplicate protection | Use idempotency and check status before writing. |
| Policy has no effect | Placed history on unsupported element or wrong transition | Place history on the transition of the view-state actually executed. |

When investigating, identify the exact transition chosen, the history policy on that transition, whether the flow execution still exists, and what side effects the service performed. Do not draw conclusions solely from whether the browser redisplays an old page.

## 12. Navigation design checklist

- [ ] Identified which steps users are allowed to return to.
- [ ] Entry and review steps needing backtracking use preserve or default preserve.
- [ ] Use discard when wanting to drop only the history of the view-state just exited.
- [ ] Use invalidate at points of no return where prior views must be invalidated.
- [ ] History policies are placed on the right view-state transitions.
- [ ] In-UI Back buttons have dedicated event ids and transitions.
- [ ] Do not confuse browser Back with the flow's `back` event.
- [ ] Do not treat history policies as mechanisms to wipe flowScope or database data.
- [ ] Services verify business state and permissions before sensitive operations.
- [ ] Refresh, Forward, duplicate submits, and expired executions have been tested.
- [ ] Users receive clear guidance when an old flow execution is no longer valid.

## Conclusion

The **history** attribute lets Spring Web Flow control backtracking per view-state transition. **preserve** retains history to support going back, **discard** drops the history of the view-state being exited, and **invalidate** invalidates that view-state along with all preceding views. Choose policies according to business boundaries, distinguish the `back` event from the browser's Back button, and test snapshots, sessions, and service side effects so multi-step journeys navigate and recover properly.

**Reference:** [Spring Web Flow Reference Guide – View backtracking](https://docs.spring.io/spring-webflow/docs/2.4.x/reference/htmlsingle/), section 5.15.
