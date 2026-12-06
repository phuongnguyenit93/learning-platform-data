# Stale links after a flow has completed

> **Chapter:** Browser History  
> **Module:** SPRING_WEB_FLOW  
> **Goal:** Understand why old URLs/execution keys can persist in browser history, bookmarks, or emails after a Spring Web Flow has ended; learn how to handle requests resuming a closed/expired execution, design stable destination pages, prevent duplicate submits, and test Back, Forward, and Refresh.

## 1. The problem: the flow ended, yet the link remains

A customer completes an appointment-booking workflow:

~~~text
chooseSlot → contact → review → reserve → completed
~~~

During usage, the browser may retain several URLs:

- The URL that initializes the flow.
- A URL containing an execution key to resume a specific run.
- The URL of the review page before confirmation.
- The URL displaying the completion result.

After the flow finishes, the user can:

1. Click **Back** to return to the review page.
2. Click **Forward** to return to the completion page.
3. Refresh an old page.
4. Open a bookmark saved from earlier.
5. Click a link in an email sent from an old flow session.
6. Open the same URL in another tab or resend a request from history.

These links may still show up in the address bar or browser history, but **that does not mean the flow execution is still active**.

What must be distinguished:

- **URL:** the address the browser is requesting.
- **Flow ID:** the workflow name registered in `FlowRegistry`.
- **Execution key:** the key used to resume a flow execution per Web Flow's mechanism.
- **FlowExecution:** a single run with its own state and data.
- **Business outcome:** the booking/order durably written in the system.

An ended flow cannot be "reopened" merely by revisiting an old URL. The application must decide whether that request can resume an execution, should start a new flow, or needs to display the persisted result page.

## 2. How do flow executions and browser links differ?

Spring Web Flow lets a journey span multiple HTTP requests. The framework saves and restores executions through a configured repository and execution key mechanism.

~~~mermaid
flowchart TD
    A["GET /booking"] --> B["FlowExecutor initializes execution"]
    B --> C["chooseSlot"]
    C --> D["review"]
    D --> E["reserve"]
    E --> F["completed / end-state"]
    C -.-> H["Browser history retains old URL"]
    D -.-> H
    F --> G["Flow execution ends"]
    H --> I["User reopens old URL"]
    I --> J{"Execution key still valid?"}
    J -->|"Yes per repository/config"| K["Resume per saved execution"]
    J -->|"No"| L["Handle stale/expired execution"]
    G --> M["Business outcome stored separately"]
    L --> N["Notice page or stable result page"]
    M --> N
~~~

The diagram depicts two independent lifecycles:

- The browser can keep URLs in history far longer than the lifetime of a flow execution.
- Bookings/orders can remain in the database long after the execution has ended.

**Do not use browser history as a store of business state.** An old page is merely a client-side navigation record; durable data must be looked up from the system.

### 2.1. An execution key is not a result ID

An illustrative URL:

~~~text
/booking?execution=e1s4
~~~

The value **e1s4** is illustrative only. In practice, parameter names and key formats depend on URL generation, the repository, and Web Flow configuration.

The execution key helps the framework locate the execution/snapshot to resume. It should not be used as:

- A booking ID for business lookups.
- Proof that the user owns the booking.
- An authentication token.
- An idempotency key for the booking operation.
- A shareable public link allowing others to access data.

### 2.2. A Flow ID does not identify a specific run

**booking** may be a shared Flow ID used by thousands of customers. Each user/flow launch has its own execution. Thus, a flow start URL and an execution continuation URL serve different purposes.

If a user reopens the flow start URL, the application can launch a new execution per handler configuration. If they open a URL carrying an old execution key, the framework attempts to resume the corresponding execution; these two behaviors must not be treated as identical.

## 3. What happens when a flow enters an end-state?

A flow may declare:

~~~xml
<action-state id="reserve">
    <evaluate expression="bookingAction.reserve(requestContext)"/>
    <transition on="booked" to="completed"/>
</action-state>

<end-state id="completed" view="booking/completed"/>
~~~

When the action emits the **booked** event, the execution moves to **completed**. An end-state marks the termination of the flow session under the control model. The framework finalizes the execution according to its configured lifecycle and repository.

Details such as which snapshots remain retained, how long old keys are accepted, and whether a continuation request after an end-state returns an error or is redirected by the handler depend on the implementation/repository/version and how the application is integrated.

