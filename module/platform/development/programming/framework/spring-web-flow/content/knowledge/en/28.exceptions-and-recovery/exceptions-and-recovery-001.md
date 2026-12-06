# Distinguishing Business Failures from Technical Errors in Spring Web Flow

A multi-step web journey often involves both **unaccepted business outcomes** and **technical errors that prevent the system from processing the request**. Both situations can prevent the user from achieving their goal, yet how they are represented in **Spring Web Flow** is very different.

Take a workshop registration flow as an example:

- The user selects 3 seats, but the workshop only has 1 seat left. The system is functioning properly; the valid business outcome is **insufficient seats**. The flow needs to display other options or allow the user to go back and edit.
- The user selects 1 available seat, but the database connection is interrupted. The system **cannot determine** whether saving the request succeeded or not. The flow needs to handle the technical error safely, possibly allowing a retry when appropriate.
- A Java method throws a `NullPointerException` due to a programming bug. This is an unexpected technical error; it should not be turned into a "sold out" message.

This lesson belongs to the **Exceptions and Recovery** chapter of the **SPRING_WEB_FLOW** module. The goal is to establish classification criteria, design states/events/transitions for each case, separate business outcomes from infrastructure exceptions, preserve the right scope during recovery, and test the entire error journey.

## 1. Two Different Questions: "Is the Request Valid?" and "Was the System Able to Process It?"

A **business failure** (*business rejection / negative business outcome*) means the application checked the request and reached a conclusion according to defined rules. Examples include sold out, registration deadline passed, an order not eligible for return, or a person unable to register a second time with an independent request.

A **technical failure** (*technical failure*) means the software or infrastructure could not complete normal processing. Examples include an unresponsive database, external service timeout, unexpected data conversion error, misconfigured bean, or a programming bug.

| Criterion | Unaccepted Business Outcome | Technical Error |
| --- | --- | --- |
| Meaning | The system reached a valid business conclusion | The system encountered a failure while producing or saving the result |
| Common causes | Sold out, expired, violated registration condition | Timeout, lost connection, configuration error, bug |
| Is it an expected state? | Usually yes, listed in requirements | May be anticipated as a risk, but not a business conclusion |
| Representation in the flow | Event with a clear name and transition to a business state | Classified technical event **or** exception routed to an error-handling mechanism |
| Should the same request be retried? | Usually ineffective if business conditions have not changed | Only when safe, controlled, and enough information exists to retry |
| User message | Explain the exact rejection condition and how to proceed | Disruption/recovery message, avoiding false claims about transaction state |
| Operational logging | Product/business metrics | Logs, metrics, traces, alerts if needed |

Importantly: **"Unsuccessful" does not automatically mean "an exception occurred."** A service can execute completely normally and return a `SOLD_OUT` outcome. Conversely, an unhandled exception can prevent the engine from receiving any event to proceed.

In Spring Web Flow, an event is a **control outcome** that the flow engine uses to select a transition. An exception is a **failure or error signal** during code execution. Known exceptions can be intentionally converted into events, but not every exception should be treated as a business branch.

## 2. Separate the Three Failure Layers First

You should not lump every issue onto a single `error` page. In a form-based flow, you must distinguish at least three layers:

1. **Invalid input data:** malformed email, seat count of 0, empty required field. Handled via **binding/validation** at `view-state`; the user usually stays on the form to fix it.
2. **Rejected by business rules:** data is well-typed and valid, but seats are insufficient or the deadline has passed. The service returns a **business outcome**; the flow transitions to a state explaining the reason.
3. **Unprocessable due to technical error:** query timeout, external system unresponsive, unexpected exception. The action or error-handling layer decides whether to show a temporary error page, retry, or report a general error.

There is a fourth layer to distinguish from all three: **access control and security errors**. For instance, a user attempts to register or modify a resource they are not permitted to act upon. Authentication/authorization decisions must be enforced by security components and services, not by whether the browser can send an event. A security error must never be silently turned into `soldOut` or `retryableFailure`.

Examples:

| Situation | Classification | Primary Responsibility |
| --- | --- | --- |
| `seats = -2` | Input validation | Bean validation / validator |
| `email = "not-an-email"` | Input validation | Binding / validation |
| Selected 4 seats but only 2 remain | Business outcome | Reservation service |
| Workshop registration closed | Business outcome | Reservation service |
| Email already registered via another request | Business outcome, depending on duplicate rules | Reservation service |
| DB timeout during save | Potentially transient technical error | Service / action / transaction |
| Write committed but response timed out | Technical error, **write state unknown** | Service and idempotency mechanism |
| Action bean missing or code throws `NullPointerException` | Unexpected technical error | Error handler, logging, investigation |
| Flow execution key expired | Execution/session lifecycle error | Application expiration handling mechanism |

A business outcome is only trustworthy when returned **after a valid business check**. For example, a timeout when fetching available seat count **cannot** be interpreted as "sold out."

## 3. Design the Paths Before Writing Code

Consider the journey:

- `enterDetails`: enter email, workshop, and seat count.
- `review`: review the data.
- `submitReservation`: invoke the reservation service.
- `completed`: end successfully.
- `soldOut` and `alreadyRegistered`: explain the two business outcomes.
- `technicalRetry`: a classified transient issue with a recovery option.
- `cancelled`: end due to user cancellation.

```mermaid
stateDiagram-v2
    [*] --> enterDetails
    enterDetails --> review: next [form valid]
    enterDetails --> cancelled: cancel
    review --> enterDetails: edit
    review --> submitReservation: confirm
    review --> cancelled: cancel
    submitReservation --> completed: success
    submitReservation --> soldOut: soldOut
    submitReservation --> alreadyRegistered: alreadyRegistered
    submitReservation --> technicalRetry: retryableFailure
    soldOut --> enterDetails: changeSelection
    soldOut --> cancelled: cancel
    alreadyRegistered --> enterDetails: changeDetails
    alreadyRegistered --> cancelled: cancel
    technicalRetry --> submitReservation: retry
    technicalRetry --> enterDetails: edit
    technicalRetry --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]
```

The diagram describes **the outcomes that the action proactively returns as events**. It does not assert that every programming bug or connection drop turns into `retryableFailure`. An unhandled exception can escape the action-state and reach Web Flow's exception handling mechanism or the web layer, depending on configuration.

The event table clarifies the origins:

| Source State | Event | Origin | Target |
| --- | --- | --- | --- |
| `enterDetails` | `next` | User, after successful bind/validate | `review` |
| `review` | `confirm` | User | `submitReservation` |
| `submitReservation` | `success` | Service processed and confirmed success | `completed` |
| `submitReservation` | `soldOut` | Service confirmed insufficient seats | `soldOut` |
| `submitReservation` | `alreadyRegistered` | Service confirmed duplicate per business rules | `alreadyRegistered` |
| `submitReservation` | `retryableFailure` | Action recognized a transient technical error within retry policy | `technicalRetry` |
| `technicalRetry` | `retry` | User confirms retry | `submitReservation` |
| Any applicable action | Unexpected exception | Code/infrastructure, **no event** | System exception handler |

Names like `success`, `soldOut`, and `retryableFailure` are simply application-defined event names; Spring Web Flow does not automatically understand `soldOut` as a special exception type.

## 4. Define Flow XML with Separate Rejection and Recovery Paths

The following XML file is an **illustrative implementation skeleton**. It assumes the application has registered the flow, the `reservationAction` bean, views, and validators; the business classes are not built-in Spring Web Flow APIs.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enterDetails">

    <var name="reservationDraft"
         class="com.example.booking.ReservationDraft"/>

    <view-state id="enterDetails"
                view="booking/details"
                model="reservationDraft">
        <binder>
            <binding property="workshopId"/>
            <binding property="email"/>
            <binding property="seats"/>
        </binder>
        <transition on="next" to="review"
                    bind="true" validate="true"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="edit" to="enterDetails"/>
        <transition on="confirm" to="submitReservation"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <action-state id="submitReservation">
        <evaluate expression="reservationAction.submit(reservationDraft)"/>
        <transition on="success" to="completed"/>
        <transition on="soldOut" to="soldOut"/>
        <transition on="alreadyRegistered" to="alreadyRegistered"/>
        <transition on="retryableFailure" to="technicalRetry"/>
    </action-state>

    <view-state id="soldOut" view="booking/soldOut">
        <transition on="changeSelection" to="enterDetails"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="alreadyRegistered"
                view="booking/alreadyRegistered">
        <transition on="changeDetails" to="enterDetails"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="technicalRetry" view="booking/retry">
        <transition on="retry" to="submitReservation"/>
        <transition on="edit" to="enterDetails"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <end-state id="completed" view="booking/completed"/>
    <end-state id="cancelled" view="booking/cancelled"/>
