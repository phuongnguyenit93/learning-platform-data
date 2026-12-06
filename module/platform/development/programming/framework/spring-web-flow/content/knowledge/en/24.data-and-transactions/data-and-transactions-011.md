# Avoiding Premature Persistence of Unconfirmed Edits

In the **Data and Transactions** chapter, this lesson explains how to keep a user's unconfirmed edits in a pending state during a Spring Web Flow journey, and persist official business changes only at the appropriate moment. In the **SPRING_WEB_FLOW** module, states, events, transitions, and subflows structure multi-step workflows; form binding transfers request data into the model; scopes retain drafts between steps. Transaction boundaries must be designed so that entering data, reviewing, going back, or cancelling never accidentally alters confirmed system data.

An ordering workflow is a clear example. A user might change the address, pick a delivery method, and enter a promo code before clicking "Confirm". If leaving each screen updated the real order immediately, the order would change before the user agreed. If the user navigated back or closed the browser, official data would already be partially written, making it hard to tell which choice was final.

## Distinguishing drafts from confirmed changes

In a multi-step flow, data typically moves through three semantically distinct states:

| State | Meaning | Suitable storage |
|---|---|---|
| Draft | Values the user is entering or editing, subject to change or cancellation | DTO in flow scope; or a separate draft store if long-term persistence is needed |
| Validated | Data validated at a step, yet may still need re-validation before confirmation | Draft paired with time-bounded validation results |
| Confirmed (committed) | Business changes accepted and officially recorded | Aggregate and business data store inside a transaction |

Binding a form into a DTO is not the same as writing data to the database. Similarly, transitioning from an input view-state to a review view-state does not mean the business operation is complete.

~~~mermaid
flowchart TD
    A["Launch flow / load current data"] --> B["Create draft"]
    B --> C["Enter and edit form"]
    C --> D["Bind into draft in flow"]
    D --> E["Validate data and display review"]
    E -->|"Go back to edit"| C
    E -->|"Cancel"| F["Discard draft"]
    E -->|"Confirm"| G["Service re-validates"]
    G --> H{"Preconditions still valid?"}
    H -->|"No"| I["Return error or ask to update draft"]
    I --> E
    H -->|"Yes"| J["Transaction writes official data"]
    J --> K["Complete flow"]
~~~

This model establishes a clear boundary: input states mutate only the draft; a final confirmation operation invokes a business service to validate and write data. If the user cancels before that point, the draft can be discarded without having to undo edits on the primary aggregate.

## Why not hold a transaction across the entire flow?

Spring Web Flow typically processes a journey across multiple HTTP requests. Users can take minutes or longer to step through screens, read details, edit inputs, or leave the page temporarily. A database transaction must not be opened at flow start and kept open until the user clicks Confirm.

Long transactions can hold locks, tie up connections, increase deadlock risk, and keep database resources pinned while the user is idle. Furthermore, a transaction generally cannot survive safely across multiple HTTP requests or an application deploy/restart.

Instead, every service call that needs to write data should use a short, purposeful transaction. Through most of the journey, the flow operates solely on a draft DTO. At the confirmation step, the service opens a transaction, loads current business data, checks preconditions, writes changes, and commits.

| Moment | Recommended action | Transaction boundary |
|---|---|---|
| Flow launch | Load current data and create draft | Short read transaction if needed |
| User submits form | Bind allowed fields into draft | No aggregate write transaction needed |
| Transition to review screen | Validate input and compute preview details | Can invoke short read/calculation services |
| Go back or cancel | Modify draft or discard draft | Do not write aggregate merely for navigation |
| Final confirmation | Re-verify and write official changes | One short business transaction |
| Send notifications or call external services | Emit events after changes commit | Use reliable event publishing; never hold transaction open waiting on network |

Do not place **`@Transactional`** on a method orchestrating the whole flow expecting the transaction to span requests. Place the boundary on the business service executing one cohesive operation. Actual transaction behavior also depends on propagation, transaction manager, and how the service is invoked via Spring proxies.

## Holding pending edits in flow scope

