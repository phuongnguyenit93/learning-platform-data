# Synchronizing Form Data Across Multiple Consecutive Requests

In a Spring Web Flow view-state, a user may trigger multiple consecutive Ajax requests: previewing data, validating a field, autosaving a draft, or reloading part of the screen. Each request can carry a different version of the form data. If requests overlap on the server, or responses return out of order, the UI and flow state may no longer reflect the same version of the data.

Form synchronization must therefore be designed on both the browser and server sides. The browser must control request dispatch order and response application order; the flow must resume the right execution and bind request data properly; and business services must protect critical updates with consistency rules, transactions, and version checks when needed.

This lesson belongs to the **Ajax and Fragments** chapter of the **Spring Web Flow** module. The module covers modeling multi-step web journeys with states, events, transitions, and subflows; practicing form binding, validation, scope and session management, Spring MVC integration, testing, and error recovery.

## 1. Why Do Multiple Consecutive Requests Easily Cause Data Drift?

Suppose a profile editing screen has an address preview feature. The user updates the address and clicks "Preview". Before the first request finishes, they also change the phone number and click "Save".

The following sequence can occur:

1. Request A sends form version 1, containing the new address.
2. The user continues editing the form and sends request B with version 2.
3. B reaches the server before A, or both target the same flow execution simultaneously.
4. The server processes both and returns two responses.
5. Response A arrives after B and replaces part of the newer UI with older data.

The outcome can be a UI showing stale data while the user thinks the newer data was saved. Alternatively, request B may carry an old execution key because A already advanced the flow to a new state/snapshot. Depending on the repository and configuration, the second request may be blocked, rejected, or processed from a historical state.

Three state layers must be distinguished:

| State layer | Contents | Risk when requests overlap |
|---|---|---|
| Browser DOM/form | Values the user currently sees and edits | Old response overwrites newer values |
| Server-side flow execution | Model, scopes, state, and data for the flow run | Request uses stale execution key or updates out of intended order |
| Persistent business data | Profile, order, draft in the database | Overwrites newer updates or causes duplicate side effects |

An Ajax response updating a fragment does not automatically keep these three layers synchronized. The application must explicitly define which requests can proceed concurrently, what data is sent, and which responses remain valid to update the UI.

## 2. Lifecycle of an Ajax Request in a Flow

An Ajax request sending an event to Spring Web Flow is still a request passing through Spring MVC integration. `FlowHandlerMapping` resolves the flow URL, `FlowHandlerAdapter` delegates to `FlowExecutor`, and the execution is restored for data binding, event processing, and view rendering.

Conceptual flow:

~~~mermaid
sequenceDiagram
    participant B as Browser / Form
    participant M as Spring MVC
    participant W as FlowExecutor
    participant R as ExecutionRepository
    participant S as Service

    B->>M: Ajax request + flow URL + event + form data
    M->>W: Forward request to flow
    W->>R: Restore execution
    R-->>W: Execution state
    W->>W: Bind data and handle event
    W->>S: Call service if needed
    S-->>W: Result / validation
    W->>R: Save next state
    W-->>M: View or fragment output
    M-->>B: Ajax response
    B->>B: Verify response is still current then update DOM
~~~

Key steps:

- The request must point to the active flow execution URL.
- The sent event must match a transition or action defined by the flow.
- Form data is bound according to the view-state's model and binder configuration.
- The flow handles the event, optionally invokes actions/services, and persists execution state via the repository.
- The view technology or Ajax integration layer returns the rendered content.
- The browser should apply the response only if it still matches the current form version.

Ajax changes only how the browser sends requests and receives rendered content. It does not bypass flow execution, binding, validation, security, or Web Flow's state persistence rules.

## 3. A Sample Flow with Multiple Events on the Same View-State

Suppose a profile editing screen lets users preview details, validate inputs, and save. Events can be processed in the same view-state or transition to another state.

Illustrative flow definition:

~~~xml
<view-state id="editProfile" view="profile/edit"
            model="profileForm">

    <binder>
        <binding property="displayName" />
        <binding property="email" />
        <binding property="phone" />
    </binder>

    <transition on="preview">
        <evaluate expression="profilePreviewService.create(profileForm)"
                  result="viewScope.preview" />
    </transition>

    <transition on="save" to="review">
        <evaluate expression="profileService.validate(profileForm, messageContext)" />
    </transition>

    <transition on="cancel" to="cancelled" />
</view-state>
~~~

The `preview` event handles preview requests on the current screen. The `save` event moves the flow to the review step if validation succeeds per application logic. The `cancel` event takes the cancellation path.