</flow>
```

Key points to note:

- `<view-state model="reservationDraft">` is responsible for binding form data. If input is invalid, validation can keep the flow at `enterDetails` and pass errors to the view.
- `<binder>` allows binding the three input properties. The server-generated request key will not be bound from the browser.
- `<action-state>` invokes a single orchestration action, then selects a transition based on the returned event.
- `soldOut` and `alreadyRegistered` are **business view-states**: they display the specific reason and resolution path.
- `technicalRetry` is a **recovery view-state**: it does not represent that the request was rejected on business grounds.
- `cancel` on the form skips binding and validation, because invalid data must not prevent the user from cancelling.
- `completed` is reached only after the service confirms completion.
- The XML does not declare a catch-all exception transition. Unexpected errors should be handled by application/flow-execution exception mechanisms according to the actual configuration.

Writing XML does not automatically configure Bean Validation, security, CSRF, transactions, or idempotency. Those components must be designed and integrated compatibly with the application's Spring MVC/Spring Web Flow version.

## 5. Build an Explicit Business Outcome Contract

The flow action should not have to guess "sold out" from a SQL exception string. The business service should express its result using a meaningful type.

A minimal contract:

```java
package com.example.booking;

public enum ReservationOutcome {
    CONFIRMED,
    SOLD_OUT,
    ALREADY_REGISTERED
}
```

```java
package com.example.booking;

public interface ReservationService {

    ReservationOutcome reserveOnce(
        String requestId,
        String workshopId,
        String email,
        int seats
    );
}
```

In a real system, `reserveOnce` must be implemented in the service layer with transactions and deduplication rules. The name `requestId` represents the **logical request's idempotency key**, not the Web Flow session key.

Example form draft:

```java
package com.example.booking;

import java.io.Serializable;
import java.util.UUID;

public class ReservationDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String workshopId;
    private String email;
    private int seats = 1;

    // Generated on the server; excluded from the form binding field list.
    private final String requestId = UUID.randomUUID().toString();

    public String getWorkshopId() {
        return workshopId;
    }
    public void setWorkshopId(String workshopId) {
        this.workshopId = workshopId;
    }

    public String getEmail() {
        return email;
    }
    public void setEmail(String email) {
        this.email = email;
    }

    public int getSeats() {
        return seats;
    }
    public void setSeats(int seats) {
        this.seats = seats;
    }

    public String getRequestId() {
        return requestId;
    }
}
```

For validation to work, you can add `@NotBlank`, `@Email`, `@Min`, and `@Max` to appropriate fields, and configure Bean Validation/validator for the flow. Choose the `javax.validation` or `jakarta.validation` namespace according to the framework generation in use.

The `ReservationOutcome` contract has three values:

- `CONFIRMED`: the request has been recorded, or was recorded **previously with the same requestId** and the service verified the result.
- `SOLD_OUT`: the request was processed, but the seat availability condition was not met.
- `ALREADY_REGISTERED`: the rule forbids one person from registering twice with **two distinct logical requests**.

Do not return `ALREADY_REGISTERED` simply because the **same** `requestId` was retried after an HTTP timeout. Retrying the same request should be able to return the `CONFIRMED` result of the original transaction.

In systems needing more information than an enum, you can use a result type containing `status`, reason code, remaining seats, or guidance details. Pass only safe and necessary information to the view; do not expose SQL errors, sensitive internal IDs, or stack traces.

## 6. Convert Business Outcomes to Events; Classify Technical Errors in the Action

Example of an action using the service contract properly:

```java
package com.example.booking;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.stereotype.Component;
import org.springframework.webflow.execution.Event;

