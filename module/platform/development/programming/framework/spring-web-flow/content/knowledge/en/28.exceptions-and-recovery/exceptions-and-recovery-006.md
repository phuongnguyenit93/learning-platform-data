# `FlowExecutionExceptionHandler` and Consistent Post-Handling State

In a multi-step flow, an action may call a service to book an appointment, deduct inventory, record an order, or submit a payment request. If the service throws an exception, the application must answer two questions at once: **where will the user be routed next**, and **are the business data and current flow state still consistent**?

Spring Web Flow (SWF) provides **`FlowExecutionExceptionHandler`** to handle certain exceptions arising while a flow is running. The handler can route the execution to an appropriate recovery state. However, the handler does not automatically roll back database transactions, reverse a completed external transaction, or ensure that every change in flow scope reverts to its prior state. Recovery design must combine flow transitions, service transactions, idempotency, and execution state storage.

This lesson belongs to the **Exceptions and Recovery** chapter of the **SPRING_WEB_FLOW** module. The module helps model web journeys using states, events, transitions, and subflows, while practicing form binding, validation, scope/session handling, Spring MVC integration, and testing. We will use an appointment booking flow to distinguish business errors from flow execution errors, configure handlers, choose safe target states, and verify state consistency after an exception is handled.

> API examples focus on Spring Web Flow 2.5.x. Package names, schemas, and servlet integration must be verified against your project's specific version. This lesson does not assume every Spring Boot application auto-configures `FlowExecutor` or exception handlers.

## 1. The Recovery Problem: Routing Correctly Is Not Enough

Suppose a booking flow has these states:

~~~text
details → review → reserve → confirmation
                         ├→ chooseAnotherSlot
                         └→ technicalError
~~~

The user selects a time slot and clicks confirm. The service checks availability and writes the booking. Meanwhile, any of the following can happen:

- Someone else just booked the slot first.
- The database loses connection.
- The transaction rolls back.
- The transaction committed, but the response was lost.
- The flow execution repository fails to save the new snapshot.
- The target view fails to render.
- The execution key expired before the next request reached the server.

A naive approach catches every exception and routes to an error screen. Yet if the exception happens **after the database committed**, a user who sees an error and clicks retry could create a second booking. Conversely, if the flow transitions to `confirmation` while the transaction did not commit, the UI claims success even though no data was persisted.

Therefore, recovery must guarantee at least four things:

1. **Valid flow control:** the execution has a clear current state or terminates along a defined branch.
2. **Accurate business data:** the transaction commits or rolls back according to policy.
3. **No duplicate side effects:** repeated requests can be recognized and return the appropriate prior result.
4. **Honest messaging:** the user knows whether to edit data, retry, check status, or contact support.

~~~mermaid
flowchart TD
    A["Action in flow calls service"] --> B{"Outcome"}
    B -->|"Success"| C["Outcome success"]
    B -->|"Predictable business error"| D["Dedicated event outcome"]
    B -->|"Mapped flow error"| E["FlowExecutionExceptionHandler"]
    B -->|"Unhandled error"| F["FlowHandler / Spring MVC"]
    C --> G["Success state"]
    D --> H["Edit data or re-select state"]
    E --> I["Declared recovery state"]
    F --> J["HTTP error / generic error page"]
    G --> K["Reconcile DB, execution, and side effects"]
    H --> K
    I --> K
~~~

**Flow state and business state are related yet independent.** Transitioning to an error state does not prove the transaction rolled back; a database rollback does not automatically rewind the flow to its prior state.

## 2. Classify Errors Before Choosing a Handler

Not every error should be handled by `FlowExecutionExceptionHandler`. Classify by origin and recoverability:

| Category | Example | Usually Appropriate Handling |
|---|---|---|
| Input validation | Invalid email, invalid date | Keep at `view-state`, display field error |
| Predictable business outcome | Sold out, expired promo code | Action returns dedicated event to reach business state |
| Concurrency conflict | Optimistic lock, slot just booked | Reload data, let user review and decide again |
| In-flow exception | Action throws error, no matching transition, mapping error | Handler if a safe recovery branch exists |
| Transient infrastructure | Timeout, external service briefly down | Bounded retry or controlled retry page |
| Programming/config bug | `NullPointerException`, bad expression, broken XML logic | Log, report system error; do not mask with infinite retries |
| Security | `AccessDeniedException`, CSRF failure | Let Spring Security enforce policy |
| Execution no longer exists | Expired key, execution ended | Handle at HTTP/`FlowHandler` layer; recover durable draft if available |

### 2.1. Validation Is Not an Exception Handler

If the user enters a negative quantity or leaves email blank, that is a predictable data error. Use binder and validation to keep the user on the right `view-state`, attach messages to fields, and allow edits. Do not throw a `FlowExecutionException` merely to route routine input errors.

### 2.2. Business Exceptions Can Become Events

If "no time slots available" is an expected business outcome, the action can catch the specific exception and return an event such as **`slotUnavailable`**. The flow defines a transition to a re-selection state. This is usually clearer than a broad exception handler.