A dedicated form DTO separates user-editable inputs from the business entity. The DTO can hold proposed values, the aggregate ID, and the version the user saw when editing began.

Example:

~~~java
public class BookingDraft {
    private String bookingId;
    private long expectedVersion;

    private String recipient;
    private String addressLine;
    private String postalCode;
    private String deliveryMethod;
    private String promotionCode;

    public String getBookingId() {
        return bookingId;
    }

    public long getExpectedVersion() {
        return expectedVersion;
    }

    public String getRecipient() {
        return recipient;
    }

    public void setRecipient(String recipient) {
        this.recipient = recipient;
    }

    public String getAddressLine() {
        return addressLine;
    }

    public void setAddressLine(String addressLine) {
        this.addressLine = addressLine;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }

    public String getDeliveryMethod() {
        return deliveryMethod;
    }

    public void setDeliveryMethod(String deliveryMethod) {
        this.deliveryMethod = deliveryMethod;
    }

    public String getPromotionCode() {
        return promotionCode;
    }

    public void setPromotionCode(String promotionCode) {
        this.promotionCode = promotionCode;
    }
}
~~~

This is a condensed example; your application's constructor/factory creates the DTO from loaded data. Fields such as final price, payment status, owner, or approval rights should never be trusted from the request. They must be re-determined from server-side data and rules.

In the flow, the draft variable can persist across view-states:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="bookingDraft"
         class="com.example.booking.BookingDraft" />

    <action-state id="loadDraft">
        <evaluate expression="bookingService.loadEditableDraft(bookingId)"
                  result="flowScope.bookingDraft" />
        <transition to="details" />
    </action-state>

    <view-state id="details"
                view="booking/details"
                model="bookingDraft">
        <binder>
            <binding property="recipient" />
            <binding property="addressLine" />
            <binding property="postalCode" />
            <binding property="deliveryMethod" />
            <binding property="promotionCode" />
        </binder>
        <transition on="review" to="review" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="edit" to="details" />
        <transition on="confirm" to="commitBooking" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <action-state id="commitBooking">
        <evaluate expression="bookingCommandService.confirm(flowScope.bookingDraft)"
                  result="flowScope.confirmation" />
        <transition to="completed" />
    </action-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
~~~

The example shows view-states working with **`bookingDraft`**; the final action-state invokes the confirmation service. In a real application, the flow must explicitly handle validation outcomes, business errors, and concurrency errors before reaching an end-state. Never transition to completed unless the service confirms commit succeeded.

**`flowScope`** retains data for the lifetime of a flow execution. It does not make data durable across every kind of restart, nor does it replace repositories or draft storage. If your repository requires serialization, the DTO and its object graph must be compatible with snapshot storage. If users need to return hours or days later, consider persisting drafts separately in the database with explicit ownership and expiration.

## Persisting the aggregate only at final confirmation

The confirmation service should perform all necessary checks inside a short transaction. It loads the latest aggregate, verifies the user's permission to act, checks version, recalculates critical values, and persists changes.

Example:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BookingCommandService {
    private final BookingRepository bookingRepository;
    private final ShippingService shippingService;
    private final PromotionService promotionService;

    public BookingCommandService(
            BookingRepository bookingRepository,
            ShippingService shippingService,
            PromotionService promotionService) {
        this.bookingRepository = bookingRepository;
        this.shippingService = shippingService;
        this.promotionService = promotionService;
    }

    @Transactional
    public Confirmation confirm(BookingDraft draft, String actorId) {
        Booking booking = bookingRepository
                .findById(draft.getBookingId())
                .orElseThrow(BookingNotFoundException::new);

        booking.assertCanBeEditedBy(actorId);
        booking.assertVersion(draft.getExpectedVersion());

        ShippingQuote quote = shippingService.quote(
                draft.getAddressLine(),
                draft.getPostalCode(),
                draft.getDeliveryMethod());

        Promotion promotion =
                promotionService.findApplicable(draft.getPromotionCode(), booking);

        booking.updatePendingDetails(
                draft.getRecipient(),
                draft.getAddressLine(),
                draft.getPostalCode(),
                draft.getDeliveryMethod(),
                quote,
                promotion);

        booking.confirm();
        bookingRepository.save(booking);

        return Confirmation.from(booking);
    }
}
~~~

