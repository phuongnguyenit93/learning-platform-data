# Returning to an old state when data changed outside the flow

## Context and objectives

This lesson belongs to the **Browser History** chapter of the `SPRING_WEB_FLOW` module. Spring Web Flow models multi-step web journeys using states, events, transitions, and subflows. In a wizard such as booking, registration, or checkout, a user may click the browser's Back button to return to a previous screen, reopen a previously viewed page, or resend a request. This behavior involves browser navigation history and flow execution restoration capability.

A common misconception is assuming that when the browser returns to an old state, the entire system also reverts to its earlier state. In reality, Spring Web Flow can restore a snapshot of the flow execution, yet that snapshot does not roll back database transactions, reverse external service calls, or guarantee that business data is still accurate as of when the snapshot was taken. While the user was away from the screen, prices, inventory, access permissions, or reservation statuses may have changed.

After this lesson, you will be able to:

- Distinguish the browser's Back button from a backward transition defined by the flow.
- Explain how continuations and snapshots support restoring a flow execution.
- Distinguish data inside a flow snapshot from live data outside the flow.
- Handle changed data when the user returns to an old screen.
- Prevent duplicate submits and side effects from executing multiple times.
- Design tests for Back, Forward, refresh, multiple tabs, and data conflicts.

## 1. Two kinds of "going back" have different meanings

In a multi-step flow, a user can go back in two ways:

**The browser's Back button** moves to an earlier entry in browser history. The browser may reload the old URL, use cached content, or resend a request depending on how the page was generated and browser behavior. If the URL contains information identifying an old continuation and the corresponding snapshot still exists in the flow execution repository, Spring Web Flow can restore the flow state at that point.

**A backward transition defined by the flow** is a business or navigation event handled by the application, such as a `back` event from a confirmation state to an editing state. The flow can run actions before transitioning: reloading prices, clearing invalid selections, recalculating fees, or displaying a notice that data has changed.

| Criterion | Browser Back | Flow's backward transition |
| --- | --- | --- |
| Who controls it | The browser | The flow definition and application |
| How it works | Goes to prior entry in browser history | Emits an event and executes the declared transition |
| Can restore an old state | Yes, if URL/continuation and snapshot are still valid | Flow transitions to target state per current logic |
| Can run business logic | Should not assume a specific transition will run | Can explicitly declare actions and data checks |
| Rolls back database or external services | No | Not automatically; requires dedicated business logic |
| Control over messages and error branches | Limited, depends on restored request | Proactively declared in the flow |

The Back button is a browser navigation action, not a rollback command. If business rules require users to go back and edit details, provide an in-app "Back" button tied to a specific event and transition. Browser Back can still be used, so the application must handle both paths safely.

## 2. Flow execution snapshots and continuations

Spring Web Flow manages a flow's progress through a flow execution. As the flow moves through states and pauses to render a view, the framework can save a snapshot of the execution. A continuation represents a restorable point in execution history. Flow URLs typically carry information identifying the execution and continuation so the next request can continue the right progress.

Conceptual flow:

1. The user launches the flow; the framework creates a flow execution.
2. The flow processes states and events, then pauses at a view-rendering point.
3. The execution repository saves restorable state and creates a matching continuation key.
4. The browser receives the flow execution URL at that point.
5. The user continues the journey; the flow advances to a new state and may create the next snapshot.
6. If the user returns to a URL containing an old continuation, the repository can restore that snapshot if the snapshot still exists and the execution remains valid.

Example journey:

```mermaid
flowchart TD
    A["Enter details"] --> B["Confirm"]
    B --> C["Completed"]
    C -. "Browser Back to old URL" .-> B
    B -. "Restore continuation if available" .-> D["Snapshot at confirmation step"]
    D --> E["Re-render confirm state"]
```

The diagram illustrates returning to an earlier execution point. Restoring a snapshot only restores the state belonging to the flow execution saved at that moment. It does not revert external systems to an old state.

