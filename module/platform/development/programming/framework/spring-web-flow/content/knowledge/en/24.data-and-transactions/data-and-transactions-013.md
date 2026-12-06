# Distinguishing Snapshot Restoration from Undoing Database Changes

In the **SPRING_WEB_FLOW** module, a multi-step journey can be saved so users can go back to an earlier state, refresh a page, or resume an execution. Spring Web Flow provides a snapshot/continuation mechanism to restore a flow execution's state. This mechanism is often confused with database transaction rollback, yet the two handle completely different kinds of state.

Snapshot restoration returns a flow execution to a saved orchestration state: current state, scoped data, and execution metadata managed by the repository. Transaction rollback reverts uncommitted database operations inside an active transaction. Once a transaction has committed, restoring a flow snapshot cannot automatically undo written data. To alter an already-committed change, the application must execute a compensating business operation or a new update according to business rules.

## 1. Two kinds of state to distinguish

A booking edit flow may hold user input in `flowScope`, move through view-states, and invoke services to persist data. During that process, at least two kinds of state exist:

| Kind of state | Example | Management mechanism |
|---|---|---|
| Flow orchestration state | `editBooking` state, processed events, `flowScope.bookingForm`, view-rendering data | Spring Web Flow execution and repository/snapshots |
| Persisted business state | Booking in database, inventory counts, payments, approval status | Database, transaction manager, and business services |

A flow snapshot captures execution state at a point matching Web Flow's continuation persistence mechanism. When a request returns to that continuation and the repository still holds the corresponding snapshot, the framework can restore the flow to the saved state.

A database transaction manages a unit of work on the database. If the transaction rolls back before commit, its changes are not kept. Once commit succeeds, the transaction is over; an older flow snapshot cannot tell the database to rewind prior to commit.

Never call both mechanisms "rollback" without specifying what is being reverted. Use distinct terms:

- **Restore flow snapshot:** restore the orchestration state of a flow execution.
- **Database rollback:** discard uncommitted changes in the current transaction.
- **Business compensation/undo:** execute a new business operation to compensate for a committed change, if business rules permit.

Additionally, some database systems use the term **database snapshot** for a point-in-time data image or storage-level snapshot. Restoring that kind of snapshot is a database administration operation that can affect a broad scope of data and requires dedicated backup/restore procedures. It also differs from rolling back an open transaction and from Spring Web Flow snapshots.

## 2. What does a Spring Web Flow snapshot save and restore?

Spring Web Flow manages a `FlowExecution` across requests. The repository stores execution state so subsequent requests can resume. Depending on the repository, configuration, and version, the framework can retain execution snapshots/continuations to support returning to an earlier point or resuming requests.

A snapshot can represent orchestration state such as:

- Current state and continuation position in the flow.
- Variables in flow, view, or conversation scope according to their lifecycles.
- Model data held by the flow for display or use in subsequent steps.
- Execution metadata required to continue transitions.

The actual data scope depends on how the repository and snapshots are implemented. Do not assume every Java object referenced in the JVM is deep-copied or that external resources are snapshotted. Database connections, open transactions, file handles, HTTP clients, or external system state do not become recoverable merely by being referenced from flow scope.

For example, a user enters a note into `flowScope.bookingForm`, advances to a review screen, and later clicks Back to return to an earlier continuation. The flow can restore the form contents saved in the snapshot. That restores only the form data held by the execution; if a service already wrote the booking to the database earlier, the database still holds the committed change.

## 3. Database rollback only applies to uncommitted transactions

Spring typically manages transactions via `PlatformTransactionManager` and `@Transactional`. A service method called within a transaction can read and write data. If the operation fails and the transaction is marked for rollback per configuration, changes within that transaction are discarded when the transaction finishes.

