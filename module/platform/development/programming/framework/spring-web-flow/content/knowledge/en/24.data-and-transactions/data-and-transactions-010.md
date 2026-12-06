# Role of Transactions at the Moment of Persisting Changes

In the **Data and Transactions** chapter, a transaction defines a group of data changes committed together as one consistent unit. With **SPRING_WEB_FLOW**, the flow orchestrates states, events, and transitions of the web journey; Spring manages transactions at the service layer whenever business logic needs to read or write durable data. Choosing the right time to open and close a transaction prevents data from falling into an inconsistent half-written state when users switch steps, cancel, or resubmit requests.

This lesson uses a reservation workflow as an example. A user may step through multiple screens to select a room, enter details, and review. The transaction should wrap the confirmation operation that persists the reservation into the database, at the point where business logic has all the data required to commit.

## 1. What does a transaction protect?

A transaction is the boundary used by a database management system to guarantee a group of operations is processed consistently. The commonly cited ACID properties are:

- **Atomicity:** changes inside the transaction all commit together or all roll back together.
- **Consistency:** the transaction moves data from one valid state to another valid state according to system constraints.
- **Isolation:** concurrent transactions do not observe intermediate states in ways that violate the configured isolation level.
- **Durability:** once committed successfully, changes are durably recorded per the database management system's guarantees.

For example, when confirming a reservation, the application may need to update reservation status, decrement remaining availability, and insert a history record. If only one of those operations succeeded, data could become inconsistent. Grouping operations belonging to the same business action into one transaction ensures they commit or roll back together.

Transactions do not replace validation or authorization checks. Before writing data, the application still must confirm the user is allowed to act, the input is valid, and business preconditions remain true at write time.

## 2. Placing transactions at the business boundary

Spring Web Flow can take multiple requests to complete a journey. Users may pause to read details, switch tabs, close the browser, or return the next day. Never open a database transaction at the start of a flow and hold it across multiple screens.

A transaction spanning human think time can hold connections, locks, and database resources far too long. It also conflicts with the HTTP lifecycle: each request is processed independently and may hit a different server in a multi-instance environment.

Divide responsibilities as follows:

| Flow phase | Work | How data is managed |
|---|---|---|
| Open form, look up options | Read data for display. | Use read services, typically with short read-only transactions when needed. |
| User enters and reviews | Keep temporary data in the flow model or saved draft. | Do not keep a transaction open while waiting for the user. |
| Confirm | Re-verify current preconditions and persist business changes. | Open a short transaction in the command service and commit/roll back before the flow proceeds. |
| Display result | Read reference code and persisted status. | Use committed result data or re-query through a service. |

A transaction should wrap one meaningful business unit—such as `confirmBooking`—rather than spanning the entire flow or fragmented individual SQL statements. The command service is the right place to group write operations that must succeed together.

## 3. Calling an `@Transactional` service from an `action-state`

The flow definition routes the `confirm` event to an `action-state`. The action calls a Spring-managed service; Spring's transaction interceptor opens a transaction before running the method and commits when the method returns normally. If the method throws an exception covered by rollback rules, the transaction rolls back.

The flow can be written as follows:

```xml
<view-state id="reviewBooking">
    <transition on="confirm" to="confirmBooking" />
    <transition on="cancel" to="cancelled" />
</view-state>

<action-state id="confirmBooking">
    <evaluate expression="bookingCommandService.confirm(flowScope.bookingId)"
              result="flowScope.confirmation" />
    <transition to="completed" />
</action-state>

<end-state id="completed" view="booking/confirmation" />
<end-state id="cancelled" view="booking/cancelled" />
```

The service performs all related updates inside a single transaction:

```java
@Service
public class BookingCommandService {

    private final BookingRepository bookingRepository;
    private final AvailabilityRepository availabilityRepository;
    private final BookingHistoryRepository historyRepository;

    public BookingCommandService(
            BookingRepository bookingRepository,
            AvailabilityRepository availabilityRepository,
            BookingHistoryRepository historyRepository) {
        this.bookingRepository = bookingRepository;
        this.availabilityRepository = availabilityRepository;
        this.historyRepository = historyRepository;
    }

    @Transactional
    public BookingConfirmation confirm(String bookingId) {
        Booking booking = bookingRepository.findById(bookingId)
                .orElseThrow(() -> new BookingNotFoundException(bookingId));

        if (!booking.isPending()) {
            throw new BookingStateException("Booking is no longer pending.");
        }

        Availability availability = availabilityRepository
                .findForUpdate(booking.getRoomId(), booking.getDate())
                .orElseThrow(AvailabilityException::new);

        availability.reserveOne();
        booking.confirm();
        historyRepository.save(BookingHistory.confirmed(booking));

        return new BookingConfirmation(booking.getReference(), booking.getStatus());
    }
}
```

`findForUpdate` represents a locking query aligned with your repository and database mechanism. Another option is optimistic locking with a version column. What matters is that availability checks and count updates are protected against concurrent confirm requests.