**Do not write product logic assuming every URL after an end-state always returns one fixed HTTP status.** Design explicit stale-link behavior at the web boundary and test it against the real repository.

### 3.1. An end-state is not a page you can reopen forever by execution key

The attribute **view="booking/completed"** specifies the view used to present the outcome at the endpoint per the flow definition. It does not automatically create a permanent URL to view the booking.

If the user needs to review the result tomorrow, next week, or from an email, provide a **stable result page** based on the booking ID with access-permission checks.

### 3.2. Ending a flow does not delete the business outcome

Suppose **bookingService.reserveOnce()** committed a booking with ID **B-1042**. Then the flow ends. Even though the old execution key can no longer be used, booking **B-1042** still exists in the database.

Do not delete the booking when the flow execution is purged from the repository. Conversely, do not keep flow executions alive indefinitely just so users can revisit their booking.

## 4. Browser Back and Forward after completion

Browser history stores navigation entries on the browser side. Back/Forward behavior depends on the browser, cache policy, redirects, and response types.

### 4.1. Back can display old content without sending a request

The user clicks Back and sees the review form. That does not prove:

- The server restored the execution.
- The execution key is still valid.
- The current state is still **review**.
- The booking has not yet been created.
- The user still has permission to confirm.

The browser may display a cached page. Only when the user sends a subsequent request does the server process it with the current session, CSRF, execution key, and permissions.

### 4.2. Forward also does not restore server state

Forward may return the user to a completion page saved in the browser. That content may be stale compared to the booking's current status.

If the booking was canceled or updated after the page rendered, the browser may still display the old snapshot. When fresh data is needed, the result page should load from a current-data read endpoint and verify permissions.

### 4.3. Refresh can resend a request

If the current page was produced directly from a POST, refreshing may cause the browser to ask the user whether to resubmit the form. If the old request was **confirm**, resending can repeat the write operation unless the service is protected.

Do not rely on the Back button, browser warnings, or end-state names to prevent duplicate bookings. **Idempotency must be enforced at the business/database layer.**

## 5. Where can stale links appear?

| Link source | Why is it stale? | Handling approach to consider |
| --- | --- | --- |
| Browser Back/Forward | History retains pages from before the flow ended | Re-render current data on request; handle stale executions |
| Bookmark | User saved a URL carrying an execution key | Direct to the flow start page or a stable result page |
| Email | Email contains the URL of an old execution | Link to a lookup/result page with a secure business token or login requirement |
| Chat/internal docs | URL copied from address bar | Do not treat execution keys as long-lived shareable links |
| Second tab | Another tab holds an old snapshot | Handle expired executions and duplicate submits |
| POST form history | Browser may resend request | Use PRG where appropriate and idempotency in service |
| Cached page | Old content remains on client | Appropriate cache policies; verify permissions and data on server |

A link may be **stale as an execution** yet still useful if it leads to a stable destination page. Therefore, separate flow-control URLs from result-lookup URLs.

## 6. Designing URLs for a stable completion page

Instead of sending an email containing an execution continuation URL:

~~~text
/booking?execution=e1s4
~~~

direct the user to a result route carrying a business identifier:

~~~text
/bookings/B-1042
~~~

This URL is an example only. The real endpoint must:

1. Authenticate the user if the content requires login.
2. Verify the principal has permission to view that booking ID.
3. Load the latest booking status from the service/database.
4. Not depend on the old flow execution.
5. Return an appropriate message if the booking does not exist, was canceled, or does not belong to the user.

### 6.1. A Booking ID is not automatically a secret or access right

IDs can be guessed, copied, or exposed in logs. Do not treat an ID like **B-1042** as an authorization token.

If the business requires an email link for unauthenticated users, design an **intentional access token** with:

- Sufficient entropy so it is hard to guess.
- Scope restricted strictly to the required operation.
- Clear expiration.
- Token revocation/rotation capability when needed.
- No sensitive data placed directly in the URL.
- Never reusing a Web Flow execution key as an email token.

Whenever possible, requiring login and checking ownership remains easier to manage.

### 6.2. The result page should be read-only

The page **/bookings/B-1042** should normally only display the saved status. If the user wants to reschedule or cancel, require a dedicated business operation with proper authorization and confirmation.

Never use GET to create a booking, cancel a booking, or mutate state. GET must remain read-only so browser prefetching, crawlers, or refreshes cause no side effects.

## 7. Post/Redirect/Get after a flow finishes

