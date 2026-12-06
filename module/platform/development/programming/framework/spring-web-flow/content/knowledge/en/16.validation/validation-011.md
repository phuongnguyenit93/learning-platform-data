# Distinct Effects of bind=false and validate=false

In the **Data Validation** chapter, a Spring Web Flow transition can both bind form data and validate data before moving to the next state. Two attributes, `bind` and `validate`, control two distinct steps in that process. Understanding the difference lets you design Submit, Save Draft, Back, and Cancel buttons without accidentally losing data or trapping users on an incomplete form.

In the **SPRING_WEB_FLOW** module, form binding and validation are part of a multi-step journey modeled with states, events, and transitions. This lesson explains the effects of `bind="false"` and `validate="false"`, how to combine them, how binding and validation errors behave, and when to use each in real flows.

## 1. Binding and validation are two separate steps

When a user submits a form from a `view-state`, Spring Web Flow can perform two tasks before transitioning states:

1. **Binding**: extract values from the request, convert types if needed, and assign them to allowed properties on the model object.
2. **Validation**: inspect the bound model to check whether the data satisfies rules.

For example, a user enters booking details:

- `customerName` is the customer name string.
- `startDate` is the start date.
- `endDate` is the end date.

Binding places the submitted values into the `booking` object. This step may require converting date strings into date objects. Validation then verifies that the name is non-blank, the start date is valid, and the end date is not before the start date.

These two steps are ordered yet serve distinct purposes:

| Step | Question to answer | Error example |
|---|---|---|
| Binding | Can the request value be transferred to the right model property? | String `abc` fails to convert to a number or date |
| Validation | Does the bound model value satisfy data rules? | End date precedes start date |

Type conversion errors are recorded during binding. Validation errors occur when the validator inspects values already in the model. Therefore, turning off validation does not mean turning off binding or type conversion.

## 2. Meaning of bind and validate on a transition

Spring Web Flow lets you control these two steps independently via transition attributes:

- `bind="false"`: skips binding request parameters into the model for that transition.
- `validate="false"`: skips the model validation step for that transition.

When omitted, the default behavior for transitions in a `view-state` enables both binding and validation. You can explicitly write `bind="true"` and `validate="true"`, though that is usually unnecessary since it is the default.

Example:

~~~xml
<view-state id="bookingForm" model="booking">
    <transition on="submit" to="reviewBooking" />

    <transition on="saveDraft"
                to="draftSaved"
                validate="false" />

    <transition on="cancel"
                to="cancelled"
                bind="false"
                validate="false" />
</view-state>
~~~

In this example:

- `submit` uses default binding and validation before moving to the review step.
- `saveDraft` still binds the data the user just entered, while skipping model validation on this transition.
- `cancel` skips both binding and validation, so values sitting in the form are not applied to the model by the cancel request.

These two attributes only control binding and validation behavior on the corresponding transition. They do not replace business checks in services, authorization checks, database constraints, or other safety controls.

## 3. Specific effect of bind="false"

When a transition sets `bind="false"`, Spring Web Flow does not take form fields from that request to update the model via the `view-state` binder.

Suppose the model currently holds:

~~~java
Booking booking = new Booking();
booking.setCustomerName("An");
booking.setGuests(2);
~~~

The user edits the form to name `Binh` and guest count `4`, then clicks Cancel. If the cancel transition specifies `bind="false"`, the model retains the pre-request values:

| Property | Model before request | Form just submitted | Model after bind=false transition |
|---|---|---|---|
| `customerName` | An | Binh | An |
| `guests` | 2 | 4 | 2 |

This is useful when the user clicks Cancel or Back and the application wants to discard unaccepted edits.

### Skipping binding does not mean skipping the transition

The transition still runs normally. The flow emits the event, executes transition actions if any, and moves to the target state. Example:

~~~xml
<view-state id="bookingForm" model="booking">
    <transition on="cancel" to="cancelled"
                bind="false"
                validate="false">
        <evaluate expression="bookingService.releaseTemporaryHold(flowScope.holdId)" />
    </transition>
</view-state>

<end-state id="cancelled" view="bookingCancelled" />
~~~

When the user clicks Cancel, the form request is not bound into the model. However, the action releasing the temporary hold still executes with the transition. If that action needs form data, pass the needed data through an appropriate mechanism or read values already stored in flow scope.

### bind=false is not a security mechanism

This attribute does not replace restricting bindable properties. If another transition has binding enabled, a user can still send a request updating any property allowed by the binder. Configure the binder with an allowlist and use an appropriate DTO so sensitive fields are never bound directly.

## 4. Specific effect of validate="false"

