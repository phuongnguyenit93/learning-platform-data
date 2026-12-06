# Catching Errors in Actions and Returning Meaningful Events

> **Chapter:** Exceptions and Recovery  
> **Goal:** Design an action in Spring Web Flow capable of recognizing business outcomes, catching only recoverable technical errors, and returning **meaningful events** so the flow follows the appropriate transitions. This lesson uses an appointment booking journey as an example, combining Java, XML, form binding, MessageContext, scopes, transactions, and testing.

## 1. Where Does the Action Sit in a Web Flow Journey?

Suppose a person books a consultation following the process **choose time slot → enter details → review → confirm**. When clicking **Confirm**, the user expects one of these outcomes:

- The appointment is created successfully.
- The slot was just booked by someone else, requiring a new selection.
- The request was already recorded on a previous submission, so that result should be displayed again.
- The system cannot determine whether the request was saved successfully or not.
- A required service is temporarily unavailable, requiring a recovery path.

In **Spring Web Flow (SWF)**, screens are usually `view-state`s; operations calling services to validate and save usually reside in an `action-state`. The **action** produces an outcome for the flow; the **event** is the outcome signal; the **transition** turns that signal into navigation to the appropriate state.

~~~mermaid
flowchart TD
    A["view-state: review"] -->|"confirm"| B["action-state: submitBooking"]
    B -->|"booked"| C(("completed"))
    B -->|"slotUnavailable"| D["view-state: chooseSlot"]
    B -->|"statusUnknown"| E["view-state: pendingConfirmation"]
    B -->|"lookupUnavailable"| F["view-state: temporaryProblem"]
~~~

The user only sends the **confirm** event. The **booked**, **slotUnavailable**, **statusUnknown**, and **lookupUnavailable** events originate from the action after calling the service. Therefore, you should not lump every "unsuccessful" case into a single meaningless `error` event.

What the journey needs to know is **which outcome has been determined** and **which step helps the user proceed safely**.

## 2. Distinguish Business Outcomes from Technical Exceptions

Before writing a `try/catch` block, classify the outcomes. A request rejected by business rules is not necessarily an exception; conversely, a technical exception can occur while the system still does not know the outcome.

| Situation | Nature | How the Action Should Handle It |
| --- | --- | --- |
| Time slot already taken | Known business outcome | Receive `SLOT_UNAVAILABLE` outcome, emit `slotUnavailable` event |
| Already booked with the same request ID | Valid outcome of a duplicate operation | Return existing booking ID, emit `booked` event |
| Form missing email | Binding/validation error at view-state | Keep form, show field error, do not call write action |
| Time-slot lookup timed out **before writing** | Safely handleable technical error | Emit `lookupUnavailable` if the service layer classifies it |
| Timeout after sending write command, commit status unknown | Write state **unknown** | Emit `statusUnknown`, transition to status verification |
| NullPointerException due to programming bug | Unexpected technical error | Let the exception-handling mechanism record it; do not pretend it is a user error |
| No permission to create booking | Auth/authz error or protected policy outcome | Reject via security/service layer; do not bypass permissions with a transition |

Mental model to apply:

~~~text
Action receives request
    |
    +-- Service returns clear business outcome
    |       +-- CONFIRMED         -> event booked
    |       +-- SLOT_UNAVAILABLE  -> event slotUnavailable
    |       +-- ALREADY_BOOKED    -> event booked (same prior result)
    |
    +-- Service identifies handleable technical failure
    |       +-- No side effects yet    -> event lookupUnavailable
    |       +-- Write outcome unclear  -> event statusUnknown
    |
    +-- Unexpected exception -> exception handling mechanism
~~~

**Note:** An `ERROR` message shown to the user and a `slotUnavailable` event serve two separate roles. The message explains the issue; the event selects the transition. Adding a message to `MessageContext` does not automatically trigger an `on="error"` transition.

## 3. Name Events After Outcome Semantics