This example shows a single view-state accepting multiple events. However, if a user triggers `preview` and `save` almost simultaneously, the application must not assume both events will merge or execute in click order. Each request is an independent interaction with the flow execution and requires coordination.

In real implementations, classify clearly which events are read-only, which mutate the model, which transition states, and which perform business side effects. Never let a preview request accidentally run save logic.

## 4. Sending the Right Form Data per Request

An Ajax request can submit the entire form or only specific fields. This choice affects binding and how the server interprets fields absent from the request.

| Submission style | Advantages | Risks / conditions |
|---|---|---|
| Send whole form | Server has a complete snapshot at send time | Larger payload; older requests or responses can still race |
| Send partial fields | Smaller payload, fits single-field checks or independent previews | Must define whether missing fields mean "unchanged", "empty", or "omitted" |
| Send versioned patch DTO | Explicitly states changed fields and base version | Requires server-side merge logic and version checks |

JSP example using Spring form tags:

~~~jsp
<form:form id="profileForm"
           modelAttribute="profileForm"
           action="URL-flowExecutionUrl"
           method="post">

    <label for="displayName">Display Name</label>
    <form:input path="displayName" id="displayName" />

    <label for="email">Email</label>
    <form:input path="email" id="email" />

    <label for="phone">Phone</label>
    <form:input path="phone" id="phone" />

    <button type="submit" name="_eventId_preview">Preview</button>
    <button type="submit" name="_eventId_save">Save</button>
</form:form>
~~~

`URL-flowExecutionUrl` in the example marks where the view must use the execution URL supplied by Web Flow. When moving to Ajax, the request must still carry the active execution URL/key, event ID, and form fields to bind.

If a request sends only `email`, do not assume `displayName` and `phone` will automatically remain unchanged in every binding setup. Define partial-update semantics explicitly. A patch DTO can use presence flags to distinguish omitted fields from fields sent as empty.

Example patch structure:

~~~java
public record ProfilePatch(
        Long version,
        boolean emailPresent,
        String email
) {}
~~~

Here `emailPresent=false` means the request does not ask to modify email; `emailPresent=true` with an empty email can mean clearing the value if business rules allow. This representation avoids ambiguity between absent and empty.

## 5. Serializing Requests That Mutate the Same Execution

For requests that mutate the same flow execution, the simplest and safest control is allowing only one in-flight request at a time for that execution. Subsequent requests are queued and sent after the previous one completes, using the latest execution info returned by the prior response.

Illustrative browser-side queue:

~~~javascript
let flowRequestQueue = Promise.resolve();

function enqueueFlowRequest(sendRequest) {
    flowRequestQueue = flowRequestQueue
        .catch(() => {
            // Allow the queue to continue after a previous request failed.
        })
        .then(() => sendRequest());

    return flowRequestQueue;
}
~~~

Every operation mutating state or the model of the same flow execution passes through one queue. The dispatch function should read the latest execution URL/token right at dispatch time, instead of freezing the value from when the page first loaded.

Different policies can be applied:

- **Preview:** if each preview supersedes the prior one, keep only the latest pending request or abort incomplete earlier ones.
- **Autosave:** coalesce changes over a short window and send one request; never send one request per keystroke.
- **Save/confirm:** prevent duplicate clicks, wait for in-flight requests, and submit only once the latest data is synced.
- **Transitioning to another state:** finish or cancel requests tied to the old state before moving steps.

Not every Ajax request needs serialization. Read-only requests that do not touch flow execution state can run in parallel if they share no mutable state. However, requests that edit the model, emit events, or advance flow state need an explicit coordination policy.

## 6. Keeping Responses in Order When Updating Fragments

Even when the server processes requests properly, responses can still arrive at the browser out of send order. For instance, request A takes 800 ms and request B takes 200 ms. B returns first, then A returns and overwrites the newer fragment with older content.

You can use a client-side request sequence number or form version to discard stale responses:

~~~javascript
let latestPreviewRequest = 0;

async function refreshPreview(sendRequest, renderFragment) {
    const requestNumber = ++latestPreviewRequest;
    const response = await sendRequest();

    if (requestNumber !== latestPreviewRequest) {
        return;
    }

    const fragment = await response.text();
    renderFragment(fragment);
}
~~~

This example only protects client-side preview rendering order. It does not replace server-side concurrency control. If two requests both mutated the flow execution, ignoring the older response in the browser cannot undo server-side side effects.

For operations that update state or business data, combine:

1. Serializing requests targeting the same execution.
2. Using the latest execution URL/key.
3. Using data versions or optimistic locking for persistent records.
4. Validating responses before swapping fragments.
5. Displaying an error if the server reports a stale execution or changed data.