When a transition sets `validate="false"`, Spring Web Flow skips the model validation step tied to that transition. If binding remains enabled, request values are still written into the model and type conversion errors can still arise.

For example, the user is entering an incomplete draft:

- Customer name is filled in.
- Start date is filled in.
- End date is still blank.

If a validator requires an end date, the default transition blocks leaving the `view-state` because the model is incomplete. With a Save Draft button using `validate="false"`, the user can save the in-progress state to resume later.

~~~xml
<view-state id="bookingForm" model="booking">
    <transition on="submit" to="reviewBooking" />

    <transition on="saveDraft"
                to="draftSaved"
                validate="false" />
</view-state>
~~~

Here, `saveDraft` still binds submitted values. Then the flow skips model validation on this transition and moves to `draftSaved`.

### Skipping validation does not mean data is valid

When using `validate="false"`, the model can contain missing values or rule violations. That can be fine for a draft, yet it must never be treated as qualified data for creating a final transaction or executing final business logic.

At the confirmation step, run full validation again:

~~~xml
<view-state id="reviewBooking" model="booking">
    <transition on="confirm" to="commitBooking" />
</view-state>

<action-state id="commitBooking">
    <evaluate expression="bookingService.validateAndConfirm(flowScope.booking)" />
    <transition on="success" to="confirmed" />
    <transition on="invalid" to="bookingForm" />
</action-state>
~~~

The business service must recheck mandatory rules before committing results. Passing through a `validate="false"` transition does not make data trustworthy.

## 5. Four combinations of bind and validate

These two attributes combine into four processing modes. The table below helps choose the right behavior for a transition's purpose.

| bind | validate | Effect | Suitable scenario |
|---|---|---|---|
| `true` | `true` | Bind request into model, then validate | Submit form, continue to a step requiring valid data |
| `true` | `false` | Binding runs, model validation is skipped | Save draft or advance while data is incomplete |
| `false` | `true` | Do not bind request; if validation runs, it checks existing model state | Validate existing model state without accepting edits from the request |
| `false` | `false` | Skip both binding and validation | Cancel or leave screen without applying current inputs |

In the `bind="false" validate="true"` combination, the validator inspects the existing model rather than the values just submitted in the request. Therefore, if your goal is validating the newly submitted form, never disable binding and expect the validator to inspect values that were never written to the model.

This combination is useful only when the model already holds data needing checks and the transition intentionally ignores incoming request edits. Unless you have that exact requirement, prefer clearer, simpler configurations.

## 6. Complete example: submit form, save draft, and cancel

The flow below illustrates all three behaviors in one `view-state`:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="bookingForm">

    <var name="booking" class="com.example.BookingDraft" />

    <view-state id="bookingForm"
                view="bookingForm"
                model="booking">

        <transition on="submit" to="reviewBooking" />

        <transition on="saveDraft"
                    to="draftSaved"
                    validate="false" />

        <transition on="cancel"
                    to="cancelled"
                    bind="false"
                    validate="false" />
    </view-state>

    <view-state id="draftSaved" view="draftSaved">
        <transition on="continue" to="bookingForm"
                    bind="false"
                    validate="false" />
    </view-state>

    <view-state id="reviewBooking" view="reviewBooking">
        <transition on="confirm" to="confirmed" />
        <transition on="edit" to="bookingForm"
                    bind="false"
                    validate="false" />
    </view-state>

    <end-state id="confirmed" view="confirmation" />
    <end-state id="cancelled" view="bookingCancelled" />
</flow>
~~~

Buttons in the view trigger matching events:

~~~html
<form method="post">
    <input name="customerName" />
    <input name="startDate" />
    <input name="endDate" />

    <button type="submit" name="_eventId_submit">
        Submit for review
    </button>

    <button type="submit" name="_eventId_saveDraft">
        Save draft
    </button>

    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form>
~~~

Expected outcomes:

- **Submit for review**: binding and validation run by default. If the model is invalid, the flow keeps the user on the form and renders errors.
- **Save draft**: binding runs to retain entered content; model validation is skipped to accept an incomplete draft.
- **Cancel**: both binding and validation are skipped; the flow leaves the form without applying submitted edits to the model.
- **Return to edit**: the example sets both attributes to false so unwanted data from the return request is not bound.

This example is an illustrative flow skeleton. A real application needs draft-saving services, cancel handling, validators, and matching views. If Save Draft persists data to a database, the service still needs authorization checks, minimal format checks, and an explicit draft status.

## 7. How do binding errors and validation errors differ?

These two error types are often confused because both can keep the user from leaving the form.

### Binding or type conversion errors

