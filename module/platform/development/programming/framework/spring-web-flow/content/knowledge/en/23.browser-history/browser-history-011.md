# Designing controlled recovery or restart pages

In the **Browser History** chapter, we need to handle a common scenario: a user clicks Back, Forward, Refresh, or reopens a bookmark of an expired flow. The browser may still retain the URL and HTML of an old step, while on the server the flow execution has ended, the session has expired, or the snapshot is no longer available. Without upfront design, users easily encounter cryptic errors, resubmit already completed operations, or lose entered data.

With **SPRING_WEB_FLOW**, states, events, and transitions describe the business journey; execution keys help the framework locate a specific run across requests. This lesson presents how to classify historical requests, build an independent recovery page, intentionally create a new execution, and resume from saved business data. The goal is for users to understand their current situation and choose a safe next step.

## 1. Browser history is not the flow's source of truth

The browser stores URLs and may cache page contents for Back/Forward. Spring Web Flow manages flow execution state on the server via the flow executor and execution repository. Both sides have separate lifecycles.

A flow URL typically contains the Flow ID and info referencing a running execution. Illustrative example:

~~~text
/booking?execution=e1s3
~~~

- `booking` identifies the flow definition to process.
- `execution` is a framework-issued reference key for an execution snapshot.
- Actual key values depend on the framework and repository; the application must never construct, edit, or infer key structure itself.

When the user returns to an old page, the browser may show cached content or send a request containing an old execution key. If the matching snapshot still exists and the session is valid, the framework can restore state per the snapshot mechanism. If the execution has ended, the snapshot was evicted, the session expired, or the key is no longer valid, the request may fail to resume.

Therefore, distinguish:

- **UI history**: the pages the browser has displayed.
- **Flow execution**: the journey state managed by Spring Web Flow.
- **Business state**: durable data such as orders, bookings, or records stored in the system.

Business state is the source of truth for deciding whether an operation has completed, remains valid, or can continue. The fact that an old page still appears in browser history does not prove the flow is still active.

## 2. Scenarios that need handling

A good recovery page starts by classifying the cause. Not every old request shares the same handling.

| Scenario | What can happen | Handling direction |
|---|---|---|
| Back to a still-valid snapshot | Framework can restore the earlier state | Allow continuing per valid snapshot and transitions |
| Back to cached page whose execution expired | Old HTML still renders, yet next request cannot restore flow | Show recovery page when server detects execution is unavailable |
| Refresh after a POST | Browser may prompt to resubmit form or resend request depending on routing | Use Post/Redirect/Get where appropriate and protect business logic from duplicate sends |
| Forward to an ended execution | Old URL still holds prior run's key | Inform user journey ended and offer restart or view-result options |
| Open bookmark with old execution key | Execution may have expired or belong to another session | Route to recovery page with clear guidance |
| Login session expired | Execution may no longer associate with current session | Require re-login if needed, then verify permissions and business state |
| Business data changed | Old snapshot no longer reflects current state | Reload data and check conditions before proceeding |
| User opens multiple tabs | Each tab may hold different execution keys or snapshots | Isolate executions and check conflicts at business layer |

Do not treat Back as always being an error. When snapshots remain valid, going back can be a supported part of the experience. Problems arise when the old UI and the actual state of the execution or business data diverge.

## 3. Distinguishing execution errors from business outcomes

An old request may fail because the execution is no longer available, yet the prior business action may already have completed. For instance, the user clicks Confirm, the server creates the booking, and the response is lost. When the user refreshes or resubmits the form, the system must not infer that the booking was not created solely because the old execution key is no longer valid.

Distinguish at least three groups:

1. **Execution unavailable**: invalid key, expired snapshot, lost session, or root flow ended.
2. **Business outcome already exists**: booking confirmed, order created, or request canceled.
3. **Business process still resumable**: draft remains in an active processing state, has not expired, and the current user still has permission to act.