### What does a snapshot store?

A snapshot serves to restore the flow's runtime state, which can include the current state, flow session, scopes, and flow data needed to continue. Exact scope depends on version, execution repository, snapshot factory, and application configuration.

Do not treat a snapshot as a copy of the entire system. For example, if `flowScope` holds a reservation code and a previously read price, the snapshot can restore those values. However, a snapshot does not automatically restore:

- Inventory counts in the database.
- Payment status at the payment gateway.
- User permissions that were just revoked.
- Product prices that were just updated.
- An appointment slot that was just booked by someone else.
- Emails or notifications already sent.
- A committed transaction.

This is the critical boundary between flow control state and external business state.

### Snapshot count limits

Execution repositories typically enforce a policy limiting the number of retained snapshots/continuations to control memory and storage overhead. If an old continuation has been evicted, the old URL may no longer be restorable. Executions can also become invalid due to timeouts, session expiration, or flow completion.

Do not rely on a default snapshot count without checking the active configuration and version. When designing an application, determine how far back users need to go, expected request traffic, snapshot size, and execution lifetime. If a user returns to a continuation that no longer exists, the application must display an understandable message and guide them to restart or continue from a valid point.

## 3. Why can data in an old state be stale?

Suppose a user is booking a hotel room:

1. The user selects a room and sees a price of 2,000,000 VND.
2. The flow moves to the confirmation screen; price and room info are stored in `flowScope`.
3. The user opens another tab or leaves the page for a while.
4. Someone else books the last room, or the price is updated.
5. The user clicks Back and sees the old snapshot.

If the application immediately uses the price in the snapshot to confirm the order, it could create an order at a price no longer accepted or confirm a sold-out room. A snapshot only proves the flow once held that data; it does not prove the data is still true right now.

Types of data that commonly change outside the flow:

| Data | What can change | Risk when using an old snapshot |
| --- | --- | --- |
| Prices and promotions | Price expired, discount code revoked | Confirming wrong price or applying invalid offer |
| Inventory and schedules | Product out of stock, time slot taken by someone else | Overselling or double-booking |
| Access permissions | User role or permission changed | Allowing continuation of an action no longer authorized |
| Record status | Record locked, verified, or updated elsewhere | Showing stale data or allowing an invalid action |
| Payment | Transaction already processed at payment gateway | Sending payment request a second time |
| Quotas and deadlines | Quota exhausted, registration window closed | Accepting an action past eligibility |
| Reference data | Catalog, exchange rate, or policy changed | Computing results under outdated rules |

Not all data needs reloading on every render. Classify data by volatility and the consequence of using stale data. Low-risk display data can be kept for user reference; data governing permissions, pricing, inventory, or transactions must be rechecked at the point of business execution.

## 4. Distinguishing flow data from live external data

A useful design approach is storing IDs and user choices in the flow, while reloading mutable data from services when needed.

For example, `flowScope` holds:

- `bookingId` or `productId`.
- User-entered selections.
- The data version the user confirmed.
- A correlation ID or idempotency key for the business operation.
- Temporary results needed to re-render the form.

When confirmation is needed, the service loads current data from the authoritative source:

- Current price and promotion terms.
- Current inventory or booking availability.
- User's current permissions.
- Transaction status and record status.
- Current version of the record.

For example, instead of holding a whole entity in `flowScope` and trusting it is always fresh, the flow keeps only the ID and version:

```java
public class BookingSelection {
    private Long bookingId;
    private Long expectedVersion;
    private String idempotencyKey;

    // getters and setters
}
```

When the user confirms, the service loads the latest record and checks conditions before writing:

```java
@Transactional
public ConfirmationResult confirm(
        Long bookingId,
        Long expectedVersion,
        String idempotencyKey) {

    ConfirmationResult previous =
            confirmationRepository.findByIdempotencyKey(idempotencyKey);

    if (previous != null) {
        return previous;
    }

    Booking booking = bookingRepository.findByIdForUpdate(bookingId)
            .orElseThrow(BookingNotFoundException::new);

    if (!booking.isOpen()) {
        throw new BookingNoLongerAvailableException();
    }

    if (!booking.getVersion().equals(expectedVersion)) {
        throw new BookingChangedException();
    }

    // Check current price, permissions, inventory, and conditions.
    // Record confirmation within the appropriate transaction boundary.
    return confirmationService.confirm(booking, idempotencyKey);
}
```

This is an illustrative example. Repository names and record-locking mechanisms depend on application architecture. The key point is verifying current data and writing the result in one consistent transaction, rather than checking only when rendering the confirmation screen.

## 5. Designing transitions when the user goes back

If the user uses the application's Back button, the flow can define an explicit transition and run necessary actions before rendering the prior state.

Example:

```xml
<view-state id="confirmBooking" view="booking/confirm">
    <transition on="back" to="editBooking" validate="false">
        <evaluate expression="bookingService.refreshSelection(flowScope.bookingId)"
                  result="flowScope.currentBooking"/>
    </transition>

    <transition on="confirm" to="completed">
        <evaluate expression="bookingService.confirm(flowScope.bookingId,
                         flowScope.expectedVersion,
                         flowScope.idempotencyKey)"
                  result="flowScope.confirmationResult"/>
    </transition>
</view-state>
```

In the example, the `back` event is an application event. The action reloads data before returning to the editing state. The `confirm` event invokes the service to validate and confirm against current data.

Other approaches can be used depending on business rules:

- Reload current data and repopulate the form.
- Keep user-entered values while displaying a warning that price or status changed.
- Route the user to a conflict-resolution state.
- Ask the user to reconfirm after viewing updated data.
- Clear expired selections and prompt the user to choose again.

It is important to distinguish user-entered data from system-determined data. For example, when returning to a room booking screen, you can keep user-entered notes while reloading prices and room availability. Do not mechanically overwrite the whole form if doing so erases text the user is composing.

### Handling conflicts with versions

If data was updated by someone else while the flow was open, a version or timestamp can detect the conflict. On confirmation, the service compares the version the user saw against the current version:

- If they match, proceed per business rules.
- If they differ, do not silently overwrite; return a conflict outcome.
- The flow transitions to a state announcing the change, showing updated data, and asking the user to decide again.

This applies optimistic locking or version checks at the business layer. Do not compare only in the UI because data can change right after the page renders.

## 6. Browser Back does not undo side effects

A multi-step journey may perform side effects before the flow ends: holding a reservation, creating a record, sending an email, calling a payment gateway, or updating a record. If the user returns to an old snapshot, those side effects may still have occurred.

Example:

1. User clicks "Pay".
2. Application sends a request to the payment gateway.
3. Payment gateway approves and records the transaction.
4. Flow transitions to the completion screen.
5. User clicks Back to the confirmation screen.
6. User clicks "Pay" again.

If the payment action is called again without protection, the application can create a duplicate transaction. Browser Back cannot undo the first transaction.

### Use idempotency for operations with side effects

A critical operation should have an idempotency key or unique business identifier. The server saves processing results keyed by it. If a request repeats the same key, the service returns the existing outcome or handles it safely instead of executing the side effect again.

The key should belong to a logical operation, not just an HTTP request. If the user starts a brand-new transaction after the previous one was canceled, the new operation needs a new key. Do not generate a new key on every browser Back/refresh if it is still the same confirmation operation.

Operations that commonly need idempotency:

- Charging payments or requesting refunds.
- Creating orders or booking appointments.
- Reserving or deducting inventory.
- Sending business-significant notifications.
- Sending commands to external systems.

For emails or notifications, store send status and a business event ID to avoid duplicate sends if an action re-runs.

### When business undo is required

If a user can cancel after a side effect has occurred, design a dedicated business action: cancel order, release hold, void, or refund transaction per policy. Never use browser Back as a cancellation mechanism. Compensating actions can fail or require asynchronous processing, so clear statuses such as `cancellationPending`, `cancelled`, or `refundPending` are needed.