Example service saving a booking and line items inside one transaction:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookingService {

    private final BookingRepository bookingRepository;
    private final BookingItemRepository itemRepository;

    public BookingService(BookingRepository bookingRepository,
                          BookingItemRepository itemRepository) {
        this.bookingRepository = bookingRepository;
        this.itemRepository = itemRepository;
    }

    @Transactional
    public Booking save(Booking booking) {
        Booking saved = bookingRepository.save(booking);
        itemRepository.replaceItems(saved.getId(), booking.getItems());
        return saved;
    }
}
```

If `replaceItems` throws an error causing the transaction to roll back, both saving the booking and replacing its items within that transaction are rolled back per the database's transactional guarantees. When the method completes normally and the transaction commits, changes are persisted durably.

With default Spring settings, unchecked exceptions (`RuntimeException`) and `Error` normally trigger rollback; checked exceptions do not roll back automatically in all setups. If business logic requires rollback when a checked exception is thrown, declare it explicitly, e.g. `@Transactional(rollbackFor = BookingWriteException.class)`. Rollback rules can be customized via annotations or transaction configuration.

`@Transactional` must be applied through a Spring proxy. If one method in the same bean calls another `@Transactional` method directly, self-invocation may bypass the proxy and fail to create the intended transaction boundary. Keep transactions on Spring-managed services and verify real configuration.

## 4. Example: restoring a snapshot does not undo a committed save

Consider this journey:

1. Flow renders `editBooking`; user edits the note.
2. User submits `save`; action invokes `bookingService.save`.
3. Service commits the booking change to the database.
4. Flow transitions to `bookingSaved` and renders the result screen.
5. User clicks Back to return to an earlier continuation.

At step 5, Web Flow may restore a snapshot of the earlier state. The form in the flow may show the old note or old data depending on which snapshot was restored. The database still holds the new note committed in step 3. The two states can diverge:

```mermaid
sequenceDiagram
    participant U as User
    participant F as Spring Web Flow
    participant S as BookingService
    participant D as Database
    U->>F: Send save event
    F->>S: save(booking)
    S->>D: UPDATE booking
    D-->>S: Commit succeeded
    S-->>F: Return result
    F-->>U: Display bookingSaved
    U->>F: Back to prior continuation
    F-->>U: Restore old flow snapshot
    Note over D: Committed data remains unchanged
```

Therefore, never rely on Back navigation or snapshot restoration to cancel a database update. If the user needs to edit again, the flow must load the latest data from the service or clearly indicate what is a draft versus what has already been saved.

## 5. Keep transactions short; do not stretch them across form entry

A flow can last minutes or hours as users read, type, switch screens, or step away from the app. Do not open a database transaction at flow start and hold it open for the entire user interaction.

Long transactions can:

- Hold connections and locks too long, hurting capacity for other requests.
- Increase deadlock or conflict risk when multiple users edit data concurrently.
- Time out or drop connections before the user submits the form.
- Fail to recover reliably via flow snapshots alone if the session or process is lost.

Instead, keep draft data in flow scope in the form, and call a short-transaction service method when the user confirms saving:

```xml
<view-state id="editBooking" view="booking/edit" model="bookingForm">
    <transition on="continue" to="reviewBooking" bind="true" validate="true" />
</view-state>

<view-state id="reviewBooking" view="booking/review" model="bookingForm">
    <transition on="confirm" to="saveBooking" />
    <transition on="back" to="editBooking" />
</view-state>

<action-state id="saveBooking">
    <evaluate expression="bookingAction.confirmAndSave(flowScope.bookingForm)"
              result="flowScope.savedBooking" />
    <transition on="success" to="bookingSaved" />
    <transition on="conflict" to="bookingConflict" />
</action-state>
```

`confirmAndSave` performs state checks, updates data, and commits inside a short transaction. The flow snapshot manages only the draft and screen navigation position; the service's transaction manages the atomicity of the write.

## 6. Designing Back and Cancel around business state

Back and Cancel buttons carry different meanings depending on state:

| Action | When used | Expected effect |
|---|---|---|
| Back in an unsaved form | User wants to return to an earlier input step | Restores or displays form data per flow execution; no database rollback needed |
| Cancel before saving | User discards the draft | Exits or ends flow; cleans up temporary data and releases resources if any |
| Back after commit | User wants to view an earlier step | May restore UI snapshot; persisted data stays in the database |
| Cancel an already-committed operation | User wants to reverse a saved outcome | Calls a compensating business service, if status and policy allow |

Never name an event `cancel` and assume it automatically rolls back the database. An event is purely an orchestration signal. If cancel occurs before commit, the flow can drop draft data without calling a persistence service. If cancel occurs after commit, a dedicated business operation—such as `cancelBooking`—is required, checking permissions, status, cancellation fees, and refund eligibility.

Example flow handling cancellation of a saved booking:

```xml
<view-state id="bookingSaved" view="booking/saved">
    <transition on="requestCancellation" to="cancelSavedBooking" />