Do not rely solely on response timestamps to decide which response is newer. Network timing does not reflect business order. Request sequence numbers, form versions, or server-managed data versions are far more reliable.

## 7. Managing Submitting State, Debounce, and Autosave

For user-triggered actions, the UI should clearly indicate when a request is in progress. This reduces accidental double clicks and clarifies whether data has been confirmed.

Common techniques:

| Technique | How it works | Best suited for |
|---|---|---|
| Disable button | Disables button while request runs | Save, confirm, submit |
| Debounce | Waits briefly after user stops typing before sending | Search, autosave, preview |
| Throttle | Caps request dispatch rate | Continuous change tracking |
| Request queue | Executes requests sequentially | Events sharing one flow execution |
| Cancel stale request | Aborts old request when superseded | Preview or autocomplete |
| Coalesce | Merges multiple edits into the latest payload | Multi-field autosave |

UI state example:

~~~javascript
async function saveForm(form, button, sendRequest) {
    if (button.disabled) {
        return;
    }

    button.disabled = true;
    button.textContent = "Saving...";

    try {
        await sendRequest(new FormData(form));
        button.textContent = "Saved";
    } catch (error) {
        button.textContent = "Retry Save";
        throw error;
    } finally {
        button.disabled = false;
    }
}
~~~

This illustrates button state management. Real applications must also handle validation errors, network failures, expired executions, and fragment responses. Never show "Saved" merely because a request was sent; report success only after server confirmation.

For autosave, track a **dirty** flag on the form. After the server confirms saving the sent version, clear dirty only if the user made no further edits while the request was in flight. If newer edits exist, enqueue another save with the updated payload.

## 8. Data Versioning and Preventing Overwrites of Newer Updates

Browser-side request serialization protects only a single tab or client. A user might open multiple tabs, or two devices might edit the same profile. The server needs a mechanism to detect updates based on stale data.

A common approach is optimistic locking via a version field:

~~~java
@Entity
public class Profile {

    @Id
    private Long id;

    @Version
    private Long version;

    private String displayName;
    private String email;
    private String phone;
}
~~~

On save, JPA checks the version the entity originally read. If another transaction committed an update first, the current operation triggers an optimistic locking exception instead of silently overwriting newer data.

The application can return a message such as "Data was modified elsewhere" and ask the user to reload or merge changes. Never overwrite blindly with an old form without an explicit merge policy.

For patch APIs, you can include the current version in the payload or use HTTP conditional requests such as ETag/If-Match at the HTTP layer. Either way, the server must verify the authoritative version before writing. A client-supplied version is solely a check condition, not proof of permission to edit.

## 9. Idempotency and Duplicate Business Submissions

Requests may be resent due to double clicks, browser retries, flaky networks, or lost responses even after server processing completed. For previews, re-running is usually harmless. For creating orders, reserving inventory, or charging payments, duplicate execution can cause severe consequences.

Use an idempotency key for side-effecting operations:

~~~java
@Transactional
public BookingResult confirmBooking(
        String idempotencyKey,
        ConfirmBookingCommand command) {

    return idempotencyStore.findResult(idempotencyKey)
            .orElseGet(() -> {
                BookingResult result = bookingService.confirm(command);
                idempotencyStore.store(idempotencyKey, result);
                return result;
            });
}
~~~

This is pseudocode illustrating the concept. In production, checking the key, executing business logic, and storing the result must be atomic, typically enforced by unique constraints or appropriate transactions. Checking and writing in non-atomic steps still lets concurrent requests execute business logic twice.

Flow events do not make business operations idempotent automatically. Design idempotency in the service or persistence layer for any action that can be retried.

## 10. Validation and Preserving Data During Fragment Rendering

When the server returns validation errors, the form fragment must retain valid values the user entered and display errors next to the relevant fields. Do not re-initialize the form on every render if doing so wipes out in-progress edits.

A sound pipeline:

1. Receive request and bind allowed fields.
2. Run conversion and validation.
3. On error, keep the model consistent with the view-state and return the form fragment plus messages.
4. If valid, execute the event or transition per flow definition.
5. Update only relevant fragments and synchronize the latest execution URL/key for the next request.

Distinguish conversion errors from business validation errors. A string that cannot parse into a date is a conversion error; a valid date outside the permitted range is a validation error. Both must report feedback without erasing valid data in other fields.

For partial form submissions, clarify which fields were actually sent. Never bind an incomplete DTO as if omitted fields represent new null values. When using command objects, model patch semantics explicitly and enforce an allowlist.