A helpful web principle is **Post/Redirect/Get (PRG)**:

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as FlowExecutor
    participant S as BookingService
    participant R as ResultController
    U->>B: Submit confirm
    B->>F: POST event=confirm
    F->>S: reserveOnce(requestId)
    S-->>F: Booking B-1042 confirmed
    F-->>B: Redirect to stable result URL
    B->>R: GET /bookings/B-1042
    R->>S: findAuthorizedBooking(B-1042, principal)
    S-->>R: Booking result
    R-->>B: Result page
~~~

The diagram illustrates the desired architecture. Exact redirect mechanics depend on how the flow ends, the end-state view, the MVC handler, and Web Flow configuration.

Benefits:

- Refreshing the result page resends GET, without repeating the confirm POST.
- Bookmarks point to a stable result page.
- Emails can link to a protected lookup page.
- Results are loaded from current data.

### 7.1. End-state view vs. redirect are two design choices

An end-state can be configured to render a completion view. In some applications, rendering that view is sufficient for the final response. If a stable result URL is required, design a redirect/landing route matching your active integration.

Do not assume that merely adding a view attribute to an end-state causes the browser to automatically receive a new URL suitable for long-term bookmarking.

### 7.2. Avoid redirecting back to a closed execution

A redirect to a URL still carrying an old execution key can cause a redirect loop or stale execution error. The destination URL must be independent of the finished execution, or start a new flow by explicit intent.

## 8. Handling requests carrying an old execution key

When receiving a request to resume a flow, the framework must locate the corresponding execution in the repository. If the key is no longer valid, the repository cannot restore the execution as requested.

Common causes:

- The flow already ended.
- The old snapshot was evicted per repository policy.
- The execution expired.
- The session expired or was invalidated.
- The key is malformed, tampered with, or does not belong to the current context.
- The application restarted and an in-memory execution repository lost its data.
- Flow definition/version changes made the old execution unresumable.

### 8.1. Do not equate every case with "flow completed"

An invalid execution key may stem from:

| Scenario | Meaning |
| --- | --- |
| Execution ended | The workflow reached an end-state |
| Snapshot expired | The execution may have been valid earlier, but the repository evicted it |
| Session expired | The user context is gone |
| Invalid/forged key | The request does not point to a valid execution |
| Repository lost data | Infrastructure no longer holds the snapshot needed to restore |
| Version incompatibility | Old snapshot is incompatible with new code/definition |

Responses should be safe enough not to leak which executions exist, while helping the user know what to do next.

### 8.2. HTTP status and messages depend on integration

There is no single HTTP status fitting all stale execution errors. The application can return an informational page, redirect to a start page, or let an MVC handler process the exception per policy.

What matters is:

- Do not automatically re-run write actions.
- Do not expose stack traces or execution keys.
- Do not declare the booking failed if the outcome has not been reconciled.
- Provide a path to look up the business outcome when the prior operation may have committed.

## 9. Separating the stale-link handler from business logic

A web-layer handler can recognize requests unable to resume an execution and direct the user to a guidance page.

~~~java
// Illustrates the idea; exception/handler APIs must match your SWF/MVC version.
public ModelAndView handleExpiredFlowLink(Exception exception) {
    return new ModelAndView("flow/expired-link");
}
~~~

The **flow/expired-link** page can explain:

- The link is no longer valid.
- If the user just completed the action, open the results page or history section.
- If not yet completed, start a new flow.
- If payment/booking status is unclear, look it up using the request code.

**Never call bookingService.reserveOnce() inside a stale-link handler.** The handler resolves navigation and error UX; the service is where transactions are controlled.

### 9.1. The handler must avoid redirect loops

If the expired-link page sits inside the same flow and requires the old execution key, requests may keep failing. Use an independent MVC route or static page that does not depend on the old execution.

### 9.2. Do not auto-start a new flow for every old key

Automatically redirecting every stale request into a new flow can:

- Create unnecessary executions.
- Make the user think an old operation never finished.
- Lose draft data or trigger write actions again.
- Create a bypass path if the new flow runs side-effecting initialization logic.

Only start a new flow when it is an intentional user choice, such as clicking a **Start new booking** button.

## 10. Preventing duplicate submits when the user returns to review

A scenario:

1. User opens review.
2. Clicks confirm.
3. Service creates the booking and commits.
4. Response is lost or the browser never receives the redirect.
5. User clicks Back and resubmits the old form.

