# Committing and Non-Committing End-States

In the **Data and Transactions** chapter, this lesson explains how to choose termination points for a flow that writes data: when to commit changes, when to exit without committing, and which boundaries belong to Spring Web Flow versus service transactions. An ordering flow may end successfully after confirmation, yet also end because the user cancelled or data is no longer valid. These two outcomes should not share the same persistence policy.

Spring Web Flow orchestrates workflows via states, events, transitions, and end-states. When an application uses flow-managed persistence, an end-state can determine whether the flow's persistence context is committed. This mechanism is tied specifically to the flow-managed persistence context; it does not automatically control every transaction executed by services or external systems.

## 1. Distinguishing flow termination from data commit

An `end-state` determines that the flow has completed a business branch. Commit determines whether changes in the corresponding transaction/persistence context are persisted or discarded. The two concepts are related but not synonymous:

| Concept | Meaning | Example |
| --- | --- | --- |
| Flow termination | Ends the current flow execution or finishes a subflow to return results to the parent flow. | User confirms or cancels the process. |
| Commit | Persists managed changes in the corresponding transaction/persistence context. | Saves confirmed order status. |
| Rollback | Discards uncommitted changes in the corresponding transaction. | Drops temporary updates when user cancels. |
| Close persistence context | Releases the context and associated resources when its lifecycle ends. | Closes the context created for the flow. |

A flow can terminate without committing. That is still a valid termination: the user cancelled, the process was rejected, or the application took a stop branch. The flow execution ends; uncommitted changes inside the managed persistence context are not persisted as a committed branch.

Conversely, committing does not mean external actions can be undone or that every piece of flow data is saved automatically. Commit scope depends on the persistence context and transaction manager configured in the application.

## 2. Flow-managed persistence and the end-state `commit` attribute

Spring Web Flow supports managing a persistence context across the flow lifecycle via the `persistence-context` element. When configured with a compatible persistence provider and flow builder services, the flow owns a persistence context attached to its execution. The `commit` attribute on an end-state controls committing that context when the flow reaches that exit point.

Structural example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <persistence-context />

    <var name="booking" class="com.example.booking.Booking" />

    <view-state id="editBooking" view="booking/edit">
        <transition on="submit" to="reviewBooking" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="reviewBooking" view="booking/review">
        <transition on="confirm" to="confirmed" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="confirmed" commit="true" />
    <end-state id="cancelled" commit="false" />
</flow>
```

This example assumes the application already configured an appropriate persistence-context factory/provider in flow builder services. Add `<persistence-context />` only when the application genuinely uses flow-managed persistence; this element does not replace configuring a datasource, entity manager/session factory, or transaction manager.

On the `confirmed` branch, `commit="true"` requests committing changes in the managed persistence context when the flow ends. On the `cancelled` branch, `commit="false"` terminates the flow without committing those changes. Explicitly state the `commit` value on every end-state so business intent is easy to read and test; do not rely on implicit defaults when reading or upgrading configuration.

## 3. Modeling success and cancellation branches

Suppose a user creates a booking draft, updates details, and reviews before confirming. There are two main outcomes:

- **Confirm:** edits are accepted and must be committed.
- **Cancel:** unconfirmed edits in the flow's persistence context must not be committed.

You can model both branches clearly on transitions:

```xml
<view-state id="reviewBooking" view="booking/review">
    <transition on="confirm" to="confirmed">
        <evaluate expression="bookingService.prepareConfirmation(flowScope.booking)" />
    </transition>
    <transition on="cancel" to="cancelled" />
</view-state>

<end-state id="confirmed" commit="true">
    <output name="bookingId" value="flowScope.booking.id" />
</end-state>

<end-state id="cancelled" commit="false">
    <output name="result" value="'CANCELLED'" />
</end-state>
```

`prepareConfirmation` in this example only prepares edits inside the managed persistence context. It should not open an independent transaction and commit before the flow reaches the end-state if the goal is for the end-state to govern the commit. If a service executes a separate transaction that commits, understand that `commit="false"` on an end-state cannot undo that completed transaction.

End-state outputs represent data returned by the flow to its caller or parent flow. Outputs neither create a transaction nor prove that an external operation succeeded. On the confirmation branch, emit `bookingId` only after data is in a valid state under the application's commit workflow.

## 4. Boundary with service transactions

In Spring applications, services commonly use `@Transactional` to manage transactions for a unit of business work. Example:

```java
import org.springframework.transaction.annotation.Transactional;

public class BookingService {