Suppose `guests` is an `Integer`, yet the request sends `many`. The binder cannot parse that string into a number. This is a binding/conversion error, not a validator error rejecting an invalid guest count.

If the transition has `bind="true"`, conversion errors are recorded in the binding result. `validate="false"` does not turn an unparseable string into a number and does not guarantee eliminating binding errors.

If the transition has `bind="false"`, the binder ignores the request's form fields, so `many` is never applied to the model via `view-state` binding.

### Validation errors

If `guests` parses to `0`, binding succeeds. Next, the validator checks the rule that guests must be at least 1 and records a validation error.

If the transition uses `validate="false"`, this model validation check is skipped for that transition. The model can still hold `0` and must be checked again at the appropriate business step.

| Input | Binding | Validation | Outcome |
|---|---|---|---|
| `guests=2` | Succeeds | Valid | Can transition |
| `guests=0` | Succeeds | Invalid if at least 1 is required | Transition with validation keeps user on form |
| `guests=many` | Conversion error | Cannot be treated as a valid numeric value | Binding error must be handled |
| `guests` field omitted | Depends on model state and binder | Validator inspects existing model state if invoked | Cannot conclude from request alone |

## 8. Coordinating with binder and validator

In a `view-state`, `model` specifies the object used for form binding and validation. The binder can restrict which fields are accepted from the request:

~~~xml
<view-state id="bookingForm"
            view="bookingForm"
            model="booking">

    <binder>
        <binding property="customerName" />
        <binding property="startDate" />
        <binding property="endDate" />
        <binding property="guests" />
    </binder>

    <transition on="submit" to="reviewBooking" />
    <transition on="saveDraft"
                to="draftSaved"
                validate="false" />
</view-state>
~~~

The binder configuration defines which properties may be bound. The `bind` attribute on a transition decides whether binding runs on that transition. These two configuration layers complement each other:

- Binder limits **which fields** can be bound.
- `bind` decides **whether binding runs** on this state transition.
- `validate` decides **whether model validation runs** on this state transition.

A validator checks the object's rules:

~~~java
import org.springframework.validation.Errors;
import org.springframework.validation.Validator;

public class BookingValidator implements Validator {

    @Override
    public boolean supports(Class<?> type) {
        return BookingDraft.class.isAssignableFrom(type);
    }

    @Override
    public void validate(Object target, Errors errors) {
        BookingDraft booking = (BookingDraft) target;

        if (booking.getCustomerName() == null
                || booking.getCustomerName().trim().isEmpty()) {
            errors.rejectValue(
                "customerName",
                "booking.customerName.required"
            );
        }

        if (booking.getStartDate() != null
                && booking.getEndDate() != null
                && booking.getEndDate().isBefore(booking.getStartDate())) {
            errors.rejectValue(
                "endDate",
                "booking.endDate.beforeStart"
            );
        }
    }
}
~~~

This example uses Spring's `Validator` to illustrate model rules. The validator must be registered with the flow/view per your application configuration. In projects using Jakarta Bean Validation, annotations like `@NotBlank`, `@NotNull`, or custom constraints can express part of these rules similarly.

Regardless of validator style, `validate="false"` skips only the validation pass driven by that transition. It does not disable validators everywhere in the application and does not prevent services from performing business checks.

## 9. Choosing attributes according to button intent

Button labels and business intent should dictate transition settings:

| Button or event | bind | validate | Reason |
|---|---|---|---|
| Submit form to continue | Default enabled | Default enabled | Must accept and validate new inputs |
| Save draft | Enabled | Disabled | Preserve user inputs even if incomplete |
| Cancel | Disabled | Disabled | Do not accept unconfirmed edits |
| Back discarding current edits | Disabled | Disabled | Return to previous state without applying current request |
| Back while preserving entered data | Enabled | Usually disabled | Bind to retain content while not blocking back navigation |
| Final business confirmation | Enabled | Enabled | Requires current data and full validation |

Not every Back button needs the same setting. If users expect what they typed to be preserved when going back, enable binding. If the behavior discards edits and restores previously saved data, use `bind="false"`.

Similarly, Save Draft usually needs binding to persist typed data while skipping full validation. If Save Draft merely records a milestone without capturing new inputs, evaluate whether binding is needed at all.

## 10. What bind=false and validate=false do NOT do

To avoid misconceptions, distinguish the limits of both attributes clearly:

- `bind="false"` does not stop transition actions from running.
- `bind="false"` does not clear the current model; it only skips updating the model from the request through the binder.
- `validate="false"` does not clear prior errors already in the model or message context.
- `validate="false"` does not turn off type conversion when binding remains enabled.
- Neither replaces authentication, authorization, business checks, or database constraints.
- Neither automatically rolls back changes already committed to a database by a service.
- Neither guarantees temporary data will be saved or discarded; that depends on application actions and services.

