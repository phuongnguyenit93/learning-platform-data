# Disabling Binding for an Event with `bind=false`

In the **Form Binding** chapter, the `bind` attribute on a transition decides whether view data is bound to the model when that transition executes. By default, transitions from a view state bind form data to the model before proceeding. When an event does not need the user's newly entered input—such as `cancel` or a skip action—you can set `bind="false"` specifically on that transition.

The `SPRING_WEB_FLOW` module uses states, events, transitions, and subflows to model multi-step web journeys alongside form binding, validation, scopes, sessions, Spring MVC integration, testing, and flow recovery. Controlling binding per event prevents a navigation action from accidentally writing incomplete data to the model. It also clarifies each form button's contract: which events capture data, and which merely navigate.

## 1. Where Does Binding Occur in a View State?

A `view-state` is typically paired with a view and a model. For example, a booking input view might bind form fields onto a `booking` object. When the user submits an event such as `continue`, Spring Web Flow processes the matching transition. With binding enabled, submitted view data maps into the model per binding rules, and validation may then run before the flow moves to the next state.

Simple example:

```xml
<view-state id="enterDetails"
            view="booking/details"
            model="booking">
    <transition on="continue" to="review" />
</view-state>
```

The `continue` transition uses default binding behavior. If the user edits a name or booking date and submits the form, those values bind to the `booking` model before the flow proceeds, subject to the application's binding and validation configuration.

Binding makes sense when the transition relies on newly submitted data. However, not every event on a view implies updating the model. Cancel, Back, or Skip buttons may only request navigation. If the form still binds on those events, incomplete or invalid input can mutate the model, trigger validation errors, or cause changes the user never meant to confirm.

## 2. Applying `bind="false"` to the Right Transition

Place `bind="false"` directly on the transition that should skip binding view data into the model. Other transitions in the same view state can keep default binding.

```xml
<view-state id="enterDetails"
            view="booking/details"
            model="booking">

    <transition on="continue" to="review" />

    <transition on="cancel"
                to="cancelled"
                bind="false"
                validate="false" />
</view-state>
```

In this example:

- When the user triggers `continue`, form data binds to `booking`; validation runs per transition configuration before moving to `review`.
- When the user triggers `cancel`, `bind="false"` prevents form data from binding to the model during this transition. `validate="false"` explicitly signals that the cancel branch requires no form validation before navigating to `cancelled`.

`bind` is a transition attribute, not a setting that disables binding across an entire flow or whole view state. That distinction matters: the same form can have a Continue button that binds and a Cancel button that does not.

## 3. Binding and Validation Are Related Yet Distinct Decisions

Binding answers: should data submitted from the view be mapped onto the model during this transition? Validation answers: should constraints on the model be checked at this point?

Spring Web Flow lets you configure both `bind` and `validate` on a transition. Under typical defaults, both binding and validation are enabled for transitions out of a view state. When designing special branches, decide both attributes intentionally according to business needs.

| Event requirement | `bind` | `validate` | Meaning |
|---|---:|---:|---|
| Continue with newly entered form data | `true` | `true` | Bind data and validate before moving to next step |
| Go back while preserving newly typed data | `true` | `false` | Update model yet skip validation when going back |
| Cancel form, ignoring all current edits | `false` | `false` | Do not bind form data and do not require form validation for this event |
| Advance without taking form input, yet still check existing model | `false` | `true` | Do not bind submitted data; validation is requested per transition config |

Use that final combination deliberately: the model may already contain earlier data, and validation can check it even without binding the current request. How validation is invoked and which constraints apply depend on your configuration/version, so verify with tests on your target Spring Web Flow version.

Do not treat `bind="false"` as a blanket way to turn off validation in all cases. If an event should skip checking form data, set `validate="false"` explicitly so the contract stays readable. Conversely, if the existing model still needs checking, keep validation intentional and verify behavior with tests.

## 4. Typical Case: The Cancel Button

Suppose a booking form has required fields such as guest name, check-in date, and guest count. A user enters partial input and decides to cancel. If the `cancel` transition still binds and validates like `continue`, the flow could keep partial edits or refuse cancellation because the form is invalid.