If the service creates a new booking on every call, one booking intent can create multiple records.

### 10.1. Idempotency in the service

Generate a request ID once per booking intent and store it in the draft:

~~~java
public ReservationResult reserveOnce(
        AppointmentDraft draft,
        String currentUserId) {

    String requestId = draft.getRequestId();

    return reservationRepository.findByRequestId(requestId)
            .map(ReservationResult::alreadyCreated)
            .orElseGet(() -> createUnderUniqueConstraint(
                    requestId, draft, currentUserId));
}
~~~

This is illustrative pseudocode. In a real implementation, handle race conditions with transactions and unique constraints/idempotency records in the database; a simple find-then-insert pattern does not by itself block two concurrent requests.

### 10.2. An execution key is not an idempotency key

An execution key serves to resume a flow. If the user starts a new flow, the execution key may differ even for the same business intent.

An idempotency key must represent **the business operation** and remain stable across retries. Do not use the execution key as an idempotency key because the two have different lifecycles and purposes.

### 10.3. Protect against concurrent requests as well

Two tabs can submit confirm nearly simultaneously. Both requests could pass a "not yet exists" check if using only a query before insert.

You need one of the appropriate mechanisms:

- Unique constraint on the request ID.
- Idempotency table with a unique key.
- Optimistic/pessimistic locking on the resource.
- Transactions protecting check-and-write operations.

The service must return the previously created result when the request ID is reused, rather than creating a second booking.

## 11. Sessions, security, and stale links

An old execution key must never be treated as proof the user is logged in. When receiving a request:

1. Spring Security filter chain authenticates the current session/token.
2. CSRF protection validates state-changing requests.
3. Web Flow checks the execution key/repository per its mechanism.
4. The service checks permissions on the booking/order ID.

Someone holding an old URL does not automatically have permission to view data.

### 11.1. Do not put execution keys into public emails

An execution URL may contain information usable to resume an execution within a certain window. Sending that URL over email/chat may give someone else unintended access depending on security/session configuration.

Emails should point to:

- A login page that navigates to the user's history.
- A result page with server-side authorization checks.
- A verification link with a scoped, time-limited, revocable token.

Do not send URLs containing session IDs, authentication tokens, or execution keys without an explicit security design.

### 11.2. CSRF and GET

A stale GET should not produce side effects. Actions like confirming, canceling, or rescheduling must use state-changing HTTP methods protected by CSRF per configuration.

Never use a GET link in an email to cancel a booking directly. If an email has an action button, bring the user to a safe confirmation page and submit a POST.

## 12. Cache and stale data in the browser

Even when the server handles stale executions properly, the browser may still show a cached page. For sensitive views like review or results containing personal data, consider an appropriate cache policy.

Illustrative header example:

~~~http
Cache-Control: no-store
~~~

**no-store** may fit pages containing sensitive info or critical action forms. However, do not apply it mechanically to all resources; images, CSS, and static assets can have different cache policies.

### 12.1. Cache does not replace authorization

Cache headers reduce the chance of content being saved in caches per HTTP rules. They do not replace permission checks on every data-read request.

If a browser shows an old page, when the user performs a new action, the server must still check session, CSRF, ownership, and resource state.

## 13. Browser history with nested flows and multiple tabs

### 13.1. Ended subflows

A parent flow can invoke a contact-verification subflow:

~~~xml
<subflow-state id="verifyContact" subflow="verifyContact">
    <input name="email" value="flowScope.booking.email"/>
    <transition on="verified" to="review"/>
    <transition on="cancelled" to="contact"/>
</subflow-state>
~~~

Once the subflow ends, the parent flow continues per its outcome. An old URL of the child flow should not be treated as a way to reopen an ended subflow. If the user wants to re-verify, the parent flow needs a transition/action launching a new verification run per policy.

### 13.2. Multiple tabs

Two tabs can:

- Reference the same execution.
- Hold different snapshots of the same execution.
- Create two separate executions.

Exact behavior depends on how the user opened the URL and on the repository. Do not assume that when Tab A finishes, content open in Tab B automatically updates.

When Tab B submits an old form, the server must check the execution and the service must protect idempotency. If the execution is already closed, display a stale-link message or the saved result.

### 13.3. Do not preserve UI state via old URLs

If the product needs users to reopen an incomplete step days later, design a **durable draft** with explicit ID, ownership, expiration, and status. Do not keep flow executions alive forever just so old URLs continue working.

## 14. Designing draft states and result pages