The recovery page should rely on business state to decide the action. If the booking is already confirmed, direct the user to the result page. If the draft is still valid, a new execution can be created to continue the draft. If the draft has expired, explain the status and allow starting a new workflow when appropriate.

Never use an execution key as a booking code, order ID, or proof of access rights. An execution key only references the orchestration state of a single flow run.

## 4. Recovery pages should work independently of the old flow

The recovery page needs a stable MVC URL that does not depend on the failing execution key. For example:

~~~text
/flow/recovery
~~~

This is a standard route handled by a Spring MVC controller. It can still render when the flow execution is no longer available.

The page should provide sufficient information:

- Clearly state that the previous journey can no longer be resumed using the old link.
- Never expose stack traces, internal class names, session IDs, or execution keys.
- If the system can determine the business outcome, display that outcome.
- If a valid draft exists, offer an option to resume from the draft.
- If no draft exists, offer an option to start a new workflow.
- Let the user return to a main feature page or record listing.

MVC controller example:

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
public class FlowRecoveryController {

    @GetMapping("/flow/recovery")
    public String showRecovery(Model model) {
        model.addAttribute(
            "message",
            "The previous session is no longer available."
        );
        model.addAttribute(
            "canStartAgain",
            true
        );

        return "flow/recovery";
    }
}
~~~

The `flow/recovery` view can display two links:

~~~html
<section>
    <h1>Session has ended</h1>
    <p>
        You can start a new process or return to the bookings list.
    </p>

    <a href="/booking">Start a new booking</a>
    <a href="/bookings">View bookings list</a>
</section>
~~~

This is a simple UI example. In a real application, page text should be localized and URLs built according to context path or the application's URL helpers.

The recovery page should not automatically launch a new flow immediately upon opening. The user might only want to read the notice or go back to a previous page. Let the user actively choose the next action.

## 5. Routing execution errors to the recovery page

In Spring MVC integration, `FlowHandler` is the customization point for a flow's behavior. Depending on the Spring Web Flow version, you can implement exception handling in `FlowHandler` or use an appropriate MVC error-handling mechanism to detect unavailable-execution errors.

The principle is to route only errors identified as expired or unrestorable executions to the recovery page. Programming bugs, flow configuration errors, or unexpected system errors must continue passing through normal error handling and logging.

A `FlowHandler` can structure its logic as follows:

~~~java
public class BookingFlowHandler extends AbstractFlowHandler {

    @Override
    public String handleException(
            FlowException exception,
            HttpServletRequest request,
            HttpServletResponse response) {

        if (isUnavailableExecution(exception)) {
            return "redirect:/flow/recovery";
        }

        // Let unexpected errors be handled by the appropriate error mechanism.
        return null;
    }

    private boolean isUnavailableExecution(FlowException exception) {
        // Classify per exception hierarchy and active SWF version.
        // Do not treat every FlowException as an expiration error.
        return false;
    }
}
~~~

This snippet illustrates the handling structure. Match exception types and `FlowHandler` return-value conventions against your deployed Spring Web Flow version. The classifier function must accurately recognize cases where the repository could not find or restore an execution. Never write a method that always returns true or turns all exceptions into expiration notices.

If you need to pass a one-time message across the redirect, the handler can write an attribute to Spring MVC's output `FlashMap`:

~~~java
FlashMap flashMap =
    RequestContextUtils.getOutputFlashMap(request);

flashMap.put(
    "recoveryMessage",
    "The previous session is no longer available. Please choose how to continue."
);

RequestContextUtils.saveOutputFlashMap(
    "/flow/recovery",
    request,
    response
);

return "redirect:/flow/recovery";
~~~

`FlashMap` belongs to Spring MVC and serves the next redirected request. It is not flow scope and cannot restore an old execution. If the application does not use redirects or already has another messaging mechanism, you can pass a safe reason code in an appropriate way.