@Component("reservationAction")
public class ReservationAction {
    private static final Logger log =
        LoggerFactory.getLogger(ReservationAction.class);

    private final ReservationService reservationService;

    public ReservationAction(ReservationService reservationService) {
        this.reservationService = reservationService;
    }

    public Event submit(ReservationDraft draft) {
        try {
            ReservationOutcome outcome =
                reservationService.reserveOnce(
                    draft.getRequestId(),
                    draft.getWorkshopId(),
                    draft.getEmail(),
                    draft.getSeats()
                );

            switch (outcome) {
                case CONFIRMED:
                    return new Event(this, "success");
                case SOLD_OUT:
                    return new Event(this, "soldOut");
                case ALREADY_REGISTERED:
                    return new Event(this, "alreadyRegistered");
                default:
                    throw new IllegalStateException(
                        "Unsupported reservation outcome: " + outcome
                    );
            }
        } catch (TransientDataAccessException ex) {
            // Only convert error types already classified in the policy.
            log.warn("Temporary booking failure for requestId={}",
                     draft.getRequestId(), ex);
            return new Event(this, "retryableFailure");
        }
    }
}
```

**Prerequisite:** the example assumes `ReservationService.reserveOnce` is implemented with proper transactions and idempotency, and the application accepts `TransientDataAccessException` as an issue group allowed to reach the recovery screen. Some timeout errors have an indeterminate commit outcome; the recovery screen must account for that possibility and not promise that the transaction definitely was not saved.

The action intentionally **does not** catch `Exception` or `RuntimeException` generically. If there is a bug, bean configuration error, `NullPointerException`, or unrecognized data integrity error, the system needs to log it and follow the general exception-handling mechanism. Turning every exception into `soldOut` or `retryableFailure` masks bugs and can cause users to resubmit transactions unsafely.

You can choose an alternative model: the service throws a clearly typed business exception, such as `WorkshopSoldOutException`, and the action catches it to return `soldOut`. However, when that case is a **frequent expected outcome**, an enum/typed result keeps the API readable and avoids using exceptions for routine control flow. Whichever approach you choose, the classification rules must stay consistent between service and flow.

### Do Not Infer Business Meaning from Every Database Error

A `DataIntegrityViolationException` might be a unique key violation matching the "already registered" rule, but it could also be a missing foreign key, corrupted data, or a bad migration. Only map to `ALREADY_REGISTERED` when the service knows **exactly which constraint** was violated and has verified its business meaning. A blanket catch on all constraint errors is not safe enough.

## 7. An Unhandled Exception Is Not Equivalent to an `error` Event

A common misconception when writing Spring Web Flow:

> "If an action-state throws an exception, the engine automatically emits an `error` event and takes the `on="error"` transition."

This understanding is incorrect unless the application has configured corresponding behavior. In Web Flow, transitions from an action-state are normally chosen from the **event** returned by the action. An unhandled exception can cause the flow execution to fail, handled by Web Flow's exception mechanism or the Spring MVC/web container layer depending on configuration.

Two paths must be separated:

```mermaid
flowchart TD
    A["action-state: submitReservation"] --> B["Call ReservationService"]
    B --> C{"Normal result?"}
    C -->|Yes| D["ReservationOutcome"]
    D --> E["Action creates Event"]
    E --> F["Flow transitions by event"]
    C -->|No| G{"Error classified with policy?"}
    G -->|Yes, safe retry| H["Action creates retryableFailure"]
    H --> F
    G -->|No| I["Exception propagates"]
    I --> J["Flow/application exception handling"]