The event ID is part of the contract between the action and the flow definition. Names should help readers understand the state after the action runs.

| Event | Committed Meaning | Suggested Target State |
| --- | --- | --- |
| `booked` | The system knows a confirmed booking exists, including when a repeated request returns the prior result | `completed` |
| `slotUnavailable` | The system knows the requested slot is no longer available | `chooseSlot` |
| `lookupUnavailable` | A safe lookup operation failed prior to any write | `temporaryProblem` |
| `statusUnknown` | Unknown whether the write command committed or not | `pendingConfirmation` |
| `pending` | The request is still being reconciled | `pendingConfirmation` |
| `requiresSupport` | Unable to automatically determine the outcome under current policy | `manualRecovery` |

The name `error` is not always wrong, but when there are multiple recovery paths, it forces readers to inspect code to know what the user needs to do. Names like `slotUnavailable` and `statusUnknown` make tests and logs clearer.

**Avoid naming events after Java exceptions** such as `SQLTimeoutException`. The flow should describe outcomes at the business/experience level. Infrastructure details belong in services and logs.

## 4. Design the Service Result Contract Before Writing the Action

A straightforward approach is having the service return a result type representing **expected outcomes**, rather than throwing exceptions for every branch.

~~~java
// Illustrative business types defined by the application.
public enum BookingStatus {
    CONFIRMED,
    ALREADY_CONFIRMED,
    SLOT_UNAVAILABLE
}

public final class BookingResult {
    private final BookingStatus status;
    private final String bookingId;

    public BookingResult(BookingStatus status, String bookingId) {
        this.status = status;
        this.bookingId = bookingId;
    }

    public BookingStatus getStatus() {
        return status;
    }

    public String getBookingId() {
        return bookingId;
    }
}

public interface BookingService {
    // Guarantees idempotency by the stable requestId of a booking intent.
    BookingResult submitOnce(BookingDraft draft);

    // Read-only/reconciliation status lookup by requestId; creates no new booking.
    BookingLookupResult findByRequestId(String requestId);
}
~~~

`BookingDraft` and `BookingLookupResult` are business types the application needs to implement. For the illustrative code below, assume `BookingDraft` contains `requestId`, `slotId`, and booker details. **The `requestId` is generated once per booking intent and preserved when the user navigates Back, edits the form, or retries.**

The `submitOnce` contract must clearly specify:

1. On successful write, return `CONFIRMED` with `bookingId`.
2. If the same `requestId` was previously recorded, return `ALREADY_CONFIRMED` and the same prior `bookingId`.
3. When the slot is gone, return `SLOT_UNAVAILABLE` and create no record.
4. When it is unknown whether the write committed, signal **unknown status** via a dedicated technical contract; do not claim `SLOT_UNAVAILABLE`.
5. Unexpected programming or configuration bugs are exposed to the general exception-handling mechanism rather than turned into fake business outcomes.

The service must enforce invariants at the database layer using transactions, unique constraints, and concurrency handling. **Check-then-INSERT** without proper constraints still suffers from race conditions.

## 5. Action Converting Outcomes to Events in Java

Spring Web Flow provides `org.springframework.webflow.execution.Event` to represent events and `RequestContext` to access the current context. A plain action bean can have a method returning `Event`, invoked via an `evaluate` expression in flow XML.

The example below illustrates the **primary handling path**. The two exceptions `AvailabilityLookupUnavailableException` and `BookingOutcomeUnknownException` are **application-defined types**, thrown by the service only when the nature of the failure is accurately identified.

