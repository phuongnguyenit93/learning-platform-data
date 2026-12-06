# Controlling Modified Data When Navigating Back to a Previous Step

In the **Form Binding** chapter, this lesson explains how to control modified user data when navigating back and forth between steps in a Spring Web Flow journey. In the **SPRING_WEB_FLOW** module, states, events, transitions, and subflows model the business sequence; form binding brings request data into the flow model. When a user navigates back to a previous step, the application must decide which edits to preserve, which to discard, and which dependent data must be re-validated or recalculated.

A "Back" button might look like pure screen navigation, yet its HTTP request can still submit the current form's fields. If the transition runs binding before handling the event, newly typed values may already be written into the model. Therefore, navigation and edit-persistence policies must be designed together.

## Data Lifecycle Across Steps

Imagine an order flow with three steps: cart, shipping address, and order review. The user enters an address, advances to review, and then goes back to edit the address. The application needs to return the in-progress data so the user can continue. If the user decides to cancel editing, the app may need to restore the pre-edit values.

In Spring Web Flow, each request resumes a flow execution. When a `view-state` declares a model, form data binds into that model object according to binder and transition settings. If that object lives in **flowScope**, it can persist across multiple states within the same flow execution.

~~~mermaid
flowchart TD
    A["Cart"] -->|"continue"| B["Enter address"]
    B -->|"continue / bind data"| C["Review order"]
    C -->|"editShipping"| B
    B -->|"save changes"| C
    B -->|"discard edits"| D["Restore pre-edit copy"]
    D --> C
    C -->|"confirm"| E["Confirm order"]
~~~

It is essential to distinguish three moments:

1. **User edits data in the browser:** new changes reside in form controls.
2. **Request is sent and binding runs:** values are copied into the server-side model for allowed bindable properties.
3. **Business action is confirmed:** the application persists or commits official changes to the business system.

These three moments do not necessarily happen together. A form may bind data into the flow model while the order is not yet saved to the database. Conversely, if the app calls a service to persist data at every step, going back in the UI does not automatically roll back committed transactions.

## Choosing a Policy When Navigating Back

Before writing transitions, decide the intended behavior for each button and state.

| Policy | Behavior on going back | When appropriate |
|---|---|---|
| Keep edits | Bound data stays in the flow model and re-displays | User goes back to keep refining a draft |
| Discard current request's edits | Do not bind data sent with the back event | Back button only navigates and must not save current input |
| Restore pre-edit copy | Revert fields of the edited step to a snapshot saved before entering it | A "Cancel edit" or "Discard changes" button exists |
| Keep partial edits, recalculate dependents | Keep editable fields, clear or recompute derived data | Address change affects shipping fee or carrier options |

Do not apply one blanket behavior to every button. "Back to edit" usually wants to keep current data; "Cancel edit" usually discards unconfirmed changes. Event and transition names should reflect this policy so maintainers never confuse the two actions.

## Preserving Data Across `view-state`s Using `flowScope`

A variable declared as a flow variable lives for the duration of the flow execution. It is the right place to hold a DTO or draft needed across multiple steps. For example, a flow creates a **BookingDraft** object at startup and reuses that same object as the model for both address entry and review.

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="bookingDraft"
         class="com.example.booking.BookingDraft" />

    <view-state id="shipping"
                view="booking/shipping"
                model="bookingDraft">
        <binder>
            <binding property="recipient" required="true" />
            <binding property="addressLine" required="true" />
            <binding property="postalCode" required="true" />
        </binder>

        <transition on="continue" to="review">
            <evaluate expression="bookingValidator.validateShipping(bookingDraft, messageContext)" />
        </transition>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="editShipping" to="shipping" />
        <transition on="confirm" to="confirmed">
            <evaluate expression="bookingService.confirm(bookingDraft)" />
        </transition>
    </view-state>

    <end-state id="confirmed" />
</flow>
~~~

In this example, **bookingDraft** is a flow variable serving as the shipping view's model. When the user submits **continue**, allowed fields bind into that object and the flow transitions to **review**. When the user triggers **editShipping**, the flow returns to **shipping** and the view reads the existing data back from **bookingDraft**.