```

For unexpected errors, solutions may include `FlowExecutionExceptionHandler` or a global error-handling mechanism, depending on the project's version and registration style. Avoid adding an XML snippet that "catches all exceptions" without verifying the library contract and the application's security policy.

**Operational principle:** technical error pages should use neutral messaging (for example, "We could not confirm the result yet; please check the status or try again as instructed"). Internal logs retain the exception and correlation ID; the user-facing page does not display stack traces, JDBC URLs, table names, or sensitive details.

## 8. Transient Errors, Permanent Errors, and Indeterminate Write Outcomes

Even within the technical group, you should not put every error under the same retry policy.

| Technical Error Group | Examples | Appropriate Handling |
| --- | --- | --- |
| Transient and retryable | Brief connection drop, recognized deadlock | Controlled retry, capped attempts, with idempotency |
| Unrecoverable by immediate retry | Misconfigured bean, invalid SQL schema, serialization bug | Log and report system error; requires code/config fix |
| Indeterminate write outcome | Timeout after sending commit or calling payment service | Query request status first; retry using **same key** if guaranteed |
| Authentication or authorization error | Expired token, insufficient user permissions | Separate auth/authz flow; do not repeat write operation |
| Flow execution expired | Execution key evicted from repository | Guide user to restart or safely recover draft |

### Why Does a Timeout Not Mean "Failure"?

Consider the sequence of events:

1. Client clicks **Confirm**.
2. Service writes the reservation to the database.
3. Transaction commits successfully.
4. Connection to the client drops before the server sends the response.

The client receives a timeout, yet the record **already exists**. If the user clicks again and the system generates a new requestId, two transactions could appear. Therefore:

- `requestId` must be generated on the server before confirmation and kept stable throughout the flow run.
- The service checks for an existing result by `requestId` before creating a record.
- The database has a unique constraint or equivalent idempotency mechanism.
- On retry, the service reuses the **same requestId**.
- If a result already exists, the service returns the previous outcome.
- If the status cannot be determined, the UI must describe the state as **unconfirmed**, not claim "not created."

An appropriate `technicalRetry` screen might display: "We could not confirm your registration result yet. You can check the status or try again." Real systems should prioritize **querying the current status** before allowing a write command to be re-sent.

### Avoid Infinite Loops

Infinite automatic retries inside a flow are dangerous: they put load on a failing service and trap the user in a loop. You can cap retry attempts, apply backoff in an appropriate service/client layer, and then transition to instructions for checking status or contacting support. Do not use long HTTP-thread-blocking sleeps to simulate backoff.

## 9. Scope and Session: Keep the Right Data Without Keeping Wrong Errors

A flow execution holds information that needs to span multiple states. Scope decisions directly affect recoverability:

| Data | Where to Manage | Reason |
| --- | --- | --- |
| `reservationDraft` | `flowScope` | Preserves form data when the user reviews, edits, or retries |
| `requestId` | Inside the server-managed draft and persisted when needed | Preserves logical request identity across attempts |
| Binding/validation errors | Current view's message context | Shows errors next to fields without turning into a flow-wide error |
| `soldOut` business reason | Meaningful outcome or view model | Provides guidance to change selection |
| Correlation ID | Operational context, logs/traces | Links requests and errors without exposing sensitive data |
| Committed registration record | Database | Persists beyond the flow lifecycle |

In XML, declaring `<var name="reservationDraft" .../>` makes a draft available at flow scope. If the user returns from `soldOut` to `enterDetails`, the other fields do not need to be re-entered. When moving to `technicalRetry`, the same draft and `requestId` are used for the retry branch.

**Do not** store the draft in a fixed session attribute shared across all executions, because two tabs can overwrite each other. Nor should you treat flow scope as durable storage: an execution can expire or be evicted from the repository.

If a user leaves the flow for a long time and returns, the application may need a database-backed draft and a dedicated recovery process. When starting a new flow from a draft, you must re-check access permissions, validation, and business conditions; do not rely on an old event key to perform a write command.

### Ending the Flow When the Write Status Is Unknown

If the system allows `cancel` from the `technicalRetry` screen, "cancel" here should only be understood as **stopping interaction with the flow**. When the commit outcome is indeterminate, you must not claim that the transaction was definitely cancelled. If the business requires reversing a committed transaction, that is a separate compensating operation with proper authentication and valid conditions.

## 10. Design Actionable Error Interfaces

Messaging needs to match what is actually known.

| State | Suggested Message | Action |
| --- | --- | --- |
| `enterDetails` with invalid form | "Email format is invalid." | Fix field and resubmit |
| `soldOut` | "This time slot/workshop does not have enough seats remaining." | Choose another option |
| `alreadyRegistered` | "These details were already registered in a previous request." | Review or use another request per rules |
| `technicalRetry` | "Could not confirm the result yet due to a system interruption." | Check status, safely retry |
| Unrecoverable technical error | "Unable to complete the operation right now." | Use support/restart path as appropriate |
| Flow expired | "Your session has expired." | Start a new flow or open saved draft |

The view does not decide business conclusions from an exception string. The reason is supplied through a safe outcome or a server-controlled view model.

A view-state form submits events to the flow execution URL provided by Web Flow. For example, buttons can use names `_eventId_changeSelection`, `_eventId_retry`, `_eventId_cancel` matching the transitions. Buttons submitting write commands must use POST and CSRF protection per Spring Security configuration. Do not perform the reservation while rendering a view, because refreshing the page could cause unintended side effects.

If the same error recurs repeatedly, the UI can provide a support reference code. This code should only be a correlation ID that reveals no private data; logs must have access controls and an appropriate retention policy.

## 11. Observe and Analyze Errors Without Skewing Metrics

If the system counts every `soldOut` as an HTTP 500 or technical incident, operational dashboards will report false alarms. Conversely, if every timeout routes to the `soldOut` view, the operations team will miss real outages.

Metrics can be separated:

- `booking_business_rejected_total{reason="sold_out"}`: user validly rejected.
- `booking_business_rejected_total{reason="already_registered"}`: duplicate per business rules.
- `booking_technical_failure_total{type="transient_data_access"}`: classified technical error.
- `booking_retry_total{outcome="confirmed"}`: retry attempt that subsequently confirmed success.
- `booking_unhandled_exception_total`: unexpected error needing investigation.

Metric names are application examples, not default metrics emitted by Spring Web Flow. Avoid high-cardinality labels like email, fullName, requestId, or exception message; these leak information and overload the metrics system.

Technical error logs should include requestId/correlation ID, current state, previous event, exception type, and handling outcome. Do not log the entire form if it contains personal data. For business rejections, log at an appropriate level for product analytics; there is no need to generate a stack trace for every sold-out event.

## 12. Tests Must Prove All Three Behavioral Groups

Each failure group needs independent tests. A test that only asserts navigation to an "error page" is not enough.

| Scenario | Input/Service Outcome | Flow Expectation | Data Persistence Expectation |
| --- | --- | --- | --- |
| Form missing email | `next` with blank email | Stay at `enterDetails`, show validation error | `reserveOnce` not called |
| Valid form | `next` | Move to `review` | `reserveOnce` not yet called |
| Sold out | `reserveOnce` returns `SOLD_OUT` | Move to `soldOut` | No registration created |
| Already registered by another request | Returns `ALREADY_REGISTERED` | Move to `alreadyRegistered` | No extra registration created |
| Confirmed success | Returns `CONFIRMED` | Move to `completed` | Exactly one result created/restored |
| Transient DB error | Throws `TransientDataAccessException` | Move to `technicalRetry` | Not permitted to conclude write status |
| Retry same request | Repeat `retry` event | Reach appropriate outcome | Same `requestId`, no duplicate write |
| Unexpected exception | Throws `NullPointerException` from code | Follow error handler, do not fake `soldOut` | Do not mask error with business outcome |
| Cancel while form invalid | `cancel` | `cancelled` | Service not called |
| Change selection | `soldOut` emits `changeSelection` | Return to `enterDetails`, preserve draft | Nothing saved yet |
| Execution expired | Event with stale execution key | Safe expiration handling | No new transaction created |

Pseudocode example describing the assertions:

```text
startFlow("booking")
  -> currentState == "enterDetails"