Class and method names in the example are illustrative. In a real implementation, **`actorId`** must come from server-side authentication context; never read user identity from the DTO. **`assertVersion`** can be implemented via a business version check or optimistic locking with an **`@Version`** field on the entity. On concurrent modification, the service must return a conflict outcome so the flow asks the user to reload or re-confirm data.

All operations needing atomicity within the same transaction must participate in the same transaction manager. If updating the booking, writing history, and creating an outbox record reside in one database, they can commit or roll back together. If the service calls an external system over HTTP, a database transaction cannot automatically roll back side effects in that external system.

Do not update individual aggregate fields every time the user leaves a view-state hoping a cancel button can restore the old state. Recovering after commit requires dedicated compensating business logic and may not be able to reverse every effect.

## When automatic draft saving is required

Some workflows must retain input if the user closes the browser or loses connectivity. In that case, you can auto-save to a separate draft store. A draft record can include fields such as:

| Field | Purpose |
|---|---|
| draftId | Draft identifier |
| ownerId | Owning user or principal |
| aggregateId | Business aggregate being edited |
| payload | Validated draft data |
| status | PENDING, SUBMITTED, DISCARDED, or EXPIRED |
| expiresAt | When the draft expires |
| version | Version for concurrent update control |

Auto-saving into a draft table is still a database write, but it leaves the confirmed aggregate untouched. When the user clicks Confirm, the service loads the draft, re-checks permissions and aggregate state, and applies edits to the aggregate inside a transaction. After commit succeeds, the draft is marked submitted or closed under the same consistency rules.

Avoid treating a draft table as unbounded storage. Enforce expiration times, read/write permissions, expired-draft cleanup, and handling when two tabs edit the same draft. If draft data is sensitive, restrict stored fields and protect data according to application policy.

## Validation before and during confirmation

Step-by-step validation helps users fix mistakes early, yet those checks can become stale as the journey continues. Prices, inventory, promotions, ownership, or booking status can change between review and clicking confirm.

Checks can be divided into three layers:

- **Form validation:** formatting, required fields, length limits, and data types when leaving a screen.
- **Pre-review business checks:** calculating quotes, verifying service areas, checking whether options are feasible at that time.
- **Final checks in the service:** re-verifying permissions, current status, pricing/inventory/promotions, aggregate version, and preconditions before commit.

For example, the flow might show an estimated shipping fee on the review screen. When the user confirms, the service must verify the quote is still valid or recalculate it. If the fee changed, the flow can return the user to the review screen to accept the new amount. Never silently persist a different value from what the user confirmed.

## Handling conflicts and duplicate submissions

During a long journey, another user or background process may alter the aggregate before the current flow confirms. That is why **`expectedVersion`** should be captured when creating the draft and re-checked at commit time.

If the version changed, the service can trigger an optimistic conflict. The flow should inform the user that the data was updated, reload the latest state, and let the user review changes. Never silently overwrite newer data with a stale draft.

Users may also click Confirm multiple times, refresh the page, or have the browser retry a request. A confirmation command needs an idempotency key or status check so the same intent never creates multiple orders, payments, or approvals. You can store a unique command ID alongside the processing outcome inside the transaction.

| Situation | Risk | Handling |
|---|---|---|
| Two users edit the same booking | Stale draft overwrites newer change | Optimistic locking / version check |
| User clicks Confirm twice | Creates two business transactions | Idempotency key and status check |
| Price changes after review screen | User confirms a different price | Recalculate and ask for re-confirmation when needed |
| Draft expires | Applying outdated data | Check expiry and require creating a new draft |
| Request resent after commit | Re-processing an already-succeeded command | Return recorded result for the same command ID |

## Non-database side effects and the transactional outbox

A database transaction controls only changes enlisted in that transaction manager. Sending emails, calling payment gateways, reserving with external services, or publishing directly to a broker will not automatically roll back if the database transaction fails.