### 2.3. `FlowExecutionException` Represents Runtime Flow Errors

**`FlowExecutionException`** is the base class for exceptions occurring during flow runtime. Some subclasses in SWF 2.5.x include:

- **ActionExecutionException:** error while executing an action.
- **EnterStateVetoException:** entry into a state was vetoed.
- **FlowAttributeMappingException:** flow input/output mapping error.
- **NoMatchingTransitionException:** event found no matching transition.
- **ViewRenderingException:** error while rendering a view.

These errors occur at different phases. Do not map all of them to the same "try again" state without inspecting the cause. For instance, mapping or configuration bugs require software fixes; retrying the request will not make them disappear.

## 3. What Does `FlowExecutionExceptionHandler` Do?

**`FlowExecutionExceptionHandler`** is a strategy for handling exceptions occurring inside an **active flow execution**. The interface resides in package:

~~~java
org.springframework.webflow.engine.FlowExecutionExceptionHandler
~~~

Its primary contract has two methods:

~~~java
public interface FlowExecutionExceptionHandler {

    boolean canHandle(FlowExecutionException exception);

    void handle(
        FlowExecutionException exception,
        RequestControlContext context
    );
}
~~~

Meaning:

- **canHandle(exception):** the handler determines whether it accepts handling this exception.
- **handle(exception, context):** handles the exception in the current request using the execution control context.
- When handling, the handler is expected to **execute a transition** via `RequestControlContext`; returning without putting the flow into a valid state can leave the execution unusable on subsequent requests.

A handler acts like a special exception-triggered transition. It holds control over the flow, making it more complex than an action that simply returns an outcome.

### 3.1. A Handler Is Not a Replacement for Transactions

`FlowExecutionExceptionHandler` is not responsible for automatically:

- Rolling back a service transaction.
- Deleting a committed database record.
- Cancelling emails or messages already sent to external systems.
- Restoring every modified field in `flowScope`.
- Turning an expired execution back into a usable live execution.

The handler only decides how an **active flow execution** continues or moves to a recovery branch. Transactions and side effects must be managed in the service/integration layer.

### 3.2. A Handler Is Not a Catch-All for Every `Throwable`

Accept only exception types that the application can handle safely. If a handler accepts too broadly, programming bugs like `NullPointerException` can get routed to a "retry" screen and hide the real root cause.

A helpful rule of thumb:

- Predictable business errors: prefer outcome events from actions.
- Known runtime exceptions with a recovery state: use a handler mapped by specific type.
- Unknown causes or severe infrastructure failures: let them propagate to the general error-handling layer after logging properly.
- Authorization/CSRF errors: preserve security mechanisms; never convert into success outcomes.

## 4. Prefer Actions Returning Events for Normal Business Branches

Spring Web Flow documentation recommends in many cases catching exceptions in the action and returning a **result event** so the flow executes a standard transition. For example, booking failing because the slot just filled is a business result the flow can anticipate.

A POJO action:

~~~java
public class BookingAction {

    private BookingService bookingService;

    public String reserve(
            BookingDraft draft,
            RequestContext context) {

        try {
            BookingReceipt receipt =
                    bookingService.reserve(draft);

            context.getFlowScope().put("receipt", receipt);
            return "success";

        } catch (SlotUnavailableException ex) {
            context.getMessageContext().addMessage(
                new MessageBuilder()
                    .error()
                    .defaultText(
                        "This time slot was just booked. Please select another time."
                    )
                    .build()
            );
            return "slotUnavailable";
        }
    }
}
~~~

Flow XML:

~~~xml
<action-state id="reserve">
    <evaluate expression="bookingAction.reserve(draft, flowRequestContext)"/>

    <transition on="success" to="confirmation"/>
    <transition on="slotUnavailable" to="chooseAnotherSlot"/>
</action-state>
~~~

The example requires **`bookingAction`**, **`bookingService`**, **`BookingDraft`**, and **`BookingReceipt`** beans configured per your project. Method signatures must match expressions and action invocation conventions of your SWF version.

This approach works well because:

- The flow clearly expresses business outcomes via events.
- Target states live inside the flow definition, making them easy to understand and review.
- Validation/messages can be displayed on the next `view-state`.
- No exception handler is needed for routine branches.
- Unexpected exceptions can still propagate to dedicated error-handling mechanisms.

**Never catch every `Exception` and return `success` or a generic event.** If a database outage or programming bug is treated as "no slots left," users get misleading messages and logs become hard to diagnose.

## 5. Configuring `TransitionExecutingFlowExecutionExceptionHandler`

SWF provides **`TransitionExecutingFlowExecutionExceptionHandler`**, a built-in implementation of `FlowExecutionExceptionHandler`. This handler maps specific exception types to target **state IDs**.

The API provides the method:

~~~java
add(
    Class<? extends Throwable> exceptionClass,
    String targetStateId
)
~~~

Java configuration example:

~~~java
@Bean
public FlowExecutionExceptionHandler bookingExceptionHandler() {
    return new TransitionExecutingFlowExecutionExceptionHandler()
        .add(SlotUnavailableException.class, "chooseAnotherSlot")
        .add(BookingConflictException.class, "reviewCurrentBooking");
}
~~~

Here:

- **`SlotUnavailableException`** is mapped to state **`chooseAnotherSlot`**.
- **`BookingConflictException`** is mapped to state **`reviewCurrentBooking`**.
- Target states must exist in the corresponding flow and be able to handle data remaining after the exception.

The built-in handler searches the **cause chain** for matching exception types, so it can recognize business exceptions nested inside a `FlowExecutionException` or other wrapper exceptions. Even so, map only exceptions with clear recovery semantics.

### 5.1. Registering the Handler on a State

The **`exception-handler`** element can be declared as a child element of a state type, referencing the handler bean via the **`bean`** attribute:

~~~xml
<action-state id="reserve">
    <evaluate expression="bookingService.reserve(draft)"/>
    <transition on="success" to="confirmation"/>

    <exception-handler bean="bookingExceptionHandler"/>
</action-state>

<view-state id="chooseAnotherSlot"
            view="booking/choose-another-slot"
            model="draft">
    <transition on="retry" to="review"/>
    <transition on="cancel" to="cancelled"
                bind="false"
                validate="false"/>
</view-state>

<view-state id="reviewCurrentBooking"
            view="booking/review-current"
            model="draft">
    <transition on="refresh" to="review"/>
    <transition on="cancel" to="cancelled"
                bind="false"
                validate="false"/>
</view-state>
~~~

The example attaches the handler to state **`reserve`**. When an exception of a mapped type occurs in this state, the handler transitions the flow to the corresponding state. Check the schema for your SWF version and ensure the bean exists in the application context visible to the flow builder.

### 5.2. Can the Handler Process Unmapped Exceptions?

**`canHandle`** on the built-in implementation answers based on registered exception mappings. If no mapping matches, the handler declines the exception; it continues to any other handlers or propagates to outer handling layers.

Do not add a mapping for **`Exception.class`** just to catch all errors. Overly broad mappings turn system failures into illusory recovery states while the flow or database may sit in an indeterminate condition.

## 6. Exception Data Placed in Flash Scope

When **`TransitionExecutingFlowExecutionExceptionHandler`** handles an exception, it places the flow exception and root cause into flash scope for the target view to use:

| Attribute | Name in Flash Scope | Meaning |
|---|---|---|
| Flow exception | **flowExecutionException** | The `FlowExecutionException` handled by the handler |
| Root cause | **rootCauseException** | Root exception found in the cause chain |

These names match constants in the API:

~~~java
TransitionExecutingFlowExecutionExceptionHandler
    .FLOW_EXECUTION_EXCEPTION_ATTRIBUTE

TransitionExecutingFlowExecutionExceptionHandler
    .ROOT_CAUSE_EXCEPTION_ATTRIBUTE
~~~

Flash scope suits temporary data needed for the next render. It is not the place to store durable error state or long-term audit records.

### 6.1. Do Not Display Raw Exceptions to Users

Views should not directly print **`flashScope.rootCauseException`**. That info can contain internal class names, SQL, endpoints, table names, or sensitive data. Instead:

- Log the exception on the server with a correlation ID.
- Pass safe error codes or message codes to the view.
- Display actionable guidance: retry, pick another time, check status, or contact support.
- Never put stack traces in HTML.
- Never include cookies, execution keys, or tokens in messages.

If you need to display an error category, map to application-defined error codes rather than printing raw exception messages.

### 6.2. Flash Scope Does Not Replace Audit Records

If you need to track why a booking attempt failed, write an audit/diagnostic event per application policy. Flash scope is short-lived and disappears after redirect or execution completion; it is insufficient for reconciliation.

## 7. Custom `FlowExecutionExceptionHandler` and Invalid-State Risks

You can write a custom class implementing `FlowExecutionExceptionHandler` when built-in mappings fall short. However, this is an extension point requiring care.

Contract:

~~~java
public boolean canHandle(FlowExecutionException exception) {
    // Accept only exceptions that can be safely recovered.
}

public void handle(
        FlowExecutionException exception,
        RequestControlContext context) {
    // Execute a valid transition in the execution context.
}
~~~

Inside **`handle`**, the implementation is expected to invoke transition execution via **`RequestControlContext`**. Do not merely log, set a variable, and return. If the handler finishes without leaving the flow in a valid current state, the execution may be unusable on the next request.

### 7.1. When an Exception Occurs During Flow Startup

This is a special case. If an exception arises while starting a flow session and is routed to an exception handler, the handler must ensure the flow returns to a consistent state. The API docs explicitly note: in this situation, the handler needs to transition the flow to its **start state**. Returning without establishing a current state can render the execution unusable.

This is another reason to prefer the built-in **`TransitionExecutingFlowExecutionExceptionHandler`** when all you need is mapping exceptions to states. Custom handlers must be tested for startup exceptions, state-entry exceptions, and event-processing exceptions.

### 7.2. Never Mutate State Internally Without a Transition