## 7. Refresh, Forward, and resending requests

Browser Back is not the only situation that can take a user back to an old URL.

| Action | What can happen | How to design |
| --- | --- | --- |
| Back | Browser opens prior URL/entry; flow may restore old continuation | Recheck live data before critical actions; provide explicit back transitions |
| Forward | Browser returns to a forward entry | Verify execution/continuation is still valid and do not repeat side effects |
| Refresh | Reloads current URL; depending on request, may re-render or resend POST | Use appropriate post-processing redirect and idempotency for writes |
| Open link in new tab | May resume same execution or start another flow depending on URL | Define clear multi-tab and execution-key policies |
| Double-click | Two requests may arrive near concurrently | Guard duplicate submit in UI and protect on server via idempotency/transactions |
| Restore tab after closing browser | Browser may restore old URL while session or snapshot expired | Show expired status and restart instructions |

Post/Redirect/Get (PRG) is a useful pattern to reduce the browser resending a POST when the user refreshes after form processing. Within a flow, understand how Spring Web Flow generates flow execution URLs and redirects on pause under your specific configuration; do not apply PRG mechanically if it breaks required continuations or events. Even with redirects, write operations still need idempotency because requests can be resent from many sources.

## 8. Multiple tabs and multiple continuations

A user can open the same flow in multiple tabs. Each tab can hold a URL with its own execution key/continuation. However, tabs normally share the `HttpSession`. If the application saves wizard business data into a fixed session attribute, two tabs can overwrite each other's data.

Best practices:

- Keep each journey's data inside its corresponding execution's `flowScope`.
- Do not use a single session key like `currentOrder` for all wizards.
- If data must be shared among flow sessions within one execution, consider `conversationScope` and clearly define ownership.
- Do not use `conversationScope` to share across two independent executions.
- Validate business data using versioning and idempotency in the service.
- Test two tabs sending concurrent requests, including both confirming the same resource.

If one tab returns to an old continuation while another tab already updated data or completed the business action, the flow must detect current status and show the matching result. The first tab's snapshot has no right to overwrite the system's newer state.

## 9. Snapshots, serialization, and data in flowScope

Data in `flowScope` or `viewScope` may be stored in snapshots to restore executions. Therefore, consider size, serializability, and stability of stored objects.

Avoid keeping long-lived inside flow scope:

- `HttpServletRequest`, `HttpServletResponse`, or streams.
- JDBC connections, Hibernate Sessions, or request-bound objects.
- Entities actively managed by a persistence context.
- Very large objects or ones containing complex circular references.
- Caches of external data without freshness checks.

Prefer storing IDs, versions, small DTOs, and user choices. When fresh data is needed, call the service to reload it. If a mutable object must be stored, define how it is serialized, versioned, and validated on restore.

When a snapshot is restored, do not assume every external dependency outside the flow was also restored. Spring beans, services, and the database remain current application resources. The flow should invoke services when needed to obtain the latest state rather than holding references to runtime resources.

## 10. Testing browser history and externally changed data

Tests should cover both snapshot restoration and business data correctness. Important scenarios:

| Test case | How to execute | What to verify |
| --- | --- | --- |
| Back to previous state | Go from input to confirm, then use Back | Old continuation restores if snapshot remains; state renders accurately |
| Back after external data changed | Update price or record status in service then go back | Application does not treat snapshot as latest business data |
| In-app `back` transition | Emit `back` event | Refresh action runs per design and flow reaches target state |
| Expired continuation | Use old URL after snapshot evicted or execution expired | Application displays recovery guidance instead of cryptic technical error |
| Forward | Go Back then Forward | Flow does not re-execute unintended side effects |
| Refresh after submit | Refresh result page of a write operation | No duplicate order/transaction created |
| Double submit | Send two confirm requests nearly simultaneously | Only one logical operation recorded |
| Version conflict | Update record from another execution before confirming | Service detects conflict and flow asks user to resolve |
| Two tabs | Open two executions in the same `HttpSession` | Flow data does not mix; business conflicts detected |
| Permissions revoked | Revoke permissions after flow entered confirm screen | Service verifies current permissions before sensitive action |
| Cancel after side effect | Hold reservation then request cancellation | Dedicated compensating business action exists, not relying on Back |