If the model lived only in **viewScope**, it would be tied to that single `view-state`'s lifecycle. Leaving the state ends `viewScope`; upon re-entry, do not assume earlier data remains. Data spanning multiple steps belongs in `flowScope` or a scope with an appropriate lifetime. Use **conversationScope** only when data must be shared across a conversation spanning the root flow and related subflows.

## Controlling Which Fields Are Permitted to Bind

Do not bind every property of a business object merely because a form could send them. Use a dedicated form model or DTO for user input and explicitly declare bindable properties via **binder**.

The example above allows only **recipient**, **addressLine**, and **postalCode** to bind. Fields such as **orderId**, **customerId**, **price**, **status**, **approved**, **ownerId**, or **paymentState** must never be taken from requests to drive business decisions. The server must identify the current user, load authoritative source data, and calculate sensitive values from trusted sources.

A corresponding JSP form might look like:

~~~jsp
<form:form modelAttribute="bookingDraft"
           action="${flowExecutionUrl}"
           method="post">
    <form:label path="recipient">Recipient</form:label>
    <form:input path="recipient" />

    <form:label path="addressLine">Address</form:label>
    <form:input path="addressLine" />

    <form:label path="postalCode">Postal Code</form:label>
    <form:input path="postalCode" />

    <button type="submit" name="_eventId_continue">
        Continue
    </button>
    <button type="submit" name="_eventId_backToCart">
        Back to Cart
    </button>
</form:form>
~~~

The **flowExecutionUrl** carries the key needed to resume the right flow execution. **_eventId_continue** triggers **continue**; **_eventId_backToCart** triggers **backToCart**. Properties declared in the binder form the model-binding allowlist for this `view-state`.

The binder restricts which fields bind, yet does not replace authorization checks or business validation. Requests can be tampered with manually; the server must still verify whether the user may edit that order, whether the order is still in an editable state, and whether values satisfy current rules.

## Controlling Binding on Back Transitions

With a model-backed `view-state`, Spring Web Flow can bind request data before handling the transition. That means a Back button inside the same form can submit whatever the user just edited. If policy requires discarding that request's input, the transition can disable binding and validation using **bind="false"** and **validate="false"**.

For example, the user is on the shipping step and wants to go back to the cart without saving newly typed changes:

~~~xml
<view-state id="shipping"
            view="booking/shipping"
            model="bookingDraft">
    <binder>
        <binding property="recipient" required="true" />
        <binding property="addressLine" required="true" />
        <binding property="postalCode" required="true" />
    </binder>

    <transition on="continue" to="review">
        <evaluate expression="bookingValidator.validateShipping(bookingDraft, messageContext)" />
    </transition>

    <transition on="backToCart"
                to="cart"
                bind="false"
                validate="false" />
</view-state>
~~~

On the **backToCart** transition, the request still fires the navigation event, yet model binding and validation for this transition are turned off. New values present only in that request are not copied into **bookingDraft** by this transition. The **continue** transition still binds and validates as normal.

This works well for canceling or leaving a form. However, if the user expects to go back and keep newly entered values for later, do not disable binding on that event. Let the transition bind per your chosen policy and apply suitable validation.

Also check your Spring Web Flow version and project schema when using transition attributes. Verify binding and validation behavior through real requests, especially when a form has multiple submit buttons.

## Distinguishing Going Back to Edit vs. Discarding Edits

A common scenario: a user enters an address, reaches the review screen, and selects Edit Address. They change the address, then decide to cancel the edit and return to the review screen with the previous address intact.

If both screens mutate the exact same **bookingDraft** object directly, data is overwritten as soon as the form binds. To allow canceling an edit, the application must save a copy before the user begins editing. That copy needs only the fields belonging to the step being edited.

A DTO can support copying and restoring like this:

~~~java
public class BookingDraft {
    private String recipient;
    private String addressLine;
    private String postalCode;
    private String deliveryMethod;
    private String shippingQuoteId;

    public ShippingDetails copyShippingDetails() {
        return new ShippingDetails(
                recipient,
                addressLine,
                postalCode,
                deliveryMethod,
                shippingQuoteId);
    }

    public void restoreShippingDetails(ShippingDetails saved) {
        this.recipient = saved.getRecipient();
        this.addressLine = saved.getAddressLine();
        this.postalCode = saved.getPostalCode();
        this.deliveryMethod = saved.getDeliveryMethod();
        this.shippingQuoteId = saved.getShippingQuoteId();
    }