A handler must never:

- Assign current state via reflection.
- Delete the flow session from the repository and pretend the request recovered.
- Point the execution to a nonexistent state.
- Leave the execution with no current state.
- Mark a flow completed when business work is unfinished.

Use SWF-supported transition mechanisms and ensure target states are defined in the flow.

## 8. When Should Exceptions Propagate Outside the Flow?

Not every exception has a recovery state inside the flow. Examples:

- Broken XML flow definition or unparseable expressions.
- Missing view template or severe rendering failure.
- Nonexistent flow ID.
- Expired execution key or repository failure to restore execution.
- Request lost its session or lacks data required to resume.
- Programming bug that cannot be handled safely inside the flow.

These cases may require **`FlowHandler.handleException`** or **`Spring MVC HandlerExceptionResolver`**.

Distinguish the layers:

| Component | Scope | When to Use |
|---|---|---|
| `FlowExecutionExceptionHandler` | Inside an active flow execution | An exception occurs and the flow still has enough context to transition states |
| `FlowHandler.handleException` | HTTP/Spring MVC integration for unhandled `FlowException` | Need to select a response or error page when the flow handler receives an exception |
| Spring MVC `HandlerExceptionResolver` | MVC layer | Handle exceptions thrown out of the flow adapter/handler |
| Servlet container error handling | Web server layer | Errors unhandled by the layers above |

### 8.1. `FlowHandler.handleException`

The **`FlowHandler`** interface has the method:

~~~java
String handleException(
    FlowException exception,
    HttpServletRequest request,
    HttpServletResponse response
);
~~~

This method handles a `FlowException` not handled inside Web Flow execution. A custom handler can return an error page location or return null so the calling layer proceeds with default handling.

**`AbstractFlowHandler`** is a convenient base class when customizing behavior for a specific flow. For example, an application can redirect to a page explaining that the execution expired or showing a support reference code.

### 8.2. An Expired Execution Is Not an Exception Inside a Live Flow

When an execution key expires or an execution has already ended, SWF may be unable to restore the flow execution. Without an active execution context, **`FlowExecutionExceptionHandler` cannot transition a lost execution**.

In Spring Web Flow 2.5.x, **`FlowHandlerAdapter`**'s default behavior may attempt to start a new execution upon encountering **`NoSuchFlowExecutionException`** for an ended/expired execution; other exceptions are typically rethrown to Spring MVC's `ExceptionResolver` if `FlowHandler` does not handle them. This behavior does not automatically restore old `flowScope` data. If the application needs to resume a draft, it must persist the draft durably and initialize a new execution from an authorization-checked draft ID.

## 9. Flow State and Database Transactions Must Stay Consistent

This is the most critical part when handling exceptions in an action with side effects.

Suppose the action calls a service:

~~~java
BookingReceipt receipt = bookingService.reserve(draft);
context.getFlowScope().put("receipt", receipt);
~~~

The service may write to the database inside a transaction, while SWF saves execution/snapshots via **`FlowExecutionRepository`**. These two mechanisms do not automatically participate in the same transaction.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as FlowExecutor
    participant S as BookingService
    participant DB as Database
    participant R as FlowExecutionRepository

    B->>F: POST confirm event
    F->>S: reserve(draft)
    S->>DB: INSERT booking
    DB-->>S: COMMIT
    S-->>F: receipt
    F->>R: Save new execution snapshot
    R--xF: Snapshot save error
    F-->>B: Request failed / incomplete response
    Note over B,R: Database has booking, browser may still hold old URL
~~~

If the database commits successfully yet the execution snapshot fails to save, the user may resubmit using the old key. If the service does not recognize repeated requests, the system could create a second booking.

The opposite situation must also be avoided: the flow reaches `confirmation` even though the business transaction did not commit or rolled back. The UI would then falsely report success.

### 9.1. Flow Scope Is Not a Transaction

**`flowScope`** holds data across a flow execution. It helps share a draft across states, but it does not automatically:

- Commit/roll back the database.
- Lock business records.
- Prevent duplicate requests.
- Synchronize with a message broker.
- Guarantee the execution snapshot saves in the same transaction as the service.

Deleting a variable in `flowScope` must never be mistaken for rolling back business work.

### 9.2. Transactions Belong in the Business Service

A database write operation should be wrapped in a service-layer transaction:

~~~java
@Service
public class BookingService {

    @Transactional
    public BookingReceipt reserve(BookingDraft draft) {
        // Check slot, write booking, and return receipt.
        // All database operations belong to one transaction.
        return persistReservation(draft);
    }
}
~~~

If the write fails with an unchecked exception, Spring's default transaction behavior rolls back. For checked exceptions, it does not roll back by default; you must declare appropriate rollback rules, such as **`rollbackFor`** on `@Transactional` or equivalent configuration.

### 9.3. Be Careful When Catching Exceptions Inside a Transaction

Look at this example:

~~~java
@Transactional
public BookingResult reserve(BookingDraft draft) {
    try {
        writeReservation(draft);
        return BookingResult.success();
    } catch (InventoryConflictException ex) {
        return BookingResult.conflict();
    }
}
~~~