</view-state>

<action-state id="cancelSavedBooking">
    <evaluate expression="bookingAction.cancelCommittedBooking(flowScope.savedBooking.id)" />
    <transition on="success" to="bookingCancelled" />
    <transition on="notAllowed" to="cancellationNotAllowed" />
    <transition on="conflict" to="bookingConflict" />
</action-state>
```

`cancelCommittedBooking` is a new database operation, not a snapshot restore. The service must decide whether cancellation is allowed and record change history.

## 7. Business compensation after commit

Once an operation has committed, an old transaction's rollback cannot reverse it. When business rules allow undoing an action, build an explicit compensating operation. This is usually a new transaction and can generate its own audit/history records.

Examples:

- Confirmed booking: create a cancellation request, check deadlines and fee policies.
- Inventory deducted: execute an inventory-restoration operation if cancellation is accepted.
- Payment captured: invoke a refund workflow through the payment provider, then record the refund outcome.
- Notification sent: a sent email cannot be unsent; send a correction or cancellation notice instead.

A compensating action is not always an exact mathematical inverse. For example, a refund may incur fees, processing delays, or pending provider states. Model these steps and outcomes as a dedicated business workflow.

For multi-system processes, a saga/process manager model may be needed: each committed step has a corresponding compensating action if a later step fails. Persist per-step state and ensure compensating actions can retry safely. The UI flow can display progress, while cross-system consistency is managed by the business layer.

## 8. Avoid storing unsuitable objects in flow scope

A flow snapshot should not be treated as a backup of the entire application state. Keep only the data the flow needs to continue. Managed ORM entities, lazy proxies, connections, streams, or objects holding unserializable resources can cause issues when executions are saved, passivated, replicated, or restored depending on the repository.

Practical rules:

1. Keep DTOs or form data needed by screens in `flowScope`.
2. For business data that must be reloaded, prefer keeping IDs and calling services for the latest version.
3. Never keep `EntityManager`, JDBC connections, transaction status, or infrastructure resources in scope.
4. Never treat an entity loaded in a snapshot as the latest data; the database may have been updated by another request.
5. If your repository serializes executions or supports replication, verify all scoped objects satisfy that configuration's serialization requirements.

For instance, instead of keeping a large `Booking` entity in flow scope across steps, keep `bookingId` and a compact `BookingForm`. When the user confirms, the service reloads the booking in a transaction, verifies the version, and applies permitted fields.

## 9. Handling conflicts when a snapshot is older than the database

A snapshot may hold data read before another user updated the same record. When the flow resumes, data in scope may be stale. Writing that snapshot straight back to the database would overwrite newer changes.

Use optimistic locking to detect conflicts. Example entity with a JPA-managed `version` field:

```java
@Entity
public class Booking {
    @Id
    private Long id;

    @Version
    private long version;