    // Getters and setters for form binding omitted.
}
~~~

**ShippingDetails** here is an immutable DTO or an independent copy of the shipping fields. If the DTO contains mutable collections or nested objects, deep-copy any elements that can be modified. Shallow reference copies do not create an independent backup: mutating a child object would mutate the backup as well.

You can use an `action-state` to snapshot before entering the edit screen and restore if the user discards changes:

~~~xml
<view-state id="review" view="booking/review">
    <transition on="editShipping" to="prepareShippingEdit" />
    <transition on="confirm" to="confirmed">
        <evaluate expression="bookingService.confirm(bookingDraft)" />
    </transition>
</view-state>

<action-state id="prepareShippingEdit">
    <evaluate expression="bookingDraft.copyShippingDetails()"
              result="flowScope.shippingBackup" />
    <transition to="shipping" />
</action-state>

<view-state id="shipping"
            view="booking/shipping"
            model="bookingDraft">
    <binder>
        <binding property="recipient" />
        <binding property="addressLine" />
        <binding property="postalCode" />
        <binding property="deliveryMethod" />
    </binder>

    <transition on="saveShipping" to="review">
        <evaluate expression="shippingService.refreshQuote(bookingDraft)" />
    </transition>

    <transition on="discardShippingEdits"
                to="restoreShipping"
                bind="false"
                validate="false" />
</view-state>

<action-state id="restoreShipping">
    <evaluate expression="bookingDraft.restoreShippingDetails(flowScope.shippingBackup)" />
    <transition to="review" />
</action-state>
~~~

When the user selects **editShipping**, the flow captures shipping fields before opening the edit form. If they select **saveShipping**, the flow retains bound data and refreshes the shipping quote. If they select **discardShippingEdits**, the transition skips binding the current request, and the `action-state` restores fields from the backup. These are two distinct intents and deserve distinct events.

In production, clear or replace **shippingBackup** once editing finishes to avoid reusing a stale backup on a later edit. Create a fresh backup at the start of each edit session. If a flow allows multiple sections to be edited independently, keep backups per section rather than copying the entire object unnecessarily.

## Refreshing Dependent Data When a Field Changes

Changing an earlier step can invalidate data computed in a later step. For example, shipping address determines shipping cost, delivery method affects estimated arrival date, and order total depends on current prices and promotions.

When a user changes their address, never keep a shipping quote calculated for the old address. Clear or mark derived data as stale, then recalculate before order confirmation.

| Modified field | Dependent data | Action required |
|---|---|---|
| Shipping address | Quote, delivery zone, estimated time | Invalidate old quote and recalculate |
| Shipping method | Shipping fee, estimated delivery date | Recalculate fee and date |
| Item list | Totals, taxes, promotions, inventory | Recalculate from current product data |
| Promo code | Discount amount, eligibility, total | Re-verify validity and applicability |
| Payment details | Payment intent or payment attempt | Check current status; create new attempt per service rules if needed |

A service can refresh dependent data once the address is saved:

~~~java
public void refreshQuote(BookingDraft draft) {
    draft.setShippingQuoteId(null);

    ShippingQuote quote = shippingService.quote(
            draft.getAddressLine(),
            draft.getPostalCode(),
            draft.getDeliveryMethod());

    draft.setShippingQuoteId(quote.getId());
    draft.setEstimatedShippingFee(quote.getAmount());
}
~~~

This is a simplified example; a real service must validate address data, permissions, delivery zones, and quote-system errors. Never trust shipping fees or totals sent by the browser. At confirmation, the server must reload or verify quote validity and compute totals from authoritative data sources.

## Keeping Drafts Separate from Confirmed Data

A safe pattern keeps user edits in a **draft DTO** inside `flowScope`. When the user confirms at the final step, a service re-validates and writes changes to the business system within an appropriate transaction.

This model separates:

- **Draft:** data being entered or edited, which may be kept, revised, or discarded.
- **Validated data:** data checked on the current step that may still need re-verification before final confirmation.
- **Committed data:** data officially recorded under business rules.

If an application must persist temporary drafts to a database at each step, enforce explicit draft states, user ownership, and expiration rules. Confirmation must be idempotent or guarded against duplicate submits, since users can double-click or browsers can replay requests. Navigating back to a `view-state` does not automatically roll back previously committed writes.