When `confirm` returns normally, the transaction commits before the service call completes on the caller side. Only then does the action-state transition to `completed`. If the service throws an exception, the flow must not proceed to the success state; the application must map business errors to an error branch or appropriate view.

## 4. Why must commit happen before reporting success?

The flow should display a success outcome only after the transaction has committed. If a success message is produced prior to commit, users could see a confirmation even though the database rolled back due to a constraint, connection drop, or failure writing the final record.

The sequence should be:

```mermaid
sequenceDiagram
    actor User as User
    participant Flow as Spring Web Flow
    participant Service as BookingCommandService
    participant DB as Database
    User->>Flow: Send confirm event
    Flow->>Service: Call confirm(bookingId)
    Service->>DB: Open transaction and read state
    Service->>DB: Update availability, booking, and history
    alt Write succeeds
        Service->>DB: COMMIT
        DB-->>Service: Commit succeeded
        Service-->>Flow: Return BookingConfirmation
        Flow->>Flow: Transition to completed
        Flow-->>User: Display confirmation result
    else Write fails
        Service->>DB: ROLLBACK
        Service-->>Flow: Throw exception
        Flow->>Flow: Handle error branch
        Flow-->>User: Display error message
    end
```

Confirmation codes, success messages, or redirects to the completion page should be generated only after the service confirms success. If the transaction commits successfully but the response is lost on the way back to the browser, the user may resend the request. Therefore, confirmation still needs an idempotency mechanism or status check so a retry does not create a duplicate booking.

## 5. Rollback and how Spring decides when to roll back

For transactions managed via `@Transactional`, Spring rolls back by default when a method throws a `RuntimeException` or `Error`. Checked exceptions generally do not trigger rollback by default. If business logic uses a checked exception and must roll back, declare it explicitly:

```java
@Transactional(rollbackFor = BookingRejectedException.class)
public BookingConfirmation confirm(String bookingId)
        throws BookingRejectedException {
    // Read, validate, and update booking data.
}
```

Key points to remember:

- If you catch an exception, only log it, and return normally, the transaction may commit. Catch errors only when you can handle them completely; if rollback is required, rethrow an appropriate exception or mark the transaction rollback-only via the transaction management API.
- If a transactional method calls another method on the same object via `this.someMethod()`, the internal call normally bypasses the proxy, so annotations on the target method may not apply as expected.
- Calls must pass through a properly managed Spring bean/proxy. Do not instantiate a service with `new` and expect `@Transactional` to work.
- Never turn technical exceptions into false success outcomes. Distinguish displayable business errors from infrastructure failures that need logging, retry, or higher-level handling.

The flow can catch errors from actions/services to display friendly messages, but displaying a message does not turn a rolled-back transaction into a committed one. Keep both responsibilities separate: the service protects data; the flow decides the next state and experience.

## 6. Propagation and nested transactions

Spring provides propagation settings to define how a method participates in an existing transaction. For booking confirmation, `REQUIRED` is the common default: join the active transaction if one exists; otherwise start a new one.

```java
@Transactional(propagation = Propagation.REQUIRED)
public BookingConfirmation confirm(String bookingId) {
    // One business unit that must commit/roll back together.
}
```

Common propagation modes:

| Propagation | Behavior | Usage scenario |
|---|---|---|
| `REQUIRED` | Joins current transaction or creates a new one if none exists. | Suitable default for most business services. |
| `REQUIRES_NEW` | Suspends current transaction and creates an independent transaction. | Recording secondary data that must commit independently, after carefully considering consistency consequences. |
| `SUPPORTS` | Joins transaction if present; runs without one otherwise. | Some read operations that work in either context. |
| `MANDATORY` | Requires caller to already have a transaction; throws error otherwise. | Internal methods callable only inside an established business transaction. |

Do not use `REQUIRES_NEW` just to "be sure there is a transaction." For instance, if confirmation history is written in an independent transaction while the main booking transaction subsequently rolls back, history would claim the booking was confirmed even though primary state never committed. Split transactions only when independent data has genuinely independent business semantics.

If multiple services share a `REQUIRED` transaction, an exception marking the transaction rollback-only can force the outermost transaction to roll back on completion, even if an upper layer caught the exception. Design exception-catching and continuation boundaries carefully.

## 7. Read-only transactions and display data

Lookup steps for rendering options or review pages usually do not write data. You can mark query services read-only:

```java
@Service
public class BookingQueryService {

    @Transactional(readOnly = true)
    public BookingSummary findSummary(String bookingId) {
        return bookingRepository.findSummaryById(bookingId)
                .orElseThrow(() -> new BookingNotFoundException(bookingId));
    }
}
```

`readOnly = true` is a hint for the transaction manager or persistence provider and can enable optimizations. Do not treat it as an absolute security barrier guaranteeing writes are impossible. Query services still must avoid mutating entities and should return data shaped for the view.

A short read transaction can end before the flow renders the screen. Do not keep entities managed by a persistence context across multiple requests; transfer needed data into DTOs or keep IDs in flow scope and re-query when necessary.

## 8. Concurrent updates and duplicate event submission