If the booking confirmation service must emit an event after commit, write an outbox record inside the same transaction as the aggregate. A separate process reads the outbox and dispatches events to the broker, marking them sent or retrying per policy. This avoids committing the aggregate while losing the message if the application stops between steps.

~~~mermaid
flowchart TD
    A["Flow sends confirm command"] --> B["Command service"]
    B --> C["Open transaction"]
    C --> D["Verify and update aggregate"]
    D --> E["Write outbox event"]
    E --> F{"Commit transaction"}
    F -->|"Succeeded"| G["Aggregate and outbox coexist"]
    F -->|"Rollback"| H["No official changes"]
    G --> I["Outbox publisher"]
    I --> J["Broker / external system"]
    J --> K["Idempotent consumer"]
~~~

For multi-system payment or booking workflows, sagas and compensating actions may be necessary. Cancelling an already-committed booking is not the same as rolling back the initial transaction; it is a new business operation with its own rules. Explicitly model states and compensating actions instead of relying on navigating back in a flow to undo external side effects.

## Common mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Order changes even before user confirms | Service writes aggregate at each input step | Bind only to draft; defer official write command to confirm step |
| Cancel button does not undo data | Changes already committed in a prior request | Use a draft or design separate compensating logic |
| Transaction holds connections too long | Transaction spans multi-request journey | Create short transactions inside command services |
| Review data differs from persisted data | Prices or status were not re-checked | Recalculate and require re-confirmation when key data changes |
| Two tabs overwrite each other | No draft/aggregate version control | Use versions or optimistic locking |
| Single confirmation produces multiple results | Retried requests with non-idempotent command | Use command IDs or idempotency keys |
| Email sent despite DB rollback | External side effect invoked too early | Use an outbox or publish reliably post-commit |
| Drafts accumulate forever | No expiration or cleanup task | Enforce expiry, ownership, and cleanup policies |

## Testing data persistence boundaries

Tests must prove that input steps do not mutate the official aggregate and that only the confirmation command commits.

An integration test suite can include:

1. Launch flow, load booking, and create draft.
2. Submit form with edited data; verify the draft updates while the aggregate repository receives no write calls.
3. Advance to review screen and go back to edit; verify draft values remain intact.
4. Cancel flow; verify official aggregate is unchanged.
5. Confirm flow; verify service re-checks permissions, version, and current data, then writes the aggregate.
6. Force a final check to fail; verify transaction rolls back with no partial confirmed state.
7. Send the same command ID twice; verify only one business result exists.
8. Mutate the aggregate from another transaction prior to confirm; verify conflict is detected and the flow prompts the user to review.
9. Verify outbox commits atomically with the aggregate and publisher retries without duplicate effects.

At the service level, mock repositories can verify write methods are called only during confirm. At the integration level, use a test database to prove rollback, optimistic locking, and atomicity between aggregate and outbox. Mocks alone cannot prove the transaction manager actually rolls back.

## Design checklist

Before finalizing a flow that edits business data, verify:

- [ ] Forms bind to a draft DTO with an explicit field allowlist.
- [ ] View-states do not prematurely persist the official aggregate.
- [ ] The flow does not hold a database transaction open across multiple requests.
- [ ] Confirmation service opens a short transaction and re-verifies authoritative data.
- [ ] Authorization and aggregate/draft versioning are enforced.
- [ ] Idempotency guards commands that may be retried.
- [ ] Cancelling the flow only discards the draft or triggers designed compensating logic.
- [ ] Auto-save, if present, writes to a separate draft store with expiry and ownership.
- [ ] Non-database side effects are handled via an outbox or proper compensation workflow.
- [ ] Tests prove no early writes, accurate rollbacks, and no duplicate processing.

## Key takeaways

- Form binding updates the flow model; it should never automatically mean committing a business aggregate.
- Hold pending edits in a draft DTO in flow scope or a separate draft store.
- Each transaction should be short and live in a service performing one cohesive business operation—typically the final confirmation step.
- Re-verify permissions, versions, pricing, inventory, and current status prior to commit.
- Use idempotency for retryable commands; use an outbox or saga when interacting with external systems.
- Going back or cancelling a flow does not automatically roll back previously committed changes.