## Validation When Users Navigate Back

When returning to an earlier step, data may be stale or business conditions may have changed. Run validation at appropriate checkpoints:

- When leaving an input step via Continue, validate required fields and formats for that step.
- When returning and modifying data, re-validate affected fields before advancing again.
- At final confirmation, re-check time-varying conditions like inventory, pricing, ownership, and payment state.
- When discarding edits, do not run validation on unbound form input; instead restore the prior valid copy.

Form validation and service-level business checks serve different goals. Form validation gives users fast feedback. Services must still enforce critical invariants before writing official data, since requests can bypass the UI or system state may have changed.

## Common Mistakes

| Symptom | Possible cause | Fix |
|---|---|---|
| Going back loses newly entered data | Data lived only in `viewScope` or transition did not bind | Use a `flowScope` model when data must persist; check transition `bind` attribute |
| Clicking Back still saves unconfirmed edits into draft | Back transition still binds the request | Turn off binding on the navigation transition if policy discards that request's edits |
| Canceling edits fails to restore old data | No snapshot saved before entering edit screen | Create an independent backup and restore fields belonging to the edited step |
| Address changes yet shipping fee stays stale | Derived data was not refreshed | Invalidate old quote and recalculate server-side |
| User modifies status or price | Binder allows sensitive fields or binds entity directly | Use DTO, property allowlist, and compute sensitive fields server-side |
| Validation blocks leaving the form via Cancel | Cancel transition still runs validation | Disable validation on navigation/cancel transitions where appropriate |
| DB-persisted data remains after going back | Business write already committed earlier | Use drafts or design explicit compensating/undo actions |

When investigating, check the `model` declared on the `view-state`, the object's scope, fields in `<binder>`, the event sent by the button, and the transition's `bind`/`validate` settings. Then check whether a service already persisted official data at an earlier step. Adjusting only the Back button will not fix the root cause if data was already committed to the business system.

## Testing Back-Navigation Branches

A multi-step flow needs tests covering both preserving and discarding edits. A minimal test suite for the order flow could include:

1. Start the flow and enter a valid address.
2. Advance to review; verify address and quote are shown.
3. Go back via `editShipping`; verify draft data pre-fills the form.
4. Edit the address and save; verify new data is kept and the old quote is recalculated.
5. Start another edit and choose `discardShippingEdits`; verify pre-edit data is restored.
6. From a form with invalid input, trigger a back event with binding and validation off; verify the user can still navigate per policy.
7. Try sending extra fields outside the binder; verify they cannot alter sensitive model properties.
8. Change inventory or price in the business backend before confirmation; verify the service re-checks current state.

For each scenario, inspect both rendered view values and server-side state. Checking only the UI can miss a sensitive field getting bound or stale values lingering in `flowScope`.

## Design Checklist

Before finalizing a multi-step flow, review:

- [ ] Defined which fields are preserved on going back and which are discarded.
- [ ] Data needed across multiple states lives in a scope with an appropriate lifetime.
- [ ] Form model is a proper DTO, never binding entire domain entities directly.
- [ ] Binder permits only properties users are allowed to edit.
- [ ] Back, save, and discard-edit events have clear semantics and policies.
- [ ] Navigation transitions configure `bind` and `validate` intentionally.
- [ ] An independent backup exists if pre-edit state needs restoration.
- [ ] Dependent data is invalidated or recalculated when inputs change.
- [ ] Services re-verify permissions and state before committing official records.
- [ ] Tests cover keeping edits, discarding edits, validation failures, and shifting backend state.

## Key Takeaways

- Binding can update the flow model before a navigation transition is processed; Back buttons inside forms need explicit data policies.
- Use `flowScope` for draft data spanning multiple `view-state`s; `viewScope` is tied to a single `view-state`'s lifetime.
- Use `<binder>` to restrict bindable properties. Never accept prices, statuses, permissions, or authoritative IDs from requests.
- You can use **bind="false"** and **validate="false"** on navigation transitions that must ignore current request input, after confirming compatibility with your project's SWF version.
- Distinguish going back to continue editing from canceling edits; use an independent copy if pre-edit values must be restored.
- When input data changes, refresh dependent data and re-verify business rules server-side before confirming.