    @Transactional
    public Booking confirm(Long bookingId) {
        Booking booking = repository.findById(bookingId)
                .orElseThrow(() -> new BookingNotFoundException(bookingId));

        booking.confirm();
        return booking;
    }
}
```

When `confirm` returns normally, the transaction managed by Spring's transaction manager can commit according to propagation settings and the active transaction. If the method throws an exception, rollback behavior depends on exception type and rollback rules. This is the service's transaction boundary.

The `commit` attribute of an end-state is not a global switch for every `@Transactional` in the application. If a service already committed its own transaction before the flow reached the end-state, and the flow later terminates with `commit="false"`, the service's changes remain committed. Likewise, a service configured with `REQUIRES_NEW` can commit independently of any transaction surrounding the flow.

Therefore, choose a consistent strategy:

1. Use flow-managed persistence when you want the persistence context tied to the flow lifecycle and need commit decisions at end-states.
2. Use service transactions for short, independent business operations with explicit commit boundaries.
3. If combining both mechanisms, explicitly document which persistence context/transaction is shared, which propagation is used, and which changes commit before the flow finishes.

Never hold a database transaction open while the user thinks across multiple screens. Multi-step workflows can drag on, and users may abandon pages or lose connectivity. Keep transactions at short processing boundaries; if temporary state is needed across requests, use drafts or an appropriate persistence context and verify concurrency behavior.

## 5. Commits do not undo external side effects

Rollbacks apply only to changes managed by a rollback-capable transaction. They do not automatically recall sent emails, HTTP requests sent to external systems, emitted notifications, or funds captured by a payment gateway.

For instance, if a flow calls a confirmation email service and later ends with `commit="false"`, the sent email can still reach the recipient. If a flow calls a payment gateway and the charge succeeds, an internal database rollback cannot automatically refund the money.

For external side effects, you should:

- Send notifications only after business state commits, or write an outbox event inside the same transaction and let a worker deliver notifications.
- Use idempotency keys for payment requests, order creation, and callbacks so duplicate requests never execute business actions twice.
- For non-rollbackable operations, design compensating actions such as refunds or reservation cancellations in dedicated workflows.
- Record explicit intermediate states such as `PENDING`, `CONFIRMED`, `CANCEL_REQUESTED`, or `REFUND_PENDING`.

Do not invoke external APIs inside a database transaction assuming a rollback will revert both systems. Use appropriate distributed consistency patterns such as outbox, saga, or compensation.

## 6. Non-committing termination differs from errors and exception rollbacks

An end-state with `commit="false"` is an intentional exit branch. It differs from an exception thrown mid-processing:

| Situation | How the flow terminates | What to note |
| --- | --- | --- |
| User cancels | Goes to cancel end-state with `commit="false"`. | Normal completion without committing the flow's persistence context. |
| Business rejection | Goes to rejection end-state with explicit commit policy. | May need to record a rejection trail in a separate service transaction. |
| Service throws exception | Exception propagates through flow/transaction error handling. | Rollback depends on transaction manager and rollback rules; does not necessarily reach cancel end-state. |
| Session or execution expires | Flow execution can no longer resume. | Needs cleanup policy for context and temporary data; never assume an end-state ran. |
| Flow finishes successfully | Goes to the appropriate commit end-state. | Only changes within the associated transaction/context are affected by the commit. |

If you need to record a cancellation reason, persist it via a short, independent service transaction, or return the cancellation result to the parent flow. Never set `commit="true"` on a cancellation branch just to save a message if doing so also commits unconfirmed business edits. Separate audit/draft data from changes intended to roll back.

## 7. Choosing commit policies across multiple end-states

A real-world flow can have more outcomes than just success and cancel:

```xml
<end-state id="confirmed" commit="true">
    <output name="result" value="'CONFIRMED'" />
    <output name="bookingId" value="flowScope.booking.id" />
</end-state>

<end-state id="cancelled" commit="false">
    <output name="result" value="'CANCELLED'" />
</end-state>

<end-state id="rejected" commit="false">
    <output name="result" value="'REJECTED'" />
</end-state>
```

Common policies:

| End-state | Commit | Reason |
| --- | --- | --- |
| `confirmed` | `true` | Persist changes confirmed by the user. |
| `cancelled` | `false` | Discard unaccepted temporary changes. |
| `rejected` | `false` | Do not persist unaccepted business edits. |
| `previewFinished` | Depends on intent | If preview-only, do not commit; if preview records business state, define an explicit transaction. |

Do not decide commit behavior based solely on the end-state name. Identify which data changed, which persistence context holds those changes, and whether the outcome should persist. A `rejected` branch may still need an audit log entry, which should be written via a dedicated intentional transaction rather than committing the whole persistence context containing rejected edits.

## 8. Subflows and commit policies

A subflow has its own flow execution and flow scope, though it may run within the parent flow's conversation. When a subflow ends, the parent flow receives an event matching the end-state along with any declared outputs. If using flow-managed persistence, verify which flow creates the persistence context and how commit scope applies in your actual setup.

Example parent flow invoking a payment subflow:

```xml
<subflow-state id="payment" subflow="payment">
    <input name="bookingId" value="flowScope.booking.id" />
    <transition on="paid" to="confirmed">
        <evaluate expression="currentEvent.attributes.transactionId"
                  result="flowScope.transactionId" />
    </transition>
    <transition on="cancelled" to="cancelled" />