    private String note;
}
```

The form can carry the version captured at load time. When saving, the service loads the current entity, compares versions, and applies edits in a controlled way. If the version changed, the persistence provider can throw an optimistic locking exception; the service maps that error to a `conflict` outcome so the flow asks the user to reload or compare edits.

```java
@Transactional
public Booking updateNote(Long bookingId, long expectedVersion, String note) {
    Booking current = bookingRepository.findById(bookingId)
            .orElseThrow(() -> new BookingNotFoundException(bookingId));

    if (current.getVersion() != expectedVersion) {
        throw new BookingConflictException(bookingId);
    }

    current.setNote(note);
    return bookingRepository.save(current);
}
```

Comparing versions in the service clarifies intent and turns conflicts into a business branch. You still must handle optimistic locking exceptions at flush/commit because data can change after the comparison. Snapshot restoration does not replace concurrency control.

## 10. Idempotency when users resubmit events

Back navigation, refreshes, network retries, or multiple tabs can cause an event to be sent again. If an action creates bookings, charges payments, or reserves capacity, duplicate submissions can produce duplicate side effects. Never rely on snapshots to guarantee single execution.

Use one or more business-layer safeguards:

- A unique idempotency key per submission intent, stored alongside the processing result.
- A unique constraint or business key preventing duplicate rows.
- State preconditions prior to transitions, such as allowing only `PENDING` to transition to `CONFIRMED`.
- Transactions persisting both the business outcome and idempotency record atomically.
- An outbox or durable event-publishing mechanism when syncing notifications/external systems post-commit.

For example, the service can accept a `submissionKey` from the flow and guarantee the same key never creates two bookings. Keys must be generated and managed safely; do not use Web Flow's execution key as a business idempotency key if its lifecycle and uniqueness scope do not meet your requirements.

## 11. Testing snapshots, rollbacks, and compensation separately

A solid test suite proves each mechanism works within its proper scope. Never use a Back-navigation test to claim the database rolled back.

| Test case | Required assertion |
|---|---|
| Return to snapshot before saving | Flow state and form data restore per continuation; database unchanged |
| Service fails prior to commit | Transaction rolls back; database shows no partial edits |
| Service commits then flow returns to old snapshot | Database still holds committed data; flow may display stale form data |
| User cancels before commit | No database changes; draft data discarded per design |
| Business cancellation after commit | A new transaction records compensation and checks preconditions |
| Stale snapshot vs. newer database version | Service detects conflict; newer data is not overwritten |
| Duplicate event submission | Idempotency or constraint prevents duplicate side effects |
| Unrecoverable execution | App handles continuation/session error and guides user to restart safely |

At the service level, test rollbacks with transaction tests and verify data after the transaction ends. At the flow level, use Spring Web Flow's test support to launch executions, signal events, capture URLs/continuations fitting the test harness, and assert states and scopes. At the integration level, test HTTP sessions, repositories, and the database to verify real behavior on refresh, Back, or session expiration.

A key scenario: save successfully, assert the database committed, then restore an earlier snapshot. The assertion must prove the database still retains the committed change. This scenario directly prevents mistaking snapshot restoration for database rollback.

## 12. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming Back automatically undoes the prior save | User sees old form while database retains new data | Display saved status and provide dedicated business edit/cancel actions |
| Holding a transaction across form input time | Prolonged locks, connections, and transaction timeouts | Open short transactions strictly around persisting service methods |
| Keeping entities/connections in flow scope | Snapshots or passivation may fail; data easily goes stale | Keep DTOs/IDs and reload through services |
| Using Cancel to delete committed records without rules | Lost history or violated business policies | Create a cancel/compensation workflow with status checks |
| Skipping version checks when restoring an old snapshot | Overwrites another user's updates | Use optimistic locking and conflict-resolution branches |
| Assuming an action runs only once because the flow transitioned | Refreshes or retries can repeat side effects | Design idempotent services and check state |
| Testing only flow state without checking the database | Misses committed writes or failed rollbacks | Test flow and persistence at both levels |

## 13. Decision workflow for choosing the right mechanism

When a user wants to "go back," "cancel," or "restore," first identify which state needs to change:

1. **Only returning to a prior screen or draft input:** use flow navigation/continuations and snapshots while the execution remains valid.
2. **Discarding unsaved data:** exit or finish the flow and clean up temporary data; no database rollback is needed if no write transaction ran.
3. **An in-flight write fails prior to commit:** let the transaction manager roll back that unit of work.
4. **Data already committed and must be changed again:** invoke a new business service to edit or compensate according to policy.
5. **Snapshot holds stale data:** reload data from the service and verify version before updating.
6. **Events may be resubmitted:** protect operations with idempotency and constraints at the business layer.

Spring Web Flow manages journey state; the transaction manager manages atomicity of database accesses; business services decide how to modify or compensate for committed changes. Keeping this boundary crisp prevents Back navigation and refreshes from giving the false impression that saved data was undone, while letting the application recover safely whenever a flow snapshot lags behind the real database state.