Never place exception messages, stack traces, session identifiers, or execution keys into URLs or flash content. The recovery page only needs an application-controlled reason code and a clear message.

## 6. Restarting with a clean flow launch URL

To create a new journey, the user must visit the flow launch URL without carrying the old run's execution key.

Example:

~~~text
/booking
~~~

This is the URL mapped by `FlowHandlerMapping` to Flow ID `booking`. When a valid request reaches the launch URL without referencing an active execution, Spring Web Flow can create a new flow execution per configuration.

Never build URLs by deleting or replacing characters in an old execution key. Never manually assign a value like `execution=e1s1`, reuse old postback URLs, or send an event from a prior state to a new execution.

If you want to provide a restart button, link to the known launch URL:

~~~html
<a href="/booking">Start a new process</a>
~~~

If the application needs a POST request to create a new business resource before launching the flow, use an appropriate endpoint, protect it with CSRF, and redirect based on the outcome. The flow start URL should have clear semantics and never accidentally create transactions merely because the browser reloaded the page.

### Restarting does not mean deleting old data

Before creating a new execution, the application needs to determine what state the old data is in:

- Unsaved drafts may have been lost along with the execution.
- Saved drafts may still be resumable.
- Confirmed transactions must be displayed as existing outcomes.
- Temporary holds or reserved resources should be released per business policy.
- Operations in an unknown state must be looked up before allowing resubmission.

Never delete business data solely because a flow execution no longer exists. Cleanup must rely on business state and service-layer resource management.

## 7. Resuming a draft with a new execution

If the user needs to resume a saved draft, the safe approach is creating a new flow execution and loading the draft using a business identifier. Never try to restore an expired flow execution by guessing execution keys.

For example, a flow accepting input `draftId`:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="loadDraft">

    <input name="draftId" type="java.lang.Long" />

    <action-state id="loadDraft">
        <evaluate
            expression="bookingService.loadEditableDraft(draftId)"
            result="flowScope.booking" />

        <transition on="success" to="bookingForm" />
        <transition on="notFound" to="draftUnavailable" />
        <transition on="forbidden" to="draftUnavailable" />
        <transition on="expired" to="draftUnavailable" />
    </action-state>

    <view-state id="bookingForm" view="bookingForm">
        <transition on="submit" to="reviewBooking" />
    </view-state>

    <end-state id="draftUnavailable" />
</flow>
~~~

This is an illustrative structure; the draft-loading action must return matching events and place the object into flow scope when loading succeeds. How inputs are supplied to the flow must be configured in `FlowHandler` or the corresponding launch mechanism.

The `loadEditableDraft` service must verify:

- Does the draft exist?
- Is the draft still in an editable status?
- Has the draft expired or already been confirmed?
- Does the current user have permission to resume the draft?
- Does data need to be reloaded or migrated to the current version?

A draft ID is not proof of access rights. Users can alter the `draftId` parameter, so the service must check the principal and ownership or action permissions before returning data.

A `FlowHandler` can build execution input from the request per a defined contract. For example, the launch request may carry `draftId`:

~~~text
/booking?draftId=4821
~~~

`FlowHandler` or the input mapping mechanism converts that value into a flow input. Accept only expected parameters, validate formatting, and let the service verify permissions. Never dump the entire query string verbatim into flow scope.

## 8. Distinguishing three options on the recovery page

A recovery page should normally offer different actions depending on the business lookup result.

| Current status | Primary action | Alternative action |
|---|---|---|
| Already completed | View saved result | Return to list |
| Valid draft | Resume draft | Start fresh if user prefers |
| Expired draft | Start new workflow | Return to list |
| Canceled | View cancellation details | Create new request |
| Outcome unclear after timeout | Look up transaction status | Contact support if still undetermined |
| Unauthorized | Return to safe page | Sign in with appropriate account if needed |

Do not display the same "Retry" button for all cases. If the transaction already completed, retrying can create duplicate records. If the user lacks permissions, retrying solves nothing. If the outcome is undetermined, the system must query status before allowing a new operation.