In particular, if a transition invokes a persistence service, setting `bind="false"` does not undo that operation. If a service was already called before the user clicked Cancel, the application needs dedicated business logic to handle cancellation or compensation.

## 11. Testing bind/validate combinations

Tests should observe model values before and after transitions, binding/validation errors, and target states.

| Scenario | How to test | Expected outcome |
|---|---|---|
| Submit with valid data | Submit a valid form | Model receives data and flow advances to next state |
| Submit with invalid data | Submit end date before start date | Validation fails and user stays on form |
| Save draft missing required field | Submit form missing end date via `validate=false` transition | Model receives submitted values and flow moves to draft state |
| Save draft with invalid data type | Submit `guests=many` when binder expects `Integer` | Binding error still occurs despite `validate=false` |
| Cancel after editing form | Submit values differing from model via `bind=false` | Model does not accept submitted values; transition still executes |
| `bind=false, validate=true` | Submit different values while existing model is valid | Request does not update model; validation (if run) inspects existing model |
| Transition action with `bind=false` | Send cancel event with resource-release action | Action still runs per transition configuration |

At the unit level, test validators independently of binders. At the flow level, test each transition with initial model values, request parameters, binding results, and post-transition states. At the integration level, use a browser or `MockMvc` matching your application setup to verify real event names and requests.

A crucial test is editing the form and clicking Cancel: after the transition, verify the model still holds the old values. Next, edit the form and click Save Draft: verify the model receives the new values even though full validation did not run. Those two cases demonstrate the exact difference between binding and validation.

## 12. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting `validate="false"` on main Submit button | Invalid data can reach business steps | Disable validation only on transitions with clear intent like save draft |
| Setting `bind="false"` on Save Draft | Newly entered user data is not applied to model | Enable binding and skip only validation if appropriate |
| Thinking `validate=false` skips conversion errors | Binding errors still appear | Separate conversion/binding from model validation |
| Using `bind=false` to protect sensitive fields | Other transitions can still bind those fields | Configure a binder allowlist and use DTOs |
| Assuming `bind=false` cancels actions | Actions still execute and may write data | Design clear business effects and rollback/compensation mechanisms |
| Setting `validate=false` on every transition | Incomplete or invalid data reaches final steps | Keep validation enabled at mandatory checkpoints |
| Using `bind=false` on Back when wanting to keep edits | Users lose edits they just typed | Choose binding based on desired UX |
| Validating only in the UI | Other requests can call services bypassing the flow | Enforce business checks in the service layer |

## 13. Practice: designing a booking form with three behaviors

Create a `view-state` `bookingForm` with model `booking`, containing fields for customer name, start date, end date, and guest count.

1. Configure a binder allowing only the four listed properties.
2. Create a validator requiring customer name and start date; if end date is present, it must be on or after start date.
3. Add a `submit` transition with default binding and validation leading to the review screen.
4. Add a `saveDraft` transition with `validate="false"` to save an incomplete draft.
5. Add a `cancel` transition with `bind="false" validate="false"` to cancel without applying edits from the request.
6. Enter an end date before the start date and click Submit; confirm the flow stays on the form and displays errors.
7. Clear the end date and click Save Draft; confirm the model receives entered data and the flow moves to the draft screen.
8. Change the customer name and click Cancel; confirm the model does not accept the new name from the cancel request.
9. Submit a non-numeric value for guest count and click Save Draft; observe the binding error even though validation is disabled.
10. Test the final confirmation service to verify invalid data cannot be recorded as an official booking.

After practicing, answer for yourself:

- Which step of request processing does `bind="false"` alter?
- Why doesn't `validate="false"` eliminate type conversion errors?
- When should a transition bind without validating?
- When should both binding and validation be skipped?
- If binding is off while validation is on, which data does the validator see?
- Why must services still check business rules even when flow validation is enabled?

## 14. Takeaways

`bind="false"` skips updating the model from request parameters via the binder. `validate="false"` skips model validation on the transition. Binding and validation are two separate steps: binding can produce type-conversion errors, whereas validation checks rules against data already in the model.

Use default binding and validation for form submissions requiring valid data. Use binding enabled with validation disabled for actions like saving drafts when fields are still incomplete. Disable both for Cancel or Back when discarding unconfirmed edits. Finally, always revalidate business rules in services before critical operations. Proper usage keeps **SPRING_WEB_FLOW** journeys consistent and gives users clear navigation choices.