If an exception is caught inside a transactional method and the method returns normally, the transaction interceptor may never see the exception to mark rollback. If data modifications happened earlier in the method, the transaction could commit unintentionally.

Safe options:

1. Let the exception exit the transactional method and catch it in the action outside the proxy.
2. Declare rollback rules for the appropriate exception type.
3. If it is a normal business result, check conditions before writing and return an explicit result type.
4. Use `setRollbackOnly` only when genuinely marking the current transaction for rollback and you understand the consequences.

Never catch all exceptions and return a "failure" object without determining whether the transaction should commit or roll back.

### 9.4. Checked and Unchecked Exceptions

Under Spring transaction management defaults:

- `RuntimeException` and `Error` trigger transaction rollback.
- Checked exceptions do not roll back automatically without a rollback rule.
- Use `rollbackFor`/`noRollbackFor` to customize.

Example:

~~~java
@Transactional(rollbackFor = ExternalReservationException.class)
public BookingReceipt reserve(BookingDraft draft)
        throws ExternalReservationException {
    // ...
}
~~~

Choose rules based on business semantics and data state. Never convert every exception into a `RuntimeException` solely to force rollback without classifying the error type and how the flow recovers.

## 10. Design Safe Recovery States

The target state must reflect **what the user can do next** and **how certain the business outcome is**.

| Recovery State | Use When | Appropriate Action |
|---|---|---|
| `chooseAnotherSlot` | Slot is unavailable and transaction created no booking | Choose another time |
| `reviewCurrentBooking` | Data conflicted or changed | Reload server data and reconfirm |
| `retryOperation` | Transient error and operation confirmed not committed | Bounded retry |
| `checkOperationStatus` | Unknown whether prior request committed | Look up by idempotency key |
| `technicalError` | Unrecoverable in-flow error | Display message and support code |
| `cancelled` | User explicitly cancelled | End flow, release resources as needed |

### 10.1. Retrying Is Not Always Safe

Allow automatic or manual retries only when the service can verify the previous request **produced no side effects**, or when the operation is protected by idempotency.

Do not automatically retry:

- Sending emails without duplicate-send protection.
- Charging a payment card when unsure if the previous request succeeded.
- Creating a new booking if the prior request might have committed.
- Calling external APIs with side effects without an idempotency key.

When the outcome cannot be determined, the appropriate state is usually **`checkOperationStatus`** to look up status before re-sending a command.

### 10.2. Error States Must Render Reliably

If an exception occurred while rendering a view, do not map to a view using the same broken template or failing bean. Recovery states should be minimal with few dependencies, capable of showing a general message and support reference code.

Never let an error state immediately re-invoke the failing service inside `on-entry`; that can create an exception-handler loop.

### 10.3. Keep Only Necessary Data

If an exception handler places exception details into flash scope, the target view should extract a message code or sanitized info. The draft stays in scope as designed, but never store full stack traces, sensitive entities, or service objects inside flow scope.

## 11. Idempotency Protects Against Resubmitted Requests

**Idempotency** enables the same business request to be re-sent without creating extra side effects. For a booking flow, a unique request ID can be generated on the server when the user initiates confirmation.

~~~java
public class BookingDraft {
    private UUID draftId;
    private UUID idempotencyKey;
    // Other booking fields.
}
~~~

The service can store the idempotency key alongside the result:

~~~java
@Transactional
public BookingReceipt reserve(BookingDraft draft) {
    return repository.findByIdempotencyKey(draft.getIdempotencyKey())
        .orElseGet(() -> createAndStoreReservation(draft));
}
~~~

This is illustrative pseudocode. Real implementations must guarantee **atomicity** via a unique constraint or proper locking; if two concurrent requests both fail to find the key, they must not create two bookings.

Rules:

- Key is created and managed on the server; do not use SWF's execution key as a substitute.
- Key must be scoped to the appropriate user/tenant and business operation.
- Same key and same valid payload return the previously recorded result.
- Same key with a different payload must be rejected or handled per explicit policy.
- Retain idempotency records for a duration matching retry and reconciliation windows.

### 11.1. Check Status Before Retrying

If the browser re-sends POST after a timeout, the action should not blindly invoke create again. The service looks up by idempotency key:

~~~mermaid
flowchart TD
    A["Receive reserve request"] --> B{"Idempotency record exists?"}
    B -->|"Yes, succeeded"| C["Return saved receipt"]
    B -->|"Yes, processing"| D["Return pending status"]
    B -->|"Yes, final failure"| E["Return failure outcome"]
    B -->|"Not yet"| F["Execute transaction"]
    F --> G{"Commit succeeded?"}
    G -->|"Yes"| H["Save/read receipt"]
    G -->|"No"| I["Roll back and record appropriate result"]
~~~

When `FlowExecutionRepository` fails after the service committed, the next request can use the same key to retrieve the receipt. The flow can proceed to `confirmation` without creating a new record.

## 12. External Side Effects and the Outbox Pattern