## 9. Preventing duplicate submits on Back, Refresh, or form resend

Browser history can cause a POST request to be resent. Post/Redirect/Get helps reduce browser prompts to resubmit forms when refreshing a result page, yet does not replace business-layer protection.

For order creation, booking confirmation, or payment operations, design idempotency:

- Generate a unique request key for the business operation.
- Persist that key alongside the outcome inside a transaction.
- When the request repeats, return the existing outcome instead of creating a new transaction.
- Check current state before re-executing side effects.
- Use transactions and database unique constraints where appropriate.

Service example:

~~~java
@Transactional
public BookingResult confirm(
        Long draftId,
        String requestKey,
        UserPrincipal principal) {

    BookingResult existing =
        bookingRepository.findResultByRequestKey(requestKey);

    if (existing != null) {
        authorizationService.checkCanView(existing, principal);
        return existing;
    }

    BookingDraft draft =
        bookingRepository.loadEditableDraft(draftId, principal);

    BookingResult result = bookingRepository.confirm(draft, requestKey);

    return result;
}
~~~

This is a conceptual example. In a real application, checking the request key, creating the result, and persisting the key must happen atomically inside a transaction, while also handling two concurrent requests using the same key. Never rely on a variable in flow scope to prevent duplicates because the flow can expire or multiple executions may act on the same draft.

For forms that mutate data, keep CSRF protection and check permissions on every state-changing request. Never allow a plain GET URL to perform confirmation, payment, or transaction cancellation.

## 10. Handling multiple tabs and conflicting data

A user can open the same flow in two tabs. Each tab may hold its own URL and execution key. If both edit the same record, restoring an old snapshot does not guarantee data is still up to date.

Coordinate flows with business-layer concurrency control:

- Use versioning or optimistic locking to detect changed data.
- On save conflict, load fresh data and ask the user to review.
- Verify record status right before confirmation.
- Never use a shared session attribute to store a single execution key for all tabs.
- Keep each journey's own data inside flow scope or a uniquely identified draft.

If two tabs represent two independent drafts, assign separate IDs to each draft. If both tabs edit the same record, the service must detect conflicts and never overwrite silently.

## 11. Protecting data when the browser navigates back

Pages containing sensitive data or critical forms must be protected against unintended display from cache. Configure appropriate cache headers, such as `Cache-Control: no-store` for responses containing sensitive data.

However, do not treat cache headers as a guarantee that an execution remains valid or was invalidated. Browsers may have their own Back/Forward cache and can display stored content before sending a new request. Every subsequent action must still be authenticated and state-checked by the server.

Key principles:

- Never put sensitive info into query strings or execution keys.
- Never display stack traces or session data on recovery pages.
- Verify permissions in target controllers and services, even when arriving from a previously valid flow.
- For data-mutating actions, use appropriate POST/PUT/DELETE methods with CSRF protection.
- When sessions expire, handle re-authentication and then recheck permissions and draft status.
- Log correlation IDs and necessary business codes; avoid logging execution keys and sensitive form data.

## 12. Testing Back, Forward, Refresh, and restart

Testing must cover both browser behavior and server-managed state. Verifying only that the right page rendered is not enough to prove an old request is handled safely.

| Scenario | What to verify |
|---|---|
| Back to still-valid snapshot | Flow restores the exact state per configuration without corrupting data |
| Back to expired execution | User is directed to an understandable recovery page |
| Forward to old URL after flow ends | Does not resume an ended execution |
| Refresh after redirect | Does not resend completed POST action |
| Resend confirmation request | Idempotency returns existing result, creates no second record |
| Session expired | User is guided to sign in again and permissions are checked |
| Restart | New URL contains no old execution key and creates a new execution |
| Resume draft | New flow loads the exact draft by ID and verifies permissions |
| Expired draft | Flow refuses continued editing |
| Two tabs editing together | Version conflict is detected |
| Business outcome already completed | Recovery page links to the persisted outcome |
| Unexpected technical error | Not disguised as a generic "session expired" message |