When testing continuations, use URLs/flow execution keys genuinely produced by the application in tests or the test environment. Never fabricate keys. Also test snapshot limit and timeout configurations to understand the window within which users can go back.

## 11. Troubleshooting procedure when users report Back shows stale data

When receiving a report that a user went back a step and saw stale data, investigate in order:

1. Record the flow ID, execution key/continuation, state, and related request URL; do not log sensitive personal data.
2. Determine whether the user used browser Back/Forward, refresh, or an in-UI back event.
3. Check whether the continuation restored an old snapshot or the browser merely rendered cached content.
4. Identify which data came from flow scope and which was loaded from the database/service.
5. Check when external data changed relative to when the snapshot was created.
6. Check whether the confirm action reloads data and verifies current version/permissions/inventory.
7. Check whether side-effecting operations have an idempotency key or anti-duplication mechanism.
8. Check whether the execution repository still holds required snapshots and whether timeout/snapshot limits are appropriate.
9. Add tests reproducing the exact Back/Forward/refresh sequence and external data changes.

This investigation distinguishes snapshot restoration issues from stale data bugs, browser caching quirks, or services failing to recheck current state.

## 12. Design checklist

- [ ] Clearly distinguish browser Back from flow backward transitions.
- [ ] Understand your active version's execution repository and snapshot/continuation storage policy.
- [ ] Identify which data belongs to the flow snapshot and which must be reloaded from services.
- [ ] Never treat snapshot restoration as a database or external service rollback.
- [ ] Reload and validate price, inventory, permissions, and status at confirmation time.
- [ ] Use versioning/optimistic locking to detect changed data.
- [ ] Use idempotency for payments, order creation, reservations, and retryable side effects.
- [ ] Design dedicated cancel/compensation actions if business rules require undoing operations.
- [ ] Provide branches for expired continuations or missing snapshots.
- [ ] Never store requests, responses, connections, or unsuitable runtime entities in flow scope.
- [ ] Test Back, Forward, refresh, double submit, and multiple tabs.
- [ ] Inform users clearly when data has changed and reconfirmation is required.

## 13. Practice exercise

Build an appointment-booking flow with three states: choose slot, confirm, and completed. When the user selects a slot, the flow stores `slotId` and `expectedVersion` in `flowScope`. Before confirmation, another user can book that same time slot.

1. Simulate a user advancing from slot selection to confirmation, then clicking browser Back.
2. Explain which data is restored from the flow snapshot and which data must be reloaded from the service.
3. Update the slot status from another execution and then return to the confirmation screen.
4. Design a confirmation service checking current availability and version.
5. If the version changed, route the flow to a conflict-notification state asking the user to pick another slot.
6. Add an idempotency key so double-clicking or refreshing does not create two bookings.
7. Create an application `back` transition and compare it with browser Back.
8. Test expired continuations, Forward, two tabs, and canceling after placing a hold.

**Completion criteria:** learners can explain what a continuation snapshot restores and does not restore; distinguish browser Back from flow transitions; detect externally changed data; and design confirmations safe against stale data and repeated requests.

## Conclusion

Spring Web Flow can use snapshots and continuations to support restoring an earlier execution point when users navigate using browser history. This only restores flow state per the repository; it does not roll back databases, payment transactions, or external system changes. Applications must recheck live data at confirmation time, detect conflicts using versions, protect side effects with idempotency, and provide controlled backward transitions. That way, users can go back or continue their journey without corrupting business data or repeating operations.