```xml
<view-state id="editBooking"
            view="booking/edit"
            model="booking">

    <transition on="continue" to="reviewBooking"
                bind="true" validate="true" />

    <transition on="cancel" to="cancelBooking"
                bind="false" validate="false" />
</view-state>

<action-state id="cancelBooking">
    <evaluate expression="bookingService.cancelDraft(booking)" />
    <transition on="success" to="bookingCancelled" />
    <transition on="error" to="cancelError" />
</action-state>
```

Here, canceling does not need the fields the user is currently typing. The flow skips form binding and validation for `cancel`, then handles draft cancellation in an `action-state`. The service must still verify that the draft belongs to the current user, is in a cancellable state, and satisfies other business rules. `bind="false"` does not replace authorization or business validation.

If cancelling merely ends the flow without calling a service, the transition can go straight to an `end-state`. If cancelling writes data, releases resources, or calls external systems, handle it through a transactional service with proper idempotency guards.

## 5. The Back Case: Keep or Discard Newly Entered Data?

A `back` button can carry two different meanings depending on user experience.

**Go back and preserve newly entered data:** the user wants to adjust an earlier choice while keeping what they typed on the current step. You can bind data while skipping validation so they can go back even if the current form is incomplete:

```xml
<transition on="back"
            to="chooseOptions"
            bind="true"
            validate="false" />
```

**Go back and discard changes on the current step:** the user wants to revert to the model state before editing this form. You can disable binding:

```xml
<transition on="back"
            to="chooseOptions"
            bind="false"
            validate="false" />
```

These two behaviors differ in what data survives. Choose based on product requirements and communicate consistently through button labels, messages, or confirmations when discarding edits could surprise users.

Note that `bind="false"` only prevents view data from binding into the model on that transition. It does not automatically restore the model to a pre-render snapshot. If the model was mutated by another action or saved by a service, you need an explicit rollback/restore mechanism.

## 6. What `bind="false"` Does Not Do

This attribute has a narrow scope: controlling view data binding for one transition. It is not a general security mechanism or undo operation.

- Does not block the event from being sent to the flow and does not cancel the transition itself.
- Does not clear values already present in the model or `flowScope`.
- Does not restore a previous copy of the model.
- Does not stop actions on the transition or subsequent states from reading existing data.
- Does not prevent actions from reading request parameters directly via `externalContext`.
- Does not replace authorization checks, CSRF protection, service-layer validation, or domain rules.
- Does not change binding on other transitions in the same view state.

If a post-transition action reads HTTP parameters directly, that data remains accessible even with form binding off. Therefore, never use `bind="false"` to protect a sensitive field or stop clients from sending forged values. All client-supplied data must have its origin, format, and permissions verified at business boundaries.

## 7. Combining with Model, Allowed Fields, and Validation

`bind="false"` controls binding for the entire view model on that transition. For transitions that do bind, you must still restrict which properties are permitted to update. Never let a form submit directly onto every property of an entity, especially fields like `ownerId`, `approved`, `totalPrice`, `role`, or payment status.

A safe design typically uses a separate DTO or form object:

```java
public class BookingForm {
    private String guestName;
    private LocalDate checkIn;
    private int guestCount;

    // getters and setters
}
```

Once the form is bound and validated, a service loads trusted data, checks permissions, and applies allowed fields onto the domain object. This prevents mass assignment and keeps the flow model focused on data needed for the journey.

Example flow definition using a form object as the model:

```xml
<var name="bookingForm" class="com.example.web.BookingForm" />

<view-state id="editBooking"
            view="booking/edit"
            model="bookingForm">
    <transition on="continue" to="reviewBooking"
                bind="true" validate="true" />
    <transition on="cancel" to="cancelled"
                bind="false" validate="false" />
</view-state>
```

Validation in a view state provides early user feedback, yet never replaces service/domain validation. Data can change between rendering the form and saving; the service must still re-verify critical conditions at write time.

## 8. Handling Binding Error Cases

When binding is enabled, submitted input may fail to convert to the model's types. For instance, a user submits an invalid date string for `checkIn`, or non-numeric text for `guestCount`. Spring Web Flow coordinates binding/conversion and validation to record errors in the message context so the view can show helpful feedback.

If the `continue` event requires that data, binding errors must prevent moving to the review step. The user can fix the form and resubmit. If the `cancel` event does not need form data, `bind="false"` lets the flow follow the cancellation branch regardless of whether currently typed fields can convert cleanly.

Distinguish clearly:

- **Conversion/binding error:** input cannot map to the model property's type.
- **Validation error:** input bound cleanly yet violates a constraint, e.g., check-in date in the past.
- **Business error:** input is structurally valid yet fails domain rules such as no rooms left or user lacks permission to edit the booking.

Binding and validation belong to view transition processing; business errors and access control still belong in the service/domain layer. If cancellation triggers side effects, the cancellation service must be independent of broken form input.

## 9. Testing `bind=false` Behavior

Tests should verify model values before and after each event, not just the final state. A test for `cancel` must prove submitted user data was not bound into the model; a test for `continue` must prove binding still works normally.

| Scenario | What to verify |
|---|---|
| `continue` with valid data | Form data binds, validation passes, and flow reaches review state |
| `continue` with invalid data | Flow remains in view state; binding/validation errors render |
| `cancel` with valid form data | Flow leaves view state without updating the model from submitted data |
| `cancel` with malformed data | Cancel branch still succeeds because form binding is unnecessary; verify validation config |
| `back` with `bind=true, validate=false` | Entered data is retained in model without being blocked by form validation |
| `back` with `bind=false` | Submitted input is not written to model; note this is not a snapshot rollback |
| Post-transition action reads request parameter | Test direct request reading separately because `bind="false"` does not block it |
| Two executions or multiple tabs | Models and flow data do not leak across executions |

Example assertions to include in tests (pseudocode):

```java
// Model initially has guestName = "An".
// User sends cancel with guestName = "Binh".
assertThat(flow.currentState()).isEqualTo("cancelled");
assertThat(flow.flowScope().get("bookingForm").getGuestName())
        .isEqualTo("An");

// With continue, submitted data binds before entering review.
assertThat(continueFlow.currentState()).isEqualTo("reviewBooking");
assertThat(continueFlow.flowScope().get("bookingForm").getGuestName())
        .isEqualTo("Binh");
```

This is pseudocode showing what to assert; launching executions, signaling events, and accessing flow scope must use the test support/APIs for your project's Spring Web Flow version. Use pre-populated form objects to check values before/after transitions, paired with integration tests verifying the XML configuration actually takes effect.

## 10. Common Design Mistakes

### Disabling Binding for an Entire View State

A form has a `continue` button that needs data, yet the developer turns off binding on every transition or binds manually in multiple places. As a result, the model stops receiving expected values. Place `bind="false"` only on events that do not need form data.

### Assuming `bind=false` Automatically Undoes Changes

If the model was updated earlier or a service already persisted data, disabling binding on the current event does not revert those edits. Use drafts, transactions, or explicit restore actions if business logic requires undo.

### Using `bind=false` as a Security Control

Clients can still send request parameters, headers, or other events. Actions can read those values directly. Authorization and input checks must live in the service/domain layer; protect requests with proper CSRF and security mechanisms.

### Confusing Back and Cancel

Back may need to preserve entered input when returning to edit an earlier step; Cancel usually discards edits. The two events do not have to share the same `bind` and `validate` settings. Document expected behavior and test each separately.

### Letting Validation Block Navigation That Needs No Form Data

A Cancel button should not be blocked by empty required fields if business rules permit cancelling. Configure `bind` and `validate` appropriately for that event while ensuring the cancellation service still enforces permissions and business state.

## 11. Checklist Before Using `bind=false`

For each transition out of a view state, answer:

1. Does this event need the latest form input?
2. Without binding, does the existing model hold enough data for subsequent actions and states?
3. Does this event require form validation, or only navigation?
4. When going back, do users expect newly typed input to be preserved or discarded?
5. Do any actions read request parameters directly and need to validate them independently?
6. Does the service verify permissions, business state, and data at write time?
7. Do tests verify the model stays unchanged on the `bind=false` path and still binds on paths that need it?

`bind="false"` is most effective when used as a per-event decision: skip binding only where form data is not that event's responsibility. Configuring both `bind` and `validate` explicitly makes the flow easier to read, especially when Continue, Back, and Cancel behave differently.

## Conclusion

`bind="false"` on a view-state transition disables binding view data to the model for that specific event. It is ideal for cancellations or navigation that do not need form input, allowing users to leave a form even while fields are incomplete or invalid. Other transitions continue binding and validating as normal.

Decide binding and validation independently per event, distinguish Back from Cancel, and remember that disabling binding neither clears old data, rolls back the model, nor replaces security or business checks. Testing model values before and after each transition confirms `bind="false"` enforces the exact data boundary your flow needs.