~~~text
Flow execution:
  serves navigation during an interactive session
  can expire or end

Booking draft:
  temporary business data
  can be persisted separately if long-term continuation is needed

Booking:
  committed business outcome
  has durable ID and status

Result page:
  route reading booking by ID
  enforces authentication/authorization
~~~

### 14.1. Long-lived drafts need their own lifecycle

If users can save and resume a booking after several days:

- Store the draft in the database.
- Attach owner/principal.
- Have statuses like DRAFT, SUBMITTED, EXPIRED, or equivalent.
- Have an expiration and data-cleanup policy.
- Upon reopening, launch a new flow execution from the authorized draft.

This is a fresh journey built on persisted business data, not infinitely restoring an old execution key.

### 14.2. Do not reuse a flow execution after an end-state

A finished execution is not a reusable object for a new booking. Launch a new execution or a new draft per user action. Reusing old IDs/keys blurs the boundary between two business intents.

## 15. Testing stale links after a flow completes

Testing must cover browser/repository/service layers rather than checking only XML end-states.

| Scenario | What to verify |
| --- | --- |
| Complete flow then click Back | Old page may appear; next request does not perform unauthorized writes |
| Reopen URL with old execution key | Stale execution behavior per repository is handled safely |
| Refresh result page after redirect | GET reloads result without resending confirm command |
| Bookmark old execution URL | Shows restart message/link or appropriate result page |
| Open URL from email days later | Destination page is stable and checks permissions |
| Session expired | User is prompted to re-authenticate; no business writes |
| Two tabs submit same request ID | Only one booking is created |
| Browser resends POST confirm | Idempotency returns old result without duplicating |
| Booking canceled after page cached | GET result page shows updated status |
| Execution repository restart/cleanup | Old key handled per policy, no uncontrolled crash |
| Old subflow URL | Does not reopen ended subflow against rules |
| Someone else opens result URL | Cannot view a booking they do not own |

### 15.1. Flow integration test

~~~text
execution = startFlow("booking")
execution = submit(execution, "next", validDraft)
execution = submit(execution, "confirm")

assert bookingService.createdCount(requestId) == 1
assert flow reached end-state

oldExecutionUrl = capturePreviousExecutionUrl()
response = request(oldExecutionUrl)

assert response does not create another booking
assert response follows stale-link policy
~~~

This is pseudocode illustrating the concept, not verbatim runnable Java API code. Real tests must use the repository, `FlowExecutor`, and servlet/MVC integration matching your version.

### 15.2. Browser-level test

A browser test should:

1. Open the flow.
2. Proceed to review.
3. Confirm the booking.
4. Verify redirect to the result URL.
5. Refresh the result page.
6. Click Back/Forward.
7. Open the old execution URL in a new tab.
8. Resubmit the old form if the browser allows it.
9. Verify the booking was created only once and information is protected.

### 15.3. Service/database race condition test

Send two concurrent requests with the same idempotency key and verify:

- The database has only one business record.
- Both requests receive the same booking ID/outcome.
- Unique constraints do not expose uncontrolled 500 errors.
- The flow does not emit a success notice before the outcome is determined.

## 16. Diagnosing stale URL issues

When a user reports an old URL failing:

1. Identify whether the URL is a flow start URL, execution URL, or business result URL.
2. Do not ask users to send tokens/sessions/execution keys over public channels.
3. Check the Flow ID and handler mapping.
4. Identify the active execution repository and snapshot/expiration policy.
5. Check whether the flow entered an end-state or the session expired.
6. Check whether a booking/order already committed using request ID/booking ID.
7. Check logs with flow/state context and correlation ID.
8. Check whether any response/redirect loops back to the old execution URL.
9. Verify user permissions on the result page.
10. Verify retries do not create duplicate side effects.

### 16.1. Distinguishing execution errors from result-lookup errors

If an old execution URL cannot be restored yet the booking already exists, the user can still view the outcome via a stable business route. Handle the two errors separately:

- **Cannot resume flow:** navigation/execution error.
- **Cannot look up booking:** business, authorization, or data error.

Do not turn both into a single "Booking failed" page.

### 16.2. Helpful logging

~~~text
flowId=booking
requestType=resume
executionState=expired_or_ended
resultLookup=found
correlationId=...
action=redirect_to_result
~~~

This is an illustrative format. Do not log raw URLs containing query strings with execution keys or tokens unless necessary.