Two users can view the same room with one spot left. Both see the initial available status, yet only one may confirm. While a transaction makes the check and update consistent within a single run, the application still must choose a concurrency strategy:

- **Pessimistic locking:** locks the target row inside the transaction, e.g., `SELECT ... FOR UPDATE` through an appropriate repository query. The lock is held until commit/rollback.
- **Optimistic locking:** adds a version field (such as `@Version` in JPA); when two transactions update the same version, one fails because the version already changed.
- **Database constraints:** uses unique constraints, check constraints, or conditional updates to enforce invariants right where data is stored.

With optimistic locking, translate `OptimisticLockingFailureException` or equivalent exceptions into a clear message like "Data was just updated by another action; please reload and try again." Never automatically retry a write without verifying it is safe to retry.

Transactions also do not prevent the exact same `confirm` event from being submitted twice. Use an idempotency key or unique request ID saved alongside the result, combined with a unique constraint or status check inside the transaction. When a request is resent, the service returns the existing result instead of creating another transaction.

## 9. Calling external services inside a transactional workflow

Standard database transactions manage only resources enlisted with the corresponding transaction manager. Calling a payment gateway, sending an email, or invoking an HTTP API does not automatically become an atomic part of a database transaction.

For example, if a service opens a DB transaction, charges a payment gateway, and then updates the booking, the payment gateway might capture funds while the database rolls back. Or the database commits while the notification email fails to send. The two systems do not automatically roll each other back.

Suitable patterns:

1. Write business state and an outbox event within the same DB transaction.
2. After commit, a worker reads the outbox and dispatches messages to external systems.
3. Use idempotency keys at the consumer or target API to handle redeliveries safely.
4. If the process requires multi-step compensation, model it as a saga: each step has a matching compensating action, such as releasing inventory if payment fails.

Spring Web Flow can orchestrate saga states at the user-journey level, while each data write still uses short local service transactions. Never hold a DB transaction open while waiting for a user to enter an OTP or waiting for a slow external service response.

## 10. Testing transaction boundaries

Tests must verify both successful outcomes and database state after failures:

| Scenario | What to verify |
|---|---|
| Successful confirmation | Booking status, remaining capacity, and history all commit together. |
| Error mid-way between writes | All changes inside the transaction roll back. |
| Checked exception configured for rollback | Transaction rolls back per declared `rollbackFor`. |
| Concurrent update conflict | Only one request succeeds; the other receives a handleable error. |
| Duplicate confirm event | Idempotency or constraint prevents duplicate transactions. |
| Outbox dispatch failure | Outbox record remains for worker retry; DB state is not arbitrarily reverted. |

When using tests annotated with `@Transactional`, the test framework usually rolls back the test transaction after completion. While convenient for test isolation, that can mask the service's actual commit timing. When you need to verify a real commit, inspect data from an independent transaction after the service finishes, or explicitly configure the test to commit when appropriate.

Flow integration tests should also verify that the success state is entered only after the service returns a committed result; when the service throws an exception, the flow does not emit a success outcome. Service tests and flow tests can be separated: service tests verify ACID/rollback, while flow tests verify events and states.

## 11. Common mistakes

| Symptom | Cause to investigate |
|---|---|
| Data written only partially | Writes split across independent transactions, or caught exceptions let the transaction commit. |
| Transaction holds locks too long | Transaction boundary spans multiple requests or user think time; move transaction to a short command service. |
| `@Transactional` has no effect | Bean not Spring-managed, internal `this` invocation, or misconfigured proxy/transaction manager. |
| Checked exception fails to roll back | Missing `rollbackFor` declaration or not explicitly marking rollback-only. |
| Flow reports success despite DB rollback | Success message or state set before service commit, or exception mishandled. |
| Two users claim the same spot | Missing locks, optimistic version, constraints, or conditional update inside transaction. |
| Re-submitting event creates two records | Missing idempotency key and status/unique constraint guard. |
| Emails or payments out of sync with DB | Mistakenly assuming DB transactions cover external HTTP services; consider outbox and sagas. |

When investigating, identify where the transaction starts, where it ends, which exception occurred, and which resources the transaction manager actually manages. Only then inspect flow states to understand why the user saw a given outcome.

## 12. Hands-on practice

Complete a reservation flow with review and confirmation steps:

1. Create `BookingCommandService.confirm` with `@Transactional` to update the reservation, remaining availability, and history within one transaction.
2. Invoke the service from an `action-state` on the `confirm` event; transition to `completed` only when the method succeeds.
3. Inject a deliberate error after the first write and verify all changes roll back.
4. Test a checked exception and configure `rollbackFor` to observe the difference.
5. Simulate two requests confirming the same spot; use locking or an optimistic version to prevent overbooking.
6. Re-send the same confirm event and ensure idempotency creates no duplicate records.
7. If sending emails or payment notifications, write an outbox record inside the transaction and process externally after commit.

You have completed this exercise when you can explain why transactions belong in business services at the moment of persisting changes, prove rollback on failure, and ensure the flow reports success only after data has committed.
