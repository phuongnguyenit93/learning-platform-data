# Distinguishing In-Flow Errors from Execution Restoration Errors

## 1. Two Distinct Error Phases

In Spring Web Flow, a request can fail at two very different stages:

1. **The flow execution was found and is running:** Web Flow has located the flow execution, restored the current state, and begun processing an event. Errors can arise during form binding, validation, running actions, calling services, executing transitions, or rendering views.
2. **The flow execution could not be restored:** the request carries an execution key or continuation, yet the repository cannot find, read, or reconstruct the corresponding execution. The flow has no trustworthy runtime state to continue from.

These two error groups must be handled at two separate boundaries. While an execution is active, the flow can move the user to an error-handling state, keep them on a `view-state` to fix input, or end a business branch. When an execution cannot be restored, there is no current state to execute transitions; the application must handle it at the request-intake layer and decide whether a new execution can start or whether the user must begin again.

This lesson belongs to the **Exceptions and Recovery** chapter of the **SPRING_WEB_FLOW** module. In an application modeling multi-step journeys with states, events, transitions, and subflows, accurately distinguishing error timing helps choose the right recovery mechanism, prevents misclassifying infrastructure errors as form errors, and avoids continuing a journey with unreliable state.

## 2. Request Processing Lifecycle and Where Errors Originate

A request continuing a flow typically passes through these general steps:

~~~mermaid
flowchart TD
    A["HTTP request reaches DispatcherServlet"] --> B["FlowHandlerMapping resolves flow"]
    B --> C["FlowHandlerAdapter calls FlowExecutor"]
    C --> D["Repository finds and restores execution"]
    D --> E{"Restoration succeeded?"}
    E -- "No" --> F["Execution lookup or restoration error"]
    F --> G["Handled at MVC / flow handler layer"]
    E -- "Yes" --> H["RequestContext and current state ready"]
    H --> I["Process event, binding, actions, and transitions"]
    I --> J{"Processing succeeded?"}
    J -- "Yes" --> K["Render view or return outcome"]
    J -- "No" --> L["Error inside flow execution"]
    L --> M["Handled at flow / execution exception handler"]
~~~

The diagram highlights a critical boundary: errors at step D happen before the flow can process an event in a state; errors at step I happen when the execution already exists and is being orchestrated.

Not every HTTP error falls into these two groups. For instance, user authentication errors may occur before the flow is invoked; template errors may occur during rendering; network errors calling a payment system may arise inside an action. Pinpoint the exact originating layer before choosing how to handle it.

## 3. Errors Inside the Flow Execution

### 3.1. Binding and Validation Errors

When a user submits a form, Web Flow binds request data onto the `view-state` model. Data may be missing, malformed, or violate constraints.

Most validation errors are **correctable input errors**, not necessarily exceptions. Binding/validation can record errors into the message context and keep the user on the current `view-state` to fix the input.

For example, a booking form requires the checkout date to follow the check-in date. If the user enters an invalid date, the application should display a message on the form and keep reusable data for editing. You should not route this error to a generic system error page.

Distinguish:

- Binding errors: the request cannot be converted into the expected data type or model property.
- Validation errors: data has a valid type yet violates input rules.
- Business errors: data may be properly formatted, yet the action is disallowed in the current state, e.g., the room just sold out.

All three error types can surface on the same screen, yet their responses differ.

### 3.2. Anticipated Business Errors

For instance, an inventory check service might return `notAvailable`, or raise a business exception like `InventoryUnavailableException`. If this is an anticipated scenario, the flow should have a clear path:

- Inform the user that the item or room is no longer available.
- Preserve user-entered data if still valid.
- Allow picking another option or going back a step.
- Do not mark the order confirmed.

Anticipated outcomes can be modeled as events returned by actions or exceptions mapped to appropriate handling branches. The choice depends on service design and application conventions. What matters is recognizing business errors and turning them into outcomes the flow can handle deliberately.

### 3.3. Technical Errors in Actions or Services

An action may call a database, remote service, payment gateway, or other API. Errors such as timeouts, dropped connections, configuration mistakes, or programming bugs can occur while the flow is running.

If the error is translated into a recoverable outcome, the flow can take the user to a retry state or informational state. If unhandled inside the flow, it can escape as a flow execution error and be handled by an exception handler at the execution or integration layer.

Never catch all exceptions and return `success`. Doing so lets the flow advance even though the action did not complete, potentially skipping persistence or leaving business state inconsistent.

### 3.4. Transition and Flow Definition Errors

An event may match no transition on the current state. When that happens, Web Flow has no valid navigation path and can raise an error like `NoMatchingTransitionException`.

Common causes:

- The view sends an event ID not matching the flow definition.
- The action returns an unexpected event name.
- A wildcard or general transition shadows a specific transition.
- The current state does not support that event.
- Flow definition and event-emitting code drifted out of sync.

This is an error inside an active execution. Inspect the current state, event ID, and transition list. If an unmatched event is a valid case a user can hit, design a fallback branch. If it indicates a bug or mismatched event contract, log it as a technical defect to fix.

## 4. Flow Execution Restoration Errors

### 4.1. Repository Cannot Find the Execution

When a request resumes a flow, Web Flow needs execution-identifying info to fetch state from the repository. An execution may no longer exist because:

- The user previously completed the flow.
- The execution expired or was evicted.
- The HTTP session expired under a session-backed execution repository.
- The user resubmitted an old URL or invalid execution key.
- The server restarted and the repository does not persist state across restarts.

In this situation, there is no current state for the flow to process an event. Adding an `on="*"` transition or an exception transition inside the flow will not help, because the flow has not even been restored to evaluate transitions.

The application should respond per defined policy: announce that the journey expired, send the user to a drafts list, or allow starting a new flow if durable business data exists.

### 4.2. Execution Exists but Cannot Be Read or Reconstructed

The repository may find stored data yet fail to restore the execution. Examples:

- Serialized data is no longer compatible with updated classes or a new app version.
- The flow definition changed incompatibly with old snapshots.
- Read/write errors in the execution store.
- Missing dependencies or configuration needed to rebuild the execution.
- Errors during deserialization or runtime state initialization.

A restoration error can be represented by repository/execution exceptions such as `FlowExecutionRestorationFailureException` in Spring Web Flow versions containing that class. Check actual exception types and causes for your version; do not rely solely on the outermost class name.

When state cannot be reconstructed, the application cannot safely assume the old event will process as before. Decide whether to initialize a new execution from a business draft or end the journey and ask the user to act again.

### 4.3. Access Contention or Repository Outage

Some repositories enforce locking or concurrency limits on executions so two simultaneous requests cannot mutate the same state. Concurrent requests, lock acquisition failures, snapshot write failures, or temporary data-store unavailability can cause resumption to fail.

This is an error at the execution save/restore boundary. If the cause is transient, the application can allow retrying with a clear message. If the execution was lost or stored state is no longer trustworthy, recover from a durably persisted business draft instead of looping requests indefinitely.

Do not treat every repository error as "session expired." Distinguish nonexistent executions, incompatible data, and failing repositories because their remedies differ.

## 5. Comparing the Two Error Groups

| Criterion | In-Flow Error | Execution Restoration Error |
| --- | --- | --- |
| Timing | After execution was restored | Before execution can proceed |
| Current state | Identifiable | No reliable state yet |
| `RequestContext` | Present during flow processing | May not be fully built for the execution |
| Handling mechanism | Validation, events, transitions, flow exception handlers | Repository, `FlowExecutor`, flow handler, or MVC layer |
| Can use transitions? | Yes, if execution is active and error stays in flow | Cannot use transitions of an unrestored execution |
| Examples | Validation failure, service exception, unmatched event | Expired execution key, lost session, undeserializable snapshot |
| Common recovery | Keep form, retry, take alternate branch, controlled exit | Load draft and start new execution or prompt restart |

A helpful diagnostic question is: **Did Web Flow already have a current state to process the event?** If yes, investigate inside the execution. If no, investigate execution lookup and restoration.

## 6. Choosing the Right Handling Layer

### 6.1. Handle Fixable Errors Right in `view-state`

For binding and validation, keep the user on the form, attach errors to fields or the message context, and display clear messages. There is no need to end the flow just because the user mistyped input.

### 6.2. Handle Business Errors Inside the Flow

For anticipated business outcomes, design events or exception mappings leading to the right state. Example:

~~~xml
<action-state id="checkAvailability">
    <evaluate expression="bookingService.checkAvailability(draft)"/>
    <transition on="available" to="review"/>
    <transition on="notAvailable" to="chooseAnotherRoom"/>
</action-state>
~~~

This XML snippet illustrates an action returning an event per the application contract. If the service throws an exception instead of returning an event, configure exception handling matching that exception type. Never assume a Java exception automatically turns into a `notAvailable` event.

For specific exceptions handleable inside the flow, Web Flow supports exception-based transitions in applicable contexts. Illustrative example:

~~~xml
<transition
    on-exception="com.example.booking.InventoryUnavailableException"
    to="chooseAnotherRoom"/>
~~~

Exact syntax and placement must be verified against your Web Flow version and state type. Only map exceptions whose business meaning is clear; never map every `RuntimeException` onto a success state.