</subflow-state>
```

The subflow can terminate with `paid` or `cancelled` and emit `transactionId` as appropriate. Do not assume `commit="false"` on the parent flow's end-state rolls back a transaction that the payment service or subflow already committed independently. Inspect the transaction manager, persistence context factory, and service propagation in the running configuration.

For real payments, the service should verify status with the provider and record transaction state in its own business transaction. Subflows only coordinate steps and return outcomes; the parent flow's end-state cannot substitute for refund or compensation workflows.

## 9. Testing commits and non-committing exits

Tests must verify data state in the persistence store, not merely that the flow reached the expected end-state.

| Scenario | What to test |
| --- | --- |
| Flow ends at `confirmed`, `commit="true"` | Changes in the flow-managed persistence context commit and are readable from a fresh transaction. |
| Flow ends at `cancelled`, `commit="false"` | Uncommitted context changes roll back / do not appear in durable storage. |
| Flow ends at `rejected` | No rejected business edits persist aside from specifically designed audit records. |
| `@Transactional` service committed before end-state | Verify data persists even when the flow end-state specifies `commit="false"`. |
| Service throws exception | Verify rollback follows actual transaction boundaries and rollback rules. |
| API/email invoked before flow terminates | Verify side effects are not treated as rolled back alongside the database. |
| Subflow ends | Verify expected output/event and parent-child transaction/context behavior under config. |
| User submits duplicate events | Verify the commit action does not create duplicate data or transactions. |

Flow execution tests can assert states, events, and outputs. To verify commit/rollback, add integration tests with a test database and real transaction manager. After the flow ends, open a fresh transaction or query via a repository in a new transaction to re-read data; do not assert using the same persistence context still holding entities in memory.

For non-committing branches, tests should make an observable modification before the end-state, finish via `commit="false"`, and confirm the modification was not saved. For committing branches, run the same scenario ending via `commit="true"` and verify the modification persisted. Add tests for `REQUIRES_NEW` or independent transactions if your application uses that propagation.

## 10. Common design mistakes

- **Assuming `commit="false"` rolls back every operation in the flow:** the attribute affects only the matching flow-managed persistence context; already-committed service transactions are not reverted.
- **Using a cancellation end-state to handle exceptions:** exceptions may route through exception handlers and transaction rollback rules without passing through the cancel end-state.
- **Holding a database transaction open across multiple screens:** user wait times can be long, holding locks and resources. Use short transactions and appropriate draft states.
- **Committing a rejection branch just to save an audit record:** can accidentally persist rejected business edits. Isolate audits into a separate transaction.
- **Assuming rollback recalls emails or payments:** external side effects require outbox, idempotency, or compensating actions.
- **Asserting only end-state in tests:** reaching the right state does not prove the database committed or rolled back. Re-query inside a fresh transaction.
- **Omitting explicit commit policy:** success, cancel, and reject branches become hard to review. Specify explicit values on every end-state when using flow-managed persistence.

## 11. Implementation checklist

For a booking flow, implement in this sequence:

1. Identify which data is edited during user input and which data must persist long-term.
2. Choose flow-managed persistence if a flow-lifecycle persistence context is needed; configure compatible provider, transaction manager, and flow builder services.
3. Define `confirmed` with `commit="true"` and `cancelled` with `commit="false"`.
4. Keep independent service transactions short-scoped; do not let a service commit early if the end-state is meant to govern that change.
5. Separate audits and external side effects from rollback-dependent edits; use outbox/idempotency or compensation when needed.
6. Test both flow execution and database state after the flow finishes.
7. Specifically test exception branches, timeouts, duplicate callbacks, and subflows to confirm transaction boundaries match design.

Once complete, each end-state clearly expresses its business outcome and corresponding commit policy. The flow orchestrates confirmation, cancellation, or rejection; the persistence context and transaction manager govern which data changes are saved; services own independent business transactions; and external side effects are handled with proper mechanisms instead of expecting a database rollback to reverse them.