~~~java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public final class BookingAction {

    private final BookingService bookingService;

    public BookingAction(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    public Event submit(RequestContext context) {
        BookingDraft draft =
                (BookingDraft) context.getFlowScope().get("draft");

        if (draft == null || draft.getRequestId() == null) {
            // Programming invariant violated; do not pretend it is a form error.
            throw new IllegalStateException(
                    "Missing booking draft or requestId");
        }

        try {
            BookingResult result = bookingService.submitOnce(draft);

            if (result.getStatus() == BookingStatus.CONFIRMED
                    || result.getStatus() == BookingStatus.ALREADY_CONFIRMED) {
                context.getFlowScope().put(
                        "bookingId", result.getBookingId());
                return new Event(this, "booked");
            }

            if (result.getStatus() == BookingStatus.SLOT_UNAVAILABLE) {
                context.getMessageContext().addMessage(
                        new MessageBuilder()
                                .error()
                                .source("slotId")
                                .code("booking.slot.unavailable")
                                .defaultText(
                                        "The time slot is taken. Please choose another.")
                                .build());
                return new Event(this, "slotUnavailable");
            }

            // Undefined outcome: service contract violation.
            throw new IllegalStateException(
                    "Unsupported booking status: " + result.getStatus());

        } catch (AvailabilityLookupUnavailableException ex) {
            // Only catch when the service guarantees no write operation occurred.
            context.getMessageContext().addMessage(
                    new MessageBuilder()
                            .warning()
                            .code("booking.lookup.unavailable")
                            .defaultText(
                                    "Could not check available time slots.")
                            .build());
            return new Event(this, "lookupUnavailable");

        } catch (BookingOutcomeUnknownException ex) {
            // May have already committed: keep requestId for reconciliation, do not create a new ID.
            context.getFlowScope().put(
                    "pendingRequestId", draft.getRequestId());
            return new Event(this, "statusUnknown");
        }
    }
}
~~~

This is a teaching skeleton: `BookingDraft`, the exceptions, and the service must be implemented by the application, the bean must be registered, and save/lookup behavior must be tested. **Never throw `AvailabilityLookupUnavailableException` for a timeout that might have occurred after a write**, because that branch encourages the user to retry.

### 5.1. Why Not Catch `Exception` or `Throwable`?

A dangerous pattern:

~~~java
try {
    bookingService.submitOnce(draft);
    return new Event(this, "booked");
} catch (Exception ex) {
    return new Event(this, "slotUnavailable"); // WRONG
}
~~~

An exception could be a database failure, misconfiguration, missing permission, bug, or indeterminate write state. Turning everything into `slotUnavailable` misleads the user and makes operational diagnostics difficult.

Even:

~~~java
catch (Exception ex) {
    return new Event(this, "retry");
}
~~~

is dangerous if the action just performed a write operation. Retrying can create duplicate side effects if the business layer is not truly idempotent.

**Catch only the error types that the action knows how to handle properly.** Unexpected exceptions must follow Web Flow/Spring MVC's exception-handling strategy and be recorded at the appropriate observability layer.

### 5.2. Catch Exceptions at the Appropriate Boundary

Not every exception belongs inside an action's catch block:

- **Input validation:** handled in the `view-state` form binding/validator.
- **Expected business outcomes:** service returns an explicit enum/result type.
- **Technical errors with a verified recovery branch:** action may catch a specific exception and return an event.
- **Unexpected errors:** let the application's exception handler log and return a safe response.

If a third-party library service throws an exception for a sold-out condition, you can **translate that specific exception into a business outcome in an adapter/service layer**. This keeps the action decoupled from vendor exception names.

## 6. Define Corresponding Transitions in XML

The flow XML below illustrates how `BookingAction.submit` outcomes lead to states. Views, beans, model classes, and Spring MVC configuration must be provided by the application.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="chooseSlot">

    <var name="draft" class="com.example.booking.BookingDraft"/>

    <!-- Generate requestId once; this method must initialize the draft. -->
    <on-start>
        <evaluate expression="bookingService.initializeDraft(draft)"/>
    </on-start>

    <view-state id="chooseSlot" view="booking/choose-slot" model="draft">
        <binder>
            <binding property="slotId" required="true"/>
        </binder>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="edit" to="chooseSlot" bind="false"/>
        <transition on="confirm" to="submitBooking" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <action-state id="submitBooking">
        <evaluate expression="bookingAction.submit(requestContext)"/>
        <transition on="booked" to="completed"/>
        <transition on="slotUnavailable" to="chooseSlot"/>
        <transition on="lookupUnavailable" to="temporaryProblem"/>
        <transition on="statusUnknown" to="pendingConfirmation"/>
    </action-state>

    <view-state id="temporaryProblem" view="booking/temporary-problem">
        <transition on="edit" to="chooseSlot" bind="false"/>
        <transition on="retry" to="submitBooking" bind="false"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="pendingConfirmation" view="booking/pending">
        <transition on="checkStatus" to="checkBookingStatus" bind="false"/>
    </view-state>

    <action-state id="checkBookingStatus">
        <evaluate expression="bookingAction.checkStatus(requestContext)"/>
        <transition on="booked" to="completed"/>
        <transition on="pending" to="pendingConfirmation"/>
        <transition on="requiresSupport" to="manualRecovery"/>
    </action-state>

    <view-state id="manualRecovery" view="booking/manual-recovery"/>
    <end-state id="completed" view="booking/completed"/>
    <end-state id="cancelled" view="booking/cancelled"/>
</flow>
~~~

In this example, **`checkStatus` must be a status-lookup operation**, never re-invoking the booking creation command. The `bookingAction.checkStatus(requestContext)` method is a contract to be implemented separately, returning the `booked`, `pending`, and `requiresSupport` events. `initializeDraft` is likewise an application-provided method; it generates a stable request ID when the flow starts.

### 6.1. Why Are `temporaryProblem` and `pendingConfirmation` Different?

- **temporaryProblem:** the service classified the failure as a lookup error **before any write operation**. A retry may be allowed if it satisfies policies on attempt count, backoff, and permissions.
- **pendingConfirmation:** the write command **may have already executed**. The user can check status or request support, without automatically creating a new request.

If you use the same `error` state with a `Retry` button for both, the user could accidentally create duplicate bookings. The distinction in events expresses the recovery policy directly on the flow diagram.

### 6.2. An Event Without a Matching Transition

If the action returns `statusUnknown` while XML only declares `booked` and `slotUnavailable`, the flow will not know where to go. Behavior for an unhandled event depends on configuration/framework and can lead to an execution error.

To prevent this, **verify that the set of events an action can emit matches the state's transitions** and write tests for each branch. Whenever you add a new business outcome to the service, update the event/transition contract and corresponding recovery view.

## 7. AbstractAction and Result Events

Besides plain bean methods, Spring Web Flow provides the `org.springframework.webflow.action.AbstractAction` base infrastructure for implementing actions. An implementation can override `doExecute(RequestContext)` and return an `Event`:

~~~java
import org.springframework.webflow.action.AbstractAction;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public final class CheckPolicyAction extends AbstractAction {

    private final EligibilityService eligibilityService;

    public CheckPolicyAction(EligibilityService eligibilityService) {
        this.eligibilityService = eligibilityService;
    }

    @Override
    protected Event doExecute(RequestContext context) {
        boolean eligible = eligibilityService.isEligible(
                context.getFlowScope().get("draft"));
        return new Event(this, eligible ? "eligible" : "notEligible");
    }
}
~~~

`EligibilityService` is an illustrative application-written service. How the action bean is registered and invoked in the flow definition depends on the configuration style. Choosing a bean method or `AbstractAction` depends on reusability, testability, and project conventions; **the principles for classifying outcomes and exceptions remain unchanged**.

**When the outcome is a simple boolean**, `eligible`/`notEligible` events are easy to follow. For business logic with multiple outcomes, an explicit enum/result type on the service avoids stuffing a chain of exception branches into the action.

## 8. MessageContext: Reporting Errors to the User While Keeping Meaningful Events

An action often needs to return **two distinct kinds of information**:

1. **Event ID** so the flow chooses a transition.
2. **Message** so the UI explains the situation.

Spring Web Flow provides `RequestContext.getMessageContext()` and `MessageBuilder` to add messages:

~~~java
context.getMessageContext().addMessage(
        new MessageBuilder()
                .error()
                .source("slotId")
                .code("booking.slot.unavailable")
                .defaultText("This time slot is already booked.")
                .build());

return new Event(this, "slotUnavailable");
~~~

In this snippet:

- `error()` is the severity level.
- `source("slotId")` binds the message to the slot selection field.
- `code(...)` is the i18n key for looking up localized text.
- `defaultText(...)` is the fallback text.
- The `slotUnavailable` event is what the flow actually uses to transition to `chooseSlot`.

A resource bundle file can define:

~~~properties
# messages_en.properties
booking.slot.unavailable=This time slot has already been booked. Please choose another.
booking.lookup.unavailable=Could not load available time slots. Please try again.
booking.status.unknown=Could not confirm the result yet. Please check the status.
~~~

### 8.1. Warning About Message Lifecycle

Messages added in an action-state **do not automatically survive across every redirect and state change**. Check how Web Flow passes/renders `MessageContext` with your view engine and version in use.

If `slotUnavailable` must persist across multiple steps, you can keep a **business reason code** in an appropriate scope and build the message when rendering the target view, or use a clearly configured short-lived messaging mechanism. Avoid leaving error banners stuck indefinitely in a shared HTTP session.

## 9. Do Not Retry When You Do Not Know Whether the Write Committed

This is the most critical recovery scenario. Suppose the service sent a create-booking command to the database or an external system, and **the response was lost**. The action receives a timeout; the user does not know whether a booking exists.

~~~mermaid
sequenceDiagram
    participant U as User
    participant F as Flow action
    participant S as BookingService
    participant D as Database
    U->>F: Confirm
    F->>S: submitOnce(requestId=R123)
    S->>D: Write booking R123
    D-->>S: Commit succeeded
    Note over S,F: Response lost / timeout
    S--xF: Outcome undetermined
    F-->>U: statusUnknown, check status
~~~

**A timeout does not prove failure.** If the action catches `Exception` and returns a `failed` event, the user might think no booking exists and click to create a new one. A safer approach:

1. Preserve the **requestId** of the booking intent.
2. Transition the flow to `pendingConfirmation`, showing an uncertain status.
3. Look up via `findByRequestId(requestId)` or the system's reconciliation mechanism.
4. If confirmed, display the existing booking again.
5. If still undetermined, keep the check-again or support path; never claim failure without proof.

The **idempotency key** must be tied to a logical operation, rather than using the Web Flow execution key as the key. The execution key can change as the flow advances across snapshots; a single business operation still requires the same `requestId` across retries.

### 9.1. Deduplication in Service and Database

Pseudocode for `submitOnce`:

~~~text
submitOnce(draft):
    authenticate user and check permissions
    begin transaction
    find booking by (userId, requestId)
    if found:
        return ALREADY_CONFIRMED + existing bookingId
    check time slot and current conditions
    if invalid:
        return SLOT_UNAVAILABLE
    insert booking with unique(userId, requestId)
    commit
    return CONFIRMED + new bookingId
~~~

This states the principle, not a complete concurrency algorithm. Database unique constraints, race condition handling, resource locks/versioning, and transaction rules must be designed accordingly. If the service returns a result before the transaction durably commits, the `booked` notification could be wrong.

### 9.2. Conditional Safe Retry

Retry **may** be appropriate when:

- Calling only a read or check operation with no side effects.
- The system enforces idempotency by the same `requestId` and reliably resolves prior outcomes.
- There are caps on attempts, backoff intervals, timeouts, and safeguards against traffic spikes.

Do not run infinite retries inside a single `action-state`: an HTTP request will be held too long and fail to respond in time. Often you need to return to a view-state so the user is informed of the issue and decides the next action.

## 10. Validation Errors and Exceptions Inside Actions

A practical flow handles form binding and validation **before reaching the write action**:

~~~mermaid
flowchart TD
    A["view-state: chooseSlot"] -->|"next"| B["Binding/Validation"]
    B -->|"invalid data"| A
    B -->|"valid"| C["view-state: review"]
    C -->|"confirm"| D["action-state: submitBooking"]
    D -->|"booked"| E["completed"]
    D -->|"slotUnavailable"| A
    D -->|"statusUnknown"| F["pendingConfirmation"]
~~~

A malformed email, empty `slotId`, or invalid date should usually return a **field error** directly on the form via validation. There is no need to turn every input error into an exception inside `submitBooking`.

However, the service must still **re-verify** data and invariants before writing: between the moment the user sees the review page and clicks confirm, another user could book the slot. The `slotUnavailable` business rejection path is where that condition surfaces to the flow.

### 10.1. `bind="false"` on Navigation-Only Events

On the review screen:

~~~xml
<transition on="edit" to="chooseSlot" bind="false"/>
<transition on="confirm" to="submitBooking" bind="false"/>
~~~

Because review is not an input form, these two events can skip binding. On a view with editable data, `bind="false"` ignores unpersisted form inputs; choose based on UX requirements.

## 11. Exception Handlers and Unexpected Errors

**An action should catch only the errors for which it has a specific handling policy.** Errors such as invalid expressions, missing beans, null reference bugs, or unclassified infrastructure failures must go to the appropriate exception-handling mechanism of Web Flow and the web application.

A good strategy typically separates responsibilities by layer:

| Location | Responsibility |
| --- | --- |
| Validator / Binder | Report invalid input and stay on form |
| Domain service | Return known business outcomes, protect invariants and transactions |
| Infrastructure adapter | Translate library errors into specialized technical exceptions when evidence suffices |
| Action | Map specialized outcomes/exceptions into defined events |
| Flow / web layer exception handler | Log, protect sensitive info, return a safe error page for unhandled errors |

Web Flow provides exception-handling mechanisms in the flow execution lifecycle; how handlers are registered and which specific exception types apply depend on version/configuration. **Do not treat `<transition on="error">` as a generic Java exception catcher.** Transitions accept emitted events; unhandled exceptions follow a different mechanism.

### 11.1. Informative Logging Without Leaking Data

When handling a classified technical exception, the system can log:

- Current flow ID and state being processed.
- Correlation/tracing ID.
- Technical error type, failed dependency, and timestamp.
- Business request ID masked or governed per logging policy.

Do not log passwords, tokens, sensitive personal data, or the entire form model. Do not expose stack traces or SQL details in `MessageContext` to the browser.

## 12. Scope and Session When the Flow Needs Recovery

After a `slotUnavailable` event, the user usually wants to pick a new time slot while keeping their name and email. Thus, a compact `BookingDraft` in **flowScope** is better than placing the whole draft in a static variable or shared session attribute.

| Data | Suggested Scope | Why |
| --- | --- | --- |
| Contact info and selected slot | `flowScope` | Needed across multiple states of one execution |
| Booking operation `requestId` | `flowScope` and durable storage when reconciliation is needed | Kept stable across retries and timeouts |
| Screen-specific suggested slots list | `viewScope` or reloaded per request | Does not need long-term retention |
| Field error messages | `MessageContext`/validation | Displayed at the right step and processing cycle |
| Committed booking | Database | Durable data independent of flow execution |

If **the session/flow execution expires** before the user checks the result, do not generate a new `requestId` and assume no booking was created. Long-term recovery paths must use durable data sources and verify user permissions.

A flow execution can also have old snapshots. Browser Back/Forward navigation or restoring an old snapshot **does not roll back** already committed transactions. Duplicate-submission protection must live in the service/database.

## 13. Subflows and Exceptions: What Should Be Returned to the Parent Flow?

A registration flow may call a **verifyPhone** subflow. When the subflow finishes, the parent flow needs a meaningful result such as `verified` or `cancelled`. If attempt limits are exceeded, a `locked` outcome can lead the parent flow to an explanation screen.

~~~mermaid
flowchart TD
    A["Parent flow: review"] --> B["subflow-state: verifyPhone"]
    B --> C["Subflow: enterCode"]
    C -->|"verified"| D["Subflow: end verified"]
    C -->|"locked"| E["Subflow: end locked"]
    D -->|"outcome verified"| F["Parent flow: submitBooking"]
    E -->|"outcome locked"| G["Parent flow: recovery"]
~~~

If a configuration bug or technical verification service failure occurs inside the subflow, **do not automatically emit `verified` or `locked`**. It needs an appropriate technical recovery path or exception handler.

The subflow should return **outcomes and result data with a clear contract** via input/output; the parent flow decides the corresponding messages/transitions. Do not rely on messages from a child view automatically surviving across every view of the parent flow.

## 14. Testing Whether the Action Catches Errors and Returns the Right Events

A useful test suite must force each specific outcome and verify **events, transitions, side effects, and messages**.

| Case | What Service Returns or Throws | Expected Event | Result to Verify |
| --- | --- | --- | --- |
| Booking created successfully | `CONFIRMED` | `booked` | `bookingId` present, goes to `completed` |
| Previously processed request | `ALREADY_CONFIRMED` | `booked` | Reuses old ID, no new booking created |
| Time slot taken | `SLOT_UNAVAILABLE` | `slotUnavailable` | Goes to `chooseSlot`, appropriate message shown |
| Lookup temporarily failed before write | `AvailabilityLookupUnavailableException` | `lookupUnavailable` | Goes to `temporaryProblem`, nothing written to DB |
| Write outcome undetermined | `BookingOutcomeUnknownException` | `statusUnknown` | Keeps `requestId`, goes to `pendingConfirmation` |
| Programming exception | Unexpected `NullPointerException` | No fake business event | Exception handler receives it |
| Service returns unknown status | Outcome missing from contract | Contract error exception | Not silently treated as success |
| Two confirmations with same request ID | Two concurrent requests | Accurate idempotency result | At most one booking for that intent |

### 14.1. Action Unit Test (Pseudocode)

~~~text
given draft.requestId = "R123"
and bookingService.submitOnce(draft)
    returns BookingResult(SLOT_UNAVAILABLE)

event = bookingAction.submit(requestContext)

assert event.id == "slotUnavailable"
assert messageContext contains:
    severity = ERROR
    source = "slotId"
    code = "booking.slot.unavailable"
assert bookingId has not been created
~~~

This is **pseudocode**, not a Java API to run verbatim. When implementing, use mocks/stubs for the service and a `RequestContext` appropriate for your Web Flow version.

### 14.2. Flow Test: Do Action Events Lead to the Right States?

Besides unit tests, test the flow XML:

~~~text
start flow booking
submit next with slotId valid       -> state review
submit confirm, service SOLD_OUT    -> state chooseSlot
submit confirm, service CONFIRMED   -> state completed
submit confirm, result UNKNOWN      -> state pendingConfirmation
submit checkStatus, result PENDING  -> state pendingConfirmation
submit checkStatus, result BOOKED   -> state completed
~~~

The calls describe scenarios, not fixed test syntax. Tests must confirm that users **cannot trigger the `confirm` event from a state lacking that transition** and that validation errors keep them on the form.

### 14.3. Transaction Integration Test

Action unit tests do not prove idempotency. Integration tests against a real repository/database or realistic fake are needed to verify:

- Two requests with the same `requestId` do not create two records.
- A timeout after commit reconciles back to the existing booking.
- A slot taken between review and confirm prevents duplicate writes.
- Requests from old tabs, stale snapshots, or expired sessions cannot bypass authorization.
- Retries are bounded and never spin infinitely in an `action-state`.

## 15. Common Mistakes When Handling Exceptions in Actions

### Catching Every Exception and Returning `error`

The code looks short, but loses the ability to distinguish bad data, permission errors, bugs, and unknown write states. Use typed outcomes and specialized exceptions instead.

### Naming Events After Java Exceptions

A name like `SQLTimeoutException` couples the flow to infrastructure. Use `lookupUnavailable` or `statusUnknown` once the state is accurately classified.

### Adding a Message but Forgetting to Return an Event

Messages help display errors; they **do not automatically choose a transition**. The action must return an appropriate event or let an exception handler take over.

### Returning a Recovery Event Without a Transition in XML

If Java emits `statusUnknown` while XML lacks `on="statusUnknown"`, the flow can run into a handling error. Check the Java/XML contract and test each outcome.

### Lumping Every Technical Error into `retry`

Retrying after an ambiguous commit can cause duplicate side effects. Reconcile using a stable request ID; retry only when safe or when the service is genuinely idempotent.

### Retrying With a New requestId

One business intent can be recorded as multiple transactions. The request ID must be preserved across valid attempts and enforced by the database.

### Showing a "Failed" Message When the Outcome Is Unknown

A lost response after commit does not prove the transaction failed. Present **"unconfirmed"** and allow checking the status.

### Using Technical Error Messages to Bypass Permission Checks

Every write/reconciliation service call still requires authentication and authorization. Never let a prior timeout allow the client to send a hidden event that bypasses policy.

## 16. Practice Exercise: Refactor a Flawed Error-Handling Action

Given the initial action below:

~~~java
public Event confirm(RequestContext context) {
    try {
        checkoutService.submit(
                context.getFlowScope().get("draft"));
        return new Event(this, "success");
    } catch (Exception ex) {
        context.getMessageContext().addMessage(
                new MessageBuilder()
                        .error()
                        .defaultText("Registration failed. Click try again.")
                        .build());
        return new Event(this, "error");
    }
}
~~~

**Refactoring requirements:**

1. Define at least three business outcomes with clear names and semantics: success, already processed, and ineligible.
2. Create a specialized exception for a lookup error that is retryable **when no write has occurred**; create a separate state for when it is unknown whether the transaction committed.
3. Return events such as `confirmed`, `notEligible`, `lookupUnavailable`, `statusUnknown` and write corresponding XML transitions.
4. Keep a fixed request ID across Back navigation, form edits, retries, and reconciliation.
5. Add `MessageContext` entries with appropriate code, source, and severity for displayable errors; never expose stack traces to the view.
6. Design the `pendingConfirmation` state so it only allows **status lookup** and safe recovery steps.
7. Write unit tests per event, flow tests per transition, and integration tests for duplicate submission on lost responses.

**Acceptance criteria:** Users receive information matching what the system actually knows; the service creates no duplicate records; programming bugs are not disguised as business rejections; every event returned by the action has a defined and tested path.

## 17. Summary and Review Questions

In Spring Web Flow, actions should **translate service results into meaningful events** so `action-state` selects the right transition. **Expected business outcomes** should be modeled with explicit result types. **Technical exceptions** should only be caught when the action knows how to recover properly; unhandled errors go to the system's exception-handling mechanism. **MessageContext** explains things to the user, while **events/transitions** orchestrate the flow.

When a write operation may have committed but the response was lost, emit an outcome like **`statusUnknown`**, keep the request ID, and reconcile rather than concluding failure or retrying unconditionally. Scopes, sessions, browser history, and subflows affect how users return to a step; they never replace transactions, access controls, or idempotency in the service/database.

**Review questions:**

1. Why should `SLOT_UNAVAILABLE` usually be a business outcome rather than a generic technical exception?
2. How does an `ERROR` message differ in role from a `slotUnavailable` event?
3. Should you catch `RuntimeException` and return `retry` for all errors? Why or why not?
4. If a timeout occurs after an INSERT commits, which event is appropriate and why?
5. If an action returns `statusUnknown` but XML lacks a matching transition, what needs to be checked?
6. Why must a business request ID be independent of the Web Flow execution key?
7. How do you separately test event/transition correctness and database idempotency?
