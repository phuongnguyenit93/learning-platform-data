# Designing Actions Safe for Re-Invocation

Spring Web Flow uses states, events, and transitions to drive a multi-step web journey. Within it, an **action-state** executes one or more actions and routes the flow based on the returned event. For instance, after the user confirms reservation details, the flow can enter an action-state to reserve a spot, record the outcome, and transition to a confirmation screen.

An action-state may be re-entered when a flow has a backward transition, when the user resubmits a request, when the application restores a flow execution, or when a service client retries after a network failure. Consequently, an action with side effects—such as creating an order, reserving inventory, charging payment, or sending notifications—can be invoked multiple times for the same business intent.

Designing an action to be safe when re-invoked means the same business command can be processed repeatedly without creating unintended extra side effects. The core approach is separating Spring Web Flow coordination actions from business logic, assigning a stable identifier to each command, and ensuring the persistence layer guards against duplicate requests.

## 1. How does an action-state execute actions?

An `action-state` is a state that does not display a view. When the flow enters this state, Spring Web Flow executes the declared action. The action's outcome is an event; transitions rely on that event to determine the next state.

For example, a reservation flow might follow this journey:

~~~text
Enter details
     |
     | submit
     v
Action-state: reserve
     |
     +---- success ----------> Confirmation screen
     |
     +---- rejected ---------> Return to edit
     |
     +---- technical error --> Error handling / retry flow
~~~

An action can be invoked again in scenarios such as:

- The flow has a transition returning to the action-state or another control branch re-entering that state.
- The user submits the same event twice by clicking multiple times or the browser resending the request.
- A client, gateway, or service layer retries after a timeout. The server may already have completed processing while the response never reached the client.
- A flow execution is restored or resumed and control flow causes the action to execute again.
- A background job or administrative operation replays the same business command.

Do not assume every HTTP refresh automatically re-runs an action-state. Re-execution depends on the specific flow execution, events, and transitions. Still, an action must tolerate being invoked again along any valid path, because a distributed system cannot always know for sure whether a prior call completed when a connection drops.

## 2. What is idempotency?

An operation is **idempotent** when executing it multiple times with the same intent and the same data produces no additional business state change beyond executing it once. This concept can be expressed as:

\[
f(f(x)) = f(x)
\]

In an application, this means resending a reservation command with the same request identifier creates only one reservation; subsequent calls return the already recorded result.

Not every similar-looking operation is idempotent:

| Operation | Behavior under repeated calls | How to handle |
|---|---|---|
| Set order status to **CONFIRMED** | Often idempotent if it simply sets the same status without triggering repeated side effects. | Safe to re-run, provided associated events or notifications are controlled. |
| Increment stock count by 1 | Not idempotent; each call changes the quantity. | Use a unique command ID and record applied commands. |
| Create a new reservation record | Not idempotent if each call inserts a new row. | Use an idempotency key and a unique constraint. |
| Charge an account | Not idempotent if each call creates a new charge transaction. | Use a stable transaction key and payment-system deduplication. |
| Read booking details | Typically produces no side effects. | Safe to re-invoke; mind data consistency. |

Idempotency does not mean every call must return the exact same HTTP status or UI message. What must be guaranteed is that the same command causes no further business side effects and the system can return the previously recorded outcome.

## 3. Separating coordination actions from business logic

A Spring Web Flow action should be responsible for reading data from the flow context, calling the business service, putting required results into scope, and returning an event so transitions continue. Reservation rules, deduplication, and transaction persistence belong in the service/domain layer.

This separation protects business logic even when invoked from a different action-state, a REST endpoint, a background job, or another application. If duplicate checks live only inside the action, another call path can bypass them.

The example below uses a Spring Web Flow `Action` to coordinate a reservation command:

~~~java
import org.springframework.webflow.execution.Action;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public class ReserveBookingAction implements Action {

    private final ReservationService reservationService;

    public ReserveBookingAction(ReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @Override
    public Event execute(RequestContext context) {
        BookingCommand command =
                (BookingCommand) context.getFlowScope().get("bookingCommand");

        ReservationResult result = reservationService.reserve(command);
        context.getFlowScope().put("reservationResult", result);

        return new Event(this, result.isAccepted() ? "success" : "rejected");
    }
}
~~~

The action retrieves the command prepared earlier in flow scope, invokes `ReservationService`, and returns an event. The action itself does not insert reservation records, send emails, or call payment gateways directly. The service must ensure the command can be resubmitted safely.

Declaring the `action-state` in the flow definition:

~~~xml
<action-state id="reserveBooking">
    <evaluate expression="reserveBookingAction.execute(flowRequestContext)"/>
    <transition on="success" to="bookingConfirmation"/>
    <transition on="rejected" to="editBooking"/>
</action-state>
~~~

The **reserveBookingAction** bean must be registered in a Spring application context accessible to the flow. **flowRequestContext** supplies the current flow execution context; the action uses it to access flow scope. The **success** or **rejected** event determines the next transition.

This example assumes **BookingCommand** already holds a stable idempotency key. Never generate a new key inside **execute()**, because the action may be invoked again and each new key would make the same intent look like a brand-new command.

## 4. Generating a stable idempotency key

An **idempotency key** identifies a specific business command. In a booking flow, each time the user initiates a new booking intent, it needs its own key. Every retry or duplicate submission of that same intent must reuse the original key.

The key can be generated when the command begins—for example, when the user starts the confirmation step or when the server receives a booking creation request. Keys are typically UUIDs or sufficiently strong random tokens, though lifecycle matters more than format:

1. Generate the key once for a new business intent.
2. Store the key alongside the command in flow scope so later steps reuse it.
3. Pass the key to the business service on every attempt to execute the same command.
4. Persist the key durably in the data layer to prevent duplicates even if the flow execution expires or the application restarts.
5. Generate a new key only when the user genuinely starts a new business intent.

For example, the command can have this structure:

~~~java
public class BookingCommand {
    private String idempotencyKey;
    private String customerId;
    private String roomType;
    private String checkInDate;
    private String checkOutDate;

    // Constructors, getters and setters
}
~~~

When creating the command, the application assigns the key once and stores the command in flow scope. On subsequent requests, the action keeps using the same command. If the user edits data in a way that changes business intent after confirmation, the application should recognize it as a new command and issue a fresh key per business rules.

Never use per-call changing values like the current timestamp or a UUID generated inside each retry as the key. Nor should you reuse one shared key across all commands from a user, or distinct valid operations may be mistaken for the same request.

## 5. Protecting operations at the data layer

Checking whether a key already exists before writing data is not enough. Two concurrent requests can both check, both see the key is absent, and then both create transactions. This concurrency bug is commonly called a race condition.

Use a database unique constraint as the final line of defense. Example table storing command execution state:

~~~sql
CREATE TABLE flow_operation (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    operation_type VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    status VARCHAR(20) NOT NULL,
    result_reference VARCHAR(120),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    CONSTRAINT uq_flow_operation
        UNIQUE (operation_type, idempotency_key)
);
~~~

Field meanings:

- **operation_type** distinguishes command types, e.g., **RESERVE_BOOKING** and **CANCEL_BOOKING**.
- **idempotency_key** identifies a single business intent.
- **payload_hash** detects when the same key is sent with different command data.
- **status** tracks processing state, such as **PENDING**, **COMPLETED**, or **FAILED**.
- **result_reference** references the created business outcome.

Processing in the service can be described as follows:

~~~text
Receive command + idempotency key
              |
              v
    Insert/claim key record
              |
       +------+------+
       |             |
       v             v
    New key     Key exists
       |             |
       v             v
 Validate data  Compare payload
       |             |
       v         +---+----------------+
 Execute         |                    |
 business logic  v                    v
       |     Same payload        Different payload
       v          |                    |
 Save result      v                    v
 & status in  Return cached       Reject conflict
 transaction  result
~~~

These steps must be implemented using transactions and synchronization appropriate for your database:

1. Attempt to insert a row for the (**operation_type**, **idempotency_key**) pair.
2. If insertion succeeds, perform the business mutation and record the outcome in the same transaction.
3. If the key already exists, read the existing record. If the payload matches and it is completed, return the stored result.
4. If the key is still in progress, apply a wait policy, return an in-progress status, or allow polling later; never run a second side effect concurrently.
5. If the payload differs, reject with a conflict error because the same key is being reused for two different intents.

Unique constraints resolve races between concurrent requests. Exact duplicate-key error handling, transaction isolation levels, and record re-reads must follow your database and framework. Avoid check-then-insert (`SELECT` followed by `INSERT`) without a unique constraint or proper locking.

For internal data changes within the same database, write the operation record, business updates, and result inside the same transaction. When a transaction rolls back, both the business change and the command marker roll back together. When it commits but the response is lost, a retry finds the completed key and returns the saved result.

## 6. Handling external side effects

Database transactions and calls to external systems usually cannot share the same transaction. For example, a service saves a reservation in the database and then calls a payment gateway or sends an email. If the application sends the email successfully but crashes before saving completion status, a retry might send the email a second time.

Principles for handling this situation:

- If the payment gateway supports idempotency keys, pass the same business transaction key on every retry.
- For emails, webhooks, or messages, write an outbox record inside the same database transaction as the business update.
- A worker reads the outbox and dispatches messages. Each message has a stable event ID; consumers record processed event IDs to discard redeliveries.
- Model explicit states like **PENDING**, **SENT**, **FAILED** and bounded retry policies.
- Maintain reconciliation or manual resolution procedures for cases where it is uncertain whether the external system received the request.

Transactional outbox pattern:

~~~text
Spring Web Flow Action
          |
          v
   ReservationService
          |
          v
    Database transaction
       |           |
       v           v
  Booking row   Outbox row
       |           |
       +-----+-----+
             |
          COMMIT
             |
             v
       Outbox worker
             |
             v
     External service
             |
             v
   Consumer/provider deduplication
~~~

The outbox guarantees that the business change and the intent to send a message are recorded atomically in the database. Workers may redeliver messages if confirmation is lost. Thus consumers or downstream services still need deduplication via event IDs or idempotency keys. Do not claim a system achieves exactly-once delivery merely because it uses an outbox; in practice it provides at-least-once delivery combined with safe duplicate handling.

## 7. Distinguishing retryable errors from business failures

Not every failure should be retried. Actions or services must classify outcomes so the flow triggers the right transition:

| Outcome | Example | How to handle |
|---|---|---|
| Success | Reservation recorded. | Transition to confirmation state; save result so repeat calls return the same outcome. |
| Business rejection | No rooms left or invalid data. | Return a business event like **rejected**; let the user edit or pick another option. |
| In progress | Key already claimed by another request without a final result yet. | Display a waiting state or allow status polling per policy. |
| Transient error | Temporary database blip or external service timeout. | Bounded retry using the same key and backoff. |
| Non-retryable error | Misconfiguration, invariant violation, or key/payload conflict. | Log, return appropriate error, and require root-cause fix. |

A timeout does not prove an operation failed. The target service may have finished processing while the response was lost. When the outcome is uncertain, query status by key or resend with the same key to an idempotent service. Never issue a new key just to bypass a timeout, as doing so can create a duplicate transaction.

Retries should have a maximum attempt count, increasing delays, and jitter when multiple requests might retry simultaneously. Do not loop retries indefinitely inside an action-state, as that ties up the flow execution and server resources too long. For long-running work, switch to asynchronous processing and let the flow display a processing status screen.

## 8. Avoiding side effects in display logic

A `view-state` is for rendering screens and capturing user input. Logic that creates data or executes transactions belongs in an `action-state` or a service invoked at an appropriate transition point.

Never send emails, create orders, or charge payments inside view-rendering logic. Views can re-render when the user navigates back, refreshes, hits validation errors, or resumes a flow. If rendering also causes side effects, simply displaying a page can accidentally trigger business work again.

Similarly, actions running on state entry or flow start must be treated as potentially re-executable if control loops back or a flow restarts. If an action only prepares read-only data, re-running carries low risk. If an action writes data, apply idempotency just as with an `action-state`.

## 9. Testing re-invoked actions

Testing a single successful call is not enough to prove an action is safe. Test repetition, concurrency, and failure points between executing side effects and returning results.

Cases to include in service and flow integration tests:

1. **Two sequential calls with the same key and same payload.** Only one business record exists; the second call returns the cached result.
2. **Concurrent calls with the same key.** The database accepts only one operation; the other request receives the existing result or an in-progress status per policy.
3. **Same key with different payload.** The service rejects the conflict and leaves business data unchanged.
4. **Simulated timeout after commit.** Re-invoking with the same key creates no new transaction.
5. **Simulated rollback before commit.** Verify no completed operation record or partial business mutation remains.
6. **Re-entering action-state via a backward transition.** Verify the action returns the prior result instead of repeating side effects.
7. **Repeated outbox delivery test.** Consumer processes the same event ID multiple times but applies the effect only once.
8. **Business rejection and transient error tests.** Flow transitions to the proper states, retries only appropriate faults, and keeps the same idempotency key.

Beyond return values, verify created record counts, mocked charge counts, outbox message counts, and operation statuses. For concurrency tests, run multiple independent transactions or requests to reproduce database contention.

## 10. Checklist for designing safe actions

Before placing an action with side effects into a flow, verify:

- The business command carries a stable idempotency key generated once per intent.
- The key is persisted durably with the operation type; flow scope only carries the key across flow steps.
- The database enforces a unique constraint or equivalent locking to handle concurrent requests.
- Same key plus same payload returns the stored result; same key with different payload is rejected.
- Business mutations and operation status are recorded within the same appropriate transaction.
- External side effects rely on deduplication, an outbox, or provider-supported idempotency keys.
- Errors are categorized; retries are bounded and always reuse the same key for the same command.
- Views and render logic perform no non-idempotent write operations.
- Tests cover repeated calls, concurrent requests, timeouts, rollbacks, and flow re-entry.

## 11. Key takeaways

`action-state` lets Spring Web Flow bring business work into an explicit orchestration step and route by events. However, an action can be invoked again when a flow re-enters a state, a request is resubmitted, or the system retries after an error. Never rely on the assumption that an action runs only once.

Let the action coordinate context and events, while the business service executes idempotent commands. Use stable keys, unique constraints, transactions, and deduplication for external side effects. That way, the same command can be retried safely, flows can recover cleanly from faults, and users never accidentally create multiple transactions for a single intent.