Database transactions cannot automatically roll back an already sent email or a message already accepted by a broker. If an action performs both:

1. Save booking to the database.
2. Send confirmation email.
3. Then flow execution snapshot saving fails.

A retry could send a second email.

The **transactional outbox** pattern closes the gap between writing data and publishing messages:

- In the same transaction, write the booking and an outbox record.
- A separate worker reads the outbox and dispatches the message.
- After sending, the worker marks the record processed.
- Consumers or workers need idempotency to tolerate redelivery.
- The flow displays confirmation solely based on the persisted booking.

This is a durable side-effect architecture, not an automatic feature of `FlowExecutionExceptionHandler`. Flow handlers only route execution; the outbox/worker handles reliable business event delivery.

### 12.1. Compensation When Rollback Is Impossible

With external systems, a **compensating action** is sometimes needed instead of a true rollback. For instance, if a partner system reserved a spot but internal persistence failed, the application may call an API to release the spot.

Compensation can also fail or be sent twice, so it requires:

- Recording step-by-step state.
- A stable operation ID.
- Bounded retries with backoff.
- Clear audit trail.
- A recovery state for manual staff intervention if needed.

Never put all compensation inside an exception handler and assume it always succeeds.

## 13. Complete Example: Exception Handling During Reservation

Scenario:

- User selects date and time slot.
- Flow calls the reservation service.
- Slot conflict is a recoverable business error.
- Database timeout is an infrastructure error to log and route safely.
- Repeated requests must use an idempotency key.

Illustrative flow XML:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft"
         class="com.example.booking.BookingDraft"/>

    <view-state id="details"
                view="booking/details"
                model="draft">
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"
                    bind="false"
                    validate="false"/>
    </view-state>

    <view-state id="review"
                view="booking/review"
                model="draft">
        <transition on="back" to="details"
                    bind="false"
                    validate="false"/>
        <transition on="confirm" to="reserve"/>
    </view-state>

    <action-state id="reserve">
        <evaluate expression="bookingAction.reserve(draft, flowRequestContext)"/>

        <transition on="success" to="confirmation"/>
        <transition on="slotUnavailable" to="chooseAnotherSlot"/>

        <exception-handler bean="bookingExceptionHandler"/>
    </action-state>

    <view-state id="chooseAnotherSlot"
                view="booking/choose-another-slot"
                model="draft">
        <transition on="retry" to="review"/>
        <transition on="cancel" to="cancelled"
                    bind="false"
                    validate="false"/>
    </view-state>

    <view-state id="checkOperationStatus"
                view="booking/check-operation-status"
                model="draft">
        <transition on="refresh" to="reserve"/>
        <transition on="cancel" to="cancelled"
                    bind="false"
                    validate="false"/>
    </view-state>

    <view-state id="technicalError"
                view="booking/technical-error">
        <transition on="finish" to="cancelled"
                    bind="false"
                    validate="false"/>
    </view-state>

    <view-state id="confirmation"
                view="booking/confirmation">
        <transition on="finish" to="completed"
                    bind="false"
                    validate="false"/>
    </view-state>

    <end-state id="completed"/>
    <end-state id="cancelled"/>
</flow>
~~~

Java configuration for the handler:

~~~java
@Bean
public FlowExecutionExceptionHandler bookingExceptionHandler() {
    return new TransitionExecutingFlowExecutionExceptionHandler()
        .add(BookingConflictException.class, "chooseAnotherSlot")
        .add(UnknownBookingOutcomeException.class, "checkOperationStatus");
}
~~~

In this example, **`BookingConflictException`** maps to the state for picking another slot. **`UnknownBookingOutcomeException`** maps to the operation-status lookup state. Do not map all **`DataAccessException`** or **`Exception`** instances to retry; identify which error classes are truly recoverable.

If the action catches **`SlotUnavailableException`** and returns event **`slotUnavailable`**, the `action-state` transition takes the flow to `chooseAnotherSlot` without needing the handler. The handler serves exceptions with explicit mappings.

**Note on consistency:** the service must commit the booking before the action places the receipt in flow scope and returns `success`. If the service commits but the execution repository fails to save, the idempotency key allows the next request to read the receipt back. If the transaction rolls back, the flow must never display `confirmation`.

## 14. Testing Handlers and Post-Handling State

A test asserting only that an error view rendered is insufficient. You must test **flow state**, **database transactions**, and **side effects**.

### 14.1. Test Action Returning Business Event

When the slot is unavailable:

1. Mock the service to throw `SlotUnavailableException`.
2. Call the action.
3. Verify the action returns event **`slotUnavailable`**.
4. Verify a message is added to `MessageContext`.
5. Fire the event in a flow execution test.
6. Verify the flow is at state `chooseAnotherSlot`.
7. Verify no booking was saved.

### 14.2. Test Built-In Exception Handler

Use flow execution tests or integration tests to verify:

- Mapped exception class transitions to the right target state.
- Unmapped exceptions are not accepted by the handler.
- Exceptions nested in the cause chain are recognized per mapping.
- Target state exists and can render.
- Flash scope contains exception/root-cause attributes per the API.
- UI displays only sanitized messages.
- No side-effect actions execute after the exception is rejected.