### 6.3. Handle Restoration Errors in the Integration Layer

When the repository cannot return an execution, there is no flow state to render an error page via transitions. The Spring MVC integration layer or flow handler can:

- Record the error type and cause.
- Distinguish expired executions from temporary repository outages.
- Return an appropriate message page or redirect to a drafts list.
- Ensure subsequent requests do not keep using the broken execution key.
- Let the user start a new flow if the draft remains valid.

This can be implemented via MVC application exception-handling config, a custom flow handler, or a version-appropriate adapter. Place handling where restoration exceptions actually arrive; a controller `@ExceptionHandler` will not necessarily catch every error if `FlowHandlerAdapter` processed the request earlier.

## 7. Designing Recovery from a Business Draft

A flow execution and a business draft have different lifecycles. If users need to continue after the old execution is gone, essential data must be persisted durably outside the execution repository.

A safe workflow:

1. User reopens a link or picks a draft from a list.
2. Application authenticates the user.
3. Service looks up the draft by ID and owner.
4. Service checks status, expiration, and permission to resume.
5. Application creates a new flow execution with minimal input, typically the draft ID.
6. Flow loads current data via service and selects the appropriate state from business status.
7. Before confirming or performing side effects, the service re-checks version and current conditions.

~~~mermaid
flowchart TD
    A["Request resumes old execution"] --> B{"Restorable?"}
    B -- "Yes" --> C["Check business status"]
    B -- "No" --> D["Show option to resume draft"]
    D --> E["Authenticate and check owner"]
    E --> F{"Draft still valid?"}
    F -- "No" --> G["Show expired or unauthorized notice"]
    F -- "Yes" --> H["Create new execution"]
    H --> I["Load durable data"]
    C --> J["Continue journey"]
    I --> J
~~~

Do not try to recover by fabricating flow state from URL parameters or stale form fields. Those values are client-controlled and may no longer reflect business reality. Load the draft from a trustworthy data source.

If the flow definition changed, you can store a `workflowVersion` or `schemaVersion` on the draft. When launching a new execution, the service can migrate old data, ask the user to reconfirm, or reject resumption if correctness cannot be assured.

## 8. Classifying Recovery Levels

Not every error should be retried or restarted. Use this decision table:

| Error Type | Appropriate Handling |
| --- | --- |
| Invalid form input | Display error and allow editing |
| Business rule not satisfied | Take business branch or request changed selection |
| External service temporary timeout | Bounded retry with backoff and idempotency |
| Programming bug or invariant violation | Log, halt unsafe operation, and show general notice |
| Execution key no longer valid | Check draft and start new execution if permitted |
| Incompatible snapshot | Recover from saved draft, migrate version, or prompt restart |
| Repository temporarily unavailable | Show temporary error; do not spawn duplicate executions when write status is unknown |
| User lacks permission for draft | Deny access without leaking data |

Retries are only suitable when operations can safely run multiple times or are guarded by idempotency keys. Never infinitely retry unrecoverable errors like deleted executions or incompatible snapshots.

## 9. Transactions and Side Effects When Flows Fail

An error can happen after a service has already completed partial work. For example, the system created a payment request, but the response timed out before the flow received the result. If the user clicks again, the application might create a second request.

To avoid inconsistent state:

- Keep database transactions short within each service call.
- Place transaction boundaries at the business layer; never span transactions across user wait time.
- Use idempotency keys for creating orders, charging payments, or dispatching requests.
- Record request status and processing outcomes so they can be queried if a response is lost.
- Use an outbox or controlled retry mechanism when coordinating databases with external systems.
- Advance the flow to a completion state only after the service confirms the business outcome.

If a flow execution is lost after a side effect completed, the new execution must query transaction status before acting again. Never assume a transaction did not happen just because the old flow had not reached `completed`.

## 10. Logging and Observing Errors at the Right Boundaries

To distinguish the two error groups in production, logs need enough context to tie requests to flows and executions.

Do log:

- Correlation ID or request ID.
- Flow ID and state ID if restored.
- Error stage: mapping, repository lookup, restoration, event processing, action, or view rendering.
- Exception type and root cause.
- Execution key masked or truncated per logging policy.
- Recovery outcome: retry, restart from draft, redirect, or reject.

Do not log entire `flowScope` dumps, form payloads, access tokens, session cookies, or sensitive personal data. Execution keys should also not be logged verbatim if they grant access to live state.

Useful metrics include binding/validation error counts, action error counts, execution-not-found counts, restoration failure counts, draft-restart counts, and repository retry counts. Splitting metrics by stage helps detect spikes in session timeouts or repository outages without confusing them with user validation errors.