submitForm(workshopId="WS-01", email="an@example.com", seats=2)
signal("next")
  -> currentState == "review"
  -> reserveOnce.calls == 0

mockServiceOutcome(SOLD_OUT)
signal("confirm")
  -> currentState == "soldOut"
  -> bookingRecord.created == false

signal("changeSelection")
  -> currentState == "enterDetails"
  -> draft.workshopId == "WS-01"
  -> draft.requestId == originalRequestId

// Another scenario: fresh journey
mockServiceThrows(TransientDataAccessException)
signal("confirm")
  -> currentState == "technicalRetry"

mockServiceOutcome(CONFIRMED)
signal("retry")
  -> currentState == "completed"
  -> requestId == originalRequestId
  -> bookingRecord.countFor(requestId) == 1
```

This is pseudocode to define test criteria, not directly runnable APIs. When implementing, you can use Spring Web Flow's flow testing support, mock the service at the action layer, and assert flow scope/state. **Idempotency and transactions must have separate integration tests** against real database constraints or an equivalent environment: state tests alone do not prove race conditions are prevented.

In particular, test the scenario where **commit succeeds and then the response is lost**. When re-run with the same key, the service must return the existing result; if two records are still created, correct flow logic alone cannot save data consistency.

## 13. Mistakes to Avoid

### Turning Every Negative Outcome into an Exception

For example, a service executes `throw new RuntimeException("sold out")` and the action catches `RuntimeException` to emit an `error` event. This approach makes programming bugs, database failures, and sold-out conditions indistinguishable. Use a dedicated result type or business exception and catch only the exact cases to be handled.

### Catching Every Exception and Showing "Please Try Again"

Not every error recovers on retry. Configuration errors, malformed SQL, or invalid states will repeat forever. Classify errors, log necessary details, and set recovery limits.

### Assuming Having an `on="error"` Transition Catches Exceptions

Transitions receive **events**; exceptions propagate out to the engine via a different mechanism. If you want a `retryableFailure` event, the action must produce that event after classifying the case, or a dedicated handler must be properly configured.

### Generating a New requestId on Retry

This turns one logical request into two distinct transactions. Preserve the idempotency key; the service is responsible for recording and returning the result from the prior attempt.

### Showing "Failed" When the Outcome Is Unknown

A timeout occurring after commit is a classic example. Use an "unconfirmed" message and provide the ability to look up the status.

### Using a Shared Session Attribute as the Data Source

Two tabs can overwrite each other and carry over stale errors/messages. Use `flowScope` for the execution's draft, and persist data to a database when long-term recovery is required.

### Allowing Technical Errors to Bypass Permission Checks

A failed initial query is no reason to skip authorization checks on retry. Every write service call must continue to enforce authentication, authorization, business conditions, and appropriate transactions.

## 14. Practice Exercise: Add Business Rejections and Technical Errors to a Rescheduling Flow

Build an **appointment rescheduling** flow with the following requirements:

1. The user selects a new time slot, reviews, and confirms.
2. If the new slot just filled up, the service returns `SLOT_UNAVAILABLE`; the flow displays a business state allowing re-selection.
3. If the appointment is not eligible for rescheduling, the service rejects it with a clear outcome or an appropriate authorization mechanism.
4. If the database times out, the action creates a retry event only when the error is classified and the persistence layer has duplicate-write protection.
5. If an unrecognized exception occurs, the system follows the exception handler instead of assuming the slot is full.
6. The draft and request key are preserved when going back to edit or retrying.
7. If the response is lost after commit, retrying with the same key must return the first attempt's result.

Expected outputs include a Mermaid diagram, event/transition table, minimal flow XML, service interface with business outcomes, action converting outcomes to events, and a test suite covering the branches above.

When self-evaluating, answer: **(a)** is invalid data handled in validation or the service; **(b)** does the system already know the business conclusion or not; **(c)** which exceptions qualify to become recovery events; **(d)** could a retry create duplicate side effects; **(e)** if the flow expired, how is the transaction verified; **(f)** does the user see messages matching the system's level of certainty?

When business failures are clearly distinguished from technical errors, Spring Web Flow's state/event/transition model accurately reflects what the system actually knows. Users receive appropriate next steps, services maintain transactional integrity, and development teams gain clear signals for testing, monitoring, and incident recovery.