## 17. Designs prone to bugs

**Sending emails containing execution URLs.** Execution keys follow the flow lifecycle, not long-term result links. Send a protected lookup route or a dedicated scoped/expiring token.

**Assuming an end-state view is a permanent bookmark.** An end-state terminates the flow session; the view does not replace a stable business-data read page.

**Catching every stale execution and launching a new flow.** Can spawn extra executions or make users accidentally repeat actions. Require users to start over intentionally.

**Using an execution key as a booking ID.** The two values have different purposes and lifecycles. Use a separate business ID.

**Allowing GET to perform write operations.** Refreshes, crawlers, or prefetching can trigger side effects. Use POST and CSRF.

**Relying solely on browser warnings to stop duplicate submits.** Warnings do not protect against concurrent requests or custom clients. Use idempotency/unique constraints.

**Keeping flow executions indefinitely to support bookmarks.** Increases resource usage and blurs lifecycles. Persist drafts/results separately if business rules require it.

**Skipping authorization checks on result URLs.** Booking IDs can be guessed or shared. Verify ownership in the service.

**Redirecting to an old URL after the flow ends.** Can cause redirect loops/stale keys. Navigate to an execution-independent route.

**Displaying cached data as current state.** Reload data from the service when needed and configure appropriate cache policies.

## 18. Practice exercise: handling stale URLs in an appointment flow

An appointment-booking flow has the journey:

~~~text
chooseSlot → contact → review → reserve → completed
~~~

The application sends a confirmation email after the booking is created. Currently the email contains the URL of the completed flow execution. Users click it a few days later and encounter an error.

**Requirements:**

1. Distinguish the flow initialization URL, execution continuation URL, and booking result URL.
2. Design a stable result route, e.g. **/bookings/{bookingId}**.
3. Enforce authentication and ownership checks when loading the booking.
4. Replace the email link with the result route or an explicitly scoped/expiring token.
5. Design a stale-link page independent of the flow execution.
6. After confirm, take the user to the GET result page via PRG if compatible with your MVC/Web Flow integration.
7. Generate a stable request ID for the booking operation and protect it with a unique constraint/idempotency.
8. Test browser Back, Forward, Refresh, and opening an old bookmark.
9. Test two tabs submitting the same request ID.
10. Simulate the execution repository expiring while the booking has already committed.
11. Ensure stale URLs create no new bookings and leak no one else's info.
12. Log appropriate flow/state/correlation info without logging raw execution keys.

**Output design table:**

| Scenario | Expected behavior |
| --- | --- |
| Booking just completed | Redirect/navigate to result page |
| Refresh result page | GET reads current booking |
| Open old execution URL | Safe stale-link handling |
| Open valid result URL | Check permissions then display |
| Booking does not belong to user | Reject per policy, leak no data |
| Duplicate confirm submit | Return same result, create no second booking |
| Commit outcome unclear | Reconcile by request ID |

**Pass criteria:** users have a durable link to view outcomes; flow executions are allowed to end and expire; old URLs cause no side effects; browser history is never treated as the source of truth; the service protects permissions and transaction uniqueness.

## 19. Summary and self-check questions

After Spring Web Flow enters an end-state, URLs containing execution keys may remain in browser history, bookmarks, or emails. **A link still existing does not mean the execution is still alive.** The repository and lifecycle determine whether an execution can resume; exact HTTP behavior depends on configuration and version.

Separate the flow execution lifecycle from the business outcome lifecycle. Use stable result routes keyed by booking/order ID with authorization checks; use PRG so refreshes do not repeat POSTs; use request IDs/idempotency and database constraints to prevent duplicate writes; handle stale links with pages independent of old executions. Never send execution keys as permanent links or authentication tokens.

**Self-check questions:**

1. Why do URLs remain in browser history after a flow has completed?
2. How do Flow ID, execution key, and booking ID differ?
3. Does an end-state view automatically create a long-lived result URL?
4. Why can browser Back display an old review page when the server no longer has the corresponding execution?
5. When an execution key has expired yet the booking committed, where should the user view the outcome?
6. What problem does PRG help reduce when refreshing a page after submitting?
7. Why shouldn't an execution key be used as an idempotency key?
8. Why does a result URL containing a booking ID still need authorization checks?
9. When should you persist a durable draft instead of keeping a flow execution alive long-term?
10. Which tests are needed to prove Back/Forward, stale links, and concurrent submits do not cause duplicate transactions?