## 11. Common Diagnostic Pitfalls

| Symptom | Error Group to Check | Where to Investigate |
| --- | --- | --- |
| Form displays error, flow stays on current screen | In-flow binding/validation | Check field errors, message context, and validator |
| Valid event, yet action fails | Error inside flow execution | Check service, transaction, and exception cause |
| Flow reports no matching transition | Event/state error inside execution | Cross-check current state, event ID, and transition order |
| Old URL fails to resume after a long pause | Execution lookup/restoration error | Check execution key, session, and repository policy |
| Errors appear only after deploying new version | Incompatible snapshot or flow definition | Check serialization, schema version, and rollout strategy |
| Concurrent requests block flow from advancing | Locking or repository concurrency | Check duplicate requests, lock timeout, and access policy |
| Error page appears before `view-state` renders | Restoration error or MVC-layer error | Check logs prior to `RequestContext` creation and which handler caught it |
| User resubmits confirm after timeout, creating two transactions | Non-idempotent side effect | Check idempotency key and saved transaction status |

When investigating, collect request timestamp, flow ID, masked execution key, state ID if available, processed event ID if any, and exception cause. Do not infer restoration failures solely from HTTP status codes; the same 4xx or 5xx code can come from different layers.

## 12. Testing the Two Error Groups Separately

Your test suite should prove the app responds appropriately at each failure stage.

### 12.1. Testing In-Flow Errors

- Submit an invalid form and verify the user remains on the `view-state`.
- Have a validator emit a business error and verify the message renders properly.
- Have an action return success and alternate events; verify corresponding transitions.
- Have an action throw a mapped exception and verify the flow moves to the recovery state.
- Have an action throw an unexpected exception and verify the error is logged rather than treated as success.
- Send an event with no matching transition and verify error handling matches design.

### 12.2. Testing Execution Restoration Errors

- Use a nonexistent or expired execution key.
- Expire the session when the repository relies on HTTP sessions.
- Simulate a repository unable to read a snapshot.
- Test behavior when serialized data is incompatible with a new version.
- Simulate lock or concurrency errors if the repository supports locking.
- Verify no transition of the old flow runs when the execution is not restored.
- Verify new-execution creation works only after checking the draft, ownership, and expiration.

### 12.3. Testing Recovery and Side Effects

- Time out a request after the service created a transaction, then resend with the same idempotency key.
- Verify only a single business transaction exists.
- Drop the old execution after saving a draft and verify a new flow reloads data cleanly.
- Verify expired drafts or drafts owned by another user cannot be restored.
- Check logs include correlation ID and accurate stage classification without leaking sensitive data.

## 13. Production Incident Response Procedure

When receiving a flow failure report, proceed in order:

1. **Confirm the request reached the flow.** Check handler mapping and URL.
2. **Check repository lookup/restoration.** See if the execution was found and restored.
3. **If restored, inspect state and event.** Look for binding, validation, transition, or action failures.
4. **Read the root cause.** Do not rely solely on wrapper exceptions or screen text.
5. **Determine whether side effects occurred.** Query orders, payments, or external requests by business ID.
6. **Choose recovery.** Fix form, safely retry, switch branch, continue valid execution, or start a new execution from draft.
7. **Verify permissions and state.** Never restore data merely because the client still holds an execution key or draft ID.
8. **Record root cause and improve tests.** Add test cases for the exact error stage encountered.

This classification prevents two common mistakes: trying to use transitions on a nonexistent execution, or forcing users to restart an entire workflow when a valid draft still exists.

## 14. Self-Check

- Are validation errors always exceptions? No. Normally they are recorded as binding/validation errors so users can edit the form.
- When an action in a running state throws an exception, was the execution already restored? Usually yes; this is an error during flow execution.
- When the repository cannot restore an execution, can the flow execute an `on-exception` transition on the old state? No, because that state was never reconstructed.
- Does an expired execution key mean the business draft was lost? No. The draft can still live in durable storage.
- Why inspect the root cause? Outer exceptions may merely wrap repository, deserialization, or real service errors.
- When should you retry? When the failure is likely transient and the operation is safely repeatable or protected by idempotency.
- When should you create a new execution? When the old execution cannot be restored yet the draft remains valid and the user is authorized to continue.
- Why must an execution key never be treated as proof of authorization? Because it only locates flow state; it does not replace authentication and authorization.

Distinguishing in-flow errors from execution restoration errors places handling in the right layer. While the flow has state, handle issues via business context and events; when an execution cannot be restored, inspect the repository and recover from durable business data when permitted. Combining this classification with short transactions, idempotency, structured logs, and stage-specific tests makes Spring Web Flow journeys safer and easier to operate.