An end-to-end test can execute:

1. Launch the booking flow and proceed to the input screen.
2. Save the draft with a business ID.
3. Open another tab or record the URL of the current step.
4. Terminate or expire the execution per test configuration.
5. Return to the old URL and verify the recovery page appears when the server cannot resume the execution.
6. Choose Resume draft and verify a new flow execution is created.
7. Verify the service loads the exact draft and checks permissions.
8. Send the confirmation action twice with the same request key and verify only one business outcome exists.
9. Test an expired draft and verify the user is guided to start fresh.
10. Verify logs contain no credentials or sensitive data.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating old URL as proof flow is still running | Request cannot restore or uses stale snapshot | Let repository validate execution and handle errors properly |
| Manually editing execution key to restart | Produces invalid URLs and hard-to-diagnose errors | Use clean flow launch URL |
| Auto-launching new flow on every exception | Hides system bugs and may lose context | Classify only known execution errors; let others flow through error handling |
| Storing progress only in flow scope | Loses ability to resume when execution expires | Persist business draft durably if recovery is needed |
| Allowing draft resumption by ID alone | Can expose or mutate someone else's data | Check principal, permissions, and status in service |
| Showing "retry" message for every case | Can create duplicate transactions or corrupt state | Distinguish completed, resumable, and undetermined |
| Relying solely on Post/Redirect/Get against duplicates | Duplicate requests from another tab or client can still happen | Use business-layer idempotency |
| Storing a shared execution key in session | Tabs can overwrite each other's journeys | Let the framework manage separate executions |
| Relying on cache headers to protect the flow | Old content can still appear from browser history | Check status and permissions on every request |

## 14. Practice: creating recovery and restart pages

Build a booking workflow that can recover after an execution expires.

1. Create a root `booking` flow and a flow scope holding data being edited.
2. Add a service that durably saves drafts and returns `draftId`.
3. Configure the flow to accept `draftId` as input when resuming a draft is needed.
4. Create an MVC controller for route `/flow/recovery`, independent of execution keys.
5. Create a recovery view with options to view results, resume draft, start fresh, or return to the list.
6. Configure `FlowHandler` or an appropriate exception mechanism to route only unavailable-execution errors to the recovery page.
7. When starting fresh, link to the launch URL `/booking` without any old execution key.
8. When resuming a draft, launch a new execution with `draftId`; the service must check permissions and expiration.
9. Add a request key to the confirmation action and ensure idempotent service handling.
10. Test Back, Forward, Refresh, expired sessions, and two tabs acting together.
11. Verify programming or configuration errors still go through normal error handling.
12. Verify the recovery page does not expose execution keys, session IDs, or sensitive data.

After practicing, answer for yourself:

- Why is browser history not the source of truth for flow executions?
- When can an old snapshot be restored?
- Why shouldn't an old execution key be used to start a new flow?
- Which data needs durable persistence if resumption after execution expiration is desired?
- Why must the service check permissions when receiving `draftId`?
- What problem does Post/Redirect/Get solve, and why is idempotency still required?
- How do you distinguish an expired execution from a completed business operation?

## 15. Key takeaways

Back, Forward, and Refresh can bring users to old URLs or cached page contents, yet do not guarantee the flow execution is still available. Let the Spring Web Flow repository determine whether an execution can be restored. When an execution is no longer available, direct the user to an independent MVC page explaining the status and offering clear choices.

Restart via a clean flow launch URL so the framework creates a new execution. When saved work needs to be continued, pass a draft ID into a new flow and load data via a service that verifies permissions, status, and expiration. Combine Post/Redirect/Get, idempotency, concurrency control, and browser history testing so **SPRING_WEB_FLOW** journeys recover safely without creating duplicate transactions or disorienting users.