### 14.3. Test Transaction Rollback

Use a real test database or appropriate transaction test:

1. Service starts a transaction.
2. Writes a modification.
3. Throws an unchecked exception.
4. Verify the modification does not exist after rollback.
5. Repeat with a checked exception and configured rollback rule.
6. Test catching an exception inside the service and verify commit/rollback matches design.

Do not merely mock the service and assert an exception; a persistence test is needed to prove database state.

### 14.4. Test Duplicate Request After Snapshot Failure

Simulate:

1. Confirm request calls service and commits booking.
2. Flow execution persistence fails or response is lost.
3. Client resends the same operation/idempotency key.
4. Service returns the existing receipt.
5. No second booking exists.
6. Flow continues to `confirmation` with the right receipt.

This is a vital test for when database commit and execution snapshot are in separate transactions.

### 14.5. Test Custom Handler on Startup Failure

If you have a custom `FlowExecutionExceptionHandler`, create an exception scenario during flow session startup and verify the handler moves the execution to a valid start state. If the handler fails to do so, do not ship that implementation.

## 15. Error and Recovery Test Matrix

| ID | Scenario | Handler/Branch | State to Verify |
|---|---|---|---|
| E01 | Form validation fails | Message + stay in `view-state` | Draft keeps valid data, no wrong transition |
| E02 | Slot no longer available | Action returns `slotUnavailable` | Choose-another-slot state, no booking created |
| E03 | Booking conflict | Exception handler map | Review fresh data state |
| E04 | DB timeout before commit | Handler/outer error per policy | Transaction rolled back or uncommitted status confirmed |
| E05 | DB committed but response lost | Check operation status/idempotency | Single booking only, receipt recovered |
| E06 | Unmapped exception | Propagates to outer layer | No fake success, log has correlation ID |
| E07 | Handler target state invalid | Config test fails | Never ship flow with nonexistent target |
| E08 | Exception on flow startup | Handler routes to start state | Execution has valid current state |
| E09 | View fails while rendering | Fallback view or MVC error | No exception loop in the same view |
| E10 | Execution key expired | `FlowHandler`/MVC layer | Do not invoke in-flow handler on lost execution |
| E11 | Confirm request sent twice | Idempotency | No duplicate booking or email |
| E12 | Service throws checked exception | Appropriate `rollbackFor` | DB holds no partial changes |
| E13 | External API already caused side effect | Compensation/outbox | Operation has clear reconciliation state |
| E14 | Exception caught inside transaction | Check transaction rules | No unintended partial commit |
| E15 | `AccessDeniedException` | Security handling | Never turns into success state or leaks data |

## 16. Diagnosing When the Flow Does Not Recover as Expected

### 16.1. Handler Is Not Invoked

Check:

- Is the exception a `FlowExecutionException` or wrapped into a compatible type?
- Did the exception occur inside an active flow execution?
- Is the handler declared on the right state?
- Does the bean reference exist in the context used by the flow builder?
- Does `canHandle` return true for the actual exception/cause chain?
- Did an action catch the exception and return an event before it reached the handler?

### 16.2. Flow Transitions State Yet Errors Again on Next Request

The handler may have transitioned, yet:

- The target state lacks required views/beans.
- The execution repository failed to save the snapshot.
- Data in `flowScope` was partially mutated before the exception.
- The target state keeps re-invoking the failing service.
- The next request used an old execution key or the session expired.

Inspect the target state and execution URL emitted after the response; do not look only at the handler logs.

### 16.3. Database Has the Record Yet Flow Reports Error

This signals two transaction boundaries did not complete together. Look up by idempotency key or operation ID, then return the saved result. Do not delete the booking just because the browser missed the response; the user may already have received service or an external system may have sent notifications.

### 16.4. Flow Reports Success Yet Database Has No Data

Check:

- Did the action return `success` too early?
- Did the service actually commit?
- Does a checked exception have the right rollback rule?
- Was an exception caught and converted to `success`?
- Was the receipt in flow scope a dummy object built before writing data?

Confirmation must rely on a committed outcome or an operation record with a verified state.

### 16.5. Exception Handler Creates a Loop

If the target state has an action that throws the same mapped exception again, the flow can cycle through the handler repeatedly. Choose a recovery state that does not re-call the same action in `on-entry`, or add retry limits requiring explicit user action to continue.

## 17. Practice Exercise: Recovering a Booking Flow

Create a flow:

~~~text
details → review → reserve → confirmation
                    ├→ chooseAnotherSlot
                    ├→ checkOperationStatus
                    └→ technicalError
~~~

**Requirements:**