## 11. Handling Errors, Timeouts, and Stale Execution Keys

An Ajax request may fail due to network issues, session expiration, a finished flow, stale execution keys, or server rejection of concurrent access. The UI must classify errors to respond appropriately.

| Situation | Recommended behavior |
|---|---|
| Validation failed | Render errors on the form, keep valid values |
| Network timeout, unknown if server processed | Never auto-resend non-idempotent writes; query status or use idempotency key |
| Stale execution key | Prompt controlled view re-sync or flow restart |
| Session expired | Prompt re-login and start a new execution per policy |
| Flow already ended | Navigate to result page or appropriate entry point |
| Rejected due to concurrent access | Keep unsaved client edits, load latest state, and let user retry |
| Invalid fragment response | Preserve current UI, log error, and offer reload option |

Flow execution repositories and conversation managers may use locking or access controls to protect shared state. When concurrent requests hit the same execution/conversation, the implementation and configuration may block, serialize, or reject a request. Do not rely on specific concurrent behavior without checking your actual version and repository configuration.

If the server processed a request yet the response was lost, the client cannot assume the operation never happened. That is why idempotency, operation status tracking, and result queries are needed for safe retries.

## 12. Security and Integrity of Ajax Forms

Ajax does not make requests more trustworthy than regular submissions. Every input still comes from the client and must be validated on the server.

- Use POST for data-mutating actions and keep Spring Security CSRF protection enabled.
- Bind only allowed fields; never allow forms to update owner, role, approval status, or tenant directly.
- Verify object-level permissions in services before reading or writing.
- Validate execution/session validity on every request.
- Never place sensitive data into query strings.
- Escape fragment content before DOM insertion; avoid unsafe HTML insertion with unsanitized data.
- Never treat hidden fields, execution keys, or client-sent versions as proof of authorization.
- Log enough detail for investigation without logging full form payloads containing sensitive data.

If a fragment contains a new form or buttons, ensure event handlers are re-bound or use event delegation. Replacing DOM nodes removes handlers attached directly to old elements.

## 13. Testing Form Synchronization Across Multiple Requests

Tests must reproduce overlapping requests and responses rather than testing isolated single events.

| Scenario | What to verify |
|---|---|
| Two consecutive previews | Stale preview does not overwrite newer preview |
| Autosave while user keeps typing | Newer edits are not mistakenly marked as saved |
| Save while preview is running | Save event uses latest data and active execution |
| Two requests on same execution | No out-of-order state updates or stale execution key errors |
| Responses arriving out of order | Older fragment is ignored |
| Two tabs editing same profile | Version conflict detected and handled |
| Double-click confirm button | Business action executes only once |
| Network drop after server processing | Retry causes no duplicate side effects |
| Single-field validation error | Valid fields preserve their values |
| Expired session or execution | User guided to re-sync or restart |

An integration test can follow this sequence:

1. Launch the flow and open the form view-state.
2. Send Ajax request A with data version 1.
3. Before A finishes, modify the form and send request B with version 2.
4. Verify the client queue serializes both requests if they mutate the same execution.
5. Verify response A cannot replace the fragment already updated by B.
6. Verify the server-side model holds the final accepted version.
7. Open a second tab, submit an update with an old version, and verify optimistic locking or conflict handling triggers.
8. Resend the confirm action with the same idempotency key and verify only one business outcome occurs.

Test across JavaScript/client, flow executor/repository, and service/database layers. A unit test for a debounce function does not prove the execution repository handles concurrent requests properly; a flow test does not prove stale responses cannot overwrite the DOM.

## 14. Form Synchronization Design Checklist

When a view-state handles multiple Ajax requests, determine:

1. Which events are read-only, which update the model, and which transition states?
2. Which requests need the whole form, and which need a patch with explicit semantics?
3. Which requests share one flow execution and must be serialized?
4. Which responses can update fragments and how are stale responses detected?
5. Where is the latest execution URL/key obtained and updated?
6. Does business data require versioning or optimistic locking?
7. Do retryable operations require an idempotency key?
8. How are validation, session timeout, stale execution, and failed requests displayed?
9. Which fragments are replaced and how are their event handlers preserved?
10. Do tests cover multiple tabs, out-of-order responses, and duplicate requests?

Synchronizing form data across consecutive requests requires controlling requests, responses, and data versions together. By serializing same-execution events, sending unambiguous payloads, discarding stale responses, enforcing version checks in the business layer, and handling retries safely, a Spring Web Flow application can apply Ajax fragment updates while keeping forms, flow executions, and persistent data consistent.