1. The `reserve` service uses a transaction to check the slot and write the booking.
2. If the slot is taken, the action returns event **`slotUnavailable`** and adds a user message.
3. On booking conflict, the built-in `TransitionExecutingFlowExecutionExceptionHandler` maps to state `chooseAnotherSlot`.
4. When the request outcome cannot be determined, the handler maps to `checkOperationStatus`.
5. Use an idempotency key for every confirm operation.
6. If the transaction rolls back, never route the flow to `confirmation`.
7. If the database commits yet the response is lost, retrying returns the existing receipt without creating a new booking.
8. If an unmapped exception occurs, let it propagate to the general error-handling layer and log it.
9. Test startup exceptions if using a custom handler.
10. Test sending the confirm request twice and verify actual booking/email counts.
11. Verify the error view renders neither raw exceptions nor sensitive data.
12. Write a test for expired execution keys at the HTTP/`FlowHandler` layer rather than an in-flow handler.

### Self-Check Questions

**1. At what scope does `FlowExecutionExceptionHandler` handle errors?** Inside an active flow execution; it decides how the flow transitions after an exception.

**2. Why is an action returning an event usually better for predictable business errors?** Because the flow has explicit transitions for those results, stays readable, and avoids needing broad exception handlers.

**3. What must a custom handler's `handle()` do?** Execute a valid transition via `RequestControlContext`; it must never just return and leave the execution without a current state.

**4. Why is the built-in `TransitionExecutingFlowExecutionExceptionHandler` useful?** It maps exception classes to state IDs, searches the cause chain, and places exception/root-cause attributes in flash scope.

**5. Does the handler roll back the database automatically?** No. Transaction rollback belongs to the transaction manager/service and rollback rules.

**6. Why might a checked exception not roll back by default?** Because Spring declarative transactions roll back `RuntimeException` and `Error` by default, while checked exceptions require `rollbackFor` or equivalent rules.

**7. What if the DB committed yet the flow snapshot failed to save?** Repeated requests could create duplicate side effects; use an idempotency key and look up the committed result.

**8. Can `FlowExecutionExceptionHandler` route an expired execution key to a retry state?** No, if the execution can no longer be restored; handle it in the `FlowHandler`/MVC layer and start a new execution from durable data if available.

**9. Should you map every `Exception` to `technicalError`?** No. Programming bugs, configuration issues, authorization errors, and business errors require different handling; overly broad mappings hide root causes.

## 18. Pre-Release Checklist

- [ ] Distinguished validation, business results, flow exceptions, and HTTP/execution repository errors.
- [ ] Actions return events for predictable business branches.
- [ ] Handlers accept only known exception classes with safe recovery branches.
- [ ] Built-in `TransitionExecutingFlowExecutionExceptionHandler` preferred when only exception-to-state mapping is needed.
- [ ] Handler bean registered in the right context and `exception-handler` placed on the appropriate state.
- [ ] Target states exist, can render, and do not re-trigger the same error.
- [ ] Custom handlers perform valid transitions and handle startup exceptions.
- [ ] Unmapped exceptions propagate to the general error-handling layer.
- [ ] `AccessDeniedException` and CSRF failures cannot turn into business success.
- [ ] Flow scope is not treated as a transaction or durable store.
- [ ] Service transactions declare proper rollback rules for checked/unchecked exceptions.
- [ ] Exceptions are not caught inside transactions in ways that commit unintended partial data.
- [ ] Side effects use idempotency or appropriate deduplication mechanisms.
- [ ] Database commits and `FlowExecutionRepository` are treated as separate boundaries unless explicitly coordinated.
- [ ] External side effects use outbox, idempotency, or compensation as needed.
- [ ] Flash scope holds only temporary info and views leak no raw exceptions.
- [ ] Expired executions are handled at the HTTP/`FlowHandler` layer.
- [ ] Tests cover states, transactions, duplicate requests, snapshot failures, and unmapped exceptions.
- [ ] Logs include correlation IDs and omit cookies, tokens, execution keys, or unnecessary personal data.

**Remember:** `FlowExecutionExceptionHandler` helps a flow transition to a recovery state when an exception occurs in an active execution. The handler must move the execution to a valid state; it does not replace transactions, idempotency, or side-effect reconciliation. Use action events for predictable business errors, handler mappings for known exceptions, and the `FlowHandler`/MVC layer for unrecoverable executions. Only when flow state, database, and side effects all reach a determined state can the user proceed safely.

### References

- [Spring Web Flow 2.5.x Reference — Action Exceptions and exception-handler element](https://docs.spring.io/spring-webflow/docs/2.5.x-SNAPSHOT/reference/)
- [Spring Web Flow 2.5.x API — FlowExecutionExceptionHandler](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/FlowExecutionExceptionHandler.html)
- [Spring Web Flow 2.5.x API — TransitionExecutingFlowExecutionExceptionHandler](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/support/TransitionExecutingFlowExecutionExceptionHandler.html)
- [Spring Web Flow 2.5.x API — FlowExecutionException](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/execution/FlowExecutionException.html)
- [Spring Web Flow 2.5.x API — AbstractFlowHandler](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/mvc/servlet/AbstractFlowHandler.html)
- [Spring Framework Reference — Rolling Back a Declarative Transaction](https://docs.spring.io/spring/reference/7.0/data-access/transaction/declarative/rolling-back.html)
